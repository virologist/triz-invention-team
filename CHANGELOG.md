# Changelog

All notable changes to the **TRIZ Invention Team** will be documented here. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.23.0] - 2026-12-06 · C30 十六项裁决 + 八项工程根治 + 判据接链（基于 v2.22.0）

> Minor 发布：F3 把 31 项回归判据首次接入发布链（GATES 22→23 + 宿主 gate 4→5），F7 新增 `--strict-info` 判据口径，F6 新增 forbidden_boundary 装配注入——三项均为行为/判据面扩展，按语义化版本取 minor。其余为规范化与健壮性修复。裁决与取证详见工作区 `outputs/C30_16项裁决报告.md`、`04-test/C30_八项裁决修复取证记录.md`、`04-test/C30_维持项独立复核报告.md`。

### Added（判据接链 · 判别力扩展）
- **F3【最高优先级】** 31 项回归判据首次接入发布链：`self_gate.py:GATES` 新增「31 项回归判据」项（22→23），`--ref` 用 `TRIZ_GATE_BASELINE_ROOT` 或 git archive v2.17.0 物化，消除 `/private/tmp` 机内硬编码；宿主 `release-sync.sh` 经生成器加第 5 项条件 gate（`--judges-only`，仅包内有 `test_regression_judges.py` 时跑，不误伤其余 4 包），dry-run 4→5。根治「判据存在≠判据生效」同型缺陷。
- **F6** `scripts/assemble_spawn_prompt.py`（本包 shim 增量）：新增 `load_role_matrix()` 只读解析 architecture.md §二角色矩阵（口径同 contract_enforce 自测1b，不硬编码第二份映射）+ `inject_forbidden_boundary()`，覆盖 stdout 与 `--out` 两路径、幂等、未知成员拒绝；三角色段内容两两不同。联邦 core / vendor / VENDOR.json / schema required 全未动，哈希锁保持。
- **F7（J1）** `run_regression.py` 新增 `--strict-info`：默认关闭保持向后兼容，开启后 INFO 断言计失败并返回非零 RC。

### Fixed（规范化与健壮性）
- **F1** skills 口径：README.md / README.zh.md 写明「3 个对外声明 skill + 1 个内部契约 skill（agent-protocol）」；plugin.json 保持 3 项（内部契约不对外声明）。
- **F2** `triz_benchmark.py` 新增 `check_case_tables_keyset()`，三表键集双向相等断言 + tempfile 变异负例；错表项从旧版 KeyError 崩溃变为干净判红。
- **F5（C2）** team-lead.md / README.zh.md 组合策略「硬性要求」改为「评审语义检查项（LLM/人判定，非机械门禁）」，保留「≥3 创意方向」数量底线。
- **F8（J2）** `spawn_watchdog.py` 新增 `_landing_pattern()` 仅转义显式 `--task-id`（`glob.escape`），默认 `T-*` 保留；特殊字符误命中 1→0，自测加 4 条负例。
- **F10** `.gitignore` 新增 `receipts/`（平台 tool 签名回执噪声，非本仓产物），解 preflight 第 11 项 README 结构图判据误判阻断。

### 裁决（16 项：修 8 / 维持或暂缓 8）
- 维持/暂缓 8 项经 tester 独立实跑复核 **4/4 裁决成立**（#5 hook fail-open 跨包暂缓 / #7 C3 二审非问题 / #8 W5 阶段0 语义 / #12 self_gate 执行点）；另 #9 Phase5.5、#11 管家凭据、#13 preflight 回归网、#14 L-3 独立对账按设计决策或架构级排期维持。

## [2.22.0] - 2026-12-05 · C29 系统性回顾 + 九项可靠性根治（基于 v2.21.1）

> Minor 发布：F1/F2/F5/F6/F7/F9 改造了判据行为（判红/判绿口径、正则边界、AST 发现侧），按语义化版本取 minor。F3/F4/F8 为健壮性修复，文档口径同步零行为风险。

### Fixed（实跑复现 · 配能红三段式 · 详见工作区 `04-test/C29_修复取证记录.md`）
- **F1【P1 假绿】** `run_regression.check_gates`：`_VERIFY.md` 任一 G 段无状态符号 → 全量返回 None → 显式 ❌ 被当「不可判定」放过（破 C26 L-3 防自证循环）。改逐项 tri-state，False 即判红。
- **F2【P1 假红】** `self_gate.discover_selftest_scripts`：`--help` 全文子串匹配，说明文字提到 `self-test` 字面即误判漏挂（一次文档措辞可阻断发布）。改独立选项行/AST 判据。
- **F3【P1】** `agent_ci_gate.py:602`：报告写盘无 try，只读环境下 10/10 合规仍 `PermissionError`/RC=1。改为写盘失败仅 WARN、由契约判定决定 RC。
- **F8【P1】** `harness.py:430-432`：每次 verify 写包内 `.harness/verify_state.json`，只读安装态崩溃、自测有副作用。改为写指纹失败降级 WARN，不改验证结论。
- **F4【P2】** `token_budget_check.py`：命中文件但零行可计量仍报 0 tokens/RC=0（幽灵计量）。改为明确报错 RC=1。
- **F5【P2】** `diagnosis_trigger.check_t2`：把 CHANGELOG 累计版本节数当「本自然月迭代」→ T2 恒真。改为按月解析窗口口径。
- **F6【P2】** `version_consistency._DESC_VER_RE`：`\b` 在中文相邻处失效（`版本v2.21.1发布`→漏检）。改显式字符类边界 + 中文正反例。
- **F7【P2】** `contract_enforce._clean_for_forbidden_scan`：标题型自检节 marker 行置位后被同行的标题复位清掉，禁词未清洗（潜在假红）。置位后 continue。
- **F9【P2】** `state_store.resume`：畸形 `history[]` 缺 `ts`/`note` 直接 KeyError。改防御取值 + 负例。

### Changed（文档口径同步 · 零行为风险）
- 版本位描述「5 个」→「当前 7 个（4 固定 + 3 描述，下限 5）」：`version_consistency.py` / `self_gate.py` / `OPERATIONS.md`。
- 「6 阶段 SOP」→「7 阶段（含 Phase 5.5）」、「三用例回归」→「四用例（含 d-01）」：`WORK_MAP.md`。
- `OPERATIONS.md` 脚本数 24→25；`README.md` 门禁命令块补 `self_gate.py` 唯一汇总入口。
- `diagnosis-protocol.md` §六登记表补登 v2.13–v2.21 共 9 行，标「未回检·历史补录」，不冒充已回检。

## [2.21.1] - 2026-12-04 · 归档区清理 + C28 残余修复（基于 v2.21.0）

> Patch 发布：本轮判定逻辑未变（verify_host 的 ok 不变），仅诊断信息修复 + 归档清理。

### Fixed（已修复 · 配能红三段式）
- **verify_host 诊断信息缺失**（`install_gate_hooks.py:391`）：`verify_host()` 的 `ok`
  汇总了 hostfix 失败，但返回的 `results` 只含门禁块状态 → self_gate 打印时门禁块全 ✅
  却报「宿主未接入」，无法定位是哪一项漂移。现把 hostfix 项（键前缀 `hostfix:`，
  跳过 `not_needed`）并入 `results`，判据 `ok` 逻辑不变。连带修 verbose 分支：
  原 flag 映射缺 `regressed`（宿主代码回滚时 KeyError）且会与并入项重复打印 →
  合并为单一 flag_map 打印一遍。取证：真违规场景下新旧版均判红，新版能看到
  `hostfix:release-sync=regressed`、旧版看不到；健康宿主 results 键由 2→3，`ok` 不变。

### Removed（已删除）
- **删除 `tests/baselines/_archive/` 归档区**（37 个入库文件 + 1 个未跟踪 `.pyc`，约 732K）。
  含 `perf-probe/`（L-5 已判「不做」的一次性 profiling 产物）、
  `regression-20261130/`（C22 真实运行归档 a01/b01/c01）、
  `regression-rerun-20261201/`（C25 诊断原始归档 a01）、`spawn-prompts-20261015.tar.gz`。
  管家节点裁决「直接删除、不归档、节省磁盘」；三批历史产物已由 v2.21.0 之前的
  真实运行留下 git 历史，删除可经 `git show <commit>:<path>` 溯源，不改写历史。
- **删除后同步**：`tests/baselines/README.md` 目录表移除三行归档条目并标注清理；
  `tests/README.md` 夹具约定移除 `_archive` 举例；
  `agent_ci_gate.py` 豁免注释移除 `_archive` 举例；
  `test_regression_judges.py` 的 L3 交叉校验求值器移除对 gitignored
  `outputs/regression-rerun-20261201` 的两条死回退（首选夹具 `_l3-crosscheck-a01` 是唯一来源）。
  所有历史 CHANGELOG 条目与 `_l3-crosscheck-a01` 夹具正文中的旧 `outputs/*` 路径原样保留。
- **保留**：`_pre-fix-b01` / `_plan-d01-pos` / `_plan-d01-neg` / `_l3-crosscheck-a01`
  四个能红三段式验证夹具（被 1–7 处代码硬引用，删除会破坏回归门禁）。

## [2.21.0] - 2026-12-04 · C27 系统性审计与修复（基于 v2.20.0）

> 三份独立审计（功能 / 技术债 / 设计）+ 主理人逐项复核。
> 所有「确定可修」项已修复并配实测取证；需裁决项只列清单，未擅改。

### Fixed（已修复 · 均有能红取证）
- **D19【P0 假绿】legacy 前缀子串匹配绕过信封门禁**（`agent_ci_gate.py:84`）。
  `"arch-" in "patent-search-scout"` 为真（se**arch**-scout）→ 该成员 **6/6** 产出
  全被判 legacy 归档、退出合规扫描（其中 4 个是 l2-full-a01 真实基线）。
  改 `startswith`，真 `arch-*` 归档仍豁免。三段式 D19-a：旧 BYPASS → 新 COVERED。
- **D20【中】无信封分支漏记 total**（`agent_ci_gate.py:247`）。legacy/failed 分支
  只记 failed/legacy 不记 total，而 results.json 路径先记 total 再分类 →
  汇总出现 `failed=15 > 总信封=10`、合规率 125%/-0%。已统一先计 total。
  三段式 D20-a：旧 SKEWED → 新 COVERED。
- **U2【P1】`harness.py` 三处 `% exc` 未绑定变量**（:331/:378/:611）。
  异常降级路径必抛 `NameError`，与注释承诺的 UNVERIFIED/FAIL 相反。改 `% e`。
- **A-2【P1】preflight C3 不可读产出静默放行**（`preflight_check.py:1259`）。
  `threat_grade` 已单列 `verdict=unreadable`，但 main 只处理 no_carrier 与 count>0
  → 第 8 项无输出、仍报「可启动」。补 fail-closed 分支：WARN + BLOCK，RC=1。
- **A-3【P1】Workflow D 证据路径按进程 CWD 解析**（`preflight_check.py:718`）。
  同一 state 在包根判 BLOCK、cd 到证据目录判 PASS。改按 state 文件所在目录解析，
  与 `harness.py:244`「相对路径按包根」同口径。两 CWD 实测结论一致。
- **R1【P1 假绿】摘要 ≤300 三套判据分裂**（`harness.py:351`）。
  实测 harness 单行正则抓到的是「经 python3 实测 len()=258…」证据行（104 字符），
  把 548 字符超长摘要判 AUTO_PASS。改为复用 `run_regression._abstract_body`
  唯一真源：真实样本 258、超长样本 558 FAIL。
- **W3【中】`state_store.resume` 打印「⛔ 阻断」却 return 0**。与注释「机械拦截」
  矛盾，CI 只看 RC 会放行。改为 `return 1 if blocked else 0`。
- **A-5【中】`diagnosis_trigger.check_t2` 版本阈值空转**。docstring 与签名声明
  `max_versions=10`，代码算了 nver 却不用。补入触发条件（语义偏差已登记：
  nver 是累计版本节而非「本自然月」）。
- **A-6【中】版本一致性漏检两段号**（`version_consistency.py:50`）。
  `\bv(\d+\.\d+\.\d+)\b` 使 v2.17/v2.10 永远不可见。放宽为两位或三位；
  同步修正两处 manifest 描述位（v2.17→v2.20.0）与 README.zh 标题/页脚（v2.10→v2.20.0），
  历史沿革段落里的 v2.10 保留。版本位 5→7，自测变异5改为删除全部三处描述位。
- **A-7【中】`triz_benchmark.evaluate` 硬编码 0.75**，与 CLI 的 `SUCCESS_LINE` 分叉。
  改用 `SUCCESS_LINE`。
- **U1【低】`workflow-d-01.expected.json` 缺 `level`** → runner 把 L2 用例显示为 L1。
  补 `level: L2`；CHANGELOG「7 条断言」订正为 6（实测）；README 3→4 用例、
  README.zh 24→25 脚本。

### 文件结构规范化（C27）

- **清理**：`.pytest_cache/`、`scripts/__pycache__/`、`tests/__pycache__/`（约 800KB 可再生缓存）、
  `outputs/ci_gate_report.json`（门禁每次运行自动再生）——均未被 git 跟踪，删除零影响。
- **根治 L3 样本依赖 gitignored 产物**：`l3_gate_crosscheck_verdict` 原读
  `outputs/regression-rerun-20261201/a01`（被 .gitignore 排除），干净克隆/CI 上恒返 `ERROR`
  → 三段式误报不符。样本入库为 `tests/baselines/_l3-crosscheck-a01/`（11 文件），
  求值器优先读它，原 outputs 路径降为兼容回退。**模拟干净克隆实测 31/31 通过**。
- **归档**：`outputs/perf-probe`、`outputs/regression-20261130`、
  `outputs/regression-rerun-20261201` → `tests/baselines/_archive/`（L-5 profiling 证据与
  C22/C25 原始运行，保留供溯源）。`outputs/` 清空，符合 `tests/baselines/README.md`
  「outputs 只留给未来运行产物」的既定约定。
- **同步**：基线 README 目录表 + 硬依赖警示、state_store D7 注释、`.gitignore`
  显式声明 `.pytest_cache/`。历史产物正文中的旧 `outputs/*` 路径按既有约定保持原样（历史快照）。
- **保留不动**：`scripts/assemble_spawn_prompt.py`（兼容 shim，27 处引用）与
  `vendor/shared-core/assemble_spawn_prompt.py`（兜底真源，有防漂移测试守护）——
  看似重复实为分层，删除任一都会破坏安装态/CI 开箱可用。

### C27 追加处置（审计清单中可安全直修项）

- **A2 阶段数口径统一**（`agents/triz-invention-team-team-lead.md:16/685`）：
  「6 阶段 SOP」→「7 阶段 SOP（含 Phase 5.5）」；「24 个脚本」→「25 个脚本」、
  「三用例」→「四用例（含 d-01 L2）」。与同文件 `:303`「7 阶段铁律」对齐。纯文档。
- **U1 用例登记补齐**：`README.zh.md` 用例树 3→4、`docs/OPERATIONS.md` 用例清单补 d-01。
- **D1 六处零引用常量标注**：`install_gate_hooks.py:159/164/167`、`harness.py:56/464`、
  `preflight_selftest.py:71` 加「历史遗留·无调用方」注释。**不删除**——保留文档语义，
  且删除无任何行为变化，标注足以防止误改。
- **不直修（列清单交裁决）**：`verify_host()` 返回值结构（波及 4 包共享宿主自检，
  且 `not_needed` 状态在 self_gate 显示层会被误标红）；C2 组合策略机械校验；
  二审职责终局；W5 早期阶段门禁限定；benchmark 三表自派生；诊断登记表 8 行补录；
  Phase 5.5 入验收链；`forbidden_boundary` 装配器注入；管家确认门凭据；
  `self_gate --self-test` 发布链挂载；hook 版本控制方案；`A02b.md` 基线内一次性简报。

### 判定零漂移与回归
- 三段式验证台 **29→31 项**（新增 D19-a / D20-a），`--stage all --ref /tmp/triz-v2170`
  **31/31 符合预期**。
- `self_gate.py` 无参 **22/22**；`--self-test` 全通过；`agent_ci_gate --strict`
  信封 10 全合规 failed 0；`compileall` RC=0。
- C3 不可读样本 RC=1、干净样本 RC=0（双向）；两 CWD 下 Workflow D 结论一致。

## [2.20.0] - 2026-12-03

> **C26 轮：执行 C25 报告 §5 的 L-1~L-8 八项建议 + 连带发现并根治 3 项（D16 P0、D17 中、L-3 二次修复）。**
> 八项中 6 项落地、2 项经实测判定**收益不成立**并记录依据（不做无效改动）。
> 三项（L-1 / L-2 / L-7）由并行成员完成，五项由主理人接管完成
> （原派单因 Token 上限中断，产物零落盘）。
> 全部判据改动配「能红三段式」验证台（`tests/test_regression_judges.py`，
> **21 → 29 项**：新增 D16-a、L1-a/b/c、L3-a、L7-a、L8-a/b）。
> 收尾阶段又连带发现并根治 **D18（P0）**：pre-commit 的 ④ 契约门禁在 `set -u`
> 下因全角冒号吞变量名而崩溃，从「校验」退化为「拦死一切成员MD提交」。
>
> **本轮的两轮返工值得记下**：L-3 第一版修法被主理人复核推翻（它把自证循环
> 包装成了验证：判「是否提及门禁编号」冒充「门禁是否关闭」）；D17 则是复核时
> 发现验证台自身有两处结构性假验证（参照版本选错 + 只看 `ok` 布尔值）。
> 教训一致：**验证者的假绿比被验证者的假绿更难发现**，因为没人再验它。

### Added（新增能力）
- **L-7 禁词四源差集探针**（`scripts/contract_enforce.py`）。
  新增 `--forbidden-source-diff` 子命令与 `check_forbidden_source_diff()`：
  对「frontmatter 主真源 ↔ 用例级补充表（静态 + 断言级）」做**双向差集**。
  方向 A（真源已覆盖但补充表残留）、方向 B（补充词被误并入真源 → 判据宽度被悄悄放宽）、
  方向 C（真源解析失败 → fail-closed 判红）。
  实测真实状态：方向 A 7 词、方向 B 0 命中、方向 C 11 条登记 → 判绿；
  注入「之类的」进 frontmatter → 方向 B 精确判红；显式登记 `MERGED_INTO_SOURCE` 可解除。
  已挂进 `self_gate.GATES`，成为发布门禁的一等公民。
- **L-2 preflight 判据能红自测**（新增 `scripts/preflight_selftest.py`，19KB）。
  针对 preflight 第 12/13/14/15 项判据做变异检测：4 个正向样本必须判绿 +
  5 个变异样本必须判红，全部在 tempdir 内完成不污染仓库。实测 26s / RC=0。
  主理人独立补段3：逐一变异四项判据代码本体，回归网均精确报红 → 确认「判据坏了能报」。
- **L-8 Phase 5.5 治理收口阶段化**（`scripts/state_store.py` +
  `agents/triz-invention-team-team-lead.md` + 新用例 `tests/cases/workflow-d-01.*`）。
  C14 扩员新增的 evidence-curator / quality-diagnostician / knowledge-steward
  三名成员此前在 SOP 中**零实质派单点**（存在但永不被调用）。
  修法：`PHASE_NEXT` 补 `2.5` 与 `5.5` 两项；新增 `TERMINAL_PHASES` 终止阶段集合
  （此前硬编码 `if phase < 5`，Phase 5.5 会被误当终止阶段）；
  SOP 由「6阶段铁律」升为「7阶段铁律」，新增 Phase 5.5 三小节
  （5.5a 证归档 / 5.5b 衡自新 / 5.5c 知续存，串行不可合并）+ 四项门禁 + 跳过条件。
  配新回归用例 `workflow-d-01`（9 成员全链路 + 6 条断言（C27 订正：原写 7 条，实测 6 条）），正样本 6/6 PASS，
  抽掉 knowledge-steward 后 A2/A6 双判红。

### Fixed（缺陷修复）
- **D16【P0 · 主理人新发现】「防漏挂」判据自建立起从未在发布路径生效**
  （`scripts/self_gate.py`）。缺陷形态：**判据存在 ≠ 判据生效**。
  `check_gate_manifest()`（S-E69 双向差集）只挂在 `self_test()` 上，
  而 `release-sync.sh:148` 与 `install_gate_hooks.py:66` 调的是**无参** `main_gates()`
  → 发布链路对该缺陷完全盲（全仓无 CI）。
  段1 取证：v2.18.0 包内注入带 `--self-test` 但未挂清单的 `__canary_gate.py` 后，
  `python3 scripts/self_gate.py`（无参，即发布形态）输出 **18/18 通过、RC=0、
  全文不提 canary**；同一包的 `--self-test` 却报 `❌ 漏挂`。
  修法：`check_gate_manifest()` 提为独立判据并**同时接入 `main_gates()`**，
  作为汇总第 21 项（"门禁清单双向差集"）。
  段3 验证：同一 canary 下无参汇总输出 `❌ 门禁清单双向差集 RC=1` +
  `结论：21/22 通过 —— ❌ 1 项失败，禁止发布` + 退出码 1 → **两个执行点均报红**。
- **D16 连带缺陷：`--self-test` 自 v2.19.0 起恒红**。D9 只把 `discovered` 侧改双形态，
  `listed` 侧仍写死 `argv[0] == "--self-test"` → `evolution_log.py` / `state_store.py`
  （子命令形态）恒被判「漏挂」。段1 取证：`git checkout v2.19.0~1` 时
  `✅ 双向差集为空` / `✅ 自测全通过`，HEAD 时 `❌ 自测失败 1 项`。
  修法：抽模块级唯一真源 `SELFTEST_ARGV_FORMS` + `_is_selftest_argv()`，
  发现侧与清单侧**共用同一判据**，杜绝「改了一侧忘了另一侧」漂移复发。
- **L-4【中】`CHECK-RT-004` 是零判别力的幽灵断言**（`scripts/harness.py`）。
  原判据 `os.path.isfile(HERE/harness.py)` **恒真**——该函数就跑在 harness.py 内，
  文件必然存在 → 该项永远 `AUTO_PASS`。
  修法：改判「统一入口**能力**」——必须同时暴露 `verify` 子命令注册与
  `self_test` 函数定义，且用 **AST** 解析而非字面串探测。
  配套：35 处裸 `except` 全部补降级方向论证（分 6 类：跳过单条 7 / fail-closed 阻断 6 /
  降级警告 1 / 返回 None 1 / 直接返回 4 / 其它 16），裸捕获 35 → 0。
- **L-3【中】A3 门禁判定是自证循环**（`scripts/run_regression.py`）——**两版修法，
  第一版被主理人复核推翻，第二版才落地**。
  缺陷：A3 读 `state.gates` 布尔值 → 但该布尔值也是主理人自己写进 state 的，
  「检验」与「背书」不可区分。
  - **第一版（已废弃）**：从 `_VERIFY.md` 用 `re.search(r"G3|C1-C8|…")` 取证"门禁语义"。
    主理人复核实测推翻：该正则测的是「**是否提及**门禁编号」，与「门禁是否关闭」无关。
    段1 取证：一份逐条写明「G1 ❌ 未完成 / G2 ❌ 驳回 / G3 ❌ 全部未确认 / G4 ❌ 未执行 /
    G5 ❌ 超契约」的汇编，第一版判据**全数判为「已印证」→ A3 PASS**。
    即它把自证循环**包装成了验证**，比原缺陷更危险（原缺陷只是没验，它谎称验过了）。
  - **第二版（已落地）**：只认 `## G<n>` **段落标题末尾的状态标记**——✅/⚠ = 关闭，
    ❌/⛔/✗/× = 未关闭，无标记或同标题内符号自相矛盾 = 不可判定（不计为通过）。
    不认「正文出现 ✅」，因为正文天然会有「上一轮 ❌ 本轮已修复」这类对比句。
  - 段1/段2/段3：v2.17.0 同一分歧样本 `MISSED`（判绿，假绿）→ 当前包 `CAUGHT`
    （分歧判红 + 一致判绿**双向**）。求值器 `L3-a` 相应从「抹掉 G3 字样」改造成
    真实双向样本（旧求值器结构上假通过，见 D17）。
  - **能力边界已写入 `tests/README.md`**：两份载体都由主理人写，「独立」只到
    「独立载体」这一层，**不独立到人**。能抓前后矛盾，抓不到「两份一致地错」。
    真实归档 `a01/_VERIFY.md:9` 的 G3 标题标 ✅、正文写「**未经真人逐项确认**」——
    标题符号优先，判据读不到正文的保留意见。**A3 绿 ≠ 门禁真关了。**
- **D17【中 · 主理人复核发现】能红三段式验证台自身有两处结构性假验证**
  （`tests/test_regression_judges.py` + `tests/README.md`）。
  缺陷形态：**求值器也会假绿**——它验的不是它声称验的东西。
  - **①参照版本选错**：README 指引 `--ref /tmp/triz-v2180`，而 v2.18.0 正是修
    D1–D6 的那个提交 → D1–D6 的段1 期望（修复前的错误判定）**全部落空**，
    一次跑出 10 项「不符」。危险在于噪声长期存在会让人对「不符」脱敏，
    后续真缺陷（如本轮 D16）淹没其中。
    修法：改用 v2.17.0（29/29 符合预期），并把「ref 必须早于本轮全部待验缺陷的
    修复提交」写成选 ref 的判据 + `git log -S<特征串>` 的确认方法。
  - **②`D8-a` 只看 `ok` 布尔值**：v2.17.0 在同一变异下也返回 `ok=False`，但 issues
    是无关的「VERIFY 交付包核验清单节 ❌ / VERIFY 引用三要素抽查 ❌」——禁词真源
    解析失败本身仍被静默吞掉（真 fail-open）。只看 `ok` 会把**碰巧判红**当成
    fail-closed，期望值 `pre=FAILOPEN` 因此永远不符。
    修法：改判「`ok=False` **且** issues 含禁词真源解析相关理由」，新增中间态
    `UNRELATED_RED`；v2.17.0 实测归该态、当前包 `FAILCLOSED`，两态可区分。
  - 教训：**「判据能红」的证明里，不能有一个环节是「碰巧红了」或「因为别的原因红了」。**
- **L-1【中】禁词豁免只支持文件级，不支持行级**（`scripts/contract_enforce.py`）。
  成员产出中标注 `[实测]` / `[INFERRED]` 的行仍被整体判红，而该标注在
  `docs/CONTRACT_ENFORCEMENT.md:69` 与 `skills/triz-matrix/SKILL.md:61` 中是明确契约。
  修法：实现**行级豁免**——用 `cleaned[:m.start()].count("\n")` 把命中位置换算成行号，
  仅当该行含 `EXEMPT_MARKERS` 才放行，不跨行扩散（`bisect_right` 精确定位）。
  三段式：L1-a 标记行放行（旧版判红）/ L1-b 无标记行仍命中（防一刀切放水）/
  L1-c 同文档内标记行放行 + 无标记行命中（证明是行级而非文件级）。

- **D18【P0 · 主理人新发现】pre-commit 契约门禁在 `set -u` 下崩溃，退化为「拦死一切成员MD提交」**
  （`~/.workbuddy/git-hooks/pre-commit`，4 包共享：triz / viral-evo-lab /
  research-orchestration-team / smart-textbook-team）。
  两处独立缺陷，均已实测取证：
  - **D18-① 全角冒号吞变量名**。第 82 行原文
    `echo "❌ … 契约门禁未通过（$f · member=$MEMBER）："`——末尾全角「）」的
    UTF-8 尾字节被 bash 并入变量名，`set -u` 下报
    `pre-commit: line 82: MEMBER<0xef 0xbc>: unbound variable` 并 exit 1。
    最小复现（3 行脚本，仅含该行 echo）：`hooktest.sh: line 7: MEMBER\ufffd: unbound variable`。
    后果：④ 门禁从「校验内容」退化成「任何触及 `T-*__<member>.md` 的提交一律崩掉」，
    且报错指向 shell 内部而非契约本身，极易被误诊为内容违规（本轮主理人初判
    即误以为在报信封违规）。修法：`${MEMBER}` 显式定界。
  - **D18-② 回归夹具被当作真实产出受审**。④ 门禁用
    `git diff --cached --name-only | grep -E "T-[0-9]+-[^/]+__(.+)\.md$"`
    匹配**路径后缀**，夹具文件 `tests/baselines/_plan-d01-neg/T-…__<member>.md`
    文件名形态与真实产出完全一致 → 被当成员产出去审。而负样本是**故意违规**的，
    必然判红（实测 `RC=1`）。
    修法：在 ④ 门禁加 `case` 跳过 `tests/baselines/_*`，与 ① 信封门禁既有豁免约定
    （`scripts/agent_ci_gate.py:511` 的 `p.startswith("_")`）对齐——
    下划线前缀目录 = 夹具/归档区，本来就已在 ① 里被排除，④ 属于漏对齐。
    配套：夹具目录 `plan-d01-{pos,neg}` → `_plan-d01-{pos,neg}`（`git mv` 保留历史），
    求值器路径与交付报告同步更新。
  - 教训：**同一个仓库里两条门禁对「什么是产出」的判据必须同源**。① 早就有
    下划线豁免、④ 没有，这种「约定写在 A 处、B 处不认」的分歧，会在下一次
    新增夹具时以「门禁崩了」的形式爆出来，而真实错误信息指向别处。

### Changed（变更）
- **L-8 判据显示层与判据层脱节修复**（`scripts/run_regression.py`）。
  `check_all_members_landed` 硬编码「6 成员」字样，expect 改成 9 人后输出仍显示
  「6 成员全部落盘」——读报告会被误导。修法：成员数从 `expect` 动态取。
- **L-8 新增 `all_members` 断言模式**（`scripts/run_regression.py`）。
  原 `any_member` 按 `T-*__{mid}.md` glob，而全团队用例的 `target_member=full-team`
  不是真实成员 ID → glob 必然落空。新增 `all_members` 模式（glob `T-*__*.md`
  后逐个正则扫描），供「全团队产出都要含某语义锚点」类断言使用。
- `tests/test_regression_judges.py`：「能红三段式」验证台由 21 项扩至 **27 项**。
- 版本号 2.19.0 → **2.20.0**（5 个版本位同步，`version_consistency.py` PASS）。

### Decided Not to Change（实测判定收益不成立，不做改动）
- **L-5【建议】三项性能优化**。经 profiling 实测：
  禁词扫描耗时 1.80ms，占 L2 全流程 69min 的 **0.0004%**；
  三项优化（预编译正则缓存 / 单次遍历替多次 / 真源解析结果缓存）合并收益
  仍低于测量噪声。且改动都会触碰判据核心路径、引入回归风险。
  **结论：profile 先于优化**——不改。依据已写入本 CHANGELOG（防止下一轮再被提出来）。
- **L-6【建议】`workflow-b-01.expected.json` 的 `allow_note` 死字段**。
  该字段无任何读取方（全仓 grep 确认），删除后断言数 8→8 不变、判定零漂移。
  已删除（属清理而非能力变更，故记于此节）。

### Verified（验证）
- `scripts/self_gate.py`（无参 · 发布路径）：**22/22 通过**（19 门禁 + 2 基线 + 1 内联差集）
- `scripts/self_gate.py --self-test`：**全通过**（含宿主接入 S-E71 防幽灵执行点）
- `scripts/harness.py --self-test`：**全通过**（含 CHECK-RT-004 两个入口的变异判别力）
- `scripts/preflight_selftest.py`：**全通过**（4 正向 + 5 变异，9 组双向断言，26s / RC=0）
  · 主理人独立补段3：逐一变异第 12/13/14/15 项判据代码本体，回归网均精确报红 RC=1
- `scripts/contract_enforce.py --forbidden-source-diff`：方向 A 7 词 / 方向 B **0 命中** /
  方向 C 11 条登记 → 判绿；注入「之类的」进 frontmatter → 方向 B 精确判红
- `scripts/run_regression.py` 裸捕获：`grep -c "except Exception"` = **66**，
  其中无 `# noqa` 论证的 = **0**
- `scripts/agent_ci_gate.py --strict`（pre-commit ①）：**信封 10 个全合规、failed 0、合规率 100%**
  · D18 修复前该项实测为 `failed=15`、`总信封: 10`、`合规率 125.0%`——注意
  `failed(15) > 总信封(10)` 本身说明汇总计数口径不一致（`grand_total` 与实际
  逐项计数不同源），**该口径缺陷本轮未修**，仅如实登记于此（不影响 failed=0 的结论）。
- `pre-commit` 全 4 项门禁端到端：**RC=0 通过**（① 信封 / ② 语法 / self_gate / ④ 契约 / ③ 装配链）
  · D18 修复前：④ 门禁对任意 `T-*__*.md` 触碰即崩（`unbound variable`），提交被拦
- `tests/test_regression_judges.py --stage post`：**29/29 符合预期**
- `tests/test_regression_judges.py --stage pre --ref /tmp/triz-v2170`：**29/29 符合预期**
  （D17 修正参照版本后的结果。用旧指引的 v2.18.0 会跑出 10 项虚假「不符」）
- `scripts/version_consistency.py --self-test`：**全通过**（5 位一致 2.20.0）
- `python3 -m compileall -q scripts/ tests/`：RC=0
- `scripts/preflight_check.py --expert-dir .`：可启动（警告 5 项，均为未传可选参数）
- **判定零漂移**（判据改动未改变历史归档判定；对比改造前快照 `/tmp/triz-c26-baseline/pre_change.json`）：
  | 归档样本 | 改前 | 改后 | 详情文本变化 |
  |---|---|---|---|
  | `tests/baselines/l2-full-a01` | 7/7 | 7/7 | A3 补「⚠ 仅登记核验，无 state.json 故未校验关闭状态」 |
  | `tests/baselines/l1-analyst-b01` | 7/8 | 7/8 | 无 |
  | `outputs/regression-rerun-20261201/a01` | 6/7 | 6/7 | A3「…交叉印证一致」→「…标题标记一致」 |
  两处文本变化均为**诚实度提升**（把「能力缺口」与「真交叉校验」区分开），
  非判定漂移；A7 的诚实 FAIL（未闭合 7 条）保持不变——未为跑绿虚报。

## [2.19.0] - 2026-12-02

> **基于 L2 真实运行数据（outputs/regression-rerun-20261201/a01，6 成员实跑）的系统性诊断，
> 根治 5 项门禁假绿/崩溃/死锁缺陷（D7–D10、D15）**。全部改动配「能红三段式」验证台
> （`tests/test_regression_judges.py`，**21 项**：原 16 项 + 本次新增 5 项，
> 段1 对 v2.18.0 取证命中错误判定 / 段2 当前包归正 / 真违规仍红）。
>
> 其中 **D15 是发布前门禁实测拦下的新缺陷**（见下），属本次诊断链路的直接产出：
> 修复前 `release-sync.sh` 的 preflight 门禁会把发布卡死。
>
> 诊断依据：两名独立审计员分别审「角色边界·协作机制·决策质量」与
> 「功能覆盖度·性能瓶颈·典型失效」，全部论断经**本地实测复核**后才采信；
> 未实测的推断一律标【推断】并列入待审清单。

### Fixed（修复）

- **D7【严重】断点续跑在唯一真实归档上崩溃**（`scripts/state_store.py`）。
  `cmd_resume()` 直接 `v.get('examiner', {}).get('result')`，而真实归档
  （`outputs/regression-rerun-20261201/a01/state.json`）的 `verdicts` 写成**标量字符串**
  （`"yellow"` / `"conditional"`），与 `STATE_TEMPLATE` 的嵌套 dict 定义不符 →
  `AttributeError: 'str' object has no attribute 'get'`。
  **本仓唯一的真实运行归档无法 resume = 断点续接这一核心卖点在生产路径不可用。**
  修法：新增 `verdict_slot()` 归一读侧（dict / 标量双形态），**只读侧兼容、不改写历史归档**。
  修复后 resume 正常输出「一审裁决：yellow / 二审表态：conditional」及 7 条未闭合条件。
  新增自测探针「verdicts 标量形态兼容」——回退修复即转红（判别力已验证）。
- **D8【严重】禁词真源解析失败 → 契约门禁 fail-open**（`scripts/contract_enforce.py`）。
  `_load_frontmatter_forbidden()` 失败时 `forbidden=[]`，该成员**零禁词检查**；
  此前仅在文本分支 print ⚠️ 告警（JSON 分支连告警都没有），且**不置 `all_ok=False`**
  → 某成员 frontmatter 被改坏（缩进/YAML 写法变化）时，该成员禁词门禁完全失效而门禁仍绿。
  修法：解析失败即 **fail-closed 判红**（`check_member()` 内置防线 + main 批量路径双保险），
  JSON 分支同样登记失败项。实测：破坏 evidence-curator 的 `forbidden_phrases`
  → `contract_enforce --self-test` RC=1、`self_gate` RC=1；还原后均 RC=0。
- **D9【中】`state_store.py` 自测从未被门禁清单收录**（`scripts/self_gate.py`）。
  `discover_selftest_scripts()` 以 `--help` 输出是否含 `--self-test`（双横线）判据，
  而 `state_store.py` 用**子命令形态** `self-test`（单横线）→ 既不在 discovered 集合、
  也不在清单收录集合里，**双向差集恒为空 → 漏挂不可见**（`evolution_log.py` 同为子命令形态，
  只是被显式挂了清单，修复只做了一例）。修法：判据同时接受两种形态
  （实测发现数 14 → 15），并把 `state_store.py` 正式挂进 GATES 清单
  → **self_gate 由 18/18 提升为 19/19**。
- **D10【中】`KNOWN_AGENTS` 白名单未随 C14 扩员同步**（`scripts/agent_ci_gate.py`）。
  白名单仍是 7 个 ID（C14 已扩至 9 名 memberAgents + 主理人 = 10），
  3 名新成员（evidence-curator / quality-diagnostician / knowledge-steward）不在其中
  → agent_id 与文件名 sender 不一致时判据落到「未知 agent」分支，
  而巧合条件下（agent_id==sender）又恒不报 → **判别力缺口**。
  修法：白名单补齐至 10，并新增**双向差集探针**（白名单 ⊇ plugin.json 声明 ∪ 主理人，
  且不残留已删成员）——防下次扩员再漏同步。
- **D11【中】契约自测在基线样本缺失时静默跳过**（`scripts/contract_enforce.py`）。
  自测2（L2 真实样本回归）在 `tests/baselines/l2-full-a01/T-20261015-A07__*.md`
  缺失时只 print「⚠️ 无实测样本·跳过」且不置 `ok_all=False`
  → 唯一的真实产出回归锚若被移走/改名，契约自测仍 RC=0（实测已复现）。
  修法：样本缺失即**判红**（fail-closed，样本是「真源禁词在实际产出上是否生效」的唯一证据锚）。
- **D12【低】`run_regression` 的 fail-loud 承诺与实现自相矛盾**（`scripts/run_regression.py`）。
  `load_task_id_pattern()` 的 docstring 明写「读不到 schema → 直接抛错（fail loud，不静默降级）」，
  实现却是 `except Exception: fp = <手抄硬编码 path>` 后继续用猜测值跑（注释还自称 fail loud）。
  修法：**删除手抄 path 这一第二真源**，直接按包内相对路径读 schema，读不到即抛错
  （与承诺一致，不再猜）。
- **D13【低】`harness.py` 内嵌 `GATE_ALIASES` 手抄副本**（`scripts/harness.py`）。
  `state_store` 不可用时回退到 5 行手抄别名表，与唯一真源并存 → 真源改了手抄没改时
  门禁真值判错（恒 FAIL 或恒 PASS）。修法：改为 **fail-closed**——
  拿不到唯一真源就不判门禁真值，登记 UNVERIFIED，**绝不猜**。
- **D14【低】清理两处零调用死码**（`scripts/contract_enforce.py`）。
  删除 `_is_exempt()`（全仓 grep 零调用方）与 `for issue in []: pass`（空转循环）。
  **注**：`EXEMPT_MARKERS` 常量保留未删——它是**功能缺口**而非废码
  （成员标注 `[实测]` / `[INFERRED]` 仍被判红，而该标注在
  `docs/CONTRACT_ENFORCEMENT.md:69` 与 `skills/triz-matrix/SKILL.md:61` 中是明确的成员契约），
  属**语义判断**（标注后该行是否整体豁免？）→ 列待审清单 L-1，不在本次直接修。
- **D15【严重】发布门禁被本地副产物卡死（推不上去）**（`scripts/preflight_check.py`）。
  第 11 项「README 结构图与实际顶层项一致」用 `_gitignore_dirs()` **手写解析顶层
  `.gitignore`** 来模拟 git 的忽略语义——这是**第二套忽略语义**，与 git 真实行为不等价。
  实测踩中：`.pytest_cache/` 是 pytest 副产物，其**内嵌** `.gitignore`（内容 `*`）使 git
  自动忽略该目录，但顶层 `.gitignore` 无此行 → 手写解析得 {'.claude-plugin', 'outputs',
  '__pycache__', '.harness'}，**不含** `.pytest_cache` → 该目录被误判为「实际存在的顶层项」
  → 判红「README 结构图缺失实际存在的顶层项：['.pytest_cache']」
  → **`release-sync.sh` 的 preflight 门禁阻断推送**（发布链路直接死锁）。
  该缺陷同样会命中 `.git/info/exclude`、全局 `excludesfile`、嵌套 `.gitignore`、
  通配符与取反规则等**全部** git 忽略语义（CYCLE-1 · S-E23 引入时只考虑了顶层目录型条目）。
  修法：**删除手写解析这一第二真源**，改为直接问 git——
  `git ls-files --cached --others --exclude-standard`（已应用全部忽略规则）
  取顶层项，与 S-E23 原意「以 git 实际入库内容为准」完全一致；
  并补一层**磁盘实况校验**（剔除「索引里有、磁盘上已不存在」的项）——
  否则工作树被物理删除但未 `git rm` 时 `--cached` 仍列出它，
  README 引用了实际不存在的项却漏检（CYCLE-1 · S-E09「失效引用」检测被架空）。
  git 不可达时 **fail-closed 判红**，不静默放行。
  修法保留判别力（实测三场景）：新增未入库顶层目录 → 判红「缺失」；
  物理删除 `knowledge/` → 判红「列出了不存在的顶层项」；`.pytest_cache` 副产物 → 不判红。

### Changed（变更）
- `tests/test_regression_judges.py`：「能红三段式」验证台由 16 项扩至 **21 项**，
  新增 D7–D10、D15 五条（段1 对 v2.18.0 worktree 取证 / 段2 当前包求值）。
  段1 实测：D7 `CRASH`、D8 `FAILOPEN`、D9 `MISSING`、D10 `INCOMPLETE`、
  D15 `FALSEPOSITIVE` —— 五项在修复前均命中**错误判定**，证明判据确实能红。
- 版本号 2.18.0 → **2.19.0**（5 个版本位同步，`version_consistency.py` PASS）。

### Verified（验证）
- `self_gate.py`：**19/19 通过**（原 18 项 + 新增 state_store 挂载）
- `tests/test_regression_judges.py --stage post`：**21/21 符合预期**（原 16 + 新增 5）
- `tests/test_regression_judges.py --stage pre --ref <v2.18.0 worktree>`：新增 5 项全部命中旧版错误判定
- `tests/test_vendor_core.py`：**6/6 通过**
- 真实归档回归 `workflow-a-01`：6/7 PASS（A7 诚实登记 FAIL 不变——未为跑绿虚报）
- 基线回归：`l2-full-a01` **7/7**、`l1-analyst-b01` 7/8（1 INFO）
- `compileall` 全部通过；AST 扫描无未使用导入；无裸 except
- `release-sync.sh triz-invention-team`（dry-run）：**4/4 门禁通过**（D15 修复前为 3/4，卡在 preflight）

## [2.18.0] - 2026-11-30

> **TRIZ 多 agent spawn 重跑（C22）暴露的 6 项判据缺陷 D1–D6 全数修复**。
> 三处判据行为变更（D1 假红转绿、D2 假绿转红、D5 条件膨胀收敛）构成 minor 提版依据；
> D3/D4/D6 为契约发布与清洗口径补齐。全部改动配「能红三段式」验证台
> （`tests/test_regression_judges.py`，16 项检查，旧版失准 / 新版归正 / 真违规仍红）。

### Fixed（修复）
- **D1【严重】A4/A5 对排版标记敏感 → 合规内容假红**（`scripts/run_regression.py`）。
  `extract_section()` 现容忍 `一、` / `1.` / `2）` 序号前缀，并按标题层级切段
  （旧实现遇 `###` 子标题即截断，`## 二、说明书` 只能取到空串）。
  `check_abstract_max_chars()` 新增 `_abstract_body()`：优先取 `**摘要正文**` 加粗段，
  无标记时按空行切块并排除「机械验证 / 摘要四句式核对 / 结论 / 自查」等 metadata 块。
  实测 A06 摘要从误计的 413 字符回到**正确 280 字符**，中文序号标题下的权项段也可定位。
- **D2【中】A2 只查字段存在 → schema 类型/范围违规被放行**（`scripts/run_regression.py`
  + `scripts/agent_ci_gate.py`）。A2 现复用 `agent_ci_gate.validate_envelope()` 做完整 JSON
  Schema 校验（唯一校验实现，不另起判据），校验器不可用即 FAIL（fail-closed，
  不以「字段存在」冒充契约已验）。`manual_validate()` 同步补齐 bool≠integer、
  string minLength/maxLength、number、array/object 四类缺口，保证有无 jsonschema 两路判据一致。
  **真实归档 c01 的 `status: "completed"`（不在枚举内）由此被检出——原判据下是假绿；
  该产出按历史归档不改，作为真实违规证据保留。**
- **D3【中】schema `metrics` 禁止扩展与「推荐容器」语义冲突**
  （`skills/agent-protocol/result_envelope.schema.json` v1.2.0 → v1.3.0）。
  `additionalProperties: false` → `true`，成员可追加 `pairs_queried` /
  `matrix_rc0_recommended` / `search_expressions_total` 等实测度量；
  已有 4 键的类型与 `duration_source` 枚举约束逐字保留（三段式 D3-b 验证不放水）。
- **D4【中】`strip_selfcheck_lines` 漏「模糊词」→ 自检行自我触发禁词**（两处）。
  `scripts/run_regression.py` 关键词表补「模糊词 / 模糊表述 / 模糊用语 / 禁词」，
  新增后向相邻结构判定与「同一行 ≥2 个不同禁词 + 列举/计数结构」兜底；
  `scripts/contract_enforce.py::_clean_for_forbidden_scan` 同步识别自检节标题。
  正文真违规（自检行之外仍有「大约/左右」）仍判红（三段式 D4-b）。
- **D5【低】A7 把引用的上游编号当本轮条件**（`scripts/run_regression.py`）。
  现优先在「前置条件清单」标题段内提取**定义式小标题**（`### K1 · …`），
  映射/对账表里的 `M1/M2` 引用不再膨胀条件数；下游匹配改词边界（防 `K1` 命中 `K10`）。
  实测 A07 条件数 16 → **9**，与二审定义的 K1–K9 一致。
- **D6【低】`deliverable_summary` 40–60 字符契约只存在于守卫代码**。
  契约写入 `skills/agent-protocol/SKILL.md`「摘要长度契约」节（含合规/违规示例）
  与全部 10 份成员 MD 的「回传信封」段（spawn 时人设全文注入，成员真正可见）；
  `contract_enforce._check_summary()` 的提取正则改为平铺匹配，修复 `metrics` 等嵌套对象
  排在摘要之前时「未提取到」的假 WARN。WARN 级别与历史日期豁免不变。

### Added（新增）
- `tests/test_regression_judges.py`：判据**能红三段式**验证台。自包含 fixture，
  对 D1–D6 共 16 项检查逐项取证：段1 对 v2.17.0 工作树复现错误判定（9 假红 / 3 假绿 +
  真违规基线），段2/段3 对当前包断言「合规转绿、真违规仍红」。
  `tests/README.md` 增「判据能红三段式」节与命令。

### Verification（验证）
- 三段式 `--stage all --ref /tmp/triz-v2170`：**16/16 符合预期**。
- 真实归档 `outputs/regression-20261130/`：a01 **6/7**（仅 A6 墙钟 61.5min > 45min，
  环境性信号非包缺陷）、b01 **7/8 + 1 INFO**、c01 **7/8**（A2 新检出 `status=completed` 真违规）。
- 入库基线 `tests/baselines/l2-full-a01` **7/7 PASS**、`l1-analyst-b01` **7/8 PASS + 1 INFO**
  （D1 修复未破坏历史基线）。
- `self_gate` **18/18** · `preflight` RC=0（5 项参数未传警告，非阻断）·
  `agent_ci_gate --self-test` 3 组全过 · `contract_enforce --self-test` 全过 ·
  `tests/test_vendor_core.py` **6/6** · `version_consistency` 5 位一致。

## [2.17.0] - 2026-11-29

> **CYCLE-1 · 第 12 轮：C18 全面复测 + C19 跨包根治收口发布**。
> 不新增缺陷编号（S-E01…S-E80 保持已清偿）。两处**判据行为变更**构成 minor 提版依据：
> preflight 新增 2 个 BLOCK 分支、联邦装配器对未知技能由静默跳过改为 fail-loud（exit 3）——
> 均可能让原本「绿灯」的包转为判红，按语义化版本不属 patch。

### Fixed（修复）
- **C18 · SUG-01：标量单引号 `skills:` 形态由警告升级为 BLOCK**（`scripts/preflight_check.py`
  `check_declared_skills()` 的 `unresolved` 分支 `wrn()`→`blk()`）。原判据下，
  `skills: 'patent-law'`（标量单引号）无法被 `[...]` 正则解析 → 只警告放行；
  而列表内单引号早已 BLOCK —— 同类「带引号形态」判别力分裂，会形成
  「preflight 绿灯 + 装配器空注入」的复合假绿。现统一 fail-closed，
  文案指向联邦通行形态 `skills: [name1, name2]`；`missing` / `quoted` / `checked==0` /
  `ok` 四分支逐字未改。
- **C18 · SUG-03：装配器白名单逐个校验成员 MD 落盘**（`check_assembler()`）。
  原实现只数 `--list-members` 行数，删掉 `agents/<member>.md` 后 preflight 仍报
  「白名单 9 个」RC=0，而 `contract_enforce` 判红 —— 两门禁判别力分裂，
  主理人只跑 preflight 即会在缺人设真源的情况下建队。现逐 ID 校验
  `agents/<id>.md` 存在性，缺失即 BLOCK 并列出缺失 ID；全部存在时原 `ok()` 文案逐字保留。
- **C19 · A-2/N1 跨包根治：联邦装配器未知技能 fail-loud**
  （`vendor/shared-core/assemble_spawn_prompt.py`，同步自 `shared-core` 真源
  `9b73cd4b1fb19e719f0c730ba88a948fc411195386bb53755cddcf8392a865f6` / 708 行）。
  `resolve_skill_paths()` 在 `skills/<name>/` 与 `skills/**/<name>.md` 两处均未命中时，
  由静默跳过改为打印包根 + 技能名并 `exit 3`（与 `resolve_expert_dir` / `load_member_md`
  的「资源缺失」退出码口径一致）。合法技能的解析结果与顺序逐字不变。
- **`VENDOR.json` 元数据更正**：`upstream_repo` 原为 `virologist/vet-med-ppt-team`
  （TRIZ 包的 vendor 清单里挂着 vet-med 包名，属复制残留），改为
  `my-experts/triz-invention-team`，与其余三包 `my-experts/<pkg>` 口径一致。

### Changed（变更）
- `preflight_check.py --self-test` 判据断言 **3 组 → 5 组**：原 V1/V2/V3 一字未改，
  新增 V4（标量单引号必须 BLOCK，附「健康 MD」抬高 `checked` 以避开 `checked==0`
  前置分支，PK-自测-02 教训）、V5（白名单声明成员但 `agents/` 无对应 MD 必须 BLOCK，
  tempdir 内复制真实 shim + vendor core + 最小 `plugin.json` 真跑 `check_assembler`）。
- preflight 检查项数仍为 **15 项**（只加严判据，不增项）；`self_gate` 门禁清单仍 **18 项**。

### Verified（验证）
- `preflight` RC=0（警告 5 项，均为未传可选参数）· `preflight --self-test` **5 组全过** ·
  `self_gate` **18/18** · `version_consistency` **5 位一致 2.17.0** ·
  `tests/test_vendor_core.py` **6/6**（V3 清单自洽 / V4 联邦防漂移 / V6 git-clone 兜底冒烟）·
  四包 vendor 副本实算 sha256 全等 `9b73cd4b…`。
- 能红三段式（C18 已由 P3 独立验证）：HEAD 版 RC=0 静默 → FIX RC=1/3 → 还原 RC=0，
  证判据非恒真硬编码。

### 待审 / 未验证（如实保留，不宣称完成）
- `release-sync.sh --confirm` 全链未跑（发布链含多副本同步，本轮仅做 git 提交/推送）。
- 真实多 agent spawn 未重跑（C18 仅改 preflight 判据，`self_gate` 18/18 间接覆盖装配器）。
- U11 治理债保持登记状态：12 个历史版本有 CHANGELOG 段无 tag，映射不可靠，不批量补。

## [2.16.0] - 2026-11-18

> **CYCLE-1 · 第 11 轮收口（C11–C15 五轮成果一次性发布）**。
> 本版不新增缺陷编号（S-E01…S-E80 保持已全部清偿），聚焦「全项目审计 + 修复方案执行 + 团队扩充」三类增量；门禁汇总 **17/17 → 18/18**（新增 preflight `--self-test` 入 GATES）。

### Added（新增）
- **3 名支撑成员**：`evidence-curator` 证归档（Executor，交付包证据链核验）、
  `quality-diagnostician` 衡自新（Reviewer，门禁解读与诊断草案）、
  `knowledge-steward` 知续存（Analyzer，知识底座巡检）。
  团队扩为 **1 主理人 + 9 成员**；11 类同步点全部落地
  （成员 MD 六字段契约 / VERIFICATIONS / SUMMARY_MUST_CONTAIN /
  boundary_members / ROLE_BY_MEMBER / MEMBER_SKILLS / DEFAULT_MEMBER_TOKENS /
  architecture 角色矩阵 / 契约文档镜像 / plugin.json 三处登记 / 计数口径文档）。
- `scripts/preflight_check.py` 新增 `--self-test`（3 组能红断言：单引号形态 BLOCK /
  无引号放行 / 幽灵技能 BLOCK），并纳入 `self_gate` GATES（15→16 门禁清单）。
- `WORK_MAP.md` 退出码契约新增 `query_triz_matrix` 的 RC=3 例外登记（数据缺失 ≠ UNVERIFIED）。

### Fixed（修复）
- **C11 审计（7 处）**：`self_gate.py:75` 4→5 版本位文案；`README.md` 13→15 项 preflight；
  `README.zh.md` 18→24 脚本；`preflight` 第 7 项 `checked=0` 判据空转 → 补 frontmatter
  `skills:` 真源校验；6 个成员 MD 的 `skills: ['x']` 单引号 → 无引号（装配器技能注入 resolved 0→2/3/5）；
  `version_consistency` 描述内嵌版本号位可静默删除绕过护栏 → 加位数下限 + 变异自测；
  `team-lead.md` 22→24 脚本。
- **C12 代码库清理（8 处）**：删 5 个未使用 import（`agent_ci_gate`/`contract_enforce`/`harness`/
  `preflight`×2）；`agent_ci_gate` 3 处 `open` 显式加 `encoding="utf-8"`（1 处顺带收进 `with`）。
- **C13 方案执行（9 项）**：preflight 引号形态显式 BLOCK（堵「守卫绿灯 + 装配器空注入」复合假绿）；
  `OPERATIONS.md:43` 去写死数字；U1 契约例外登记；U9+T5 打包扩容 18/18；
  `diagnosis-protocol` 文档口径 + 去行号化交叉引用；`skill_test_runner` 完整命令打印；
  preflight 第 8 项显式跳过告警（警告 4→5）；5 处宽捕获补降级注释 + `noqa: BLE001`。
- **C14 团队扩充**：`OPERATIONS.md:58` 6→9 成员契约门禁口径修正（P3 抓到的假完成，已补）。

### Changed（变更）
- 门禁汇总 **17/17 → 18/18**；`self_gate --self-test` 16 门禁清单（双向差集空 + 宿主接入）。
- 契约门禁覆盖 **9 成员 6/6**；`--list-members` 9 人；装配器 skills 注入 13 处全存在。

### Verified（验证）
- `self_gate` **18/18** · `--self-test` 双向差集空 + 宿主接入 · `version_consistency` 5 位一致 +
  7 项自测 · `contract_enforce --self-test` 9 成员 · `boundary_guard --self-test` 22 用例 +
  10 成员矩阵 · `preflight` RC=0 警告 5 项 + `--self-test` RC=0 · 24 脚本 `--help` 零异常 ·
  三用例回归 7/7 · 7/8+1INFO · 8/8 · 跑前跑后源码哈希一致 · `git diff --check` 干净。
- P3 独立对抗验证三轮全部 **PASS（0 阻断）**：C11（A2 判据形态 / B3 删位绕过 / B4 合法扩展 /
  装配器 resolved）、C13（R1–R5 引号 BLOCK / 幽灵技能 / 漏挂护栏 / 完整打印 / C3 执行路径）、
  C14（R1 删六字段 / R2 删矩阵行 / R3 三成员装配 / R4 白名单拒绝）。

### 待审 / 未验证（如实保留，不宣称完成）
- **C13 剩余项收口（C16 实测更正）**：
  - U4「全量 encoding」——**伪待办，实际已完成**：AST 复扫 24 脚本，文本模式 `open`
    缺 `encoding` 为 **0 处**（124 处 open 调用 / 132 处 encoding=，差值均为二进制
    `"rb"`/`"wb"` 或函数名 `_gates_open` 等，非文本读）。C12 报告中的「70+ 处」实为
    **裸 `open`（未用 `with`）** 计数，C13 方案书误记为「缺 encoding」，导致 Batch 4
    被列为待办。经交叉验证无需改动，关闭该项。
  - U2 全仓 pathlib 统一——**否决代码改动，已落地文档裁决**：`OPERATIONS.md` 增
    「代码风格约定」节（沿用所在文件既有风格 + 文本 open 显式 utf-8），不改任何源码。
  - U11 历史 tag 批量回填——**否决自动化，登记为治理债**：12 个版本有 CHANGELOG 段无
    git tag；`git log --grep` 误匹配（`1.0.0`→S-E73 commit、`2.5.4`→v2.6.0 commit），
    按 CHANGELOG 日期反查更糟（2.6.0/2.7.0/2.8.0 全映射到 `1b8f0bd`），
    「版本→正确 commit」无法机械建立。补 tag 技术可行但须人工逐个确认锚点，
    **不自动批量补**，保留为已知治理债。
- 明确不做（C13 方案既定）：U6/U7 毫秒级性能优化（收益/风险不匹配）、
  U12/U5 归档基线与 CLI 近似选项（维持）、
  D-1 跨包联邦装配器修复（5 包 + drift_guard，超范围需单独授权）。
- 未验证：宿主真实 commit 链路钩子拦截、C3 三条 BLOCK 分支全组合、混合引号形态独立变异、
  非 UTF-8 locale、新成员产出侧 lambda 对真实 spawn 产出实测。

---

## [2.15.0] - 2026-11-11

> **CYCLE-1 · 第 10 轮（--all 端到端验证轮）**。
> v2.14.0 的端到端只覆盖了**单包模式**。本轮补 `--all` 循环模式的端到端验证
> （双包沙箱 + 拒收远端），**再次实测暴露新缺陷**：S-E79 的 SCRIPT_RC 透传
> 把「环境性跳过」也计为失败 → 成功假红。与 S-E79 恰好对称：
> S-E79 是失败被吞（假绿），S-E80 是跳过被计为失败（假红）。

### P0
- **S-E80 `--all` 模式环境性跳过被计为失败（成功假红，恒 RC=1）**：
  端到端实测（`--all` 双包沙箱）：两包推送成功后脚本仍以 **RC=1** 结束。
  根因有两层：
  ① **白名单与磁盘不符**（真实环境实测：6 个白名单包中
  `virus-evolution-researcher` 路径不存在）→ `inspect_pkg` 对其
  `return 1` → SCRIPT_RC=1 → **即使其余包全部推送成功也恒 RC=1**。
  「宿主上装没装某个包」是环境状态，不是推送失败；
  ② S-E79 修复（`|| SCRIPT_RC=1`）让该 return 1 首次**可见**——
  修复前 `|| true` 时代它同样发生但被吞掉（那时的 RC=0 是假绿，不是正确）。
  修复（batch 跳过语义，版本化进 `install_gate_hooks.py` 修复块）：
  - `inspect_pkg` 增加**环境上下文参数**（`local ctx="${2:-single}"`）；
  - 「路径不存在 / 无 .git」两处环境性 `return 1` 在 **batch 上下文**
    改判 SKIP（`log` 留痕 `SKIP reason=no-dir (batch)` 后 `return 0`）；
    **单包显式指定保持 `return 1`**（用户打错包名必须报错）；
  - `--all` 循环调用传入 `batch`。
  **端到端四象限复验**（修复后真实宿主副本）：
  | 场景 | 结果 |
  |---|---|
  | `--all` 环境跳过 + 其余包成功 | **RC=0**（修复前 RC=1 假红）✅ |
  | `--all` 真推送失败（拒收远端） | **RC=1** ✅ |
  | 单包推送失败 | **RC=1**（S-E79 语义保持）✅ |
  | 单包显式指定缺包 | **RC=1**（报错语义保持）✅ |
  `zsh -n` / `bash -n` 双语法通过。真实宿主已安装。

### 判别力扩容
- `install_gate_hooks.py --self-test` **18 项 → 21 项**（新增 3 项 S-E80 判别力）：
  改写形态（签名 ctx 注入 + batch 调用 + 环境守卫）· 改写幂等 ·
  行为级（单包模式缺包仍报错——修复不得破坏显式语义）。
- 判据 `_hostfix_code_state` 扩为六元组 `(vuln, fixed, rc_needed, rc_ok,
  ctx_needed, ctx_ok)`；调试中修正 1 个判据自身缺陷：ctx 守卫正则
  漏了 `[ `（`if "$ctx"` vs 实际输出 `if [ "$ctx"`）→ 自测当场暴露后修正。

### 验证（全量闭环）
- `self_gate.py` **17/17** · 清单双向差集 13/13 为空
- `install_gate_hooks.py --self-test` **21 项全通过**
- `version_consistency.py` 5 版本位一致（2.15.0）
- 三用例回归零回退（`--no-report-write`）：a01 7/7 · b01 7/8+1INFO · c01 8/8
- 端到端四象限全部符合预期（见 P0 表）

## [2.14.0] - 2026-11-11

> **CYCLE-1 · 第 9 轮（端到端验证轮）**。
> v2.13.0 的 CHANGELOG 明确登记了「尚未验证：真实 git push 失败场景的端到端验证」。
> 本轮把它做掉——方法：沙箱 bare 远端 + pre-receive 策略性拒收钩子模拟远端拒绝，
> 宿主脚本仅替换 `MY_EXPERTS`/`LOG` 两行指向沙箱（其余逐字节一致），在真实
> zsh + `set -euo pipefail` 下跑完整流程。**端到端实测暴露了一个新缺陷**：
> S-E76 的修复在函数内正确判定失败，但失败信号在主流程调用点被丢弃。

### P0
- **S-E79 主流程吞掉 `inspect_pkg` 的失败退出码（恒 RC=0 假绿）**：
  端到端实测（v2.13.0 修复后宿主 + 拒收远端）：`inspect_pkg` 内部正确返回 1、
  输出正确报「❌ 推送失败（git push exit 1）」、日志正确留痕 `PUSH FAILED rc=1`
  ——但脚本**最终退出码是 0**。根因：主流程两处调用写作
  `inspect_pkg "$pkg" || true` / `inspect_pkg "$TARGET" || true`，
  失败信号在调用点被丢弃。这是 S-E76 的同型缺陷：S-E76 修了「函数内判定」，
  本条是「函数外传播」断链——调用方（AI 会话/上层脚本）看 RC=0 仍会误判成功。
  修复（SCRIPT_RC 透传，版本化进 `install_gate_hooks.py` 修复块）：
  - `--all` 循环处：`inspect_pkg "$pkg" || SCRIPT_RC=1`
    （一个包失败不影响其余包遍历，仅记非零）；
  - 单包处：`inspect_pkg "$TARGET" || SCRIPT_RC=$?`（透传真实退出码，
    调用方可区分失败类型）；
  - 主流程前 `SCRIPT_RC=0` 初始化（`set -u` 下未定义会中止）；
  - 脚本结尾新增 `exit $SCRIPT_RC`。
  **端到端复验（双分支）**：拒收远端 → 最终 **RC=1** ✅（修复前 RC=0）；
  恢复正常远端 → `✅ 已推送` + 最终 **RC=0** ✅（成功分支零回归）。
  日志留痕：失败 `PUSH FAILED rc=1` / 成功 `PUSH ok new=<sha>`。
  `zsh -n` / `bash -n` 双语法通过。真实宿主已安装。

### 判别力扩容
- `install_gate_hooks.py --self-test` **13 项 → 18 项**（新增 5 项 S-E79 判别力）：
  吞码改写形态 · 改写幂等 · 「无 `|| true` 结构不误伤」（判据适用性双向断言）·
  「含 `|| true` 未改写判缺失」 · 行为级端到端（`inspect_pkg` 失败 → 脚本非零退出）。
- 判据层 `_hostfix_code_state` 扩为四元组 `(vuln, fixed, rc_needed, rc_ok)`：
  `rc_needed` 区分 S-E79 判据是否适用——一刀切会误伤「只有 PIPESTATUS 缺陷」
  的宿主形态（实测自测暴露后修正）。

### 验证（全量闭环）
- `self_gate.py` **17/17** · `self_gate.py --self-test` 全通过（含宿主接入自检）
- 清单双向差集 **13/13 为空**
- `install_gate_hooks.py --self-test` **18 项全通过**
- `harness.py --self-test` 8 项 · `version_consistency.py` 5 版本位一致（2.14.0）
- 三用例回归**零回退**（`--no-report-write` 保持基线零污染）：
  a01 **7/7** · b01 **7/8 + 1 INFO** · c01 **8/8**
- 端到端双分支：失败 **RC=1** / 成功 **RC=0** · `zsh -n` + `bash -n` 双语法通过

### 尚未验证（明确不宣称）
- GitHub 真实远端（HTTPS + OAuth App）的拒绝行为与沙箱 pre-receive 拒收
  不完全同构（真实拒绝发生在远端 API 层，但 git 客户端退出码语义相同）；
  本轮已用与 git 协议一致的退出码路径覆盖，风险残余极低。

## [2.13.0] - 2026-11-11

> **CYCLE-1 · 第 8 轮（宿主缺陷复核轮）**。
> 上一轮（2.12.0）清偿了版本漂移与退出码假绿。本轮把 **S-E76 的修复真正落到
> 真实宿主**（`~/.workbuddy/bin/release-sync.sh`），并在落地过程中实测暴露
> **修复器自身 4 个缺陷**——其中一个是判据假绿：修复块在位就判通过，
> 即使代码已被人工回滚。全部当场清偿。

### P0
- **S-E76 宿主 `release-sync.sh` 推送失败检测整段失效（假绿）**：
  宿主 shebang 为 **zsh**，却用 **bash 数组**语法 `PUSH_RC=${PIPESTATUS[0]}`；
  宿主顶部 `set -euo pipefail` → `${PIPESTATUS[0]}` 触发
  「parameter not set」→ 脚本在**判断推送结果之前**就中止。
  后果：git push 明确失败（如 OAuth App 缺 workflow scope）时，
  「推送失败检测」整段永不执行，脚本仍以退出码 0 收场，
  台账会记「已推送」而实际没推上去——**比缺功能更危险**。
  修复：`if 管道; then RC=0; else RC=$?; fi`——在 if **内部**捕获退出码，
  不依赖任何 shell 特有数组，zsh / bash 通用（配合宿主 `set -o pipefail`）。
  实测关键事实：zsh 下换成 `${pipestatus[1]}` 在 if 之后仍取到 0
  （zsh 的 pipestatus 在 if 条件求值后被重置），**只换变量名修不好**。
  修复以**第二类 marker 块**（`triz-hostfix`）版本化进 `install_gate_hooks.py`，
  与门禁块 marker 区分（两类块并存不再互相误判 drifted），换机/新 clone 可复现。
  真实宿主已安装并复验：`hostfix:release-sync installed`（兼容写法 2 处），
  `zsh -n` / `bash -n` 双语法通过；新旧写法对照实测——
  旧写法 `parameter not set` 立即中止，新写法正确取到 `PUSH_RC=1` 并报失败。

### P1
- **S-E77 修复器自身 4 个缺陷（本轮实测暴露并当场清偿）**：
  ① **判据假绿**：`check_hostfix_one` 只看 marker 块在不在就判 installed，
     不校验代码是否被回滚 → 人工把代码改回 `${PIPESTATUS[0]}` 仍判通过。
     新增 `regressed` 状态：块在位但代码回归 → 判失败（verify 整体失败）。
  ② **幂等粒度过粗**：`_rewrite_push_rc` 开头「文件含 `_triz_push_rc=` 就早退」
     → 真实宿主有**两处**推送结构，只回滚其中一处时，另一处已修好的会
     挡住这处的修复 → re-install 无法自愈。现把幂等下沉到**正则层**
     （逐结构判定），局部回滚可自愈。
  ③ **锚点自毁**：注入锚点依赖注释文本，而同一轮又要改写那段注释
     → 锚点自毁、且与措辞强耦合（换个人改写措辞就找不到 → 静默跳过）。
     现改为**结构性定位**（回溯到脆弱赋值所属的管道 if，与措辞解耦）。
  ④ **过时注释误导**：改写后宿主原注释仍写着「用 PIPESTATUS[0] 取退出码」
     → 成为**过时且误导**的文档（注释错比代码错更隐蔽）。改写时同步替换。
- **S-E78 版本门禁盲区**：v2.13.0 bump 时实测发现
  `.claude-plugin/marketplace.json` 的 `metadata.description` 里
  **硬编码 `(v2.11.2)`**——4 个 version 字段全对，描述文字里落后两轮。
  说明「版本号」不止存在于 version 字段。现把描述内嵌版本号纳入
  `version_consistency.py`（**4 位 → 5 位**），并补对应变异自测用例。

### 验证（全量闭环）
- `self_gate.py` **17/17 通过** · `self_gate.py --self-test` 全通过
  （15 门禁清单 + 2 基线 + 2 项元判别力 + 宿主接入自检）
- 清单双向差集 **13/13 为空**（无漏挂、无幽灵执行点）
- `install_gate_hooks.py --self-test` **13 项全通过**
  （新增：回归检出 · 回归后自愈 · 多处脆弱写法全改 · 过时注释清理）
- `version_consistency.py --self-test` **5 项全通过**（新增：描述内嵌版本号漂移）
- `harness.py --self-test` **8 项** · `boundary_guard.py --self-test` 22 用例
- `contract_enforce.py --self-test` 变异测试通过（真实判定短路后探针失去判别力）
- 三用例回归**零回退**：a01 **7/7** · b01 **7/8 + 1 INFO** · c01 **8/8**
- `preflight_check.py` RC=0 · `install_gate_hooks.py --verify` → `hostfix:release-sync installed`
- 真实宿主双语法检查：`zsh -n` ✅ / `bash -n` ✅
- 版本一致性：**5 个版本位全部 2.13.0**

### 尚未验证（明确不宣称）
- 真实 git push 失败场景的**端到端**验证尚未在本轮执行（仅以等价的
  zsh 管道失败片段完成对照实测）；下次实际推送前仍需观察宿主脚本的真实行为。

## [2.12.0] - 2026-11-11

> **CYCLE-1 · 第 7 轮（工作系统改造后的复核轮）**。
> 上一轮（2026-11-10）把专家团从「散文操作说明」升级为「结构化工作地图 + 统一入口
> `harness.py` + 反馈闭环」。本轮**不重构，只复核**：全量回归零回退的前提下，
> 用实测找出并清偿 3 项真实缺陷——其中 2 项属「假绿」类，会让不完美的产出冒充通过。

### P0
- **S-E73 版本号三处漂移且无任何门禁拦截**：实测发现 `.codebuddy-plugin/marketplace.json`
  的 version 停在 **2.10.0**，而 `.codebuddy-plugin/plugin.json` 与
  `.claude-plugin/marketplace.json` 已是 **2.11.2**——**已连续漂移两轮**。
  根因有二：① 历次 bump 提交（如 `1b41fe1`）只改 `.claude-plugin/marketplace.json` 两处
  + `plugin.json` 一处，**漏掉 `.codebuddy-plugin/marketplace.json`**；
  ② `preflight_check.py` 与 `self_gate.py` **均无版本一致性判据**，漏改不会被拦下。
  新增 **`scripts/version_consistency.py`**：校验 **4 个版本位**（WorkBuddy 插件清单 ·
  WorkBuddy 市场清单插件项 · Claude 市场清单 metadata · Claude 市场清单插件项）必须相等，
  缺字段/文件缺失一律 fail loud（RC=1，禁止发布）；带 `--self-test` 判别力自测
  （单点改小→检出漂移 · 缺字段→报缺字段 · 文件缺失→报缺失）。
  已挂进 `self_gate.py` 的 `GATES`（清单 15→**16 项**，汇总 16→**17 项**），
  并补入 `docs/OPERATIONS.md` 工具表（双向差集实测 13/13 为空，无幽灵）。
- **S-E74 认可样例存在退出码假绿**：`harness.py verify --sample` 在样例含
  `UNVERIFIED:` 断言时**仍返回 RC=0**，与本包自身「退出码 3 = 无 FAIL 但存在
  UNVERIFIED，禁止宣称验证通过」的契约直接冲突——即真实运行产出未落盘时，
  工具却对外报「通过」。已修为：含未验证项 → **RC=3**；有 FAIL → RC=1；
  全通过 → RC=0。与 `verify --run-dir` 语义统一。补 2 条自测用例锁死
  （样例含 UNVERIFIED→RC=3 / 全命中→RC=0），变异测试 **2/2 零逃逸**。

### P1
- **S-E75 样例输出标签重复**：未验证项输出为 `UNVERIFIED UNVERIFIED: ...`
  （正文已含 `UNVERIFIED:` 前缀又叠加状态标签），改为剥离前缀后输出。
- **self_gate 自测汇总的基线数改为动态**（取自 `BASELINE_SUBDIRS` 唯一真源），
  根治「增删基线目录即漂移」的手抄数字隐患（S-E72 同型）。
- `docs/WORK_MAP.md` §四 补**退出码契约表**（0/1/2/3 与「能否宣称验证通过」），
  `docs/DELIVERY_WORK_SYSTEM.md` §四/§六 同步新退出码语义与自测项数。

### 验证（全量闭环）
- `self_gate` **17/17**（清单 16 项 + 2 基线 + 2 项元判别力 + 宿主接入）·
  `self_gate --self-test` 全通过（双向差集 13/13 为空）
- `harness.py --self-test` **8 项**全通过（新增 2 条样例退出码判别力）
- `version_consistency.py --self-test` 全通过 · **变异 2/2 零逃逸**（临时副本）
- 三用例回归 a 7/7 · b 7/8+1INFO · c 8/8 全 RC=0（零回退）
- benchmark L1 **1.000** · preflight RC=0 · CI 门禁 100% 合规 · 契约 RC=0
- 版本号 4 个版本位一致（2.12.0）

### 尚未验证（如实标注，不得当作通过）
- 2026-11-10 真实运行的产出与 `state.json` 本机仍未检索到 → 认可样例第 5 条
  恒为 `UNVERIFIED`（`verify --sample` 因此返回 RC=3，**这是正确行为**）；
  G1-G5 真值检查在基线目录上同样为 `UNVERIFIED`。
- 未发起新的真实端到端业务任务，本轮全部验证基于既有基线 + 真实运行记录回归。

## [2.11.2] - 2026-11-10

> **CYCLE-1 · 第 6 轮（终局复核发现真实遗留 → 修复 → 收敛）**。
> 起始动作是「独立终态核验，不采信历史结论」——上轮结论「无遗留」被
> 实测推翻：第 5 轮的宿主门禁改动**不在仓库内**，换机即失效。新增 **3 项**
> S-E70…S-E72 全部清偿。

### P0
- **S-E70 宿主门禁改动未版本化（换机即失效）**：第 5 轮 S-E62 把 `self_gate.py`
  挂进 `~/.workbuddy/git-hooks/pre-commit` 与 `~/.workbuddy/bin/release-sync.sh`，
  但这两个文件**不在本仓库**。实测干净 `git clone . /tmp/fresh-clone` 后
  `grep -rln "git-hooks/pre-commit|release-sync"` 零命中，仓库内既无安装器、
  无快照、也无安装指引 → 换机/重装/新同事 clone 后门禁链退回 3 gate，
  `boundary_guard` 与 9 个判别力自测重新变成幽灵执行点。
  新增 **`scripts/install_gate_hooks.py`**：宿主接入代码块作为唯一真源内置
  （marker 包裹，可检测手改漂移）；`--verify` 只读检查 / `--install` 幂等注入
  （自动备份、不破坏宿主其余内容、注入前校验锚点，找不到锚点 fail loud）/
  `--self-test` 在临时目录模拟新机器；`--host-root` 可参数化。
  端到端实测：干净工作树拷贝 → 自检 RC=1 → 安装器接入 → 自检 RC=0，
  宿主 `bash -n` 语法完好；真实宿主已从 legacy 手写块迁移为可校验 marker 块。
- **S-E71 `self_gate --self-test` 对此假绿**：干净 clone 里报「✅ 自测全通过」，
  但它只校验仓库内清单，从不检查「自己是否会被调用」——与 S-E62 同型。
  现消费 `install_gate_hooks.verify_host()` **同一判据**，未接入/漂移即自测失败；
  CI 环境可设 `TRIZ_GATE_SKIP_HOST_CHECK=1` 显式跳过（打印留痕，不静默）。
  另加 `TRIZ_GATE_BASELINE_ROOT` 参数化，让「基线目录缺失」分支有可触发的
  判别力场景（变异 S4 靶点）。

### P1
- **S-E72 文档缺首次部署步骤**：`docs/OPERATIONS.md` 补「换机/新 clone 后
  首次部署（必做）」三条命令 + 宿主不在仓库内的风险说明 + CI 跳过开关；
  工具表补 `install_gate_hooks.py`；顺手**删掉上轮又写死的「14 项」**
  （新增安装器后实际 15 项）——根治文档手抄数字。

### 验证（全量闭环）
- `self_gate` **15/15** + `--self-test`（13 门禁清单 + 2 基线 +
  2 项元判别力 + 宿主接入）；双向差集为空；工具表 22/22 零遗漏零幽灵
- 三用例回归零回退 · preflight RC=0 · CI 门禁 · 契约全员 · 18 JSON
  · 22 脚本 `--help` 零异常 · 台账 verify · 宿主 release-sync **4/4 gate**
- **变异 10/10 零逃逸**（临时副本上跑，工作树零风险；4 种环境：
  宿主已接入 / 未接入 / CI 跳过 / 基线缺失；含 canary 触发漏挂场景）
- 调试中修正 3 个自测自身缺陷：双重缩进导致漂移误判、锚点缺失时拒绝
  安装（补 fallback 锚点）、变异脚本直接改工作树导致 SIGTERM 污染源码
  （改为全程临时副本）——方法论已沉淀

### 宿主环境改动（不在本仓库）
`~/.workbuddy/git-hooks/pre-commit`、`~/.workbuddy/bin/release-sync.sh`
—— 已由安装器归一为可校验 marker 形态；备份 `.triz-gate.bak` 保留。

## [2.11.1] - 2026-11-09

> **CYCLE-1 · 第 5 轮（全面排查 → 诊断 → 修复 → 测试 → 再诊断 → 收敛）**。
> 历史结论一律作废，全部从代码与实测重新取证。新增 **8 项** S-E62…S-E69，
> 其中 **3 项 P0**（幽灵执行点 / fail-open / 自测假绿）、**4 项 P1/P2**、
> **1 项 C4 再诊断新增**。两路子智能体审计超时失效，改由主线程独立取证。

### P0（假放行 / 假绿）
- **S-E62 判别力门禁无机械执行点**：全仓 grep 显示 `boundary_guard.py` 仅命中
  文档与脚本自身；`~/.workbuddy/git-hooks/pre-commit` 四层门禁、
  `~/.workbuddy/bin/release-sync.sh` 三 gate **均未调用**，
  且 10 个带 `--self-test` 的脚本只有 `agent_ci_gate` 被覆盖
  → `OPERATIONS.md`「每次 VERIFY 收产出前」是幽灵条款（形态 A）。
  新增 **`scripts/self_gate.py` 门禁汇总唯一入口**（12 脚本自测 +
  2 真实基线越界复核 = 14 项），pre-commit 与 release-sync 条件式接入
  （仅自带该文件的包生效，其余 5 包零影响）。
  端到端实测：short-circuit `c3_should_trigger` → 门禁 1/4 未通过 → 禁止推送。
- **S-E63 `boundary_guard` 空集 / 不可判定 fail-open**：实测目录有产出但
  文件名不匹配 `T-*__*.md` → 打印警告后 **RC=0**；产出全为 `unknown_role`
  → 打印「不可判定 1 份」后 **RC=0**，与脚本自身第 18 行「无法判定 ≠ 放过」
  直接矛盾。新增 `judge_exit_code()` 唯一真源、默认 fail-closed
  （空集/不可判定 → RC=2；越界 → 1；全 clean → 0），
  `--allow-undetermined` 为显式人工确认逃生阀（打印留痕）。
  顺带消除逻辑双份（`main()` 的「越界→return 1」第二份判定移除）。
- **S-E64 `evolution_log.py self-test` 恒 RC=1 + 探针假绿**：四个探针共用
  固定时间戳 `2026-11-09T00:00:00`，台账末行 `14:06:52` → 全部触发「时间倒序」：
  合规样本被误判为违规，另三个违规探针**全靠时间倒序被检出**、
  没测到各自声称的判据。更深层根因：`probe()` 复刻了一份判定逻辑、
  从未调用真实 `cmd_verify`（形态 C 自指模拟）。
  抽出 `validate_rows()` 唯一真源，探针改纯内存构造 + 动态时间戳 +
  逐条校验**特定判据关键词**；补 7 类判据探针。变异 8/8 全捕获
  （含原缺陷回归靶点 V8）。

### P1 / P2
- **S-E65 `threat_grade.scan_member_grades` unreadable 被 determined 覆盖**：
  实测 1 份不可读 + 1 份正常 → `verdict=determined`，损坏产出被静默吞掉。
  改严重度优先（unreadable 锁死不可覆盖）+ 落 `detail["unreadable_files"]`。
- **S-E66 `OPERATIONS.md:68-74` 四个幽灵 self-test 条目**：
  `diagnosis_trigger` / `evolution_log` / `verify_triz_data` /
  `query_triz_matrix` 实测全部 `RC=2 unrecognized arguments: --self-test`。
- **S-E68 文档数字漂移（根治）**：文档写 `boundary_guard 20 用例`（实 22）、
  `patent_knowledge 17 断言`（实 25 ✅ 行）。根因是文档手抄用例数 = 第二份真源。
  **彻底删除手抄数字**，只指向 `self_gate.py:GATES`；工具表补 `self_gate.py`
  （21/21 覆盖，零遗漏零幽灵）。
- **S-E69（C4 再诊断新增）`self_gate` 清单单向校验**：注入一个带
  `--self-test` 的 canary 脚本后自测仍 RC=0、输出不提 canary → 漏挂不会被发现。
  与 S-E54 同型，解法同为**双向差集**：新增 `discover_selftest_scripts()`
  机械发现全仓自测脚本，漏挂/陈旧任一非空即 FAIL；顺带修掉子命令形态
  条目跳过参数校验的缺口（`verify_triz_data --strict` 列为显式例外）。

### 验证（全量闭环，全部实测）
- `self_gate.py` **14/14** + `--self-test` 双向差集为空
- 三用例回归零回退：a-01 7/7 · b-01 7/8+1INFO · c-01 8/8；benchmark RC=0
- preflight RC=0（C3 X=5 正确触发）· CI 门禁 · 契约全员 · 18 JSON
  · 21 脚本 `--help` 零异常
- **全套变异 32/32 零逃逸**（evolution_log 8 + boundary_guard fail-closed 8
  + threat_grade/boundary_guard 关键真源 16）
- 宿主门禁链：pre-commit 与 release-sync 均升为 **4 gate**（第 4 项=self_gate）

### 宿主环境改动（不在本仓库）
`~/.workbuddy/git-hooks/pre-commit`、`~/.workbuddy/bin/release-sync.sh`
—— 条件式接入 `self_gate.py`，仅对自带该文件的包生效。

## [2.11.0] - 2026-11-09

> **CYCLE-1 · 第 4 轮（AI agent 开发/测试工程师视角全面排查 + 修复与 debug）**。
> 新增 **9 项** S-E53…S-E61，全部清偿。核心成果：X/E 级威胁判定**唯一真源化**、
> 越界红线**验收侧机械拦截**、全部关键脚本补**判别力自测**（变异测试靶点）。

### Added（新工具）
- **S-E59 `scripts/boundary_guard.py` 成员产出越界红线机械拦截**：S-E11 只把
  `forbidden_boundary` 下沉到下发侧（task_payload schema），验收侧零机械校验。
  现 5 信号（B1 申请文件正文 / B2 肯定性授权断言 / B3 自我评价 / B4 越权改写方案 /
  B5 非职责角色出具三性评级）按 `docs/architecture.md` §二 角色矩阵判定；
  判据基于产出结构而非成员自述；verdict 四态（clean/violation/unknown_role/unreadable，
  **不可判定 ≠ 放过**）；引用语境按句级豁免（B5）、断言句式不豁免（B2）。
  自测 20 用例 + 7 成员角色矩阵；**变异测试 19/19 全捕获**
- **S-E53 `scripts/threat_grade.py` X/E 级威胁判定唯一真源**：此前 preflight 宽松正则
  `X\s*[\W_]*\s*(\d+)` 对 7 个真实场景误判 4 例（最严重「本产出无 X 级威胁」被判 1 条 →
  假触发 C3 阻断），且与 patent_knowledge 构成契约双源漂移。现只认结构载体
  （JSON `xyape_grades` 数组+字符串两形态 / Markdown 分级表节）+ 专利号正则 +
  否定值过滤 + 跨载体按专利号去重（同批文献 JSON+表格双载体 → 10 实为 5）

### Fixed（缺陷清偿 · S-E54…S-E61）
- **S-E54/S-E55 task_id pattern 第三份手抄清偿**：`token_budget_check.FILENAME_RE`
  为全仓**第三份**手抄（schema 改了不跟随 → 静默漂移）；现改为从
  `result_envelope.schema.json` 读 pattern **派生**，读不到 schema 直接抛错（fail loud）；
  `agent-protocol/SKILL.md` 文档真源同步（旧 pattern 漏 A01 形态 `T-20261015-A01`）；
  preflight 第 15 项扩为**五处判据**（pattern 一致 + 基线样本全匹配 + 消费方清单 +
  SKILL.md 同步 + 全仓零手抄）。变异 P1/P2/N1/N2 全捕获
- **S-E56 benchmark 退出码语义化**：此前恒 `return 0`（有 FAIL 也绿）→
  现语义化 `0`=全过 / `1`=有 FAIL（gate 未通过）/ `2`=用法或环境错误；
  变异 Q1（退回恒 0）首轮未被捕获 → 补「实跑 main() 读真实退出码」用例后捕获
- **S-E57 benchmark `split` 死参数清偿**：定义后从未被读取，任何 split 返回同一任务
  列表 → A-Evolve 按 split 划分训练/评测集会**数据泄漏**；现校验 `train|holdout`
  二值，holdout 只保留 L2 用例；用例基线分离（b-01 用 l1 目录，不再共用 l2 求值目录，
  L1 综合分 0.750 → 1.000）
- **S-E58a 回归报告可移植 + 求值不污染**：run_dir 原样写入报告（换机不可复现）→
  包内路径改相对；`--no-report-write` 开关让求值不写基线目录（工作树干净）
- **S-E58b 6 脚本补 `--self-test` 判别力自测**：check_claim_scope(13)/cost_profile(18)/
  failure_memory(18)/patent_knowledge(17)/spawn_watchdog(15)/triz_benchmark(19)。
  自测过程暴露并修复真缺陷：**cost_profile P90 非标准 nearest-rank**
  （`round(p/100×(n+1))-1` 系统性高估一位 → 改 `math.ceil(p/100×n)-1`）；
  spawn_watchdog 抽 `_judge()` 纯函数消除判定逻辑双份。变异 R1-R5 全捕获
- **S-E60 threat_grade 多轮产出聚合（假放行防线）**：查新是多轮迭代（首轮带完整
  分级载体，复检轮只引用首轮结论），原 `latest_scout_output` 只取最新一份 →
  复检轮存在时首轮 X 级**完全不被计数** → C3 不触发 → **假放行**。假放行比假阻断
  危险（阻断是流程摩擦，放行是带着 X 级威胁进撰写）。现 `scan_member_grades()`
  聚合全部产出 + 跨文件专利号去重；preflight 第 8 项改消费聚合结果
  （实测基线 A01 X=5 正确触发 C3）
- **S-E61 专利号形态全覆盖（漏计防线）**：原 `PAT_NO_RE` 只支持字母尾码 →
  申请号形态 `CN202311321256.8`（中国发明专利申请号标准形态：12 位数字 + 小数点
  校验码）全漏计（真实基线实测 13 处）。新正则
  `(CN|US|EP|WO|JP|KR)[0-9]{7,14}(?:\.[0-9]|[A-Z][0-9]?)`——尾码与校验码
  **二者必居其一**，纯数字号段不计（非任何法域标准形态）；
  patent_knowledge 同步显式化消费方过滤义务（申请号不入族谱库——真源管「怎么解析」，
  本模块管「收什么」，与 S-E59 等级过滤同型）
- **S-E59 收尾审计中的判别力补强**：「引用上游评级不算越界」用例原为**假绿**
  （文本形态不匹配 `_VERDICT_QUOTE_RE`，从未经过引用排除分支——变异 M2 逃逸暴露）；
  `_sentence_of` 只取匹配点前 60 字符（后置引用线索「（详见 A01）」看不到）→
  改为句级上下文；`_SPEC_SEC_RE` 与 `_CLAIM_HEAD_RE` 分支重叠 → 互斥拆分

### Changed（文档）
- `docs/OPERATIONS.md`：工具清单补 `threat_grade` / `boundary_guard` 两行 + 带
  `--self-test` 脚本索引；preflight 第 15 项描述「三处一致」→「五处一致」
- `docs/CONTRACT_ENFORCEMENT.md`：维护节补 S-E59 / S-E53/S-E60/S-E61 机械拦截说明

## [Unreleased]

> 本段内容为 **2026-11-08 工作区整理 + 残留全清偿**（11 个 commit：8285208…b43d2de），
> 时间早于 `[2.9.0]`（2026-11-09），但当时未单独 bump 版本号，故滞留于 Unreleased。
> 版本号待下次统一 bump 时归并（S-E41：原标题带日期 `2026-11-08`，与下方 2026-11-09
> 形成日期倒序，已按 Keep a Changelog 规范改为不带日期的 `[Unreleased]`）。

### Changed（工作区整理）
- **基线资产归位**：包根游离 `darwin-results.tsv` 按 CHANGELOG 2.2.0 声明补迁移至 `docs/evolution-log.tsv`（该声明当时未实际执行，README.zh.md 引用悬空至今）
- **回归基线归档**：`outputs/regression-*` → `tests/baselines/{l2-full-a01, l1-analyst-b01, 20261014-p0-2, _pre-fix-b01}` + spawn 文案打包 `_archive/`；新增 baselines/README 导航；outputs/ 目录整体移除
- **10 个活跃引用点同步**（contract_enforce 自测2 / check_claim_scope --l2 / 5 脚本示例 / 3 文档）；工具清单 13 项
- OPERATIONS §一 settings.json 判据记载订正（5.9.3 缓存版仍带判据=误报，以 register 成功为准）

### Fixed（残留清偿 8 项）
- **C01 A6 法25 断言根因修复（d4bee57）**：member_files() 对同名成员多轮产出只留最后文件（A03 复检覆盖 A01 首轮）曾致永久误判——check_required_regex 新增 `any_member` 模式，C01 首次 8/8 全 PASS
- **U3 outdated 子命令（b0dddf9）**：失效标注/query ⚫显示/stats 计数，兑现 scout MD「失效反馈机制」承诺
- **D3-1 仲裁链订正 + D1 坍缩表（50d51ed）**：confidence 降为末位参考信号（不得单独裁定）；7 视角补 17 个 TRIZ 参数映射（权威 CSV 校验零越界）
- **spawn_watchdog 简版（e47a525 + b43d2de 补齐）**：四态判定（OK/WATCH/STALL/TIMEOUT）+ H4 处置建议，P2-15 债务关闭
- routing-log 单表化 + R-004 缺号登记；diagnosis-protocol 报告存放位置澄清；benchmark/cost_profile 示例改精确子目录

### Evaluated（评估后不实施）
- D4-2 himmpat 登录态探测：运行时状态不可预判，scout L2→L3 降档规则已覆盖——不实施
- 48h 回检窗口关闭：窗口内多轮门禁复跑全绿，唯一新发现（benchmark 传参混扫）非修复引入

## [2.10.0] - 2026-11-09

> **CYCLE-1 · 第 3 轮（全面排查 + 契约漂移根因整治）**——用户授权推送 GitHub 后的全量复检。
> 排查范围：死代码 / 契约漂移 / 幽灵验证项 / 幽灵契约 / 安装路径 / 版本口径。
> 新增 **8 项** S-E44…S-E52，preflight 检查项 **13 → 15**。

### Fixed（缺陷清偿 · S-E44…S-E47）
- **S-E44 [P1] `agent_ci_gate` schema 路径二次手抄**：`ENVELOPE_SCHEMA_PATH` / `PAYLOAD_SCHEMA_PATH`
  定义后从未被引用，`main()` 在下方**重新手拼**一遍同名路径 → 同一路径两处定义，改一处必漂移另一处。
  现改为唯一真源常量，`main()` 直接消费；`run_regression.load_task_id_pattern()` 的
  **全仓第三处手抄**同步改为消费 `agent_ci_gate.ENVELOPE_SCHEMA_PATH`（与本脚本既有的
  `import state_store as SS` 复用先例一致）。判别力实测：把常量指向坏路径 → 落到保底字面量 → 还原恢复。
- **S-E45 [P1] `patent_knowledge.GRADE_SEC_RE` 死常量**：常量定义后从未被引用，而
  `parse_scout_output()` 另写了一条功能等价的正则 → 两条正则可各自漂移（如一条支持
  「### 4.1 X 类」编号在前、另一条不支持），导致「常量看起来是规范、正则却各写各的」。
  现把**切分实现下沉到常量**，解析处直接消费。等价性实测 6/6 用例新旧行为完全一致。
- **S-E46 [P2] 死变量清理**：`skill_test_runner.RESULTS`（统计实际走返回值累加）·
  `state_store.PKG`（与其它脚本同名但语义不同，保留会误用）→ 均移除。
- **S-E47 [P1] Claude Code 单仓安装路径失效（推送阻塞项）**：`.gitignore` 整目录排除
  `.claude-plugin/` → GitHub 上**完全没有** Claude marketplace 定义 → `/plugin marketplace add`
  根本读不到插件清单（官方要求 marketplace 定义必须在 `<市场根>/.claude-plugin/marketplace.json`
  且**必须提交到 git**）；同时双 `marketplace.json` 的 `source` 指向**不存在**的
  `./plugins/triz-invention-team`（本仓 git 根为平铺布局，无 `plugins/` 嵌套层）。
  - 修复：`.gitignore` 改为 `.claude-plugin/*` + `!.claude-plugin/marketplace.json`（排除内容但强制保留清单）；
    双 `marketplace.json` 的 `source` 改为 `"./"`（根目录插件写法，相对**市场根**而非 `.claude-plugin/`）。
  - 依据三重权威证据：① Claude Code 官方文档 ② 本地 6 个已工作的同类单仓 marketplace
    （`agricidaniel-claude-obsidian` / `claude-scholar` / `science-superpowers-dev` /
    `anthropic-agent-skills` 等，**全部**用 `source: "./"` 且 `.claude-plugin/` 全部入库）
    ③ `git clone` 远端端到端实测确认远端确实缺 `.claude-plugin/`。
  - 连带修 `README.zh.md` 结构图（preflight 第 11 项**正确阻断**了「结构图缺 `.claude-plugin`」）+ 注 1 说明订正。
  - 不影响宿主：宿主实际生效的市场索引在 `my-experts/.codebuddy-plugin/marketplace.json`
    （独立文件，`source: "./plugins/triz-invention-team"`，已是自动生成）→ 本仓
    `.codebuddy-plugin/marketplace.json` 是插件包内元数据（单仓自描述），两者语义各自正确、互不冲突。

### Added（新增机械能力 · S-E48/S-E49）
- **S-E48 [P1] `preflight_check.py` 第 14 项 · routing-log 列契约一致性机械校验（根因整治）**：
  落盘表在**三处手抄**（头部「字段：」声明 / Markdown 表头 / 实际数据行）且无机械校验。
  **实测事故**：表头只声明 7 列，而 R-20261108-001（**已入库于 7b6ffb8**）与 R-20261108-002
  两行均含 `rationale_class` 尾列共 8 列 → Markdown 渲染时该列**溢出表头**，
  读者按表头解读会误判第 6 列「结果」实为「理由」→ **本表唯一可复盘字段失效**。
  现落地第 14 项：表头列数 == 全部数据行列数 == 头部「字段：」声明字段数，三者逐位对齐，
  否则 BLOCK。历史 25 条旧 7 列行按 append-only 原则**只补不改**（末列填
  `—（旧格式无此字段）`），分隔行同步补列。
  - 变异测试（判别力验证）：删数据行一列 → BLOCK；表头删一列 → BLOCK；
    头部声明与表头逐位错位 → BLOCK；还原 → PASS。
  - 口径澄清：SOP `RoutingDecision` JSON 有 8 字段，但 SOP「强制落盘规则」只要求
    「decision_id + target + confidence + 简述」→ 落盘表是**精简投影**，
    故对齐真源是**头部「字段：」行**，不是 SOP JSON 全字段。
- **S-E49 [P1] `preflight_check.py` 第 15 项 · task_id 契约三处一致性 + 反幽灵契约（根因整治）**：
  `task_id` 格式在**三处手抄**（信封 schema / 任务包 schema / 文档示例）且无机械校验。
  **实测事故**：信封 schema = `^T-[0-9]{8}-[A-Za-z0-9]{1,8}$`（允许字母后缀），
  任务包 schema = `^T-[0-9]{8}-[0-9]{3,}$`（**只允许纯数字**），文档示例写 `T-YYYYMMDD-NNN`
  （纯数字口径）；而**实测基线全部采用字母后缀**（`T-20261015-A01`…`A07`，7 份成员信封 +
  9 份 spawn 文档）→ 主理人按实测形态派单时，**若下游按任务包 schema 校验必被拒**；
  而任务包 schema **全仓零代码消费**（幽灵契约）→ 该冲突从未被任何门禁暴露。
  - 修复：任务包 schema 的 `task_id.pattern` 与信封 schema **字面统一**；主理人 MD 与
    `docs/architecture.md` 补「task_id 格式（NNN|字母数字后缀）」说明。
  - 反幽灵契约：`agent_ci_gate` 新增 `_load_schema()` 单一真源载入器，并新增
    **task_payload schema 自测**（合规 payload `T-20261015-A01` 通过 / 缺 `instruction` 检出）。
  - 变异测试：改回纯数字 → BLOCK（preflight + ci_gate 自测**双重检出**）；
    任务包 schema 零消费 → BLOCK；还原 → PASS。
  - **判别力自查修正**：判据 3「至少被一处代码消费」最初把 `preflight_check.py` **自身**也算作
    消费方 → 本脚本「自己给自己作证」（假绿）。已改为**排除自身**，只认其它脚本的真实消费。

### Fixed（续 · S-E50…S-E52）
- **S-E50 [P2] `state_store.HERE` 死变量**：定义后从未被引用 → 移除（与 S-E46 的 `PKG` 同批清理）。
- **S-E51 [P2] `run_regression` 保底字面量是 schema pattern 的第二份真源**：
  `load_task_id_pattern()` 读不到 schema 时**静默回退**到字面量
  `^T-[0-9]{8}-[A-Za-z0-9]{1,8}$` → schema 改了不跟随，契约漂移**静默**发生
  （当前恰好相同，纯属巧合）。现改为读不到即**抛错**（fail loud，不静默降级）。
  实测：常量指向坏路径 → `FileNotFoundError`（不再静默返回字面量）。
- **S-E52 [P1] `--scaffold` 全线崩溃（层级误读 · 预先存在）**：`cmd_scaffold` 写 `exp["expect"]`，
  但 `expect` 是**断言层**字段（每条 assertion 自带 expect），顶层无此键 →
  用例 A（`target_member=full-team`）必然 `KeyError: 'expect'`。
  **用 HEAD 版本复现，确认非本轮引入**。真实成员清单位于断言 `all_members_landed`（A2）的 expect。
  现按断言层读取；无成员清单时显式报错，不静默产出空成员 state。
  实测：`--case workflow-a-01 --scaffold` → 正常产出 `RUN_INFO.md` + `state.json`
  （`retry_counts` 含 6 成员）。

### Changed（口径同步）
- **版本收口 2.9.0 → 2.10.0**：三处版本号统一（`plugin.json` / 双 `marketplace.json`）+
  `README.zh.md` 三处（标题/导语/落款）+ `docs/OPERATIONS.md` 工具清单版本号。
- **preflight 项数 13 → 15**：`docs/OPERATIONS.md` 工具清单行同步（补第 14/15 项）；
  `preflight_check.py` docstring 检查项清单同步。
- **`docs/routing-log.md` 列契约订正**：表头补 `rationale_class` 列 + 头部「字段：」声明同步为
  8 字段 + 历史 25 行补列 + 分隔行补列。

### 验收证据（机械实测）
- **9 项门禁全绿**：`verify_triz_data --strict` · `agent_ci_gate --strict` · `agent_ci_gate --self-test` ·
  `contract_enforce --self-test` · `state_store self-test` · `preflight_check` ·
  `skill_test_runner` · `evolution_log verify` · `token_budget_check`（全部 rc=0）
- **三用例回归零回退**：A 7/7 PASS · B 7/8 PASS + 1 INFO · C 8/8 PASS
- **18 脚本 `--help` 零异常** · **全仓 JSON 零非法**
- **变异测试 7 例全过**：第 14 项（A 删数据行列 / B 删表头列 / C 头部逐位错位）·
  第 15 项（D 改 pattern / F schema 缺失 / G 零消费）+ S-E51（schema 路径坏 → fail loud）
- **端到端安装实测**：`git clone` 远端 → 确认 `.claude-plugin/marketplace.json` 已入库

## [2.9.0] - 2026-11-09

> **CYCLE-1 · 可持续迭代引擎（墨衡）**——针对本专家团的独立诊断 → 构建 → 测试&debug → 再诊断循环。
> 共 7 个批次 commit（3812043 → P1-4），19 项 S-E01…S-E19 首诊短板 + 第2轮交叉验证 19 条确证问题全部清偿。

### Added（新增机械能力）
- **`preflight_check.py` 第 12 项 · Workflow D 入口前置闸机械校验（S-E02）**：主理人 MD:359 曾声称
  「由 preflight 第9项机械校验」，实测 preflight 全文不含 G1/G2/G3/search_3rounds/trinity 任一字符串——
  该校验**从未存在**（幽灵验证项）。现落地真实实现：真源 = `state_store.GATE_ALIASES`，
  G1/G2/G3 全关 ∧ `state.evidence` 的查新/裁决落盘文件真实存在才放行，否则 BLOCK。新增 `--state-path` 参数。
- **`contract_enforce.py` 自测4 · DRIFT_PROBE 三源漂移反向验证（S-E21）**：CONTRACT_ENFORCEMENT.md:116
  曾声称「注入 DRIFT_PROBE → exit 1」，实测全仓仅该文档行命中、脚本内无此探针。落地真实探针：
  基线一致 → 注入 `DRIFT_PROBE_CANARY` 检出漂移（期望 exit 1）→ 镜像同步后无漂移（期望 exit 0，
  证明探针有判别力、非恒真）。
- **`agent_ci_gate.py` fallback 扫描（S-E22）**：此前只扫 `*-results.json`，全仓该类文件实测为 **0**
  → 扫描恒空、门禁恒返回 0、**从未真正校验过任何信封**（pre-commit hook ① 因此空转）。
  现回退扫基线 markdown 中的成员产出信封（`T-*__<member>.md`，排除下划线前缀的负例/归档区）。
  实测：扫描 10 个信封，合规率 100%。
- **`preflight_check.py` 第 10/11 项（S-E05/S-E09）**：诊断登记表结构完整性（断表/列数检测）·
  README 结构图与实际目录一致（按 `.gitignore` 解析后比对，对齐 git 实际入库口径）。
- **`contract_enforce.py` 自测1b（S-E11）**：`forbidden_boundary` 契约字段与角色矩阵一致性
  （schema 含该字段 · 矩阵覆盖 6 成员 · 禁止边界非空 · 角色归类一致）。
- **`agent_ci_gate.check_wall_clock()`（S-E12）**：墙钟双轨制 WARN 校验（metrics 缺
  `duration_ms_wall` / `duration_source` 非法）——不阻断，供主理人回填。
- **`evolution_log.py` 台账单源化（S-E08）**：自进化台账唯一写入口，含
  `append / backfill / verify / tail / self-test` 五子命令 + commit 确定性校验（禁 HEAD 等非确定标识）。
- **`state_store.py` `evidence` 键（S-E02）**：Workflow D 前置闸的落盘证据路径
  （`search_report` + `verdict_report`）——文件缺失 = 视为未查新。
- **`task_payload.schema.json` `forbidden_boundary` 字段（S-E11）**：下行任务的禁止边界清单
  （非 required，不破历史信封；凡下发即须填）。

### Fixed（缺陷清偿）
- **C4 再诊断新增 4 条 🔴（S-E28…S-E31）**：C4 派独立子智能体从零视角审计本轮全部改动，
  产出 14 条新增问题（🔴4 · 🟡6 · 🟢4），4 条 🔴 已全部清偿——
  S-E28 `contract_enforce` 自测4 改为调用**真实三源判定函数**（抽出 `check_three_source_drift()`
  单一真源，自测1/自测4 共用）并新增**变异测试**（短路真实判定 → 探针必须失去判别力，
  证明非自指模拟）· S-E29 `verify_triz_data` 的 `warn()` 零调用 → `--strict` 语义空转（第二个死参数），
  新增 `check_soft_invariants()` 落地 3 个真实 warn 产出点 · S-E30 `agent_ci_gate` fallback 路径
  `sender = agent_id` → `agent_mismatch` 恒 False → 未知 agent_id 直接 PASS（假绿），
  改为 sender 由**文件名** `T-*__<member>.md` 推导，与 agent_id 独立可比 ·
  S-E31 主理人 MD「phase=3 进 R2」与 `state_store.PHASE_NEXT[3]` 互斥（双语义），
  订正为「phase 是阶段号不是轮次号，R2/R3 轮次由 `search_rounds` 记录」。
- **幽灵验证项 3 处（S-E21）**：preflight 第9项「门禁机械校验」· CONTRACT_ENFORCEMENT 的
  `DRIFT_PROBE` 反向验证 · `verify_triz_data.py --strict` 死参数（解析后从未被读取；现显式语义：
  strict 下 warn 也阻断，默认 warn 不阻断）。
- **门禁键名双轨（S-E01）**：`GATE_ALIASES` 别名归一（写入 `gates.G1` 自动落语义键）+ G2
  `trinity_verdict_pass` 补齐 + `run_regression.check_gates` 改精确读取（原按 dict 插入序取前 N 值
  → 假阴性 → Phase5 永远卡死）。
- **契约 fail-open（S-E15）**：违规默认即 `exit 1`，无需 `--exit-on-fail`。
- **preflight 假绿（S-E16）**：`checked=0` 时不再输出「全部存在」。
- **单字禁词误伤（S-E20）**：`可能` / `估计` 等单字在否定与风险语境误伤合法技术表述 → 豁免词限定。
- **回流硬闸（S-E10/S-E18）**：`reset_for_rework` 重置门禁 + `loopback_count` 累计（上限 2，超限升级 L4）。
- **Phase 2.5 状态节点（S-E19）**：汇聚校准纳入 `PHASE_NEXT` 状态机。

### Changed（口径同步）
- **架构文档四方位对齐（S-E24/S-E25/S-E26/S-E27）**：§3.2 state 模板补全至 5 gates +
  4 metrics 字段 + `evidence` 键（对齐 `state_store.py` 单一权威）；§3.5 改为墙钟双轨制
  （`duration_ms` 成员自报 / `duration_ms_wall` 主理人实测，禁止互相覆盖）；§6.2 L3 仲裁链
  confidence 降为末位参考信号（同步 D3-1 订正，2026-11-08 只落到 MD 未同步架构文档）；
  §4.1 task_payload 示例补 `forbidden_boundary`（schema `additionalProperties:false` → 按原示例
  下发会被拒）。
- **工具清单口径**：OPERATIONS §三 10 → 18 个脚本（补 `diagnosis_trigger.py` / `evolution_log.py`
  两行）；preflight 项数 8 → 10 → **12**（README.md 与 OPERATIONS.md 曾互相矛盾且都落后）。
- **门禁报告输出位置**：`agent_ci_gate` 报告从 `tests/baselines/` 迁至 `outputs/`
  （基线目录是只读真源，门禁产物属派生数据）。
- **README 口径**：阶段标题 6 阶段 → **7 阶段节点**；成员数统一「7 名智能体 = 1 主理人 + 6 成员」；
  结构图按实测重绘（补 `.gitignore` / `knowledge/` / `vendor/` / `.learnings/` / `tests/{cases,baselines}`）。
- **失效引用修正**：`outputs/` → `tests/baselines/`；`plugins/triz-invention-team/*` → 仓库根相对路径；
  删除不存在的 `scripts/register_expert.py` 与技能包名 `triz-patent-toolkit`（实际 4 个技能包）。
- **双 marketplace.json description 版本同步**：v2.6 / v2.7 → v2.9（version 字段本已是 2.8.0）。

### Changed（口径同步 · C4 再诊断 S-E32…S-E41）
- **S-E32 版本收口**：README.zh.md 三处 v2.8 → v2.9 + `plugin.json` description 版本文案同步。
- **S-E33 OPERATIONS 失效引用**：`agent_ci_gate.py:294-296` 行号引用失效 → 订正为 `351-353`；
  同条 L89「基线目录无该类文件」描述已过期（fallback 落地后实测扫 10 个信封）→ 同步订正。
- **S-E34 preflight docstring**：检查项清单仍只列 7 项 → 补全至**实际 12 项**（含第 10/11/12 项）。
- **S-E35 幽灵门禁残留入口**：`agent_ci_gate` 零覆盖时 `--strict` 仍 exit 0（假绿）→
  strict 模式下零覆盖**阻断**（exit 1），默认 warn-only 保持 exit 0。实测：空目录 strict → rc=1 / 默认 → rc=0。
- **S-E36 诊断登记表**：`diagnosis-protocol.md` §六「已修复」列仍写「P1-5（待提交）」→ 补全至实际 commit hash。
- **S-E37 自进化台账**：`docs/evolution-log.tsv` 补录本轮 CYCLE-1 全部批次 commit。
- **S-E38 报告名不符**：README.zh.md 注2 写 `agent_ci_gate_report.json` → 实际产物名 `ci_gate_report.json`。
- **S-E39 成员数口径**：preflight 第 6 项「成员白名单 6 个」显式标注「= 6 执行成员，不含主理人；
  全仓 7 = 1 主理人 + 6 成员」，消除并列歧义。
- **S-E40 死代码**：`LEGACY_CUTOFF` / `is_legacy` 仅在 results.json 路径生效（该路径实测扫描数为 0）
  → 死代码。抽出 `_is_legacy_name()` 单一真源函数，results.json 与 markdown fallback 两路径共用，
  并真正用上 `LEGACY_CUTOFF`（fallback 路径此前完全无 legacy 概念）。
- **S-E41 CHANGELOG 排序**：`[Unreleased]` 段带日期 `2026-11-08` 排在 `[2.9.0]`（2026-11-09）之前形成日期倒序
  → 按 Keep a Changelog 规范改为不带日期的 `[Unreleased]`。

### Fixed（C4 闭环复查新发现 · S-E42/S-E43）
- **S-E42 [P1] 主理人 MD 两处 state 口径漂移**：C4 闭环机械复查（14 条逐条 grep 实测）时发现——
  MD:98 的状态对象快照字段列表以 `...` 省略 gates 后半段，且**完全遗漏** `evidence`（Workflow D
  前置闸证据源）· `conditions`（二审对账源）· `trinity_verdict_pass`（G2 语义键）·
  `total_duration_ms_wall` / `duration_source` / `loopback_count`；MD:576 的状态块模板写
  `metrics: {duration_ms, agent_calls}`——**漏掉 `duration_ms_wall` + `duration_source`**，
  即 S-E25「墙钟双轨制」**未真正下沉到 SOP**，只在架构文档里存在 → 成员照此输出 → 墙钟永远缺失 →
  `agent_ci_gate.check_wall_clock()` 只能永远发 WARN，收不到回填后的墙钟。
  现两处均按 `docs/architecture.md` §3.2（单一权威）补全，并标注**字段层级**：
  成员层 = 单次调用口径（`duration_ms`/`duration_ms_wall`/`duration_source`），
  state 层 = 累计口径（`total_duration_ms`/`total_duration_ms_wall`），两层字段名故意不同、禁止混用。
- **S-E43 [P1] preflight 第 13 项 · state 模板三处真源一致性机械校验（根因整治）**：
  上述漂移的**根因**是 state 模板在**三处手抄**（`state_store.STATE_TEMPLATE` 代码真源 ·
  `architecture.md` §3.2 文档真源 · 主理人 MD 状态块模板 SOP 真源）且**无任何机械校验** → 任一处漏字段都静默漂移。
  现落地第 13 项：机械比对三处的 gates/evidence/metrics 键集合，**双向差集必须为空**，否则 BLOCK
  （契约漂移属阻断项，非文档整洁度问题）。判据：以**代码真源**为准修文档/SOP，不得反向放宽真源。
  - 变异测试（判别力验证）：SOP 删 `total_duration_ms_wall` → BLOCK；architecture 删 `evidence` 段 → BLOCK；还原 → PASS。
  - 实现要点：架构文档模板含 `"phase": 0-5` 等示意值（非法 JSON）→ 文档侧改用**括号配平 + 正则提键**，
    不依赖 `json.loads`；SOP 侧同理（正则 `\{[^}]*\}` 会在内层 `}` 处截断 → 必须配平）。

### Evaluated（评估后不实施）
- `marketplace.json` 的 `source: "./plugins/triz-invention-team"`：本仓 git 根为平铺布局（无 `plugins/`
  嵌套层）。本地安装（`my-experts` 市场根含 `plugins/`）正常；**单仓 GitHub 安装**会指向不存在目录。
  C4 再诊断登记为待办项，本轮不擅自改动发布路径语义。

### 验收证据（机械实测）
- 9 项门禁全绿：`verify_triz_data --strict` · `agent_ci_gate --strict` · `agent_ci_gate --self-test` ·
  `contract_enforce --self-test` · `state_store self-test` · `test_vendor_core` · `preflight_check` ·
  `skill_test_runner` · `evolution_log verify`
- 三用例回归零回退：A 7/7 PASS · B 7/8 PASS + 1 INFO · C 8/8 PASS
- preflight 第 12 项三分支实测：门禁未关 → BLOCK(exit 1) · 证据缺失 → BLOCK · 全关+证据齐 → PASS(exit 0)
- 交叉验证 2 轮：第 1 轮 18 脚本 `--help` 无崩溃 + 13 JSON 合法；第 2 轮从零视角复读产出 19 条确证问题
  （🔴 8 · 🟡 7 · 🟢 4），本轮全部清偿

## [2.8.0] - 2026-11-07

> 第三轮独立诊断（triz-team-diagnosis-independent-20261107-r3.md · 11 维度从零基准）R1-R5 修复 + U1-U3 升维（用户 11-07 确认全量执行）。

### Fixed（R1-R5 · 14 项短板）
- **契约豁免机制重建（R1 · D7-1 高危）**：3 成员 frontmatter 的 `.*?(?!...)` 负向前瞻豁免
  经实测全部为死代码（`.*?` 匹配空串时前瞻恒成立，豁免从未生效）——删除前瞻、禁词纯净化，
  豁免职能收敛到 `contract_enforce.py` 新增 CONTEXT_EXEMPT 上下文窗口豁免表（基本X搭配/
  效果词附证据/约束约定节约复合词/估计否定语境）；`--self-test` 自测3 六组双向断言
  （豁免样本放行 ∧ 违规样本命中）；历史产出回归 exit=0 零误伤
- **路由落盘提醒回链（R2 · D2-1 高危）**：CHANGELOG 2.3.0 声明的 RoutingDecision 提醒在
  v2.4.0 下沉联邦时丢失（联邦真源 0 处该字样）——联邦 core assemble() 尾部注入提醒行 +
  主理人 MD 双保险 + 5 包 vendor 同步（sha 3c3648f1）V1-V6 全 PASS
- **预算口径统一（R3 · D4-1）**：主理人 MD H3.5 注释改「弹性上限120K / L2实测基线84K」
  与 preflight 同口径；**routing-log 单表化（R3 · D2-2）**：断表合并 + R-20260930-004
  缺号登记（无据不编造）+ R-20261015 系列 13 行结果列按证据回填
- **禁词第三源归一（R4 · D7-2）**：run_regression forbidden_regex 支持
  `patterns_source=frontmatter` 动态读真源 + 清洗/豁免与 contract_enforce 同构
  （import 复用 _clean_for_forbidden_scan + EXEMPT_WORDS + _context_exempt——
  B01 首跑 4 处误命中正是两套工具行为漂移的实证，同构后 PASS）
- **登记表回检列（R4 · D6-1）**：诊断登记表增设「48h 回检」列；历史回填教训——
  v2.4.0 联邦下沉丢路由提醒正是缺回检的代价
- **.learnings 启用（R4 · D6-2）**：首两条（BSD grep 假阴性 high + 前瞻豁免死代码 critical）
- **SUMMARY 日期豁免（R5 · D5-1）**：早于 20261015 规范生效日的产出豁免格式告警；
  **resume 路由行规范（R5 · D10-1）**：中断续接须补 task_type=resume 决策行

### Added（U1-U3 · 升维三项）
- **成本感知调度（U1）**：`scripts/cost_profile.py`——metrics.jsonl 聚合成员成本画像
  （n/成功率/tokens 均值·中位·P90/墙钟均值·P90/覆盖率 + ΣP90 预算对照）；主理人路由协议
  增成本因子提示（P90 做预算线/重成员谨慎派/n<3 标样本不足）
- **语义禁词两级门禁（U2）**：`contract_enforce.py --llm-review`——机械层负责「抓」
  （秒级零成本），主理人 LLM 层负责「判」（复核清单：命中行+上下文+复核问题）；
  承认正则无法表达语义边界，判定权交还语义引擎
- **专利族谱记忆（U3）**：`scripts/patent_knowledge.py`——scout 产出 X/Y 威胁机械提取入库
  （幂等去重 patent_no+domain）+ 域/关键词召回（X级排前）+ 失效反馈机制；
  a01 产出初始化 16 条（X5/Y11）；召回=已知雷区先验**不替代三轮查新**；
  Phase 3 前召回预热 + 查新后沉淀——一次性查新升维为积累式查新记忆

### 残留（诚实登记）
- workflow-c-01「法25」断言 FAIL 为历史基线问题（断言按三轮独立产出设计 vs a01 紧凑模式单文件），待用例适配
- spawn_watchdog（P2-15）未建，H4 人工规则顶替
- 联邦 3 包 vendor 已同步含 R2 提醒但各自仓库未提交（提交权留各包活跃会话）
- U3 修复过程自曝并修正 2 处提取正则缺陷（节标题编号在前/专利号尾码 U 漏配）——已入库验证

## [2.7.0] - 2026-11-07

> 独立再诊断 Batch 4-5：检索源改造 + 升维两项（用户 11-07 确认）。

### Added
- **检索源冗余降档（Batch4）**：主源 Google Patents + himmpat（Chrome 登录态），
  L1→L4 逐级降档链（每级登记降档原因 + confidence 折减 L2-5/L3-10/L4-15）；
  凭记忆红线不因降档豁免；scout 新契约「检索渠道显式」（生效日 2026-11-07，
  `_scoped` 日期作用域不追溯——历史归档基线稳定）
- **A-Evolve benchmark 适配（Batch5B）**：`scripts/triz_benchmark.py`——tests/cases 三用例
  → `TrizBenchmark`（get_tasks/evaluate 鸭子类型接口，不硬依赖 a-evolve 包）；
  独立求值模式可直接算分（score=断言通过率，success 线 0.75）；演化闭环打通
- **包内 .learnings/ 三件套**（Batch3）：self-improving-agent 规范（LEARNINGS/ERRORS/FEATURE_REQUESTS）
- **诊断协议固化（Batch3）**：`docs/diagnosis-protocol.md`——触发器 T1-T4 / 10+1 维清单 /
  证据纪律 / 批次修复纪律 / 诊断登记表

### Fixed（Batch5A · 联邦层）
- **shared-core vendor 态 expert_dir 反推死路**：`resolve_expert_dir` 在 core 位于
  `<pkg>/vendor/shared-core/` 时反推到 `vendor/`（无 agents/）→ exit 3。
  修复：用 `__file__.parts` 匹配相邻 vendor/shared-core 段上跳到包根
  （注意 `parent.parent` 后 parts 里已无 shared-core 段——初版修复即栽在此，调试脚本实证）。
  联邦真源 + 4 包 vendor 副本 + VENDOR.json 清单全量同步，V1-V6 6/6 PASS
- **run_regression 三处断言锚点**（Batch3）：gates 语义匹配（旧版只查字面 G1-G5，
  A01 实际用语义表述 → 假阴性）/ abstract 摘要正文段优先锚点 / subprocess 导入缺失
- **L2 断言首次机械全跑 7/7 PASS**（含新 A7 conditions_closed 条件对账）

### Changed（Batch1-3）
- 契约禁词单源化：唯一真源=成员 frontmatter `forbidden_phrases`（脚本启动解析）；
  CONTRACT_ENFORCEMENT.md 全验证项标注 `[机械已实现]`/`[暂缓·人工执行]`
- TASK_STATE 持久化：`scripts/state_store.py`（init/update/show/resume）+ scaffold 自动初始化
  + 主理人 SOP H2 落盘硬规则；envelope schema v1.2.0 增可选 `verdicts{result,score}`
- 预算经验值按 L2 实测校准 111K→84K（92%→70% 预警消除）；H3 软终止评分机械分优先

## [2.6.0] - 2026-11-07

> 独立再诊断（11 维度·11-07）Batch 1：契约单源化 + 文档对齐。含此前未入账的 3 个 commit。

### Added
- **契约禁词单源化（S-Q1）**：`contract_enforce.py` 启动时解析各成员 frontmatter
  `forbidden_phrases` 为唯一真源（删除脚本自维护副本）；`--self-test` 新增三源一致性检查；
  解析失败显式告警不静默
- **验证项实现状态标注（S-Q2）**：`CONTRACT_ENFORCEMENT.md` 全部验证项标注
  `[机械已实现]` / `[暂缓·人工执行]`，消除幽灵验证项；scout「应用号」笔误修正为「申请号」

### Changed
- **架构文档编排对齐（S-C1）**：`architecture.md` §五任务分配表标注编排权威=主理人 SOP
  P2-10 白名单（W1/W2），删除已被取代的"Phase1-2‖Phase3 泛并行"旧实例
- **routing-log 表格修复（S-C3）**：R-004 起断裂在"复盘笔记"后的表格行归位到表结构
- 6 成员 frontmatter 禁词表归一（含新增 `(显著|大幅|明显|高效).*?(?!附实测|附数据)` 等）
- anti-pattern 豁免链补 3 条实测漏配（"而非凭记忆/无一处凭记忆/红线："），L2 全量 13/13 PASS

## [2.5.4] - 2026-10-30 ~ 11-04（补录）

> 此前未入 CHANGELOG 的 3 个 commit（S-Q5）。

- `623a19e` vendor 同步：shared-core B21 升级（check_task_package_v5 结构化校验，联邦真源 1809085da349）
- `91be1a1` fix: 移除 settings.json（宿主 ExpertPluginService 删除判据命中）
- `90d04bd` fix: 订正 settings.json 恢复playbook（宿主删除机制）+ vendor 清单基线刷新
  （详见 `docs/OPERATIONS.md` §二 · failure-005 结案记录）

## [2.5.3] - 2026-10-15

> 独立诊断（triz-team-diagnosis-independent-20261015.md）P0 三项 + 两项遗留债清偿。

### Added（P0）
- **S4-1 五包 vendor 兜底**：viral-evo-lab / research-orchestration-team / smart-textbook-team /
  vet-med-ppt-team 各自获得 vendor/shared-core 三件套 + 防漂移门禁（V1-V5 PASS）；
  分发工具沉淀至 `shared-core/scripts/distribute_vendor.py`
- **S1-1 六成员契约化**：6 成员 frontmatter 增 5 字段（schema_version/contract_owner/
  verified_at/forbidden_phrases/must_verify）；`docs/CONTRACT_ENFORCEMENT.md` +
  `scripts/contract_enforce.py` 门禁（L2 八阶段产物 10/10 PASS，含豁免链：
  元数据标记/通用豁免词/反例引用/学术表达）
- **S3-1 C3 自动触发**：preflight 7→8 项（`--after-search/--outputs-dir/--c3-confirmation-path`）；
  X 级出现且无确认件 → 阻断（3 场景实测）

### Fixed（遗留债）
- pre-commit 钩子增第④层：契约门禁（touches 成员产物时自动跑 contract_enforce）
- `distribute_vendor.py` 入库 shared-core（新增包接入联邦一条命令）

## [2.5.1] - 2026-10-15

> L1 回归（workflow-b-01）首跑暴露的契约一致性缺陷修复（failure-008）。

### Fixed
- **task_id 契约漂移（failure-008）**：`run_regression.py` scaffold 曾生成违约 ID（`T-<date>-REG-B01`，
  第三段含连字符，违反 `result_envelope.schema.json`）→ ①改为合规 ID（`T-<date>-B01`）②新增自校验：
  读取 schema pattern，违约即 exit 2 拒绝生成（fail fast）
- **`token_budget_check.py` FILENAME_RE 过窄**：仅接受 `\d{3}` 数字后缀，比 schema 契约更窄 →
  合法字母数字 ID 被 `--meter` 静默跳过（表现为计量 0 行）。已放宽为与 schema 对齐的 `[A-Za-z0-9]{1,8}`
- **`agent_ci_gate.py` 重复 `extract_envelopes` 定义**：删除死代码（1505 字符），保留版加来源注释；`--self-test` 复验通过

### Added
- **L1 回归首跑通过**（`tests/baselines/l1-analyst-b01/`）：7/8 断言 PASS（1 INFO）；机械计量
  20,018 字符 / ≈10.8k out-tokens / 墙钟 321s（lead_measured）；`_VERIFY.md` 含完整证据链
- `tests/baselines/_pre-fix-b01/`：首跑违约 ID 产物归档 + NOTE 说明（缺陷发现即价值）

## [2.5.0] - 2026-10-15

> 完成 2026-10-14 五维诊断的 P2 全项（P2-9~P2-12）+ 补 commit 级门禁。
> 上游 P0-1~P0-3、P1-4~P1-8 见 [2.4.0]。

### Added
- **`scripts/run_regression.py` + `tests/` 回归测试集（P2-9）**：3 个固定用例
  （workflow-a-01 全链路 L2 / workflow-b-01 analyst L1 / workflow-c-01 scout L1）+
  12 种断言引擎（任务包四要素 / 信封 6 必填（栈平衡提取）/ 模糊词零命中（自动剔除
  代码块与自检行防 failure-006 假阳性）/ 摘要机械计量 / 门禁登记 / 预算汇总等）。
  用法 `--list | --scaffold | --case X --dir <run>`，报告落盘 `regression_report__*.json` 可跨轮对比。
- **`scripts/failure_memory.py`（P2-12）**：episodic 失败记忆注入器——按「本次派单成员 +
  任务域关键词」从 `~/.workbuddy/expert-failures/` 运行时筛出 learned_rule 摘要，
  供主理人追加到 spawn 文案（永远最新，替代静态抄写）。
- **`~/.workbuddy/git-hooks/pre-commit`（P1-6 补全 · commit 级门禁）**：三层快速校验——
  ① `agent_ci_gate.py --strict` ② `scripts/*.py` 语法 ③ 装配链 `--list-members` 冒烟
  （防 shared-core 断链类事故）；硬失败阻断提交。与既有 push 级门禁（release-sync.sh
  `run_gates` 三闸）构成 commit→push 双层防护。
- **并行与预装配协议（P2-10 · 主理人 MD）**：① 预装配流水线强制（等待窗口完成下一
  成员的装配/预读，重叠开销）② 并行白名单 W1 独立咨询 / W2 盲态双审（默认关闭，
  启用须登记对账段）③ 禁用清单（有依赖的串行对禁止假并行）④ routing-log 记录义务。

### Changed
- **主理人 MD 人设注入协议：强制三步 → 强制四步**（新增第 2 步「失败记忆注入」）
- **Phase 3 查新并行化评估结论（P2-11）**：三轮串行为设计约束不做轮间并行；
  新增可选「紧凑模式」（R2+R3 合并为单次 spawn，省 ≈3-4 分钟；须满足区别特征
  明确 + 时间紧迫两条件，默认不启用）

### Fixed
- 回归用例 workflow-b-01 首次冒烟即捕获 1 处「快速」模糊词违规（既有产出），
  验证断言引擎有效（非回归引入）

## [2.4.0] - 2026-10-14

### Added
- **耗时指标双轨制**：`result_envelope` schema v1.0.0 → v1.1.0，新增 `metrics.duration_ms_wall`（主理人实测墙钟）与 `metrics.duration_source`（`self_report|lead_measured|estimated`）
- **`scripts/preflight_check.py`**：团队启动前检查脚本化（7 项：失败索引命中 / routing-log 可写 / 预算估算 / Phase0 五参数 / 权威数据 / 装配器可用 / skills 路径存在），退出码 0=可启动、1=阻断
- **`scripts/verify_triz_data.py`**：TRIZ 权威数据自检（A 矩阵1521交叉点 B 参数39行 C 中文表译名不重复 D 权威锚点复算）
- **路由日志「结果」列**：13 行回填，无据行显式标注「—（无据未补）」禁止凭印象编造
- **发布门禁接入 release-sync.sh**：推送前必跑门禁，不过即阻断（逃生阀 `RELEASE_SYNC_SKIP_GATE=1`）

### Fixed
- **39 参数中文表 #34/#35 译名错位**（failure-007）：#34 Ease of repair 曾误作「装置复杂性」、#35 误作「监控与测试的复杂性」。因查询器把译名拼进输出，错误直接注入成员上下文 → 已改「可维修性」「适应性及多用性」
- **耗时失真规则假阳性**：自报 0 + issues 注明「无法自估」原被判失真 → 改为「未自报」豁免分支（规则若惩罚诚实，下一步就是逼出编造）
- **manifest 版本漂移**：`.codebuddy-plugin` 2.3.0 / `.claude-plugin` 2.2.0 → 三处统一 2.4.0

### Changed
- `assemble_spawn_prompt.py` 下沉 shared-core 联邦共享件（369 行 → 45 行 shim，4 包共用一份真源）；6 成员装配输出 md5 新旧逐一一致，零回归

## [2.3.0] - 2026-09-30

### Added
- **v2.3 装配链**：`RoutingDecision → assemble_spawn_prompt.py → Agent spawn → 落盘验收 → VERIFY`，派单必经脚本
- **H4 平台级错误类**：429/配额耗尽 → 停派同批后续成员 + 三选一降级
- **H3.5 全局预算**：≤120K token / ≤45min / 单成员重试≤4 / 429 最多等 1 次重置
- **团队启动前检查清单 + Phase 0 工程实施参数清单**（安装方式/改造成本/维护频次/失效容忍度/已有部件）
- **路由决策协议**（RoutingDecision JSON + 三档置信度策略 + 强制落盘 routing-log）
- **12 条 RoutingDecision 真实记录**（协议上线后首批，此前为零）

### Fixed
- **triz-matrix 数据准确性灾难**（failure-001 根治）：12 条速查表经核对 0/12 与权威矩阵相符 → 废弃，改为 1521 交叉点权威 CSV + 确定性查询器 `query_triz_matrix.py`，覆盖率 0.8% → 82.1%
- **ACP 双协议跨团队根治**（failure-003）：research / smart-textbook 共 12 成员统一 `result_envelope` v2.4
- **摘要长度门禁被突破**（failure-006）：自评 281 字 vs 实测 371 字符 → 重写 240 字符 + CI gate 机械校验
- **同阶段 handoff 协议冲突**：9-18「有限放开」与 9-29「横直连禁止」矛盾 → 统一为同阶段接力也经主理人中转

## [2.2.0] - 2026-09-10

### Added
- **`agent-protocol` skill**: JSON Schema formalization of `result_envelope` (member → lead) and `task_payload` (lead → member) contracts. Schema files: `skills/agent-protocol/result_envelope.schema.json` + `task_payload.schema.json`
- **CI gate script** (`scripts/agent_ci_gate.py`): Stack-balanced JSON extraction, manual fallback validation (no `jsonschema` library required), legacy archive whitelist, `--strict` mode, `--self-test` mode
- **Token budget checker** (`scripts/token_budget_check.py`): Validates H1 context assembly budget (≤20K tokens) per member
- **`docs/OPERATIONS.md`**: Cross-session recovery playbook (cat> heredoc, settings.json timing-issue workarounds)
- **Dual plugin manifest**: Both `.claude-plugin/` (Claude Code / GitHub Copilot CLI) and `.codebuddy-plugin/` (WorkBuddy) coexist inside `plugins/triz-invention-team/`
- **Single-plugin marketplace layout**: repo root carries the two `marketplace.json` descriptors, the plugin lives self-contained under `plugins/triz-invention-team/` — installable straight from GitHub on Claude Code, GitHub Copilot CLI, and WorkBuddy (`/plugin marketplace add virologist/triz-invention-team`)
- **Bilingual README**: English (`README.md`) + Chinese (`README.zh.md`)
- **`.gitignore`** covering OS / editor / Python / backup / secrets artifacts
- **`docs/evolution-log.tsv`**: self-evolution score history (previously a stray root-level TSV)
- **Apache-2.0 LICENSE** with explicit patent grant
- **CI gate documentation** with typical pitfalls A-D (spawn context stickiness, member no-reply, validate timing, TeamCreate re-spawn)

### Changed
- **Adaptive interaction mode** added to lead agent (interactive vs. autonomous execution)
- **Phase 2.5 fan-in calibration** explicit: search round-1 results must recalibrate analyst directions before round-2
- **Patent portfolio strategy** (core / peripheral / alternative) required at Phase 2 output
- **Embodiment range design hard rule**: numeric ranges require ≥3 data points (end×2 + middle×1) per CN Patent Law Art. 26.3-26.4
- **Tier-break interest-conflict boundary** added: when second-opinion is itself a disputant, escalate L4 directly with conditional-merged verdict (avoids deadlock)
- **Member MD hard constraint** for `result_envelope` (single-point definition in `agent-protocol` SKILL.md; members only reference)

### Fixed
- **B-001** (contract duplication): 6-member MD hard-constraint block (135 chars × 6) replaced with single-point reference + authoritative definition in `agent-protocol/SKILL.md`
- **Validator message format** now uses stack-balanced JSON extraction (handles nested envelopes correctly; was failing on 11/20 archives with regex-based extraction)

### Quality
- CI gate compliance rate: **100%** (24/24 post-v2.2 archives; 5 legacy pre-v2.0 archives exempt by design)
- RedTeam 5-focus diagnosis (responsibility conflict / chain breakage / resource waste / context loss / tool errors): **0 critical bugs**
- All 6 member MDs confirmed boundary compliance via spawn testing
- 2 members (attorney + disclosure) correctly return `status: blocked` on empty upstream input

## [2.0.0] - 2026-08-29

### Added
- Harness 5-layer architecture (H1-H5): Context Assembler, State Store, Loop Controller, Error Recovery, Observability
- Interface contract: result_envelope JSON + task_payload JSON
- Failure index mechanism (12-Factor XII) → `~/.workbuddy/expert-failures/`
- State machine (SOP 6-phase)
- L1-L4 conflict arbitration priority chain
- Member contract: role / capabilities / boundary / output verification

## [1.5.0] - 2026-08-28

### Added
- TRIZ matrix skill (39 parameters, 40 principles, ARIZ-85C, 76 standard solutions)
- Patent law skill (CN Patent Law Art. 22.2/22.3/22.4)
- Claims drafting skill
- Mock examination (严三性) + second-opinion review (审外审)
- Disclosure architect five-element structure
- Patent attorney writer self-check (no ambiguous words, claim dependencies, ≤300-char abstract)

## [1.0.0] - 2026-08-15

### Added
- Initial 7-member team scaffold (lead + analyst + scout + examiner + disclosure + attorney + second-opinion)
- Basic 6-phase SOP
- Single workflow (workflow A)
