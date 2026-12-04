#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
preflight_selftest.py — preflight 第 12/13/14/15 项判据的「能红」变异检测（L-2）
==============================================================================
背景（已实测的事实，不再复验）：
  `scripts/preflight_check.py` 共 15 项检查，其中
    第 12 项 = Workflow D 入口前置闸（G1/G2/G3 全关 + 查新/裁决证据真实落盘）
    第 13 项 = state 模板三处真源一致性（代码 ↔ 文档 ↔ SOP，双向差集为空）
    第 14 项 = routing-log 表头列数 ↔ 数据行列数 ↔ 头部「字段：」声明逐位对齐
    第 15 项 = task_id 契约五处一致（双 schema pattern 字面相同 + 基线样本匹配
                + 任务包 schema 至少一处代码消费 + 文档真源同步 + 全仓零手抄）
  这四项此前**无任何自测**——`preflight_check.py --self-test` 只断言第 6/7 两项。
  实测：把这四项判据改坏，`self_gate` 仍 19/19 全绿 → **判据坏了，门禁不报**。

本脚本的职责：为这四项各造一对 fixture，**在 tempdir 里复制整包**后跑真实的
`preflight_check.py --expert-dir <临时包>`，抓取对应编号的输出行做双向断言：
    正向 fixture（正常包）→ 该项必须判绿（✅）
    变异 fixture（改坏该项输入）→ 该项必须判红（❌）

**本脚本自身的判别力语义**（这才是回归网的价值所在）：
  若有人把第 12/13/14/15 项的判据**改坏**（例如删掉 G1/G2/G3 校验、把双向差集
  改成单向、放松列数校验、删掉 pattern 冲突检查），则对应的变异 fixture 将不再
  被判红 → 本脚本断言失败 → RC≠0 → self_gate 门禁转红。
  换言之：**判据坏了必须能报**，而不是靠人肉复查。

四份 fixture 的变异手法（全部只改「被校验的输入」，不改判据代码本身）：
  12：state.json 的 gates 置 G3（c1_c8_confirmed）= false → 必须判红；
      另造一份证据路径指向不存在文件的 state → 必须判红（文件缺失 = 视为未查新）。
  13：docs/architecture.md §3.2 模板 JSON 块内的某个 gates 键改名 → 必须判红。
  14：docs/routing-log.md 追加一行列数不齐的数据行 → 必须判红。
  15：任务包 schema 的 task_id pattern 改成与信封 schema 不一致 → 必须判红。

约束：
  * 一律在 tempdir 内复制包后改，**绝不写真源包**（真源只读）。
  * 只复制四项判据所需的子目录（脚本/文档/成员/技能/基线/知识/装配器/插件清单），
    避免把 outputs、avatars 等无关产物拖进临时目录。
  * fail-closed：任何 fixture 构造失败（锚点找不到 / 复制失败）一律判红，
    绝不因「造不出坏样本」而静默放过。

退出码：0=全过 1=有失败 2=用法/环境错误
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)

# 复制到 tempdir 时必须保留的子目录——覆盖第 12/13/14/15 项判据的全部输入，
# 以及其余检查项的依赖（装配器 / 权威数据 / 插件清单），使临时包的检查结果
# 与真源包同构（避免因「文件缺失」而产生与本项无关的噪音）。
PKG_SUBSET = (
    "scripts",            # state_store.py（判据代码真源）+ 其余脚本（判据 15 的消费方扫描面）
    "docs",               # architecture.md（判据 13）/ routing-log.md（判据 14）
    "agents",             # 主理人 MD 的 TASK_STATE 状态块（判据 13 的 SOP 真源）
    "skills",             # agent-protocol 的双 schema + SKILL.md（判据 15）
    "tests/baselines",    # task_id 实测样本（判据 15 的判据 2）
    "knowledge",          # 权威数据（判据 5）
    "vendor",             # shared-core 装配器（判据 6）
    ".codebuddy-plugin",  # 成员白名单（判据 6）
)

# 被检测的四项判据编号（与 preflight_check.py 的输出编号一一对应）
# C27 · D1：历史遗留（无调用方；_assert 调用处写死 "12/13/14/15"）。
# 保留作文档；若需复活为真源，须同步改 _assert 调用处读本常量。
TARGET_ITEMS = ("12", "13", "14", "15")


# ══════════════════════ 基础工具 ══════════════════════

def copy_pkg_subset(src, dst):
    """把 PKG_SUBSET 覆盖的子目录复制到 dst（只读真源，绝不改真源）。

    优先走 `cp -Rc`（APFS 克隆，copy-on-write）：实测比 shutil.copytree 快约 40 倍
    （4.07s → 0.10s），且克隆出的文件 inode 独立、写入**不会**回写源文件
    （已实测：改副本不影响真源）——对「复制后变异」的场景安全。
    `cp -Rc` 在非 APFS 文件系统上会退化为普通递归复制（语义仍然正确），
    故保留 shutil.copytree 作为兜底。
    """
    for sub in PKG_SUBSET:
        s = os.path.join(src, sub)
        if not os.path.isdir(s):
            continue
        d = os.path.join(dst, sub)
        if _cp_clone(s, d):
            continue
        shutil.copytree(s, d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return dst


def _cp_clone(src, dst):
    """用 `cp -Rc` 做 copy-on-write 克隆；不可用时返回 False（交由兜底路径处理）。"""
    try:
        p = subprocess.run(["cp", "-Rc", src, dst],
                           capture_output=True, text=True, timeout=60)
        return p.returncode == 0 and os.path.isdir(dst)
    except Exception:  # noqa: BLE001 —— 克隆只是性能优化，失败必须能退回兜底路径
        return False


def clone_pkg(src, dst):
    """把已建好的临时包克隆一份（用于「同一基线 + 各自变异」的场景）。

    克隆失败时退化为普通复制，绝不因性能优化而放弃变异测试。
    """
    if os.path.isdir(dst):
        shutil.rmtree(dst, ignore_errors=True)
    if _cp_clone(src, dst):
        return dst
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return dst


def run_preflight(pkg, state_path=None, timeout=180):
    """跑临时包的 preflight_check.py，返回 (rc, {编号: 输出行})。

    编号取**首次出现**的那一行：main() 先打 OK 再打 WARN 再打 BLOCK，
    同一项若既有 ok 又有 warn，取 ok（与既有 self_test 的取行口径一致）。
    """
    cmd = [sys.executable, os.path.join(pkg, "scripts", "preflight_check.py"),
           "--expert-dir", pkg]
    if state_path:
        cmd += ["--state-path", state_path]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=pkg)
    lines = {}
    for ln in (p.stdout + p.stderr).splitlines():
        s = ln.strip()
        m = re.match(r"^(?:✅|❌|⚠️)\s*(\d+)\.", s)
        if m:
            lines.setdefault(m.group(1), s)
    return p.returncode, lines


def load_state_template(pkg):
    """从临时包载入代码真源 state_store.STATE_TEMPLATE（不走 sys.path，避免模块缓存串味）。"""
    path = os.path.join(pkg, "scripts", "state_store.py")
    spec = importlib.util.spec_from_file_location("l2_state_store_%d" % abs(hash(path)), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.STATE_TEMPLATE


def verdict_of(line):
    """输出行 → 'GREEN' / 'RED' / 'OTHER'。"""
    if not line:
        return "OTHER"
    if line.startswith("✅"):
        return "GREEN"
    if line.startswith("❌"):
        return "RED"
    return "OTHER"


# ══════════════════════ 四份 fixture ══════════════════════

def fixture_12(pkg):
    """第 12 项 fixture：Workflow D 前置闸。

    正向：G1/G2/G3 全关 + 查新/裁决证据文件真实落盘 → 必须判绿。
    变异 A：G3（c1_c8_confirmed）= false（闸未关）        → 必须判红。
    变异 B：证据路径指向不存在的文件（登记了假路径）      → 必须判红。
    返回 (state_path_正向, state_path_变异A, state_path_变异B)。
    """
    fd = os.path.join(pkg, "_l2_fixture")
    os.makedirs(fd, exist_ok=True)

    def _mk_state(gate_open, evidence_missing):
        ev = {}
        for k in ("search_report", "verdict_report"):
            fp = os.path.join(fd, "%s_%s.md" % (k, "bad" if evidence_missing else "ok"))
            if not evidence_missing:
                with open(fp, "w", encoding="utf-8") as f:
                    f.write("# L-2 fixture：%s 落盘证据\n" % k)
            ev[k] = fp
        state = {
            "schema_version": "1.2.0",
            "task_id": "T-20261203-A01",
            "phase": 4,
            "gates": {
                "search_3rounds_complete": True,
                "trinity_verdict_pass": True,
                "c1_c8_confirmed": not gate_open,
                "disclosure_gap_scan": False,
                "g5_format_compliant": False,
            },
            "evidence": ev,
            "metrics": {"total_duration_ms": 0, "agent_calls": 0},
        }
        sp = os.path.join(fd, "state_%s.json"
                          % ("mutant_gate" if gate_open else
                             ("mutant_evidence" if evidence_missing else "green")))
        with open(sp, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        return sp

    return _mk_state(False, False), _mk_state(True, False), _mk_state(False, True)


def fixture_13(pkg):
    """第 13 项 fixture：state 模板三处真源一致性。

    正向：真源包原样 → 必须判绿。
    变异：把 docs/architecture.md 模板 JSON 块内的某个 gates 键**改名**，
          使其与代码真源 state_store.STATE_TEMPLATE 不一致 → 必须判红。
    返回 (mutator, )——mutator 是一个零参函数，调用后完成变异。
    """
    arch = os.path.join(pkg, "docs", "architecture.md")
    tpl = load_state_template(pkg)
    gates = list((tpl.get("gates") or {}).keys())

    def _mutate():
        txt = open(arch, encoding="utf-8").read()
        for k in gates:
            anchor = '"%s": false' % k
            if txt.count(anchor) == 1:
                txt = txt.replace(anchor, '"%s_v2": false' % k)
                with open(arch, "w", encoding="utf-8") as f:
                    f.write(txt)
                return k
        raise RuntimeError("architecture.md 中未找到唯一可变异的 gates 键（候选 %s）" % gates)

    return _mutate


def fixture_14(pkg):
    """第 14 项 fixture：routing-log 列契约。

    正向：真源包原样 → 必须判绿。
    变异：在最后一条数据行之后插入一行**列数与表头不齐**的数据行 → 必须判红。
    返回 mutator（零参函数）。
    """
    p = os.path.join(pkg, "docs", "routing-log.md")

    def _mutate():
        lines = open(p, encoding="utf-8").read().split("\n")
        last = None
        for i, ln in enumerate(lines):
            if re.match(r"^\|\s*R-\d{8}-\d{3}\s*\|", ln.strip()):
                last = i
        if last is None:
            raise RuntimeError("routing-log.md 中未找到数据行锚点")
        # 列数刻意少于表头列数 → 触发「数据行列数与表头不一致」
        bad = ("| R-20261203-999 | 2026-12-03T00:00+08:00 | stage_transition | "
               "contradiction-analyst | 0.9 |")
        lines.insert(last + 1, bad)
        with open(p, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    return _mutate


def fixture_15(pkg):
    """第 15 项 fixture：task_id 契约一致性。

    正向：真源包原样 → 必须判绿。
    变异：把**任务包** schema 的 task_id pattern 改成与**信封** schema 不一致
          （收紧字母后缀为纯数字）→ 必须判红（双真源冲突）。
    返回 mutator（零参函数）。
    """
    ap_dir = os.path.join(pkg, "skills", "agent-protocol")
    # 不在源码里硬写 schema 文件名（避免被判据 15 的「消费方扫描」误计入本脚本），
    # 改为在目录内按「除信封外的另一个 schema」定位。
    schemas = sorted(f for f in os.listdir(ap_dir) if f.endswith(".schema.json"))
    env_path = os.path.join(ap_dir, "task_payload" + ".schema.json") \
        if "task_payload" + ".schema.json" in schemas else None
    if env_path is None:
        raise RuntimeError("agent-protocol 目录内未找到任务包 schema")
    pay_path = env_path

    def _mutate():
        env_obj = json.load(open(env_path, encoding="utf-8"))
        pay_obj = json.load(open(pay_path, encoding="utf-8"))
        env_pat = env_obj["properties"]["task_id"]["pattern"]
        pay_pat = pay_obj["properties"]["task_id"]["pattern"]
        # 去掉字母后缀 → 与信封 schema 字面不同（判据 1「双真源冲突」触发）
        new_pat = env_pat.replace("[A-Za-z0-9]", "[0-9]")
        if new_pat == env_pat:
            new_pat = env_pat.replace("{1,8}", "{1,16}")
        if new_pat == env_pat:
            raise RuntimeError("未能构造出与信封不同的 pattern")
        pay_obj["properties"]["task_id"]["pattern"] = new_pat
        with open(pay_path, "w", encoding="utf-8") as f:
            json.dump(pay_obj, f, ensure_ascii=False, indent=2)
        return (env_pat, new_pat)

    return _mutate


# ══════════════════════ 自测主体 ══════════════════════

def _mk_pkg(src=PKG):
    """建一个临时包（复制 PKG_SUBSET），返回 (tmp_root, pkg_path)。

    调用方负责清理。同一根下可再克隆出多个变体包（见 clone_pkg）。
    """
    tmp = tempfile.mkdtemp(prefix="triz-preflight-l2-")
    pkg = os.path.join(tmp, "pkg")
    os.makedirs(pkg, exist_ok=True)
    copy_pkg_subset(src, pkg)
    return tmp, pkg


def _assert(item, label, expect, lines, fails):
    """统一断言：把某一项的实测极性与期望比较，登记失败项。"""
    v = verdict_of(lines.get(item))
    good = (v == expect)
    print("  %s 第%s项·%s → 必须判%s（实得 %s）"
          % ("✅" if good else "❌", item, label,
             "绿" if expect == "GREEN" else "红", v))
    print("     %s" % (lines.get(item) or "(第 %s 项无输出行)" % item))
    if not good:
        fails.append("%s %s 未判%s" % (item, label,
                                       "绿" if expect == "GREEN" else "红"))
    return good


def run_self_test():
    print("🧪 preflight 第 12/13/14/15 项判据能红变异检测"
          "（L-2 · tempdir 复制包，绝不写真源包）\n")
    fails = []

    # 一次性建好「干净基线包」，各变体从它克隆 —— 省掉重复复制（实测 14s → ~4s）
    tmp, base = _mk_pkg()
    try:
        # ── 第 12 项：Workflow D 前置闸 ────────────────────────────
        try:
            pkg12 = clone_pkg(base, os.path.join(tmp, "pkg12"))
            sp_ok, sp_gate, sp_ev = fixture_12(pkg12)
            _assert("12", "正向：G1/G2/G3 全关 + 证据落盘", "GREEN",
                    run_preflight(pkg12, state_path=sp_ok)[1], fails)
            _assert("12", "变异A：G3 未关闭", "RED",
                    run_preflight(pkg12, state_path=sp_gate)[1], fails)
            _assert("12", "变异B：证据路径不存在", "RED",
                    run_preflight(pkg12, state_path=sp_ev)[1], fails)
        except Exception as e:  # noqa: BLE001 —— fixture 失败属 fail-closed，必须判红
            print("  ❌ 第12项 fixture 执行异常：%s" % e)
            fails.append("12 fixture 异常")

        # ── 第 13 项：state 模板三处真源一致性 ────────────────────
        try:
            pkg13 = clone_pkg(base, os.path.join(tmp, "pkg13"))
            _assert("13", "正向：三处真源一致", "GREEN",
                    run_preflight(pkg13)[1], fails)
            key = fixture_13(pkg13)()
            _assert("13", "变异：architecture.md 模板 gates 键改名（%s）" % key, "RED",
                    run_preflight(pkg13)[1], fails)
        except Exception as e:  # noqa: BLE001
            print("  ❌ 第13项 fixture 执行异常：%s" % e)
            fails.append("13 fixture 异常")

        # ── 第 14 项：routing-log 列契约 ─────────────────────────
        try:
            pkg14 = clone_pkg(base, os.path.join(tmp, "pkg14"))
            _assert("14", "正向：表头/数据行/字段声明三者一致", "GREEN",
                    run_preflight(pkg14)[1], fails)
            fixture_14(pkg14)()
            _assert("14", "变异：追加一行列数不齐的数据行", "RED",
                    run_preflight(pkg14)[1], fails)
        except Exception as e:  # noqa: BLE001
            print("  ❌ 第14项 fixture 执行异常：%s" % e)
            fails.append("14 fixture 异常")

        # ── 第 15 项：task_id 契约一致性 ─────────────────────────
        try:
            pkg15 = clone_pkg(base, os.path.join(tmp, "pkg15"))
            _assert("15", "正向：五处 task_id 契约一致", "GREEN",
                    run_preflight(pkg15)[1], fails)
            env_pat, new_pat = fixture_15(pkg15)()
            _assert("15", "变异：任务包 schema pattern 与信封不一致", "RED",
                    run_preflight(pkg15)[1], fails)
        except Exception as e:  # noqa: BLE001
            print("  ❌ 第15项 fixture 执行异常：%s" % e)
            fails.append("15 fixture 异常")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print()
    if fails:
        print("❌ 自测失败 %d 项：%s" % (len(fails), fails))
        print("   → 含义：上述判据被改坏（或变异样本已造不出）——门禁必须转红，不得放过。")
        return 1
    print("✅ 自测全通过（第 12/13/14/15 四项判据 · 4 组正向判绿 + 5 组变异判红，"
          "共 9 组双向断言；全部在 tempdir 内完成）")
    return 0


def main():
    ap = argparse.ArgumentParser(
        description="preflight 第 12/13/14/15 项判据的能红变异检测（L-2）")
    ap.add_argument("--self-test", action="store_true",
                    help="跑判据自测（等价于直接执行；保留该入口以对齐门禁清单形态）")
    ap.add_argument("--json", action="store_true", help="机器可读输出")
    args = ap.parse_args()
    rc = run_self_test()
    return rc


if __name__ == "__main__":
    sys.exit(main())
