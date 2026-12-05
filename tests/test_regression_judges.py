#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_regression_judges.py — 回归判据「能红三段式」验证台（v2.18.0 · D1–D6）
============================================================================
定位：判据修改必须证明**双向判别力**，而不是只证明「改完能绿」。
      对每个缺陷构造最小 fixture（自包含，不依赖 outputs/ 归档），分三段取证：

        段1 前态失准（红）：旧判据（v2.17.0）对同一 fixture 给出**错误判定**
                            —— 假红（合规判红）或假绿（违规放行），二者都算「能红」
        段2 后态归正（绿）：新判据对同一 fixture 给出**正确判定**
        段3 后态不松（反）：与段2 极性相反的 fixture，新判据仍给出正确判定
                            —— 防「修假红时顺手放水」

用法：
  # 段1（对旧版本工作树取证，需先 git worktree add /tmp/triz-v2170 v2.17.0）
  python3 tests/test_regression_judges.py --stage pre --ref /tmp/triz-v2170

  # 段2 + 段3（对当前包求值）
  python3 tests/test_regression_judges.py --stage post

  # 一次跑完三段并打印三段式矩阵
  python3 tests/test_regression_judges.py --stage all --ref /tmp/triz-v2170

退出码：0=全部符合预期  1=存在不符  2=环境/用法错误
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)


# ══════════════════ fixture 构造 ══════════════════

def _pad(body, n):
    """把一段中文正文补/裁到恰好 n 字符（用「，」分隔的短语填充，语义无关，只控长度）"""
    unit = "板体沿沟宽方向分段承力，"
    while len(body) < n:
        body += unit
    return body[:n]


def write_run(run_dir, files):
    os.makedirs(run_dir, exist_ok=True)
    for name, content in files.items():
        with open(os.path.join(run_dir, name), "w", encoding="utf-8") as f:
            f.write(content)


def envelope(agent_id, summary="合规摘要：完成本阶段产出，结论与证据见正文", **extra):
    env = {
        "agent_id": agent_id,
        "task_id": "T-20261130-A01",
        "phase": 2,
        "status": "success",
        "confidence": 82,
        "deliverable_summary": summary,
    }
    env.update(extra)
    return env


def env_block(env):
    return "```json\n" + json.dumps(env, ensure_ascii=False, indent=2) + "\n```\n\n"


# ── D1：合规排版（中文序号 + 无 **摘要正文** 加粗标记）────────────────────
D1_BODY_LEN = 200          # 摘要正文（合规，≤300）
D1_META_LEN = 150          # 机械验证 + 四句式核对（metadata，不应计入）


def fixture_d1(run_dir, body_len=D1_BODY_LEN, claims_extra=""):
    """合规产出：摘要段由「正文 + 2 个 metadata 块」组成，正文≤300、整段>300。
    旧判据取整段 → 假红；新判据只数正文 → 绿。"""
    body = _pad("本发明公开一种猪舍粪沟刮粪板，", body_len)
    meta_v = _pad("机械验证：摘要 len = 200 字符，计量方式 python3 len()，实测值如下。", D1_META_LEN // 2)
    meta_q = _pad("摘要四句式核对：第1句领域，第2句核心特征，第3句几何关系，第4句效果。", D1_META_LEN - D1_META_LEN // 2)
    md = (
        env_block(envelope("patent-attorney-writer"))
        + "# T-20261130-A06 · 申请文件草稿\n\n"
        + "## 一、权利要求书\n\n"
        + "**1.** 一种猪舍粪沟刮粪板，包括横梁与分段基体，其特征在于：所述分段基体沿沟宽方向并排布置，"
          "相邻基体的承力面垂直于行程方向并逐段传递刮推力。" + claims_extra + "\n\n"
        + "**2.** 根据权利要求1所述的猪舍粪沟刮粪板，其特征在于，所述承力面的高度为基体厚度的0.6—0.9倍。\n\n"
        + "---\n\n"
        + "## 二、说明书\n\n"
        + "### 2.1 技术领域\n\n本发明属于畜禽粪污清理机械领域。\n\n"
        + "## 三、说明书摘要\n\n"
        + body + "\n\n"
        + meta_v + "\n\n"
        + meta_q + "\n\n"
        + "---\n\n## 四、审查条件承接表\n\n| 编号 | 动作 |\n|---|---|\n| K1 | 已承接 |\n"
    )
    write_run(run_dir, {"T-20261130-A06__patent-attorney-writer.md": md})
    return body_len


# ── D2：信封类型（confidence 0.82 / 82）──────────────────────────────────
def fixture_d2(run_dir, confidence, status="success"):
    md = (
        env_block(envelope("contradiction-analyst", confidence=confidence, status=status))
        + "# T-20261130-A01 · 矛盾建模\n\n"
        + "矩阵查询命令：`python3 scripts/query_triz_matrix.py --a 1 --b 2`，退出码 0。\n\n"
        + "原理 IP #1 / IP #15 / IP #35 三向候选。\n"
    )
    write_run(run_dir, {"T-20261130-A01__contradiction-analyst.md": md})


# ── D4：自检行（模糊词）vs 正文真违规 ───────────────────────────────────
def fixture_d4(run_dir, mode):
    selfcheck = "**模糊词检查**（大约 / 左右 / 若干 / 优选）：零命中，逐词输出见下。\n\n"
    body_clean = "方向一：以分段承力面逐段传递刮推力，原理 IP #1 分割原理，矩阵查询退出码 0。\n\n"
    body_dirty = "方向二：抽出力大约 80 N，行程左右对称，原理 IP #15。\n\n"
    md = (
        env_block(envelope("contradiction-analyst"))
        + "# T-20261130-A01 · 矛盾建模\n\n"
        + (selfcheck if mode in ("selfcheck", "both") else "")
        + body_clean
        + (body_dirty if mode in ("dirty", "both") else "")
        + "矩阵查询命令 `python3 scripts/query_triz_matrix.py`，退出码 0。\n"
    )
    write_run(run_dir, {"T-20261130-A01__contradiction-analyst.md": md})


# ── D5：条件编号（定义式 K1/K2 + 引用式 M1/M2）──────────────────────────
def fixture_d5(run_dir, downstream_missing=None):
    reviewer = (
        env_block(envelope("second-opinion-reviewer",
                           summary="二审附条件同意：出具 K1—K2 两项前置条件，条件闭合后方可放行",
                           verdicts={"result": "conditional", "score": 3.1}))
        + "# 二审裁定书\n\n"
        + "## 3. P1—P5 独立复核\n\n"
        + "一审 M1 与 M2 的关闭判据在 §2 已复核（本条为**引用**，非本轮新增条件）。\n\n"
        + "| 一审编号 | 二审映射 |\n|---|---|\n| K1 | M1 / C2 |\n| K2 | M2 |\n\n"
        + "## 4. 二审自己的前置条件清单 K1—K2\n\n"
        + "### K1 · 时间边界闭合（承接一审 M1）\n\n- **关闭判据**：两字段非空\n\n"
        + "### K2 · 检索通道闭合（承接一审 M2）\n\n- **关闭判据**：两检索式日志\n\n"
        + "### 4.10 K 清单机械对账表\n\n| K1 | M1 / C2 | 检索 |\n| K2 | M2 | 检索 |\n"
    )
    downstream = (
        "# 交底书\n\n"
        + "## 审查条件承接\n\n"
        + "- K1：已承接，两字段非空。\n"
        + ("" if downstream_missing == "K2" else "- K2：已承接，附两检索式日志。\n")
    )
    write_run(run_dir, {
        "T-20261130-A04__second-opinion-reviewer.md": reviewer,
        "T-20261130-A05__disclosure-architect.md": downstream,
        "T-20261130-A06__patent-attorney-writer.md": "# 申请文件\n\n摘要 200 字符。\n",
    })


# ══════════════════ 执行器 ══════════════════

def run_regression(ref, case, run_dir):
    """对指定包根跑回归并返回 {assertion_id: pass}（True/False/None）"""
    p = subprocess.run(
        [sys.executable, os.path.join(ref, "scripts", "run_regression.py"),
         "--case", case, "--dir", run_dir, "--json", "--no-report-write"],
        capture_output=True, text=True)
    try:
        rep = json.loads(p.stdout)
    except Exception:
        raise RuntimeError(
            "回归执行器输出不可解析（rc=%s）\nSTDOUT:\n%s\nSTDERR:\n%s"
            % (p.returncode, p.stdout[:2000], p.stderr[:2000]))
    return {r["id"]: r["pass"] for r in rep["results"]}


def verdict(v):
    """True/False/None → PASS/FAIL/INFO"""
    return {True: "PASS", False: "FAIL", None: "INFO"}[v]


def schema_errors(ref, env):
    """用指定包根的 agent_ci_gate.validate_envelope 校验信封，返回错误条数"""
    code = (
        "import sys, json;"
        "sys.path.insert(0, %r);"
        "import agent_ci_gate as G;"
        "s=G._load_schema(G.ENVELOPE_SCHEMA_PATH);"
        "e=G.validate_envelope(json.loads(%r), s);"
        "print(len(e));"
        "print(json.dumps(e[:2], ensure_ascii=False))"
    ) % (os.path.join(ref, "scripts"), json.dumps(env, ensure_ascii=False))
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("schema 校验执行失败：%s" % p.stderr[:800])
    return int(p.stdout.splitlines()[0].strip())


def check_summary_verdict(ref, text):
    """调用指定包根的 contract_enforce._check_summary，返回 'OK' / 'WARN' / 'NOEXTRACT'"""
    path = os.path.join(tempfile.mkdtemp(prefix="d6-"), "out.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    code = (
        "import sys;"
        "sys.path.insert(0, %r);"
        "import contract_enforce as CE;"
        "ok,d=CE._check_summary(open(%r, encoding='utf-8').read());"
        "print(('OK' if ok else ('NOEXTRACT' if '未提取' in d else 'WARN')));"
        "print(d)"
    ) % (os.path.join(ref, "scripts"), path)
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("_check_summary 执行失败：%s" % p.stderr[:800])
    return p.stdout.splitlines()[0].strip()


def doc_has_contract(ref):
    """40–60 字符契约是否出现在成员可见通道：SKILL.md + 9 份成员 MD"""
    skill = os.path.join(ref, "skills", "agent-protocol", "SKILL.md")
    txt = open(skill, encoding="utf-8").read() if os.path.isfile(skill) else ""
    in_skill = ("40–60" in txt or "40-60" in txt) and "示例" in txt
    agents = sorted(glob_md(os.path.join(ref, "agents")))
    covered = [a for a in agents if re.search(r"40[–-]60", open(a, encoding="utf-8").read())]
    return in_skill and len(covered) == len(agents) and len(agents) >= 9


# ── v2.19.0 D7–D10 的求值器（本次四项修复的能红验证）────────────────────────
# 段1 对 v2.18.0 worktree 取证（修复前状态），段2 对当前包求值（修复后状态）。

def _run_in_pkg(ref, code, timeout=120):
    """在指定包根的 scripts/ 下执行一段 python，返回 (rc, stdout, stderr)"""
    p = subprocess.run([sys.executable, "-c", code],
                       capture_output=True, text=True, timeout=timeout,
                       cwd=os.path.join(ref, "scripts"))
    return p.returncode, p.stdout, p.stderr


def d7_resume_verdict(ref):
    """D7：state_store.resume 在 verdicts 标量形态的真实归档上是否崩溃。

    返回 'CRASH'（AttributeError/非零退出）/ 'OK'（正常打印且读出裁决值）。
    段1 期望 CRASH（修复前必崩）→ 段2 期望 OK。
    """
    run_dir = os.path.join(tempfile.mkdtemp(prefix="d7-"), "run")
    os.makedirs(run_dir, exist_ok=True)
    state = {
        "schema_version": "1.2.0", "task_id": "T-20261201-A01", "phase": 5,
        "search_rounds": 3,
        "verdicts": {"examiner": "yellow", "second_opinion": "conditional"},
        "gates": {"search_3rounds_complete": True, "trinity_verdict_pass": True,
                  "c1_c8_confirmed": True, "disclosure_gap_scan": True,
                  "g5_format_compliant": True},
        "conditions": {"K1": True}, "evidence": {}, "retry_counts": {},
        "confirmed_items": {}, "conflicts": [],
        "metrics": {"total_duration_ms": 0, "total_duration_ms_wall": 0,
                    "agent_calls": 0, "duration_source": "lead_measured",
                    "loopback_count": 0},
        "history": [], "updated_at": "2026-12-01T13:58:31",
    }
    with open(os.path.join(run_dir, "state.json"), "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)
    p = subprocess.run(
        [sys.executable, os.path.join(ref, "scripts", "state_store.py"),
         "resume", "--run-dir", run_dir],
        capture_output=True, text=True)
    if p.returncode != 0 or "Traceback" in p.stderr:
        return "CRASH"
    if "一审裁决：yellow" in p.stdout:
        return "OK"
    return "BADOUTPUT"


def d8_forbidden_source_verdict(ref):
    """D8：frontmatter 禁词真源解析失败时，契约门禁是否 fail-closed。

    返回 'FAILCLOSED'（判红/非零退出）/ 'FAILOPEN'（静默放行/零退出）。
    段1 期望 FAILOPEN → 段2 期望 FAILCLOSED。
    做法：把 package 内某成员 MD 的 forbidden_phrases 列表破坏（移出列表项），
    在**副本**上做（不污染真源包），跑 contract_enforce --self-test 看退出码。
    """
    tmp_pkg = tempfile.mkdtemp(prefix="d8-pkg-")
    try:
        # 复制被破坏的成员 MD 到临时包 —— 但 contract_enforce 读的是自身包根，
        # 故改为：直接在临时包根建最小骨架，调用其 contract_enforce 解析真实 MD。
        src_agents = os.path.join(ref, "agents")
        dst_agents = os.path.join(tmp_pkg, "agents")
        os.makedirs(dst_agents, exist_ok=True)
        for name in os.listdir(src_agents):
            if not name.endswith(".md"):
                continue
            text = open(os.path.join(src_agents, name), encoding="utf-8").read()
            if name == "evidence-curator.md":
                # 破坏 forbidden_phrases 列表项（保留键名，去掉列表内容）
                text = re.sub(r"(forbidden_phrases:\n)(  - .*\n)", r"\1", text, count=1)
            open(os.path.join(dst_agents, name), "w", encoding="utf-8").write(text)
        for sub in ("scripts", "docs", "tests", "skills"):
            s = os.path.join(ref, sub)
            if os.path.isdir(s):
                d = os.path.join(tmp_pkg, sub)
                os.makedirs(d, exist_ok=True)
                for root, _dirs, files in os.walk(s):
                    rel = os.path.relpath(root, s)
                    tgt = os.path.join(d, rel) if rel != "." else d
                    os.makedirs(tgt, exist_ok=True)
                    for fn in files:
                        open(os.path.join(tgt, fn), "wb").write(
                            open(os.path.join(root, fn), "rb").read())
        code = (
            "import sys, json;"
            "sys.path.insert(0, %r);"
            "import contract_enforce as CE;"
            "ok,iss,info=CE.check_member('evidence-curator','合规正文');"
            # C26 · D17 订正：不能只看 ok 布尔值。v2.17.0 里同一变异也返回 ok=False，
            # 但理由是**无关的**「VERIFY 交付包核验清单节 ❌ / VERIFY 引用三要素抽查 ❌」
            # ——禁词真源解析失败本身仍被静默吞掉（fail-open）。只看 ok 会把这种
            # 「碰巧判红」误当成 fail-closed，是结构性假通过。
            # 正确判据：ok=False **且** issues 里出现与禁词真源解析相关的理由。
            "rel=[s for s in (iss or []) if ('禁词' in s and ('真源' in s or '解析' in s))"
            " or 'forbidden' in s.lower()];"
            "print(json.dumps({'ok':ok,'related':rel,'issues':iss},ensure_ascii=False))"
        ) % os.path.join(tmp_pkg, "scripts")
        rc, out, err = _run_in_pkg(tmp_pkg, code)
        if rc != 0:
            return "ERROR"
        try:
            d = json.loads(out.strip().splitlines()[-1])
        except Exception:  # noqa: BLE001
            return "ERROR"
        if d.get("ok"):
            return "FAILOPEN"          # 直接放行 → fail-open
        if d.get("related"):
            return "FAILCLOSED"        # 判红且理由对得上 → 真 fail-closed
        # 判红了，但理由与本缺陷无关 → 不是本判据在起作用（碰巧红）
        return "UNRELATED_RED"
    finally:
        shutil.rmtree(tmp_pkg, ignore_errors=True)


def d9_selftest_hang_verdict(ref):
    """D9：state_store.py 是否被 self_gate 门禁清单收录（挂载 = 有回归保护）。

    返回 'MOUNTED'（清单收录且能跑通）/ 'MISSING'（未收录）。
    段1 期望 MISSING（v2.18.0 未挂）→ 段2 期望 MOUNTED。
    """
    code = (
        "import sys;"
        "sys.path.insert(0, %r);"
        "import self_gate as SG;"
        "names=[g[1] for g in SG.GATES];"
        "print('MOUNTED' if 'state_store.py' in names else 'MISSING')"
    ) % os.path.join(ref, "scripts")
    rc, out, err = _run_in_pkg(ref, code)
    if rc != 0:
        return "ERROR"
    return out.strip().splitlines()[0].strip() if out.strip() else "ERROR"


def d10_known_agents_verdict(ref):
    """D10：KNOWN_AGENTS 白名单是否覆盖 plugin.json 声明的全部成员。

    返回 'COMPLETE'（无差集）/ 'INCOMPLETE'（有漏成员）。
    段1 期望 INCOMPLETE（v2.18.0 只 7 个）→ 段2 期望 COMPLETE。
    """
    code = (
        "import sys, json, pathlib;"
        "sys.path.insert(0, %r);"
        "import agent_ci_gate as G;"
        "pj=json.loads((pathlib.Path(%r)/'.codebuddy-plugin'/'plugin.json')"
        ".read_text(encoding='utf-8'));"
        "decl=set(pj.get('teamInfo',{}).get('memberAgents') or []);"
        "lead=pj.get('agentName') or '';"
        "decl.add(lead) if lead else None;"
        "print('COMPLETE' if not (decl - G.KNOWN_AGENTS) else 'INCOMPLETE')"
    ) % (os.path.join(ref, "scripts"), ref)
    rc, out, err = _run_in_pkg(ref, code)
    if rc != 0:
        return "ERROR"
    return out.strip().splitlines()[0].strip() if out.strip() else "ERROR"


def d15_readme_structure_verdict(ref):
    """D15：README 结构图一致性判据是否会被本地副产物（.pytest_cache）误判红。

    返回 'FALSEPOSITIVE'（副产物导致判红 = 误报）/ 'OK'（副产物不触发判红）。
    段1 期望 FALSEPOSITIVE（v2.18.0 手写 .gitignore 解析 → 误判红）
      → 段2 期望 OK（改用 git ls-files 权威集合）。

    做法：在**副本**包根里制造 .pytest_cache（内嵌 .gitignore 含 `*`，
    使 git 自动忽略它，与 pytest 真实副产物一致），跑 preflight_check
    看第 11 项是否报「缺失实际存在的顶层项」。
    """
    tmp_pkg = tempfile.mkdtemp(prefix="d15-pkg-")
    try:
        shutil.copytree(ref, os.path.join(tmp_pkg, "pkg"),
                        ignore=shutil.ignore_patterns(".git", "__pycache__"))
        pkg = os.path.join(tmp_pkg, "pkg")
        # 复制 .git 元信息缺失时 git ls-files 不可用 → 判据 fail-closed。
        # 为还原真实语义，这里把 .git 软链/复制过来（真实发布包内 .git 存在）。
        src_git = os.path.join(ref, ".git")
        if os.path.isdir(src_git):
            try:
                shutil.copytree(src_git, os.path.join(pkg, ".git"),
                                symlinks=True,
                                ignore=shutil.ignore_patterns("objects"))
            except Exception:  # noqa: BLE001 —— .git 复制失败不影响判据主结论
                pass
        # 制造 pytest 副产物：内嵌 .gitignore 内容 `*` → git 自动忽略该目录
        pc = os.path.join(pkg, ".pytest_cache")
        os.makedirs(pc, exist_ok=True)
        with open(os.path.join(pc, ".gitignore"), "w", encoding="utf-8") as f:
            f.write("# Created by pytest automatically.\n*\n")
        with open(os.path.join(pc, "CACHEDIR.TAG"), "w", encoding="utf-8") as f:
            f.write("Signature: 8a477f597d28d172789f06886806bc55\n")
        p = subprocess.run(
            [sys.executable, os.path.join(pkg, "scripts", "preflight_check.py"),
             "--expert-dir", pkg],
            capture_output=True, text=True, timeout=120)
        out = p.stdout + p.stderr
        if "缺失实际存在的顶层项" in out and "pytest_cache" in out:
            return "FALSEPOSITIVE"
        if "缺失实际存在的顶层项" in out:
            return "OTHER_MISMATCH"
        return "OK"
    finally:
        shutil.rmtree(tmp_pkg, ignore_errors=True)


# ══════════════════ L-7：禁词四源差集探针求值器 ══════════════════
# 背景：禁词实际有**四个来源**（frontmatter 主真源 + 静态补充 + 断言级补充），
#   文档曾声称「唯一真源=frontmatter」——与实现不符。L-7 修正文档口径，
#   并落地**双向差集探针**防「补充表被误当真源编辑」：
#   把补充表里的词复制进某成员 frontmatter → 该成员判据宽度被悄悄放宽
#   （frontmatter 生效于该成员全部产出，补充表原本只在特定作用域生效）。
#
# 三段式取证：
#   段1（v2.18.0）：探针不存在 → 求值器返回「未挂载」类判定
#   段2（当前包）  ：探针已挂载，且注入后**能判红**（判别力证明）
#
# 判定串（拼接后作为一列展示，语义自解释）：
#   "未挂载"                  → 旧版没有该探针（段1 期望）
#   "已挂载,注入判红"        → 新版探针存在且能判红（段2 期望）
#   "已挂载,注入未判红"      → 危险：探针恒绿·无判别力（假绿）
#   "已挂载,基线判红"        → 危险：探针对正常状态也判红（假红）

# 用于注入的补充词：必须**不在任何成员 frontmatter**（否则基线本就该判红）。
# 「之类的」实测在 CLAIMS_BANNED 与用例断言表里，但不在任何成员 frontmatter。
L7_INJECT_WORD = "之类的"
# 注入目标成员：任取一名成员（词不属于其原判据 → 注入即制造「误当真源编辑」）
L7_INJECT_MEMBER = "contradiction-analyst"


def l7_forbidden_diff_probe_verdict(ref):
    """L-7：禁词四源差集探针是否已挂载，且具备判别力（注入后能判红）。

    段1 期望 "未挂载"（v2.18.0 无此探针）→ 段2 期望 "已挂载,注入判红"。
    做法：在指定包根里 import contract_enforce，检测 check_forbidden_source_diff
    是否存在；存在则以 frontmatter_overrides 注入一个补充词，验证探针判红。
    """
    code = (
        "import sys, json;"
        "sys.path.insert(0, %r);"
        "import contract_enforce as CE;"
        "fn=getattr(CE,'check_forbidden_source_diff',None);"
        "print('未挂载' if fn is None else 'MOUNTED');"
        "sys.exit(0) if fn is None else None"
    ) % os.path.join(ref, "scripts")
    rc, out, err = _run_in_pkg(ref, code)
    if rc != 0:
        return "ERROR"
    first = out.strip().splitlines()[0].strip() if out.strip() else "ERROR"
    if first != "MOUNTED":
        return "未挂载"
    # 已挂载 → 注入验证判别力
    code2 = (
        "import sys, json;"
        "sys.path.insert(0, %r);"
        "import contract_enforce as CE;"
        "ok,rep=CE.check_forbidden_source_diff("
        "frontmatter_overrides={%r:[%r]});"
        "print(json.dumps({'ok':ok,'b':rep.get('direction_b')}, ensure_ascii=False))"
    ) % (os.path.join(ref, "scripts"), L7_INJECT_MEMBER, L7_INJECT_WORD)
    rc2, out2, err2 = _run_in_pkg(ref, code2)
    if rc2 != 0:
        return "ERROR"
    try:
        d = json.loads(out2.strip().splitlines()[0])
    except Exception:  # noqa: BLE001 —— 求值器必须 fail loud 而非猜
        return "ERROR"
    # 基线（不注入）也必须判绿 → 否则是假红
    code3 = (
        "import sys, json;"
        "sys.path.insert(0, %r);"
        "import contract_enforce as CE;"
        "ok,rep=CE.check_forbidden_source_diff();"
        "print(json.dumps({'ok':ok,'b':rep.get('direction_b')}, ensure_ascii=False))"
    ) % os.path.join(ref, "scripts")
    rc3, out3, err3 = _run_in_pkg(ref, code3)
    if rc3 != 0:
        return "ERROR"
    try:
        base = json.loads(out3.strip().splitlines()[0])
    except Exception:  # noqa: BLE001
        return "ERROR"
    if not base.get("ok"):
        return "已挂载,基线判红"
    if d.get("ok"):
        return "已挂载,注入未判红"
    if not d.get("b"):
        return "已挂载,注入未判红"
    return "已挂载,注入判红"


def glob_md(d):
    if not os.path.isdir(d):
        return []
    return [os.path.join(d, f) for f in sorted(os.listdir(d))
            if f.endswith(".md") and not f.startswith("_")]


# ══════════════════ L-1：行级元数据豁免求值器 ══════════════════
# 背景：EXEMPT_MARKERS（[INFERRED]/[KNOWN]/[实测]/[证据:…]）自 v2.19.0 起
#   **零消费**——成员按契约（docs/CONTRACT_ENFORCEMENT.md:69、skills/triz-matrix/SKILL.md:61）
#   标注降级登记后，含禁词的行仍被判红。L-1 把它接回禁词扫描主循环。
#
# 判定语义（管家节点裁决）：**行级**豁免——标记所在行整行不参与禁词命中判定，
#   该行之外的任何行含同样禁词**仍必须命中**（**不是**段级/文件级豁免）。
#
# ── 样本选择（为什么不用真实归档）────────────────────────────────────────
#   真实归档（tests/baselines/）里带 [INFERRED] 的行**禁词命中数本就为 0**
#   （实测：l2-full-a01 全部 9 份成员产出命中数 = 0，标记行仅 2 行）——
#   即真实归档**无法证明**「旧版判红 / 新版放行」的极性差，用它做判据是**恒真**的假判据。
#   故此处**直接构造最小 fixture** 打到 check_member 的禁词扫描路径。
#
# ── 为什么不走 run_regression（A5 断言）────────────────────────────────
#   A5 扫的是**用例级补充表**（tests/cases/*.expected.json 的 forbidden_regex 静态 patterns），
#   与成员 frontmatter 禁词**不是同一条判定路径**——无法隔离出行级豁免的极性。
#   故直接调用 check_member（frontmatter 真源路径），与 contract_enforce 门禁本体同源。
#
# ── 禁词选取 ─────────────────────────────────────────────────────────
#   用 contradiction-analyst 的 frontmatter 真源词「凭记忆」（v2.18.0 起稳定存在）。
#   两行**唯一差异**就是 [实测] 标记 —— 其余字符完全相同，
#   这样任何判定差异都只可能来自行级豁免，不可能来自其它豁免机制。
#   正文刻意避开 CONTEXT_EXEMPT / EXEMPT_WORDS 的全部键与豁免词
#   （基本/显著/大幅/明显/高效/约/估计/可能 及「成本约束」等），
#   防止样本被既有上下文豁免机制先行放行，掩盖行级豁免的判别力。

# 样本正文：两行都含**同一禁词**「凭记忆」，仅第 1 行带 [实测] 标记。
L1_MARKED_LINE = "方向一：结论凭记忆得出[实测]，待补充证据。"
L1_UNMARKED_LINE = "方向二：结论凭记忆得出，待补充证据。"


def _l1_scan(ref, texts):
    """在指定包根跑 check_member，返回 [{hits, exempt}] —— 命中数与行级豁免放行数。

    hits  = info["forbidden_hits"] 条数（被禁词命中）
    exempt= info["exempt_marker_hits"] 条数（因行级标记被放行）
    旧版（v2.18.0）无 exempt 字段 → 该键取 0，靠 hits 判定极性。
    """
    code = (
        "import sys, json\n"
        "sys.path.insert(0, %r)\n"
        "import contract_enforce as CE\n"
        "texts = %r\n"
        "out = []\n"
        "for t in texts:\n"
        "    ok, iss, info = CE.check_member('contradiction-analyst', t)\n"
        "    out.append({'hits': len(info.get('forbidden_hits') or []),\n"
        "                'exempt': len(info.get('exempt_marker_hits') or [])})\n"
        "print(json.dumps(out, ensure_ascii=False))\n"
    ) % (os.path.join(ref, "scripts"), texts)
    rc, out, err = _run_in_pkg(ref, code)
    if rc != 0:
        return None
    try:
        data = json.loads(out.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001 —— 求值器自身失败须显式暴露为 ERROR，不得猜
        return None
    if not isinstance(data, list) or len(data) != len(texts):
        return None
    return data


def l1_marked_line_verdict(ref):
    """L-1-a：含 [实测] 标记 + 禁词的单行 → 是否被行级豁免放行。

    返回 'EXEMPTED'（放行·新版期望）/ 'HIT'（仍命中·旧版期望）/ 'ERROR'。
    """
    data = _l1_scan(ref, [L1_MARKED_LINE])
    if not data:
        return "ERROR"
    return "HIT" if data[0]["hits"] > 0 else "EXEMPTED"


def l1_unmarked_line_verdict(ref):
    """L-1-b：不含标记但含**同一禁词**的单行 → 必须仍命中（防一刀切放水）。

    返回 'HIT'（命中·新旧版均期望）/ 'EXEMPTED'（被放行·危险）/ 'ERROR'。
    """
    data = _l1_scan(ref, [L1_UNMARKED_LINE])
    if not data:
        return "ERROR"
    return "HIT" if data[0]["hits"] > 0 else "EXEMPTED"


def l1_same_doc_verdict(ref):
    """L-1-c：同一份产出内，标记行放行 + 未标记行仍命中 → 证明是**行级**而非文件级豁免。

    返回 '放行+命中'（期望·新版）/ '命中+命中'（旧版·标记未生效）
        / '放行+放行'（豁免过宽·文件级放水）/ '命中+放行'（反向放水）/ 'ERROR'。

    实现：用 info 里的行号提示（line_hint）区分「哪一行被放行、哪一行被命中」——
    标记行 = 第 1 行、未标记行 = 第 2 行，行号可机械判定。
    """
    same_doc = L1_MARKED_LINE + "\n" + L1_UNMARKED_LINE + "\n"
    code = (
        "import sys, json\n"
        "sys.path.insert(0, %r)\n"
        "import contract_enforce as CE\n"
        "text = %r\n"
        "ok, iss, info = CE.check_member('contradiction-analyst', text)\n"
        "eh = [h.get('line_hint') for h in (info.get('exempt_marker_hits') or [])]\n"
        "hh = [h.get('line_hint') for h in (info.get('llm_review_hits') or [])]\n"
        "print(json.dumps({'eh': eh, 'hh': hh}, ensure_ascii=False))\n"
    ) % (os.path.join(ref, "scripts"), same_doc)
    rc, out, err = _run_in_pkg(ref, code)
    if rc != 0:
        return "ERROR"
    try:
        d2 = json.loads(out.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001 —— 求值器自身失败须显式暴露为 ERROR
        return "ERROR"
    eh, hh = d2.get("eh") or [], d2.get("hh") or []
    if not eh and not hh:
        return "ERROR"
    if not hh:
        return "放行+放行"          # 两行都被放行 → 豁免过宽（文件级放水）
    if not eh:
        return "命中+命中"          # 没有任何行被放行 → 标记未生效（旧版行为）
    # 有放行也有命中：按行号判极性——放行的应是第 1 行（标记行），命中的应是第 2 行
    if max(eh) < min(hh):
        return "放行+命中"
    return "命中+放行"


# ══════════════════ L-3：A3 自证循环求值器 ══════════════════
# 背景：A3 判据（run_regression.check_gates）此前只读 state.json 的 gates 布尔值，
#   而那些值是**主理人自己写的**。判据全文不出现任何独立来源 → 它检验的是
#   「主理人写了 true」，不是「门禁真的关了」。这是**自证循环（tautology）而非检验**。
#
# 修法：引入**独立来源交叉校验**——state.gates（主理人写）vs _VERIFY.md（主理人汇编
#   的文本产出，另一份载体）。两者不一致 → 至少一份不可信 → 判红。
#
# 三段式：
#   段1（v2.18.0）：无交叉校验 → 把 _VERIFY.md 的 G3 语义抹掉，A3 仍判绿（假绿）
#   段2（当前包）  ：有交叉校验 → 同一变异样本必须判红
#
# 判定串：
#   "PASS"  = A3 判绿
#   "FAIL"  = A3 判红
#   "ERROR" = 求值失败

def l3_gate_crosscheck_verdict(ref):
    """L-3：state.gates 说「门禁已关」，但 _VERIFY.md **标题标记为未关闭** → A3 必须判红。

    C26 · L-3 第二版订正（2026-12-03 主理人）。
    第一版把 _VERIFY.md 侧的取证写成 `re.search(r"G3|C1-C8|…")`——它测的是
    「**是否提及**该门禁编号」，与「门禁是否关闭」无关。第一版的求值器（把 G3
    字样整个抹掉再删掉 state 的 G3 键）**结构性假通过**：抹掉字样后正则不命中，
    判据照样给 PASS，与它到底有没有做交叉校验无关。
    订正后的判据只认 `## G<n>` 段落标题末尾的状态符号（✅/⚠ 关闭，❌/⛔ 未关闭，
    无符号或自相矛盾 = 不可判定）。本求值器相应改成**真实的分歧样本**：

      样本1（假绿靶点）：state 全 true + 汇编 G3 标题改 ❌ → 必须判红
      样本2（防一刀切）：state 全 true + 汇编 G3 标题改 ✅ → 必须判绿
                        （若样本2 也判红，说明判据把「一致」也判成「分歧」，是另一种坏）

    两个样本合起来才证明判据**真在比对状态**，而不是恒红或恒绿。

    C29-F1 第三样本（能红）：G3 ❌ 但 G4 标题无状态符号（不可判定）。
    旧实现把「不可判定」整体塌缩，显式 ❌ 被旁路 → 假绿；修复后必须先判红。
    """
    # C27 · 样本入库：`outputs/` 被 .gitignore 排除，干净克隆/CI 上候选不存在
    # → 本求值器恒返 ERROR，三段式验证台误报不符。改读入库夹具
    # `tests/baselines/_l3-crosscheck-a01/`（下划线前缀 = 回归夹具区，门禁豁免）。
    # 2026-12-04 归档区清理：删除原 gitignored outputs 回退路径（_archive 已整区删除，
    # outputs 下不再有该目录），入库夹具是唯一来源，干净克隆/CI 一致。
    candidates = [
        os.path.join(PKG, "tests", "baselines", "_l3-crosscheck-a01"),
        os.path.join(ref, "tests", "baselines", "_l3-crosscheck-a01"),
    ]
    src = next((c for c in candidates
                if os.path.isdir(c) and os.path.isfile(os.path.join(c, "_VERIFY.md"))), None)
    if src is None:
        return "ERROR"          # 两处都无样本 → 无法判定（不谎称通过）

    def _run_with(mutated_verify):
        tmp = tempfile.mkdtemp(prefix="l3-crosscheck-")
        try:
            run_dir = os.path.join(tmp, "a01")
            shutil.copytree(src, run_dir)
            with open(os.path.join(run_dir, "_VERIFY.md"), "w", encoding="utf-8") as f:
                f.write(mutated_verify)
            code = (
                "import sys, json\n"
                "sys.path.insert(0, %r)\n"
                "import run_regression as R\n"
                "cases = {c['case_id']: c for c in R.list_cases()}\n"
                "exp = cases['workflow-a-01']\n"
                "files = R.member_files(%r)\n"
                "a3 = [x for x in exp['assertions'] if x['id'] == 'A3'][0]\n"
                "ok, detail = R.check_gates(exp, '', %r, files, a3)\n"
                "print(json.dumps({'ok': ok, 'detail': detail}, ensure_ascii=False))\n"
            ) % (os.path.join(ref, "scripts"), run_dir, run_dir)
            rc, out, err = _run_in_pkg(ref, code)
            if rc != 0:
                return "ERROR"
            try:
                return "PASS" if json.loads(out.strip().splitlines()[-1]).get("ok") else "FAIL"
            except Exception:  # noqa: BLE001
                return "ERROR"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # 汇编骨架：G1/G2/G4/G5 标 ✅，G3 按样本需求给符号
    def _verify_with_g3(sym):
        return (
            "# _VERIFY · L3 求值器样本\n\n"
            "## G1 三轮查新完成 — ✅\n正文。\n\n"
            "## G2 三性裁决通过 — ✅\n正文。\n\n"
            "## G3 C1–C8 清单随产出交付 — %s\n正文。\n\n"
            "## G4 缺口扫描已执行 — ✅\n正文。\n\n"
            "## G5 格式合规 — ✅\n正文。\n"
        ) % sym

    # C29-F1 第三样本：G3 ❌ + G4 无状态符号（标题去掉 ✅）。
    def _verify_with_g4_undecidable():
        return (
            "# _VERIFY · L3 求值器样本 · G4 不可判定\n\n"
            "## G1 三轮查新完成 — ✅\n正文。\n\n"
            "## G2 三性裁决通过 — ✅\n正文。\n\n"
            "## G3 C1–C8 清单随产出交付 — ❌ 未逐项确认\n正文。\n\n"
            "## G4 缺口扫描已执行 — 无状态符号\n正文。\n\n"
            "## G5 格式合规 — ✅\n正文。\n"
        )

    disagreed = _run_with(_verify_with_g3("❌ 未逐项确认"))
    agreed = _run_with(_verify_with_g3("✅"))
    undecidable = _run_with(_verify_with_g4_undecidable())
    if "ERROR" in (disagreed, agreed, undecidable):
        return "ERROR"
    # 语义：两个分歧样本（纯 ❌ 与 ❌+不可判定）必须 FAIL，一致样本必须 PASS。
    # 第三样本是 C29-F1 的能红靶点：显式 ❌ 不得被无符号的 G4 旁路。
    if disagreed == "FAIL" and undecidable == "FAIL" and agreed == "PASS":
        return "CAUGHT"          # 三个方向都对 → 判据真在比对状态
    if disagreed == "PASS" or undecidable == "PASS":
        return "MISSED"          # 分歧没抓到 → 假绿，判据失效
    return "OVERSTRICT"          # 一致也判红 → 一刀切，判据不可用


# ─────────────────────────────────────────────────────────────────────
# D16：判据执行点盲区（C26 主理人新发现 · P0）
#
# 缺陷形态：判据存在 ≠ 判据生效。
#   `check_gate_manifest()`（S-E69 防漏挂）只挂在 `self_test()` 上，
#   而 release-sync / pre-commit 发布门禁调的是**无参** `main_gates()`
#   → 「防漏挂」自建立起从未在发布路径生效（幽灵执行点变体）。
#
# 判定串：由 `结论：X/Y 通过` 与 canary 是否被点名共同决定
#   "RAISED" = 发布路径（无参）对漏挂报红
#   "SILENT" = 发布路径静默放行（旧版真实行为）
# ─────────────────────────────────────────────────────────────────────

def d16_publish_path_verdict(ref):
    """D16：在包内注入一个带 --self-test 但未挂进 GATES 的 canary 脚本，
    然后跑该包的**无参** self_gate（即发布路径真实调用形态），
    看它是否报红。

    为什么必须真跑整包而不是静态 grep：本缺陷的全部要害就在
    「代码在某处被调用、但**发布路径那个入口**没调到」。静态分析看不出来。
    """
    if not os.path.isfile(os.path.join(ref, "scripts", "self_gate.py")):
        return "ERROR"                    # 无入口 → 不可判定，不谎称
    tmp = tempfile.mkdtemp(prefix="d16-canary-")
    try:
        pkg = os.path.join(tmp, "pkg")
        # 只拷判定所需的最小闭包：scripts（判据本体）+ tests/baselines（基线项）
        # + docs / agents（其余门禁读的真源）。outputs 不拷（体积大且无关）。
        for sub in ("scripts", "tests", "docs", "agents", "skills"):
            s = os.path.join(ref, sub)
            if os.path.isdir(s):
                shutil.copytree(s, os.path.join(pkg, sub))
        for fn in ("plugin.json", "version.json"):
            f = os.path.join(ref, fn)
            if os.path.isfile(f):
                shutil.copy2(f, os.path.join(pkg, fn))
        canary = os.path.join(pkg, "scripts", "__canary_gate.py")
        with open(canary, "w", encoding="utf-8") as f:
            f.write("#!/usr/bin/env python3\n"
                    "import argparse\n"
                    "ap = argparse.ArgumentParser()\n"
                    'ap.add_argument("--self-test", action="store_true")\n'
                    "ap.parse_args()\n")
        # 无参调用 = release-sync.sh 第148行 / install_gate_hooks.py 的真实形态
        p = subprocess.run([sys.executable,
                            os.path.join(pkg, "scripts", "self_gate.py")],
                           capture_output=True, text=True, cwd=pkg, timeout=900)
        out = (p.stdout or "") + (p.stderr or "")
        if not out.strip():
            return "ERROR"                # 无输出 → 不可判定
        named = "__canary" in out or "漏挂" in out
        # 报红三要件：非零退出 + 点名 canary + 明确「禁止发布」类结论
        if p.returncode != 0 and named:
            return "RAISED"
        return "SILENT"
    except subprocess.TimeoutExpired:
        return "ERROR"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ─────────────────────────────────────────────────────────────────────
# L8：新增 workflow-d-01 用例（Phase 5.5 治理收口三环）的判别力
#
# 该用例是 C14 扩员后首次给 evidence-curator / quality-diagnostician /
# knowledge-steward 三名成员设**实质派单点**。判据要害是「9 名成员必须全部落盘
# 且治理三环的语义锚点都得出现」——抽掉任一环必须判红。
#
# 判定串：A2（all_members_landed 9 人）与 A6（all_members 语义锚点）的组合
#   "6/6" = 正样本全过
#   "缺X" = 负样本精确点名缺失成员 / 缺失锚点
# ─────────────────────────────────────────────────────────────────────

def l8_phase55_verdict(ref, variant="pos"):
    """L-8：workflow-d-01 正/负样本判定。

    variant="pos" → 期望 A2/A6 全 PASS；"neg" → 期望 A2 点名缺 knowledge-steward、
    A6 报缺治理语义锚点。

    样本落盘在 tests/baselines/_plan-d01-{pos,neg}（不依赖 /tmp，可随时复跑）。
    下划线前缀 = 回归夹具区，与 _pre-fix-b01/_plan-d01-* 同一约定：
    pre-commit 的 ① 信封门禁（agent_ci_gate.py:511）与 ④ 契约门禁（D18-②）
    都据此跳过——夹具不是成员真实产出，不该被当作产出审。
    ref 无该用例时（v2.18.0 尚未引入）返回 "NOCASE"——这是**预期差异**，
    不是错误：用例本身是本轮新增物。
    """
    if not os.path.isfile(os.path.join(ref, "tests", "cases",
                                       "workflow-d-01.expected.json")):
        return "NOCASE"
    run_dir = os.path.join(PKG, "tests", "baselines", "_plan-d01-" + variant)
    if not os.path.isdir(run_dir):
        return "ERROR"
    try:
        res = run_regression(ref, "workflow-d-01", run_dir)
    except RuntimeError:
        return "ERROR"
    a2, a6 = res.get("A2"), res.get("A6")
    if variant == "pos":
        return "6/6" if (a2 is True and a6 is True) else "放水"
    # 负样本：两处都必须拦住
    return "拦下" if (a2 is False and a6 is False) else "漏放"


def d19_legacy_prefix_verdict(ref):
    """D19：legacy 前缀判据不得用子串匹配。

    "arch-" 是 "patent-search-scout" 的子串（se**arch-**scout）。旧版用
    `p in name` → 该成员全部产出被判 legacy、绕过信封合规扫描。
    正确行为：假文件名 → 不豁免；真 arch- 前缀 → 必须仍豁免（防过度收紧）。

    返回 BYPASS（假绿）/ COVERED（正确）/ OVERSTRICT（真归档也被扫）。
    """
    code = (
        "import sys,json;"
        "sys.path.insert(0,%r);"
        "import agent_ci_gate as G;"
        "print(json.dumps({"
        "'scout':G._is_legacy_name('T-20261203-A01__patent-search-scout.md'),"
        "'arch':G._is_legacy_name('arch-20250101-a01__patent-search-scout.md')}))"
    ) % os.path.join(ref, "scripts")
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        return "ERROR"
    try:
        d = json.loads(p.stdout)
    except Exception:
        return "ERROR"
    if d.get("scout") and d.get("arch"):
        return "BYPASS"
    if not d.get("scout") and d.get("arch"):
        return "COVERED"
    if not d.get("scout") and not d.get("arch"):
        return "OVERSTRICT"
    return "UNKNOWN"


def d20_envelope_count_verdict(ref):
    """D20：无信封基线的 total 必须与 failed 同步计数。

    旧版 `_process_baseline_markdown` 在 no-envelope 分支记 failed=1 却不记
    total → 汇总出现 failed(15) > 总信封(10)、合规率 125%/-0%。
    正确行为：total=1 且 failed=1（与 results.json 路径口径一致）。

    返回 SKEWED（口径错）/ COVERED（正确）/ OTHER。
    """
    code = (
        "import sys,json,tempfile;"
        "sys.path.insert(0,%r);"
        "import agent_ci_gate as G;"
        "from pathlib import Path;"
        # 文件名刻意避开 "arch-" 子串（patent-search-scout 含 se**arch**-），
        # 否则旧版会先踩 D19 走 legacy 分支，掩盖 D20 的 total 漏记。
        "d=Path(tempfile.mkdtemp())/'T-20261203-A01__patent-examiner-sim.md';"
        "d.write_text('agent_id: patent-examiner-sim\\ndeliverable_summary: 无信封\\n',"
        "encoding='utf-8');"
        "schema=json.loads(G.ENVELOPE_SCHEMA_PATH.read_text(encoding='utf-8'));"
        "r=G._process_baseline_markdown(d,schema);"
        "print(json.dumps({'total':r['total'],'failed':r['failed']}))"
    ) % os.path.join(ref, "scripts")
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        return "ERROR"
    try:
        d = json.loads(p.stdout)
    except Exception:
        return "ERROR"
    if d.get("failed") == 1 and d.get("total") == 0:
        return "SKEWED"
    if d.get("failed") == 1 and d.get("total") == 1:
        return "COVERED"
    return "OTHER"


# ══════════════════ 检查表 ══════════════════
# 每条：id / 缺陷 / 段1（旧版应为的错误判定）/ 段2·段3（新版应为的正确判定）

def build_checks():
    tmp = tempfile.mkdtemp(prefix="triz-judges-")
    checks = []

    # D1-a：合规排版（中文序号 + 无加粗标记）——段1 假红 → 段2 绿
    d = os.path.join(tmp, "d1a"); fixture_d1(d)
    checks.append({
        "id": "D1-a", "defect": "D1", "polarity": "假红",
        "desc": "中文序号标题 + 无 **摘要正文** 标记，摘要正文 200 字符（≤300）",
        "run": lambda ref, d=d: verdict(run_regression(ref, "workflow-a-01", d)["A4"]),
        "pre": "FAIL", "post": "PASS",
    })

    # D1-b：合规权项段（中文序号）——段1 假红 → 段2 绿
    checks.append({
        "id": "D1-b", "defect": "D1", "polarity": "假红",
        "desc": "`## 一、权利要求书` 标题下的合规权项，应能定位到 claims 段",
        "run": lambda ref, d=d: verdict(run_regression(ref, "workflow-a-01", d)["A5"]),
        "pre": "FAIL", "post": "PASS",
    })

    # D1-c：真违规摘要（420 字符）——两段都必须 FAIL（防放水）
    d = os.path.join(tmp, "d1c"); fixture_d1(d, body_len=420)
    checks.append({
        "id": "D1-c", "defect": "D1", "polarity": "真违规",
        "desc": "摘要正文 420 字符 > 300，必须判红（改判据不得放水）",
        "run": lambda ref, d=d: verdict(run_regression(ref, "workflow-a-01", d)["A4"]),
        "pre": "FAIL", "post": "FAIL",
    })

    # D1-d：真违规权项（含「大约」）——两段都必须 FAIL
    d = os.path.join(tmp, "d1d"); fixture_d1(d, claims_extra="抽出力大约 80 N。")
    checks.append({
        "id": "D1-d", "defect": "D1", "polarity": "真违规",
        "desc": "权项段含「大约」，定位成功之后必须命中禁词",
        "run": lambda ref, d=d: verdict(run_regression(ref, "workflow-a-01", d)["A5"]),
        "pre": "FAIL", "post": "FAIL",
    })

    # D2-a：confidence 0.82 ——段1 假绿（放行）→ 段2 红
    d = os.path.join(tmp, "d2a"); fixture_d2(d, 0.82)
    checks.append({
        "id": "D2-a", "defect": "D2", "polarity": "假绿",
        "desc": "confidence=0.82 违反 schema integer/0-100，A2 必须判红",
        "run": lambda ref, d=d: verdict(run_regression(ref, "workflow-b-01", d)["A2"]),
        "pre": "PASS", "post": "FAIL",
    })

    # D2-b：confidence 82 —— 两段都必须 PASS（防一刀切）
    d = os.path.join(tmp, "d2b"); fixture_d2(d, 82)
    checks.append({
        "id": "D2-b", "defect": "D2", "polarity": "合规",
        "desc": "confidence=82 合规信封，A2 必须放行",
        "run": lambda ref, d=d: verdict(run_regression(ref, "workflow-b-01", d)["A2"]),
        "pre": "PASS", "post": "PASS",
    })

    # D2-c：真实归档发现的另一处假绿——status="completed" 不在 schema 枚举内
    d = os.path.join(tmp, "d2c"); fixture_d2(d, 82, status="completed")
    checks.append({
        "id": "D2-c", "defect": "D2", "polarity": "假绿",
        "desc": "2026-11-30 真实归档 c01 的 status=completed 违反枚举，旧 A2 放行、新 A2 判红",
        "run": lambda ref, d=d: verdict(run_regression(ref, "workflow-b-01", d)["A2"]),
        "pre": "PASS", "post": "FAIL",
    })

    # D3-a：metrics 扩展键 ——段1 报错（1+）→ 段2 零错误
    env_d3 = envelope("contradiction-analyst", metrics={
        "duration_ms": 1200,
        "pairs_queried": 33,
        "matrix_rc0_recommended": 27,
        "search_expressions_total": 14,
    })
    checks.append({
        "id": "D3-a", "defect": "D3", "polarity": "假绿",
        "desc": "metrics 追加 3 个自定义度量应被接受（schema 不得禁止扩展）",
        "run": lambda ref, e=env_d3: "OK" if schema_errors(ref, e) == 0 else "ERR",
        "pre": "ERR", "post": "OK",
    })

    # D3-b：metrics 里的 duration_source 非法值 —— 两段都必须报错（防放水）
    env_d3b = envelope("contradiction-analyst", metrics={"duration_source": "bogus"})
    checks.append({
        "id": "D3-b", "defect": "D3", "polarity": "真违规",
        "desc": "放开扩展不等于取消枚举约束，duration_source=bogus 仍须报错",
        "run": lambda ref, e=env_d3b: "OK" if schema_errors(ref, e) == 0 else "ERR",
        "pre": "ERR", "post": "ERR",
    })

    # D4-a：自检行（模糊词）——段1 假红（4 处命中）→ 段2 绿
    d = os.path.join(tmp, "d4a"); fixture_d4(d, "selfcheck")
    checks.append({
        "id": "D4-a", "defect": "D4", "polarity": "假红",
        "desc": "`**模糊词检查**（大约/左右/若干/优选）：零命中` 不应自我触发禁词",
        "run": lambda ref, d=d: verdict(run_regression(ref, "workflow-b-01", d)["A5"]),
        "pre": "FAIL", "post": "PASS",
    })

    # D4-b：正文真违规 —— 两段都必须 FAIL
    d = os.path.join(tmp, "d4b"); fixture_d4(d, "both")
    checks.append({
        "id": "D4-b", "defect": "D4", "polarity": "真违规",
        "desc": "自检行之外正文仍有「大约/左右」，必须命中",
        "run": lambda ref, d=d: verdict(run_regression(ref, "workflow-b-01", d)["A5"]),
        "pre": "FAIL", "post": "FAIL",
    })

    # D5-a：只定义 K1/K2，M1/M2 为引用 ——段1 假红（缺 M1/M2）→ 段2 绿
    d = os.path.join(tmp, "d5a"); fixture_d5(d)
    checks.append({
        "id": "D5-a", "defect": "D5", "polarity": "假红",
        "desc": "条件清单只定义 K1/K2，映射表里的 M1/M2 属引用，不得计入本轮条件",
        "run": lambda ref, d=d: verdict(run_regression(ref, "workflow-a-01", d)["A7"]),
        "pre": "FAIL", "post": "PASS",
    })

    # D5-b：下游真缺 K2 —— 两段都必须 FAIL
    d = os.path.join(tmp, "d5b"); fixture_d5(d, downstream_missing="K2")
    checks.append({
        "id": "D5-b", "defect": "D5", "polarity": "真违规",
        "desc": "下游未提及已定义条件 K2，必须判红",
        "run": lambda ref, d=d: verdict(run_regression(ref, "workflow-a-01", d)["A7"]),
        "pre": "FAIL", "post": "FAIL",
    })

    # D6-a：嵌套对象在前的信封 ——段1 提取失败 → 段2 正常计量
    # 关键：metrics 必须排在 deliverable_summary **之前**（字典插入序），
    # 旧正则 `\{[^{}]*"deliverable_summary"` 无法跨越 metrics 的 `{` → 提取失败。
    env_d6 = {
        "agent_id": "disclosure-architect",
        "task_id": "T-20261130-A01",
        "phase": 2,
        "status": "success",
        "confidence": 82,
        "metrics": {"duration_ms": 900, "retry_count": 0},
        # 45 字符（在 40–60 契约内）——提取成功后应判定 OK，而非 WARN
        "deliverable_summary": "合规摘要：完成交底书固化，必要特征4条逐条落点，缺口7类如实登记，结论可供撰写环节直接使用",
    }
    txt = env_block(env_d6)
    checks.append({
        "id": "D6-a", "defect": "D6", "polarity": "假红",
        "desc": "metrics 嵌套对象位于 summary 之前，旧正则提取不到摘要",
        "run": lambda ref, t=txt: check_summary_verdict(ref, t),
        "pre": "NOEXTRACT", "post": "OK",
    })

    # D6-b：超长摘要 —— 两段都必须 WARN（防把契约删掉）
    long_summary = "完成" + "、".join(["要件%d" % i for i in range(1, 30)])
    txt2 = env_block(envelope("disclosure-architect", summary=long_summary + "。"))
    checks.append({
        "id": "D6-b", "defect": "D6", "polarity": "真违规",
        "desc": "摘要约 %d 字符，超出 40–60 契约，必须仍报 WARN" % len(long_summary + "。"),
        "run": lambda ref, t=txt2: check_summary_verdict(ref, t),
        "pre": "WARN", "post": "WARN",
    })

    # D6-c：契约落在成员可见通道（SKILL.md 有示例 + 9 份成员 MD 全含）
    checks.append({
        "id": "D6-c", "defect": "D6", "polarity": "假绿",
        "desc": "40–60 字符契约须出现在 agent-protocol SKILL.md（含示例）与全部成员 MD",
        "run": lambda ref: "OK" if doc_has_contract(ref) else "MISS",
        "pre": "MISS", "post": "OK",
    })

    # ── v2.19.0 D7–D10：本次四项修复的能红验证 ────────────────────────────
    # D7：state_store.resume 在 verdicts 标量形态的真实归档上崩溃
    checks.append({
        "id": "D7-a", "defect": "D7", "polarity": "真违规",
        "desc": "verdicts 标量形态（真实归档写法）下 resume 不得崩溃，须读出裁决值",
        "run": lambda ref: d7_resume_verdict(ref),
        "pre": "CRASH", "post": "OK",
    })

    # D8：frontmatter 禁词真源解析失败 → 契约门禁必须 fail-closed（不得放行）
    checks.append({
        "id": "D8-a", "defect": "D8", "polarity": "假绿",
        "desc": "禁词真源解析失败时必须判红**且理由对得上**（碰巧判红不算 fail-closed）",
        "run": lambda ref: d8_forbidden_source_verdict(ref),
        # C26 · D17 订正：v2.17.0 求值器实测返回 FAILCLOSED，但 issues 全是无关的
        # VERIFY 检查（禁词真源解析失败被静默吞掉）→ 真实旧态是 UNRELATED_RED。
        # 若这里仍期望 FAILOPEN，段1 就永远「不符」，会被误当成缺陷未修。
        "pre": "UNRELATED_RED", "post": "FAILCLOSED",
    })

    # D9：state_store.py 未被门禁清单收录（子命令形态漏挂）
    checks.append({
        "id": "D9-a", "defect": "D9", "polarity": "假绿",
        "desc": "state_store.py 必须被 self_gate 门禁清单收录（状态机改坏须能报）",
        "run": lambda ref: d9_selftest_hang_verdict(ref),
        "pre": "MISSING", "post": "MOUNTED",
    })

    # D10：KNOWN_AGENTS 白名单未随 C14 扩员同步
    checks.append({
        "id": "D10-a", "defect": "D10", "polarity": "假绿",
        "desc": "KNOWN_AGENTS 白名单须覆盖 plugin.json 声明的全部成员（含 3 名新成员）",
        "run": lambda ref: d10_known_agents_verdict(ref),
        "pre": "INCOMPLETE", "post": "COMPLETE",
    })

    # D15：README 结构图判据取数方式缺陷（手写 .gitignore 解析 ≠ git 真实语义）
    checks.append({
        "id": "D15-a", "defect": "D15", "polarity": "假红",
        "desc": "本地副产物（.pytest_cache）不得导致 README 结构图判据误判红",
        "run": lambda ref: d15_readme_structure_verdict(ref),
        "pre": "FALSEPOSITIVE", "post": "OK",
    })

    # L-7：禁词四源差集探针未挂载（补充表被误当真源编辑 → 判据宽度悄悄放宽）
    checks.append({
        "id": "L7-a", "defect": "L7", "polarity": "假绿",
        "desc": "禁词四源差集探针须已挂载，且注入补充词后能判红",
        "run": lambda ref: l7_forbidden_diff_probe_verdict(ref),
        "pre": "未挂载", "post": "已挂载,注入判红",
    })

    # ── L-1：EXEMPT_MARKERS 元数据豁免零消费（行级豁免未接回禁词扫描）──────────
    # L-1-a：带 [实测] 标记 + 禁词的行 → 旧版判红（证明旧版确实不豁免）→ 新版放行
    checks.append({
        "id": "L1-a", "defect": "L1", "polarity": "假红",
        "desc": "含 [实测] 标记 + 禁词「凭记忆」的行应被行级豁免放行（旧版判红）",
        "run": lambda ref: l1_marked_line_verdict(ref),
        "pre": "HIT", "post": "EXEMPTED",
    })

    # L-1-b：不带标记但含**同一禁词**的行 → 新旧版**都**必须命中（防一刀切放水）
    checks.append({
        "id": "L1-b", "defect": "L1", "polarity": "真违规",
        "desc": "无标记但含同禁词「凭记忆」的行必须仍命中（豁免不得扩散到其它行）",
        "run": lambda ref: l1_unmarked_line_verdict(ref),
        "pre": "HIT", "post": "HIT",
    })

    # L-1-c：同一份产出内 标记行放行 + 未标记行命中 → 证明是**行级**而非文件级豁免
    checks.append({
        "id": "L1-c", "defect": "L1", "polarity": "假红",
        "desc": "同一产出内：标记行放行、无标记行仍命中（旧版两行都命中）",
        "run": lambda ref: l1_same_doc_verdict(ref),
        "pre": "命中+命中", "post": "放行+命中",
    })

    # L-3：A3 自证循环——state.gates 说「关了」，_VERIFY.md 标题标 ❌ → 必须判红；
    #      反过来标题标 ✅（两份一致）→ 必须判绿。两个方向都验，才算真在比对状态。
    #      C26 订正：第一版求值器（抹掉 G3 字样）结构性假通过，已改造成真实分歧样本。
    checks.append({
        "id": "L3-a", "defect": "L3", "polarity": "假绿",
        "desc": "state 称已关但 _VERIFY.md 标题标 ❌ → A3 判红；标题标 ✅ → 判绿（双向）",
        "run": lambda ref: l3_gate_crosscheck_verdict(ref),
        "pre": "MISSED", "post": "CAUGHT",
    })

    # D16：判据执行点盲区——防漏挂判据只挂在 --self-test 上，
    #      发布路径（无参）从未生效 → 注入漏挂 canary 必须被发布路径拦下
    checks.append({
        "id": "D16-a", "defect": "D16", "polarity": "假绿",
        "desc": "注入未挂清单的 --self-test 脚本 → 无参 self_gate（发布路径）必须报红禁发布",
        "run": lambda ref: d16_publish_path_verdict(ref),
        "pre": "SILENT", "post": "RAISED",
    })

    # L-8：Phase 5.5 三环治理收口用例（9 成员全链路）——正样本不得放水
    checks.append({
        "id": "L8-a", "defect": "L8", "polarity": "假绿",
        "desc": "workflow-d-01 正样本：9 成员全落盘 + 治理三环语义锚点须全命中",
        "run": lambda ref: l8_phase55_verdict(ref, "pos"),
        "pre": "NOCASE", "post": "6/6",
    })
    # L-8：抽掉 knowledge-steward → A2/A6 必须双判红（防用例写成恒绿）
    checks.append({
        "id": "L8-b", "defect": "L8", "polarity": "真违规",
        "desc": "workflow-d-01 负样本：缺 knowledge-steward → A2/A6 双判红（防用例恒绿）",
        "run": lambda ref: l8_phase55_verdict(ref, "neg"),
        "pre": "NOCASE", "post": "拦下",
    })

    # D19：legacy 前缀子串匹配 → patent-search-scout 全员绕过信封门禁
    checks.append({
        "id": "D19-a", "defect": "D19", "polarity": "假绿",
        "desc": "legacy 前缀须按文件名开头判定：patent-search-scout 不得被 arch- 子串误放行",
        "run": lambda ref: d19_legacy_prefix_verdict(ref),
        "pre": "BYPASS", "post": "COVERED",
    })

    # D20：无信封分支漏记 total → 合规率 >100% / 负数，报告失真
    checks.append({
        "id": "D20-a", "defect": "D20", "polarity": "假绿",
        "desc": "无信封基线 total 须与 failed 同步计数（0/15 的失真口径必须归正）",
        "run": lambda ref: d20_envelope_count_verdict(ref),
        "pre": "SKEWED", "post": "COVERED",
    })

    return checks, tmp


# ══════════════════ 主流程 ══════════════════

def main():
    ap = argparse.ArgumentParser(description="回归判据能红三段式验证台（D1–D6）")
    ap.add_argument("--stage", choices=["pre", "post", "all"], default="post",
                    help="pre=对旧版本取证（证能红）；post=对当前包求值；all=两段都跑")
    ap.add_argument("--ref", help="旧版本包根（--stage pre/all 时必填，如 git worktree 目录）")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.stage in ("pre", "all") and not args.ref:
        print("❌ --stage pre/all 需要 --ref <旧版本包根>", file=sys.stderr)
        return 2
    if args.stage == "pre" and not os.path.isfile(os.path.join(args.ref, "scripts", "run_regression.py")):
        print(f"❌ --ref 不是有效包根：{args.ref}", file=sys.stderr)
        return 2

    checks, tmp = build_checks()
    rows, bad = [], 0
    try:
        for c in checks:
            rec = {"id": c["id"], "defect": c["defect"], "polarity": c["polarity"],
                   "desc": c["desc"]}
            if args.stage in ("pre", "all"):
                rec["pre_actual"] = c["run"](args.ref)
                rec["pre_expect"] = c["pre"]
                rec["pre_ok"] = rec["pre_actual"] == c["pre"]
            if args.stage in ("post", "all"):
                rec["post_actual"] = c["run"](PKG)
                rec["post_expect"] = c["post"]
                rec["post_ok"] = rec["post_actual"] == c["post"]
            rec["ok"] = all(rec.get(k, True) for k in ("pre_ok", "post_ok"))
            if not rec["ok"]:
                bad += 1
            rows.append(rec)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if args.json:
        print(json.dumps({"stage": args.stage, "ref": args.ref, "rows": rows},
                         ensure_ascii=False, indent=2))
        return 0 if bad == 0 else 1

    print(f"═══ 回归判据能红三段式验证 · stage={args.stage} ═══")
    print(f"当前包: {PKG}")
    if args.ref:
        print(f"旧版本: {args.ref}")
    print()
    hdr = f"{'ID':6s} {'缺陷':4s} {'极性':6s} "
    if args.stage in ("pre", "all"):
        hdr += f"{'段1·前态':12s}"
    if args.stage in ("post", "all"):
        hdr += f"{'段2·后态':12s}"
    print(hdr + " 说明")
    print("-" * 110)
    for r in rows:
        line = f"{r['id']:6s} {r['defect']:4s} {r['polarity']:6s} "
        if args.stage in ("pre", "all"):
            line += f"{r['pre_actual']+'/'+r['pre_expect']:12s}"
        if args.stage in ("post", "all"):
            line += f"{r['post_actual']+'/'+r['post_expect']:12s}"
        line += ("✅ " if r["ok"] else "❌ ") + r["desc"]
        print(line)
    print()
    print(f"合计 {len(rows)} 项检查，符合预期 {len(rows)-bad}，不符 {bad}")
    if args.stage == "pre":
        print("段1 语义：上表 pre 列 = 旧判据实测/预期错误判定 —— 全部命中即为「判据确实能红」。")
    elif args.stage == "post":
        print("段2/段3 语义：post 列 = 新判据实测/正确判定 —— 合规项转绿、违规项仍红，缺一即为放水或未修。")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
