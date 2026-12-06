#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
兼容 shim（v3.4.2 P0-1 分发修复，2026-10-15；原 v3.4.1 R9 shared-core 下沉）
==============================================================================
本包的实现已下沉至联邦共享件：my-experts/plugins/shared-core/assemble_spawn_prompt.py
（4 个无差异包共用同一份真源，消除 378 行 x 4 的拷贝漂移）。
本文件保留入口兼容——sop-stages.md / 各成员 MD 均引用 scripts/assemble_spawn_prompt.py。

解析顺序（两级，先联邦后兜底）：
  1. 联邦真源：从「专家包根的父目录」起逐级向上找 shared-core/assemble_spawn_prompt.py
     （最多 4 层）。安装态路径 .../marketplaces/my-experts/plugins/<pkg> 的父目录即为
     plugins/，命中联邦 core —— 真源优先，运行时不产生漂移。
  2. vendor 兜底：<pkg>/vendor/shared-core/assemble_spawn_prompt.py。
     仅在联邦 core 缺失时启用（git clone 后直跑 / CI / 离线开发态），
     保证 `git clone → python3 scripts/assemble_spawn_prompt.py --list-members` 开箱可用。
  3. 两者皆无 → exit 3（保留原诊断信息）。

防漂移：
  tests/test_vendor_core.py 在安装态（联邦 core 存在）比对 vendor 副本 sha256，
  不一致即 FAIL 并提示 sync 命令；联邦缺失时自动 SKIP（git/CI 场景不误报）。

调试：
  SHIM_DEBUG=1 python3 scripts/assemble_spawn_prompt.py --list-members
  → stderr 打印解析到的 core 路径与来源（federal / vendor）。

环境变量：
  EXPERT_DIR  显式指定专家包根（core 内优先级：--expert-dir > EXPERT_DIR > 位置反推）
  SHIM_DEBUG  打印 core 解析来源
"""

import contextlib
import importlib.util
import io
import os
import sys
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG = os.path.dirname(_HERE)                                  # 调用方专家包根
_CORE_NAME = "assemble_spawn_prompt.py"
_MAX_UP = 4                                                    # 向上查找最大层数

# 联邦 core 相对「某目录」的路径；vendor 兜底路径
_FEDERAL_REL = os.path.join("shared-core", _CORE_NAME)
_VENDOR_REL = os.path.join("vendor", "shared-core", _CORE_NAME)


def _find_federal() -> str | None:
    """联邦真源：从专家包根的【父目录】起逐级向上找（不含包内自身）。

    不写死层数——安装态路径随 marketplace 嵌套深度变化
    （.../marketplaces/my-experts/plugins/<pkg>）。
    从父目录起步是关键：若包含 _PKG 自身，安装态会把包内任何 shared-core/
    误判为真源，反而制造第二份副本。
    """
    d = os.path.dirname(_PKG)
    for _ in range(_MAX_UP):
        cand = os.path.join(d, _FEDERAL_REL)
        if os.path.isfile(cand):
            return cand
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return None


def _find_vendor() -> str | None:
    """vendor 兜底副本：包内 vendor/shared-core/。"""
    cand = os.path.join(_PKG, _VENDOR_REL)
    return cand if os.path.isfile(cand) else None


_FEDERAL = _find_federal()
_VENDOR = _find_vendor()
_CORE = _FEDERAL or _VENDOR
_SOURCE = "federal" if _FEDERAL else ("vendor" if _VENDOR else None)


def _debug(msg: str) -> None:
    if os.environ.get("SHIM_DEBUG"):
        sys.stderr.write(f"[assemble_spawn_prompt shim] {msg}\n")


if _CORE is None:
    sys.stderr.write(
        "[assemble_spawn_prompt shim] shared-core 缺失（自 %s 向上 %d 层未找到联邦件，"
        "且包内无 vendor 兜底）\n"
        "  本包实现已下沉至联邦共享件。请确认安装态 .../plugins/shared-core/ 存在；\n"
        "  若在 git 仓库结构中运行，请确认 vendor/shared-core/ 已随仓库分发，\n"
        "  或从 vet-med-ppt-team 仓库的 shared-core/ 取回。\n" % (_PKG, _MAX_UP))
    sys.exit(3)

_debug(f"core = {_CORE}（来源: {_SOURCE}）")

# 专家包根显式传给 core（core 内优先级：--expert-dir > EXPERT_DIR > 位置反推）
os.environ.setdefault("EXPERT_DIR", _PKG)

_spec = importlib.util.spec_from_file_location("_shared_core_assemble_spawn_prompt", _CORE)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

# ─────────────────────────────────────────────────────────────────────────────
# C30-F6：本包增量后处理 —— forbidden_boundary 装配注入（不改联邦 core / vendor）
# -----------------------------------------------------------------------------
# 真源 = docs/architecture.md §二 角色矩阵「禁止边界」列，解析口径与
# scripts/contract_enforce.py:993-1067 自测1b 完全一致（同一份只读解析，不硬编码
# 第二份 member→role 映射）。注入发生在 core.main() 产出完整 prompt 之后：
#   - stdout 路径：redirect_stdout 捕获 prompt → 追加段 → 写回真实 stdout；
#   - --out 路径：core 写文件 → 读回 → 追加段 → 覆盖写回（幂等，重复执行不叠加）。
# core 的 log() 走 stderr，不会污染捕获到的 prompt 正文。
# ─────────────────────────────────────────────────────────────────────────────

_BOUNDARY_MARKER = "【本角色禁止边界 forbidden_boundary】"
_ARCH_PATH = Path(_PKG) / "docs" / "architecture.md"
_VALID_ROLES = ("Orchestrator", "Analyzer", "Executor", "Reviewer")


def load_role_matrix(arch_path=None):
    """只读解析 docs/architecture.md §二 角色矩阵 → {member_id: {role, forbids}}。

    解析口径与 contract_enforce.py 自测1b 逐字一致：取首列为 **Role**<br> 形态、
    第 4 列含 ❌ 的行；第 2 列成员按 <br> 拆，第 4 列禁止边界按 <br> 拆并去 ❌。
    """
    ap = Path(arch_path) if arch_path else _ARCH_PATH
    text = ap.read_text(encoding="utf-8")
    role_rows = {}
    for ln in text.split("\n"):
        if not (ln.strip().startswith("|") and "**" in ln and "<br>" in ln):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) < 6:
            continue
        role = cells[0].replace("**", "").split("<br>")[0].strip()
        if role not in _VALID_ROLES:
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
    return role_rows


def _format_boundary_segment(member_id, info):
    lines = [
        _BOUNDARY_MARKER,
        "角色：%s（成员：%s）" % (info["role"], member_id),
        "真源：docs/architecture.md §二 角色矩阵「禁止边界」列（运行时注入，schema 非 required）",
        "本角色不得越界事项：",
    ]
    lines += ["  - " + f for f in info["forbids"]]
    return "\n".join(lines)


def inject_forbidden_boundary(prompt_text, member_id, arch_path=None):
    """把角色禁止边界段追加到 prompt 末尾；幂等（已含段则原样返回）。

    未知成员（不在 §二 矩阵）→ 抛 ValueError，由调用方决定是否降级放行
    （动态成员白名单不在矩阵内，CLI 层降级为 debug 放行，不破坏既有装配）。
    """
    matrix = load_role_matrix(arch_path)
    if member_id not in matrix:
        raise ValueError("成员 %s 不在 docs/architecture.md §二 角色矩阵中" % member_id)
    if _BOUNDARY_MARKER in prompt_text:
        return prompt_text
    seg = _format_boundary_segment(member_id, matrix[member_id])
    return prompt_text.rstrip("\n") + "\n\n" + seg + "\n"


def _inject_or_passthrough(text, member_id):
    """CLI 层包装：矩阵内成员注入；不在矩阵（如动态成员）debug 放行不注入。"""
    if not member_id:
        return text
    try:
        return inject_forbidden_boundary(text, member_id)
    except (ValueError, OSError) as e:
        _debug(f"forbidden_boundary 注入跳过（{e}）")
        return text


def _argv_value(flag):
    """从 sys.argv 读取 --flag VALUE 或 --flag=VALUE，不消费参数。"""
    argv = sys.argv[1:]
    for i, a in enumerate(argv):
        if a == flag and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith(flag + "="):
            return a.split("=", 1)[1]
    return None


def _self_test_boundary():
    """F6 能红三段式：旧态无段判红 / 新版注入归正 / 换角色防过宽 + 幂等 + 未知成员拒绝。"""
    ok = True
    print("== F6 shim --self-test：forbidden_boundary 注入 ==")
    matrix = load_role_matrix()
    print("  ✅ 角色矩阵解析：%d 成员（真源 docs/architecture.md §二）" % len(matrix))
    base = "【spawn prompt 正文】\n此处为角色定义与任务包正文。"

    # ① 旧态判红：未注入的 prompt 无标记段
    if _BOUNDARY_MARKER in base:
        print("  ❌ ① 旧态判红失败：基线样本已含标记")
        ok = False
    else:
        print("  ✅ ① 旧态（无注入）判红：prompt 无 forbidden_boundary 段")

    # ② 新版归正：三角色注入后段非空、角色正确、成员禁止边界条目进入正文
    samples = [("contradiction-analyst", "Analyzer"),
               ("disclosure-architect", "Executor"),
               ("patent-examiner-sim", "Reviewer")]
    segments = {}
    for mid, expect_role in samples:
        if mid not in matrix:
            print("  ❌ ② 角色矩阵缺成员：%s" % mid)
            ok = False
            continue
        got = inject_forbidden_boundary(base, mid)
        seg = got.split(_BOUNDARY_MARKER, 1)[-1]
        segments[mid] = seg
        info = matrix[mid]
        good = (info["role"] == expect_role and info["forbids"]
                and all(x in seg for x in info["forbids"]))
        if good:
            print("  ✅ ② %s → %s：注入段非空，含 %d 条禁止边界"
                  % (mid, expect_role, len(info["forbids"])))
        else:
            print("  ❌ ② %s → %s：注入段角色/内容不符" % (mid, expect_role))
            ok = False

    # ③ 防过宽对照：换成员段内容必须不同（不是写死同一段）
    if len(set(segments.values())) == len(samples):
        print("  ✅ ③ 防过宽：三角色注入段两两不同（Analyzer≠Executor≠Reviewer）")
    else:
        print("  ❌ ③ 防过宽失败：不同角色注入段相同（疑似写死）")
        ok = False

    # ④ 幂等：重复注入不叠加
    once = inject_forbidden_boundary(base, "contradiction-analyst")
    twice = inject_forbidden_boundary(once, "contradiction-analyst")
    if once == twice:
        print("  ✅ ④ 幂等：重复注入输出不变")
    else:
        print("  ❌ ④ 幂等失败：重复注入叠加了段")
        ok = False

    # ⑤ 未知成员拒绝
    try:
        inject_forbidden_boundary(base, "not-a-real-member")
        print("  ❌ ⑤ 未知成员未被拒绝")
        ok = False
    except ValueError:
        print("  ✅ ⑤ 未知成员拒绝（ValueError）")
    return 0 if ok else 1


def _main_with_boundary():
    # shim 自测优先于 core CLI（core 无 --self-test 参数）
    if "--self-test" in sys.argv:
        return _self_test_boundary()

    member = _argv_value("--member")
    out = _argv_value("--out")

    if not out:
        # stdout 路径：捕获 core 的 prompt（log() 走 stderr，不污染正文）
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = _mod.main()
        text = buf.getvalue()
        sys.stdout.write(_inject_or_passthrough(text, member) if rc == 0 else text)
        return rc

    # --out 路径：core 写文件后，读回追加再覆盖写（幂等）
    rc = _mod.main()
    if rc == 0 and member:
        p = Path(out).expanduser()
        if p.is_file():
            p.write_text(_inject_or_passthrough(p.read_text(encoding="utf-8"), member),
                         encoding="utf-8")
        else:
            _debug(f"--out 文件不存在，跳过边界注入：{p}")
    return rc


if __name__ == "__main__":
    sys.exit(_main_with_boundary())
