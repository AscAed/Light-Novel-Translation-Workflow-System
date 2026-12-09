# 本地来源接入正式 Bundle 方案

> 状态 `部分实现`。L0/L1 已完成。L2 双版本通过结构检查；本地 AI 日中 reviewer 设计已批准，但模型、OS 隔离与质量资格尚未实现，低置信/冲突时升级人工。L3 bundle 完整性与 freshness 回归已补。L4 已用合成计划和已审核知识夹具，通过 runner 与真实流水线连接本机 mock，验证选话草稿和恢复。Windows TTY 实测到确认取消。真实 Provider 翻译仍被 fail-closed 屏障拒绝且未验证。

## 目标与现状

目标是在保持现有平台来源校验的前提下，让用户导入的本地作品经过来源归档、AI/人读双版本、正式全书 bundle、知识治理、单话翻译和审核发布。首个验证对象是本机忽略目录 `projects/synthetic-lantern/` 的原创两章四话；它不是公开平台实时采集的证据，也不代表自然创作长篇的质量。

2026-12-08 的本地准备记录显示四话已通过本地来源导入并物化，`SourceArchive-v2` 的 12 个文件通过摘要核验。此前保留的 `SourceArchive` 是不同草稿快照，不与 v2 混用。原文、评审参考尚未完成独立日中审阅和冻结；单独的 ruby/旁点转换检查不等于完整双版本验收。文件未纳入仓库，其他工作区可能不存在；实施前复核本机版本与摘要。

2026-12-08 本轮新增 `SourceInput/catalog-v2.json` 和忽略区 `SourceArchive-v3`、`HumanEdition-v3`、`RAWs_AI-v3`。旧 v1 catalog、`SourceArchive` 和 `SourceArchive-v2` 均保留。导入 4/4 话目，物化 4 个字节保真的 `normalized_source`，生成 2 章/4 话双版本；edition validator 返回 `verified`，13/13 source-manifest 文件摘要通过，正式 bundle loader 返回 `verified`、`source_type=local`、4 话。bundle 的本地完整性仅指向冻结目录，不声称公开平台或自然作品全书完整。文件仍在 Git 忽略区，其他工作区不可据此假定有相同材料。

当前缺口可由代码交叉定位：

| 环节 | 当前边界 | 缺口 |
| --- | --- | --- |
| 本地导入 | [本地来源入口](../scripts/ingest_local_sources.py)保留 v1 并接受显式 local v2，v2 绑定作品元数据、章节分组和相对来源路径；归档会 create-only 保存目录副本。 | v1 不含 bundle 所需作品元数据，须使用 local v2。 |
| 双版本 | [source_editions.py](../source_editions.py)和统一目录读取层支持 local v2；物化仍须先调用既有 [materialize CLI](../scripts/materialize_source_markdown.py)。 | 样本自动校验已通过，完整内容仍需人工抽查 ruby、旁点、标题和换行。 |
| 全书 bundle | [book_bundles.py](../book_bundles.py)保留 Kakuyomu v3 校验，并支持显式 local v2、冻结目录完整性和统一 verified loader。 | 本地成功样本已生成并加载；local catalog、来源正文、缺话和 AI 派生产物过期均有拒绝回归。 |
| 下游入口 | 知识规划、抽取、审核、provenance 和元数据入口调用已验证 bundle loader。`local-bundle-translation-run` 与会话中绑定 local bundle 计划的 `translation-run` 经 plan-only 重验、完整 review/receipt 验证和单独确认后，向 runner 传递获批计划。local 分支跳过平台采集，并恢复非数字 episode ID 映射。 | 全书 plan、review/receipt 和摘要覆盖整个 bundle。真实流水线在两话 loopback 测试中仅为所选一话写入草稿和 TM，run manifest 与 `run_scope.json` 绑定所选范围。确认后 TTY 执行及真实 Provider 仍待验。 |

## 选定设计与约束

1. 增加版本化本地目录契约，由来源类型明确区分本地与 Kakuyomu。保留 v1 本地导入读取能力；新契约显式包含作品标识、可用作品元数据、有序章节分组及每话标识、标题、位置和相对来源路径。缺失信息保持缺失，不制造作者、平台 URL 或公开话数。
2. 在来源边界将不同格式映射为统一、经过验证的目录视图；来源专有规则仍由各自适配器核验。本地完整性只表示相对于所冻结本地目录的覆盖完整，不声称与公开平台或某部真实作品全书一致。
3. 将本地作品元数据作为可追溯的来源 artifact，并绑定目录、checkpoint、归档版本和摘要。导出 AI/人读双版本与 bundle 时复核话目唯一性、顺序、分组、正文和元数据；任一来源改变后，旧派生产物不得作为当前版本使用。
4. 为包含本地来源的 bundle 定义显式版本和来源标识，并同步调整导出及 `load_verified_ai_book_bundle` 的验证；继续读取已支持的 Kakuyomu bundle，保留其平台特有验证。未知版本、缺失来源绑定、重复话目、章节不匹配或哈希不符均失败关闭。
5. 沿实际调用链处理知识计划、抽取、审核、发布、元数据及翻译入口的来源假设；复用既有审批、审核独立性、证据与 freshness 门禁，不通过兼容模式绕过。新来源数据进入既有正式流程前，须有对应的测试和可追溯结果。
6. 采用新版本目录和派生产物，保留旧归档及用户数据；迁移应可重复检查且不覆盖已有成果。若当前归档缺少必要元数据 artifact，以新快照或可追溯补充方式处理，不悄悄修改旧 manifest。

取舍：直接伪装成 Kakuyomu 数据虽可复用部分接口，却会错误宣称来源并破坏审计，因此不采用；另建完全独立的宽松翻译链无法证明正式 bundle 与审核门禁，亦不采用。来源无关的核心视图加来源专有验证需要调整多个消费者，但能保留版本与审核边界。

## 小步实施与验收

| 阶段 | 任务与依赖 | 完成证据 |
| --- | --- | --- |
| L0 基线 | `已验证` 核对 checkout、工作区、样本路径和摘要，检查 Python/依赖及已有测试入口。 | 2026-12-08 状态记录于 [handoff](../.ai/HANDOFF.md)；原始材料仅核对清单和 SHA-256。 |
| L1 本地契约 | `已验证` 定义 local v2，统一目录视图验证元数据、唯一路径、有序位置、章节完整覆盖；保留 v1 导入和 Kakuyomu v3。 | `tests.test_source_catalog`、本地导入和双版本/bundle 定向测试通过；归档保留目录字节及 SHA-256，拒绝冲突覆盖。 |
| L2 双版本 | `部分实现` 由统一目录视图生成 AI 与人读版，绑定索引和来源哈希。依赖 L1。 | 忽略区样本 2 章/4 话导出并经只读 validator 验证；隔离的本地 AI 日中/格式 reviewer 设计已批准，模型、隔离和资格评测未实现，疑难项按设计升级人工。 |
| L3 bundle | `已验证` 导出 raw、AI、人读 bundle，并用同一 verified loader 复核 local 来源。依赖 L2。 | 本机样本 loader 返回 `verified`、4 话；local catalog、来源正文改变、缺话和 AI 派生产物过期的拒绝回归通过。 |
| L4 下游闭环 | `部分实现` local v2 verified bundle 可派生计划，CLI 执行器复核 review、approval 与 bundle freshness，再沿现有 pipeline 契约运行。依赖 L3。 | 本地计划 4/4 来源通过结构验证，CLI 执行参数与确认门禁有回归。runner 用真实流水线和 loopback 验证全书知识绑定、单话草稿及同 run 恢复。Windows TTY 的计划预检及确认取消已实测。 |
| L5 真实试点 | `计划` AI 辅助审阅材料/配置并准备知识候选；配置所有者核实其有权确认的外发及运行条件。执行前必须具备绑定当前 bundle 的已审核全书 summary、chapter knowledge 与 glossary，再按既有门禁决定是否调用。依赖 L4 和[评测方案](translation-system-evaluation-plan.md#2026-12-08-原创短篇试点准备)。 | 用户决定金额预算上限不设置；按次记录可获得的 usage/费用，未知保持未知。逐步执行所选话目，复核后再决定后续范围并完成独立质量验收；此前调用记录对账按用户要求不在范围内。 |
| L6 质量及交付 | `计划` 双语评审已通过审核的话目，检查发布产物及 EPUB candidate，并在隔离副本验证预设错误、有限返工和恢复。 | 忠实、漏译、增译、术语、风格和格式问题分别记录；人力不足则标探索性，不宣称长篇或自然作品质量已验收。 |

L0–L4 的结构和合成验证适用于当前本地 CLI 与仓库测试条件；Windows/Ubuntu 的 CI 与 loopback 记录不是 Provider 可用或真实翻译通过的证明。真实运行还依赖实际凭据、网络、服务能力、tokenizer、审核人员和运行门禁。仓库没有已核实的线上部署能力；本计划不依赖新建云服务或部署配置。

## L4 方案决策

- **选项 A：** 延用通用项目模式，由操作者从 verified local bundle 准备显式 `CHAPTER_MAP`，继续使用现有 plan/review/pipeline 工具。优点是改动最少；缺点是映射需要人工维护，bundle 与审批计划之间没有统一的自动绑定入口。适合一次性本地试验或已有受控映射的项目。
- **选项 B：** 增加 local bundle-backed 的 plan-only/approval 适配入口，复用现有翻译计划、review、approval 和 pipeline 契约。优点是来源映射从 verified bundle 派生并由现有门禁复核；缺点是要定义新 CLI 的接口并补端到端测试。适合反复运行本地来源并要求每次计划都绑定当前 bundle 的工作流。
- **已选 B：** 2026-12-09 用户选择从 verified local bundle 派生计划并复用 review/approval 门禁。实现保存在 `local_bundle_translation_plan.py`、`translator_cli.py` 和相关 approval 校验中；计划生成不调用 Provider。
- 当前实现将 verified bundle 身份纳入计划摘要，review 创建和审批时重载 bundle/edition lineage。CLI 在 profile 加载前重验当前计划、review 和 receipt，并要求单独确认；runner 再次验证 catalog、bundle 身份和计划摘要。正式执行路径跳过 Kakuyomu 来源采集，恢复计划里的 local 映射并继续现有知识/run/freshness/pipeline 门禁。
- `续跑限制` local bundle CLI 的计划预检目前只接受 `ready_for_review`。任一目标译文存在时，重建计划会包含 `translation_target_exists` 并转为 `blocked`，该入口因此拒绝执行，即使计划中的其他话目尚无目标译文。通用 Kakuyomu runner 和 approval verifier 有目标已存在时的受限恢复分支，但 local bundle CLI 没有接通；当前不允许借此绕开整体内容安全门槛。只有在内容安全拒绝屏障、分类许可、L2 资格和对应回归均完成后，才评估安全续跑设计。
- mock CLI 覆盖预检、审批、stale 拒绝、episode 范围参数和取消确认。runner E2E 让获批的两话合成计划直接经过真实 `TranslationPipeline`，校验两话全书摘要，生成一话草稿及 TM provenance，并在恢复时复用原 run。Windows 行模式 TTY 选择 `ep01,ep02` 并显示 2/4 话，输入 `no` 后返回菜单。确认后 TTY 执行、真实 Provider、作品质量及评审者验收待验证。验证命令见[开发与验证](development.md#2026-12-09-local-bundle-选话执行续验)。

## 试点操作边界与待确认

- 既有 AI 探索性审阅曾查看 `ReviewerOnly/`，不能作为独立 L2 评审或验收证据。未来 AI L2 reviewer 必须隔离该目录及答案材料；负责人已选择 AI 首审、低置信或冲突时升级人工，具体契约见[安全设计稿](superpowers/specs/2026-12-09-local-ai-content-safety-and-l2-review-design.md)。配置所有者对外发授权/接收方的确认与真实服务核验仍独立保留。
- 首轮使用用户已配置的 API 池及当前职责路由，首话和第二话复盘后再决定余下两话；不以两套生成模型做全流程对照。实际接收方、外发类别、用途、可用性和审核路由独立性须在调用前按现有门禁核实。
- 用户决定金额预算上限暂不设置；现有按次、token、安全、来源和审核门禁仍适用。价格、usage 和账单不可得时记录未知，不记为零。
- 2026-12-09 本地 profile 非秘密诊断显示 schema v14 结构有效但低于代码当前 v15；未执行迁移。JYQF `gemini-3.6-flash` 绑定初译、校对、返工、反思、风格、知识、标注和元数据翻译；JOJO `gpt-6.1-terra` 绑定知识审核与终审，profile fallback 为空。两个 pool grant 都声明 `source_text`、`translation_text`、`book_knowledge`；这些是本地配置授权声明，不是服务商或数据主体授权证明。当前 exact-capability route selector 返回空：JYQF tokenizer 状态为文件摘要匹配但兼容性 `approximate`，JOJO tokenizer 兼容性 `unknown`；能力来源均为未认证登记。JOJO 来源声明日期 2026-12-12 晚于当前日期 2026-12-09，须由配置所有者核实。诊断未读取凭据、联网或验证接收方、模型身份、配额、价格和远端能力。
- `官方资料交叉核对（2026-12-09）` Google Cloud Gemini 3.6 Flash 官方页列出与 JYQF 登记相同的 model ID、1,048,576 context 和 65,536 max output；这只能说明公开规格吻合，不能确认自定义 endpoint 上游。Google Cloud Gemini Platform 对新/不活跃项目自 2026-11-19 阻断该模型，既有活跃项目的停用日为 2027-01-28；官方脚注明确该日期针对 Gemini Platform，Gemini API 可能继续可用并适用独立条款。Google Gemini Developer API Standard Paid Tier 当前列 input/output `$0.75`/`$3.75` 每百万 token，2027-01-01 起调为 `$1.50`/`$7.50`；Free Tier 标为内容可用于改进产品、Paid Tier 标为不用于改进产品。若仅作 direct Google Standard Paid input-only 参考，29,895 个预估输入 token 约 `$0.0224`（2026-12-31 前）或 `$0.0448`（2027-01-01 起），不含输出/思考 token、重试、其他职责或近似 tokenizer 误差。由于 slot 名称和 OpenAI-compatible 协议不能证明真实上游/计费层，实际费用与原文处理条件仍待配置所有者确认。OpenAI 对 `gpt-6.1-terra` 的 Standard API 公开价是每百万 input `$1`、cached input `$0.05`、output `$5`；同样不能推断 JOJO route 的实际费用。官方价格、生命周期和本地决定门槛详见[模型与 API 配置](model-provider-configuration-plan.md#2026-12-09-官方资料交叉核对)。
- `本地 endpoint 归类（2026-12-09）` 项目 secret-free diagnostics 将 KNOWLEDGE_MODEL、KNOWLEDGE_REVIEW_MODEL、FINAL_REVIEW_MODEL 的配置目标归类为自定义/中转 host。诊断没有输出 host、URL 或凭据，也未联网；分类只说明配置目标不属于常见 Google/OpenAI 官方主机域名，不能证明上游供应商或最终接收方。详细诊断边界见[模型与 API 配置](model-provider-configuration-plan.md#2026-12-09-官方资料交叉核对)。
- 诊断还发现 Gemini Embedding 与 Decision 专用 binding 均配置了 `source_text` grant；是否由本次项目配置启用仍待确认。translation-run 确认提示会披露 Decision 可能接收正文及审核过的 TM 候选。
- 用户决定金额预算上限暂不设置。local `translation-run` 的确认摘要不提供费用估算；当前价格、token usage、账单与服务端限额未知。本地运行仍受既有请求/审核/来源门禁约束，不应把无金额上限表述为零成本。
- 当前忽略区 synthetic-lantern 项目不存在 `Knowledge/` 目录；runner 要求 bundle 全话覆盖的已审核 summary，且强制 reviewed chapter knowledge 与 glossary。未提供有效全书知识材料时返回 `full_book_knowledge_required`，不会创建 run 或调用 Provider。合成 E2E 覆盖了此拒绝门禁。AI 可准备候选内容，但不能替代有效的审核回执。
- `AI 辅助边界` 本轮已由 AI 检查本地四话材料、非秘密 API pool 路由/类别 grant/tokenizer/预算，并查询 Google Gemini 与 OpenAI 官方模型、生命周期、价格资料；具体证据见上文及[模型/API 配置说明](model-provider-configuration-plan.md#2026-12-09-官方资料交叉核对)。公开模型规格匹配不能认证中转 endpoint；若 JYQF 最终走 Google Gemini API Free Tier，官方价格页将该层标为内容可用于改进产品，须核实真实接收方和计费/处理层。现有 `scripts/plan_knowledge_extraction.py` 只做离线预检，候选抽取由 `scripts/auto_extract_knowledge.py --full-book` 调用配置的 Provider 知识模型。知识职责可在显式允许 approximate tokenizer 后绑定本地能力登记并通过离线预检；这不构成精确能力、授权或服务端验证。授权效力、接收方与能力来源仍待配置所有者确认，本轮没有生成或发布知识候选，也没有发送请求。前置条件满足后，仍须复用现有候选审核、人工/AI review 和发布回执门禁。
- `2026-12-09 离线知识预算预检` 使用当前已验证的 local v2 bundle 和本地 `KNOWLEDGE_MODEL` 登记，显式允许 `gemini-3.5-flash` tokenizer 近似估算 `gemini-3.6-flash`。报告为 4 话、169 段、7,175 输入字符、29,895 estimated input tokens、1 个 extraction batch、minimum 1 provider call；`provider_calls_made=0`、`files_written=0`、`source_text_included=false`。按用户决定未设金额 cap，也未配置价格，因此 `provider_cost_estimate=null`，不表示免费。估算参数为 100,000 字符上限、1,000,000 context、1,048,576 model input、65,536 output、65,536 safety margin、1,024 message overhead、最多 100 calls；字符、margin、overhead 和 call 上限是本次规划输入，不是服务端保证。能力登记 `source_kind=unknown`，profile schema v14；不证明模型身份、token 计数精度、请求容量、授权、接收方或可用性。此预检仅证明当前本地 bundle 与登记可生成一份 approximate、无价格信息的计划，不批准真实抽取。
- 未发送 Provider 请求。此前两次 JYQF 调用对账按用户明确要求排除在本任务和试点前置项之外。
- 本计划不启用可选 Embedding/Decision 实验作为默认前置，也不改变其各自授权和评测门禁。公开作品的后续试验另核对当前作品版本、接收方和适用许可；旧试点记录不等于新批准。
- `内容安全前置` 本地 AI 分类和 AI-first L2 设计已于 2026-12-09 批准。Provider 请求、HTTP 传输及本地发布入口现有 fail-closed 拒绝屏障；尚无本地分类器、bundle-bound `allow` 回执或已合格 L2 模型，真实内容仍会被拒绝。后续分类器不自动联网，且不能替代 route/data grant。见[安全设计稿](superpowers/specs/2026-12-09-local-ai-content-safety-and-l2-review-design.md)。

## 2026-12-09 AI 辅助材料审阅

- `范围` 本地检查四话当前 `SourceInput`、`HumanEdition-v3` 与 `RAWs_AI-v3`，并读取评测者指南以理解预期歧义和格式范围；没有调用 Provider、外部工具或写入作品目录。由于审阅者看过 `ReviewerOnly/reviewer-guide.md`，本次属于有参考材料的探索性检查，不能作为后续隔离 AI L2、独立盲审或质量验收的证据。
- `结构与格式观察` 只读 `scripts/validate_source_editions.py` 返回 `verified`、4 话；catalog SHA-256 为 `0aad64ca485a2338c7f8e9b5c2377d375a0ad37aa482849a07d729bbefa8f2ab`，human index 为 `04178f75722b45f4f0caac976cf034215148e8e9bbfce12ce685960c659cd396`，AI index 为 `ce80fa5270c5091ed9d26d47f49c0a49e9aad4f1711f8b38885c63d63bf494df`。抽查可见 3 处 ruby 在人读版转为 HTML ruby、AI 版保留读音记法；第 4 话旁点转为 `text-emphasis` 标记。标题/话序一致，段落缩进按双版本规则分别保留和省略。未在目标阅读器中检查 HTML/CSS 的实际显示。
- `待 AI L2 复核` ep02 关于雨后鞋底附水的措辞读起来略不自然；ep02 至 ep03 灯回忆祖母雨伞来源的时间表达应对照原意核实；全篇“十分”的十分钟/充分/十个圆点双关有意不解答，但第 4 话的圆点解释是否显得牵强也需评估。以上是探索性阅读疑点，不是已确认缺陷；按已选流程由隔离 AI reviewer 首审，低置信、冲突或无法自动判断项再升级人工。
- `结论边界` 当前证据支持结构与派生格式校验通过；不支持日语自然度、剧情连贯、中文翻译质量或读者呈现已验收。作品仍是未冻结草稿。

## 试点验收输入

| 负责人 | 输入与验收 |
| --- | --- |
| 本地 AI L2 | 设计与安全门禁完成后，对冻结 bundle 的原文和候选译文做隔离日中评审，检查忠实度、遗漏/增译、自然度、术语、标题、ruby、旁点和换行；ReviewerOnly/答案材料不得进入 reviewer 上下文。将回执绑定 bundle/候选摘要。仅低置信、结果冲突及无法自动验证的阅读器呈现问题升级人工。 |
| 配置所有者 | 按生成、知识审核和终审职责提供已确认的接收方、上游与计费层、外发类别、用途及数据使用条件。核实 JOJO 的日期和 tokenizer 来源，明确 JYQF 的近似 tokenizer 是否适用于所选操作。凭据留在现有凭据存储中。 |
| 试点执行者 | 以上前置满足后，按现有流程准备并审批当前 bundle 的全书 summary 和 glossary，以及所选话的 chapter knowledge。确认完整计划 review 和回执有效后执行首话，记录 run ID、bundle/plan 摘要、可得 usage 与费用、最终审阅和读者呈现。 |
