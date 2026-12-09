# AI 轻小说翻译工作流

## 当前摘要（2026-12-10）

- `产品` 本地 Python CLI，支持来源与版本管理、知识和翻译记忆、翻译计划审批、翻译及审核流程。代码边界见[架构与边界](docs/architecture.md)。
- `状态` 代码与合成测试覆盖多个工作流；作品级知识发布和翻译审批状态只在[项目现状](docs/project-status.md)注明的最后核验日期成立，未在本轮重读项目数据。
- `本地来源` local v2 已接入归档、双版本、verified bundle、计划/审批及按话执行。2026-12-09 决定使用 API 调用，Provider 与发布入口目前仍执行 fail-closed 门禁。现有 API route 可用性/最终接收方、首次内容外发审核及 L2 资格待验证。详见[路线图](docs/roadmap.md#下一步小批次推进)与[本地来源方案](docs/local-source-bundle-plan.md)。
- `部署` 仓库包含 Windows/Ubuntu Python CI；未发现应用打包或线上部署配置。CI 和 mock 测试不能证明真实 Provider、服务账户、质量或生产部署可用。
- `数据边界` Provider 外发由 route、来源和数据类别授权共同约束。不得把传输确认、模型目录匹配或本地 mock 测试当作作品数据授权。

环境、配置和测试命令见[开发与验证](docs/development.md)；当前阶段与验收门槛见[路线图](docs/roadmap.md)；历史快照集中在[历史文档索引](docs/history/README.md)。

## 文档入口

| 文档 | 用途 |
| --- | --- |
| [AGENTS.md](AGENTS.md) | 仓库工作、安全、验证和文档维护规则 |
| [项目现状](docs/project-status.md) | 当前实现、验证日期、运行边界和未知项 |
| [2026-12-07 项目自检](docs/audits/2026-12-07-project-self-check.md) | 本次代码、环境、文档检查的发现、处理和限制 |
| [2026-12-08 路线图复核](docs/audits/2026-12-08-workflow-gap-assessment.md) | 阶段定位、差距、实施顺序与证据限制 |
| [2026-12-09 路线差距复核](docs/audits/2026-12-09-roadmap-gap-assessment.md) | API-only 决策前的路线差距历史快照 |
| [2026-12-09 项目自检](docs/audits/2026-12-09-project-self-check.md) | 前序基线与当时的安全门禁续验 |
| [2026-12-10 项目自检](docs/audits/2026-12-10-project-self-check.md) | 当前工作区复核、静态检查、修复与未解决门槛 |
| [架构与边界](docs/architecture.md) | 模块职责、主要数据流和能力限制 |
| [翻译流程](docs/translation-workflow.md) | 流水线阶段、审核角色和质量门禁 |
| [知识库治理](docs/knowledge-governance.md) | 知识候选、证据、审核和发布约束 |
| [开发与验证](docs/development.md) | Python 环境、配置、命令和验证结果 |
| [路线图](docs/roadmap.md) | 当前阶段、依赖和验收条件 |
| [统一 CLI 计划](docs/unified-interactive-cli-plan.md) | 统一入口的已实现动作与剩余工作 |
| [模型与 API 配置](docs/model-provider-configuration-plan.md) | 本地 API profile、授权、凭据和模型目录边界 |
| [工作区与工具](docs/workspace-tools.md) | 项目级 MCP、Skills 和本地开发工具状态 |
| [全书到单话目标](docs/end-to-end-workflow-target.md) | 目标数据流及未实现验收条件 |
| [原文采集与成果归档](docs/source-ingestion-and-publication-plan.md) | 来源许可、版本归档、成果交付计划 |
| [本地来源接入正式 Bundle 方案](docs/local-source-bundle-plan.md) | 本地作品兼容、分阶段验收及原创试点约束 |
| [翻译系统评测方案](docs/translation-system-evaluation-plan.md) | 质量评测、材料权利和阶段门槛 |
| [本地 AI 安全与 L2 设计稿](docs/superpowers/specs/2026-12-09-local-ai-content-safety-and-l2-review-design.md) | 历史决策和拒绝屏障的设计背景 |
| [决策记录](docs/decisions/README.md) | 已作出的架构决策与待决事项 |
| [本地凭据风险记录](docs/security-notes.md) | 凭据边界和需要人工处理的风险 |
| [AI 工作交接](.ai/HANDOFF.md) | 当前本地工作树快照与下一步 |
| [项目 Skills](.agents/skills/) | 仓库专用 Agent 工作指引 |
| [历史文档索引](docs/history/README.md) | 已归档的逐日验证、路线图和交接原文 |

## 维护约定

- 代码、测试、配置和 CI 是实现事实来源；文档中的日期快照不自动代表当前状态。
- 状态标签使用 `已实现`、`部分实现`、`计划`、`未知`、`已验证`、`未验证`、`已废弃`。
- 代码或行为改变时更新对应的权威文档；验证记录写入[开发与验证](docs/development.md)，阶段状态写入[路线图](docs/roadmap.md)。
- 历史记录只追加到明确的历史文档；不要把逐日工作日志重新堆入当前指南。
