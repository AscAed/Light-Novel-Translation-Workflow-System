# AI 轻小说翻译工作流

## 当前摘要（2026-12-24）

- `产品` 本地 Python CLI，支持来源与版本管理、知识和翻译记忆、翻译计划审批、翻译及审核流程。代码边界见[架构与边界](docs/architecture.md)。
- `最近验证代码基线` `a95de8d`；`requirements.txt` 将 `tokenizers` 限定到兼容的 0.x API，local bundle 的 `SOURCE_MAP.json` 拼接保留 Windows/POSIX 路径风格。全量单测 2,017 项（11 跳过、0 失败）；GitHub Actions run `51605336681` 的 Ubuntu/Windows 单测与 loopback E2E 均通过。本地 loopback E2E 在 `b0859f4` 已通过；最终跨平台 E2E 结果见该 CI run。结果只证明 synthetic/loopback 行为，不证明 API L2 qualification 或真实 route。详见[开发记录](docs/development.md#2026-12-24-a95de8d-最终路径修复与双平台-ci)。
- `状态` 代码与合成测试覆盖多个工作流；API L2 config v3 已绑定并冻结当前 profile/routes，strict dry-run 与本机 proxy/TLS 检查通过。实际 API 能力、held-out 材料和资格仍未确认；冻结配置不授权新批次外发。作品级知识发布和翻译审批状态只在[项目现状](docs/project-status.md)注明的最后核验日期成立，未在本轮重读项目数据。
- `本地来源` local v2 已接入归档、双版本、verified bundle、计划/审批及按话执行。仅使用 API；沿用已批准的 API Pool grants，由 AI adjudicate taxonomy、labels、thresholds 与质量；API 发送和 reviewer gate 的实施方向已批准。S2 permit A 核心、route-bound API L2 reviewer/adjudicator、packet v3 API generator、packet-bound review context、whole-packet independence audit，以及 key/evaluation/report/receipt digest binding 已实现。Adjudication request/result v4 绑定逐 case position-anchor；reviewer partial-sidecar 和最终 key create-race 恢复缺陷均已修复。runner 41 项、十模块 synthetic/loopback 391 项通过。v4 run2 的 reviewer 3/4 sidecars 有效、9 intents 消耗；之后另一次获批 synthetic calibration 仅 1/4 sidecars 有效，第二个 response 被拒、后两 case 未发送，7 intents 消耗。两次失败 response 均未保存，具体字段未知且不重放。qualification、production issuer 与真实内容验收未完成，生产门禁保持 fail-closed。详见[路线图](docs/roadmap.md#2026-12-24-当前路线图判断)。
- `历史 v3 API route smoke` 使用现有 API Pool route/grants；generation、整包 independence audit 和 blind adjudication 已响应，但 key 因本地位置 anchor 合同错误被拒，五个 intent 不可重放。此后获批的 v4 校准已到 reviewer 阶段，当前结果见下一条状态。
- `当前验证` 当前 checkout 全量单测为 2,017 项、11 项跳过、0 失败；PR #72 的 Ubuntu/Windows Python 3.14 单测与 loopback E2E 均通过。二者只使用 synthetic/loopback 环境，不证明真实 route 或 API L2 qualification。早期失败及修复依据见[开发记录](docs/development.md#2026-12-24-a95de8d-最终路径修复与双平台-ci)；`d418ec7` 的结果是独立历史快照，见[自检续审](docs/audits/2026-12-24-project-self-check-continuation.md)。
- `当前断点` 最新获批 calibration 完成 generation/audit/key；reviewer 1/4 sidecars 有效，第二个 response 被拒、后两 case 未发送，7 个 intents 全部消耗且不可重放。失败 response 未保存，字段待确认；拒绝、无效结果不落盘、不重放、并发 at-most-once 和 partial-sidecar 恢复已有 loopback 回归，本轮 79 项通过。更早的 v4 run2 为 3/4 sidecars、9 个已消耗 intents。本地 qualification config v3 artifact 已冻结，但完整 held-out reviewer results、one-shot qualification 和 production workflow issuer 接线未完成；生产门禁仍 fail-closed。任何新 API batch 须重新明确授权。
- `部署` 仓库包含 Windows/Ubuntu Python CI；未发现应用打包或线上部署配置。CI 和 mock 测试不能证明真实 Provider、服务账户、质量或生产部署可用。
- `数据边界` Provider 外发由已授权 API Pool 类别 grants、route、来源与 payload-bound permit 共同约束；route 仍须技术核实。不得把传输确认、模型目录匹配或本地 mock 测试当作作品数据授权。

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
| [2026-12-10 项目自检](docs/audits/2026-12-10-project-self-check.md) | 自检、API-only 路线差距、方案取舍及未解决门槛 |
| [2026-12-24 API L2 资格路线差距审计](docs/audits/2026-12-24-api-l2-qualification-roadmap-review.md) | 当前 HEAD 的路线图位置、缺口、部署能力与分阶段后续行动 |
| [2026-12-24 自检续审](docs/audits/2026-12-24-project-self-check-continuation.md) | `d418ec7` 混合工作树上的单测/E2E 记录与 API qualification 门槛；非当前 HEAD 复验 |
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
