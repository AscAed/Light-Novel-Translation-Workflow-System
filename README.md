# AI 轻小说翻译工作流

## 项目状态（2026-12-01）

- `产品` 面向日译中的本地 Python CLI，包含来源与版本检查、知识/TM、翻译审核及发布等工作流；当前代码和模块边界见[架构与边界](docs/architecture.md)。
- `状态` K5 全书知识抽取尚未完成，之后仍需逐证据审核/发布，88 话实际翻译仍需完整人工计划审批。当前断点、授权状态和验证证据以[项目现状](docs/project-status.md)为准。
- `外发边界` Provider 请求受数据类别、来源和 route 授权门禁控制；HTTP 可在用户明确确认具体 endpoint 后使用。传输确认不替代数据授权或模型来源核验，详见[模型与 API 配置方案](docs/model-provider-configuration-plan.md)。
- `部署` 仓库提供本地 CLI 和 Ubuntu/Windows Python CI 测试矩阵；当前没有应用打包或线上服务部署清单。真实 Provider、账户、费用、译文质量和部署状态未经验证。
- `验证` 最新本地单测与 loopback mock E2E 结果见[开发与验证](docs/development.md#2026-12-01-仓库自检与当前差异复验)；它们不证明真实 Provider 或生产环境行为。

角色职责与质量门禁以[翻译流程](docs/translation-workflow.md)为准；环境、配置和验证命令以[开发与验证](docs/development.md)为准。

## 文档入口

| 文档 | 用途 |
| --- | --- |
| [AGENTS.md](AGENTS.md) | Codex/Agent 工作约束、验证与文档维护规则 |
| [项目现状](docs/project-status.md) | 以仓库证据记录已实现、部分实现、计划和未知 |
| [工作树自检（2026-11-27）](docs/audits/2026-11-27-worktree-self-audit.md) | 绑定当时 checkout 的代码/配置/部署检查、验证结果和未闭合风险 |
| [路线图复核审计（2026-11-23）](docs/audits/2026-11-23-workflow-roadmap-review.md) | 绑定 `634e83b` 基线的历史路线图快照；不代表当前脏工作树 |
| [项目自检（2026-11-21）](docs/audits/2026-11-21-project-self-audit.md) | 历史审计记录；当前状态以项目现状与开发验证为准 |
| [架构与边界](docs/architecture.md) | 当前模块、数据流、接口与目标边界 |
| [翻译流程](docs/translation-workflow.md) | 当前流水线阶段、角色职责、质量要求 |
| [知识库治理](docs/knowledge-governance.md) | 当前知识数据与建议的审核、写入规则 |
| [全书到单话目标](docs/end-to-end-workflow-target.md) | 目标流程、分阶段设计和未实现验收条件 |
| [开发与验证](docs/development.md) | 环境、配置、命令、测试事实和限制 |
| [路线图](docs/roadmap.md) | 分阶段目标、依赖、交付物与验收条件 |
| [统一交互 CLI/TUI 开发计划](docs/unified-interactive-cli-plan.md) | 统一本地入口、菜单/命令路由、脚本接入策略与分阶段验收 |
| [统一 CLI 实施交接时间线](docs/handoffs/2026-11-22-unified-cli.md) | 2026-11-22 起的实施续接记录，文档顶部为最新续接点 |
| [试点映射人工审阅](docs/handoffs/2026-11-16-pilot-plan-review.md) | 88 话计划摘要、人工核对项及尚未批准的边界 |
| [模型与 API 配置方案](docs/model-provider-configuration-plan.md) | 当前 API 池职责/profile 状态、模型目录规划、配置交互与安全边界（真实服务未经实测） |
| [Gemini Decision 排序评测](docs/decision-ranking-evaluation.md) | D1 G2 v5 Noul/Choice/Score 对照、0–4 人工评分 sidecar、离线校准指标与 development/held-out 规则 |
| [Gemini Embedding 检索评测](docs/embedding-ranking-evaluation.md) | baseline/candidate 索引排名、人工标签、向量身份、development/held-out 指标与聚合查询耗时契约 |
| [轻小说翻译系统评测方案](docs/translation-system-evaluation-plan.md) | 端到端质量评估路线、材料权利、评审方法、成本预算和 E0–E5 阶段 |
| [Gemini 质量评审者校准材料](docs/evaluation/gemini-quality-calibration.md) | 合成 development/held-out packet、盲评表导出与 development 校准分析入口、E1 人工验收步骤 |
| [Gemini 质量评测预登记模板](docs/templates/gemini-quality-preregistration.md) | Decision 1 / Embedding 2 质量试验的数据授权、标签、配置冻结、门槛与回退记录 |
| [原文采集与成果归档方案](docs/source-ingestion-and-publication-plan.md) | 来源许可、原文版本、翻译衔接、EPUB 与 Notion 工作包（部分原型，其余为计划） |
| [翻译工作流交接（2026-11-15）](docs/handoffs/2026-11-15-translation-workflow.md) | 较早的实施时间线与阶段快照 |
| [翻译工作流交接（2026-11-14）](docs/handoffs/2026-11-14-translation-workflow.md) | 历史实现与验证记录 |
| [决策记录](docs/decisions/README.md) | 已确认决策与待决事项索引 |
| [本地凭据风险记录](docs/security-notes.md) | 凭据暴露边界与需人工处理事项 |

环境准备、代理要求、配置项、工作流命令及测试入口以[开发与验证](docs/development.md)为准；命令语义和审核门禁以[翻译流程](docs/translation-workflow.md)为准。

## 维护约定

- 修改代码或行为时，同步更新受影响的事实文档和验证证据。
- 只将可由当前源代码、配置、测试或 Git 状态支持的内容标为“已实现/已验证”。
- 建议、目标、待决策和未知项不得与实现事实混写。
- 新决策写入[决策记录](docs/decisions/README.md)；阶段状态写入[路线图](docs/roadmap.md)。
