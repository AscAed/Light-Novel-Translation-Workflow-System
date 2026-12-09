# 路线图

本页维护当前阶段、前置依赖和验收条件。具体代码行为见[架构与边界](architecture.md)；已发生的阶段证据见[历史文档区](history/README.md)。

2026-12-08 历史判断见[路线图复核](audits/2026-12-08-workflow-gap-assessment.md)；当前基线、缺口与方案比较见[2026-12-09 路线差距复核](audits/2026-12-09-roadmap-gap-assessment.md)。local v2 具体实施结果以[本地来源方案](local-source-bundle-plan.md)及[开发与验证](development.md)为准；历史作品状态不自动续用。

## R0：仓库可靠性与维护入口

- `部分实现` 本地 CLI、Windows/Ubuntu Python 3.14 CI、单元测试和 loopback mock E2E 已建立。
- `已验证` 本轮修复摘要合成 provenance 与审核器 schema 不匹配，并为可续审 review 文件增加跨进程写锁。
- `部分实现` 历史全量验证结果见[开发与验证](development.md)；依赖锁定与打包策略尚未决定。
- 完成条件：本轮改动的单元和 E2E 通过；文档链接可解析；工作区差异经审查后提交。

## K5：全书知识工作流

| 阶段 | 状态 | 完成条件 |
| --- | --- | --- |
| K5-1 预算与来源预检 | `已实现` | bundle、tokenizer、来源版本及预算约束在生成前通过验证 |
| K5-2 抽取与综合契约 | `已实现` | 请求、候选 lineage、evidence、checkpoint 和恢复契约一致 |
| K5-3 候选审核 | `已实现` | glossary/summary 决定绑定当前候选摘要和 evidence |
| K5-4 reviewed 发布 | `已验证（截至 2026-12-02）` | create-only 发布及 bundle 绑定的运行时加载通过 |
| K5-5 实际翻译与人工验收 | `未知（最后记录于 2026-12-02 为阻断）` | 当前计划完成内容审阅、有效审批；再做受控翻译、质量复核和人工验收 |

K5-5 的作品级状态本轮未从本地作品数据重新验证。不得把历史 `pass` 项、旧审批回执或合成测试当作当前完整批准。继续前需本地核对阻断项与当前 review 摘要，并由负责人决定后续材料和请求是否获准。

## 本地来源与原创试点

`部分实现` 首轮原创四话已通过 local v2 导入、双版本只读校验、全书 bundle 导出和 loader 验证。来源变更、缺话和派生产物过期的拒绝回归已完成。L4 方案 B 接通了计划、review/approval 和执行入口。两话合成 E2E 通过本机 mock 验证缺全书摘要拒绝、单话草稿和 TM、同范围恢复，以及第一话发布后续跑第二话。Windows 行模式 TTY 实测到确认取消。Provider 和发布路径已接入拒绝式门禁。现有 JYQF/JOJO API 固定合成探测均未成功完成。API route、bundle-bound `allow` 回执和 L2 资格待完成。设计和验收证据见[本地来源接入正式 Bundle 方案](local-source-bundle-plan.md)和[开发与验证](development.md)。

阶段顺序与当前状态为：L0 基线 `已验证` → L1 本地目录契约 `已验证` → L2 双版本 `部分实现` → L3 bundle `已验证` → L4 下游闭环 `部分实现` → L5 API 试点 `计划` → L6 双语质量与交付验收 `计划`。既有 AI 探索性审阅曾接触参考答案，不是 L2 验收。此前本地 AI L2 设计是历史方案；当前 API reviewer 的 schema、rubric、开发/留出评测与资格尚未完成。2026-12-09 的本地知识预算预检以 approximate tokenizer 估得 29,895 input tokens、1 批次、最低 1 次 Provider call，无价格输入且未调用/写文件。JYQF/JOJO 的真实 endpoint 接收方、上游及计费层未确认，须由配置所有者核实。金额预算上限暂不设置；真实服务能力和授权效力未验证，作品来源、审核、知识和请求门禁仍须核实。历史作品调用对账按用户要求不纳入；本轮固定合成 API 探测结果见[开发与验证](development.md#2026-12-09-api-路线复验)。

## 统一 CLI/TUI

- `部分实现` 统一入口支持菜单/行模式、命令路由、本地来源和 edition 检查、知识/TM 预检、翻译计划审阅与 API profile 配置。
- `已实现` full-content review 能续审并保存逐项决定；审批入口校验当前 review 和计划摘要。
- `未验证` Linux TTY、Secret Service 和真实 Provider 路径没有由本轮验证。
- 完成条件：跨平台交互验收、无意外数据覆盖、实际调用仍按来源与类别授权门禁执行。

## 发布与质量评测

- `部分实现` 离线评测工具、来源归档和 EPUB candidate 原型存在。
- `计划` 完成 API reviewer 的 development/held-out 质量门槛、实际 consumer 验收和格式抽查；不确定/冲突项升级人工。
- 完成条件：数据权利和 route 明确、成本/质量记录可追溯、AI reviewer 通过已知限制验证，人工异常处理和失败回退完成。

## 部署

- `未知` 仓库没有应用打包或线上部署描述。
- 若目标转为可安装产品或服务，先单独决定打包方式、配置/凭据管理、数据存储和运行支持矩阵；不要从 CI 通过推断部署就绪。

## 下一步：小批次推进

2026-12-09 负责人决定使用 API 调用。下表记录当前路线。原本地推理设计和本机盘点作为历史记录保留。

| 阶段 | 任务与依赖 | 交付物与验收标准 | 验证方法与主要风险 |
| --- | --- | --- |
| S0 工作区基线 | `已验证` 核对当前 checkout、目录、计划、工具与 route，不读取密钥。 | 项目现状及非秘密配置报告与 HEAD/工作树一致。 | `git status`、本地 diagnostics、定向源码检查。profile grant 不代表接收方或合同授权。 |
| S1 API 探测 | `部分实现` 固定合成探针已接通。JYQF 有截断/超时，JOJO Responses 返回 HTTP 404。先核对服务端记录与 route 配置，再决定是否重测。 | 单次 HTTPS 合成探针须返回可解析完整响应、匹配固定 marker，并报告 usage 或明确未提供。 | 单测覆盖请求体、传输和失败路径；对账 usage 后才重试。未知超时状态有重复计费风险。 |
| S2 首次外发与许可 | `计划` 配置所有者确认首次审核、最终接收方和数据授权；决定符合 API-only 路线的发送前审查策略；实现许可绑定 bundle、策略、route 与最终 payload。 | 不依赖本地 AI；payload、来源或审批变化时许可失效；回执不能重放或 fallback；未许可发送/发布继续拒绝。 | 以篡改、重放、取消和各入口拒绝回归验证。自定义 route 上游未知会使外发范围不明；当前 L2 入口仍要求合格本地 reviewer，需经审查改为 API reviewer 路径。 |
| S3 API L2 资格 | `部分实现` S3a schema/scorer 已完成，负责人选择方案 B；待核准 taxonomy 草案见[API L2 taxonomy v1](evaluation/api-l2-finding-taxonomy-v1-draft.md)。具体 code、日中 rubric、严重错误标准和人工升级仍待质量验收。独立核验 development/held-out 金标。现有通用 answer key 含 held-out 标签且在仓库可见，key 声明标签未获独立验证；没有独立、隔离的确认性 held-out 金标。依赖 route 可用性及 S2 数据处理条件。 | 答案键不得进入请求；taxonomy 与 development 标签经独立审核并冻结后，held-out 使用独立保管的金标且只评一次；报告严重项召回、正常误报、弃权/升级和格式维度。 | 先以协议单测和本地 development fixtures 验证输出解析/计分；确认接收方及授权后才调用合成 development；冻结实现与门槛后才评 held-out。金标未独立核验/隔离、route 未通或授权不明时不得报告资格。 |
| S4 local v2 续跑 | `已验证` 合成验收已通过。CLI 和 runner 依赖同一 bundle、有效审批和全书知识。 | 既有发布字节不变，篡改被拒绝，只有显式选中的未发布话目进入草稿。 | 两话 loopback E2E 覆盖上述条件。Windows `--line-mode` 交互终端实际输入 `yes` 后，第二话进入 `review_pending`。[S4 验收证据](local-source-bundle-plan.md#s4-受限续跑验收) |
| S5 真实试点 | `计划` S2/S3 完成后复核接收方/授权、模型/tokenizer、额度/费用，准备 bundle 绑定且已审核的知识。 | 分话记录来源、审批、usage、费用、错误与质量；首话验收后才决定第二话。金额 cap 暂不设置。 | 先 plan-only 和 TTY 确认测试，再按单话执行。未知请求状态不能自动重发，实际费用取决于服务端。 |
| S6 交付验收 | `计划` S5 候选完成要求的审核后，检查译文、EPUB candidate 和目标阅读器。 | 记录忠实、漏译、增译、术语、版式和人工仲裁；样本不足则限定结论。 | 双语审核表和目标阅读器实测；mock 与源码检查不能证明真实呈现。 |

S3 当前由不依赖外部信息的 S3a 本地契约、等待 route/许可的 S3b 准入、获准后的 S3c development 校准、独立金标与冻结评测器就绪后的 S3d held-out 确认组成。S3a 已新增带 split tag 的 development-only 本地 parser/scorer，但 taxonomy coverage 不完整、无 severe 标签、rubric/阈值仍待核定，且无 API 输出。项目的初始严重度定义与 severe-zero 样本门槛见[评测计划](translation-system-evaluation-plan.md#评分与通过门槛)；当前 taxonomy 对照和 held-out 隔离设计边界见[API L2 评测契约](model-provider-configuration-plan.md#api-l2-资格评测契约计划)。已有 [Gemini 合成评审工具](../scripts/evaluate_gemini_quality_calibration.py)只分析人工 reviewer 表，`gemini_quality_calibration.py` 加载 development 专用 key，未实现 API 输出或 held-out 确认性评估。`tests/fixtures/gemini_quality_calibration/` 中通用 `answer-key.json` 含仓库可见 held-out 标签，且声明标签未经独立 reviewer 验证；它不能作为隔离的确认性 held-out 金标。路线差距复核仍见[项目审计](audits/2026-12-09-roadmap-gap-assessment.md)。过去调用的对账按用户要求不在本次范围内。产品化、安装包及云服务在实际需求出现后单独立项。

API-only 安全门禁与正式 L2 reviewer 的方案选项及推荐见[待决技术方案](decisions/README.md#api-only-发送门禁与-l2-reviewer需要人类决策)。正式 reviewer 接入须完成人类决策和 S1/S2/S3 前置条件，当前生产门禁仍为 fail-closed。
