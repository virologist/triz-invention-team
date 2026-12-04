# 回归运行 · workflow-c-01

- 用例：`tests/cases/workflow-c-01.task.md`（L1 级 · 目标 patent-search-scout）
- 建议任务 ID：`T-20261130-C01`
- 运行目录：`../../../../../../../../tmp/triz_rr_c01`

## 派单步骤（主理人执行）

1. 装配 spawn 文案：
   ```bash
   python3 scripts/assemble_spawn_prompt.py --member patent-search-scout \
     --phase 2 --task-id T-20261130-C01 --task-file tests/cases/workflow-c-01.task.md \
     --run-dir ../../../../../../../../tmp/triz_rr_c01 --check-task-package \
     --out ../../../../../../../../tmp/triz_rr_c01/spawn.md
   ```
2. spawn 成员并等待落盘（产出写入 `../../../../../../../../tmp/triz_rr_c01/`）
3. 计量：`python3 scripts/token_budget_check.py --meter ../../../../../../../../tmp/triz_rr_c01 --ledger`
4. 验证：`python3 scripts/run_regression.py --case workflow-c-01 --dir ../../../../../../../../tmp/triz_rr_c01`

## 断言清单

- [A1] task_package_elements：{"expect": ["objective", "output_format", "constraints", "task_boundary"]}
- [A2] envelope_required_fields：{"expect": ["agent_id", "task_id", "phase", "status", "confidence", "deliverable_summary"]}
- [A3] envelope_agent_id：{"expect": "patent-search-scout"}
- [A4] min_count：{"field": "search_rounds", "pattern": "第[一二三1-3]轮|R[123]|轮次", "min": 3}
- [A5] required_regex：{"patterns": ["E类|E 类|抵触申请"], "note": "E类结论必须显式给出（有/无/未检索），不得静默省略"}
- [A6] required_regex：{"patterns": ["法\\s?25|法25"], "note": "客体预审必须显式判定法25排除项；any_member=首轮(A01)与复检(A03)并存时任一命中即过（2026-11-08 根因修复：member_files 最后文件覆盖曾致误判）", "any_member": true}
- [A7] forbidden_regex：{"patterns": ["大约", "左右", "之类的", "最好", "优选", "若干", "高效", "大幅"], "patterns_source": "frontmatter"}
- [A8] min_chars：{"min": 3000}

## 恢复点（断点续接 · v2.6.0）

- 状态文件：`state.json`（本目录，已随 scaffold 初始化）
- 中断恢复：`python3 scripts/state_store.py resume --run-dir ../../../../../../../../tmp/triz_rr_c01`
- 每次主理人 VERIFY 后更新：`python3 scripts/state_store.py update --run-dir ../../../../../../../../tmp/triz_rr_c01 --set phase=N --set gates.GX=true`
- 追加轨迹自动写入 state.json 的 history[]，续接时按"最后更新 + 未关门禁 + 下一动作"三要素恢复

