# 回归运行 · workflow-a-01

- 用例：`tests/cases/workflow-a-01.task.md`（L2 级 · 目标 full-team）
- 建议任务 ID：`T-20261130-A01`
- 运行目录：`../../../../../../../../tmp/triz_rr_a01`

## 派单步骤（主理人执行）

1. 装配 spawn 文案：
   ```bash
   python3 scripts/assemble_spawn_prompt.py --member <成员> \
     --phase 2 --task-id T-20261130-A01 --task-file tests/cases/workflow-a-01.task.md \
     --run-dir ../../../../../../../../tmp/triz_rr_a01 --check-task-package \
     --out ../../../../../../../../tmp/triz_rr_a01/spawn.md
   ```
2. spawn 成员并等待落盘（产出写入 `../../../../../../../../tmp/triz_rr_a01/`）
3. 计量：`python3 scripts/token_budget_check.py --meter ../../../../../../../../tmp/triz_rr_a01 --ledger`
4. 验证：`python3 scripts/run_regression.py --case workflow-a-01 --dir ../../../../../../../../tmp/triz_rr_a01`

## 断言清单

- [A1] task_package_elements：{"expect": ["objective", "output_format", "constraints", "task_boundary"]}
- [A2] all_members_landed：{"expect": ["contradiction-analyst", "patent-search-scout", "patent-examiner-sim", "second-opinion-reviewer", "disclosure-architect", "patent-attorney-writer"]}
- [A3] gates：{"expect": ["G1", "G2", "G3", "G4", "G5"]}
- [A4] abstract_max_chars：{"max": 300, "note": "机械计量，不得自评"}
- [A5] forbidden_regex：{"patterns": ["大约", "左右", "之类的", "最好", "优选", "若干", "大幅", "显著提高"], "scope": "claims"}
- [A6] budget：{"max_tokens": 120000, "max_wall_min": 45}
- [A7] conditions_closed：{"note": "J2：二审条件清单逐条兑现对账（state.json 优先，文本扫描回退）"}

## 恢复点（断点续接 · v2.6.0）

- 状态文件：`state.json`（本目录，已随 scaffold 初始化）
- 中断恢复：`python3 scripts/state_store.py resume --run-dir ../../../../../../../../tmp/triz_rr_a01`
- 每次主理人 VERIFY 后更新：`python3 scripts/state_store.py update --run-dir ../../../../../../../../tmp/triz_rr_a01 --set phase=N --set gates.GX=true`
- 追加轨迹自动写入 state.json 的 history[]，续接时按"最后更新 + 未关门禁 + 下一动作"三要素恢复

