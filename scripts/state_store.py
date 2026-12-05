#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
state_store.py — TASK_STATE 持久化与断点续接（v2.6.0 Batch2 · 修 S-X3/S-A2/J1）
=====================================================================
问题（S-X3）：H2 状态只存在于主理人会话内存——长链路（L2 45min）中断后
无恢复点，续接靠重读全部产出人工重建状态。

本脚本提供确定性状态读写：
  init      初始化 run 目录的 state.json（从 --task-id/--members 起步）
  update    更新一个字段（phase/gates/verdicts/retry_counts/...）
  show      打印当前状态（人类可读）
  resume    断点续接评估：打印已完成阶段、未关门禁、下一动作建议
  self-test 内置自检

state.json 结构 = architecture.md §3.2（单一权威 schema，H2 与本文档一致），
并在 v2.6.0 补齐：metrics.duration_ms_wall / conflicts / verdicts.score（S-A2/J1）。

用法：
  python3 scripts/state_store.py init --run-dir outputs/<run> --task-id T-20261107-001 \
      --members contradiction-analyst,patent-search-scout,...
  python3 scripts/state_store.py update --run-dir outputs/<run> --set phase=3 \
      --set gates.G1=true --set verdicts.examiner.result=yellow --set verdicts.examiner.score=4
  python3 scripts/state_store.py show --run-dir outputs/<run>
  python3 scripts/state_store.py resume --run-dir outputs/<run>
  python3 scripts/state_store.py self-test

退出码：0=正常 1=状态文件缺失或损坏 2=用法错误
"""
import argparse
import datetime
import json
import os
import sys

# CYCLE-1 · S-E46：PKG 此前**定义后从未被引用**（死变量）→ 移除。
# CYCLE-1 · S-E50：HERE 同样**定义后从未被引用**（死变量）→ 一并移除。
# 注意：state_store 的路径基准一律用 os.path.dirname(os.path.abspath(__file__))
# 现场推导，与其它脚本的 PKG（包根）语义不同，此处刻意不保留同名常量，避免误用。

# 门禁别名表（CYCLE-1 · S-E01/S-E02 修复，唯一真源）
# 历史缺陷：SOP（主理人 MD H2 示例）让主理人写 gates.G1..G5，而本模板用语义键 →
# 实测写入后 state.json 出现 9 键（4 语义 false + 5 编号 true），run_regression.check_gates
# 按 dict 插入序取前 5 值 = [false×4,true] → 门禁断言必然 FAIL，Phase5 永远卡死。
# 修复：G1-G5 作为别名，在 set_nested 时归一到语义键；G2 补齐三性通过落点。
GATE_ALIASES = {
    "G1": "search_3rounds_complete",
    "G2": "trinity_verdict_pass",
    "G3": "c1_c8_confirmed",
    "G4": "disclosure_gap_scan",
    "G5": "g5_format_compliant",
}

# 与 architecture.md §3.2 对齐的 state 模板（单一权威；v2.6.0 字段补齐版）
STATE_TEMPLATE = {
    "schema_version": "1.2.0",
    "task_id": "",
    "phase": 0,
    "domain": "",
    "invention_name": "",
    "search_rounds": 0,
    "verdicts": {
        "examiner": {"result": None, "score": None, "confidence": None},
        "second_opinion": {"result": None, "score": None, "confidence": None},
    },
    "gates": {
        "search_3rounds_complete": False,
        "trinity_verdict_pass": False,     # G2：examiner∈{green,yellow} ∧ second_opinion≠disagree
        "c1_c8_confirmed": False,
        "disclosure_gap_scan": False,
        "g5_format_compliant": False,
    },
    "conditions": {},          # 二审条件清单（K1..K7/M1..M7 → closed/open）· J2 对账数据源
    # S-E02（Workflow D 前置闸证据源）：查新报告 / 三性裁决的落盘文件路径。
    # 文件缺失 = 视为未查新（主理人 MD:353-359）。preflight 第12项机械校验读取本键。
    "evidence": {
        "search_report": "",    # 三轮查新报告落盘路径
        "verdict_report": "",   # 三性裁决（examiner + second_opinion）落盘路径
    },
    "retry_counts": {},
    "confirmed_items": {},
    "conflicts": [],           # L3 仲裁记录
    "metrics": {
        "total_duration_ms": 0,
        "total_duration_ms_wall": 0,   # 权威墙钟累计（H5 双轨制）
        "agent_calls": 0,
        "duration_source": "lead_measured",
        "loopback_count": 0,          # S-E10/S-E18：Phase2↔3/4 回流累计，上限 2
    },
    "history": [],             # 每次 update 的追加轨迹（断点续接的时间线）
    "updated_at": None,
}

LOOPBACK_MAX = 2               # S-E10：全局回流上限，超限升级 L4 用户裁决


def verdict_slot(v, name):
    """读取 verdicts.<name>，统一归一为 (result, score, confidence) 三元组。

    v2.19.0（D7 修复）：真实归档（C27 起路径为
    tests/baselines/_l3-crosscheck-a01/state.json，原 outputs/regression-rerun-20261201/a01）
    的 verdicts 写成**标量字符串**（"yellow" / "conditional"），而 STATE_TEMPLATE
    定义的是嵌套 dict（{"result":..., "score":..., "confidence":...}）。
    cmd_resume 此前直接 `v.get('examiner', {}).get('result')` → 标量形态下
    AttributeError: 'str' object has no attribute 'get' —— **断点续跑在本仓唯一
    一份真实运行归档上直接崩溃**。

    兼容语义（只读侧收敛，不静默改写历史归档）：
      - dict 形态 → (result, score, confidence) 三个子键
      - 标量形态 → (标量值, None, None)：标量按裁决结论理解，score/confidence 无对应值
      - 其他形态（None/数字/列表）→ (None, None, None)，不抛异常
    """
    slot = v.get(name) if isinstance(v, dict) else None
    if isinstance(slot, dict):
        return (slot.get("result"), slot.get("score"), slot.get("confidence"))
    if isinstance(slot, (str, int, float, bool)):
        return (slot, None, None)
    return (None, None, None)

PHASE_NEXT = {
    0: "Phase 1: TRIZ问题建模（contradiction-analyst）",
    1: "Phase 2: 原理引导与创意生成（contradiction-analyst）",
    2: "Phase 3: 三轮查新（patent-search-scout，≥3轮）",
    2.5: "Phase 2.5: 汇聚校准（R1结果×Phase1-2方向比对，主理人亲执）",  # S-E19
    3: "Phase 4: 对抗式三性确认（examiner → second-opinion 串行）",
    4: "Phase 5: 专利文件撰写（disclosure → attorney 串行）",
    5: "Phase 5.5: 交付前治理收口（evidence-curator → quality-diagnostician → knowledge-steward 串行）",
    5.5: "最终交付：主理人汇编打包",
}

# 终止阶段集合（L-8）：到达这些阶段即无后续派单，下一动作 = 汇编交付。
# 此前硬编码 `if phase < 5` 判定终止——Phase 5.5 引入后会被误当终止阶段
# （resume 打出「下一动作：?」，因为 PHASE_NEXT 里没有 5.5 这个键）。
# 改为查表 + 集合判定：新增阶段只需登记 PHASE_NEXT，无需改判定逻辑。
TERMINAL_PHASES = frozenset({5.5})



def state_path(run_dir):
    return os.path.join(run_dir, "state.json")


def load_state(run_dir):
    p = state_path(run_dir)
    if not os.path.isfile(p):
        return None, f"状态文件不存在：{p}（先跑 init）"
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f), None
    except Exception as e:  # noqa: BLE001 —— L-4 降级方向【fail-closed·返回错误】：状态文件损坏返回 (None, 错误串)，调用方据此判红；不返回空 dict 冒充成功。
        return None, f"状态文件损坏：{e}"


def save_state(run_dir, state, note=""):
    state["updated_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    if note:
        state["history"].append({"ts": state["updated_at"], "note": note})
    os.makedirs(run_dir, exist_ok=True)
    with open(state_path(run_dir), "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def set_nested(state, dotted_key, raw_value):
    """支持点路径赋值：phase / gates.G1 / verdicts.examiner.result / conditions.K1

    CYCLE-1 · S-E01：gates.G1..G5 为别名，自动归一到语义标准键（唯一真源 GATE_ALIASES），
    防止编号键与语义键双轨并存导致门禁永远关不掉。
    """
    # 布尔/整数/浮点/JSON 自动转型
    v = raw_value
    if isinstance(v, str):
        if v.lower() == "true":
            v = True
        elif v.lower() == "false":
            v = False
        else:
            try:
                v = int(v)
            except ValueError:
                try:
                    v = float(v)
                except ValueError:
                    pass  # 保持字符串
    keys = dotted_key.split(".")
    # 门禁别名归一（仅 gates.Gn 形态）
    if len(keys) == 2 and keys[0] == "gates" and keys[1] in GATE_ALIASES:
        keys[1] = GATE_ALIASES[keys[1]]
    cur = state
    for k in keys[:-1]:
        if k not in cur or not isinstance(cur[k], dict):
            cur[k] = {}
        cur = cur[k]
    cur[keys[-1]] = v


def cmd_init(args):
    members = [m.strip() for m in (args.members or "").split(",") if m.strip()]
    state = json.loads(json.dumps(STATE_TEMPLATE))  # 深拷贝
    state["task_id"] = args.task_id
    state["retry_counts"] = {m: 0 for m in members}
    save_state(args.run_dir, state, note=f"init（task={args.task_id}，{len(members)} 成员）")
    print(f"✅ 状态已初始化：{state_path(args.run_dir)}")
    print(f"   task_id={args.task_id}  members={len(members)}")
    return 0


def cmd_update(args):
    state, err = load_state(args.run_dir)
    if err:
        print(f"❌ {err}")
        return 1
    for kv in args.set or []:
        if "=" not in kv:
            print(f"❌ --set 格式应为 key=value：{kv}")
            return 2
        k, v = kv.split("=", 1)
        set_nested(state, k.strip(), v.strip())
    save_state(args.run_dir, state, note="; ".join(args.set or []))
    print(f"✅ 已更新 {len(args.set or [])} 项 → {state_path(args.run_dir)}")
    return 0


def cmd_show(args):
    state, err = load_state(args.run_dir)
    if err:
        print(f"❌ {err}")
        return 1
    print(json.dumps(state, ensure_ascii=False, indent=2))
    return 0


def _gates_open(state):
    return [g for g, v in state.get("gates", {}).items() if not v]


def _conditions_open(state):
    return [k for k, v in state.get("conditions", {}).items() if not v]


def cmd_resume(args):
    """断点续接评估：给主理人一张'从哪里继续'的确定性清单。"""
    state, err = load_state(args.run_dir)
    if err:
        print(f"❌ {err}")
        return 1
    phase = state.get("phase", 0)
    open_gates = _gates_open(state)
    open_conds = _conditions_open(state)
    v = state.get("verdicts", {})

    print(f"📋 断点续接评估 — {state.get('task_id') or '(未命名任务)'}")
    print(f"   运行目录：{os.path.abspath(args.run_dir)}")
    print(f"   最后更新：{state.get('updated_at')}")
    print(f"   当前阶段：Phase {phase}")
    # L-8：终止判定改为查表（TERMINAL_PHASES）+ 阶段登记表，不硬编码数值阈值。
    # 此前 `if phase < 5` 会让 Phase 5.5 落进 else 分支打出「汇编交付包」，
    # 而 PHASE_NEXT 又没有 5.5 键 → 另一条路径打出「下一动作：?」。
    if phase in TERMINAL_PHASES:
        print("   下一动作：汇编交付包")
    else:
        print(f"   下一动作：{PHASE_NEXT.get(phase, '?（阶段未登记，请补 state_store.PHASE_NEXT）')}")
    print(f"   查新进度：{state.get('search_rounds', 0)}/3 轮")
    print(f"   未关门禁：{open_gates or '无'}")
    # CYCLE-1 · S-E01/S-E02：门禁按 G1-G5 契约逐项显示标准键真值（含 G2 三性通过）
    g = state.get("gates", {})
    gate_line = " | ".join(
        f"{gn}={'✅' if g.get(sem) else '⛔'}" for gn, sem in GATE_ALIASES.items())
    print(f"   G1-G5：{gate_line}")
    print(f"   回流计数：{state.get('metrics', {}).get('loopback_count', 0)}/{LOOPBACK_MAX}"
          + (" ⛔ 已达上限→升级 L4 用户裁决" if state.get('metrics', {}).get('loopback_count', 0) >= LOOPBACK_MAX else ""))
    # S-E18：查新未完成时禁止推进 Phase 4/5（机械拦截，非散文）
    # C27 · W3 根治：此前这里只 print 「⛔ 阻断」却仍 `return 0`，
    # 与注释「机械拦截，非散文」矛盾——调用方（CI/主理人）只看 RC 会放行。
    # 阻断必须以退出码表达，否则等于「喊停但不拦」。
    blocked = False
    if phase >= 3 and not g.get("search_3rounds_complete"):
        print("   ⛔ 阻断：三轮查新未完成（G1=false），禁止进入 Phase 4/5；须重跑 R1-R3")
        blocked = True
    # v2.19.0（D7）：verdicts 兼容 dict / 标量两种落盘形态，避免真实归档上崩溃
    ex_result, ex_score, _ex_conf = verdict_slot(v, "examiner")
    so_result, so_score, _so_conf = verdict_slot(v, "second_opinion")
    print(f"   一审裁决：{ex_result or '未产出'}"
          f"（score={ex_score}）")
    print(f"   二审表态：{so_result or '未产出'}"
          f"（score={so_score}）")
    if open_conds:
        print(f"   ⚠ 二审条件未关闭 {len(open_conds)} 项：{open_conds}（进 Phase 5 前须兑现或登记待办）")
    print(f"   重试计数：{state.get('retry_counts') or '{}'}")
    print(f"   冲突记录：{len(state.get('conflicts', []))} 条")
    # C29-F9：history 由外部/手工编辑写入时可能畸形（缺 ts / note 非字符串 /
    # 末项非 dict）。旧实现直接 hist[-1]['ts'] / ['note'][:60] → KeyError/TypeError
    # 裸栈崩溃。改为防御取值，缺失字段显示占位符，不中断断点续接。
    hist = state.get("history", [])
    last = hist[-1] if isinstance(hist, list) and hist and isinstance(hist[-1], dict) else {}
    if last:
        ts_txt = str(last.get("ts") or "未知")
        note_txt = str(last.get("note") or "")[:60]
        print(f"   最近轨迹：{ts_txt} — {note_txt}")
    return 1 if blocked else 0


def cmd_reset_for_rework(args):
    """CYCLE-1 · S-E18 硬闸门：Phase 3/4 裁决→退回 Phase 2 二次改进时，
    机械重置查新进度与全部门禁（防止改后方案未经重新三轮查新即进 Phase4/5），
    并累计 loopback_count；超 LOOPBACK_MAX 时 exit 2 要求升级 L4 用户裁决。

    用法：python3 scripts/state_store.py reset_for_rework --run-dir <RUN_DIR> --reason "查新红/4条X级"
    """
    state, err = load_state(args.run_dir)
    if err:
        print(f"❌ {err}")
        return 1
    n = state.get("metrics", {}).get("loopback_count", 0)
    if n >= LOOPBACK_MAX:
        print(f"⛔ 回流已达上限 {n}/{LOOPBACK_MAX}——按 H3/S-E10 升级 L4 用户裁决，"
              f"禁止再次退回 Phase 2（防无限循环与预算耗尽）")
        return 2
    state["phase"] = 2
    state["search_rounds"] = 0
    for sem in GATE_ALIASES.values():
        state["gates"][sem] = False
    state["metrics"]["loopback_count"] = n + 1
    state["conflicts"].append({
        "type": "rework_reset", "reason": args.reason, "loopback": n + 1,
        "ts": datetime.datetime.now().isoformat(timespec="seconds"),
    })
    save_state(args.run_dir, state, note=f"reset_for_rework（{args.reason}）→ 重跑 R1-R3")
    print(f"✅ 已重置：phase=2 / search_rounds=0 / G1-G5 全 false / loopback={n+1}/{LOOPBACK_MAX}")
    print("   ⚠ 下一动作强制：Phase 2 二次改进 → **重跑 Phase 3 三轮查新（R1-R3）** → 重新 Phase 4")
    return 0


def cmd_self_test(args):
    import tempfile
    ok = True
    with tempfile.TemporaryDirectory() as td:
        # 1) init
        r = subprocess_run([sys.executable, os.path.abspath(__file__), "init",
                            "--run-dir", td, "--task-id", "T-20261107-TEST",
                            "--members", "contradiction-analyst,patent-search-scout"])
        ok &= (r == 0)
        # 2) update 嵌套键（用 G1 别名，验证归一）
        r = subprocess_run([sys.executable, os.path.abspath(__file__), "update",
                            "--run-dir", td, "--set", "phase=3",
                            "--set", "gates.G1=true",
                            "--set", "verdicts.examiner.result=yellow",
                            "--set", "verdicts.examiner.score=4",
                            "--set", "conditions.K1=true"])
        ok &= (r == 0)
        # 3) 读回断言
        state, err = load_state(td)
        if err:
            print(f"  ❌ 读回失败: {err}")
            return 1
        checks = [
            ("task_id", state["task_id"] == "T-20261107-TEST"),
            ("phase=3", state["phase"] == 3),
            ("G1别名归一→标准键", state["gates"]["search_3rounds_complete"] is True),
            ("无G1野键", "G1" not in state["gates"]),
            ("G2落点存在", "trinity_verdict_pass" in state["gates"]),
            ("loopback_count=0", state["metrics"]["loopback_count"] == 0),
            ("examiner.result", state["verdicts"]["examiner"]["result"] == "yellow"),
            ("examiner.score(int)", state["verdicts"]["examiner"]["score"] == 4),
            ("conditions.K1", state["conditions"]["K1"] is True),
            ("history追加", len(state["history"]) == 2),
        ]
        for name, passed in checks:
            print(f"  {'✅' if passed else '❌'} {name}")
            ok &= passed
        # 4) resume 可执行
        r = subprocess_run([sys.executable, os.path.abspath(__file__), "resume", "--run-dir", td])
        ok &= (r == 0)
        # 5) CYCLE-1：G1-G5 全别名写入 → 标准键全 true（S-E01 回归防线）
        r = subprocess_run([sys.executable, os.path.abspath(__file__), "update",
                            "--run-dir", td] + sum([["--set", f"gates.G{i}=true"] for i in range(1, 6)], []))
        ok &= (r == 0)
        state, _ = load_state(td)
        all_closed = all(state["gates"].get(sem) is True for sem in GATE_ALIASES.values())
        no_wild = not any(k in state["gates"] for k in GATE_ALIASES)
        print(f"  {'✅' if all_closed else '❌'} G1-G5 别名写入→5 标准键全 true")
        print(f"  {'✅' if no_wild else '❌'} 无编号野键")
        ok &= all_closed and no_wild
        # 6) CYCLE-1：reset_for_rework 机械重置（S-E18）
        r = subprocess_run([sys.executable, os.path.abspath(__file__), "reset_for_rework",
                            "--run-dir", td, "--reason", "self-test 探针"])
        ok &= (r == 0)
        state, _ = load_state(td)
        reset_ok = (state["phase"] == 2 and state["search_rounds"] == 0
                    and all(not state["gates"].get(sem) for sem in GATE_ALIASES.values())
                    and state["metrics"]["loopback_count"] == 1)
        print(f"  {'✅' if reset_ok else '❌'} reset_for_rework：phase=2/查新清零/G全false/回流+1")
        ok &= reset_ok
        # 7) v2.19.0（D7）：verdicts 标量形态兼容 —— 真实归档写标量字符串，
        #    此前 cmd_resume 直接 .get().get() → AttributeError 崩溃。
        #    探针：把 verdicts 改写成标量后 resume 必须仍 RC=0 且能读出裁决值。
        scalar_ok = True
        try:
            st, _ = load_state(td)
            st["verdicts"] = {"examiner": "yellow", "second_opinion": "conditional"}
            with open(state_path(td), "w", encoding="utf-8") as f:
                json.dump(st, f, ensure_ascii=False, indent=2)
            r = subprocess_run([sys.executable, os.path.abspath(__file__), "resume", "--run-dir", td])
            scalar_ok = (r == 0)
            res, _, _ = verdict_slot(st.get("verdicts", {}), "examiner")
            scalar_ok = scalar_ok and res == "yellow"
            res2, _, _ = verdict_slot(st.get("verdicts", {}), "second_opinion")
            scalar_ok = scalar_ok and res2 == "conditional"
        except Exception as e:  # noqa: BLE001 —— 探针内部异常即判失败，不得掩盖
            scalar_ok = False
            print(f"     探针异常: {type(e).__name__}: {e}")
        print(f"  {'✅' if scalar_ok else '❌'} verdicts 标量形态兼容（resume 不崩溃）")
        ok &= scalar_ok
        # 8) C29-F9：畸形 history（缺 ts / note 非字符串 / 末项非 dict）→ resume 不崩溃
        malformed_ok = True
        for bad_hist in ([{"note": "缺 ts 字段"}],
                         [{"ts": 12345, "note": None}],
                         ["not-a-dict"], []):
            try:
                st, _ = load_state(td)
                st["history"] = bad_hist
                with open(state_path(td), "w", encoding="utf-8") as f:
                    json.dump(st, f, ensure_ascii=False, indent=2)
                r = subprocess_run([sys.executable, os.path.abspath(__file__),
                                    "resume", "--run-dir", td])
                malformed_ok = malformed_ok and (r == 0)
            except Exception as e:  # noqa: BLE001 —— 探针内部异常即判失败，不得掩盖
                malformed_ok = False
                print(f"     探针异常: {type(e).__name__}: {e}")
        print(f"  {'✅' if malformed_ok else '❌'} 畸形 history 兼容（resume 不崩溃）")
        ok &= malformed_ok
    print("self-test ✅" if ok else "self-test ❌")
    return 0 if ok else 1


def subprocess_run(cmd):
    import subprocess
    return subprocess.run(cmd, capture_output=True, text=True).returncode


def main():
    ap = argparse.ArgumentParser(description="TASK_STATE 持久化与断点续接")
    sub = ap.add_subparsers(dest="cmd")

    p1 = sub.add_parser("init")
    p1.add_argument("--run-dir", required=True)
    p1.add_argument("--task-id", required=True)
    p1.add_argument("--members", default="")

    p2 = sub.add_parser("update")
    p2.add_argument("--run-dir", required=True)
    p2.add_argument("--set", action="append", default=[])

    p3 = sub.add_parser("show")
    p3.add_argument("--run-dir", required=True)

    p4 = sub.add_parser("resume")
    p4.add_argument("--run-dir", required=True)

    p5 = sub.add_parser("self-test")
    p5.add_argument("--run-dir", default="")

    p6 = sub.add_parser("reset_for_rework", help="退回Phase2二次改进：机械重置查新与门禁（S-E18）")
    p6.add_argument("--run-dir", required=True)
    p6.add_argument("--reason", required=True, help="退回原因（如 查新红/4条X级/审查红）")

    args = ap.parse_args()
    if args.cmd == "init":
        return cmd_init(args)
    if args.cmd == "update":
        return cmd_update(args)
    if args.cmd == "show":
        return cmd_show(args)
    if args.cmd == "resume":
        return cmd_resume(args)
    if args.cmd == "self-test":
        return cmd_self_test(args)
    if args.cmd == "reset_for_rework":
        return cmd_reset_for_rework(args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
