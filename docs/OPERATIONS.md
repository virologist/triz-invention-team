# Expert Package Operations Playbook

> 跨会话/平台时序问题的可观测性补全 + 日常运维速查。
> 恢复playbook 直接解决 FAIL-005「silent file loss」模式；工具清单随 v2.5.x 更新。

## 一、症状→处置速查

| 症状 | 处置 |
|---|---|
| `validate_expert.py` 报 `Team type must have settings.json` | **误报 · 不处置**（2026-11-08 重新核验并订正 11-04 结论）：宿主**运行时**从不读 settings.json（§二取证仍成立），但 `plugins/cache/` 下 5.9.3 缓存版 validate_expert.py **仍带该判据**——校验报此错可直接忽略（本包 settings.json 已移除且 register_expert 照常成功）。**禁止**为消除此报错重建 settings.json（§二「禁止恢复」不变）。根治待宿主更新缓存脚本 |
| `assemble_spawn_prompt.py --list-members` 退出码 3 | shared-core 不可达 → 检查 `vendor/shared-core/` 兜底是否存在（`tests/test_vendor_core.py` 可自检） |
| `token_budget_check.py --meter` 输出 0 行 | 落盘文件 task_id 不符合 `T-YYYYMMDD-{NNN或字母数字}` 契约 → 见 failure-008 |
| 回归断言 FAIL 但成员自评 success | 先核对文件是否仍在写入（cksum 两次一致性），再查 `regression_report__*.json` 明细 |

## 二、~~恢复playbook~~ **已废弃 · 禁止执行（2026-11-04 订正）**

> ⚠️ **本节原有的 `settings.json` 重建脚本已作废，任何情况下都不要执行。**
> 原文（保留作纠错轨迹，勿照抄）：
> ```
> printf '{\n  "agent": "triz-invention-team-team-lead"\n}\n' > settings.json
> python3 .../skill-expert-manager/0.1.0/scripts/validate_expert.py .
> python3 .../skill-expert-manager/0.1.0/scripts/register_expert.py . --session-id <session-id>
> ```

**根因（已从宿主 `app.asar` 源码取证）**：`ExpertPluginService.readGeneratedAgentOverride(path)`
把「JSON **恰有 1 个键且该键为非空字符串 `agent`**」的 `settings.json` 判定为**宿主私有 agent override 缓存**，
于是 `removeGeneratedAgentOverrideFile()`（激活专家时）与 `removePersistedGeneratedAgentOverrides()`
（**宿主启动时**遍历 `marketplaces/*/plugins/*/settings.json`）都会 `unlink` 它。
上面那行 `printf` 生成的**正是这个格式** ⇒ 重建一次、宿主删一次，这是「跨会话丢失」的真相，
不是 OneDrive 同步竞态，也不是工具时序问题。

**另外两条已失效的前提**：
1. 宿主解析 agent 名走 `plugin.json` 的 `agentName` / `teamInfo.leadAgent` / `agents[]` 与 markdown frontmatter，
   **从不读 `settings.json`** ⇒ 该文件运行时无功能价值。
2. 现行 `validate_expert.py`（`workbuddy-builtin/skill-expert-manager/5.9.3-*`）**已无 settings.json 判据**；
   旧文档中写死的 `0.1.0` 版本目录也早已不存在 ⇒ 双重悬空引用。

**现行做法**：本包 `settings.json` 已移除（commit `91be1a1`）。校验/注册用 `plugin.json` 即可，
脚本路径按 `~/.workbuddy/plugins/cache/workbuddy-builtin/skill-expert-manager/<实际版本>/scripts/` 动态定位，
**不要写死版本号**。若某处仍报「Team 型必需 settings.json」，那是旧版缓存脚本，先核对脚本版本，
而不是把文件加回来。

## 三、工具清单

> 清单以脚本输出为准；当前脚本数与版本见 `python3 scripts/self_gate.py` 输出（本文件不写死数字，见下方约定）。

| 脚本 | 用途 | 何时跑 |
|---|---|---|
| `scripts/preflight_check.py` | 建队前 15 项检查（失败索引/路由可写/预算/Phase0五参数/权威数据/装配器/skills路径/C3检查点/诊断触发器/登记表结构/README结构图/**Workflow D 前置闸**/**state 模板三处真源一致性**/**routing-log 列契约**/**task_id 契约五处一致 + 反幽灵契约**）；`--self-test` 为判据自测形态（tempdir 能红变异，已列入 self_gate GATES） | **每次建队前（强制）** |
| `scripts/assemble_spawn_prompt.py` | spawn 文案装配（shared-core shim + vendor 兜底） | 每次派单（强制） |
| `scripts/failure_memory.py` | 失败记忆摘要注入（按成员/关键词筛 expert-failures） | 每次派单第2步（强制） |
| `scripts/token_budget_check.py` | 预算估算（默认）/ 产出机械计量（`--meter --ledger`） | 建队前 + 每次交付后 |
| `scripts/query_triz_matrix.py` | 矛盾矩阵确定性查询（1521 交叉点） | 成员按需（analyst/examiner/reviewer） |
| `scripts/verify_triz_data.py` | 权威数据自检（A/B/C/D 四类不变量） | preflight 内自动 + 改数据后 |
| `scripts/run_regression.py` | 回归测试集执行（--list/--scaffold/--case X --dir） | L1：日常改动后；L2：发布前 |
| `scripts/agent_ci_gate.py` | 信封 schema 门禁（`--strict` / `--self-test`） | pre-commit 钩子内自动 + push 门禁 |
| `scripts/state_store.py` | TASK_STATE 持久化与断点续接（init/update/show/resume） | 每次 VERIFY 后（强制·Batch2） |
| `scripts/contract_enforce.py` | 9 成员契约门禁（禁词真源=frontmatter + 机械验证） | pre-commit 第④层 + VERIFY |
| `scripts/check_claim_scope.py` | 交底书必要特征→独立权项 LCS 映射 | Phase 5b 后 |
| `scripts/skill_test_runner.py` | skills/*/test-prompts.json 回归 | 改 skill 后 |
| `scripts/triz_benchmark.py` | A-Evolve benchmark 适配/独立求值（0.0-1.0 分） | 演化闭环 / 断言快照（Batch5B） |
| `scripts/cost_profile.py` | 成员成本画像（metrics.jsonl 聚合 → tokens/墙钟 P90 + 成功率） | 建队前（U1）+ 每次交付后台账累积 |
| `scripts/patent_knowledge.py` | 专利族谱记忆（scout 产出的 X/Y 威胁沉淀 + 按域召回） | Phase 3 前查询（U3）+ 查新完成后沉淀 |
| `scripts/spawn_watchdog.py` | 成员停滞看门狗（四态判定 OK/WATCH/STALL/TIMEOUT + H4 处置建议） | 每次派单等待窗口（P2-15 简版） |
| `scripts/threat_grade.py` | **X/E 级威胁判定唯一真源**（结构化载体识别 + 专利号去重 + 多轮聚合 + C3 触发语义） | preflight 第8项自动调用 + patent_knowledge 消费 |
| `scripts/boundary_guard.py` | **成员产出越界红线机械拦截**（B1-B5 信号 + 角色矩阵 + verdict 四态 + 默认 fail-closed） | 每次 VERIFY 收产出前（验收侧红线）；已由 self_gate 机械触发 |
| `scripts/self_gate.py` | **判别力门禁唯一汇总入口**（清单见 `GATES`；含真实基线越界复核 + 宿主接入自检） | pre-commit hook + release-sync gate 自动（S-E62） |
| `scripts/install_gate_hooks.py` | **宿主门禁接入安装器**（`--verify` / `--install` / `--self-test`，幂等 + 漂移检测 + **宿主缺陷修复块**注入与回归检出：zsh PIPESTATUS 兼容 + SCRIPT_RC 退出码透传 + `--all` 环境跳过 batch 语义） | **每次换机 / 新 clone 后首次部署必跑**（S-E70/S-E76/S-E79/S-E80） |
| `scripts/harness.py` | **统一工作入口**（`map` 工作地图 / `verify` 阶段验收+证据 / `feedback` 反馈闭环 / `--self-test`） | 每阶段 VERIFY + 交付前；工作地图见 `docs/WORK_MAP.md` |
| `scripts/version_consistency.py` | **版本号一致性门禁**（当前 **7 个版本位**必须相等：4 固定 version 字段 + 3 处 description 内嵌 `(vX.Y.Z)`，下限 5；缺字段/文件缺失 fail loud） | 每次 bump 版本后 + self_gate 自动（S-E73/S-E78） |
| `scripts/diagnosis_trigger.py` | 诊断触发器 T1/T2/T3 机械判定（preflight 第9项自动调用） | 每次建队前（preflight 内自动） |
| `scripts/evolution_log.py` | 自进化台账唯一写入口（append/backfill/verify/tail/self-test） | 每次批次收口（C5 登记收敛） |

> **代码风格约定（C13/C16 · U2 裁决）**：本仓历史上 `io.open` / 内置 `open`、
> `pathlib` / `os.path` 两种形态并存；**不发起全仓统一重构**——`pathlib` 官方明确
> 「不是 `os.path` 的 drop-in」，改形态会引入路径语义与性能变化，风险 > 整洁度收益。
> 约定：**新增或修改代码时沿用所在文件既有风格**，不为统一而跨文件改形态。
> 文本模式 `open` 一律显式带 `encoding="utf-8"`（PEP 686：当前 Python 3.13 仍依赖 locale；
> 本仓脚本数已全覆盖（当前 25 个，以 `self_gate.py:GATES` / 磁盘为准）。

> **判别力门禁的唯一真源 = `scripts/self_gate.py`**（CYCLE-1 第5轮 · S-E62/S-E66/S-E67/S-E68）。
> 该入口的 `GATES` 清单定义全部脚本自测 + 真实基线越界复核；**具体项数以脚本输出为准，
> 本文件不写死数字**（第6轮实测：第5轮写「14 项」在第6轮新增安装器后即漂移为 15 项）。
> 改动后一律跑：`python3 scripts/self_gate.py`（全量）·
> `python3 scripts/self_gate.py --self-test`（清单完整性 + 双向差集 + **宿主接入自检**）。
> 已由 `~/.workbuddy/git-hooks/pre-commit` 与 `release-sync.sh` 条件式调用，
> 改坏任一真源即阻断提交/推送（实测：short-circuit `c3_should_trigger` → 门禁 1/4 未通过）。
>
> ### ⚠️ 换机 / 新 clone 后的首次部署（S-E70 · 必做）
>
> 宿主文件 `~/.workbuddy/git-hooks/pre-commit` 与 `~/.workbuddy/bin/release-sync.sh`
> **不在本仓库内**，干净 clone 后门禁链会退回 3 gate，`boundary_guard` 与全部
> 判别力自测重新变成幽灵执行点（第6轮实测：clone 内 grep 宿主接入指引零命中）。
> 首次部署必须执行：
>
> ```bash
> python3 scripts/install_gate_hooks.py --verify    # 只读检查，未接入返回 1
> python3 scripts/install_gate_hooks.py --install  # 幂等注入（自动备份 .triz-gate.bak）
> python3 scripts/self_gate.py --self-test         # 须含「✅ 宿主门禁已接入」
> ```
>
> 安装器把宿主接入代码块作为**唯一真源**内置（marker 包裹，可检测手改漂移）；
> `--host-root` 可参数化以适配不同机器；CI 环境可设
> `TRIZ_GATE_SKIP_HOST_CHECK=1` 显式跳过宿主自检（留痕，不得静默）。
>
> **本文件不再手抄用例数**：此前此处逐脚本列出「N 用例/断言」，属第二份真源，
> 实测已漂移（`boundary_guard` 文档写 20、实际 22；`patent_knowledge` 写 17、实际 25 断言）
> —— 且 `diagnosis_trigger` / `verify_triz_data` / `query_triz_matrix` 三个条目
> **根本不接受 `--self-test`**（RC=2），`evolution_log` 用的是子命令 `self-test`。
> 判别力口径请直接查 `self_gate.py:GATES` 或各脚本 `--self-test` 输出，勿在此处维护。
>
> 附：另有 3 个脚本走**非 `--self-test` 形态**——`verify_triz_data.py --strict`
> （已列入 self_gate 清单）、`query_triz_matrix.py --list-params`、
> `diagnosis_trigger.py --json`（两者无判别力自测，属真实数据校验/触发器，非门禁）。

## 四、Git 钩子（双层门禁）

`~/.workbuddy/git-hooks/` 经 `core.hooksPath` 挂载到 6 个自建包：

| 钩子 | 时机 | 内容 |
|---|---|---|
| `pre-commit` | commit 前 | ①`agent_ci_gate --strict` ②`scripts/*.py` 语法 ③装配链冒烟 ④契约门禁（touches 成员产物→`contract_enforce`，P0-S1-1）；失败阻断（`--no-verify` 可绕过） |
| `post-commit` | commit 后 | 领先 origin 时提示 `release-sync.sh`（不阻断） |
| （push级） | `release-sync.sh --confirm` 前 | `run_gates` 三闸：agent_ci_gate / verify_triz_data / preflight；`RELEASE_SYNC_SKIP_GATE=1` 逃生阀（留痕） |

## 五、回归测试（v2.5.0+）

- 用例：`tests/cases/`（workflow-a-01 L2 全链路 / b-01 analyst L1 / c-01 scout L1 / d-01 Phase 5.5 全团队 L2）
- 用法与断言表：`tests/README.md`
- 运行产物落 `outputs/regression-<date>/<case>/`（含 `_VERIFY.md` + `metrics.jsonl` + `regression_report__*.json`）
  > 注：历史基线已资产化归档于 `tests/baselines/`（`l2-full-a01` / `l1-analyst-b01` /
  > `20261014-p0-2` / `_pre-fix-b01`）；`outputs/` 仅用于**新跑**的临时产物，不是基线真源。

## 六、验证清单（5条全过才算系统可加载）

1. `python3 scripts/agent_ci_gate.py --self-test` → schema 自测通过（内置正/负样本）
   > ⚠️ `--self-test` 走**内置 schema 自测**分支（`agent_ci_gate.py:351-353`），`--results-dir` 在该分支**不生效**（仅在非 self-test 扫描真实信封时使用）。要真实扫描基线信封，去掉 `--self-test`：
   > `python3 scripts/agent_ci_gate.py --results-dir tests/baselines/` → 优先扫 `*-results.json`；**该形态实测为 0** → 自动回退扫基线 markdown 信封（S-E22 fallback）
   > （实测：回退扫描 10 个信封，合规率 100%；报告落 `outputs/ci_gate_report.json`）
2. `python3 scripts/verify_triz_data.py --strict` → 全通过
3. `python3 tests/test_vendor_core.py` → V1-V6 全 PASS
4. `git status` → working tree clean
5. `register_expert.py` → 注册成功（validate_expert 若报 settings.json 判据＝5.9.3 缓存版误报，见 §一症状表——以 register 成功为准）

## 七、相关 failure 索引

- ~~failure-005（settings.json 跨会话丢失）~~ → **已结案**：根因是宿主 `ExpertPluginService` 主动删除单键 agent 型文件，见 §二；处置为移除该文件，不再恢复
- failure-006（自评失真→机械计量）、failure-007（权威数据错位）、failure-008（task_id 契约漂移）
- 完整索引：`~/.workbuddy/expert-failures/index.md`
