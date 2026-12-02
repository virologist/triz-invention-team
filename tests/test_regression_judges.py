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
            "import sys;"
            "sys.path.insert(0, %r);"
            "import contract_enforce as CE;"
            "ok,iss,info=CE.check_member('evidence-curator','合规正文');"
            "print('FAILCLOSED' if not ok else 'FAILOPEN')"
        ) % os.path.join(tmp_pkg, "scripts")
        rc, out, err = _run_in_pkg(tmp_pkg, code)
        if rc != 0:
            return "ERROR"
        return out.strip().splitlines()[0].strip() if out.strip() else "ERROR"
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


def glob_md(d):
    if not os.path.isdir(d):
        return []
    return [os.path.join(d, f) for f in sorted(os.listdir(d))
            if f.endswith(".md") and not f.startswith("_")]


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
        "desc": "禁词真源解析失败时必须判红（零禁词检查 = fail-open 即假绿）",
        "run": lambda ref: d8_forbidden_source_verdict(ref),
        "pre": "FAILOPEN", "post": "FAILCLOSED",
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
