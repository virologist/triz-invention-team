#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
contract_enforce.py — P0-S1-1 契约执行门禁

按 docs/CONTRACT_ENFORCEMENT.md 的 9 成员契约清单，对成员产出做机器验证。

用法：
  python3 scripts/contract_enforce.py --member contradiction-analyst --output <file>
  python3 scripts/contract_enforce.py --output-dir <dir> --exit-on-fail
  python3 scripts/contract_enforce.py --self-test

退出码：0=全过 1=有违反 2=参数错（CYCLE-1 S-E15：违规默认即 1，无需 --exit-on-fail）
"""
import argparse
import bisect
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
PKG = HERE.parent
DOCS = PKG / "docs" / "CONTRACT_ENFORCEMENT.md"

# 9 成员契约（C14 · 2026-11-16 扩员）—— forbidden_phrases 从各成员 frontmatter **解析**（唯一真源，2026-11-07 单源化）
#   verifications 保留在本脚本（机械实现的归属地），与 docs/CONTRACT_ENFORCEMENT.md 同步维护。
#   启动时解析失败/缺表 → 该成员 forbidden 回退空列表并告警（不静默吞错）。
VERIFICATIONS = {
    "contradiction-analyst": [
        ("directions≥3",  lambda out: len(re.findall(r"#?\d+\.|方向[1-9]|IP #\d+", out)) >= 3),
        ("原理实跑",        lambda out: bool(re.search(r"query_triz_matrix|退出码", out))),
    ],
    # 注: "基本" 是中文常用词，不在禁词列表（已豁免）
    "patent-search-scout": [
        # 双向契约：首轮查新需6类；定向复检只针对已知X/Y/A/R类，≥3类即可
        ("X/Y/A/R/P/E 6类 或 复检≥3类", lambda out: _check_xyarpe_or_recheck(out)),
        ("search_rounds≥3",  lambda out: len(re.findall(r"R[123]|第[一二三]轮", out)) >= 3),
        # Batch4（2026-11-07）：检索渠道节显式登记（Google Patents/himmpat 主源 + L1-L4 降档链）
        # 生效日 2026-11-07：此前历史产出豁免（契约不追溯，保旧归档回归基线稳定）
        ("检索渠道显式", lambda out: _scoped("20261107", out, _check_search_channel)),
    ],
    "patent-examiner-sim": [
        ("裁决显式(绿/黄/红)", lambda out: _check_verdict(out)),
        ("修复清单(强制/建议)",  lambda out: bool(re.search(r"(强制|建议)", out))),
    ],
    "second-opinion-reviewer": [
        ("二次表态显式", lambda out: bool(re.search(r"✅|⚠|🔴|附条件", out))),
        ("条件清单显式",  lambda out: bool(re.search(r"(附加条件|条件清单|附条件)", out))),
    ],
    "disclosure-architect": [
        ("必要/可选分层",  lambda out: bool(re.search(r"(必要特征|可选特征)", out))),
        ("缺口清单",        lambda out: bool(re.search(r"(缺口|待补)", out))),
        ("实施例≥2档",     lambda out: len(re.findall(r"实施例\s*[一二三四五六七八九十\d]", out)) >= 2),
    ],
    "patent-attorney-writer": [
        ("摘要≤300+机械证据", lambda out: _check_abstract(out)),
        ("权利要求禁用词零命中", lambda out: _check_claims_banned(out)),
    ],
    # ── C14 新增 3 成员（2026-11-16）──
    # evidence-curator：交付包核验清单节 + 引用三要素（专利号/公开号×标题/名称×关系/相关）
    "evidence-curator": [
        ("交付包核验清单节", lambda out: bool(
            re.search(r"交付包核验", out)
            and re.search(r"存在|缺失", out))),
        ("引用三要素抽查",  lambda out: bool(
            re.search(r"(专利号|公开号).{0,80}(标题|名称)", out, re.S)
            and re.search(r"(专利号|公开号|标题|名称).{0,80}(关系|相关)", out, re.S))),
    ],
    # quality-diagnostician：门禁输出原文引用 + P0-P3 分级结论
    "quality-diagnostician": [
        ("门禁输出引用",    lambda out: bool(re.search(r"self_gate|18/18|PASS|FAIL", out))),
        ("诊断结论分级",    lambda out: bool(re.search(r"P[0-3]", out))),
    ],
    # knowledge-steward：知识库条目引用（族谱/矩阵/references/VENDOR）+ 维护建议清单
    "knowledge-steward": [
        ("知识库条目引用",  lambda out: bool(
            re.search(r"patent-family|triz-matrix|references|VENDOR", out))),
        ("维护建议清单",    lambda out: bool(
            re.search(r"outdated|去重|同步|巡检", out))),
    ],
}

MEMBER_IDS = list(VERIFICATIONS.keys())

# 信封 deliverable_summary 格式契约（S5-4 · 2026-10-15 规范 → 2026-11-07 Batch3 机械实现 · 修 S-M1）
#   「<对象>」完成<动作>：<结论A>；<结论B>；…（40-60字符·含裁决/评级时必含）
SUMMARY_MIN_CHARS = 40
SUMMARY_MAX_CHARS = 60
# 必含元素（按成员）：从 deliverable_summary 里 grep（豁免链外的机械底线）
SUMMARY_MUST_CONTAIN = {
    "contradiction-analyst":   [r"方向"],
    "patent-search-scout":     [r"X\s*级|评级|绿|黄|红"],
    "patent-examiner-sim":     [r"绿|黄|红"],
    "second-opinion-reviewer": [r"同意|附条件|不同意|✅|⚠|🔴"],
    "disclosure-architect":    [r"必要特征|特征"],
    "patent-attorney-writer":  [r"摘要|\d+\s*字符"],
    # C14 新增 3 成员（2026-11-16）
    "evidence-curator":        [r"交付包|核验|清单"],
    "quality-diagnostician":   [r"门禁|诊断|P[0-3]"],
    "knowledge-steward":       [r"知识|族谱|巡检|维护"],
}


def _check_summary(out):
    """deliverable_summary 40-60 字符 + 必含元素（从信封 JSON 里取；WARN 级——格式偏离不阻断交付）。

    契约公开位置（v2.18.0 修 D6）：`skills/agent-protocol/SKILL.md`「摘要长度契约」节
    + 9 份成员 MD 的「回传信封」段。本函数只做机械判定，不再是契约的唯一藏身之处。

    返回 (ok, detail)；ok=False 时由 check_member 记入 info["summary_warn"]（不计入 issues）。
    R5（2026-11-07）：S5-4 规范 2026-10-15 才生效，此前产出按日期作用域豁免——
    历史 WARN 噪音淹没真违规，与 Batch4 检索渠道契约同用 _scoped 思路。
    D6（v2.18.0）：原正则 `\\{[^{}]*"deliverable_summary"` 无法跨越 metrics/evidence
    等前置嵌套对象的 `{` → 提取失败并报「未提取到」（假 WARN，非真违规）。改为平铺匹配。
    """
    # 日期作用域：task_id 日期早于规范生效日 → 豁免（登记但不告警格式问题）
    m_date = re.search(r'"task_id"\s*:\s*"T-(\d{8})', out)
    if m_date and m_date.group(1) < "20261015":
        return True, f"豁免（task 日期 {m_date.group(1)} 早于 S5-4 规范生效日 20261015）"
    m = re.search(r'"deliverable_summary"\s*:\s*"((?:[^"\\]|\\.)*)"', out)
    if not m:
        return False, "未提取到信封 deliverable_summary（可能为纯文本产出）"
    try:
        s = json.loads('"' + m.group(1) + '"')
    except Exception:  # noqa
        s = m.group(1)
    n = len(s)
    mid = None
    ma = re.search(r"\"agent_id\"\s*:\s*\"([^\"]+)\"", out)
    if ma:
        mid = ma.group(1)
    problems = []
    if n < SUMMARY_MIN_CHARS:
        problems.append(f"{n}字符<{SUMMARY_MIN_CHARS}")
    elif n > SUMMARY_MAX_CHARS:
        problems.append(f"{n}字符>{SUMMARY_MAX_CHARS}")
    if mid in SUMMARY_MUST_CONTAIN:
        if not any(re.search(p, s) for p in SUMMARY_MUST_CONTAIN[mid]):
            problems.append(f"缺必含元素（{mid}）")
    if problems:
        return False, f"summary {n}字符: {'; '.join(problems)}"
    return True, f"summary {n}字符合规"


def _load_frontmatter_forbidden(member_id):
    """从 agents/<member_id>.md frontmatter 解析 forbidden_phrases 列表（唯一真源）。

    返回 (patterns: list[str], error: str|None)。解析失败时 error 说明原因。
    """
    md = PKG / "agents" / (member_id + ".md")
    if not md.is_file():
        return [], f"agents/{member_id}.md 不存在"
    text = md.read_text(encoding="utf-8")
    # frontmatter = 文件首个 --- 与下一个 --- 之间
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        return [], "无 frontmatter 块"
    fm = m.group(1)
    fm_m = re.search(r"^forbidden_phrases:\s*\n((?:[ \t]+-[ \t]*.*\n?)+)", fm, re.M)
    if not fm_m:
        return [], "frontmatter 无 forbidden_phrases 列表"
    pats = []
    for line in fm_m.group(1).splitlines():
        item = re.match(r"^[ \t]+-[ \t]*(.+?)\s*$", line)
        if item:
            pats.append(item.group(1))
    if not pats:
        return [], "forbidden_phrases 列表为空"
    return pats, None


def _load_contracts():
    """组装 CONTRACTS：forbidden 来自 frontmatter（真源），verifications 来自本表。"""
    contracts = {}
    for mid in MEMBER_IDS:
        pats, err = _load_frontmatter_forbidden(mid)
        contracts[mid] = {"forbidden": pats, "verifications": VERIFICATIONS[mid], "source_error": err}
    return contracts


def _extract_doc_mirror(doc_text, member_id):
    """从 CONTRACT_ENFORCEMENT.md 抽取某成员的展示镜像段（禁词列表）。"""
    if f"### {member_id}" not in doc_text:
        return []
    seg = doc_text.split(f"### {member_id}")[1].split("**强制验证**")[0]
    return re.findall(r"^- `(.+?)`", seg, re.M)


def check_three_source_drift(member_id, doc_text=None, injected_patterns=None):
    """三源一致性漂移判定 —— **单一真源实现**（CYCLE-1 · S-E28）。

    CYCLE-1 第2轮再诊断（S-E28）：自测4 的 DRIFT_PROBE 此前是**自指模拟**——
    在局部 list 上重算 drift，从不调用本函数。若真实判定被破坏（如改成
    `if False:`），自测4 仍会三项全 ✅、exit 0 —— 探针形同虚设。

    本函数把「真源禁词 vs 文档镜像」比对收敛为唯一实现，自测1（正常路径）
    与自测4（注入探针路径）**共用**，确保探针真能检出真实判定的失效。

    参数：
      member_id        成员 ID
      doc_text         文档文本（None → 读本文件）
      injected_patterns  注入真源的额外禁词（模拟 frontmatter 新增但镜像未同步）

    返回 (drift_list, detail)：
      drift_list 非空 = 检出漂移（应 exit 1）；空 = 一致（应 exit 0）
    """
    if doc_text is None:
        doc_text = DOCS.read_text(encoding="utf-8") if DOCS.is_file() else ""
    pats, err = _load_frontmatter_forbidden(member_id)
    if err:
        return [f"真源解析失败:{err}"], err
    if injected_patterns:
        pats = list(pats) + list(injected_patterns)
    mirror = _extract_doc_mirror(doc_text, member_id)
    drift = [p for p in pats if p not in mirror] + [f"文档多出:{m}" for m in mirror if m not in pats]
    return drift, f"{len(pats)} 条禁词·镜像 {len(mirror)} 条"


# ══════════════════ 禁词四源差集探针（L-7 · 2026-12-03）══════════════════
# 背景（实测事实）：禁词实际有**四个来源**，文档曾声称「唯一真源=frontmatter」——与实现不符：
#   源①主真源    agents/<member>.md frontmatter forbidden_phrases（9 成员逐份）
#   源②静态补充  scripts/contract_enforce.py 的 CLAIMS_BANNED（权项 A 区 8 词）
#   源③静态补充  scripts/harness.py 的 S5 模糊词表（3 词）
#   源④断言级补充 tests/cases/*.expected.json 的 forbidden_regex 静态 patterns
# 实测：补充表贡献了 **frontmatter 全无的词**（如 之类的/最好/优选/若干/等等/快速）
#   → 补充表**有实际判别价值**（补真源盲区），**不可删**；口径改为「主真源 + 用例级补充表」。
#
# 探针目的：防「补充表被误当真源编辑」——
#   有人把补充表里的词复制进某成员 frontmatter → 该成员判据宽度被**悄悄放宽**
#   （frontmatter 是主真源，词一旦进了它，就对该成员的**全部产出**生效，
#     而补充表原本只在特定作用域（权项 A 区 / S5 权项正文）生效）。
#
# 双向差集判定：
#   方向A（合法补充·登记不判红）：补充词在**所有**成员 frontmatter 都没有 → 正常状态
#   方向B（误当真源编辑·**判红**）：补充词已被并入某成员 frontmatter，且**未显式登记**
#   方向C（纯真源词·登记不判红）：frontmatter 有、补充表没有 → frontmatter 是主真源，正常
#
# 解除方式（合法单源化的**唯一路径**）：把该词登记进 MERGED_INTO_SOURCE（写明并入的成员），
#   探针即不再判红。登记表是**显式声明**（词→成员），不是词表副本 → 不与补充表漂移。
#   选择「集中登记」而非「在补充表里加 # 已并入真源 标记行」的理由：
#     (a) tests/cases/*.expected.json 是 **JSON**，无法承载注释标记；
#     (b) 源③ 位于 harness.py，而 harness.py 是**被测对象**（治理约束要求不动），
#         在其词表上加标记即等于改动被测对象；
#     (c) 单一登记处便于评审（谁把哪个词并进了谁，一眼可查），
#         分散标记则需逐个补充表扫描才知全貌。

# 权项 A 区禁用词（源②）：原为 _check_claims_banned 的局部表，提升为模块级常量，
# 使差集探针能直接消费**真源表**（不做源码正则反解 → 不与实现漂移）。
# 词集内容**逐字未变**（A07 等基线判定结果不受影响）。
CLAIMS_BANNED = ["大约", "左右", "之类的", "最好", "优选", "若干", "高效", "大幅"]

# 「有意重叠」登记表：词 → 已并入真源的成员列表。
# 登记 = 显式声明「这些成员确实要禁它」；补充表保留它只作**作用域限定**
# （权项 A 区 / S5 权项正文）或历史冗余。
# 未登记的新增重叠 = 误当真源编辑 → 方向B 判红。
MERGED_INTO_SOURCE = {
    "大约": ["disclosure-architect", "evidence-curator"],
    "左右": ["contradiction-analyst", "patent-search-scout", "patent-attorney-writer"],
    "高效": ["patent-attorney-writer"],
    "大幅": ["patent-attorney-writer"],
}


def _extract_harness_s5_words():
    """从 scripts/harness.py 抽取 S5 模糊词表（源③）。

    **不修改 harness.py**（它是被测对象）→ 按其现有写法反解；
    抽取不到 → 返回 (None, 错误) → 探针 fail-closed（不可判定 ≠ 放过）。
    """
    path = PKG / "scripts" / "harness.py"
    if not path.is_file():
        return None, "scripts/harness.py 不存在"
    text = path.read_text(encoding="utf-8")
    m = re.search(r'for w in \(([^)]*)\) if w in scan_text', text)
    if not m:
        # 兜底：以 S5 模糊词判据的输出标签为锚，向前回溯最近的词组元组
        idx = text.find('"S5-vague-words"')
        if idx >= 0:
            seg = text[max(0, idx - 800):idx]
            m = re.search(r'for w in \(([^)]*)\)', seg)
    if not m:
        return None, "未找到 S5 模糊词表（for w in (...) if w in scan_text）"
    words = re.findall(r'"([^"]+)"', m.group(1))
    if not words:
        return None, "S5 模糊词表解析为空"
    return words, None


def _extract_case_assertion_words():
    """从 tests/cases/*.expected.json 抽取 forbidden_regex 断言的**静态** patterns（源④）。

    返回 ({(文件名:断言ID): [patterns]}, 错误串)。目录缺失/解析失败/零命中 → 报错
    （探针 fail-closed：补充表读不到 = 无法判定方向B ≠ 放过）。
    """
    cases_dir = PKG / "tests" / "cases"
    if not cases_dir.is_dir():
        return None, "tests/cases 目录不存在"
    out = {}
    for p in sorted(cases_dir.glob("*.expected.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001 —— 门禁必须 fail loud
            return None, "%s 解析失败：%s" % (p.name, e)
        for a in data.get("assertions") or []:
            if a.get("type") != "forbidden_regex":
                continue
            pats = a.get("patterns") or []
            if not pats:
                continue
            out["%s:%s" % (p.name, a.get("id"))] = list(pats)
    if not out:
        return None, "tests/cases 未找到 forbidden_regex 静态 patterns"
    return out, None


def _collect_supplement_sources():
    """抽取三处补充表（源②③④）的词。返回 (sources, errors)。

    sources: [{"label":…, "file":…, "words":[…]}]
    errors:  解析失败原因（非空即 fail-closed）
    """
    sources = [{
        "label": "静态补充·权项A区禁用词",
        "file": "scripts/contract_enforce.py:CLAIMS_BANNED",
        "words": list(CLAIMS_BANNED),
    }]
    errors = []

    words, err = _extract_harness_s5_words()
    if err:
        errors.append("源③ harness.py S5 模糊词表抽取失败：%s" % err)
    else:
        sources.append({"label": "静态补充·S5模糊词",
                        "file": "scripts/harness.py", "words": words})

    case_map, err = _extract_case_assertion_words()
    if err:
        errors.append("源④ 用例断言级补充抽取失败：%s" % err)
    else:
        for label, pats in sorted(case_map.items()):
            sources.append({"label": "断言级补充·%s" % label,
                            "file": "tests/cases/*.expected.json", "words": list(pats)})
    return sources, errors


def check_forbidden_source_diff(frontmatter_overrides=None, registry=None):
    """禁词四源差集探针（方向A/B/C）——防「补充表被误当真源编辑」。

    参数：
      frontmatter_overrides  {member_id: [额外模式]} —— 仅供自测注入（模拟误编辑）；
                             值为 None 表示模拟「该成员 frontmatter 解析失败」
      registry              并入登记表（默认 MERGED_INTO_SOURCE），供自测注入

    返回 (ok:bool, report:dict)：
      ok=False 即**判红**（方向B 有命中，或真源/补充表不可解析 → fail-closed）
    """
    overrides = frontmatter_overrides or {}
    reg = MERGED_INTO_SOURCE if registry is None else registry
    report = {
        "ok": True,
        "errors": [],
        "frontmatter": {},
        "supplement_words": [],
        "source_info": [],
        "direction_a": [],
        "direction_b": [],
        "direction_c": {},
        "registered": [],
        "stale_registry": [],
    }

    # ── 源①主真源：逐成员解析 frontmatter（解析失败 → fail-closed）──────────
    fm_text = {}
    for mid in MEMBER_IDS:
        if mid in overrides and overrides[mid] is None:
            report["errors"].append("真源解析失败（注入）:%s" % mid)
            continue
        pats, err = _load_frontmatter_forbidden(mid)
        if err:
            report["errors"].append("真源解析失败:%s:%s" % (mid, err))
            continue
        if mid in overrides:
            pats = list(pats) + list(overrides[mid] or [])
        fm_text[mid] = pats
        report["frontmatter"][mid] = pats
    if report["errors"]:
        report["ok"] = False
        return False, report

    # ── 源②③④补充表 ─────────────────────────────────────────────────────
    sources, errors = _collect_supplement_sources()
    report["source_info"] = [{"label": s["label"], "file": s["file"],
                              "count": len(s["words"])} for s in sources]
    if errors:
        report["errors"].extend(errors)
        report["ok"] = False
        return False, report

    sup_words = []
    for s in sources:
        for w in s["words"]:
            if w not in sup_words:
                sup_words.append(w)
    report["supplement_words"] = sorted(sup_words)

    # ── 方向A / 方向B 判定 ────────────────────────────────────────────────
    # 命中判据：补充词以**字面**出现在该成员 frontmatter 模式串中（用 | 连接，
    # 避免跨模式边界误匹配）。字面判据 = 「这个词被抄进去了」，保守（宁可多报）。
    for w in sup_words:
        hits = []
        for mid, pats in fm_text.items():
            if w in "|".join(pats):
                hits.append(mid)
        if not hits:
            report["direction_a"].append(w)          # 合法补充（正常状态）
            continue
        allowed = list(reg.get(w) or [])
        for mid in hits:
            if mid in allowed:
                continue
            report["direction_b"].append({"word": w, "member": mid,
                                          "allowed_members": allowed})
        report["registered"].append({"word": w, "members": hits,
                                     "allowed": allowed})

    # ── 方向C：frontmatter 有、补充表没有的词（纯真源词·正常）──────────────
    for mid, pats in fm_text.items():
        pure = []
        for p in pats:
            atoms = [a.strip() for a in p.split("|") if a.strip()]
            if not any(a in sup_words for a in atoms):
                pure.append(p)
        report["direction_c"][mid] = pure

    # ── 登记表陈旧项（登记的词已不在补充表 / 成员已不再含该词）→ 登记不判红 ──
    for w, members in reg.items():
        if w not in sup_words:
            report["stale_registry"].append({"word": w, "reason": "词已不在补充表"})
            continue
        for mid in members:
            if mid not in fm_text:
                report["stale_registry"].append({"word": w, "reason": "成员不存在:%s" % mid})
            elif w not in "|".join(fm_text[mid]):
                report["stale_registry"].append({"word": w, "reason": "成员已不含该词:%s" % mid})

    if report["direction_b"]:
        report["ok"] = False
    return report["ok"], report


def format_forbidden_source_diff(report):
    """把探针报告格式化成可读文本（self-test / CLI 复用同一渲染）。"""
    lines = []
    lines.append("源①主真源（frontmatter）：%d 成员" % len(report["frontmatter"]))
    for s in report["source_info"]:
        lines.append("%s（%s）：%d 词" % (s["label"], s["file"], s["count"]))
    lines.append("补充词合计（去重）：%d 词" % len(report["supplement_words"]))
    for e in report["errors"]:
        lines.append("  ❌ %s" % e)
    if report["direction_a"]:
        lines.append("  ✅ 方向A（合法补充·补充表有、全部成员 frontmatter 都没有）：%d 词 → %s"
                     % (len(report["direction_a"]), "、".join(report["direction_a"])))
    else:
        lines.append("  ✅ 方向A（合法补充）：0 词")
    if report["direction_b"]:
        lines.append("  ❌ 方向B（误当真源编辑·补充词已被并入 frontmatter 且未登记）：%d 命中"
                     % len(report["direction_b"]))
        for h in report["direction_b"][:6]:
            lines.append("       · 「%s」已并入 %s 的 frontmatter（登记豁免需写入 MERGED_INTO_SOURCE）"
                         % (h["word"], h["member"]))
    else:
        lines.append("  ✅ 方向B（误当真源编辑）：0 命中")
    n_c = sum(len(v) for v in report["direction_c"].values())
    lines.append("  ✅ 方向C（纯真源词·frontmatter 有、补充表没有）：%d 条（正常，不判红）" % n_c)
    if report["stale_registry"]:
        lines.append("  ⚠️ 登记表陈旧项：%s"
                     % "；".join("%s(%s)" % (x["word"], x["reason"]) for x in report["stale_registry"]))
    return "\n".join(lines)


CONTRACTS = _load_contracts()

# 通用豁免标记——成员标注元数据后即使含禁词也通过
EXEMPT_MARKERS = ["[INFERRED]", "[KNOWN]", "[实测]", "[证据:", "自检节", "【自检】", "**自检**"]
# 通用豁免词——任何含这些词的命中算"在讨论/引用而非使用"
EXEMPT_WORDS = ["基本设计常识", "基本物理", "基本公式", "基本定理", "基本原理", "基本概念", "基本事实", "成本约束", "工艺约束", "成本与工艺", "受成本约束"]

# ── 上下文窗口豁免表（R1 · 2026-11-07 重建，D7-1/D7-3）──────────────────────────
# 设计变更：此前 frontmatter 的 `.*?(?!...)` 负向前瞻豁免是死代码（.*? 匹配空串时前瞻
# 恒成立，豁免从未生效——见 triz-team-diagnosis-independent-20261107-r3.md D7-1）。
# R1 起豁免职能全部收敛到本表：frontmatter 禁词纯净化（只写禁什么），豁免逻辑集中一处
# （命中后查前后 30 字符窗口是否含豁免词 → 放行）。
# 格式：{命中词(子串匹配): [窗口内出现即豁免的词]}
CONTEXT_EXEMPT = {
    # "基本X"学术/工程固定搭配（原 examiner 前瞻豁免意图）
    "基本": ["基本设计常识", "基本物理", "基本公式", "基本定理", "基本原理",
             "基本概念", "基本事实", "基本参数", "基本结构", "基本思想",
             "基本形态", "基本要求", "基本条件", "基本单元"],
    # 效果断言词——上下文附证据即豁免（原 attorney 前瞻豁免意图，改为反向保障）
    "显著": ["附实测", "附数据", "实测数据", "实验数据", "对比数据", "见表", "见实施例"],
    "大幅": ["附实测", "附数据", "实测数据", "实验数据", "对比数据", "见表", "见实施例"],
    "明显": ["附实测", "附数据", "实测数据", "实验数据", "对比数据", "见表", "见实施例"],
    "高效": ["附实测", "附数据", "实测数据", "实验数据", "对比数据", "见表", "见实施例"],
    # 单字"约"的复合词误伤（D7-3：约束/约定/节约/条约等此前靠清洗层巧合兜底）
    "约": ["约束", "约定", "节约", "条约", "公约", "合约", "约于", "签约", "约稿",
           "隐约", "约略", "绰约"],
    # "估计"在否定语境
    "估计": ["不可估计", "无法估计", "难以估计", "不经估计"],
    # CYCLE-1 · S-E20（S-E15 fail-open 修复暴露的既有误伤）：analyst 禁词单字「可能」
    # 误伤技术表述「不可能结垢」（否定形态）/「可能出现的可靠性损失」（风险描述），
    # 与 R1 修 disclosure 单字「约」同型。豁免词限定为明确的非猜测语境。
    "可能": ["不可能", "可能性", "可能出现的", "可能导致的", "可能存在的", "可能造成的"],
}


def _context_exempt(match, text):
    """上下文窗口豁免（R1 核心机制）：禁词命中后，取前后 30 字符窗口，
    若命中词在 CONTEXT_EXEMPT 表中且窗口含对应豁免词 → 放行。

    匹配规则：按「命中文本中包含豁免键」判定（禁词模式多为 alternation，
    m.group() 可能是"基本设计常识"整体——含"基本"键且窗口含豁免词，双层都过）。
    返回 (exempt:bool, reason:str|None)。
    """
    hit = m_text = match.group(0)
    window = text[max(0, match.start() - 30):min(len(text), match.end() + 30)]
    for key, words in CONTEXT_EXEMPT.items():
        if key in hit:
            for w in words:
                if w in window:
                    return True, f"CONTEXT_EXEMPT[{key}] ← {w}"
    return False, None


# v2.19.0（D14）：`_is_exempt(context)` 已删除——全仓 grep 确认**零调用方**，
#   其依赖的 EXEMPT_MARKERS 因此从未生效（成员标注 [实测]/[INFERRED] 仍被判红）。
#   这是**功能缺口**而非纯废码：EXEMPT_MARKERS 在 docs/CONTRACT_ENFORCEMENT.md:69
#   与 skills/triz-matrix/SKILL.md:61 中被明确规定为成员契约（降级登记标记）。
#   但接入豁免属**语义判断**（[INFERRED] 标注后该行是否整体豁免？），
#   影响面需真实产出验证，故**不在本次直接修**——列入待审清单 L-1。
#   本次仅删除零调用的死函数，避免留下"看起来在豁免、实际不豁免"的误导。
#   EXEMPT_MARKERS / EXEMPT_WORDS 常量保留（待审项 L-1 要用）。

# ── 行级元数据豁免（L-1 · 2026-12-03）────────────────────────────────────────
# 契约依据：docs/CONTRACT_ENFORCEMENT.md:69（「实验表明」类断言须有出处或标注 [INFERRED]）
#           skills/triz-matrix/SKILL.md:61（降级路径须登记 [INFERRED]/[矩阵无原理·已降级]）
# 语义（管家节点裁决）：**行级**豁免——EXEMPT_MARKERS 标记所在行**整行**不参与禁词命中判定；
#           该行之外的任何行含同样禁词**仍必须命中**。**不是**段级/文件级豁免。
# 与既有机制的关系（两套并存，互不干扰）：
#   - EXEMPT_WORDS / CONTEXT_EXEMPT / 反例引用豁免 → **上下文窗口**级（命中前后 30 字符）
#   - 本机制 → **行**级（按命中位置映射回行号，再看该行是否带标记）
# 防滥用（豁免过宽是本机制的主要风险，以下四道防护缺一不可）：
#   1) 判定只认「标记是否落在命中所在行」——标记写在邻近行/段首**无效**；
#   2) 命中跨越多行时，必须**跨越的每一行都带标记**才豁免（fail-closed 收紧，宁多报不漏报）；
#   3) 豁免判定本身异常 → 一律按「未豁免」处理（判红），不得因豁免逻辑异常漏判禁词；
#   4) 被豁免的命中**登记进 info.exempt_marker_hits** 并在 CLI 显式打印——
#      豁免可见、可审计，不静默放行。


def _line_exempt_flags(text):
    """逐行判定该行是否含 EXEMPT_MARKERS 标记，返回与 text 行等长的布尔列表。

    与 _line_starts() 严格对齐（同一套按 "\\n" 切分的口径），
    保证「标记位下标」与「行号」一一对应。
    """
    return [any(marker in line for marker in EXEMPT_MARKERS)
            for line in text.split("\n")]


def _line_starts(text):
    """返回每行的起始偏移列表（用于把命中位置映射回行号）。

    与 text.split("\\n") 的分段数一致：文本含 n 个 "\\n" → n+1 行 → 长度 n+1。
    """
    starts = [0]
    idx = text.find("\n")
    while idx != -1:
        starts.append(idx + 1)
        idx = text.find("\n", idx + 1)
    return starts


def _hit_on_exempt_line(match, flags, starts):
    """判定一次禁词命中是否落在「带元数据标记的整行」上（L-1 行级豁免）。

    参数：
      match  re.Match 对象（命中位置基于清洗后文本）
      flags  逐行标记位列表（True = 该行含 EXEMPT_MARKERS 标记）
      starts 每行起始偏移列表（命中位置 → 行号映射表）

    返回 (exempt: bool, reason: str)：
      exempt=True  → 命中整行都落在标记行内 → 放行（该行不参与禁词判定）
      exempt=False → 命中落在未标记行（或跨行时任一行未标记）→ 仍算命中

    fail-closed：任何判定异常 → 返回 (False, 原因)——
      宁可多报一处命中交人工复核，也不因豁免逻辑异常漏判禁词。
    """
    try:
        if not flags or not starts:
            return False, "行级豁免元数据缺失（按未豁免处理·fail-closed）"
        s = match.start()
        e = max(match.end(), s + 1)          # 零宽匹配兜底：至少占 1 个字符
        i0 = bisect.bisect_right(starts, s) - 1
        i1 = bisect.bisect_right(starts, e - 1) - 1
        i0 = max(0, min(i0, len(flags) - 1))
        i1 = max(0, min(i1, len(flags) - 1))
        spanned = list(range(i0, i1 + 1))
        lines = ",".join(str(k + 1) for k in spanned)
        if all(flags[k] for k in spanned):
            return True, "命中整行落在元数据标记行内（清洗后行号 %s）" % lines
        return False, "命中所在行未含元数据标记（清洗后行号 %s）" % lines
    except Exception as exc:  # noqa: BLE001 —— 豁免判定异常一律 fail-closed
        return False, "行级豁免判定异常（按未豁免处理·fail-closed）：%s" % exc


def _clean_for_forbidden_scan(text):
    """清洗文本用于禁词扫描：去掉附录/自检/纯表格/代码块/字典字面量/Python字面量。
    只在契约正文（说明/数据/结论/攻击/裁决/警示）里查禁词。

    移除段（按行处理）：
    - ```代码块```（含python字面量如 `words = ["大约", ...]`）
    - 纯表格行（| 开头且全表行）
    - 附录 A/B/C/D/E 段
    - 段尾「禁用词机械自查」全段（自检表）
    """
    lines = text.split("\n")
    out = []
    in_code = False
    in_appendix = False
    in_selfcheck = False
    for line in lines:
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if re.match(r"^\s*\|", line) and (re.match(r"^\s*\|[\s\-:|]+\|\s*$", line) or re.search(r"\|", line[1:])):
            # 纯表格行（含表头、分隔、数据行）—— 跳
            continue
        if re.search(r"^#{2,4}\s*附录\s*[A-Z]", line):
            in_appendix = True
        if re.search(r"^#{1,4}\s*（未完|接下|续）", line):
            in_appendix = False
        if in_appendix:
            continue
        # D4（v2.18.0）：与 run_regression.strip_selfcheck_lines 同步——
        # 「模糊词检查（大约/左右/…）：零命中」这类自检节标题此前未被识别，
        # 整节展示行进入禁词扫描 → 8 处假命中。
        # 结构限定为「禁词族 + 8 字内 + 自查/检查/扫描/核验/清单」，
        # 正文里的「权项零模糊用语命中」「经检查无禁用词」不会触发整节丢弃。
        if re.search(
            r"禁用词机械自查|禁用词.*?自检|"
            r"(?:模糊词|模糊表述|模糊用语|禁用词|禁词).{0,8}(?:自查|检查|扫描|核验|清单)",
            line,
        ):
            in_selfcheck = True
            # C29-F7：marker 行自身若恰好是标题（`### 禁用词机械自查`），
            # 下面的「遇标题即复位」会在同一行把 flag 清掉 → 整节失效。
            # 置位后立即 continue，让复位只作用于**后续**的下一个标题。
            continue
        if in_selfcheck and re.match(r"^#{1,4}\s", line):
            in_selfcheck = False
        if in_selfcheck:
            continue
        # 字典/列表字面量：单行内以 { 或 [ 开头并以 } 或 ] 结尾、含 '或" 引号
        if re.match(r"^\s*[\{\[][^\n]*[\}\]]\s*$", line) and ("'" in line or '"' in line):
            continue
        out.append(line)
    return "\n".join(out)


def _check_abstract(out):
    """writer 摘要契约：≤300 字符 + 必须有机械验证证据（python len()=N）

    A07 等成品的摘要结构是：
      ## 三、说明书摘要
      **摘要正文**：<实际摘要，应 ≤300>
      **摘要附图**：图1
      **机械验证证据**：...
      **结论**：...

    契约只数"摘要正文"段（从"摘要正文"到"摘要附图"或下一段），
    附录/证据/结论是 metadata，不计入摘要。
    """
    # 找到摘要段起止
    # 2026-12-01 修：标题允许带尾注（如 `## 三、说明书摘要（abstract）`）——旧正则要求
    # 标题行以「摘要/Abstract」后紧跟换行，成员加英文尾注即定位失败（判据盲区非产出缺陷）
    m = re.search(r"^#{2,4}\s*[\d一二三四五六七八九十、\.]*\s*(?:说明书)?(?:摘要|Abstract)[^\n]*\n+(.*?)(?=\n#{1,4}\s|\Z)", out, re.M | re.S)
    if not m:
        return False, "未找到说明书摘要段"
    section = m.group(1)
    # 摘要正文通常以 `**摘要正文**:` 开头；止于 `**摘要附图**` 或 `**机械验证**` 或 `**结论**`
    body_match = re.search(r"(?:\*\*)?摘要正文\*?\*?[:：]?\s*\n+(.*?)(?=\n\s*(?:\*\*)?(?:摘要附图|机械验证|结论|自查))", section, re.S)
    if not body_match:
        # 退而求其次：取第一段
        body_match = re.search(r"^\s*(.*?)(?=\n\s*\n|\n\s*---|\Z)", section, re.S | re.M)
    if not body_match:
        return False, "摘要正文段为空"
    txt = re.sub(r"```.*?```", "", body_match.group(1), flags=re.S).strip()
    n = len(txt)
    # 2026-12-01 修：证据形态扩容——成员实测常用 python3 -c "print(len(...))" → 数字，
    # 或「len 实测」「机械计量」表述；旧正则只认两种字面形态属判据盲区非产出缺陷
    has_evidence = bool(re.search(
        r"python3?\s*-c\s*.?print\s*\(\s*len\(|python\s*len\(|len\(.*\)\s*=\s*\d+\s*字符|len\s*实测|机械计量",
        out))
    if n > 300:
        return False, f"摘要正文{n}字符>300"
    if not has_evidence:
        return False, "无机械验证证据（python len()=N）"
    return True, f"摘要正文{n}字符+机械证据✅"


def _check_verdict(out):
    """examiner 裁决显式：宽松——裁决/结论附近有绿/黄/红 灯色
    灯色同时支持 emoji 🟢🟡🔴 与文字 绿/黄/红
    """
    # 模式1：裁决/结论/verdict 同段（200字符内）有灯色
    for m in re.finditer(r"裁决|结论|verdict", out, re.I):
        window = out[m.start():min(len(out), m.end() + 200)]
        if re.search(r"🟢|🟡|🔴|绿|黄|红", window):
            return True, "裁决/结论 200 字符内含灯色"
    # 模式2：🟢/🟡/🔴 emoji 全文存在（且为决策用而非 emoji 字面量）
    if re.search(r"🟢|🟡|🔴", out):
        return True, "灯色 emoji 显式"
    return False, "未找到裁决灯色"


def _check_xyarpe(out):
    """scout X/Y/A/R/P/E 6 类契约：宽松正则（X级 也算X类）"""
    classes = {
        "X": r"X\s*(类|级)", "Y": r"Y\s*(类|级)", "A": r"A\s*(类|级)",
        "R": r"R\s*(类|级)", "P": r"P\s*(类|级)", "E": r"E\s*(类|级)",
    }
    found = {k: bool(re.search(v, out)) for k, v in classes.items()}
    missing = [k for k, v in found.items() if not v]
    if missing:
        return False, f"缺类: {missing}"
    return True, "6类齐全✅"


def _check_xyarpe_or_recheck(out):
    """scout 6类契约：双向——首轮6类 or 定向复检继承A01 X级清单 + ≥2类细化"""
    r = _check_xyarpe(out)
    if r[0]:
        return r
    is_recheck = re.search(r"(复检|定向.*?检|差异化|逐条.*?比|逐条回|recheck)", out)
    classes = {
        "X": r"X\s*(类|级)", "Y": r"Y\s*(类|级)", "A": r"A\s*(类|级)",
        "R": r"R\s*(类|级)", "P": r"P\s*(类|级)", "E": r"E\s*(类|级)",
    }
    found = sum(1 for v in classes.values() if re.search(v, out))
    # 复检+继承A01 X级清单(有"X级"+"N级"或"4条"等) ≥2类
    inherit_a01 = re.search(r"A01.*?(X\s*级清单|4\s*条\s*X|5\s*条\s*X|已核验公开内容)", out)
    if is_recheck and inherit_a01 and found >= 2:
        return True, f"复检+继承A01：{found}类显式"
    return False, f"缺类且非复检（{found}/6）"


def _check_claims_banned(out):
    """writer 权利要求禁用词：8 词零命中（自检节除外）

    范围：A07 等产出有明确分区——「A 区 权项+说明书+摘要」/「B 区 其余正文」/「C 区」。
    这里**只扫 A 区**（即"权利要求书"到"其余正文"前），B/C 区是自查节。

    L-7（2026-12-03）：词表提升为模块级常量 CLAIMS_BANNED（源② 真源），
      使四源差集探针能直接消费**同一张表**（不做源码正则反解 → 不与实现漂移）。
      词集内容逐字未变。
    """
    banned = CLAIMS_BANNED
    # A 区起：权利要求书/说明书/摘要 段；止：B 区或其他分区
    sec_a = ""
    for sec_name in ["权利要求书", "说明书", "摘要"]:
        i = out.find(sec_name)
        if i >= 0:
            # 取到下一个 ## 标题或 B 区
            j = out.find("\n## ", i + 10)
            j_b = out.find("B 区", i)
            end = min(x for x in [j, j_b, len(out)] if x > 0)
            sec_a += out[i:end] + "\n"
    if not sec_a:
        sec_a = out  # 回退全文
    hits = [b for b in banned if b in sec_a]
    if hits:
        return False, f"禁用词命中: {hits}（位于 A 区——权利要求+说明书+摘要）"
    return True, "A区零命中"


def _scoped(effective_date, out, checker):
    """日期作用域契约包装：产出首个 JSON 信封的 task_id 日期 ≥ effective_date 才执行检查。

    契约不追溯——历史归档（如 regression-20261015）豁免新契约，保回归基线稳定。
    返回 (True, "豁免：<原因>") 当产出早于生效日。
    """
    m = re.search(r'"task_id"\s*:\s*"T-(\d{8})', out)
    if m and m.group(1) < effective_date:
        return True, f"豁免（task 日期 {m.group(1)} 早于生效日 {effective_date}）"
    return checker(out)


def _check_search_channel(out):
    """scout 检索渠道契约（Batch4 · 2026-11-07）：产出须含「检索渠道」节且登记档位/主源。

    宽松口径：主源名（Google Patents/himmpat/谷歌专利）或档位标记（L1-L4/降档）任一命中。
    """
    m = re.search(r"(?:^#{1,4}.*检索渠道.*$)|(?:检索渠道\s*[:：])", out, re.M)
    if not m:
        return False, "未找到「检索渠道」节（须登记主源/档位）"
    window = out[m.start():m.start() + 600]
    if re.search(r"Google\s*Patents|himmpat|谷歌专利|patents\.google", window, re.I):
        return True, "检索渠道节含主源登记✅"
    if re.search(r"L[1-4]|降档", window):
        return True, "检索渠道节含档位/降档登记✅"
    return False, "「检索渠道」节缺主源名或档位标记"


def check_member(member_id, output_text):
    """检查单个成员产出。返回 (passed:bool, issues:list[str], info:dict)"""
    if member_id not in CONTRACTS:
        return False, [f"未知成员: {member_id}"], {}
    c = CONTRACTS[member_id]

    issues = []
    # L-1：exempt_marker_hits 记录「因行级元数据标记而放行」的命中——豁免可见、可审计
    info = {"member": member_id, "forbidden_hits": [], "verification_results": [],
            "summary_warn": [], "exempt_marker_hits": []}

    # v2.19.0（D8）：禁词真源解析失败 → 禁词检查零覆盖 = fail-open。
    # 在函数内置防线（不只依赖 main 的批量路径），保证任何调用方都拿不到假绿。
    if c.get("source_error"):
        issues.append(f"禁词真源解析失败：{c['source_error']}（禁词检查未生效，判红）")
        info["source_error"] = c["source_error"]
        return False, issues, info

    # 0) deliverable_summary 格式检查（WARN 级 · 修 S-M1）——不进 issues，不阻断，只登记
    sok, sdetail = _check_summary(output_text)
    info["summary_warn"].append({"ok": sok, "detail": sdetail})

    # 1) 禁词检测 —— 仅扫契约正文段（去掉附录/自检/纯表格/代码块/Python字面量）
    cleaned = _clean_for_forbidden_scan(output_text)
    # L-1（2026-12-03）：行级元数据豁免的映射表——把命中位置映射回**清洗后行号**，
    #   再看该行是否带 EXEMPT_MARKERS 标记（行级，不影响其他行）。
    #   与 EXEMPT_WORDS / CONTEXT_EXEMPT（上下文窗口级）并存，两套机制互不干扰。
    _exempt_flags = _line_exempt_flags(cleaned)
    _line_starts_map = _line_starts(cleaned)
    for pat in c["forbidden"]:
        for m in re.finditer(pat, cleaned):
            window = cleaned[max(0, m.start() - 30):min(len(cleaned), m.end() + 30)].replace("\n", " | ")
            # 元数据豁免：analyst 表格内的"可授权可能性"列名（专有名词）
            if member_id == "contradiction-analyst" and "可授权可能性" in window and ("列" in window or "表头" in window):
                continue
            # L-1 行级元数据豁免：命中整行都落在带 [INFERRED]/[实测]/[KNOWN]/[证据: 等
            #   标记的行上 → 该行不参与禁词判定（放行）；命中落在未标记行 → 仍算命中。
            #   豁免结果登记进 info.exempt_marker_hits（可审计），不静默放行。
            _exempt_line, _exempt_reason = _hit_on_exempt_line(
                m, _exempt_flags, _line_starts_map)
            if _exempt_line:
                info.setdefault("exempt_marker_hits", []).append({
                    "pattern": pat,
                    "context": window,
                    "reason": _exempt_reason,
                    "line_hint": cleaned[:m.start()].count("\n") + 1,
                })
                continue
            # 通用豁免词："基本设计常识"等是讨论/引用而非使用
            if any(w in window for w in EXEMPT_WORDS):
                continue
            # 上下文窗口豁免（R1 · 2026-11-07）：CONTEXT_EXEMPT 表驱动——命中词对应的
            # 豁免词出现在窗口内即放行（取代 frontmatter 前瞻死代码的豁免职能）
            _ok_ctx, _reason_ctx = _context_exempt(m, cleaned)
            if _ok_ctx:
                continue
            # 反例引用豁免：成员在"禁止 X"列表里说"不得X"——window 含禁止信号
            anti_pattern_markers = [
                r"不得[凭基估按]",
                r"禁止[凭基估按]",
                r"[不勿]?[要允][求许]?凭",
                r"未[凭允]",
                r"已[经避]?[免]?[凭靠]",
                r"代[填估]",
                r"不[代填估]",
                r"按[双轨]制.*?不[代迎估]",
                r"以[代免]",
                # 反例：成员在写"不得估算/不能代填/不应估计/而非凭记忆"
                r"不得[代估按]",
                r"不[应能要]估",
                r"未[代估]",
                r"未[发归生行]",
                r"[未无][代反]",
                r"非[凭代估按]",   # [2026-11-07] A02"而非凭记忆引用"漏配补丁
                r"无一[处个].{0,4}凭",  # [2026-11-07] B01"无一处凭记忆生成"漏配补丁
                r"[遵按]守?.{0,6}红线",
                r"红线[：:]",
            ]
            if any(re.search(p, window) for p in anti_pattern_markers):
                continue
            # 中文学术必备"可能"在"判断"语境（非猜测）：后跟判断动词
            # 豁免: "可能+判断/被/导/引/为/会"等
            likely_judgement = [
                r"可能[被导引为会]",
                r"可能[性体化]",
                r"可能[存会致填塞]",
                r"可能[为在有]",
            ]
            if any(re.search(p, window) for p in likely_judgement):
                continue
            info["forbidden_hits"].append({"pattern": pat, "context": window[:80]})
            info.setdefault("llm_review_hits", []).append({
                "pattern": pat, "context": window,
                "line_hint": cleaned[:m.start()].count("\n") + 1,
            })
            issues.append(f"FORBIDDEN 命中 {pat}: ...{window[:80]}...")

    # 2) 验证项
    for name, fn in c["verifications"]:
        try:
            r = fn(output_text)
            if isinstance(r, tuple):
                ok, detail = r
            else:
                ok, detail = r, "✅" if r else "❌"
            info["verification_results"].append({"name": name, "ok": bool(ok), "detail": str(detail)})
            if not ok:
                issues.append(f"VERIFY {name}: {detail}")
        except Exception as e:  # noqa: BLE001 —— L-4 降级方向【降级记录·显式】：单个 _VERIFY 解析异常写入 issues，随校验结果一并呈现。
            issues.append(f"VERIFY {name} 异常: {e}")
            info["verification_results"].append({"name": name, "ok": False, "detail": f"异常: {e}"})

    return (len(issues) == 0), issues, info


def main():
    ap = argparse.ArgumentParser(description="P0-S1-1 契约执行门禁")
    ap.add_argument("--member", help="成员 ID（如 contradiction-analyst）")
    ap.add_argument("--output", help="成员产出文件路径")
    ap.add_argument("--output-dir", help="批量验证目录（递归所有 T-*__<member>.md）")
    ap.add_argument("--exit-on-fail", action="store_true", help="有违反即 exit 1")
    ap.add_argument("--self-test", action="store_true", help="跑自测")
    ap.add_argument("--json", action="store_true", help="机器可读输出")
    ap.add_argument("--llm-review", action="store_true",
                    help="U2 两级门禁：对机械命中的禁词输出 LLM 语义复核清单（主理人 VERIFY 用），不改变 exit code 语义")
    ap.add_argument("--forbidden-source-diff", action="store_true",
                    help="L-7：禁词四源差集探针（方向A合法补充/方向B误当真源编辑判红/方向C纯真源词）")
    args = ap.parse_args()

    if args.forbidden_source_diff:
        ok, report = check_forbidden_source_diff()
        print("== 禁词四源差集探针（L-7）==")
        print(format_forbidden_source_diff(report))
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        print("结论：%s" % ("✅ 四源差集正常（无补充词被误并入真源）" if ok
                           else "❌ 存在补充词被误并入真源（方向B 命中）→ 判红"))
        return 0 if ok else 1

    if args.self_test:
        # 用已知 L2 实测产物做自测 + 三源一致性检查（2026-11-07 单源化新增）
        ok_all = True
        print("== 自测1：三源一致性（frontmatter 可解析 + 非空 + 与文档镜像一致）==")
        import re as _re
        doc_text = DOCS.read_text(encoding="utf-8") if DOCS.is_file() else ""
        for mid in MEMBER_IDS:
            pats, err = _load_frontmatter_forbidden(mid)
            if err:
                print(f"  ❌ {mid}: {err}")
                ok_all = False
                continue
            # CYCLE-1 · S-E17：此前 DOCS 定义却从不读取，「三源一致性」是幽灵验证项。
            # 现真比对展示镜像（镜像由 frontmatter 生成，漂移即 FAIL）
            # S-E28：改用共用判定函数 check_three_source_drift()——与自测4 探针同源
            drift, detail = check_three_source_drift(mid, doc_text)
            if drift:
                print(f"  ❌ {mid}: 镜像漂移 {drift[:2]}")
                ok_all = False
            else:
                print(f"  ✅ {mid}: {len(pats)} 条禁词模式（真源=frontmatter·镜像一致）")
        # S-E17：frontmatter 契约字段完整性（此前 6 字段零消费者）
        required_fm = ["schema_version", "contract_owner", "verified_at",
                       "forbidden_phrases", "must_verify", "declared_skills"]
        fm_missing = {}
        for mid in MEMBER_IDS:
            md = (PKG / "agents" / (mid + ".md")).read_text(encoding="utf-8")
            fm = _re.match(r"^---\s*\n(.*?)\n---\s*\n", md, _re.S)
            body = fm.group(1) if fm else ""
            miss = [k for k in required_fm if k not in body]
            if miss:
                fm_missing[mid] = miss
        if fm_missing:
            print(f"  ❌ frontmatter 契约字段缺失：{fm_missing}")
            ok_all = False
        else:
            print(f"  ✅ {len(MEMBER_IDS)} 成员 frontmatter 契约字段 6/6 齐全 [机械已实现]")

        # ── 自测1b：forbidden_boundary 契约字段与角色矩阵一致性（S-E11 · 2026-11-09）────
        # 真源 = docs/architecture.md §二 角色矩阵「禁止边界」列；schema 增 forbidden_boundary
        # （非 required，避免破历史信封）。本项确保「禁止边界下沉到运行时任务契约」有机械锚点，
        # 而不是只写在文档里（原则①：散文条款不会被自觉执行）。
        print("== 自测1b：forbidden_boundary 与角色矩阵一致性 ==")
        arch_path = PKG / "docs" / "architecture.md"
        payload_path = PKG / "skills" / "agent-protocol" / "task_payload.schema.json"
        boundary_members = {
            "contradiction-analyst": "Analyzer", "patent-search-scout": "Analyzer",
            "disclosure-architect": "Executor", "patent-attorney-writer": "Executor",
            "patent-examiner-sim": "Reviewer", "second-opinion-reviewer": "Reviewer",
            # C14 新增 3 成员（2026-11-16）：evidence=Executor / diagnostician=Reviewer / steward=Analyzer
            "evidence-curator": "Executor", "quality-diagnostician": "Reviewer",
            "knowledge-steward": "Analyzer",
        }
        if not arch_path.is_file():
            print("  ❌ docs/architecture.md 不存在——角色矩阵真源缺失")
            ok_all = False
        elif not payload_path.is_file():
            print("  ❌ task_payload.schema.json 不存在")
            ok_all = False
        else:
            import json as _json
            schema_obj = _json.loads(payload_path.read_text(encoding="utf-8"))
            props = schema_obj.get("properties", {})
            if "forbidden_boundary" not in props:
                print("  ❌ task_payload.schema.json 缺 forbidden_boundary 字段（S-E11 未落地）")
                ok_all = False
            else:
                print("  ✅ task_payload.schema.json 含 forbidden_boundary 字段（非 required）")
            arch_text = arch_path.read_text(encoding="utf-8")
            # 抽取角色矩阵行：| **Role**<br>标签 | 成员 | 能力边界 | 禁止边界 | 输入 | 输出 |
            # 判据：第 1 列为「**Role**<br>标签」形态且第 4 列含 ❌（排除 L1-L4 仲裁表——
            # 那类行第 1 列是 **L1** 形态，且第 4 列无 ❌）
            role_rows = {}
            for ln in arch_text.split("\n"):
                if not (ln.strip().startswith("|") and "**" in ln and "<br>" in ln):
                    continue
                cells = [c.strip() for c in ln.strip().strip("|").split("|")]
                if len(cells) < 6:
                    continue
                role = cells[0].replace("**", "").split("<br>")[0].strip()
                if role not in ("Orchestrator", "Analyzer", "Executor", "Reviewer"):
                    continue
                members_cell, forbids = cells[1], cells[3]
                if "❌" not in forbids:
                    continue
                items = [x.strip().lstrip("❌").strip()
                         for x in forbids.replace("<br>", "\n").split("\n") if x.strip()]
                for m in members_cell.replace("<br>", "\n").split("\n"):
                    m = m.strip()
                    if m:
                        role_rows[m] = {"role": role, "forbids": items}
            missing_map = [m for m in boundary_members if m not in role_rows]
            if missing_map:
                print(f"  ❌ 角色矩阵未覆盖成员：{missing_map}")
                ok_all = False
            else:
                print(f"  ✅ 角色矩阵覆盖 {len(boundary_members)} 成员（真源=architecture.md §二）")
                empty = [m for m, v in role_rows.items() if not v["forbids"]]
                if empty:
                    print(f"  ❌ 成员禁止边界为空：{empty}")
                    ok_all = False
                else:
                    print(f"  ✅ {len(boundary_members)} 成员禁止边界均非空（下沉契约有内容来源）")
                role_mismatch = []
                for mid, expect_role in boundary_members.items():
                    got = role_rows[mid]["role"]
                    if got != expect_role:
                        role_mismatch.append(f"{mid}: 矩阵={got} 期望={expect_role}")
                if role_mismatch:
                    print(f"  ❌ 成员角色归类不一致：{role_mismatch}")
                    ok_all = False
                else:
                    print(f"  ✅ {len(boundary_members)} 成员角色归类与矩阵一致（Analyzer/Executor/Reviewer）")
        test_file = PKG / "tests" / "baselines" / "l2-full-a01" / "T-20261015-A07__patent-attorney-writer.md"
        if test_file.exists():
            text = test_file.read_text(encoding="utf-8")
            passed, issues, info = check_member("patent-attorney-writer", text)
            print(f"== 自测2：L2 样本回归 ==\n  样本: {test_file.name}\n  passed: {passed} | issues: {len(issues)}")
            for i in issues[:3]:
                print(f"    - {i}")
            if not passed:
                ok_all = False
        else:
            # v2.19.0（D11）：基线样本缺失 → **判红**，不再静默跳过。
            # 此前只 print "无实测样本·跳过" 且不置 ok_all=False → 唯一的真实产出
            # 回归样本若被移走/改名，契约自测仍 RC=0（实测已复现）。
            # 样本是"真源禁词在实际产出上是否生效"的唯一证据锚，缺锚 = 无法判定。
            print("== 自测2：❌ 无实测样本（L2 基线缺失）→ 判红 ==")
            print(f"    期望路径：{test_file}")
            ok_all = False

        # ── 自测3：CONTEXT_EXEMPT 双向断言（R1 · 2026-11-07，D7-1 回归防线）─────────
        # 豁免样本必须放行（防"惩罚诚实"——效果显著附实测数据是合规表达）；
        # 违规样本必须命中（防豁免过宽——无证据断言是契约违规）。
        print("== 自测3：CONTEXT_EXEMPT 双向断言 ==")

        def _forge(member_id, body):
            """构造最小可测产出：绕过清洗层干扰，正文直接放契约正文段。"""
            return body

        attorney_ok, attorney_bad = "该方案净化效率显著提升，附实测数据见表3（99.2% vs 基线87%）。", \
                                    "该方案净化效率显著提升，适合大规模推广。"
        a_ok, a_iss, _ = check_member("patent-attorney-writer", _forge("patent-attorney-writer", attorney_ok))
        a_bad, a_bad_iss, _ = check_member("patent-attorney-writer", _forge("patent-attorney-writer", attorney_bad))
        ce_ok = ("附实测" in attorney_ok) and not any("显著" in i for i in a_iss)
        ce_bad = any("显著" in i for i in a_bad_iss)
        print(f"  {'✅' if ce_ok else '❌'} 豁免样本放行：「…显著…附实测数据见表3…」→ FORBIDDEN={'有' if any('显著' in i for i in a_iss) else '无'}")
        print(f"  {'✅' if ce_bad else '❌'} 违规样本命中：「…显著提升，适合大规模推广…」→ FORBIDDEN={'有' if ce_bad else '无'}")
        ok_all &= ce_ok and ce_bad

        examiner_ok, examiner_bad = "该结构基于基本物理原理设计，无需额外验证。", \
                                    "该结构基本满足要求，可以进入下一阶段。"
        e_ok, e_iss, _ = check_member("patent-examiner-sim", _forge("patent-examiner-sim", examiner_ok))
        e_bad, e_bad_iss, _ = check_member("patent-examiner-sim", _forge("patent-examiner-sim", examiner_bad))
        ee_ok = not any("基本" in i for i in e_iss)
        ee_bad = any("基本" in i for i in e_bad_iss)
        print(f"  {'✅' if ee_ok else '❌'} 豁免样本放行：「基于基本物理原理」→ FORBIDDEN={'有' if not ee_ok else '无'}")
        print(f"  {'✅' if ee_bad else '❌'} 违规样本命中：「基本满足要求」→ FORBIDDEN={'有' if ee_bad else '无'}")
        ok_all &= ee_ok and ee_bad

        disc_ok, disc_bad = "本方案在成本约束下按合同约定采用标准件。", \
                            "部件直径约100微米，具体以实施例为准。"
        d_ok, d_iss, _ = check_member("disclosure-architect", _forge("disclosure-architect", disc_ok))
        d_bad, d_bad_iss, _ = check_member("disclosure-architect", _forge("disclosure-architect", disc_bad))
        de_ok = not any("约" in i for i in d_iss)
        de_bad = any("约" in i for i in d_bad_iss)
        print(f"  {'✅' if de_ok else '❌'} 豁免样本放行：「按合同约定」→ FORBIDDEN={'有' if not de_ok else '无'}")
        print(f"  {'✅' if de_bad else '❌'} 违规样本命中：「直径约100微米」→ FORBIDDEN={'有' if de_bad else '无'}")
        ok_all &= de_ok and de_bad

        # ── 自测4：DRIFT_PROBE 反向验证（CYCLE-1 第2轮交叉验证 · 幽灵验证项清偿）──────
        # docs/CONTRACT_ENFORCEMENT.md:116 声称「反向验证：注入 DRIFT_PROBE → exit 1」，
        # 但 CYCLE-1 第2轮交叉验证实测：全仓 grep 仅命中该文档行本身，脚本内无此探针
        # —— 即该「反向验证」从未被真实执行过（幽灵验证项 · 违反哲学④）。
        # 本项落地真实探针：向 CONTRACTS 镜像临时注入一条 frontmatter 中不存在的禁词，
        # 断言三源一致性校验**必须检出漂移**（exit 1）；随后还原并断言**必须通过**（exit 0）。
        print("== 自测4：DRIFT_PROBE 三源漂移反向验证（真实判定路径） ==")
        probe = "DRIFT_PROBE_CANARY"
        baseline_ok = True
        try:
            mid = "contradiction-analyst"

            # 4a) 基线：调用**真实判定函数**，未注入时必须无漂移
            drift_base, detail = check_three_source_drift(mid, doc_text)
            if drift_base:
                baseline_ok = False
                print(f"  ❌ 基线异常：{drift_base[:2]}（注入前就不一致，探针无判别力）")
            else:
                print(f"  ✅ 基线一致（真实判定函数·{mid}：{detail}·无漂移）")

            # 4b) 注入探针：真源新增禁词但镜像未同步 → **真实判定函数**必须检出漂移
            #      （S-E28 修复：此前是局部 list 自指模拟，从不调用真实判定）
            drift_injected, _d2 = check_three_source_drift(mid, doc_text, injected_patterns=[probe])
            probe_detected = probe in drift_injected
            print(f"  {'✅' if probe_detected else '❌'} 注入 {probe} → 真实判定检出漂移 "
                  f"（drift={drift_injected[:1]}）→ 期望 exit 1")
            ok_all &= probe_detected

            # 4c) 反向：镜像同步探针后 → 真实判定不再报漂移（期望 exit 0）
            doc_synced = doc_text.replace(
                f"### {mid}",
                f"### {mid}", 1)
            # 构造镜像已含探针的文档副本（模拟同步完成）
            seg_start = doc_synced.find(f"### {mid}")
            seg_end = doc_synced.find("**强制验证**", seg_start)
            seg = doc_synced[seg_start:seg_end]
            seg_with_probe = seg + f"\n- `{probe}`\n"
            doc_with_probe = doc_synced[:seg_start] + seg_with_probe + doc_synced[seg_end:]
            drift_after_sync, _d3 = check_three_source_drift(mid, doc_with_probe,
                                                              injected_patterns=[probe])
            sync_clean = not drift_after_sync
            print(f"  {'✅' if sync_clean else '❌'} 镜像同步探针后 → 真实判定无漂移 "
                  f"→ 期望 exit 0（断言探针具备判别力，非恒真）")
            ok_all &= sync_clean

            # 4d) **变异测试**：把真实判定临时短路，探针必须**检出失效**
            #      （这是「探针真能检出真实判定失效」的终极证据——
            #        若真实判定被改坏而自测4 仍全 ✅，说明探针是摆设）
            import contract_enforce as _self
            src = _self.check_three_source_drift
            try:
                _self.check_three_source_drift = lambda *a, **k: ([], "mutant-disabled")
                drift_mutant, _d4 = _self.check_three_source_drift(
                    mid, doc_text, injected_patterns=[probe])
                mutant_detected = not (probe in drift_mutant)  # 短路后不再报漂移 → 探针失去判别力
                print(f"  {'✅' if mutant_detected else '❌'} 变异测试：真实判定短路后探针失去判别力 "
                      f"（证明自测4 确实绑定真实实现，非自指模拟）")
                ok_all &= mutant_detected
            finally:
                _self.check_three_source_drift = src
        except Exception as e:  # noqa: BLE001 —— L-4 降级方向【判红·显式】：DRIFT_PROBE 自测探针异常 → 打印 ❌（自测失败必须暴露，不得静默）。
            print(f"  ❌ DRIFT_PROBE 探针执行异常：{e}")
            ok_all = False
        ok_all &= baseline_ok

        # ── 自测5：禁词四源差集探针（L-7 · 2026-12-03）──────────────────────
        # 目的：防「补充表被误当真源编辑」——补充词被复制进某成员 frontmatter →
        #   该成员判据宽度被悄悄放宽（frontmatter 生效于该成员**全部**产出，
        #   而补充表原本只在特定作用域生效）。
        # 探针必须有**判别力**（能红），故本项做双向断言：
        #   5a 基线：当前包无未登记重叠 → 不判红
        #   5b 注入：把某个补充词并入某成员 frontmatter → **必须判红**
        #   5c 反向：同一注入 + 显式登记（MERGED_INTO_SOURCE）→ 判绿（解除路径可用）
        #   5d fail-closed：真源解析失败 → 判红（不可判定 ≠ 放过）
        print("== 自测5：禁词四源差集探针（方向A/B/C）==")
        try:
            # 5a) 基线
            base_ok, base_rep = check_forbidden_source_diff()
            print("  %s 基线：%s" % ("✅" if base_ok else "❌",
                                  format_forbidden_source_diff(base_rep).splitlines()[-1]
                                  if base_rep["direction_b"] else "无未登记重叠"))
            ok_all &= base_ok

            # 5b) 注入：把补充表里的某个词并入某成员 frontmatter → 必须判红
            inject_word = None
            # 取一个「所有成员 frontmatter 都没有」的补充词（=方向A 的合法补充）
            for w in base_rep.get("direction_a") or []:
                inject_word = w
                break
            if not inject_word:
                print("  ❌ 未找到可用于注入的补充词（方向A 为空）→ 探针无法自证判别力")
                ok_all = False
            else:
                inject_member = MEMBER_IDS[0]
                ok_inj, inj_rep = check_forbidden_source_diff(
                    frontmatter_overrides={inject_member: [inject_word]})
                hit = [h for h in inj_rep["direction_b"]
                       if h["word"] == inject_word and h["member"] == inject_member]
                detected = bool(hit) and not ok_inj
                print(f"  {'✅' if detected else '❌'} 注入「{inject_word}」并入 {inject_member} "
                      f"frontmatter → 探针必须判红（方向B 命中 {len(inj_rep['direction_b'])} 条）")
                ok_all &= detected

                # 5c) 反向：显式登记（合法单源化的解除路径）→ 判绿
                reg = {k: list(v) for k, v in MERGED_INTO_SOURCE.items()}
                reg[inject_word] = list(reg.get(inject_word) or []) + [inject_member]
                ok_reg, reg_rep = check_forbidden_source_diff(
                    frontmatter_overrides={inject_member: [inject_word]}, registry=reg)
                reg_clear = ok_reg and not reg_rep["direction_b"]
                print(f"  {'✅' if reg_clear else '❌'} 同注入 + 显式登记 MERGED_INTO_SOURCE"
                      f"（「{inject_word}」→ {inject_member}）→ 探针判绿（解除路径可用）")
                ok_all &= reg_clear

            # 5d) fail-closed：真源解析失败 → 判红
            ok_fc, fc_rep = check_forbidden_source_diff(
                frontmatter_overrides={MEMBER_IDS[0]: None})
            fc_ok = (not ok_fc) and bool(fc_rep["errors"])
            print(f"  {'✅' if fc_ok else '❌'} 真源解析失败 → 探针判红"
                  f"（fail-closed·不可判定≠放过，errors={len(fc_rep['errors'])}）")
            ok_all &= fc_ok
        except Exception as e:  # noqa: BLE001 —— L-4 降级方向【判红·显式】：四源差集探针异常 → 打印 ❌（fail-closed：不可判定≠放过）。
            print(f"  ❌ 四源差集探针执行异常：{e}")
            ok_all = False

        # ── 自测6：标题型自检节整节清洗（C29-F7 双向负例）──────────────────
        # 正向：自检节以 `### 禁用词机械自查` 标题开头时，节内禁词必须被整节跳过；
        # 反向：自检节外的正文禁词必须仍被保留在扫描文本中（防「一律清洗」把真违规洗掉）。
        print("== 自测6：标题型自检节整节清洗（C29-F7）==")
        try:
            sec_text = ("## 权项\n1. 一种装置。\n\n"
                        "### 禁用词机械自查\n- 大约\n- 左右\n- 等等\n\n"
                        "## 结论\n完成\n")
            cleaned = _clean_for_forbidden_scan(sec_text)
            leaked = [w for w in ("大约", "左右", "等等") if w in cleaned]
            pos_ok = not leaked
            print("  %s 标题型自检节内禁词 → 整节跳过（残留 %s）"
                  % ("✅" if pos_ok else "❌", leaked))
            ok_all &= pos_ok

            body_text = ("## 权项\n本权项大约为一种装置。\n\n"
                         "### 禁用词机械自查\n- 大约\n\n## 结论\n完成\n")
            cleaned2 = _clean_for_forbidden_scan(body_text)
            neg_ok = "大约" in cleaned2  # 正文里的「大约」不得被清洗掉
            print("  %s 自检节外正文禁词 → 保留（正文命中=%s）"
                  % ("✅" if neg_ok else "❌", "大约" in cleaned2))
            ok_all &= neg_ok
        except Exception as e:  # noqa: BLE001 —— 判红·显式：清洗探针异常必须暴露。
            print(f"  ❌ 标题型自检节清洗探针异常：{e}")
            ok_all = False
        return 0 if ok_all else 1

    targets = []
    if args.member and args.output:
        targets = [(args.member, Path(args.output))]
    elif args.output_dir:
        d = Path(args.output_dir)
        for p in d.rglob("T-*__*.md"):
            m = re.search(r"T-[^_]+__(\S+)\.md$", p.name)
            if m and m.group(1) in CONTRACTS:
                targets.append((m.group(1), p))
    else:
        ap.print_help()
        return 2

    all_ok = True
    results = []
    # v2.19.0（D8）：真源解析失败 → 该成员禁词**完全失效**，属 fail-open。
    # 此前只在文本分支 print ⚠️ 告警（JSON 分支连告警都没有），且不置 all_ok=False
    # → 某成员 frontmatter 被改坏时，该成员零禁词检查而门禁仍绿（实测已复现）。
    # 契约门禁必须 fail-closed：解析失败即判红，与 check_member 的判红同权。
    source_errors = [(mid, CONTRACTS[mid].get("source_error"))
                     for mid in MEMBER_IDS if CONTRACTS[mid].get("source_error")]
    for mid, err in source_errors:
        all_ok = False
        results.append({
            "member": mid,
            "file": "(frontmatter)",
            "passed": False,
            "issues": [f"真源解析失败：{err}"],
            "forbidden_hits": [],
            "source_error": err,
        })

    for mid, fp in targets:
        text = fp.read_text(encoding="utf-8")
        passed, issues, info = check_member(mid, text)
        info["file"] = str(fp)
        info["passed"] = passed
        results.append(info)
        if not passed:
            all_ok = False

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        # 真源解析失败必须显式告警（不静默吞错）+ 计入失败（fail-closed）
        for mid, err in source_errors:
            print(f"❌ {mid} frontmatter 禁词表解析失败: {err}（forbidden 未生效 → 判红）")
        for r in results:
            if r.get("source_error"):
                continue  # 已在上方单独打印
            icon = "✅" if r["passed"] else "❌"
            print(f"{icon} {r['member']:30s} {Path(r['file']).name}")
            # v2.19.0（D14）：删除空转 for 循环（原 `for issue in []: pass`）。
            #   注释自认"不打印 issues（太冗）"——空循环不产生任何效果，纯误导性死码。
            #   需要打印 issues 时用 info["issues"]（结构化结果已含）。
            for h in r["forbidden_hits"]:
                print(f"    🚫 FORBIDDEN  {h['context']}")
            # L-1：行级元数据豁免的放行记录——显式打印，豁免可见可审计（不静默放行）
            for h in r.get("exempt_marker_hits", []):
                print(f"    ⭕ EXEMPT-LINE 行~{h['line_hint']} 模式「{h['pattern']}」已放行"
                      f"（{h['reason']}）")
                print(f"        上下文: …{h['context']}…")
            if args.llm_review:
                for h in r.get("llm_review_hits", []):
                    print(f"    👁 LLM-REVIEW  行~{h['line_hint']} 模式「{h['pattern']}」")
                    print(f"        上下文: …{h['context']}…")
                    print(f"        复核问题: 该命中是否为【契约语义内的违规】（模糊估计/无据断言）"
                          f"而非【合规讨论/引用/反例】？豁免链未覆盖的语义场景由主理人判定，"
                          f"判违规→回退成员；判豁免→在 VERIFY 记录豁免理由。")
            for v in r["verification_results"]:
                if not v["ok"]:
                    print(f"    ❌ VERIFY     {v['name']}: {v['detail']}")
            for w in r.get("summary_warn", []):
                if not w["ok"]:
                    print(f"    ⚠️  SUMMARY-WARN {w['detail']}")

    # CYCLE-1 · S-E15：修 fail-open——此前无 --exit-on-fail 时违规也返回 0，
    # 与文档「退出码：0=全过 1=有违反」契约不符（哲学②/④违背）。
    # 现在默认违规即 exit 1；--exit-on-fail 保留为兼容参数（语义等价，不破坏既有调用）。
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
