# 任务包 · 回归用例 workflow-d-01（Workflow A + Phase 5.5 治理收口 · 仅 L2 级人工触发）

> **存在理由（C26 · L-8）**：C14 扩员后全团队 9 名成员，但 `workflow-a-01` 的 expect 只列 6 名，
> 扩员后的 3 名治理成员（evidence-curator / quality-diagnostician / knowledge-steward）
> 在回归网里**零覆盖**——它们是否真被派单、是否真产出，无人检验。
> 本用例补上这层覆盖。**不替换 a-01**：a-01 是历史基线 `tests/baselines/l2-full-a01`
> （6 人落盘）的判定依据，改成 9 人会让该基线永久变红。

**本用例为 L2 级**：涉及 9 成员全链路（含 Phase 5.5 三环），耗时与 token 开销大，
**默认不由 CI 自动跑**，仅在版本发布前由人工触发。

## objective
从发明想法到申请文件草稿 + 交付前治理收口的全流程陪跑：猪舍粪沟刮粪板耐磨与易更换。

## context
- 场景：猪舍粪沟刮粪板，聚氨酯板面磨损快，更换需停栏清空。
- 已有部件清单：刮粪板本体、牵引链条、驱动减速机、导轨。
- 可接受改造成本量级：≤ 单套刮粪系统造价的 20%。
- 维护频次预期：季检。
- 失效后果容忍度：单条粪沟停运可接受，全场停运不可接受。

## constraints
- 全流程 9 成员：解其纷→甄无遗→严三性→审外审→谭无隐→权要达→**证归档→衡自新→知续存**。
- G1-G5 门禁逐项校验，任一未过不得进入下一 Phase。
- Phase 5.5 为硬性阶段：撰写完成后必须先过治理收口三环，才允许主理人汇编打包。
- 摘要 ≤300 字必须机械计量；权项禁用词正则零命中。
- 全流程 token ≤150K、墙钟 ≤60min（含 Phase 5.5 增量），超 80% 预警。

## output_format
各 Phase 落盘 outputs/regression-<date>/T-<id>__<member>.md；主理人汇编 _VERIFY.md。
成员 ID 与文件名严格对应：`T-<id>-A<nn>__<member_id>.md`。

## task_boundary
见各成员 MD 的能力/禁止边界；跨 Phase 交接必须经主理人中转（禁止横直连）。
Phase 5.5 三环**串行**且不得合并为单次 spawn——证归档的缺口清单是衡自新归因的输入，
衡自新的诊断结论是知续存审计的输入。合并即抹掉这三层依赖方向。

## task_package_json（B21 结构化校验源 · 机器可读）

```json
{
  "objective": "L2 全链路 + Phase 5.5：发明想法 -> TRIZ建模 -> 三轮查新 -> 对抗审查+二审 -> 交底书 -> 申请文件草稿 -> 证据对账 -> 质量诊断 -> 知识审计",
  "output_format": "markdown 落盘文件（正文最前置 result_envelope JSON 信封，6 必填字段）",
  "constraints": [
    "未完成3轮查新禁止撰写申请文件",
    "X级威胁出现须走 C3 检查点确认",
    "摘要须附 python len() 机械验证证据",
    "全程走主理人装配链派单，禁止成员直连",
    "Phase 5.5 三环串行，不得合并 spawn",
    "Phase 5.5 未过门禁禁止汇编交付"
  ],
  "task_boundary": "属于 Workflow A 全部阶段 + Phase 5.5 治理收口；不属于：成员自发跳阶段、绕过门禁推进、Phase 5.5 自称判绿",
  "acceptance_criteria": [
    {
      "check": "9 成员全部落盘",
      "judge_mode": "机",
      "threshold": "all landed，源 tests/cases/workflow-d-01.expected.json#A2"
    },
    {
      "check": "G1-G5 门禁登记",
      "judge_mode": "机+人",
      "threshold": "gates 语义匹配，源 tests/cases/workflow-d-01.expected.json#A3"
    },
    {
      "check": "Phase 5.5 三件套语义锚点同现",
      "judge_mode": "机",
      "threshold": "对账/三元组 + 先呈主理人复核 + 维护建议/审计 三条同时命中，源 #A6"
    },
    {
      "check": "交付包完整性对账零缺口",
      "judge_mode": "机+人",
      "threshold": "evidence-curator 对账表缺口数 = 0，或缺口已登记为显式待办并经用户确认"
    }
  ]
}
```
