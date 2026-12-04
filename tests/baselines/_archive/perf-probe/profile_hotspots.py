#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""L-5 真实计时基线（profiling）——测量热点路径的实际耗时。

设计原则（针对「上一轮审计员声称秒级但基线未复现」的教训）：
  1. **真实输入**：直接读仓库内真实基线产出（T-*.md 全文，29K–60K 字符），
     不做静态推导、不用合成小样本。
  2. **真实规模**：每个热点在**真实调用形态**下测（同一函数、同一输入、
     同一正则/词表），不是微基准近似。
  3. **测量可靠**：
     - 每个热点在**独立子进程**中测量（避免进程内 import/GC/IO 缓存污染）
     - 测量前做 **warmup**（预热页缓存 + 模块导入 + 正则编译缓存）
     - 报 min / median / mean / max，**以 median 为判定依据**（抗抖动）
  4. **判据可复核**：每个热点给出「占其所属工具端到端耗时」的占比。
     占比 < 1% → 不构成瓶颈 → 优化无实际收益。
  5. **只读**：本脚本不写任何产物、不改任何被测文件。

用法：
    python3 outputs/perf-probe/profile_hotspots.py            # 表格输出
    python3 outputs/perf-probe/profile_hotspots.py --json     # 机读输出
    python3 outputs/perf-probe/profile_hotspots.py --repeat 30
"""

import argparse
import json
import os
import statistics
import subprocess
import sys
import time

PKG = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = os.path.join(PKG, "scripts")
BASE_A = os.path.join(PKG, "tests", "baselines", "l2-full-a01")
BASE_B = os.path.join(PKG, "tests", "baselines", "l1-analyst-b01")
HOST_ROOT = os.environ.get("TRIZ_GATE_HOST_ROOT") or os.path.expanduser("~/.workbuddy")

# 每个热点：(显示名, 所属工具, 测量体)
#   测量体是**独立子进程**里执行的 python 源码字符串。
MEASURE_BODIES = {}


def _body(fn_src, warmup=3, repeat=15):
    """生成子进程测量脚本：warmup 后测 repeat 次，返回 median/min/max/mean 的 JSON。

    fn_src 是**顶层**源码片段（自行 import 并定义 `fn`），直接拼到脚本头部，
    避免缩进破坏（多行片段不能内联到函数调用位置）。
    """
    return (
        "import json, os, statistics, sys, time\n"
        "sys.path.insert(0, %r)\n"
        "REPEAT=%d\n"
        "%s\n"
        "def _bench(fn):\n"
        "    s=[]\n"
        "    for _ in range(REPEAT):\n"
        "        t0=time.perf_counter(); r=fn(); s.append((time.perf_counter()-t0)*1000.0)\n"
        "    return s, r\n"
        "for _ in range(%d):\n"
        "    _warm = _bench(fn)\n"
        "s, r = _bench(fn)\n"
        "print('@@JSON@@'+json.dumps({'min':min(s),'median':statistics.median(s),"
        "'mean':statistics.fmean(s),'max':max(s),'n':len(s),'res':repr(r)[:160]}, ensure_ascii=False))\n"
    ) % (SCRIPTS, repeat, fn_src, warmup)


# ── H1：run_regression.check_forbidden_regex（审计点 331-351：O(P×N)+每命中 re-import）
H1_SRC = """
import os, json
import run_regression as RR
BASE_A = %r
exp = json.load(open(os.path.join(%r,'tests','cases','workflow-a-01.expected.json'), encoding='utf-8'))
a5 = next(a for a in exp['assertions'] if a['id']=='A5')
big = None
for name in sorted(os.listdir(BASE_A)):
    if name.startswith('T-') and name.endswith('__patent-attorney-writer.md'):
        big = os.path.join(BASE_A, name)
files = {'patent-attorney-writer': big}
def fn():
    return RR.check_forbidden_regex(exp, '', BASE_A, files, a5)
""" % (BASE_A, PKG)

# ── H2：contract_enforce._check_claims_banned（审计点 429-436：3 次全文扫描）
H2_SRC = """
import os
import contract_enforce as CE
BASE_A = %r
big = None
for name in sorted(os.listdir(BASE_A)):
    if name.startswith('T-') and name.endswith('__patent-attorney-writer.md'):
        big = os.path.join(BASE_A, name)
txt = open(big, encoding='utf-8').read()
def fn():
    return CE._check_claims_banned(txt)
""" % BASE_A

# ── H3：install_gate_hooks.verify_host（审计点 389：同一文件读 2 次）
H3_SRC = """
import os
import install_gate_hooks as IGH
HOST = %r
def fn():
    return IGH.verify_host(HOST)
""" % HOST_ROOT

# ── H3b：verify_host 的「读盘 + 块比对」内层拆分（定位 2 次读盘的边际成本）
H3B_SRC = """
import io, os
import install_gate_hooks as IGH
HOST = %r
paths = IGH.host_paths(HOST)
def fn():
    # 只做「两文件各读一次」——这是 verify_host 的 I/O 下界
    return [io.open(p, encoding='utf-8').read() for p in paths.values()]
""" % HOST_ROOT

# ── H4：harness.verify_sample（审计点 441-445：CHECK-RT-001/002/004 无自测）
H4_SRC = """
import os, tempfile
import harness as H
d = tempfile.mkdtemp(prefix='perf_probe_')
ps = []
for i in range(2):
    p = os.path.join(d, 'sample_%d.md' % i)
    open(p,'w',encoding='utf-8').write(
        '- [x] CHECK-RT-001: 派单前查新\\n'
        '- [x] CHECK-RT-002: 502 紧凑\\n'
        '- [x] CHECK-RT-003: 工作地图\\n'
        '- [x] CHECK-RT-004: 统一入口\\n')
    ps.append(p)
def fn():
    return [H.verify_sample(p) for p in ps]
"""

# ── E2E：端到端参照（判定分母）
E2E_SRC = """
import os, subprocess, sys
BASE_A = %r
SCRIPTS = %r
def fn():
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS,'run_regression.py'),
                        '--case','workflow-a-01','--dir',BASE_A,'--no-report-write'],
                       capture_output=True, text=True, timeout=300)
    return p.returncode
""" % (BASE_A, SCRIPTS)

# ── E2E-SG：self_gate 端到端（19 门禁，含 install_gate_hooks 自测 + harness 自测）
E2E_SG_SRC = """
import os, subprocess, sys
SCRIPTS = %r
def fn():
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS,'self_gate.py')],
                       capture_output=True, text=True, timeout=600)
    return p.returncode
""" % SCRIPTS

# ── 各工具的端到端参照（作为「占端到端占比」的分母）
E2E_CE_SRC = """
import os, subprocess, sys
SCRIPTS = %r
def fn():
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS,'contract_enforce.py'),'--self-test'],
                       capture_output=True, text=True, timeout=300)
    return p.returncode
""" % SCRIPTS

E2E_IGH_SRC = """
import os, subprocess, sys
SCRIPTS = %r
def fn():
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS,'install_gate_hooks.py'),'--verify'],
                       capture_output=True, text=True, timeout=300)
    return p.returncode
""" % SCRIPTS

E2E_H_SRC = """
import os, subprocess, sys
SCRIPTS = %r
def fn():
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS,'harness.py'),'--self-test'],
                       capture_output=True, text=True, timeout=300)
    return p.returncode
""" % SCRIPTS

PROBES = [
    ("H1 run_regression.check_forbidden_regex", "run_regression.py", H1_SRC),
    ("H2 contract_enforce._check_claims_banned", "contract_enforce.py", H2_SRC),
    ("H3 install_gate_hooks.verify_host", "install_gate_hooks.py", H3_SRC),
    ("H3b verify_host 的纯读盘下界", "install_gate_hooks.py", H3B_SRC),
    ("H4 harness.verify_sample", "harness.py", H4_SRC),
    ("E2E run_regression CLI（workflow-a-01）", "run_regression.py", E2E_SRC),
    ("E2E-CE contract_enforce --self-test", "contract_enforce.py", E2E_CE_SRC),
    ("E2E-IGH install_gate_hooks --verify", "install_gate_hooks.py", E2E_IGH_SRC),
    ("E2E-H harness --self-test", "harness.py", E2E_H_SRC),
    ("E2E-SG self_gate CLI（19 门禁）", "self_gate.py", E2E_SG_SRC),
]


def run_probe(src, repeat, warmup=3):
    script = _body(src, warmup=warmup, repeat=repeat)
    p = subprocess.run([sys.executable, "-c", script], capture_output=True,
                       text=True, timeout=900)
    for line in p.stdout.splitlines():
        if line.startswith("@@JSON@@"):
            return json.loads(line[len("@@JSON@@"):])
    raise RuntimeError("probe 无输出：rc=%s\nstdout=%s\nstderr=%s"
                       % (p.returncode, p.stdout[-800:], p.stderr[-800:]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeat", type=int, default=15)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rows = []
    for name, tool, src in PROBES:
        # 端到端探针每次都起子进程 → 重复次数压到最小（否则整轮要几分钟）
        if name.startswith("E2E-SG"):
            rep = 3
        elif name.startswith("E2E"):
            rep = 5
        else:
            rep = args.repeat
        r = run_probe(src, rep, warmup=2)
        rows.append({"name": name, "tool": tool, "repeat": r["n"],
                     "min_ms": round(r["min"], 3), "median_ms": round(r["median"], 3),
                     "mean_ms": round(r["mean"], 3), "max_ms": round(r["max"], 3),
                     "result": r["res"]})

    # 判定分母：按「所属工具」取其端到端 **min**（最稳定、抗抖动）
    E2E_PREFIX = {
        "run_regression.py": "E2E run_regression",
        "contract_enforce.py": "E2E-CE contract_enforce",
        "install_gate_hooks.py": "E2E-IGH install_gate_hooks",
        "harness.py": "E2E-H harness",
        "self_gate.py": "E2E-SG self_gate",
    }
    denom = {}
    for r in rows:
        pfx = E2E_PREFIX.get(r["tool"])
        if pfx and r["name"].startswith(pfx):
            denom[r["tool"]] = r["min_ms"]

    print()
    hdr = "%-42s %9s %9s %9s %9s %11s" % (
        "热点路径", "min", "median", "mean", "max", "占端到端(min)")
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        d = denom.get(r["tool"])
        pct = ("%.3f%%" % (r["min_ms"] / d * 100)) if d else "—"
        print("%-42s %9.3f %9.3f %9.3f %9.3f %11s" %
              (r["name"], r["min_ms"], r["median_ms"], r["mean_ms"], r["max_ms"], pct))
    print()
    print("判定依据（用 min 作分母与被测值——min 是最不受机器抖动影响的统计量）：")
    print("  · 占所属工具端到端耗时 < 1%  → 不构成瓶颈，优化无实际收益")
    print("  · 占 1%–5%                   → 边际收益，需权衡行为漂移风险")
    print("  · 占 > 5%                    → 值得优化")
    print()
    print("实测结论速览：")
    for r in rows:
        if r["name"].startswith("E2E"):
            continue
        d = denom.get(r["tool"])
        pct = (r["min_ms"] / d * 100) if d else None
        verdict = ("非瓶颈（优化收益不成立）" if pct is not None and pct < 1
                   else ("边际" if pct is not None and pct < 5 else "值得优化"))
        print("  %-42s %8.3f ms  %7.3f%%  %s"
              % (r["name"], r["min_ms"], pct if pct else float("nan"), verdict))

    if args.json:
        print(json.dumps({"rows": rows, "denominator_min_ms": denom},
                         ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
