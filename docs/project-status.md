# 项目现状

本页只记录当前代码、仓库配置和明确标注日期的数据状态。历史验证明细见[历史文档索引](history/README.md)。

## 2026-12-09 local v2 工作流续办

- `已实现` verified local bundle 计划入口绑定 bundle set 与 AI bundle 身份；review/approval 和执行预检复核当前 bundle/edition lineage。`local-bundle-translation-run` 及会话中的 local 计划分流已接入现有执行器，并在单独确认后才加载 profile/启动 Provider。
- `已验证` local v2 bundle 的来源正文改变、AI bundle 缺话和 AI 派生 edition 文件过期均由专属负向测试覆盖；本地 loopback E2E 覆盖计划、review、approval 至 mock pipeline。
- `部分实现` CLI 预检、stale plan 拒绝、episode ID 选择及确认门禁有定向回归。续办已修复选话执行与全书摘要复验的范围冲突。两话 E2E 通过真实 `TranslationPipeline` 连接 loopback，覆盖缺知识拒绝、只写所选一话的草稿和 TM、同范围恢复。当前 local bundle CLI 只接受 `ready_for_review`；已有目标译文会阻止从该入口继续其他待处理话目。Windows 行模式 TTY 已验证至取消。确认后 TTY 执行和独立日中格式验收仍待完成。
- `未验证` AI 已对四话原文及双版本作探索性检查，并做过非秘密 profile 元数据诊断；这不验证授权效力、凭据、连通性、实际模型、配额、价格、中文质量或读者呈现。AI 阅读过 reviewer-only 指南，因此不属于盲审。用户决定金额预算上限暂不设置；其他门禁继续适用。
- `未验证` 真实 Provider 翻译。当前专项 E2E 请求全部访问本机 mock，知识及审核数据均为合成夹具。此前调用对账按用户要求不在范围内。
- `TTY smoke 边界` 使用忽略区计划和临时 synthetic review/receipt/config；review pass 值仅供流程冒烟，不能作为内容审核或审批证据。取消后 CLI 报告 Provider 未被调用。
- `试点知识门禁` 当前忽略区作品尚无已审核知识。runner 在全书摘要缺失或失效时返回 `full_book_knowledge_required`。已审核 glossary 与所选话的 chapter knowledge 由流水线验证。试点输入与负责人见[本地来源方案](local-source-bundle-plan.md#试点验收输入)。
- `配置诊断` 当前 profile schema v14 结构有效但代码已支持 v15；JYQF generation tokenizer 标为 approximate，JOJO review tokenizer 兼容性 unknown，精确 tokenizer selector 没有匹配项。显式允许 approximate 后，知识职责绑定登记并完成本地预算预检；此结果不验证服务端能力。两个 active pool 均声明三类书籍数据 grants；其效力、服务端映射、费用和 quota 未验证。用户已明确金额预算上限暂不设置。
- `外部 route 风险` Google 官方将 Gemini API Free Tier 标为内容可用于产品改进，Paid Tier 标为不用于产品改进；Google Cloud Gemini Platform 的 Gemini 3.6 Flash 对新/不活跃项目已于 2026-11-19 阻断、既有活跃项目将于 2027-01-28 停用，但 Gemini API 可能另行继续。JYQF slot 的 `Gemini-Free` 名称不能证明接收方、上游或计费层；配置所有者必须确认该 route 实际适用条款与生命周期，未确认前不得将其当作可接受的外发路径。官方材料及 OpenAI 对照见[模型与 API 配置](model-provider-configuration-plan.md#2026-12-09-官方资料交叉核对)。
- `本地 endpoint 分类` 2026-12-09 secret-free diagnostics 将 `KNOWLEDGE_MODEL`、`KNOWLEDGE_REVIEW_MODEL`、`FINAL_REVIEW_MODEL` 归类为自定义/中转 host，而非 Google/OpenAI 官方 host；没有打印 host、URL 或凭据，也未联网。只能据此确认本机配置目标类别，实际最终接收方仍未知。
- `知识预算预检` 2026-12-09 本地只读计划覆盖 4 话/169 段，按近似 tokenizer 估计 29,895 input tokens、1 批次、最低 1 次 Provider call；没有调用、写文件或价格数据。安全余量、message overhead 等参数是规划输入，不是远端保证。详见[本地来源方案](local-source-bundle-plan.md#试点操作边界与待确认)。
- `已验证` 当前工作区全量单测为 1,835 项，其中 1,824 通过、11 跳过。全量 loopback E2E 8 项通过。当前四话试点的双版本校验和只读计划预检通过，试点知识仍缺失。命令和边界见[开发与验证](development.md#2026-12-09-项目自检续验)。

## 2026-12-08 文档复核

- `部分实现` 当前工作区 HEAD 为 `744d5dd`；本轮开始时工作区无未提交的非忽略项。检查范围和阶段差距见[路线图复核](audits/2026-12-08-workflow-gap-assessment.md)。
- `已实现` 全书综合请求使用逐项候选与 evidence 关联；AI edition 计划审批校验当前完整内容审核摘要；终审配置检查与生成职责的 endpoint/model 区分，终审调用关闭 fallback。这些是代码契约，不证明候选语义正确、审核者身份或真实服务独立性。
- `部分实现` 现有路线图中 K5-1 至 K5-4 的代码路径已建立，K5-4 有截至 2026-12-02 的作品级历史验证；K5-5 的当前作品数据与审批状态未在本轮读取，不能据此判定试点完成。
- `未验证` 本轮未运行单元测试、mock E2E、真实 Provider、作品级检查或部署；此前测试和 CI 结果均为对应日期及提交的历史证据。

## 产品与交付

- `已实现` 项目以本地 Python CLI 为入口：`run_translator.py` 将交互路由交给 `translator_cli.py`；旧式脚本入口仍用于批处理、采集、审核和发布。
- `已实现` 仓库包含来源版本化、AI/人读版检查、翻译计划与哈希绑定审批、翻译流水线、TM/知识治理，以及离线评测工具。
- `未验证` 当前没有发现 Web 应用、应用安装包、容器编排或云平台部署清单。仓库 CI 在 Ubuntu 与 Windows 上运行 Python 3.14 测试；这不构成生产部署。
- `未知` 真实 Provider endpoint、上游模型映射、账号额度、费用、真实作品质量和线上可用性均未由本轮验证。

## 代码与配置基线

- `依赖` Python 直接依赖列于 `requirements.txt`。当前没有 `pyproject.toml`、安装包配置或依赖锁文件；无版本约束的依赖可能在不同安装时间解析为不同版本。
- `运行时` 本次工作区使用 Python 3.14.7。Windows 本地 `.venv` 中 `pip check` 通过；实际包版本和完整验证写入[开发与验证](development.md)。
- `CI` `.github/workflows/tests.yml` 在 `ubuntu-latest` 与 `windows-latest`、Python 3.14 上安装 requirements、执行 `pip check`、单元测试和本机 loopback mock E2E。
- `数据` `projects/`、个人 profile、凭据、书籍原文和译文不属于可提交的通用代码基线。仓库测试使用合成数据或 loopback mock。

## 作品级工作流状态

- `已验证（截至 2026-12-02）` 历史记录显示 K5-4 reviewed 知识发布通过 create-only 发布门禁，并通过来源 bundle 绑定的只读运行时加载。
- `未知（最后记录于 2026-12-02）` 当时的 K5-5 全书内容审阅因一项阻断决定停止；AI 与人读版审阅各有一项 `fail`，现有审批回执绑定较早的 review 摘要。该状态没有在本轮读取作品目录或重新核验，不能据此断言数据仍相同。
- `未验证` 本轮没有读取章节正文、重跑作品级 review、生成审批回执、启动翻译 run 或发送 Provider 请求。
- `需要人类决策` 若继续该作品工作流，先在本地审核当前 review 和审批摘要；处理阻断项并完成内容审阅后，再由负责人员确认是否启动新的外部请求。

## 2026-12-08 本地来源适配

- `已验证` 新增 local catalog schema v2 读取和验证，保留本地 v1 导入及 Kakuyomu v3 目录验证。忽略区样本在新 `SourceArchive-v3` 导入 4/4 话目；目录副本 SHA-256 为 `0aad64ca485a2338c7f8e9b5c2377d375a0ad37aa482849a07d729bbefa8f2ab`。
- `已验证` 四话 `normalized_source` 物化后生成 2 章/4 话 AI 与人读版本；只读 edition validator 返回 `verified`。来源 manifest 13/13 文件摘要通过。全书 bundle loader 返回 `verified`、`source_type=local`、4 话，完整性范围为冻结的本地目录。
- `部分实现` 当时 local v2 bundle loader 和知识规划的合成 tokenizer 结构测试通过；本地 mock E2E 尚未覆盖 local v2 bundle-backed plan/approval。
- `未验证` 当时人工日中审校、ruby/旁点与排版人工抽查、真实 Provider 和发布验收未完成。原始试点文件和 v3 派生产物留在 `.gitignore` 覆盖的 `projects/`。
- `需要人类决策` 当时 L4 入口形态尚待选择；用户于 2026-12-09 选择 B，最新实现状态见本页顶部和[本地来源方案](local-source-bundle-plan.md)。
- `已验证` 本轮最终 64 项定向测试通过；完整测试和 loopback E2E 的最新结果见[开发与验证](development.md)。

## 当前可靠性边界

- 结构校验、SHA-256 绑定、来源 lineage 和合成测试能验证本地数据契约，不能证明语义正确、审阅者身份或外部服务行为。
- Provider 可用性与数据类别授权分别检查；具体 route、endpoint、来源和数据类别必须按[模型与 API 配置](model-provider-configuration-plan.md)核对。
- `部分实现` 负责人于 2026-12-09 批准纯本地 AI 分类和 AI-first L2 设计。`outbound_content_safety.py` 已接入登记的 Provider 请求、底层 HTTP 传输和七类本地发布入口；缺少合格分类器时生产请求与发布均 fail-closed。当前没有模型、语义分类或 bundle-bound `allow` 回执，因此这只是拒绝屏障，不是已完成的本地 AI 分类器。
- `未验证` 隔离本地 AI L2 reviewer、模型与策略资格、操作系统出站网络/文件隔离尚未实现或验证；AI reviewer 入口在非合成测试运行中拒绝启动，不签发 `ai_l2_pass`。拒绝路径验证完成前不得启动真实内容处理。Provider 返回后的拒绝行为不替代发送前检查，详见[安全设计](superpowers/specs/2026-12-09-local-ai-content-safety-and-l2-review-design.md)。
- 依赖版本未锁定。Windows 本地通过不代表 Ubuntu Secret Service、终端差异或所有依赖解析组合均通过。

## 权威信息源

| 信息 | 来源 |
| --- | --- |
| 模块与数据流 | [架构与边界](architecture.md)、当前 Python 源码 |
| 翻译阶段和审核门禁 | [翻译流程](translation-workflow.md)、相关测试 |
| 知识 evidence 与发布 | [知识库治理](knowledge-governance.md)、`knowledge_evidence_scope.py`、`story_summary_review.py` |
| 环境与验证 | [开发与验证](development.md)、`.github/workflows/tests.yml` |
| 阶段和验收 | [路线图](roadmap.md) |
| 历史断点 | [历史文档索引](history/README.md)；历史内容不是当前状态证明 |
| 本次项目自检 | [2026-12-07 项目自检](audits/2026-12-07-project-self-check.md) |
| 本次差距分析 | [2026-12-08 路线图复核](audits/2026-12-08-workflow-gap-assessment.md) |
| 本次项目自检 | [2026-12-09 项目自检](audits/2026-12-09-project-self-check.md) |
