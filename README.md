# AI 轻小说翻译工作流

## 项目状态（2026-11-27）

- `已实现` 当前产品是面向日译中的本地 Python CLI。统一入口连接 API 配置、来源与版本检查、知识/TM、翻译审核与发布等多项本地工作流；模块边界见[架构与边界](docs/architecture.md)。
- `部分实现` Provider 请求前有数据类别、模型来源与 route 授权门禁；公网 HTTP 可由用户对当前操作运行环境中的具体 endpoint 显式确认。该环境包含已分配职责和 fallback routes，因此确认不一定只对应单个翻译阶段的实际请求；同意只允许本次传输方式，不替代数据授权或模型来源核验。完整配置契约见[模型与 API 配置方案](docs/model-provider-configuration-plan.md)。
- `未验证` 本地单测与 loopback mock E2E 不能证明真实 Provider、账户权限、费用、译文质量、Linux 密钥环桌面会话或生产部署可用。仓库没有应用打包、容器或线上服务部署清单；CI 是 Ubuntu/Windows Python 3.14 测试矩阵。
- `当前阻塞` 试点尚无绑定当前 bundle 并完成审核的全书知识及真实 Provider 试译；R8b 外发调用拒绝矩阵仍有未验收职责，Gemini D1/Embedding 质量收益须等获准样本、授权、预算和预设门槛。最新证据见[项目现状](docs/project-status.md)、[开发与验证](docs/development.md)和[路线图](docs/roadmap.md)。

角色职责与质量门禁以[翻译流程](docs/translation-workflow.md)为准；环境、配置和验证命令以[开发与验证](docs/development.md)为准。

## 文档入口

| 文档 | 用途 |
| --- | --- |
| [AGENTS.md](AGENTS.md) | Codex/Agent 工作约束、验证与文档维护规则 |
| [项目现状](docs/project-status.md) | 以仓库证据记录已实现、部分实现、计划和未知 |
| [当前工作树自检（2026-11-27）](docs/audits/2026-11-27-worktree-self-audit.md) | 当前 checkout 的代码/配置/部署检查、验证结果和未闭合风险 |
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
