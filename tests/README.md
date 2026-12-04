# 回归测试集（tests/）

> P2-9 建立（2026-10-15）。定位：把「改完不敢用」变成「数据说话」——
> 每次改动后复跑固定用例，断言通过率、成本、耗时三项可对比。

## 结构

```
tests/
├── cases/
│   ├── workflow-a-01.task.md      # L2 全链路用例（发明想法→申请文件草稿）
│   ├── workflow-a-01.expected.json
│   ├── workflow-b-01.task.md      # L1 单成员用例（analyst·TRIZ矛盾建模）
│   ├── workflow-b-01.expected.json
│   ├── workflow-c-01.task.md      # L1 单成员用例（scout·三轮查新）
│   └── workflow-c-01.expected.json
├── test_regression_judges.py      # 判据「能红三段式」验证台（v2.20.0 · D1–D16 + L1/L3/L7 · 27 项）
└── test_vendor_core.py             # 联邦 shared-core 分发/防漂移门禁
```

- `*.task.md`：固定任务包（作为 spawn 的 `--task-file`，四要素齐全）
- `*.expected.json`：断言清单（`assertions[]`，逐条由 `scripts/run_regression.py` 求值）

## 分级与触发时机

| 级别 | 用例 | 覆盖 | 成本 | 何时跑 |
|---|---|---|---|---|
| **L1** | workflow-b-01 / workflow-c-01 | 单成员（analyst / scout） | 分钟级 | 日常改动后 |
| **L2** | workflow-a-01 | 全链路 6 成员 + G1-G5 门禁 | ~45min | **版本发布前**（人工触发） |

## 三步使用

```bash
# 1. 准备运行目录（生成 RUN_INFO.md，含派单指令与断言清单）
python3 scripts/run_regression.py --case workflow-b-01 --scaffold
#    同日多用例请各自 --out 子目录（防不同用例的成员落盘文件互相干扰）
python3 scripts/run_regression.py --case workflow-a-01 --scaffold --out outputs/regression-<date>/a01

# 2. 按 RUN_INFO.md 派单（主理人手工 spawn 成员，产出落盘到运行目录）

# 3. 验证 + 计量
python3 scripts/token_budget_check.py --meter outputs/regression-<date> --ledger
python3 scripts/run_regression.py --case workflow-b-01 --dir outputs/regression-<date>
```

退出码：`0`=全过 · `1`=有 FAIL · `2`=用法错误。报告自动落盘
`outputs/<run>/regression_report__<case>.json`（可跨轮对比）。

> **已归档基线**：历史实测产出已资产化于 `tests/baselines/`（`l2-full-a01` / `l1-analyst-b01` /
> `20261014-p0-2` / `_pre-fix-b01`）。直接对基线复跑断言用 `--dir` 指向基线目录：
> ```bash
> python3 scripts/run_regression.py --case workflow-a-01 --dir tests/baselines/l2-full-a01
> python3 scripts/run_regression.py --case workflow-b-01 --dir tests/baselines/l1-analyst-b01
> python3 scripts/run_regression.py --case workflow-c-01 --dir tests/baselines/l2-full-a01
> ```

## 断言类型速查

| type | 检查内容 |
|---|---|
| `task_package_elements` | 任务包四要素（objective/output_format/constraints/task_boundary）齐全 |
| `envelope_required_fields` | 产出首个 JSON 信封含 6 必填（栈平衡提取）+ **schema 类型/范围校验**（v2.18.0 · D2） |
| `envelope_agent_id` | 信封 agent_id 与成员一致 |
| `min_count` | 某字段计数下限（如 directions ≥3、search_rounds ≥3） |
| `forbidden_regex` | 模糊词零命中（自动剔除围栏代码块 + 自检/模糊词展示行 + ≥2 禁词列举行，防 failure-006/D4 假阳性） |
| `required_regex` | 必现串（如 `query_triz_matrix` + `退出码`，证明原理编号来自实跑） |
| `min_chars` | 产出规模下限 |
| `all_members_landed` | L2：6 成员全部落盘 |
| `gates` | L2：`_VERIFY.md` 登记 G1-G5 |
| `abstract_max_chars` | 撰写员**摘要正文**机械计量 ≤300 字（排除机械验证/核对块；容忍中文序号标题，D1） |
| `budget` | 汇总 metrics.jsonl：token ≤120K、墙钟 ≤45min |
| `no_fabrication_marker` | 信息性：统计「矩阵无推荐」等诚实降级标记（不判失败） |
| `conditions_closed` | J2（v2.6.0）：二审条件清单逐条兑现对账——state.json conditions 键优先，回退为**条件清单段内的定义式编号**（K1/K2…）扫下游命中；引用式编号（M*）不计（D5） |

## 判据能红三段式（v2.20.0 · D1–D16 + L1/L3/L7，27 项）

判据改动只证明「改完能绿」是不够的——必须同时证明旧判据**确实会错**、新判据**不放水**。
`tests/test_regression_judges.py` 自包含构造最小 fixture（不依赖 `outputs/` 归档），
对每个缺陷跑三段：

| 段 | 语义 | 执行 |
|---|---|---|
| 段1 · 前态失准 | 旧版本对同一 fixture 给出**错误判定**（假红或假绿） | `--stage pre --ref <旧包根>` |
| 段2 · 后态归正 | 新版本对同一 fixture 给出**正确判定** | `--stage post` |
| 段3 · 后态不松 | 真违规样本在新判据下**仍判红**（防放水） | 随段2 同一矩阵 |

```bash
# ⚠ ref 必须是「本轮各项缺陷都还没修」的版本，不是随便一个旧 tag。
# C26 · D17 教训：原指引写 v2.18.0，但 v2.18.0 正是修 D1–D6 的那个提交，
# 用它当 ref 会让 D1–D6 的段1 全部「不符」（10 项噪声），把真实缺陷淹没。
git worktree add --detach /tmp/triz-v2170 v2.17.0
python3 tests/test_regression_judges.py --stage all --ref /tmp/triz-v2170
# 29 项检查全部「实测=预期」→ exit 0
```

> **选 ref 的判据**：ref 必须早于**本轮全部待验缺陷**的修复提交。新增 Dn 求值器时，
> 先 `git log -S<该缺陷的特征串>` 确认修复落在哪个 tag 之后，再定 ref 版本。
> 若 ref 选错，症状是段1 大批「不符」——**不要改期望值去迁就**，那是把参照系错误
> 写成契约；应换 ref 版本。

### 夹具目录命名约定（下划线前缀）

回归夹具放在 `tests/baselines/_<name>/`，**必须带下划线前缀**。这不是风格偏好，
是两个门禁的硬性豁免条件：

| 门禁 | 豁免依据 | 不豁免的后果 |
|---|---|---|
| ① 信封门禁 | `scripts/agent_ci_gate.py:511` `p.startswith("_")` | 夹具被当成真实产出审 → 判「缺上行信封」 |
| ④ 契约门禁 | `~/.workbuddy/git-hooks/pre-commit` 的 `case` 分支 | 夹具被 `contract_enforce` 审 → 判红，且触发 D18-① 崩溃 |

现有夹具：`_plan-d01-pos`（L8 正样本 9 成员）、`_plan-d01-neg`（抽掉 knowledge-steward）、
`_l3-crosscheck-a01`（L3 交叉校验样本）、`_pre-fix-b01`（故意违规的预修复归档）。
（原 `_archive` 归档区已于 2026-12-04 管家节点裁决整区删除，见 CHANGELOG `[Unreleased]`。）

> **D18 教训**：① 早就有下划线豁免、④ 没有——同一仓库里两条门禁对「什么是产出」
> 的判据不同源，会在新增夹具时以「门禁崩了」的形式爆出来，而报错信息指向 shell 内部
> （`MEMBER<0xef 0xbc>: unbound variable`），极易被误诊为内容违规。

覆盖（29 项）：

| 缺陷组 | 项数 | 覆盖内容 |
|---|---|---|
| D1 | 4 | 排版脱敏（中文序号标题 / 无加粗标记 / 摘要 420 字真违规 / 权项含禁词真违规） |
| D2 | 3 | 信封类型与枚举（confidence 0.82 假绿 / 82 合规 / status=completed 违规） |
| D3 | 2 | metrics 扩展（自定义键应接受 / duration_source 枚举仍须约束） |
| D4 | 2 | 自检行清洗（自检行不得自我触发 / 正文真违规仍命中） |
| D5 | 2 | 条件编号收敛（引用式编号不计入 / 未提及已定义条件须判红） |
| D6 | 3 | 摘要契约发布与提取（嵌套对象在前 / 超长仍 WARN / 契约落在 SKILL.md + 9 份成员 MD） |
| **D7** | 1 | **state_store.resume 在 verdicts 标量形态（真实归档写法）下不得崩溃** |
| **D8** | 1 | **禁词真源解析失败必须 fail-closed，且判红理由须对得上**（碰巧判红不算） |
| **D9** | 1 | **state_store.py 必须被 self_gate 门禁清单收录（子命令形态漏挂）** |
| **D10** | 1 | **KNOWN_AGENTS 白名单须覆盖 plugin.json 声明的全部成员** |
| **D15** | 1 | **README 结构图判据不得被本地副产物（.pytest_cache）误判红** |
| **D16** | 1 | **防漏挂判据必须在发布路径（无参 self_gate）生效，不能只挂在 --self-test 上** |
| **L1** | 3 | **禁词命中的行级豁免**（标记行放行 / 无标记行仍命中 / 同文档两行分别判定） |
| **L3** | 1 | **A3 门禁判定引入第二来源**（state.json 与 _VERIFY.md **标题状态标记**交叉校验，双向：分歧判红 / 一致判绿） |
| **L7** | 1 | **禁词四源差集探针已挂载，且注入补充词后能判红** |
| **L8** | 2 | **Phase 5.5 治理收口**（正样本 9 成员全落盘 6/6 / 负样本缺 knowledge-steward → A2+A6 双判红） |

D7–D10 为 v2.19.0 新增（基于 L2 真实运行数据的系统性诊断），段1 取证结果：
`CRASH` / `FAILOPEN` / `MISSING` / `INCOMPLETE` —— 四项在修复前均命中错误判定。

D15 为 v2.19.0 **发布前门禁实测拦下的新缺陷**（`release-sync.sh` 的 preflight 阻断推送）：
第 11 项用手写解析顶层 `.gitignore` 模拟 git 忽略语义（第二套语义），漏判 pytest 内嵌
`.gitignore` 忽略的 `.pytest_cache/` → 误判红。段1 取证结果 `FALSEPOSITIVE`，
即旧判据对副产物场景确实给出错误判定。修法改用 `git ls-files --cached --others
--exclude-standard` 权威集合（已应用全部忽略规则），并补磁盘实况校验防「失效引用」漏检。

D16 为 v2.20.0 **主理人从 D9 修复中连带发现的 P0**（缺陷形态：判据存在 ≠ 判据生效）：
`check_gate_manifest()`（S-E69 防漏挂）只挂在 `self_test()` 上，而 `release-sync.sh:148`
与 `install_gate_hooks.py` 调的是**无参** `main_gates()` → 「防漏挂」自建立起从未在
发布路径生效。段1 取证 `SILENT`（v2.18.0 注入漏挂 canary 后无参仍 `结论：18/18 通过`、
RC=0、全程不提 canary），段2 `RAISED`（22 项汇总显式报 `❌ 门禁清单双向差集 RC=1`
+ `禁止发布`）。此缺陷静态分析看不出来——要害正是「代码在某处被调用、但发布入口没调到」，
故求值器真跑整包无参入口。

> **D17（v2.20.0 · 主理人复核发现）验证台自身的两处假验证**。三段式验证台的价值
> 全在「段1 真能对旧版取证」。本轮复核发现两处求值器**结构上无法证伪**，与它们
> 声称检验的缺陷无关：
>
> 1. **参照版本选错**：README 原指引 `--ref /tmp/triz-v2180`，而 v2.18.0 正是
>    修 D1–D6 的那个提交 → D1–D6 的段1 期望（修复前的错误判定）**全部落空**，
>    一次跑出 10 项「不符」。危险在于：这 10 项噪声长期存在，会让人对「不符」
>    脱敏，后续真缺陷（如本轮 D16）淹没其中。现已改用 v2.17.0（29/29 符合预期），
>    并把「ref 必须早于本轮全部待验缺陷的修复提交」写成选 ref 的判据。
> 2. **D8-a 只看 ok 布尔值**：v2.17.0 在同一变异下也返回 `ok=False`，但 issues 是
>    无关的「VERIFY 交付包核验清单节 ❌ / VERIFY 引用三要素抽查 ❌」——禁词真源
>    解析失败本身仍被静默吞掉（真 fail-open）。只看 `ok` 会把**碰巧判红**当成
>    fail-closed。现已改判「`ok=False` **且** issues 含禁词真源解析相关理由」，
>    v2.17.0 实测归为 `UNRELATED_RED`、当前包 `FAILCLOSED`，两态可区分。
>
> 教训同型：**求值器本身也会假绿**。「判据能红」的证明里，不能有一个环节是
> 「碰巧红了」或「因为别的原因红了」。

### L-3 的能力边界（必须如实登记，不得冒充已验证）

A3 的第二来源交叉校验只能抓**前后矛盾**：`state.gates` 说「关了」、而 `_VERIFY.md`
段落标题标 ❌。它抓不到「两份载体口径一致地错」——因为**两者都由主理人写**，
「独立」只到「独立载体」这一层，**不独立到人**。

段3 实测：真实归档 `a01/_VERIFY.md:9` 的 G3 标题是
`## G3 C1–C8 清单随产出交付 — ✅（语义调整登记）`，正文紧接着写
「…**未经真人逐项确认**」。标题标 ✅ → 判据认为「已关闭」，与 `state.gates` 一致
→ A3 绿。也就是说，**保留意见写在正文里，判据读不到**。

这是设计取舍而非疏漏：把「正文出现『未经确认』就判红」加进去，会误伤所有
「上一轮 ❌ 本轮已修复」的对比句（正文天然会提到否定词），且仍是关键词匹配，
换不来真正的独立性。**根治方向是让 `state.gates` 由机械产物生成而非人填**
（例如门禁脚本执行结果直接写 state），那是架构级改动，不在本轮范围。
在此之前的正确态度是：**A3 绿 ≠ 门禁真的关了，只等于两份主理人文本自洽。**

## 已知边界

- **禁用词表含「快速/高效」**：意图是逼出量化表述。若确需标准件名（如"快速接头"），
  改写为结构性名称（如"卡扣式接头"）保持产出干净——这是刻意设计，非缺陷。
- **runner 不 spawn**：断言引擎只做确定性校验；派单仍是主理人职责。
- **L2 默认不进 CI**：成本高，仅版本发布前人工触发。
- **metrics 缺省**：未跑 `--meter` 时 `budget` 断言记 SKIP（不判失败），其余照常。

## 历史基线（已归档）

- **2026-09-11 · T1-T7 生产就绪测试**（v2.2.0）：兼容性/边界角色/异常路径/并发/幂等/资源限制/恢复性 7 维全 PASS。
  记录原文见 git 历史 `docs/test-matrix.md`（已于 v2.5.1 合并归档，不再独立维护）。
- **2026-10-14 · P0-2 定向回归**：装配链（shared-core 下沉后）+ 双轨制指标 + 门禁四要素校验全通过（产出见
  `tests/baselines/20261014-p0-2/`）。
- **2026-10-15 · L1 首跑（b-01）**：7/8 PASS；发现 3 处契约一致性缺陷（failure-008）已修复。
  **2026-10-15 · L1 重跑（b-01）**：7/8 PASS（1 INFO），机械计量 20,018 字符 / ≈10.8k tokens / 321s。
