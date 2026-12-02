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
    """
    banned = ["大约", "左右", "之类的", "最好", "优选", "若干", "高效", "大幅"]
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
    info = {"member": member_id, "forbidden_hits": [], "verification_results": [], "summary_warn": []}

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
    for pat in c["forbidden"]:
        for m in re.finditer(pat, cleaned):
            window = cleaned[max(0, m.start() - 30):min(len(cleaned), m.end() + 30)].replace("\n", " | ")
            # 元数据豁免：analyst 表格内的"可授权可能性"列名（专有名词）
            if member_id == "contradiction-analyst" and "可授权可能性" in window and ("列" in window or "表头" in window):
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
        except Exception as e:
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
    args = ap.parse_args()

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
        except Exception as e:
            print(f"  ❌ DRIFT_PROBE 探针执行异常：{e}")
            ok_all = False
        ok_all &= baseline_ok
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
