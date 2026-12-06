#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_regression.py — 回归测试集执行器（P2-9 · 2026-10-15 建立）
================================================================
定位：把 tests/cases/ 下的固定用例（task.md + expected.json）变成可复跑的断言引擎。
      本脚本**不 spawn 成员**（那是主理人的职责）——它做两件确定性的事：
        1. scaffold：准备运行目录 + 打印派单指令（供主理人复制执行）
        2. verify：对运行目录里的落盘产出逐条跑断言，输出 PASS/FAIL 报告

三层分级（与 expected.json 的 level 字段一致）：
  L1（单成员·分钟级）—— workflow-b-01（analyst）/ workflow-c-01（scout）：日常改动后必跑
  L2（全链路·45min级）—— workflow-a-01（全团队 6 成员）：版本发布前人工触发

用法：
  python3 scripts/run_regression.py --list
  python3 scripts/run_regression.py --case workflow-b-01 --scaffold
  python3 scripts/run_regression.py --case workflow-b-01 --dir tests/baselines
  python3 scripts/run_regression.py --case workflow-b-01 --dir <dir> --json

退出码：
  - 默认：0=全部断言通过（INFO 不影响）  1=存在 FAIL  2=用法/环境错误
  - --strict-info（J1 · C30）：INFO 断言（pass=None）也计为失败 → 非零 RC。
    默认行为完全不变（向后兼容历史调用与入库基线）；仅在显式开启时收紧。
"""
import argparse
import datetime
import glob
import json
import os
import re
import subprocess
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
CASES_DIR = os.path.join(PKG, "tests", "cases")


# ══════════════════ 工具 ══════════════════

def load_case(case_id):
    """加载用例：expected.json + task.md 全文"""
    exp_path = os.path.join(CASES_DIR, case_id + ".expected.json")
    if not os.path.isfile(exp_path):
        print(f"❌ 用例不存在：{exp_path}", file=sys.stderr)
        return None, None, None
    with open(exp_path, encoding="utf-8") as f:
        exp = json.load(f)
    task_path = os.path.join(CASES_DIR, exp.get("task_package", case_id + ".task.md"))
    task_text = open(task_path, encoding="utf-8").read() if os.path.isfile(task_path) else ""
    return exp, task_text, task_path


def list_cases():
    out = []
    for p in sorted(glob.glob(os.path.join(CASES_DIR, "*.expected.json"))):
        try:
            exp = json.load(open(p, encoding="utf-8"))
            out.append(exp)
        except Exception as e:  # noqa
            print(f"⚠️ 解析失败 {p}: {e}", file=sys.stderr)
    return out


def member_files(run_dir):
    """返回 {member_id: filepath}（取每个成员最新落盘的 T-*__<member>.md）"""
    res = {}
    for p in sorted(glob.glob(os.path.join(run_dir, "T-*__*.md"))):
        name = os.path.basename(p)
        m = re.match(r"T-[^_]+__(.+)\.md$", name)
        if m:
            res[m.group(1)] = p
    return res


def read(path):
    return open(path, encoding="utf-8", errors="replace").read() if os.path.isfile(path) else ""


def strip_fences(text):
    """去掉围栏代码块（```…```）——自检清单/正则示例常在此，防假阳性"""
    return re.sub(r"```.*?```", "", text, flags=re.S)


def strip_selfcheck_lines(text, patterns=None):
    """去掉「自检/禁用词/正则/模糊词」展示行——这些行会罗列被禁词本身（failure-006 教训）。

    D4（v2.18.0）：原关键词表只有「禁用词/正则/regex/扫描结果/自检清单」，
    成员写「**模糊词**检查（大约 / 左右 / …）：零命中」不含任一关键词 → 整行留存 →
    被禁词正则全命中（实测 8 处假命中）。现三层判定：
      1. 关键词命中（补 模糊词/模糊表述/模糊用语/禁词）
      2. 「模糊词/禁词 + 自查/检查/扫描/核验/清单」相邻结构（防正文「避免模糊用语」误伤——
         只认后向相邻，不认前向）
      3. 模式感知（patterns 传入时）：同一行命中 ≥2 个**不同**禁词且呈列举/计数结构，
         即认定为自检展示行——这是对未预见同义表述的兜底，不依赖词表。
    """
    keep = []
    for line in text.split("\n"):
        if any(k in line for k in SELFCHECK_KEYS) or SELFCHECK_ADJ.search(line):
            continue
        if patterns and _looks_like_pattern_enumeration(line, patterns):
            continue
        keep.append(line)
    return "\n".join(keep)


# D4：自检行关键词（模糊词族为 v2.18.0 新增）
SELFCHECK_KEYS = ("禁用词", "模糊词", "模糊表述", "模糊用语", "禁词",
                  "正则", "regex", "扫描结果", "自检清单")
# 后向相邻结构：只认「禁词族词 → 自查/检查/扫描/核验/清单」，
# 因此正文「权项零模糊用语命中」「经检查无禁用词」都不会被误删。
SELFCHECK_ADJ = re.compile(
    r"(?:模糊词|模糊表述|模糊用语|禁用词|禁词).{0,8}(?:自查|检查|扫描|核验|清单)")
# 列举/计数结构标记（模式感知兜底的第二个条件）
SELFCHECK_ENUM_MARK = re.compile(r"零命中|无命中|命中\s*[:：]?\s*\d|检出|自查|检查|扫描|✅|❌|→")


def _looks_like_pattern_enumeration(line, patterns):
    """D4 兜底：同一行命中 ≥2 个不同禁词 + 呈列举/计数结构 → 判为自检展示行。

    为什么不能只看「命中 ≥2 个禁词」：正文一句话里出现「大约 … 左右 …」的**真实违规**
    也会命中 2 个，必须再要求列举/计数结构（零命中/检出/✅/→ 等）才剥离，
    否则就是给真违规开后门。
    """
    hits = 0
    for pat in patterns:
        try:
            if re.search(pat, line):
                hits += 1
                if hits >= 2:
                    break
        except re.error:
            continue
    return hits >= 2 and bool(SELFCHECK_ENUM_MARK.search(line))


# 中文/阿拉伯序号前缀（`一、` `1.` `2）` 等）——D1：任务包从未规定标题内部格式，
# 判据不得因为成员用了合法序号就定位失败
_HEADING_NUM_PREFIX = r"(?:[一二三四五六七八九十百]+|\d{1,2})\s*[、.．)）]\s*"


def _section_body(text, m):
    """按标题层级切段：止于**同级或更高级**标题（不再盲目止于任意标题）。

    D1（v2.18.0）：原实现 `^#{1,4}\\s` 一视同仁——`## 二、说明书` 这种带子节的段
    会被第一个 `### 2.1` 截断，只拿到空串。现按匹配标题的 `#` 数截断。
    """
    level = len(re.match(r"#+", m.group(0)).group(0))
    rest = text[m.end():]
    nxt = re.search(r"^#{1,%d}\s" % level, rest, re.M)
    return rest[:nxt.start()] if nxt else rest


def extract_section(text, titles):
    """提取某段（## 或 ### 标题），返回正文；找不到返回 None。

    D1（v2.18.0）：标题允许带中文/阿拉伯序号前缀（`## 一、权利要求书`、`## 3. 摘要`），
    与「成员用合法排版即假红」的病灶对齐。
    """
    for t in titles:
        pat = re.compile(r"^#{2,4}\s*(?:%s)?%s.*$" % (_HEADING_NUM_PREFIX, re.escape(t)), re.M)
        m = pat.search(text)
        if m:
            return _section_body(text, m)
    return None


def extract_section_containing(text, keywords):
    """按**标题内含关键词**提取段（标题前缀任意，如 `## 4. 二审自己的前置条件清单 K1—K9`）。

    D5（v2.18.0）：条件清单的标题带序号与限定语，无法用 `titles` 前缀匹配；
    本函数按「标题里含某关键词」定位，仍走 `_section_body` 的层级切段。
    """
    for kw in keywords:
        pat = re.compile(r"^#{2,4}\s*.*" + re.escape(kw) + r".*$", re.M)
        m = pat.search(text)
        if m:
            return _section_body(text, m)
    return None


def extract_first_json(text):
    """栈平衡扫描提取第一个可解析 JSON 对象（处理嵌套 {}）"""
    i = text.find("{")
    while i != -1:
        depth, j, in_str, esc = 0, i, False, False
        while j < len(text):
            ch = text[j]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        blob = text[i:j + 1]
                        try:
                            return json.loads(blob)
                        except Exception:  # noqa
                            break
            j += 1
        i = text.find("{", i + 1)
    return None


# ══════════════════ 断言实现 ══════════════════

def check_task_package_elements(exp, task_text, run_dir, files, a):
    missing = [e for e in a["expect"] if not re.search(r"^##\s*" + re.escape(e), task_text, re.M)]
    if missing:
        return False, f"任务包缺要素: {missing}"
    return True, f"四要素齐全（{len(a['expect'])} 项）"


def _envelope_schema():
    """D2：信封 schema 唯一真源入口——经 agent_ci_gate 的常量定位，不二次手抄路径。

    schema 损坏或校验器不可用 → 抛错（fail-closed）。理由：A2 若只查字段名存在
    却无法校验类型/范围，就会把 `confidence: 0.82` 这类违规封成「6 必填齐全」，
    形成假绿；宁可显式判 FAIL，也不冒充契约已验。
    """
    import agent_ci_gate as ACG
    with open(str(ACG.ENVELOPE_SCHEMA_PATH), encoding="utf-8") as f:
        return json.load(f)


def check_envelope_required_fields(exp, task_text, run_dir, files, a):
    """A2：6 必填字段存在性 **+ jsonschema 类型/范围校验**（D2 · v2.18.0）。

    原实现只查 `k in env`，schema 里 `confidence: integer 0-100` 被 0.82 放行；
    现复用 agent_ci_gate.validate_envelope（唯一校验实现，避免两套判据漂移）。
    """
    targets = list(files.values()) if exp.get("target_member") == "full-team" else (
        [files[exp["target_member"]]] if exp.get("target_member") in files else list(files.values()))
    if not targets:
        return False, "未找到任何成员落盘文件"
    try:
        import agent_ci_gate as ACG
        schema = _envelope_schema()
    except Exception as e:  # noqa
        return False, f"信封校验器不可用，拒绝以「字段存在」冒充契约通过：{e}"
    bad = []
    for p in targets:
        name = os.path.basename(p)
        env = extract_first_json(read(p))
        if not env:
            bad.append(f"{name}: 无 JSON 信封")
            continue
        miss = [k for k in a["expect"] if k not in env]
        if miss:
            bad.append(f"{name}: 缺 {miss}")
            continue
        try:
            errs = ACG.validate_envelope(env, schema)
        except Exception as e:  # noqa
            bad.append(f"{name}: schema 校验异常 {e}")
            continue
        if errs:
            bad.append(f"{name}: schema 违规 {len(errs)} 处（{errs[0]}）")
    return (not bad), (
        "全部信封 6 必填齐全 + schema 校验通过" if not bad else "; ".join(bad))


def check_envelope_agent_id(exp, task_text, run_dir, files, a):
    mid = a["expect"]
    if mid not in files:
        return False, f"未找到 {mid} 的落盘文件"
    env = extract_first_json(read(files[mid]))
    if not env:
        return False, f"{mid}: 无 JSON 信封"
    got = env.get("agent_id")
    return got == mid, f"agent_id={got}（期望 {mid}）"


def check_min_count(exp, task_text, run_dir, files, a):
    mid = exp.get("target_member")
    p = files.get(mid) or (list(files.values())[0] if files else None)
    if not p:
        return False, "无落盘文件"
    n = len(re.findall(a["pattern"], read(p)))
    return n >= a["min"], f"{a.get('field','pattern')} 命中 {n}（≥{a['min']}）"


def check_forbidden_regex(exp, task_text, run_dir, files, a):
    scope = a.get("scope")
    p = None
    if scope == "claims":
        # 找撰写员产出的权项段
        for mid, fp in files.items():
            txt = read(fp)
            sec = extract_section(txt, ["权利要求", "权利要求书", "4. 权利要求"])
            if sec:
                p, txt_use = fp, sec
                break
        if p is None:
            return False, "未找到权项段（无法做 claims 范围禁用词校验）"
    else:
        mid = exp.get("target_member")
        p = files.get(mid) or (list(files.values())[0] if files else None)
        txt_use = read(p) if p else ""

    # R4 · 2026-11-07：禁词真源归一——patterns_source=frontmatter 时动态读成员
    # agents/<id>.md frontmatter forbidden_phrases（与 contract_enforce 同一真源），
    # 消除用例自带静态表这第三源漂移；静态 patterns 保留（claims 限定域等场景仍用）
    patterns = list(a.get("patterns") or [])
    if a.get("patterns_source") == "frontmatter":
        mid = exp.get("target_member")
        fm_pats, fm_err = _load_frontmatter_patterns(mid)
        if fm_err:
            return False, f"frontmatter 真源读取失败: {fm_err}"
        patterns = fm_pats + patterns
    if not patterns:
        return True, "（无禁词断言）"

    # R4：清洗与豁免与 contract_enforce 同构（同真源必须同行为，防两套工具判定漂移）
    # D4（v2.18.0）：把 patterns 传进清洗层，启用「同一行 ≥2 个不同禁词 + 列举结构」兜底
    txt_use = strip_selfcheck_lines(strip_fences(txt_use), patterns)
    try:
        import contract_enforce as CE
        txt_use = CE._clean_for_forbidden_scan(txt_use)
    except Exception:  # noqa: BLE001 —— 宽捕获有意为之：动态 import 可能因任意部署形态缺模块/符号（ImportError/AttributeError 等，异常面无法收窄）；降级到基础清洗（不调用 CE._clean_for_forbidden_scan），禁词扫描仍执行，只是豁免逻辑降级，不静默吞错误
        pass  # 独立部署无 contract_enforce 时退回基础清洗
    hits = []
    for pat in patterns:
        try:
            for m in re.finditer(pat, txt_use):
                s = max(0, m.start() - 10)
                window = txt_use[s:m.end() + 10]
                # 命中后走 contract_enforce 同款豁免（EXEMPT_WORDS / 反例标记 / 判断语境）
                try:
                    import contract_enforce as CE
                    wide = txt_use[max(0, m.start() - 30):m.end() + 30]
                    if any(w in wide for w in CE.EXEMPT_WORDS):
                        continue
                    if any(re.search(q, wide) for q in (
                        r"不得[凭基估按]", r"禁止[凭基估按]", r"非[凭代估按]",
                        r"无一[处个].{0,4}凭", r"[遵按]守?.{0,6}红线", r"红线[：:]",
                        r"可能[被导引为会]", r"可能[性体化]")):
                        continue
                    _ok, _ = CE._context_exempt(m, txt_use)
                    if _ok:
                        continue
                except Exception:  # noqa: BLE001 —— 宽捕获有意为之：CE.EXEMPT_WORDS/_context_exempt 同样依赖动态 import 的 contract_enforce，且 _context_exempt 内部判据形态多样（AttributeError/KeyError 均有可能）；降级到「该命中窗口不豁免」——宁可多报一处命中（人工复核）也不静默放过真实命中，不静默吞错误
                    pass
                hits.append(f"「{pat}」@…{window}…")
        except re.error as e:
            return False, f"禁词正则无效「{pat}」: {e}"
    return (not hits), ("零命中" if not hits else f"{len(hits)} 处命中: " + " | ".join(hits[:3]))


def _load_frontmatter_patterns(member_id):
    """R4：从成员 frontmatter 读 forbidden_phrases（真源）——与 contract_enforce._load_frontmatter_forbidden 同构。
    返回 (patterns, error)。"""
    import os
    md = os.path.join(PKG, "agents", (member_id or "") + ".md")
    if not os.path.isfile(md):
        return [], f"agents/{member_id}.md 不存在"
    text = open(md, encoding="utf-8").read()
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        return [], "无 frontmatter 块"
    fm_m = re.search(r"^forbidden_phrases:\s*\n((?:[ \t]+-[ \t]*.*\n?)+)", m.group(1), re.M)
    if not fm_m:
        return [], "frontmatter 无 forbidden_phrases"
    pats = []
    for line in fm_m.group(1).splitlines():
        item = re.match(r"^[ \t]+-[ \t]*(.+?)\s*$", line)
        if item:
            pats.append(item.group(1))
    return pats, None


def check_required_regex(exp, task_text, run_dir, files, a):
    mid = exp.get("target_member")
    # any_member 模式（2026-11-08 C01 A6 清偿）：成员多轮产出（如 scout A01 首轮 + A03 复检）
    # 同目录并存时，member_files 只保留最后一个文件——首轮专有段落（客体预审/法25）会被复检
    # 报告覆盖而误判缺失。any_member=true 时扫该成员全部落盘产出，任一命中即过。
    #
    # all_members 模式（C26 · L-8）：target_member=full-team 这类**非真实成员**的
    # 全团队用例。any_member 会按 `T-*__full-team.md` 去 glob，必然落空——
    # 因为文件名的成员段是真实成员 ID，不存在 `full-team` 这个成员。
    # all_members=true 时扫 run_dir 内**全部**落盘产出，任一命中即过，
    # 语义是「这条断言的锚点在团队某个成员的产出里出现过」。
    if a.get("all_members"):
        pats = a["patterns"]
        cand = sorted(glob.glob(os.path.join(run_dir, "T-*__*.md")))
        if not cand:
            return False, "all_members 模式：run_dir 内无任何成员落盘产出"
        missing = [pat for pat in pats
                   if not any(re.search(pat, read(p)) for p in cand)]
        return (not missing), ("全部命中（all_members 扫 %d 份产出）" % len(cand)
                               if not missing else f"缺: {missing}（扫 {len(cand)} 份产出）")
    if a.get("any_member"):
        pats = a["patterns"]
        # 直接从 run_dir glob 该成员全部落盘产出（files dict 会被同名成员多轮文件覆盖，不可靠）
        cand = sorted(glob.glob(os.path.join(run_dir, f"T-*__{mid}.md")))
        if not cand:
            return False, f"any_member 模式：run_dir 内无 {mid} 落盘产出"
        missing = [pat for pat in pats
                   if not any(re.search(pat, read(p)) for p in cand)]
        return (not missing), ("全部命中（any_member 扫 %d 份产出）" % len(cand)
                               if not missing else f"缺: {missing}（扫 {len(cand)} 份该成员产出）")
    p = files.get(mid) or (list(files.values())[0] if files else None)
    if not p:
        return False, "无落盘文件"
    txt = read(p)
    missing = [pat for pat in a["patterns"] if not re.search(pat, txt)]
    return (not missing), ("全部命中" if not missing else f"缺: {missing}")


def check_min_chars(exp, task_text, run_dir, files, a):
    mid = exp.get("target_member")
    p = files.get(mid) or (list(files.values())[0] if files else None)
    if not p:
        return False, "无落盘文件"
    n = len(read(p))
    return n >= a["min"], f"{n} 字符（≥{a['min']}）"


def check_all_members_landed(exp, task_text, run_dir, files, a):
    # L-8：成员数从 expect 动态取——此前硬编码 "6 成员"，expect 改成 9 人后
    # 输出仍显示「6 成员全部落盘」（显示层与判据层脱节，读报告会被误导）。
    want = len(a["expect"])
    missing = [m for m in a["expect"] if m not in files]
    return (not missing), (f"{want} 成员全部落盘" if not missing
                           else f"缺落盘: {missing}")


# _VERIFY.md 中 §G<n> 段落的**关闭状态**标记（第二来源取证用）。
#
# C26 · L-3 第二版（2026-12-03 主理人订正）：第一版把判据写成
# `re.search(r"G3|C1-C8|…", txt)` —— 它检测的是「**是否提及**该门禁编号」，
# 与「门禁是否关闭」无关。段1 取证：一份逐条写明「G1 ❌ 未完成 / G2 ❌ 驳回 /
# G3 ❌ 全部未确认 / G4 ❌ 未执行 / G5 ❌ 超契约」的汇编，第一版判据**全数判为
# 「已印证」→ A3 PASS**。真实归档 a01 的 `_VERIFY.md:9` 写着
# 「## G3 C1–C8 清单随产出交付 — ✅（语义调整登记）…**未经真人逐项确认**」，
# 第一版据此给出「交叉印证一致」，而该文本自身已声明条件未满足。
#
# 订正后的判据只认**结构化状态标记**：段落标题以 `## G<n>` 开头，
# 状态取标题行末尾的状态符号，✅/⚠ = 关闭，❌/⛔ = 未关闭，无符号 = 不可判定。
# 不认「正文里出现过 ✅」——因为正文常写「上一轮 ❌ 本轮已修复」这类对比句。
_GATE_STATE_CLOSED = ("✅", "⚠")      # ⚠ = 有条件关闭（附条件放行），仍算关闭
_GATE_STATE_OPEN = ("❌", "⛔", "✗", "×")


def _verify_state_gate_semantics(run_dir, expect):
    """从 _VERIFY.md 汇编文本的结构化段落标题中取证**门禁关闭状态**（第二来源）。

    C26 · L-3：破 A3 自证循环。
    A3 此前只读 `state.gates` 的布尔值——而那些值**是主理人自己写的**。
    判据全文不出现任何独立来源 → 它检验的是「主理人写了 true」，
    不是「门禁真的关了」。这是 **自证循环（tautology）而非检验**。

    破法：引入**第二来源交叉校验**——`_VERIFY.md` 是主理人汇编的**文本产出**，
    与 `state.gates` 是两份独立载体，两者不一致 → 至少一份不可信 → 判红。

    **能力边界（必须如实标注，不得冒充已验证）**：
      两个载体都由主理人写，「独立」只到「独立载体」这一层，**不独立到人**。
      本判据能抓的是**前后矛盾**（state 说关了、汇编标题写 ❌），
      抓不到「两份都撒谎且口径一致」。这是已知残余风险，不因本判据而消失。

    返回 ({gate: True|False|None}, 说明)——**恒返回逐项 tri-state 字典**，
    不再因个别项不可判定而整体塌缩为 None（C29-F1 修复：旧实现把显式 False
    与「无信息」混成同一种不可判定，让单个无符号标题整段旁路了交叉校验）。
      True  = 标题标记为关闭（✅/⚠）
      False = 标题标记为未关闭（❌/⛔/✗/×）
      None  = 无该 G 段落 / 标题无状态符号 → 不可判定
    """
    vf = os.path.join(run_dir, "_VERIFY.md")
    txt = read(vf)
    if not txt:
        return ({g: None for g in expect},
                "_VERIFY.md 不存在（无第二来源可交叉校验）")

    # 逐行找 `## G<n>` 段落标题，取标题行内**最后一个**状态符号作为该门禁状态
    # （标题形如「## G3 C1–C8 清单随产出交付 — ✅（语义调整登记）」，✅ 在破折号后）
    marker_re = re.compile(r"^#{2,4}\s*(G\d+)\b(.*)$")
    state = {}
    for line in txt.split("\n"):
        m = marker_re.match(line.strip())
        if not m:
            continue
        gate, rest = m.group(1), m.group(2)
        closed_hit = [s for s in _GATE_STATE_CLOSED if s in rest]
        open_hit = [s for s in _GATE_STATE_OPEN if s in rest]
        if closed_hit and not open_hit:
            state[gate] = True
        elif open_hit and not closed_hit:
            state[gate] = False
        elif closed_hit and open_hit:
            # 标题里同时出现两种符号 → 语义自相矛盾，不可判定（不当成通过）
            state[gate] = None
        else:
            state[gate] = None

    out = {}
    for g in expect:
        out[g] = state.get(g)          # 缺失 → None（不可判定）
    undecidable = [g for g, v in out.items() if v is None]
    if not state:
        return out, "_VERIFY.md 无 `## G<n>` 结构化段落（全部不可判定）"
    if undecidable:
        # C29-F1：不可判定项单列说明，但**必须返回已取到的显式 False**；
        # 调用方据此先判红，不再把 False 与无信息一起吞成「不可判定」。
        return out, ("_VERIFY.md 中 %s 无结构化状态标记（不可判定，不计为印证）"
                      % undecidable)
    return out, "从 _VERIFY.md 段落标题取到 %d 项门禁状态" % len(out)


def _reserved_opinions(run_dir, expect, v_ok):
    """C27 · 摘录「标题标关闭、正文却有明确保留意见」的原文（只呈现，不改判定）。

    背景：L-3 的判据只认 `## G<n>` 标题末尾的状态符号。真实归档里存在
    「标题 ✅（语义调整登记）+ 正文『未经真人逐项确认』」——判据按设计判已关闭，
    但读者看不到那句保留意见。本函数把它摘录进 A3 详情，**不改变任何布尔判定**，
    因此不会造成判定漂移；作用只是让「附条件关闭」的条件可见。

    口径刻意收窄为完整的否定声明短语，不认单独的「确认/未确认」字样——
    避免重蹈 L-3 第一版「提及 ≠ 关闭」的覆辙。
    """
    vf = os.path.join(run_dir, "_VERIFY.md")
    txt = read(vf)
    if not txt or not v_ok:
        return []
    lines = txt.split("\n")
    marker_re = re.compile(r"^#{2,4}\s*(G\d+)\b(.*)$")
    negatives = ("未经真人逐项确认", "未经逐项确认", "未经真人确认",
                 "未经确认", "未经核实", "待用户确认", "确认前不关闭")
    out = []
    for i, line in enumerate(lines):
        m = marker_re.match(line.strip())
        if not m or m.group(1) not in expect or v_ok.get(m.group(1)) is not True:
            continue
        body = []
        for follow in lines[i + 1:]:
            if re.match(r"^#{2,4}\s", follow.strip()):
                break
            body.append(follow.strip())
        blob = " ".join(body)
        for kw in negatives:
            if kw in blob:
                sentences = re.split(r"[。！？]", blob)
                hit = next((s for s in sentences if kw in s), kw)
                out.append("%s 保留意见「%s」" % (m.group(1), hit.strip()[:100]))
                break
    return out


def check_gates(exp, task_text, run_dir, files, a):
    """G1-G5 门禁登记核验（v2.6.0 修 S-Q4 断言锚点）。

    登记位置两处任一即可：
      1. state.json 的 gates 键（Batch2 起标准路径）
      2. _VERIFY.md 文本——旧版只查字面 "G1"，但 A01 实际用语义表述（"红→黄放行"等），
         已知假阴性；现改为：字面 Gn 或 state gates 键名 或 语义关键词（三轮查新/裁决/条件/缺口/摘要字符）任一命中

    C26 · L-3 破自证循环：走 state.json 路径时**必须**与 _VERIFY.md 交叉校验。
    两份载体都指向「门禁已关」才算通过；只要有一份不认，就判红并把分歧写明。
    """
    # 1) state.json 路径（权威）
    # CYCLE-1 · S-E01：改为按 GATE_ALIASES 精确读取，取消「按 dict 插入序取前 N 值」的
    # 脆弱映射（实测键名漂移时前5值=[false×4,true] → 必然假阴性，且回归基线无 state.json
    # 导致该路径零覆盖）。别名表唯一真源 = state_store.GATE_ALIASES。
    sp = os.path.join(run_dir, "state.json")
    if os.path.isfile(sp):
        try:
            import state_store as SS
            state = json.load(open(sp, encoding="utf-8"))
            gkeys = state.get("gates") or {}
            if gkeys:
                missing = [g for g in a["expect"]
                           if not gkeys.get(SS.GATE_ALIASES.get(g, g))]
                # L-3 交叉校验：state 说了「关了」，独立来源也得认
                v_ok, v_info = _verify_state_gate_semantics(run_dir, a["expect"])
                if not missing:
                    # C29-F1：先查显式 False（❌/⛔/✗/×）。即使同时存在不可判定项
                    # 也必须先判红——旧实现在任一 None 时整体塌缩为 None 并直接
                    # 返回 True+INFO，导致「G4 无符号 + G3 ❌」被整段旁路（假绿）。
                    disagree = [g for g, ok in v_ok.items() if ok is False]
                    if disagree:
                        return False, (f"state.json 称门禁已关，但 _VERIFY.md 标题标记为未关闭 "
                                       f"{disagree}（两份载体分歧 → 至少一份不可信，判红；"
                                       "若汇编如实记录了未关闭，应改 state 而非改汇编）")
                    # 不可判定项单列 INFO：能力缺口不是通过，也**不谎称已交叉校验**。
                    # 仅在无显式 False 时走到这里；措辞用「未交叉校验」明示缺口。
                    undecidable = [g for g, ok in v_ok.items() if ok is None]
                    if undecidable:
                        return True, ("state.json 门禁全关（别名精确读取）"
                                      "｜ⓘ 未交叉校验：%s 无结构化状态标记（不可判定，"
                                      "不计为印证；%s）" % (undecidable, v_info))
                    # 全部 True：真交叉校验一致。C27 只呈现保留意见，判定不变（零漂移）。
                    reservations = _reserved_opinions(run_dir, a["expect"], v_ok)
                    suffix = ("｜⚠ " + "；".join(reservations)) if reservations else ""
                    return True, "state.json 门禁全关 + _VERIFY.md 标题标记一致" + suffix
                return False, f"state 未关: {missing}"
        except Exception as e:  # noqa
            return False, f"state.json 门禁读取失败: {e}"
    # 2) _VERIFY.md 文本路径（无 state.json 时的回退）
    #    C26 · L-3 订正：回退路径**只做登记核验**（该断言 type 的契约本义），
    #    不再用「是否提及门禁编号」冒充「门禁已关闭」——后者是假绿来源。
    #    真实关闭状态只能由 state.gates 提供；无 state 时如实说明这是登记核验。
    vf = os.path.join(run_dir, "_VERIFY.md")
    txt = read(vf)
    if not txt:
        return False, "_VERIFY.md 不存在（主理人未汇编门禁校验）"
    semantic = {
        "G1": r"G1|三轮|search_rounds|查新.*?(完成|轮)",
        "G2": r"G2|裁决|黄|绿|红|二审|附条件",
        "G3": r"G3|C1-C8|C1－C8|确认清单|逐项确认|C 表|已确认|K表.*?兑现|M1-M\d+兑现",
        "G4": r"G4|缺口",
        "G5": r"G5|摘要.*?\d+\s*字符|禁用词",
    }
    missing = []
    for g in a["expect"]:
        pat = semantic.get(g, re.escape(g))
        if not re.search(pat, txt):
            missing.append(g)
    if missing:
        return False, f"缺登记: {missing}"
    return True, ("G1-G5 全登记（语义匹配）｜⚠ 仅登记核验，无 state.json 故未校验关闭状态")


# 摘要段的 metadata 块（不应计入摘要正文字数）：机械验证 / 四句式核对 / 结论 / 自查等
ABSTRACT_META_WORDS = re.compile(
    r"摘要附图|附图|机械验证|验证|计量|字数|核对|自查|检查|证据|结论|附注|备注")


def _abstract_body(sec):
    """D1：从摘要段里剥出**语义上的摘要正文**，排除 metadata 块。

    两种排版都支持：
      A. `**摘要正文**：…` 加粗标记段 —— 止于下一个加粗 metadata 标记
      B. 无加粗标记（A06 实际形态）—— 按空行切块，丢弃以「机械验证 / 摘要四句式核对 /
         结论 / 自查」等开头的块，剩余块即正文

    为什么要做 B：旧实现找不到 A 就直接取整段，实测把 280 字符的正文连同样例
    的验证/核对说明一起数成 413 → 合规产出被判红（C22 · D1）。
    """
    bm = re.search(
        r"\*\*摘要正文\*\*[:：]?\s*\n*(.*?)(?=\n\s*\*\*(?:摘要附图|机械验证|结论|自查|核对|计量))",
        sec, re.S)
    if bm:
        return bm.group(1)
    # 2026-12-01 修（L2 重跑实测）：「【摘要正文】」全角括注形态与 **加粗** 同义——
    # 正文从标记行下一行起到段尾 metadata 块前。旧判据只认加粗形态，
    # 该形态下正文标记行被当普通块 → 连同四句式括注一起计入（259→376 假红）。
    bm2 = re.search(r"【摘要正文】\s*\n+(.*?)(?=\n\s*[（\[](?:四句式|机械|验证|核对|结论|自查))", sec, re.S)
    if bm2:
        return bm2.group(1)
    blocks = [b.strip() for b in re.split(r"\n\s*\n", sec) if b.strip()]
    body = []
    for b in blocks:
        if re.fullmatch(r"[\s*_\-]{3,}", b):  # 分隔线 `---`，非正文
            continue
        # 2026-12-01 修（L2 重跑实测）：块头排版标记扩容——「【摘要正文】」这类全角括注
        # 与 **加粗** 同属排版标记，未剥掉会导致 metadata 判定失效（块整体计入 266）
        head = re.sub(r"^[\s*_#>|\-\u3010\u3011]+", "", b)[:16]
        if ABSTRACT_META_WORDS.search(head):
            continue
        body.append(b)
    return "\n".join(body) if body else sec.strip()


def check_abstract_max_chars(exp, task_text, run_dir, files, a):
    for mid in ("patent-attorney-writer",):
        if mid in files:
            txt = read(files[mid])
            sec = extract_section(txt, ["说明书摘要", "摘要", "Abstract"])
            if sec is None:
                return False, "未找到「说明书摘要」段"
            sec = re.sub(r"```.*?```", "", sec, flags=re.S)
            body = _abstract_body(sec)
            body = re.sub(r"^[\s>|\-]+", "", body.strip(), flags=re.M).strip()
            n = len(body)
            return n <= a["max"], f"摘要正文 {n} 字符（≤{a['max']}，已排除机械验证/核对块）"
    return False, "未找到撰写员落盘文件"


def check_budget(exp, task_text, run_dir, files, a):
    ml = os.path.join(run_dir, "metrics.jsonl")
    if not os.path.isfile(ml):
        return None, "metrics.jsonl 不存在（未计量，跳过）"
    latest, wall_sum, wall_max = {}, 0, 0
    for line in open(ml, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:  # noqa
            continue
        key = (d.get("task_id"), d.get("member"))
        latest[key] = d
    for d in latest.values():
        w = d.get("duration_ms_wall") or 0
        wall_sum += w
        wall_max = max(wall_max, w)
    tokens = sum(d.get("out_tokens_est") or 0 for d in latest.values())
    # 口径（2026-10-15 修正）：SOP 为串行链，链式墙钟 ≈ 各成员墙钟之和（下界；不含主理人编排开销）。
    # 原实现取 max() 会严重低估全流程耗时。
    wall_min = round(wall_sum / 60000, 1) if wall_sum else None
    ok = tokens <= a["max_tokens"] and (wall_min is None or wall_min <= a["max_wall_min"])
    detail = f"tokens≈{tokens}（≤{a['max_tokens']}）"
    if wall_min is not None:
        detail += f" · 链式墙钟≈{wall_min}min（Σ成员墙钟·下界，≤{a['max_wall_min']}）"
    return ok, detail


def check_no_fabrication_marker(exp, task_text, run_dir, files, a):
    """信息性：统计「矩阵无推荐」等诚实降级标记出现次数——不判失败"""
    n = 0
    for p in files.values():
        n += len(re.findall("|".join(a.get("forbidden", [])), read(p)))
    return None, f"INFORMATIONAL：诚实降级标记 {n} 处（{a.get('note','')}）"


# D5：条件清单标题关键词 + 定义式编号（### K1 · …）——引用式编号（承接表 M1/M2）不计
COND_SECTION_KEYWORDS = ("前置条件清单", "条件清单", "附加条件", "前置条件")
COND_DEF_HEADING = re.compile(
    r"^#{2,4}\s*(?:%s)?([KM]\d{1,2})\b" % _HEADING_NUM_PREFIX, re.M)
COND_LIST_ITEM = re.compile(
    r"^\s*(?:[-*+]|\d{1,2}[.、]|\|)\s*\|?\s*([KM]\d{1,2})\b", re.M)


def _extract_condition_ids(rtxt):
    r"""D5（v2.18.0）：只认「本轮定义」的条件编号，不认「对上游的引用」。

    原实现 `\b([KM]\d{1,2})\b` 扫二审全文：二审在复核一审兑现时必然引用
    M1/M2/.../M9，本轮 9 条条件被膨胀成 16 条 → 下游只兑现 K 清单就假红。
    提取优先级：
      1. 「前置条件清单」标题段里的**定义式小标题**（### K1 · …）
      2. 同段内的列表/表格首列编号
      3. 回退：全文定义式小标题 → 全文编号（兼容旧版无清单段的产出）
    """
    sec = extract_section_containing(rtxt, COND_SECTION_KEYWORDS)
    scope = sec if sec else rtxt
    ids = COND_DEF_HEADING.findall(scope)
    if not ids:
        ids = COND_LIST_ITEM.findall(scope)
    if not ids and sec:
        ids = re.findall(r"\b([KM]\d{1,2})\b", scope)
    if not ids:
        ids = COND_DEF_HEADING.findall(rtxt) or re.findall(r"\b([KM]\d{1,2})\b", rtxt)
    return sorted(set(ids))


def _mentions_id(text, cid):
    """词边界匹配，防 K1 命中 K10（原 `c not in downstream` 有此缺陷）"""
    return re.search(r"(?<![A-Za-z0-9])%s(?![0-9])" % re.escape(cid), text) is not None


def check_conditions_closed(exp, task_text, run_dir, files, a):
    """J2（v2.6.0 Batch3）：二审条件清单兑现对账。

    数据源（二选一，state.json 优先）：
      1. state.json 的 conditions 键值（Batch2 起主理人 VERIFY 后登记）
      2. 回退：从二审产出文件提取条件编号（K1..K9/M1..M9），扫描下游产出（architect/writer）
         是否逐条命中——机械底线
    INFO 语义：任一条件未检出兑现 → FAIL（阻断交付汇编），除非 --json 报告标注 warn_only
    """
    # 1) state.json 路径
    sp = os.path.join(run_dir, "state.json")
    conds = {}
    if os.path.isfile(sp):
        try:
            state = json.load(open(sp, encoding="utf-8"))
            conds = state.get("conditions") or {}
        except Exception:  # noqa: BLE001 —— 宽捕获有意为之（原 `# noqa` 补全为规范格式）：state.json 可能损坏/编码异常/JSON 截断（json.JSONDecodeError/OSError/UnicodeDecodeError，异常面宽）；降级到 conds={} → 走下方「从二审产出提取条件编号」的机械回退路径，不静默吞错误
            pass
    if conds:
        open_conds = [k for k, v in conds.items() if not v]
        return (not open_conds), (
            f"state.json 条对账：{len(conds)} 条，未关闭 {open_conds or '无'}")
    # 2) 回退：从二审产出提取条件编号
    reviewer_file = files.get("second-opinion-reviewer")
    if not reviewer_file:
        return None, "无二审落盘，跳过条件对账"
    rtxt = read(reviewer_file)
    cond_ids = _extract_condition_ids(rtxt)
    if not cond_ids:
        return None, "二审产出未检出条件编号（K*/M*），跳过"
    downstream = "".join(read(files[m]) for m in ("disclosure-architect", "patent-attorney-writer")
                         if m in files)
    if not downstream:
        return None, "无下游产出可扫，跳过"
    missing = [c for c in cond_ids if not _mentions_id(downstream, c)]
    return (not missing), (
        f"条件对账（回退·定义式提取）：本轮 {len(cond_ids)} 条，下游未提及 {missing or '无'}")


CHECKERS = {
    "task_package_elements": check_task_package_elements,
    "envelope_required_fields": check_envelope_required_fields,
    "envelope_agent_id": check_envelope_agent_id,
    "min_count": check_min_count,
    "forbidden_regex": check_forbidden_regex,
    "required_regex": check_required_regex,
    "min_chars": check_min_chars,
    "all_members_landed": check_all_members_landed,
    "gates": check_gates,
    "abstract_max_chars": check_abstract_max_chars,
    "budget": check_budget,
    "no_fabrication_marker": check_no_fabrication_marker,
    "conditions_closed": check_conditions_closed,
}


# ══════════════════ 命令 ══════════════════

def cmd_list():
    cases = list_cases()
    print(f"共 {len(cases)} 个回归用例（{CASES_DIR}）\n")
    print(f"{'case_id':18s} {'WF':3s} {'level':6s} {'target':24s} 断言数")
    print("-" * 72)
    for c in cases:
        print(f"{c['case_id']:18s} {c.get('workflow','?'):3s} {c.get('level','L1'):6s} "
              f"{c.get('target_member','?'):24s} {len(c.get('assertions',[]))}")
    return 0


def load_task_id_pattern():
    """从 result_envelope.schema.json 读取 task_id pattern（唯一真源）。

    教训（2026-10-15 · failure-008）：scaffold 曾生成 'T-<date>-REG-B01'（第二个连字符），
    违反 schema 与 meter 的文件名契约 → 在此加自校验，防止再生违约 ID。

    CYCLE-1 · S-E44（单源化）：schema 路径此前是**全仓第三处手抄**
    （另有 agent_ci_gate.py 的定义处 + 其 main() 的二次拼接）。
    现改为消费 agent_ci_gate 的唯一真源常量，与本脚本既有的
    `import state_store as SS` 复用先例一致。

    CYCLE-1 · S-E51（真源唯一化）：此前读不到 schema 时**静默回退到保底字面量**
    `^T-[0-9]{8}-[A-Za-z0-9]{1,8}$` —— 该字面量是 schema pattern 的**第二份真源**，
    schema 改了不跟随 → 契约漂移静默发生（当前恰好相同，纯属巧合）。

    v2.19.0（D12）：此前实现与本 docstring **自相矛盾** —— docstring 承诺「读不到
    except Exception:  # noqa: BLE001 —— L-4 降级方向【注释文本·非代码】：本行是 D12 修复说明的**注释文字**中的示例，不是可执行捕获。
    <手抄硬编码 path>` 后继续用猜测值跑（注释还自称 fail loud）。
    两种行为都不对：抛错则无法在缺模块的独立部署形态下运行；静默猜测则违背承诺。
    修法：**删除手抄 path 这一第二真源**，直接按包内相对路径读 schema；
    读不到就抛错（与 docstring 承诺一致），不再猜。
    """
    fp = os.path.join(PKG, "skills", "agent-protocol", "result_envelope.schema.json")
    with open(fp, encoding="utf-8") as f:
        d = json.load(f)
    pat = d.get("properties", {}).get("task_id", {}).get("pattern")
    if not pat:
        raise ValueError(
            "result_envelope.schema.json 未定义 task_id.pattern——"
            "契约字段缺失，拒绝用猜测值继续（S-E51）")
    return pat


def cmd_scaffold(case_id, out_dir, task_id_override=None):
    exp, task_text, task_path = load_case(case_id)
    if exp is None:
        return 2
    out_dir = out_dir or os.path.join(PKG, "outputs", "regression-" + datetime.date.today().strftime("%Y%m%d"))
    os.makedirs(out_dir, exist_ok=True)
    date8 = datetime.date.today().strftime("%Y%m%d")
    if task_id_override:
        task_id = task_id_override
    else:
        # 合规 ID：workflow-b-01 → T-<date>-B01（字母数字后缀，与 schema 对齐；禁止第二个连字符）
        parts = [p for p in case_id.split("-") if p]
        suffix = (parts[-2].upper() + parts[-1]) if len(parts) >= 2 else parts[-1].upper()
        task_id = f"T-{date8}-{suffix}"
    # 自校验：违约即拒绝生成（fail fast，防 failure-008 复发）
    pat = load_task_id_pattern()
    if not re.match(pat, task_id):
        print(f"❌ task_id「{task_id}」不符合 envelope schema 约束 {pat}", file=sys.stderr)
        print("   提示：task_id 形如 T-YYYYMMDD-NNN 或 T-YYYYMMDD-B01（第三段仅字母数字，无连字符）", file=sys.stderr)
        return 2
    info = f"""# 回归运行 · {case_id}

- 用例：`tests/cases/{case_id}.task.md`（{exp.get('level','L1')} 级 · 目标 {exp.get('target_member')}）
- 建议任务 ID：`{task_id}`
- 运行目录：`{os.path.relpath(out_dir, PKG)}`

## 派单步骤（主理人执行）

1. 装配 spawn 文案：
   ```bash
   python3 scripts/assemble_spawn_prompt.py --member {exp.get('target_member') if exp.get('target_member')!='full-team' else '<成员>'} \\
     --phase 2 --task-id {task_id} --task-file tests/cases/{case_id}.task.md \\
     --run-dir {os.path.relpath(out_dir, PKG)} --check-task-package \\
     --out {os.path.relpath(out_dir, PKG)}/spawn.md
   ```
2. spawn 成员并等待落盘（产出写入 `{os.path.relpath(out_dir, PKG)}/`）
3. 计量：`python3 scripts/token_budget_check.py --meter {os.path.relpath(out_dir, PKG)} --ledger`
4. 验证：`python3 scripts/run_regression.py --case {case_id} --dir {os.path.relpath(out_dir, PKG)}`

## 断言清单

"""
    for a in exp.get("assertions", []):
        info += f"- [{a.get('id')}] {a.get('type')}：{json.dumps({k: v for k, v in a.items() if k not in ('id','type')}, ensure_ascii=False)}\n"
    # 恢复点段（v2.6.0 Batch2 · S-X3）：scaffold 同时初始化 state.json，断点续接有确定性入口
    #
    # CYCLE-1 · S-E52（层级误读修复）：此前写 `exp["expect"]` —— 但 `expect` 是
    # **断言层**的字段（每条 assertion 自带 expect），顶层根本没有 `expect` 键
    # → 用例 A（target_member=full-team）必然抛 `KeyError: 'expect'`，
    # **`--scaffold` 全线崩溃**（用 HEAD 版本复现，非本轮引入）。
    # 真实成员清单位于断言 `all_members_landed`（A2）的 expect 列表。
    members_for_state = ""
    if exp.get("target_member") == "full-team":
        for a in exp.get("assertions", []):
            if a.get("type") == "all_members_landed":
                members_for_state = ",".join(a.get("expect", []))
                break
        if not members_for_state:
            # 断言层也没有成员清单 → 显式报错（不静默产出空成员 state）
            raise ValueError(
                "用例 %s 声明 target_member=full-team，但既无顶层 expect、"
                "也无 all_members_landed 断言的成员清单——无法确定 state 成员"
                "（S-E52）" % case_id)
    else:
        members_for_state = exp.get("target_member", "")
    phase_hint = {"full-team": 0, "contradiction-analyst": 1, "patent-search-scout": 3}.get(exp.get("target_member"), 0)
    info += f"""
## 恢复点（断点续接 · v2.6.0）

- 状态文件：`state.json`（本目录，已随 scaffold 初始化）
- 中断恢复：`python3 scripts/state_store.py resume --run-dir {os.path.relpath(out_dir, PKG)}`
- 每次主理人 VERIFY 后更新：`python3 scripts/state_store.py update --run-dir {os.path.relpath(out_dir, PKG)} --set phase=N --set gates.GX=true`
- 追加轨迹自动写入 state.json 的 history[]，续接时按"最后更新 + 未关门禁 + 下一动作"三要素恢复

"""
    open(os.path.join(out_dir, "RUN_INFO.md"), "w", encoding="utf-8").write(info)
    # 初始化 state.json（失败不阻断 scaffold——state 是增强不是依赖）
    try:
        subprocess.run(
            [sys.executable, os.path.join(PKG, "scripts", "state_store.py"), "init",
             "--run-dir", out_dir, "--task-id", task_id, "--members", members_for_state],
            capture_output=True, text=True)
        subprocess.run(
            [sys.executable, os.path.join(PKG, "scripts", "state_store.py"), "update",
             "--run-dir", out_dir, "--set", f"phase={phase_hint}"],
            capture_output=True, text=True)
        print("   已初始化 state.json（恢复点就绪）")
    except Exception as e:  # noqa
        print(f"   ⚠ state.json 初始化失败（不阻断）：{e}")
    print(f"✅ 运行目录就绪：{out_dir}")
    print(f"   已写入 RUN_INFO.md（含派单步骤与断言清单）")
    print(f"   任务 ID 建议：{task_id}")
    return 0


def cmd_verify(case_id, run_dir, as_json, no_report_write=False, strict_info=False):
    exp, task_text, _ = load_case(case_id)
    if exp is None:
        return 2
    if not os.path.isdir(run_dir):
        print(f"❌ 运行目录不存在：{run_dir}", file=sys.stderr)
        return 2
    files = member_files(run_dir)
    results = []
    for a in exp.get("assertions", []):
        fn = CHECKERS.get(a["type"])
        if fn is None:
            results.append({"id": a.get("id"), "pass": None, "detail": f"未实现的断言类型 {a['type']}"})
            continue
        ok, detail = fn(exp, task_text, run_dir, files, a)
        results.append({"id": a.get("id"), "type": a["type"], "pass": ok, "detail": detail})
    fails = [r for r in results if r["pass"] is False]
    info = [r for r in results if r["pass"] is None]
    passes = [r for r in results if r["pass"] is True]
    # J1（C30）：strict_info 开启后 INFO（pass=None）计入阻断项——
    # 默认 blocking = fails（向后兼容）；strict_info 下 blocking = fails + info。
    # 用独立 blocking 变量而非改写 fails，保留报告里 failed/info 的原始口径，
    # 让「INFO 不计 failed 但影响 RC」这一语义可在 JSON 报告里自证。
    blocking = fails + (info if strict_info else [])

    # CYCLE-1 · S-E58（报告可移植性）：此前 run_dir **原样写入报告**。
    # 调用方传相对路径时报告里就是相对路径（可移植 ✅），
    # 传绝对路径时报告里就是绝对路径（换机 clone 后完全失效 ❌）。
    # 基线报告是**入库资产**（tests/baselines/*/regression_report__*.json），
    # 里面出现 /Users/<用户名>/... 这类本机绝对路径 → 换机后路径无意义，
    # 且泄露本机目录结构。
    # 现统一：**落在包根内 → 记相对路径；落在包外 → 记绝对路径**
    # （包外的临时运行目录用相对路径无意义，必须保留绝对）。
    _abs = os.path.abspath(run_dir)
    _pkg_abs = os.path.abspath(PKG)
    if _abs.startswith(_pkg_abs + os.sep):
        _run_dir_repr = os.path.relpath(_abs, _pkg_abs)
    else:
        _run_dir_repr = _abs

    report = {
        "case_id": case_id, "run_dir": _run_dir_repr,
        "checked_at": datetime.datetime.now().isoformat(),
        "total": len(results), "passed": len(passes), "failed": len(fails), "info": len(info),
        # J1（C30）：verdict 与 RC 同源——strict_info 下 INFO 计入 verdict，
        # 避免「verdict=PASS 但 RC≠0」的自相矛盾。默认 blocking==fails，口径不变。
        "results": results, "verdict": "PASS" if not blocking else "FAIL",
        "strict_info": strict_info,
    }
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"═══ 回归验证 · {case_id} ═══")
        print(f"目录: {run_dir} | 成员落盘: {sorted(files.keys()) or '（无）'}")
        print()
        for r in results:
            icon = {True: "✅", False: "❌", None: "ℹ️"}[r["pass"]]
            print(f"  {icon} [{r['id']}] {r.get('type','')}: {r['detail']}")
        print()
        print(f"结果：{len(passes)}/{len(results)} PASS · {len(fails)} FAIL · {len(info)} INFO → {report['verdict']}")
    # 报告落盘（供归档）
    # CYCLE-1 · S-E58（求值污染）：bench 反复求值会**改写入库的基线报告**
    # （checked_at 时间戳每次刷新）→ git 工作树变脏 → 评审 diff 全是时间戳噪音。
    # 故加 --no-report-write：只读求值场景（bench / CI 复算）不写盘。
    if no_report_write:
        if not as_json:
            print(f"报告：未写入（--no-report-write，避免污染入库基线）")
        return 0 if not blocking else 1
    rp = os.path.join(run_dir, f"regression_report__{case_id}.json")
    try:
        json.dump(report, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        if not as_json:
            print(f"报告: {os.path.relpath(rp, PKG)}")
    except Exception as e:  # noqa
        print(f"⚠️ 报告写入失败: {e}", file=sys.stderr)
    return 0 if not blocking else 1


def main():
    ap = argparse.ArgumentParser(description="TRIZ 专家团回归测试集执行器（P2-9）")
    ap.add_argument("--list", action="store_true", help="列出全部用例")
    ap.add_argument("--case", help="用例 ID（如 workflow-b-01）")
    ap.add_argument("--scaffold", action="store_true", help="准备运行目录 + 打印派单指令")
    ap.add_argument("--dir", help="要对之验证的运行目录")
    ap.add_argument("--out", help="scaffold 输出目录（默认 outputs/regression-<date>）")
    ap.add_argument("--task-id", help="覆盖 scaffold 自动生成的 task_id（须符合 envelope schema）")
    ap.add_argument("--json", action="store_true", help="机器可读输出")
    ap.add_argument("--no-report-write", action="store_true",
                    help="只读求值，不写回归报告（避免污染入库基线）")
    ap.add_argument("--strict-info", action="store_true",
                    help="J1（C30）：INFO 断言（pass=None）计为失败并返回非零 RC；"
                         "默认关闭以保持向后兼容")
    args = ap.parse_args()

    if args.list:
        return cmd_list()
    if not args.case:
        ap.print_help()
        return 2
    if args.scaffold:
        return cmd_scaffold(args.case, args.out, args.task_id)
    if args.dir:
        return cmd_verify(args.case, args.dir, args.json, args.no_report_write,
                          args.strict_info)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
