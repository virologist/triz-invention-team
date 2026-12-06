# TRIZ 通用发明专家团（2.23.0）

> **跨领域 TRIZ 发明团队**：从矛盾建模 → 三轮专利查新 → 模拟审查 → 交底书与申请文件撰写，**陪跑至中国发明专利申请草稿**。

一个像真实发明团队一样协作的多代理系统——主理人调度全局，矛盾分析师应用 39×39 TRIZ 矩阵，查新员跑三轮专利查新，模拟审查员攻击新颖性/创造性/实用性，二审员做独立复审（自动捕捉确认偏误），交底书架构师把发明结构化为五要素，专利代理师撰写权项、说明书与摘要。

v2.2 起把代理间契约形式化为 JSON Schema（`agent-protocol`），并附带 CI gate 脚本——在产出进入下游核验前自动校验所有代理输出。v2.9 补齐门禁状态机（元层触发器 / 台账单源化 / 契约 fail-open 修复 / Workflow D 前置闸机械校验 / 三源漂移真实探针 / 墙钟双轨制）。v2.10 铲除**契约漂移**（两个 schema 的 task_id 统一 / routing-log 列契约校验 / Claude Code 单仓安装路径修复 / scaffold 崩溃修复）。

---

## ✨ 亮点

- **10 名智能体（1 主理人 + 9 成员）**：每个代理都有明确的角色边界（ANALYZER / EXECUTOR / REVIEWER），并设有"禁止越界产出"的强制规则
- **TRIZ 39×39 矛盾矩阵 + 40 发明原理**（含越表矛盾对的降级路径）
- **三轮专利查新**（关键词 → 分类号 → 差异化验证），附 X / Y / A / R / P 威胁分级
- **模拟审查 + 独立二审**：自动捕捉确认偏误
- **专利组合策略**（核心 / 外围 / 替代路线）—— 加强保护范围；三线覆盖为**评审语义检查项（LLM/人判定，非机械门禁）**，由主理人结合检索与领域价值裁量，脚本不做机械门禁
- **实施例参数范围设计**：每个数值范围配 ≥3 个实施例点位（端值×2 + 中间值×1），符合中国专利法第 26.3-26.4 条
- **JSON Schema 契约 + CI gate 脚本**：扣除 legacy 后 100% 合规率
- **跨平台插件格式**：双清单并列（`.claude-plugin/` + `.codebuddy-plugin/`）+ 双市场描述文件，同一仓库同时兼容 Claude Code、GitHub Copilot CLI 与 WorkBuddy

---

## 📦 安装

本仓库是一个**单插件市场（single-plugin marketplace）**。两个生态都可直接从 GitHub 添加，无需手工拷贝。

### 方式 A — Claude Code / GitHub Copilot CLI

```bash
# 在 Claude Code 或 Copilot CLI 内
/plugin marketplace add virologist/triz-invention-team
/plugin install triz-invention-team@triz-invention-team-marketplace
```

> **私有仓库？** 请先完成 `gh auth login` 或导出 `GITHUB_TOKEN`，否则市场克隆会失败。

备选——直接加载本地克隆：

```bash
gh repo clone virologist/triz-invention-team ~/claude-plugins/triz-invention-team
claude --plugin-dir ~/claude-plugins/triz-invention-team
```

> 仓库根即插件本体（无 `plugins/` 嵌套层）——克隆后直接指向仓库根即可。

### 方式 B — WorkBuddy

WorkBuddy 原生支持 git 型市场，因此命令与上面一致：

```bash
/plugin marketplace add virologist/triz-invention-team
/plugin install triz-invention-team@triz-invention-team-marketplace
```

或注册为本地目录型市场：

```bash
gh repo clone virologist/triz-invention-team \
  ~/.workbuddy/plugins/marketplaces/triz-invention-team-marketplace
# 重启 WorkBuddy，团队将出现在"专家团"列表
```

### 方式 C — 手工 / 其他 agent 宿主

插件在**仓库根**完全自包含。把仓库根目录放到宿主 agent 的插件发现路径即可：

```bash
cp -R <克隆下来的仓库根> <你的agent插件目录>/triz-invention-team
```

---

## 🚀 快速开始

安装完成后，向主理人"齐创见"发送任一启动 prompt：

| 提示语 | 触发流程 |
|--------|----------|
| *"我有一个发明想法，请团队帮我从 TRIZ 矛盾分析走到专利申请文件草稿"* | 完整 Workflow A：0→1 发明流水线 |
| *"我的设计存在矛盾：改善 X 会恶化 Y，请用矛盾矩阵推演发明方向"* | Workflow B：单点 TRIZ 突破 |
| *"我已有技术方案，请做三轮专利查新并评估三性风险"* | Workflow C：可专利性评估 |

主理人会先跑苏格拉底式 Phase 0（≤5 轮×≤5 问）锁定领域上下文，再调度其他成员。

---

## 👥 团队构成

| 成员 | 角色 | Agent ID |
|------|------|----------|
| **齐创见** | 主理人 · Phase 0 需求锁定 · 编排 | `triz-invention-team-team-lead` |
| **解其纷** | TRIZ 矛盾分析师 · 40 发明原理引导 | `contradiction-analyst` |
| **甄无遗** | 专利查新员 · 三轮检索 | `patent-search-scout` |
| **严三性** | 模拟审查员 · 三性攻击 · 绿/黄/红裁决 | `patent-examiner-sim` |
| **审外审** | 独立二审员 · 含利益冲突边界 | `second-opinion-reviewer` |
| **谭无隐** | 交底书架构师 · 五要素结构 · ≥3 类缺口 | `disclosure-architect` |
| **权要达** | 专利代理师 · 权项+说明书+摘要 | `patent-attorney-writer` |
| **证归档** | 证据归档员 · 交付包证据链核验（C14 新增） | `evidence-curator` |
| **衡自新** | 质量诊断师 · 门禁解读+诊断报告草案（C14 新增） | `quality-diagnostician` |
| **知续存** | 知识管家 · 族谱维护建议+声明巡检（C14 新增） | `knowledge-steward` |

---

## 🧠 附带技能

**3 个对外声明 skill + 1 个内部契约 skill（agent-protocol）**：对外声明口径与
`.codebuddy-plugin/plugin.json` 的 `skills` 数组一致（3 项）。`agent-protocol` 是内部契约
skill——由成员按路径直接引用（`skills/agent-protocol/`），不在 plugin.json 对外声明，
故不计入对外声明数。

对外声明的 3 个 skill：
- **`triz-matrix`**：39×39 矛盾矩阵、40 发明原理、ARIZ-85C
- **`patent-law`**：中国专利法第 22.2 / 22.3 / 22.4 条（新颖性 / 创造性 / 实用性）
- **`claims-drafting`**：权项撰写指南 + 交底书模板（中文发明专利）

内部契约 skill（不对外声明，成员按路径引用）：
- **`agent-protocol`**：`result_envelope` + `task_payload` 的 JSON Schema + CI gate

---

## 🛠️ 仓库结构

> 以下结构为**实测**（2026-11-09，git 根 = 插件本体，无 `plugins/` 嵌套层）。
> 判据：`git ls-files` 顶层条目 + 各目录实际条目数。

```
triz-invention-team/                          # ← 仓库根 = 插件本体（单仓自包含）
├── .claude-plugin/
│   └── marketplace.json                      # Claude Code 市场描述（单仓安装必需·已入库）
├── .codebuddy-plugin/
│   ├── marketplace.json                      # WorkBuddy 市场描述
│   └── plugin.json                           # WorkBuddy 插件清单（version）
├── agents/                                   # 10 个代理角色定义（Markdown）
├── skills/                                   # 3 个对外声明 skill + 1 个内部契约 skill（agent-protocol）
│   ├── triz-matrix/  patent-law/  claims-drafting/  agent-protocol/
├── scripts/                                  # 25 个脚本（CI gate + 门禁 + 工具链）
├── docs/                                     # architecture · OPERATIONS · diagnosis-protocol
│                                              # · CONTRACT_ENFORCEMENT · routing-log · evolution-log.tsv
├── tests/                                    # 回归用例 + 基线 + 联邦一致性测试
│   ├── cases/        # 4 个用例（A/B/C workflow + d-01 Phase 5.5 L2 全团队）
│   └── baselines/    # L1/L2 实测基线归档
├── knowledge/                                # 跨任务知识沉淀（专利族谱 patent-family.jsonl）
├── vendor/                                   # 联邦兜底
│   └── shared-core/                          # 装配脚本 + 版本锁（VENDOR.json）
├── .learnings/                               # 自进化经验层（LEARNINGS/ERRORS/FEATURE_REQUESTS）
├── avatars/                                  # 512×512 代理头像
├── .gitignore                                # 排除 .claude-plugin/ 内容（保留 marketplace.json）与 __pycache__ 与 outputs/
├── README.md                                 # 英文版
├── README.zh.md                              # ← 中文版（当前文件）
├── CHANGELOG.md                              # 发布历史
└── LICENSE                                   # Apache-2.0
```

> **注 1（`.claude-plugin/marketplace.json` 已入库 · 2026-11-09 · S-E47）**：
> Claude Code 官方要求 marketplace 定义必须在 `<市场根>/.claude-plugin/marketplace.json`
> 且**必须提交到 git**（否则从 git 克隆的仓库没有 marketplace，`/plugin marketplace add`
> 读不到任何插件清单）。故该文件现已入库，出现在上方结构图中。
> `.claude-plugin/` 其余内容仍被 `.gitignore` 排除（宿主启动时会 `unlink` 单键 agent 型文件，
> 见 `docs/OPERATIONS.md` §二）。
> 结构图对齐的是 git 实际入库内容（preflight 第11项按 `.gitignore` 解析后比对）。
> 另：`marketplace.json` 的 `source` 字段为**相对市场根**的路径，本仓 git 根 = 市场根 = 插件根，
> 故取 `"./"`（根目录插件写法）。
>
> **注 2（本地生成·不入库）**：`outputs/` 为门禁派生报告目录（`ci_gate_report.json` 等），
> 同样被 `.gitignore` 排除，不在结构图内。

---

## 🧪 质量门禁

```bash
python3 scripts/agent_ci_gate.py --self-test              # schema 自测
python3 scripts/agent_ci_gate.py --results-dir tests/baselines/   # CI gate 校验归档基线
python3 scripts/token_budget_check.py --conservative      # H1 上下文装配预算
```

CI gate 当前对所有 v2.2 后归档报告 **100% 合规率**（legacy 早期归档按设计豁免）。

---

## 🔄 发布流程

1. 更新仓库根下的 agents / skills / scripts
2. 跑 `python3 scripts/agent_ci_gate.py --strict` 把守 commit 门禁（pre-commit hook 亦自动执行）
3. 同时 bump `.codebuddy-plugin/plugin.json` 的版本号（semver）
   > `.claude-plugin/plugin.json` 已被 `.gitignore` 排除（宿主启动会 `unlink` 单键 agent 型文件，
   > 见 `docs/OPERATIONS.md` §二），故只需 bump WorkBuddy 侧清单 + 两份 `marketplace.json`
4. 保持两个市场描述文件同步：`.claude-plugin/marketplace.json`、`.codebuddy-plugin/marketplace.json`
5. 打 tag：`git tag v2.x.y`
6. 推送：`git push origin main --tags`

完整跨会话恢复剧本见 [`docs/OPERATIONS.md`](docs/OPERATIONS.md)。

---

## 🤝 贡献

欢迎 issue 和 PR。请确保：

1. 新代理 prompt 含 `result_envelope` JSON 块（参照 [`agent-protocol` schema](skills/agent-protocol/result_envelope.schema.json)）
2. CI gate `--strict` 通过
3. 单代理 token 预算不超过 20K（用 `scripts/token_budget_check.py` 验证）

---

## 📜 许可证

Apache-2.0 — 见 [`LICENSE`](LICENSE)。专利授权明示，允许商用，保留归属。

---

— 作者：TZUVet · 2.23.0 · 为中国发明专利工业化质量而建。
