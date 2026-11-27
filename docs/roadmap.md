# 路线图

## 2026-11-27 Windows HTTP 同意与当前验证边界

- `已实现` profile activation 校验完整 profile 的 URL 结构；公网 HTTP 同意针对当前 Provider 子进程环境中已分配职责/fallback routes，以及该操作实际加载的 Embedding route。未分配 pool slot 和未加载的 Embedding 不触发 HTTP 确认或凭据读取。生成环境包括全部已分配职责 routes，因此确认不一定只对应单个阶段的实际请求。
- `用户授权方式` 公网 HTTP 可以由用户对当前操作环境中的具体 endpoint 输入 `yes` 显式允许。该确认不扩大 Provider 数据类别 grant、模型来源资格、接收方授权，也不代表网络路径已加密或经过安全认证。
- `已验证` 本轮在 Windows/Python 3.14.7 checkout 重跑 `scripts/run_unit_tests.py` 和 loopback mock E2E runner，均退出码 0；全量 Python 编译、`run_translator.py --help`、`pip check` 与 `git diff --check` 通过。细分计数沿用同一工作树当前开发记录：单测 1,515 项、9 项能力跳过，E2E 7 项通过。
- `部署边界` CI 的 Windows/Ubuntu Python 3.14 job 只验证代码与本地 mock；仓库没有打包、Docker、服务或生产部署配置。未访问真实 Provider、用户 profile、Credential Manager 或书籍正文。
- `下一步` 补齐 R8b-1 尚未覆盖职责的 payload/grant/source/protocol/fallback 拒绝矩阵；G3 继续等待获准样本、独立标签/仲裁、接收用途授权、预算和预设质量门槛。

## 2026-11-27 Windows Provider action 凭据范围

- 本节记录 HTTP consent 修复前的 action 凭据范围快照。profile-wide consent 扫描问题已由本页顶部的活动 route 修复关闭。
- `已实现` runtime 可跳过当前 action 不使用的专用 Google Decision/Embedding 凭据；metadata、knowledge generation/review、AI translation review 使用 generation-only profile，TM Embedding candidate 使用 embedding-only profile。常规翻译配置保持可使用 D1/Embedding 的既有范围。
- `已验证` API runtime、CLI 和相关 knowledge/metadata 共 238 项定向测试通过，1 项 Windows 能力跳过；受影响 Python 文件编译及 `git diff --check` 通过。测试使用合成 profile/vault 与 mock loader。
- `历史限制` 本条记录的增量不延迟已分配 route 的密钥读取到单请求 preflight，也不改 schema、grants、凭据或网络行为；后续按 action 限定 HTTP consent 的结果见本页顶部。
- `下一步` 继续 R8b-1 逐 action payload/grant/source/protocol 拒绝矩阵；复杂模型职责等待业务触发规则，Gemini G3 等待获批数据、独立标签/仲裁、用途授权、预算和门槛。细节见[配置阶段方案](model-provider-configuration-plan.md#2026-11-27-windows-api-runtime-凭据范围)与[开发记录](development.md#2026-11-27-windows-provider-按-action-限定专用凭据)。

## 2026-11-27 API 配置矩阵续接

- `已验证` 当前 Windows 工作树整仓单测 1,491 项运行、9 项能力跳过、0 失败；mock E2E 7 项通过、0 失败。Embedding 相关扩大回归 155 项通过，均为本地/loopback 验证。
- `已核实` Chat Completions、Responses、Anthropic Messages、Google Interactions 已由统一生成 adapter 处理；Decision 1 与 Embedding 2 使用独立 Google SDK route。pipeline、终审/rework、知识与 metadata 执行入口各有 payload/preflight 路径。
- `已实现` Gemini Embedding 2 同步与异步输入现在先经 SDK `countTokens` 计数；超过 8,192 的 aggregate 会递归核验单项，超限或计数失败均不发送 embedding。没有自动切块。
- `已验证` 38 项 Embedding provider/batch 定向回归通过；SDK loopback 覆盖计数先于 embedding 请求和批任务 durable intent。真实 Google token endpoint 与费用/延迟未验证，额外计数请求可能增加开销。证据见[开发记录](development.md#2026-11-27-gemini-embedding-2-token-preflight)。
- `部分实现` R8b 全职责 payload × complexity × provider-source/protocol/fallback 矩阵尚未逐入口验收；尚无其他职责的复杂触发规则，不能凭空新增复杂模型职责。
- `下一步` 对照[阶段方案](model-provider-configuration-plan.md#2026-11-27-r8b-剩余职责矩阵与执行顺序)，补齐明确缺失的 route 拒绝/协议测试，再依证据修复。Gemini G3 继续等待获批样本、接收用途授权、独立标签/仲裁、预算和门槛。
- 详细证据：[开发验证记录](development.md#2026-11-27-api-route-矩阵复核与整仓验证)。

## 2026-11-27 Gemini D1 下游质量与 Embedding 输入边界复核

- `已实现` 当前整章 RAG query 使用单个 Embedding 内容项；Gemini Embedding 2 同步/异步路径已先调用 `countTokens`，单项超过 8,192 或计数不可用时失败关闭。仍不自动切块；Developer API 的 `truncated`/`auto_truncate` 字段限制见[最新预检记录](development.md#2026-11-27-gemini-embedding-2-token-preflight)。
- `已实现` D1 已在每个 query 的一次共享输入调用中评估多项 Noul；trial 可增加 Choice/Score。官方说明 typed questions 共享一次模型 forward pass。跨 query 合批不作为当前计划，除非端到端数据证明网络往返是瓶颈且有获准数据排除排序退化。
- `计划` G3 质量验收除匿名 TM 排序 gold set 外，若要声称最终译文变好，须比较同一候选池经 cosine/D1 排序后的配对输出并盲评。
- `未验证` 未调用真实 Google、未读项目文本或私有 profile。真实 token endpoint 对该请求的兼容性、整章输入是否会触及限制、实际调用延迟以及下游译文收益均未知。
- `下一步` 获准的 synthetic endpoint/层级与预算到位后验证真实 token 计数兼容性和开销；项目 G3 样本/标签/授权/held-out 门槛到位后再做 paired quality trial。证据见[开发记录](development.md#2026-11-27-gemini-embedding-2-token-preflight)、[Decision 评测契约](decision-ranking-evaluation.md#d1-排序到译文输出的验收)和[模型配置方案](model-provider-configuration-plan.md#gemini-分阶段实施与验收)。

## 2026-11-27 R8b fallback 按实际可达职责预检

- `已修复` 阶段清单显式包含 fallback 能力。复杂校对禁止 fallback，因此 preflight 只检查其主 route，不检查不可达的 pool/JYQF/Gemini 备用；JYQF 要求至少一个无 pool fallback 覆盖的、可回退 JOJO 阶段。
- `已验证` pipeline contract 182 项通过；整仓单测 1487 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过、0 失败；编译与 `git diff --check` 通过。
- `风险/回滚` 不改 profile/schema 或 Provider grants。若显式启用 JYQF fallback 却没有运行时可达的 JOJO stage，将在启动前失败关闭。
- `下一步` 完成 R8b 其余职责 payload × complexity × source/protocol 与 fallback 边界，再推进 R8c。Gemini G3 继续等待获批数据、授权、独立标签、预算和预设 held-out 门槛。证据见[开发记录](development.md#2026-11-27-r8b-按阶段可达性校验回退路由)。

## 2026-11-27 R8b 终审 route runtime 独立性

- `已修复` 终审执行前 runtime preflight 现在逐项比较初译、校对、已配置返工和复杂校对 route 的 endpoint/model identity；direct-config drift 冲突在读取 Key 前拒绝。
- `已复核` 终审/返工携带本地 review-policy definitions，按 `book_knowledge` 管理；不发送 glossary、summary、TM 等作品知识。流程与架构文档已与实际 payload 对齐。
- `已验证` 回归在旧实现上先失败；pipeline contract、终审和 API pool 共 396 项通过、1 项平台能力跳过，`py_compile` 通过。修复后的整仓单测 1485 项运行、9 项 Windows 能力跳过、0 失败，loopback mock E2E 7 项通过、0 失败。细节见[开发记录](development.md#2026-11-27-r8b-终审-route-独立性与-review-policy-授权)。
- `风险/范围` 不更改 API profile v14 或既有用户配置；有冲突的 direct-config 终审会 fail closed。R8b 其余职责矩阵和 R8c reasoning mapping 未完成。
- `下一步` 继续逐职责闭合实际 payload × complexity × source/protocol preflight 和回退边界；G3 Gemini 质量验收仍需获批数据、授权、独立标签、预算与预设 held-out 门槛。

## 2026-11-27 R8b AI rework 授权类别对齐

- `已实现` AI rework 的 prompt 会携带 review-policy definitions；pipeline preflight 和实际请求统一申报 `source_text`、`translation_text`、`book_knowledge`。
- `已验证` 缺少 `book_knowledge` grant 时在 API Key 读取前失败；pipeline contract 179 项及默认 agent 契约失败回归 1 项通过。整仓单测 1484 项、9 项 Windows 能力跳过、0 失败；mock E2E 7 项通过、0 失败。编译和 `git diff --check` 通过。
- `风险/回滚` 这是 fail-closed 授权收紧，不改 profile schema v14，也不为旧 profile 自动加 grant。授权不足的远端 rework route 将拒绝运行，需在获准后由用户显式更新对应 Provider grants。
- `下一步` 完成其余职责实际 payload × complexity × provider-source/protocol 矩阵及回退边界测试；Gemini G3 只有在获批样本、授权、独立标签、预算和预设 held-out 门槛齐备后才进入外部评测。
- 交付与断点：[开发记录](development.md#2026-11-27-r8b-ai-rework-授权类别对齐)、[统一 CLI 检查点](handoffs/2026-11-22-unified-cli.md#2026-11-27-最新续接点r8b-ai-rework-授权类别对齐)。

## 2026-11-27 Gemini Decision 1 / Embedding 2 Windows 接入复验

- `已实现` 当前工作树已有 D1 reviewed-TM Noul 重排、Choice/Score 受控试验、译文风险 shadow，以及 Embedding 2 文本 RAG/TM/章节对齐和隔离候选评测。此轮没有扩大生产用途、调整门槛或切换向量 snapshot。
- `已验证` Gemini/API/RAG/trial/evaluator/shadow 定向 222 项通过；Windows TTY 隔离配置、Embedding 2 单请求 SDK loopback 与 Decision 1 单请求 SDK loopback 均通过。loopback 请求只到 `127.0.0.1`，profile 保持不变；没有真实 Google 请求。
- `已验证` 本轮整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1483 项运行、9 项 Windows 能力跳过、0 失败（160.525 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项 loopback mock E2E 通过（228.201 秒）。
- `探索结论` D1 的 Choice/Score 与风险问题可在共享输入的一次请求中评估，但无项目 gold set 前不得把结果接入正式排序或审核。Embedding 2 与 D1 的官方多模态能力不等于本项目已有可授权媒体资产/索引契约；当前实际集成限于文本。
- `未验证` 真实 endpoint/账户、Decision 排序质量、Embedding 召回、实际成本/配额、服务延迟及端到端性能。
- `下一阶段` G3 等待仓库外获准 development/held-out query/TM 样本、独立标签与仲裁、Google 接收端和用途/类别授权、预算上限及预设门槛。到齐后先 dry-run、冻结 development 策略，再做 held-out 确认；未达标保持 cosine 与旧 Embedding snapshot。阶段定义见[模型与 API 配置方案](model-provider-configuration-plan.md#gemini-分阶段实施与验收)及[评测契约](decision-ranking-evaluation.md)、[Embedding 评测契约](embedding-ranking-evaluation.md)。

## 2026-11-27 R8b 风险判级与显式复杂度选择基础

- `已实现` 内置 Gemini fallback 也切换到 Google Interactions stable `/v1/interactions`，复用统一协议适配、`store=false`、JSON schema 和 safety handling；测试环境遵循 `MOCK_SERVER_PORT` loopback。
- `已验证` fallback 两组 E2E 方法通过；整仓单测 1483 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 7 项通过。真实 Provider 未请求。
- `已修复` provider preflight 只为实际配置的请求 route 收集所需密钥；未使用的 Gemini grant 不再触发 `GEMINI_API_KEY` 读取。启用 fallback 时仍逐 stage 先核验 grant 和来源。
- `已修复` 显式 Gemini fallback 在读取 `GEMINI_API_KEY` 前核验类别授权和模型来源；授权拒绝不会访问 Key，已授权但缺少 Key 会返回明确配置错误。fallback 覆盖仍限于既有显式配置和可重试错误。
- `已实现` provider exposure 分类复用实际 data categories；现有 source/translation/knowledge/evaluation 数据全为 high，空类别为 unknown，low whitelist 仍为空。非空 high/unknown payload 需要显式 overseas 来源，Provider grant 检查保持独立。
- `已实现` proofreading normal/complex 选择显式化，缺少已配置 complex route 时不静默映射为 complex；阶段记录增加 route、complexity、data_exposure 与可审计触发原因，不记录正文。
- `已修复` 标注和初译的静态上下文均含 TM 原译对；运行时和 preflight 统一声明三类完整授权。profile schema v14 将两职责最低 grants 对齐到 payload；v1–v13 保留历史授权，缺授权时先于 Key 读取失败。
- `已实现` shared route preflight 在读取 Key 前核对 Base URL、实际数据类别 grant 与 high-exposure 来源；当前覆盖主 pipeline、知识抽取、知识候选审核和元数据翻译执行路径。其他职责的复杂模型矩阵仍待补齐。
- `已验证` 当前整仓单测 1478 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过（222.436 秒）。Windows TTY Gemini Decision/Embedding 当前 profile v14 保存/回读通过；普通生成 route 不变，未请求 Google endpoint。
- `部分实现` 尚未为每个职责定义复杂候选/能力矩阵；low whitelist 和 R8c reasoning mapping 不在本次增量。不能把 R8b 描述为完整落地。
- `未验证` 真实 endpoint、质量、Embedding 召回、成本、延迟及端到端性能。Gemini G3 前置条件仍需获批数据、接收端/用途授权、独立标签、预算和预设门槛。
- 证据：[开发记录](development.md#2026-11-27-r8b-标注初译数据授权修正与统一-api-tty-复验)、[配置方案](model-provider-configuration-plan.md#2026-11-27-r8b-风险判级与显式复杂度选择基础)。

## 2026-11-27 R8a 首次 API 向导复杂校对配置

- `已实现` 新建 API 向导现可 opt-in `COMPLEX_PROOFREAD_MODEL`。候选与常规校对及可选终审 route 必须 endpoint/model 独立；选择时显式收集模型生产方来源证据，仅 `overseas` 可绑定。该职责授权完整翻译类别，保存前逐 Provider 确认；profile v13 保持旧 profile 不自动迁移/分配。
- `已实现` 运行时仅在常规校对返回 `severe` 后额外调用复杂校对一次；不配置则保持原路径，复杂调用禁止 fallback，契约失败时停止该话质量门禁。
- `已验证` `tests.test_api_pool` 133 项通过；API pool/runtime/pipeline contract/Windows TTY 合计 318 项通过，协议/Gemini Decision/Embedding/RAG/评测子集另有 284 项通过。Windows keyboard TTY 新建并保存 v13 profile，验证来源证据、grants、职责和凭据隔离；未联网、未调用 Provider。
- `部分实现` 目前仅完成 R8 的严重校对升级路径。跨职责 low/high/unknown × normal/complex 风险矩阵、low whitelist 和模型推理强度映射仍未完成；low-exposure whitelist 为空。
- `未验证` 真实端点、复杂模型增益、质量、延迟及费用均无实测。Gemini G3 的授权 held-out 评估条件维持不变。
- 证据：[API 向导计划](model-provider-configuration-plan.md#2026-11-27-r8a-首次-api-向导复杂校对配置)、[Windows TTY 验证](development.md#2026-11-27-windows-api-向导复杂校对职责)。

## 2026-11-27 Gemini Decision / Embedding 当前树验收

- `已验证` 当前 Windows 工作树 Gemini/API/RAG/trial/evaluator 定向回归 381 项通过，Gemini D1 shadow keyboard TTY loopback 闭环通过，整仓 1463 项运行、9 项 Windows 能力跳过、0 失败，mock E2E 7 项通过。
- `已实现` 本地 G0–G2 与 G4a 路径包括 Google 专用授权/profile、D1 reviewed-TM 保守重排、受控 Choice/Score 与风险 shadow、Embedding 2 向量接入/隔离及离线 evaluator；本次未改阈值、审核发布路径或向量 snapshot。
- `未验证` 真实模型准确率、held-out 泛化、成本、时延、召回或完整 pipeline 性能。synthetic/loopback 仅验证本机契约。
- `下一步` G3 真实质量验收需数据所有者准备仓库外获准 development/held-out query/TM 样本、独立标签/仲裁责任，确认 Google endpoint/project tier、用途和文本类别授权、费用上限及预先量化门槛。先 dry-run，冻结 development 策略后再做 held-out；未满足前不发送项目文本、不调整 D1 生产策略、不切换 Embedding snapshot。大工作流的 R8 风险/复杂度路由仍是独立后续阶段。
- 证据：[当前树集成复验](development.md#2026-11-27-gemini-decision--embedding-当前树集成复验)、[D1 排序评测契约](decision-ranking-evaluation.md)、[Embedding 检索评测契约](embedding-ranking-evaluation.md)。

## 2026-11-27 Gemini Embedding 2 同 query single-flight

- `已实现` 同一 `RAGEngine` 对相同 route 配置与 query 的并发冷缓存调用共用一个 Embedding 请求；等待者收到向量副本。每次调用仍重新校验数据 grant、Google tier、Key 和 route。
- `已验证` RAG 定向回归 50 项通过；整仓单测 1452 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过（222.235 秒，退出码 0）。覆盖并发成功单请求、并发失败共享且下一次可重试。实现与验证边界见[开发记录](development.md#2026-11-27-gemini-embedding-2-同-query-并发-single-flight)。
- `边界` pipeline 当前逐章顺序执行；此项只对将来或外部并发调用提供重复请求抑制，不声称当前端到端加速、实际费用降低或质量提升。不同进程不共享 cache/flight。
- `下一步` 保持当前 Embedding identity/snapshot；真实召回/成本/延迟对照仍需 G3 获批样本、用途授权、预算、人工标签与预设门槛。

## 2026-11-27 Gemini Decision 译文风险 shadow

- `已实现` 单话译文 risk shadow 命令位于 `translation_decision_shadow.py` / `scripts/run_translation_decision_shadow.py`，从统一 Windows TUI 进入；对经现有 run 校验的原文、当前译文候选和审核策略提出三项固定 Noul 风险问题，并以独立 hash-bound record 留档。
- `已验证` 当前定向 159 项运行、1 项平台能力跳过、0 失败；整仓单测 1450 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。Windows keyboard TTY shadow send runner 实际经过统一菜单、双确认、SDK loopback 与 ledger 校验。详见[开发记录](development.md#2026-11-27-gemini-decision-shadow-windows-keyboard-tty-闭环)。
- `已修复` 首次 TTY 闭环暴露 SDK completion event 中 `google_data_tier` 未纳入事件契约的问题；现在必须与准备记录相等才持久化完成结果，mismatch 保持 `sent_unknown`。
- `未验证` 没有真实 Google 请求、标签对照、模型质量、费用或时延收益。测试中的 SDK 请求只指向本机 `127.0.0.1`。
- `范围` 不写 AI 终审报告、不改终审 verdict、返工、TM 排序、审批或发布。请求前需要 Google source/translation 授权、明确数据 tier 和精确 `SEND`；24,000 序列化字符以上拒绝且不截断；`sent_unknown` 必须人工核验服务端记录后显式恢复。
- `下一步` G4a 本地 shadow/TTY 验证完成；真实 Google 质量评估与 G4 分数阈值、风险自动/半自动升级仍须 G3 获批 development/held-out 数据、独立标签、接收用途授权、预算及预设门槛后再独立设计。

## 2026-11-27 Gemini Decision Windows TTY trial 闭环

- `已验证` Windows keyboard TTY 通过统一 API 向导配置 synthetic Gemini Decision 1 binding，并经双重确认完成一个 development trial；真实 SDK 请求只到 loopback，runner 断言无外部 Provider 请求。旧 schema v8 smoke 断言改用 `CURRENT_PROFILE_VERSION`。
- `边界` 本地 loopback 不证明 Google endpoint、账户、费用或 Decision 质量；未改生产排序策略或 Embedding snapshot。
- `下一步` G3 仍需获批 development/held-out 数据、用途/接收方授权、预算、独立人工标签及预设门槛。详见[开发记录](development.md#2026-11-27-gemini-decision-windows-tty-配置与-trial-发送闭环)。

## 2026-11-27 G2/RAG Gemini Embedding 查询缓存增量

- `已实现` RAG 在单个 `RAGEngine` 生命周期内使用最多 64 项内存 LRU 抑制完全相同 query 的重复 embedding 请求；缓存不持久化 query，且每次 hit 仍验证数据授权、Google tier、Key 存在和当前向量身份。
- `已验证` RAG 单测 48 项、Decision/Embedding/RAG 聚焦回归 98 项通过；更多整仓及 mock E2E 验证见[开发记录](development.md#2026-11-27-gemini-embedding-2-rag-查询向量-lru)。
- `边界` 该阶段记录时不含并发 single-flight，后续已由本节上方同日增量补齐；不适用于绕过 RAG 的评测 collector。无真实 API 性能或翻译质量证据，现行 Decision 排序策略和 TM snapshot 不变。
- `下一步` 保持 G3 隔离评测前置：等待获准的样本、接收端/用途授权、费用上限、人工标签及预设 held-out 门槛；不得将本地 cache 测试当作模型质量结论。

## 2026-11-26 R7c Metadata translation 独立职责

- `已实现` API profile v12 新增 `METADATA_TRANSLATION_MODEL`，最小授权仅为 `source_text`。统一 `/api` 职责向导、显式职责重分配、运行时环境、只读诊断、Metadata 候选生成入口和统一 CLI 预检均绑定该角色。旧 v1–v11 profile 可继续读取，但不会自动增加 metadata assignment；显式配置后才保存 v12。
- `已实现` Metadata 候选生成只接受 `pool:<slot>` route，并核对所选 route 与保存的 metadata role capability 的 provider、model、endpoint 和 protocol；统一 CLI 预检只列出具备该角色的精确能力记录。原有来源类型、`source_text` 授权、海外来源资格、能力/tokenizer、预算和双重确认门禁继续有效；不扩展为章节正文翻译职责。
- `已验证` API pool/runtime/diagnostics、translator CLI 与 metadata translation 定向回归 329 项通过、1 项平台能力跳过；Windows API TUI、Decision 1、Embedding 2 与 RAG 定向回归 85 项通过；整仓单测 1432 项运行、9 项 Windows 能力跳过、0 失败。Windows `--new-profile` 键盘 smoke 保存/回读 v12；Windows metadata M1 TTY smoke 完成只读预算预检及单次 loopback 生成，8 个字段覆盖、review_pending、来源计划未变。`.venv\Scripts\python.exe tests\run_tests.py` 的 7 项 loopback mock E2E 通过，237.221 秒，退出码 0。
- `未验证` 未调用真实 Provider、读取真实 profile/凭据/项目元数据或验证真实模型能力。v12 profile 不可由旧版程序读取；没有自动反向迁移。
- `下一步` R7c 本地验证闭环完成；继续推进 R8 风险/复杂度路由。Gemini Decision 1/Embedding 2 仍需满足 G3 数据、用途授权、标签、预算及门槛前置，不能据本地契约测试宣称质量收益。
- 证据：[开发记录](development.md#2026-11-26-r7c-metadata-translation-独立职责)与[续接点](handoffs/2026-11-22-unified-cli.md#2026-11-26-r7c-metadata-translation-职责断点)。

## 2026-11-26 R9a Gemini API probe Windows TTY 闭环

- `已实现` 为 API pool smoke runner 增加已保存的 Decision 1/Embedding 2 binding 真实 prompt_toolkit 交互与本机 SDK loopback；Embedding 请求严格按当前安装 SDK 的单项 `batchEmbedContents` payload 验证。Google SDK 429 错误状态统一识别并保留单请求失败边界。
- `已验证` 四个 Windows PowerShell TTY 场景覆盖 Decision/Embedding 成功及 429；每次恰好一个本机 loopback 请求、profile 不变。API pool/probe/TTY 定向 162 项通过；整仓单测 1428 项运行、9 项 Windows 能力跳过、0 失败；`py_compile` 和 `git diff --check` 通过。
- `部分实现` 这只验证已保存 binding 的本地管理交互和 SDK 序列化，不代表真实 Google endpoint、数据层级、配额、费用、Embedding 召回或 Decision 排序质量；API 用户确认拒绝仍由独立 TTY 单测验证。
- `下一步` G3 质量验收仍须获准 development/held-out 样本和独立人工标签、Google 接收项目/用途授权、预算上限及预设量化门槛。条件满足前不请求真实 Google、不调整 D1 阈值/生产用途、不切换 Embedding snapshot。
- 证据：[开发记录](development.md#2026-11-26-gemini-decision--embedding-saved-binding-tty-probe)与[续接点](handoffs/2026-11-22-unified-cli.md#2026-11-26-最新续接点gemini-saved-binding-tty-probes)。

## 2026-11-26 R9 Gemini Embedding 2 截断回执保护

- `已实现` 同步/异步 Embedding 2 路径拒绝响应明确标记为截断的向量；异步候选状态置为 failed。
- `已验证` Provider、batch 与 API runtime 定向 43 项通过；整仓单测 1413 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。
- `未验证` 未获真实 Developer API 的逐项 token 预检或截断行为证据；显式响应标记保护不等于超限输入阻止。
- `下一步` 先取得 Google 项目、用途授权和预算，再用 synthetic 超限输入验证模型端点及可行的预检接口。验证前不以字符数猜测 token 数，也不声称长输入可自动截断。

## 2026-11-26 R7b 知识审核独立模型职责

- `已实现` profile v11 新增 `KNOWLEDGE_REVIEW_MODEL`，贯通配置向导、最小 grant、运行时环境、知识候选审核入口和诊断；未配置时兼容使用 `PROOFREAD_MODEL`。v1–v11 可读取，读取不自动迁移，明确重分配后才保存为 v11。
- `已验证` API pool/diagnostics/runtime、Windows API smoke、CLI 与知识审核定向回归 297 项运行、1 项能力跳过、0 失败；完整 Windows 单测 1410 项运行、9 项能力跳过、0 失败。
- `已验证` Windows PTY v11 新建 profile smoke 已通过；当前 Gemini/API/RAG/evaluator/Windows API smoke 定向回归 359 项通过；loopback mock E2E 7 项通过（215.107 秒，退出码 0）。未访问真实 Provider。
- `已修复` 专用 Embedding binding loader 遗漏 profile v11，导致启用知识审核职责后已保存的 Gemini Embedding 2 不进入 RAG 子进程。v11 回归现以单一 profile 同时验证 Decision 1 和 Embedding 2 binding 的保存、隔离读取及 Key 不落入 profile；API runtime 9 项、API pool 119 项、Embedding/RAG 66 项定向测试通过，整仓单测 1411 项通过、9 项 Windows 能力跳过，mock E2E 7 项通过。详见[开发记录](development.md#2026-11-26-api-池-v11-gemini-embedding-binding-加载修复)。
- `部分实现` 独立职责及 TTY 只证明本地配置/路由契约，不证明真实模型或知识审核语义质量。阶段证据见[开发记录](development.md#2026-11-26-api-池-v11-知识审核职责与整仓复验)。
- `下一步` R7 尚有 Metadata translation 职责边界待审计；R8 复杂度/风险路由仍未实施。Gemini Decision 1 不扩展到知识批准或发布；G3 样本、标签、接收用途、预算和预设门槛仍是质量评估前置。

## 2026-11-26 R7a 独立返工模型配置

- `已实现` API profile v10 的 `REWORK_MODEL` 贯通向导、授权、运行时、返工执行和只读诊断；未配置该 role 的旧 profile 继续回退 `PROOFREAD_MODEL`。v1–v9 不自动迁移，职责重分配需要用户显式确认。
- `已验证` API pool/diagnostics/runtime/pipeline/selector 定向回归 320 项通过；返工工作流、审阅和 Kakuyomu 编排 100 项通过、1 项平台能力跳过。
- `已验证` Windows PTY 新建 profile smoke 走通双 API、七项职责和授权确认，保存/回读 v10 且没有 Provider 请求；整仓单测 1391 项运行、9 项 Windows 能力跳过、0 失败，loopback mock E2E 7 项通过。详见[开发记录](development.md#2026-11-26-api-池-v10-独立返工职责)。
- `部分实现` R7 仍未覆盖 Metadata translation 和复杂模型绑定；knowledge review 独立职责已在 R7b 落地。R8 风险/复杂度路由未实施。profile v10/v11 没有自动反向迁移，旧程序不能读取。
- `下一步` 盘点 Metadata translation 的实际调用点、数据类别与现有配置边界；R8 另行规划。Gemini Decision 1/Embedding 2 的 G3 授权评测边界保持不变。

## 2026-11-26 Gemini RAG 异步调用阶段

- `已实现` RAG translation-memory retrieval 将同步 Embedding 与 Decision 请求置于工作线程，保持 async pipeline 的事件循环可用；协程取消会等待已启动工作完成后才返回。
- `已验证` RAG/pipeline 契约测试 206 项通过，覆盖非阻塞和取消收束；整仓单测 1386 项运行、9 项能力跳过；loopback mock E2E 7 项通过。
- `未验证` 此改动不证明真实服务延迟或翻译质量提升。G3 质量评测仍以获准 development/held-out、人工标签、Google 接收方与用途/类别授权、预算及事先门槛为前置；通过前不改 Decision 阈值、不切换 TM snapshot。

## 2026-11-26 Google Decisions 能力与成本边界

- `已核对` 官方 API 提供一个共享输入、多问题请求，最多 1,000 个 typed questions；共享 input 按请求计量一次，每题 instructions/criteria 仍加收输入 tokens。no-cost tier 可用，paid tier 当前公开价 `$0.10`/百万输入 tokens 且输出不计费；两档数据条款不同。Google 宣称的 150–250 ms 延迟未在本项目验证。
- `计划` 按现有 G3 先用人工 gold set 验证排序/弃权/Score，并从外部账单记录实际费用；只有 held-out 达标后才扩展生产决策。不得由公开单价估算冒充账单，不按 1,000 项理论上限扩大文本发送或候选数。
- `未验证` Google endpoint、项目账户、实际计费、质量与延迟均未测试；不得以公开价格和 token 遥测替代账单。官方依据：[Decisions API](https://ai.google.dev/api/decisions)、[定价](https://ai.google.dev/gemini-api/docs/pricing)、[Decision 1 公告](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)。

## 2026-11-26 API profile v9 诊断修复

- `已修复` `/api-diagnose` 与 API 池 store 共用当前 schema 上限，v8/v9 不再被旧 v7 上限误报为不支持。
- `已修复` profile schema 版本严格要求 JSON 整数，拒绝浮点 `1.0`，避免版本读取与凭据访问接受非规范 schema 类型。
- `已验证` API pool/diagnostics/protocol/probe/runtime 定向回归 190 项通过；新增统一 CLI line-mode 对 synthetic v9 Decision + Embedding 2 profile 的检查；拒绝浮点 schema 不读取凭据、不联网。细节见[开发记录](development.md#2026-11-26-api-profile-v9-诊断兼容修复)。
- `已验证` Windows PTY 已复验 Embedding 2 v9/768 维保存回读和 Google Interactions 模型目录/生成 loopback；真实 Provider 请求仍为 0。

## 2026-11-26 Gemini Decision / Embedding 2 本地验证基线

- `已验证` 当前 Windows 工作树定向 Gemini/Decision/RAG/pipeline/API-pool 回归 480 项通过；整仓 1355 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。命令及边界见[开发记录](development.md#2026-11-26-gemini-decision-1-与-embedding-2-集成复验)。
- `已验证` Decision 生产仍限于显式配置后的 reviewed-TM Noul 保守重排；Choice/Score 仅限受控评测。Embedding 2 已接入文本检索、TM 向量生成和章节对齐；维度变更只产生不同 vector identity，不会自动重建或切换索引。
- `未验证` 没有项目人工 gold set 或获准 held-out 结果，没有真实 Google 请求，也没有质量、召回、费用或时延证据。
- `计划` G3：数据所有者提供仓库外获准的 development/held-out query/TM 样本与独立标签，确认 Google 接收项目/用途/类别授权、费用上限与预设量化门槛；先冻结 development 策略，再进行 held-out 确认性评估。未通过前保留现有 cosine fallback、生产 Noul 边界及 TM snapshot，不把 Decision 用作知识/译文批准器。

## 2026-11-26 Gemini/API 当前工作树复核

- `已验证` 当前 Windows 工作树专项 469 项通过、1 项能力跳过；整仓单测 1352 项运行、9 项能力跳过、0 失败；loopback mock E2E 7 项通过。详见[开发记录](development.md#2026-11-26-gemini-api-集成复核)。
- `已复核` 四种生成协议、Gemini Decision 1 reviewed-TM Noul 重排及 Gemini Embedding 2 RAG/TM/章节对齐接线保持不变；未改生产路由或 Embedding identity。
- `已实现` Google API 向导在新增/编辑时展示生成和目录 endpoint；稳定 v1 配置会提示 beta-only 兼容边界，显式 v1beta 配置不触发该提示。135 项定向测试与 Windows TTY 协议编辑 smoke 通过；未增加自动切换、重试或模型可用性断言。
- `已实现` D1 binding 配置提示会说明正式 RAG 自动重排行为、未校准门槛及 cosine-only 退出路径。115 项 API pool 测试与 Windows keyboard TTY binding 保存/回读通过；未改阈值、schema 或路由策略。
- `未验证` 真实 Google endpoint、真实账户/数据层级、模型质量、费用、延迟及 Embedding candidate 收益均未验收。Decision Choice/Score 扩展与 Embedding snapshot 切换继续等待 G3 的获批 development/held-out 数据、人工标签、授权、预算和预设量化门槛。

## 2026-11-26 Windows Gemini Decision trial TTY 故障路径验收

- `已修复` TTY send 第一次经过实际 adapter 时发现，profile JSON grants 以 list 形式传到要求 set-like policy 的数据授权校验；trial 执行端现用共享解析器做规范化，避免确认发送后才出现预请求 TypeError。
- `已验证` 统一 Windows keyboard TTY 已覆盖本地 dry-run、由 API 配置向导新建并保存 D1 binding 后发送 synthetic trial、development freeze、响应后崩溃的 `sent_unknown` 恢复与 `record_as_error`。freeze 产生一个标记；恢复以单次已返回的 loopback 请求为前提，不重发，清除未知 intent 并落入固定错误结果。修复后整仓 1352 项运行、9 项跳过、0 失败；loopback mock E2E 7 项通过。命令与边界见[开发记录](development.md#2026-11-26-windows-gemini-decision-trial-tty-发送冻结与恢复)。
- `未验证` 本地 synthetic TTY/stub 不表示真实 Google endpoint 或真实数据验收；真实 G3 仍依赖数据授权、development/held-out 标签、Google 接收项目/用途、费用上限与预先门槛。满足前不发送项目数据、不扩大 Decision 生产用途，也不切换 Embedding candidate。

## 2026-11-26 Gemini Decision / Embedding 2 最新本地复验

- `已实现` Windows 统一 CLI/TUI 新增 `/tm-decision-trial`，可本地预检、双确认发送、冻结 development 及人工消歧未知请求。synthetic 键盘 TTY 已通过 dry-run，且不创建 profile 或试验结果。
- `已实现` Decisions API 的结构化 HTTP 400 内容拦截现记为固定 `prompt_blocked` 观测；一般 400 保持 `request_error`，错误消息/code/details 不持久化，仍通过 RAG cosine fallback。分类器匹配当前 SDK 的 `status_code/body` 与兼容字段。
- `已修复` Noul yes 概率范围 0.01–0.99 已统一应用于 SDK adapter、trial observation/checkpoint 与离线 evaluator；此前持久化验证允许 adapter 不会产生的 0/1 值。定向 57 项回归结果见[开发记录](development.md#2026-11-26-gemini-decision-noul-概率范围-契约)。
- `已验证` Gemini Embedding 2 query/document 文本任务前缀与 Google Embeddings 指南一致；本地 `task_type` 仅作为向量 identity 标签，不作为 API 参数。Embedding/RAG/章节对齐/候选评测定向 114 项通过，详见[开发记录](development.md#2026-11-26-gemini-embedding-2-任务文本契约复核)。
- `已验证` 此增量 Decisions/观测/恢复/评测定向回归 68 项通过；Windows 整仓最新复验为 1351 项运行、9 项能力跳过、0 失败，见[Noul 概率范围契约](development.md#2026-11-26-gemini-decision-noul-概率范围-契约)。mock E2E 结果见[开发验证](development.md#2026-11-26-gemini-decision-http-拦截错误观测)，此前 Gemini/API 定向回归 314 项及 Windows TTY 的 Google loopback、429、D1 binding、Embedding binding 四场景亦通过，详情见[Gemini 定向/TTY 复验](development.md#2026-11-26-gemini-decision-与-embedding-2-定向及-windows-tty-复验)。
- `未验证` 未请求真实 Google endpoint，也未读取 API profile/凭据或书籍内容；真实模型可用性、模型质量、费用和延迟仍需获准样本、人工标注和实际服务试点。
- `计划` D1 扩展顺序与 Embedding 2 candidate 比较已整理至[模型与 API 配置方案](model-provider-configuration-plan.md#gemini-decision-1-集成顺序)：G3 先对 reviewed-TM 的 Noul、Choice 弃权、Score 人工校准做获准 development/held_out 验收；若通过，G4 才评估逐项启用弃权/评分及译文风险升级。知识 triage 需 `book_knowledge` grant，多模态需来源资产契约，均不在当前可实施范围。未满足 G3 输入前不改变生产路由或 TM snapshot。

## 2026-11-26 Gemini Embedding API version correction

- `已实现` Google GenAI Embedding client 显式请求 `v1beta`；loopback 回归锁定完整的 `/v1beta/models/...:batchEmbedContents` 路径。Decision client 同样显式使用其 API reference 所需的 `v1beta`。
- `已验证` Embedding/章节对齐/RAG timeout 定向 21 项、整仓 1321 项（9 项 Windows 能力跳过）、mock E2E 7 项均通过。真实 Google 服务、账户及模型质量未验证；Embedding candidate 仍须 held-out 评估及人工审核后才能切换。

## 2026-11-26 Gemini Decision 请求意图与恢复

- `已实现` formal reviewed run 在 `StageReports/DecisionIntents/` 按话目和规范化请求 SHA-256 查找/持久化 intent；已有 `completed` 可在不读取 API Key 时复用。首次 dispatch 先检查 Key，再 create-only 写入 `sent_unknown`，之后才可创建 SDK client 并发请求；完成时原子写入有限结果。`sent_unknown` 或已完成的请求错误不重发并回退 cosine。intent 不存 query/candidate 文本、分数或完整次序；intent 写入或校验失败时不发请求。StageReport 继续使用诊断白名单，Choice/Score 仍隔离在受控 trial。
- `已验证` 最终代码定向 `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_gemini_decision tests.test_gemini_decision_observation -q`：225 项通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1334 项运行、9 项 Windows 能力跳过、0 失败。loopback `.venv\Scripts\python.exe tests\run_tests.py` 在最后的“completed lookup 先于 API Key 检查”调整前通过 7 项；该 D1 改动之后已由上述定向/整仓套件覆盖，未重跑通用 E2E。受影响 Python 文件 `py_compile` 与 `git diff --check` 通过。所有 SDK 请求和 E2E 均使用本机 loopback fixture，没有 Google 外部请求。
- `部分实现` 这是本地客户端按相同请求哈希的 at-most-once attempt 与可恢复结果，不是 Google 服务端 exactly-once；不同内容/问题/模型/授权层级形成新哈希，可在同一 run 发起新请求。token 不是账单；真实 endpoint、人工 held-out 质量验收和费用/延迟数据仍未完成。详见[开发记录](development.md#2026-11-26-gemini-decision-请求意图与同-run-恢复)。

## 2026-11-26 Gemini Decision / Embedding Windows 本地复验

- `已验证` 当前 Windows 工作树键盘 TTY 实跑 `tests\run_windows_api_pool_tui_smoke.py --embedding-binding` 与 `tests\run_windows_tm_decision_label_tui_smoke.py`。Embedding 2 profile v9/768 维保存/回读保持普通生成 route 和独立凭据/授权边界；D1 标注器产生 trial v2 与 0–4 sidecar，worksheet receipt/候选 identity 校验通过，dry-run 成功；均未请求 Provider。
- `已验证` Windows API 池 TTY `--decision-binding` 保存/回读 D1 profile v8 专属 binding/grants/source evidence，普通生成 route 不变且无 endpoint 请求；`--loopback-probe-google` 通过统一入口读取 loopback 模型目录并完成 Interactions 合成生成。以上不构成真实 Google endpoint 验收。
- `已验证` 新增 RAG-to-prompt 合约测试，实际通过 `RAGEngine` 与 `TranslationPipeline._build_run_context` 检查合成 D1 次序进入 few-shot 提示词；三模块定向 209 项通过，整仓单测为 1318 项、9 项 Windows 能力跳过、0 失败。loopback mock E2E 最近一次为 7 项通过（218.070 秒）。该结论属于此前 Windows TTY checkpoint：当时只改测试/文档，没有改运行时代码；后续正式运行观测接入见本节首项和[开发记录](development.md#2026-11-26-gemini-decision-正式运行观测接入)。
- `部分实现` 本地 Windows 配置、标注与评测链路可运行，不等于模型验收。操作者配置独立 D1 binding 后，当前 reviewed-TM Noul 保守重排即显式启用；移除 binding 可回到 cosine-only。真实 Google endpoint、人工 gold set、延迟/费用/质量以及 Embedding snapshot 重建/切换仍未验证；G3 决定是否保留/调整该策略、主张质量收益或扩展 Decision 用途，失败时保留 cosine 与现有 TM snapshot。

## 2026-11-25 Gemini Decision 1 与 Embedding 2 本地落地

- `已实现` Gemini Decision 1 通过独立 Decisions API adapter 对最多 8 条已审核 TM 候选做封闭式重排；每候选分别使用 `noul` 判断 query relevance 和 translation fidelity，只有两个维度的 yes 概率及 confidence 均满足高置信与领先幅度门槛才调整首位，其余情况保留 cosine 顺序。Google Decision/Embedding 配置使用可选 profile v8 数据层级扩展，具备专用凭据、来源资格和数据类别授权，不改变普通生成路由 schema v6。旧 Decision binding 缺层级时按 `unknown` 处理并阻止 live request。
- `已实现` Gemini Embedding 2 按批发送独立 `Content` 项，保持逐条向量对应并减少 HTTP 请求数；新向量使用专属身份标识，和旧向量隔离。批量更正记录见[开发记录](development.md#2026-11-25-gemini-embedding-2-batching-correction)。
- `已验证` Choice 试验增量后的既有整仓基线为 1261 项运行、9 项 Windows 能力跳过、0 失败；Score 增量后的当前精确复验见[最新开发记录](development.md#2026-11-25-gemini-decision-score-受控评测)。SDK loopback 验证 Decision Noul/Choice/Score 请求响应、Embedding 2 分批 Content、错误回退及未审核 TM 不外发；离线 evaluator 汇总 cosine、Noul、Choice、Score 和 Embedding 排名指标。详见[Score 受控评测检查点](development.md#2026-11-25-gemini-decision-score-受控评测)、[Google Gemini 数据层级门禁](development.md#2026-11-25-google-gemini-数据层级门禁与-profile-v8)、[协议边界与验证](development.md#2026-11-25-api-protocol-completion-and-tool-output-guard)及[Embedding 检索评测](development.md#2026-11-25-gemini-embedding-检索离线评测工具)。
- `已验证` Windows API 管理 TTY 覆盖 Decision profile v8 首配、授权拒绝、Key 轮换与停用：拒绝时 profile 不变，轮换/停用凭据清理边界通过，普通生成 route 保持不变，无 endpoint 请求。此项关闭本地向导生命周期交互证据缺口，不代表 Google 服务或模型排序质量已验收。详见[开发记录](development.md#2026-11-25-google-gemini-数据层级门禁与-profile-v8)。
- `已实现` 当前生产 adapter 使用 Gemini API / AI Studio API key 和 `noul` yes/no；G2 受控评测已额外加入 `choice` 闭集判断与 `score` ordered rubric。Google Cloud / Vertex route 未接线。
- `已实现` 受控 D1 评测采集在同一次 Decisions API 请求中增加 `choice` 与逐候选 `score` 判断；结果只进入 v5 离线对照数据，生产 RAG 仍不采用这两类输出。
- `已实现` 2026-11-25 复核并落实二元 Noul confidence 契约：confidence 与 `max(yes_probability, 1 - yes_probability)` 的差值不得超过 0.01；adapter、trial、checkpoint 与 evaluator 均拒绝矛盾值。相关整仓非 E2E 为 1292 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 为 7 项通过。详见[Noul confidence 契约复核](development.md#2026-11-25-gemini-decision-noul-confidence-契约复核)。
- `已实现` D1 Windows 统一 CLI 本地盲标入口随机呈现 query/TM 原译候选，同时采集 relevance、translation-faithfulness 和 0–4 复用分。保持现有 trial v2，并额外生成携带相同 worksheet 回执的 human-score sidecar；它不调用 Provider，审核者身份不认证，不能替代争议仲裁。
- `已实现` 离线 evaluator 可选读取同 split 评分 sidecar，严格核对 gold 身份、候选覆盖及二元标签，并在 report v3 增加四种排序的 graded NDCG、Decision Score 直接校准和 3 分二元标签一致率；无 sidecar 时 report v2 不变。已完成的本地功能到此为止，不代表真实 D1/Embedding 质量通过。
- `已验证` Windows 键盘 TTY synthetic smoke 实跑 D1 菜单筛选、slash 命令、仓库外 worksheet 标注、create-only 确认与正常退出；trial v2、worksheet digest、候选 identity、输入字节未变和零 Provider 请求均通过。生成的 trial 还通过 dry-run，确认没有 profile/凭据读取、正文回显或采集状态写入。当前整仓单元为 1306 项、9 项 Windows 能力跳过；loopback mock E2E 为 7 项通过。真实样本和模型质量仍未验证，详情见[最新交接点](handoffs/2026-11-22-unified-cli.md#2026-11-25-最新续接点gemini-decision-本地人工标签入口)。
- `已实现` D1 与 Embedding 2 有内容无关的离线指标聚合器；Embedding 另有受控 paired ranking 采集器，可对同一 reviewed pair map 使用两个不同 identity/profile 的 query 向量并分别排序。采集器默认 dry-run；显式 `--send` + `SEND` 后按 profile 授权发送 query，不自动调策略或切换索引。
- `部分实现` 尚无经人工审核的 D1 或 Embedding gold set，因而没有项目质量测量。跨 identity 采集设施就绪，旧 TM 向量尚未重建或切换；真实质量、用量、费用与延迟保持`未验证`。
- `计划` 分别按 [D1 排序评测契约](decision-ranking-evaluation.md) 和 [Embedding 检索评测契约](embedding-ranking-evaluation.md) 建立获准、经审核且 development/held_out 隔离的数据集；D1 可使用已实现的 0–4 sidecar 直接校准 Score。先在 development 选择或冻结候选与门槛，再进行一次 held_out 确认性评估。需覆盖有害重排、graded NDCG/usable top-k、延迟、请求数和费用；未达预设标准时保留 cosine 顺序、旧 TM snapshot 与 `TM_REVIEWED_PATH`。达到 D1 门槛后，才评估知识证据 triage、固定翻译 rubric 的升级提示；Decision 输出只能作辅助信号，不能单独批准知识或发布译文。
- `计划` D1 质量分流仍需在独立授权和标注集上评估；受控 Choice/Score 排序对照已实现，但尚未用项目样本验收，生产端保持关闭。Score 翻译风险提示、知识证据 triage 和审核升级路径须先完成目的专属授权及 held-out 验收，再实现调用。

## 2026-11-25 API 生成协议与 Interactions 版本复验

- `已实现` API 池 v6 与统一配置向导支持 Chat Completions、Responses、Anthropic Messages、Google Gemini Interactions 四种文本生成协议，运行时按 API route 选择并规范化文本响应；结构化 JSON 请求有协议各自的映射。
- `已验证` 四协议/API pool/probe/pipeline 定向测试当前工作树 292 项通过；Windows TTY 对 Chat Completions、Responses、Anthropic Messages 和 Google Interactions 分别完成首次配置、schema v6 profile 保存/回读、模型目录选取及 loopback 合成生成。Google Interactions 默认使用稳定版 `/v1/interactions`，Models API 目录使用 `/v1beta/models`。明细见[协议配置 TTY](development.md#2026-11-25-windows-api-四协议-tty-配置保存与回读复验)和[四协议 W4 loopback TTY](development.md#2026-11-25-windows-api-四协议-w4-loopback-tty-验收)。
- `已验证` Windows 已保存 schema v6 API route 可从 Chat Completions 切换为 Responses；新 TTY 回读确认 endpoint、model、来源证据、grants、assignments 和 Key 不变，未发出请求。API pool/protocol/probe 定向回归 150 项通过。详见[已保存协议编辑检查点](development.md#2026-11-25-windows-已保存-api-协议切换-tty)。
- `部分实现` 本地适配不覆盖流式事件、工具调用和多模态内容；供应商真实 endpoint、模型能力、翻译质量和 Ubuntu/Linux Secret Service 尚未验收。该状态只关闭原先“生成协议适配未接入”的本地子项，不能作为真实 Provider 端到端通过证据。
- 风险与回退：旧 v1–v5 profile 显式迁移仍映射到 Chat；新协议只在对应 adapter 内演进。失败时保留既有保存 profile，非 Chat 请求默认不自动重试；真实验收条件不满足时保持未验证。

## 2026-11-24 P0 本地检查复验

- `已验证` 当前 checkout 的本地 P0/K5 契约回归 185 项运行、1 项跳过、0 失败；包括安全 profile 诊断、能力登记、双版本 bundle 上的只读 token/budget 计划，以及 mock 候选→审核→reviewed 发布闭环。精确命令见[开发记录](development.md#2026-11-24-p0-本地只读契约与-k5-合成闭环复验)。
- `部分实现` 此处只验收本地代码/合成 fixture；P0 仍需配置所有者核对真实 profile、凭据存在性、活动 route/allowlist、模型来源证据、匹配 tokenizer/context、调用与费用限制。未满足前，P1–P3 真实 Provider 阶段不启动。
- 后续顺序保持[路线审计 P0–P4](audits/2026-11-23-workflow-roadmap-review.md#后续实施路线)；本条更新本地证据，不改写 2026-11-23 审计快照。

## 2026-11-22 元数据翻译增量

- `已实现` 增加 M0 本地元数据来源 inventory，当前 verified bundle 生成 103 字段且可由同一 bundle/manifest 重现；字段值保留在被忽略的项目数据路径，终端只输出摘要，不包含章节正文或 Provider 调用。
- `部分实现` M1 包含来源绑定双语 candidate schema、离线导入、分批预算预检和合成验证的显式执行器。`scripts/generate_metadata_translation_candidate.py` 默认只读；`--execute` 必须配合本次 `--model-id` 与 `--candidate-name`，复用当前 route 和 `source_text` allowlist，不读取阶段默认模型。响应逐批严格校验，source 在发送前重验；intent/checkpoint/receipt/candidate 在本地 create-only 保存，相同 run 锁互斥并复用已完成批次。导入契约验证逐字段 coverage、source/translation SHA、plan SHA 与 `review_pending`。预检按调用方 tokenizer 与声明单价估算；provider provenance、model/rates 仍未认证，费用不是服务商硬性限额。未调用真实 Provider；无法确认结果是否送达时会阻断重发且需要后续人工处置。M0 仅覆盖现有 catalog/bundle 的作品文本、章节组标题及话标题；前记/后记等正文周边字段仍未在来源模型中独立表示。验证见[执行器验证](development.md#2026-11-22-元数据翻译-m1-provider-执行器合成验证)。
- `部分实现` M2 使用 schema v2 与固定的 `metadata-translation-semantic-v1` rubric，逐字段检查原意保真、完整性、适用术语、中文自然度和本地化处置，并要求每项理由。结果由检查派生：明确失败/术语冲突拒绝；不确定或需要独立注释时升级；仅全部适用项通过才批准。模板和回执继续绑定 candidate、plan 与当前 source snapshot；不认证 reviewer，不代表 AI/独立语义质量审查或发布。旧 schema v1 文件不改写，当前 finalize 拒绝旧模板。验证见[开发记录](development.md#2026-11-22-元数据翻译-m2-结构化语义审核规则)。
- `部分实现` M3 新增 `Metadata/` 下的 create-only 双语批准 artifact 与验证函数，要求 M2 schema v2 全通过并重验当前 catalog/manifest freshness。字段按 plan 顺序保存原文/译文、版本/摘要及 `approved`/`missing_source` 状态；artifact 绑定计划、候选、审核、rubric 与来源摘要。项目默认目录来源于[来源发布方案](source-ingestion-and-publication-plan.md#目标目录与版本约束)；没有写入真实试点 artifact。详见[开发记录](development.md#2026-11-22-元数据翻译-m3-本地批准-artifact)。
- `部分实现` M4 增加 metadata-aware EPUB candidate 入口；它按 field ID 重验当前源值与 SHA，只消费仍为 current 的批准作品/选中话标题，未变更字段可以跨无关字段/manifest 变化继续使用，选中字段变化或移除则构建前失败。sidecar 同时绑定 artifact 的批准 snapshot、当前 snapshot 及所用字段 version/SHA；目录副本临时创建并清理。字段级 freshness 目前仅供 EPUB consumer 使用，M1/M2/M3 写入仍要求全计划 freshness；统一 CLI/TUI 已接入六个 M0–M4 操作，但 Notion/Web UI 和真实试点 artifact/译文构建未完成。验证见[开发记录](development.md#2026-11-24-元数据-m0m4-统一-cli-接入)。
- `计划` 真实 103 字段生成仍依赖配置所有者核对活动 route/allowlist、经确认与模型匹配的 tokenizer/context/template，以及可接受的调用/费用预算；持久 metadata role 已由 R7c profile v12 实施，但真实 route/凭据和翻译质量仍未验证。Notion live sync 还需 OAuth/页面权限；全书知识审核、真实试译及获准样本质量验收按 K5 继续。目标、验收、风险与回退见[元数据实施工作包](end-to-end-workflow-target.md#元数据实施工作包m0m4)。
- `未验证` 本机 Provider endpoint/凭据/allowlist、metadata 本次所选模型、tokenizer、价格和 Notion 连接；根 `.env` 存在但未读取，配置所有者状态未核验；本轮未触发外部调用。M0–M4 的实现与验证边界见[开发与验证](development.md#2026-11-22-元数据翻译-m4-freshness-与-epub-消费)。

## 2026-11-23 K5 逐证据审核执行接入

- `已实现` `/knowledge-review` 将现有只读证据/预算预检接到独立 Provider 确认之后；执行脚本显式加载项目/JSON 配置，匹配实际 request model、来源根、AI 根、manifest 与候选运行目录，并检查现有 Provider route 的数据授权。它使用 `PROOFREAD_MODEL` 现有路由，SDK 自动重试关闭。
- `已实现` 审核请求前写入 create-only `sent_unknown` intent，按 run 加跨进程锁；只有响应通过决定 schema、证据引用和 token budget 校验后才写带 request digest 的 checkpoint。未知结果拒绝自动重发；最终报告不含正文、不自动发布知识，并标明未证明候选完整性和 reviewer 独立性。
- `已验证` 相关定向 unittest、模型/配置绑定、intent/checkpoint 恢复、同 run 锁、CLI 双确认/取消和脚本编译见[开发记录](development.md#2026-11-23-k5-逐证据审核执行接入)。没有调用真实 Provider、读取私有配置或对试点候选执行审核。
- `已验证` 本地合成闭环现覆盖 verified 双版本 bundle、mock 候选抽取、mock AI 证据审核、独立人类回执和 glossary/summary 发布门禁；K5 定向 178 项运行、1 项平台能力跳过，全量 1003 项运行、6 项平台能力跳过，均无失败。证据与限制见[开发记录](development.md#2026-11-23-k5-全书知识合成闭环)。
- `部分实现` K5 本地可恢复候选生成、证据审核和 reviewed 发布契约已有合成闭环；但真实 route/allowlist、匹配 tokenizer/context、调用和费用预算仍待配置所有者核验，未知 intent 仍需人工核对 Provider 侧状态。试点候选审核/发布、真实人工语义判断及受控首话试译未完成。

## 2026-11-22 综合路线图定位

本节是 2026-11-22 的路线图快照；K5 候选生成入口的后续状态以 [2026-11-23 K5 接入记录](unified-interactive-cli-plan.md#2026-11-23-k5-候选生成与可恢复执行接入)为准。

- `已验证` 最新文档复核基线为 `codex/translation-workflow-audit-20261117` 分支、HEAD `2f36fe47cbc366f97458a470499f426faf9bb3f1`；定向运行 CLI/API 池测试 88 项、1 项跳过、0 失败，未调用外部服务。原 `352d1e5` 文档复核是较早快照，见[项目现状历史基线](project-status.md#2026-11-22-当前路线图复核基线)。
- `部分实现` 路线图阶段 0–3 均有局部能力但未满足整体验收；阶段 4 为`计划`，阶段 5 因本地统一入口已实现而为`部分实现`，其部署和完整交互验收仍未完成。阶段表的证据与关闭条件见[进度快照](#进度快照)。
- `部分实现` 统一 CLI/TUI 可经根目录 `run_translator.py` 配置 API 池、管理仅存于当前进程的项目路径，并执行来源/版本检查、计划预览及其 create-only 审批材料、知识预算/provenance 与 TM provenance 检查、K5 双确认候选生成、单话审核表准备/结论记录/完成批准及受审核发布。K5 执行有请求账本和未知响应不重发约束；该日期快照中该入口尚未接入。其他写动作采用固定 argv、`shell=False`、范围摘要和显式确认；审核决策受 policy、candidate hash、当前来源及 run 状态约束；批准回执要求八项检查全部通过并独立确认，发布前再由既有 publisher 校验并 create-only 写入。reviewer 标签是未认证声明。逐证据知识审核与发布、Provider 翻译、AI reviewer/rework、批量审核发布、EPUB 与跨平台完整 TUI 验收仍未完成。阶段 5 不因此关闭，详见[统一 CLI 计划](unified-interactive-cli-plan.md#2026-11-23-k5-候选生成与可恢复执行接入)、[单话审核结论与受控发布](unified-interactive-cli-plan.md#2026-11-22-单话审核结论与受控发布接入)及[API 职责拆分记录](model-provider-configuration-plan.md#2026-11-22-独立职责路由实施)。
- `计划` 下一步按依赖完成 K5：由配置所有者核对活动模型 ID、匹配 tokenizer/context、数据类别授权、调用与费用预算，运行只读预检；满足条件并单独确认外发后生成候选，再逐证据审核、处置未决项并发布当前 bundle 绑定的 reviewed 全书知识；之后开展受控首话真实试译。条件缺失时只完成可独立验证的本地子项，不提升整体阶段状态。细节见[K5 当前状态](#2026-11-21-k5-结构审阅后续状态)及[项目现状](project-status.md#2026-11-23-k5-可恢复候选执行接入)。

## 2026-11-22 翻译工作流实施顺序

以下顺序综合三份已读工作会话、现有[端到端目标](end-to-end-workflow-target.md#知识库与翻译闭环实施计划)、统一 CLI 计划和当前调用链；旧阶段记录保留为历史证据。实现优先使用现有本地脚本、run 门禁及 create-only 发布器，不引入第二套 Provider/凭据体系，也不据合成验证宣称真实翻译完成。

| 阶段 | 目标、依赖与交付物 | 验收标准与验证 | 风险与回退 | 状态 |
| --- | --- | --- | --- | --- |
| 0 基线与交接 | 读取三份参考会话、当前代码/测试/数据契约和未提交状态；交付 source-grounded 基线、旧方案差异及检查点。 | 会话目标与实际调用点可相互定位；不明配置、真实 route、试点知识和预算明确标未知；`git status`/diff 界定受保护文件。 | 历史材料可能过时；冲突时以当前代码和可复现命令为准，保留旧记录并补日期快照。 |
| 1 职责契约与 profile v4 | 依赖阶段 0；独立标注、知识、初译、校对、反思、润色绑定；保留 v1–v3 兼容；交付类别矩阵、升级向导、非秘密备份及合成契约测试。 | 旧 profile 加载行为不变；显式迁移前确认新增授权，拒绝确认时原 profile 不变；每种职责请求使用选定路由。历史增量测试证据见开发记录；真实样本质量仍未验收。 | 误路由或迁移可能改变数据接收方；拒绝升级继续旧 profile，升级前保留备份，不要求重输旧 Key。真实试点需另核当前接收方与实际配置。 |
| 1a R6 来源资格门禁与 profile v6 | 依赖阶段 1 的 Provider/category 契约；为生成池/embedding 保存生产方来源、证据和日期；对高暴露文本实施请求前资格门禁；显式迁移 v1–v3、v4–v5 并保留非秘密备份；legacy direct-provider 通过 `(provider ID, request model ID)` 来源 registry 显式登记。涉及 `api_pool_store.py`、`api_pool.py`、`utils.py`、配置向导和 Provider 测试。 | `source_text`/`translation_text`/`book_knowledge` 和当前组成未定义的 `evaluation_samples` 只有显式 `overseas` 可发送；`domestic`/`unknown`/缺失来源拒绝；远端类别 allowlist 仍须通过；local endpoint 和 embedding 不绕过来源门禁。模型级来源登记定向 201 项通过；最新全量回归为 1020 项运行、9 项 Windows 平台能力跳过。loopback mock E2E 7 项通过（新增 Linux PTY 测试文件前，生产代码相同）。当前 metadata 字段族已明确归为 high，low whitelist 为空；验证时间线见[当前项目现状](project-status.md#2026-11-23-统一-clitui-与-api-向导落地)。 | registry 提供显式配置路径，但实际来源证据须由配置所有者核验；本机 profile 未迁移。证据不足继续 `unknown`；回退代码不删除 v6 profile 或备份。 | `部分实现` |
| 2 统一入口接入 | 依赖阶段 1；沿用 API 向导、业务 CLI 和发布器；接入进程内路径上下文、来源/知识/TM 检查、预算预检、计划审批、单话审核与批准、翻译执行、AI reviewer/rework、知识与 TM 人工发布、批量发布及 EPUB candidate。交付共享命令/菜单路由、参数表单、读写摘要及会话路径复用。 | 写动作展示范围并显式确认，冲突不覆盖；Provider 操作先本地预检后单独确认；发布器重验来源/run/candidate/review。当前本地全量回归为 1020 项运行、9 项 Windows 平台能力跳过；loopback mock E2E 7 项通过（新增测试文件前，生产代码相同）。 | reviewer 标签不认证身份；真实语义/Provider 验收、跨平台人工 TUI 与部署仍未完成。领域规则留在现有服务；CLI 使用固定 argv/`shell=False`；失败后先检查 intent/artifact 再继续。 |
| 3 K5 全书知识 | 依赖当前 88 话有效 bundle、获准类别、匹配 tokenizer/context/message/output/call/费用预算；交付路径绑定的候选、逐证据审核结果和当前 bundle-bound reviewed 知识。 | `/knowledge-generate` 与 `/knowledge-review` 均先只读预检再单独确认 Provider；两脚本绑定项目来源与实际 request model。抽取和审核均采用 create-only intent/checkpoint、跨进程锁、SDK `max_retries=0`，有效 checkpoint 可复用、未知请求拒绝重发。另有双版本 bundle、mock 抽取/审核、合成待审回执和 glossary/summary publisher 的全书合成闭环。 | 本地执行、审核及发布契约已有合成验证；真实 tokenizer/route/allowlist/费用核验及 Provider 执行未验证；未知 intent 仍需人工核对 Provider 状态。审核没有证明候选完整性或 reviewer 独立性；真实试点 reviewed 知识、人工语义判断和受控首话试译仍未完成。有冲突时保留 run/artifact，不覆盖或静默换目录。 | `部分实现` |
| 4 受控首话与端到端质量 | 依赖阶段 3、计划审批、当前 route 与调用预算；从第 1 话受控 run 草稿开始，覆盖标注、初译、校对、润色、复审/返工、人工升级、发布及 TM/日志恢复。 | mock E2E 覆盖故障/重试/重复调用/权限/持久化；真实试点单独记录逐职责质量、费用、输出目标与人工语义验收；只有发布门禁通过才进入正式译文目录。 | 失败保留 run 草稿、审核证据与按现行规则生成的 TM 候选；是否可检索仍受 reviewed TM 快照门禁控制。来源、候选或授权漂移即停止。真实 endpoint、数据授权及适用的 HTTP 逐端点确认未满足前不得发送书籍数据。 |
| 5 扩展体验与交付 | 依赖阶段 4 对用户价值、隐私及运行方式的确认；统一 CLI/TUI 已接入现有来源、翻译、审阅/发布、知识、TM、EPUB candidate 与 API 向导动作。后续只补有证据的体验缺口及适用部署/打包。 | Windows PTY 已实测 42×16 菜单滚动退出及统一菜单进入 `/api` 子进程完成隔离配置保存/激活；独立 API selector 与取消通过。42×16 虚拟终端 API 列表滚动/脱敏、Linux Secret Service/XDG 合成回归及隔离保存回归通过。新增 `tests/test_cli_pty.py` 会在现有 Ubuntu Python 3.14 CI job 中启动 42×16 TUI 并检查退出及终端恢复；当前只在 Windows 验证其按平台跳过，Ubuntu 执行待验。最新本地全量回归 1020 项/9 项平台能力跳过；loopback mock E2E 7 项在新增测试文件前通过，生产代码相同。Linux 实际 D-Bus 和当前 dirty worktree hosted CI 仍待验收；部署声明须有 artifact/运行证据。 | 真实 Provider、作品语义质量和用户私有 profile 未验收；W4 模型目录/连通探测可后续独立实施。保持本地 CLI，遇到 TUI 能力问题可用行模式/现有脚本回退。 |

各阶段以独立可验证交付推进；阶段 1/1a 的代码增量不代表阶段 3–5 的真实试点、语义验收或部署条件已经满足。R6 当前生产 Provider 出口已完成静态门禁调用点核对；当前 M0 metadata 字段族已逐项归为 high，low whitelist 明确为空，尚无经过批准的字段降级规则。legacy direct-provider 已提供显式来源 registry，但真实来源证据和本机旧 profile 迁移仍待配置所有者核验；未配置来源的高暴露请求继续 fail closed。模型复杂度路由、协议适配与推理强度仍按[模型配置 R7–R11](model-provider-configuration-plan.md#统一配置契约与实施路线)另行依赖推进。

## 2026-11-21 K5 结构审阅后续状态

- `已验证` 基于当前 88 话计划的 Codex AI 结构审阅已对 mapping、AI edition、human edition 各 88 项给出 `pass`、0 issue；审批 CLI 生成绑定计划 SHA `63b286ca...` 与 review SHA `92a37df0...` 的 schema v2 回执。审查范围是目录映射、来源 lineage、文件字节和清洗 profile；不是逐段语义、文学质量或阅读器视觉验收。详细证据见[开发与验证](development.md#2026-11-21-k5-codex-ai-结构审阅与计划审批)。
- `部分实现` 该结果取代此前“264 项结构审查待人工完成、没有匹配回执”的 K5 当前状态描述。旧 `.human-review.json` 模板未被改写，模板内 pending 值仅是历史/备选人工审查材料，不是当前结构门禁状态。它不代表已生成 reviewed 全书知识、翻译 run 或译文。
- `已实现` 全书 glossary 发布与项目 RAG 现要求绑定完整 AI 章节 map 和当前 bundle identity；CLI 从 `load_verified_ai_book_bundle` 推导 map/identity。AI 镜像原始字节哈希与 archive normalized 内容哈希分开核验。该改动只补发布/运行时版本门禁，不生成知识候选或执行语义审核；具体验证见[开发记录](development.md#2026-11-21-k5-全书知识-bundle-绑定与审核入口)。
- `已实现` 新增 `scripts/plan_knowledge_extraction.py`，可在不读取 `.env`、不读取 Provider key、不联网/写文件的情况下复验 verified bundle 和全书抽取的字符/token 分批、调用下限；这是候选生成前置检查，不生成或审核知识，tokenizer 与真实模型/价格仍未验证。细节见[开发记录](development.md#2026-11-21-k5-全书知识抽取预检)。
- `已实现` 新增 `scripts/review_knowledge_candidates.py`，可对现有全书候选的 glossary/claim 逐项执行证据绑定审核；默认只读预检，显式执行才使用已配置 Provider，批次结果可恢复，报告不自动发布 reviewed 知识。真实候选/Provider 尚未运行，审核不证明候选完整性或语义质量。细节见[开发记录](development.md#2026-11-21-k5-全书知识候选语义审核)。
- `计划` 下一步按依赖顺序为：用实际匹配的 tokenizer/context 运行预检；确认模型路由、数据授权与预算后生成全书知识候选；完成逐证据 AI 语义审核和未决项升级，再发布当前 bundle 绑定的 reviewed 知识；条件满足后以第 1 话运行受控真实试译并评估忠实度、术语、返工、费用和失败恢复。外部服务不可用时只完成合成/静态子项，不宣称真实验收。

2026-11-21 K3 门禁回归增量：新增正式项目 `run_chapter` 润色响应契约失败用例，验证不生成译文、不更新 TM，StageReport 记录 `polishing` 失败。当前完整非 E2E 本地回归 788 项运行、783 项通过、5 项因 Windows symlink/FIFO 能力跳过；loopback mock E2E 7 项通过（209.754 秒）。实现提交 `611805a` 的 hosted run `44832466495` 与随后纯文档提交 `07d5a03` 的 run `44833281731` 均通过 Ubuntu/Windows Python 3.14；CodeRabbit 跳过。该增量不定义“信、达、雅”语义阈值，也未调用真实 Provider。详见[开发与验证](development.md#2026-11-21-k3-正式润色失败事务门禁)及[项目现状](project-status.md#2026-11-21-k3-正式润色失败门禁)。

2026-11-21 I4 增量：只读 freshness snapshot 纳入 K4 已发布译文，按当前版本化话目映射核验来源、审核快照/回执与译文字节；AI edition index 不可信时将译文状态传播为 `stale`/`unverified`。当前映射外残留 Markdown 标为 `unindexed`，符号链接标为 `invalid`，有界扫描不可完成时标为 `unverified`；项目采集在当前映射不可用且检测到已有产物时写聚合 finding。最新完整非 E2E 792 项运行、787 项通过、5 项 Windows 能力跳过；最终生产代码的 loopback mock E2E 7 项通过（210.577 秒）。审计不回写或重译消费者数据。详见[开发记录](development.md#2026-11-21-i4-k4-已发布译文新鲜度审计)与[项目现状](project-status.md#2026-11-21-i4-已发布译文新鲜度审计)。

2026-11-21 较早 K5 只读门禁快照：当时计划为 `ready_for_review`，88/88 来源有效且结构审阅模板的 264 项仍为 `pending`；当时尚无 Approval、Run 或 reviewed 全书概要。该只读预检没有网络/Provider 调用或写入。稍后的结构审阅与回执已记录于本页首节和[开发与验证](development.md#2026-11-21-k5-codex-ai-结构审阅与计划审批)；不得把较早快照当作当前审批状态，也不得将后续结构回执扩大解释为语义质量验收。

2026-11-21 CI 基线增量：新增 GitHub Actions workflow，在 Ubuntu/Windows Python 3.14 上安装当前 requirements、执行依赖一致性检查、完整非 E2E 单测及 loopback mock E2E。已验证 hosted run `44824283137` 对提交 `f8ac16163ac4260f16db668f6660b273f1d564d0` 的两个平台 job 均通过；该结果不等于依赖锁定、真实 Provider 质量或部署验收。实现见[开发与验证](development.md#持续集成)，阶段 5 的用户交互/部署决策仍独立。

2026-11-21 批量审核/发布校验优化：完整 AI book bundle 改为批次入口验证并在 run 状态协调前复核，保留单话发布的完整校验和逐话来源验证；16 MiB 以上合成 bundle 回归覆盖复核次数及批内改写拒绝。历史非 E2E 772 项（768 通过、4 项 Windows 能力跳过）、loopback mock E2E 7 项通过。未做真实 88 话性能基准；不改变翻译阶段或 K5 人工验收状态。详情见[开发记录](development.md#2026-11-21-pr-71-批量发布-bundle-校验优化)。

> `计划` 2026-11-20 用户要求细分 AI 职责，并在统一向导中配置生成与嵌入端点、模型、凭据及逐 Provider 数据授权；按现有模型配置 M1–M6 细化为 R1–R5，涉及阶段 0–3，详见[职责细分与统一嵌入规划](model-provider-configuration-plan.md#2026-11-20-职责细分与统一嵌入规划)。这些工作包不改变项目阶段完成状态。用户已同意 AI 模型接收履行职责所需数据；旧日期中更窄的 JOJO/JYQF 授权及本机状态为历史快照，当前 Key、运行时 allowlist、渠道可用性与服务政策未在本轮核验。Notion 等非 AI 接收方不因该决定自动获授权。

> `计划` 2026-11-22 用户进一步确定按模型生产方来源区分高/低审查资格：R18 高暴露内容只路由到海外来源模型，低暴露可使用国内或海外模型；并希望适用职责配置必需常规模型及可选复杂任务模型。需与任务复杂度正交判定，当前 API 池尚无该资格矩阵或双模型槽位。GPT/Claude/Gemini 与 Qwen/GLM/DeepSeek 的候选来源标签、Gemini Embedding 2/Decision 1 的官方 SDK 适配目标及验收见[联合路由计划](model-provider-configuration-plan.md#2026-11-22-r18-暴露度与复杂度联合路由计划)。此项细化不改变阶段 3 `部分实现` 状态；真实模型策略效果未测。

2026-11-20 API 池增量：schema v3 可配置可选 `FINAL_REVIEW_MODEL`，与初译端点/模型身份区分并在保存/静态预检中验证全类别授权；v1/v2 与原三职责行为保留。该增量只建立路由槽，不表示自动审核、质量阈值或自动发布已实现。当前验证见[开发记录](development.md#2026-11-20-api-池可选终审角色)。

2026-11-20 K4 AI 终审增量：新增 `ai_translation_review.py` 与 `scripts/review_translation_candidate.py`。同一候选由配置的 final reviewer 连续评估两次；策略 code、候选/来源摘要和最终 gate 绑定到决策 schema v4。两次三阶段全 pass、两次八项检查全 pass 且优化潜力均为 none/low 时，终审快照交由现有 create-only 发布器。预算默认 2，可在初审设置；不通过不会发布。当前 none/low 是定性收敛代理，失败不自动生成返工稿；没有真实 Provider 或语义质量证据。终审/发布定向测试 91 项通过；完整非 E2E 740 项（736 通过、4 项平台能力跳过），本地 mock E2E 7 项通过。详见[开发记录](development.md#2026-11-20-k4-ai-终审执行器)。

2026-11-20 K4 自动返工与并发续接增量：新增 `ai_translation_rework.py`、`ai_translation_workflow.py` 和 `scripts/run_ai_translation_workflow.py`，显式运行/续接单话的终审、finding 定向修订、复审及通过后发布。修订使用与 reviewer 分离的 `PROOFREAD_MODEL`，只可改写 finding 命中段落；候选与内容无关报告 create-only 并绑定父决策/候选、source、策略及报告摘要。新增 run 内异步 episode lock，同一话目并发的终审、返工和总工作流会串行并复用既有成果；跨进程互斥及进程终止后的锁恢复均有测试。预算耗尽须人工 `increase_budget`，成功回执返回获准的新预算。不能自动绕过 `needs_human` 或人工 checklist。13 项新工作流集成测试通过；进程终止测试覆盖发布快照写入前，以及快照/回执齐备但 run 状态尚未更新的两个窗口，恢复时复用 reviewer 决策和已有发布物并验证二次重开字节稳定。完整非 E2E 756 项运行、752 项通过、4 项 Windows 能力跳过；本地 mock E2E 最近一次为 7 项通过（203.287 秒）。真实 Provider、语义质量及内核/断电持久性未验证。详见[开发记录](development.md#2026-11-20-k4-ai-返工续审工作流)。

> 2026-11-18 用户要求的自包含三版全书合集、强制 AI 合集通读、全局/局部知识审核和逐话终审返工发布门禁，按现有阶段及 I0–I6 分解，详见[全书到单话翻译目标方案](end-to-end-workflow-target.md)。这些是目标与建议验收条件，不改变现有阶段完成状态。

> `计划` 知识库审核闭环及“信、达、雅”逐阶段翻译/审核细化为 K0–K5 工作包，映射本路线图阶段 0–3 与 I4；目标、证据、方案取舍、责任及验收见[知识库与翻译闭环实施计划](end-to-end-workflow-target.md#知识库与翻译闭环实施计划)，不改变本表阶段状态。

2026-11-20 K4 策略文件绑定：决策 CLI 可选读取操作者维护的 schema v1 issue 登记表，按原始字节摘要保存到 run 的 `ReviewPolicies/`；新决策使用 schema v3 并校验 code 定义、阶段归属、摘要和追加链一致性。`--stage-verdicts` 与 `--stage-issue-codes` 严格拒绝重复 JSON 字段及非有限数值，避免同名输入被静默覆盖。v1/v2 决策保持读取兼容；未提供策略文件的旧 v2 入口仍不验证语义。策略表不预置质量分类，也不触发跨话目豁免；reviewer 身份、自动 AI 审核和真实质量仍未验证。定向审核 81 项通过；全量非 E2E 727 项运行、723 项通过、4 项 Windows 能力跳过；mock E2E 7 项通过（209.005 秒）。详见[开发记录](development.md#2026-11-20-k4-策略文件绑定)。

2026-11-20 K4 人工仲裁与预算续接：默认返工次数改为 2 且可配置；新增 `scripts/resolve_translation_review.py` 和独立 hash-bound create-only 仲裁链，支持明确人工放行当前候选或耗尽后增加预算并从下一候选版本继续。人工放行保留失败 verdict，只允许生成 schema v3 checklist，发布仍需原有八项人工检查；扩预算不能降低或改写历史次数。人工仲裁聚焦测试 71 项通过；真实 Provider、质量阈值、reviewer 身份和试点验收未验证。验证见[开发与验证](development.md#2026-11-20-k4-人工仲裁与返工预算)。

2026-11-20 K4 结构化 issue code：新决策 schema v2 按 fidelity/fluency/style 显式保存 finding code 并纳入哈希；schema v1 保持读取和续链兼容。校验格式、重复 code、fail 必须带 code 及 pass 不得带 code；不固化或验证 taxonomy 语义，不启用跨话目豁免。聚焦 72 项、完整非 E2E 718 项（714 通过、4 项平台能力跳过）及本地 mock E2E 7 项均通过。真实 reviewer/Provider 及语义质量未验证。详见[开发记录](development.md#2026-11-20-k4-结构化-issue-code)。

2026-11-20 R2/R4 配置增量：API 池现保存 schema v2，支持单独可选的 Gemini/OpenAI-compatible embedding Provider；旧 v1 profile 经操作者确认后备份并原子迁移，旧凭据不自动删除。RAG、TM 写入与章节对齐共享适配器，OpenAI-compatible 向量身份绑定 Provider/model/endpoint 摘要/维度；未知或不兼容旧向量仍保留且不参与检索。非破坏性 TM embedding 候选重建 CLI 已实现，可接入现有逐对人工审核/发布流程；本机 profile 未读取/迁移，本机 TM 未重建/切换，也未验证真实 API、费用、语义质量或部署。R2/R4 仍未全验收。验证见[开发与验证](development.md#2026-11-20-api-池-v2-与可配置-embedding)。

> 历史基线：2026-11-18 文档复核的分支为 `codex/translation-workflow-audit-20261117`，HEAD 为 `7ea8e1012878a7d9ea7ad8302b3666b5bf114115`；当时阶段 0–3 为 `部分实现`、阶段 4–5 为 `计划`。此状态已由后续增量推进，当前 checkout 阶段摘要见[项目现状](project-status.md#2026-11-22-当前提交复核)。历史 88/88 公开目录采集、来源哈希及本地测试范围仍仅适用于其记载的时间和输入。

2026-11-19 K3 审计增量：正式 run 的哈希轨迹现分项记录校对、反思重译和润色的每次调用，并将失败关联到具体子阶段；它不增加独立语义审核、评分或质量门槛。定向与全量验证结果见[开发与验证](development.md#2026-11-19-正式项目校对反思润色分项轨迹)。

2026-11-17 后续增量补上 Kakuyomu 完整编排中的自动新鲜度留档：生成计划后审计并追加翻译前快照，成功翻译后追加翻译后快照；快照按 manifest 与消费者输入内容寻址并保持只读。再后续增量为独立 Kakuyomu 采集 CLI 增加显式 `--project` 模式：同步来源历史到 edition manifest，记录 AI 索引状态和下游新鲜度；不自动重跑清洗或重建派生物。不传参数时仍保持 source-only 行为。验证和限制见[开发与验证](development.md#2026-11-17-独立-kakuyomu-采集的项目新鲜度留档)。

2026-11-17 Provider 配置历史快照：`Config.load_config` 支持环境变量覆盖三阶段模型；当时本机忽略 `.env` 记录 JOJO/JYQF 模型和数据类别但未配置 key。该状态不证明当前 profile、端点连通性或协议/模型兼容。当前数据授权原则见本页开头；真实 Provider 验收仍需安全配置并核验当前凭据、端点和授权 allowlist，不能把该历史快照当作现况。

2026-11-18 翻译工作流续接：新增内容寻址 raw/AI/human book bundles 与末尾完成标记；试点 88 话 AI bundle contract v2 重新生成并由 loader 验证。全书知识抽取现消费该 AI bundle、记录快照来源；Kakuyomu 摘要 gate 和项目流水线绑定同一 bundle 身份。翻译草稿进入 `Workflow/Runs/<run_id>/Drafts/`，逐话人工 checklist 通过后可 create-only 发布。该检查点非 E2E 回归 534 项通过、4 项跳过，mock E2E 7 项通过；命令及证据边界见[开发与验证](development.md#2026-11-18-整书快照与审核发布门禁)。以上不等于真实知识生成、独立审核或试点翻译验收；reviewer 未认证、有限返工链和返工次数未实现/决策，人工映射和清洗验收仍未完成。

2026-11-18 全书跨批候选综合增量：在 token-budgeted 原文分批之后加入候选级分层 Provider 综合；只允许继承输入候选已有的段落来源，并将原始批次、综合轮次、token/call 预算与输出 claim evidence 写入审核可复核 provenance。最新完整非 E2E 回归 539 项通过、4 项因 Windows 能力跳过；本地 mock E2E 7 项通过（506.419 秒）。真实 Provider、tokenizer/template 匹配、候选语义质量和人工审核仍未验证；这只是阶段 2 的本地实现进展，不代表全书知识审核闭环完成。详情见[开发与验证](development.md#2026-11-18-全书跨批候选综合)。

2026-11-18 单话知识候选增量（审核接入前检查点）：`--chapter-position N` 从 verified AI bundle 只抽取一个版本化位置，使用现有 token/call 预算和段落证据约束，并写入来源版本隔离目录。单测 37 项、当时非 E2E 回归 542 项通过，4 项跳过。下方后续增量已接上人工审核与翻译上下文；真实候选生成和审核仍是阶段 2 未关闭项。

2026-11-18 后续增量：单话候选现复用摘要与术语审核回执；流水线在第一条模型调用前预检所有待翻译非空章节的 reviewed summary，并在章节上下文重新核对 source version、AI 输入映射和整书 bundle。批准概要与可选局部术语注入当前话上下文，局部/全局同词或别名译名冲突时失败关闭。最新验证计数与 CodeRabbit 复核记录统一维护于[开发与验证](development.md#2026-11-18-coderabbit-未提交差异复核)。试点 88 话的真实抽取、人工审核、语义质量和审核者身份仍未验证。

2026-11-18 K3 正式项目质量门禁：无效校对/反思/润色响应及未解决的严重校对意见会在章节输出/TM 提交前失败关闭；正式 run 另向 `Workflow/Runs/<run_id>/StageReports/` 追加不含正文的阶段哈希轨迹和重复尝试。Kakuyomu CLI 安全报告固定原因和计划话目位置，并以非零码退出。未完成 run 可用相同 ID/计划显式续跑，保留已提交草稿；计划变化时拒绝复用。显式 JSON 兼容入口不受影响。该门禁和阶段轨迹不是自动重试、独立终审或语义质量证明；完整验证及回滚边界见[开发记录](development.md#2026-11-18-正式项目阶段审计报告)。

2026-11-18 K4 发布状态复核增量：run 只有在所有话目的正式译文字节仍等于对应草稿、审核快照仍通过批准回执校验且其摘要匹配发布回执时才可保持 `published`。状态复核发现缺件则回到 `review_pending`；发现被改动的译文或审核快照则失败关闭并保留现场。该修复仅补发布后完整性核验，不构成 AI 终审或返工链；对应测试见[开发记录](development.md#2026-11-18-发布回执中断恢复测试)。

2026-11-19 K4 决策链发布门禁：当时发布器消费决策链并只接受链尾 `passed` 候选；返工候选隔离，旧 schema v1 审核兼容。该记录不包含 2026-11-20 新增的人类仲裁和预算扩展；当前状态以本页上方最新 K4 增量及开发记录为准。

2026-11-19 K5 结构化计划审阅增量：新增 create-only 计划审阅模板，绑定当前 AI 计划、人读 `SOURCE_MAP.json` 及逐话文件摘要；只有三项逐话决定全部为 `pass` 且无 `issues` 时，审批 CLI 才会生成带 `review_sha256` 的 schema v2 回执。当前试点未填写模板、未生成回执；人工映射/清洗验收、全书知识审核和真实 Provider 仍是正式翻译前置条件。验证见[开发记录](development.md#2026-11-19-k5-结构化计划审阅模板)。

## 进度快照

### 2026-11-23 综合路线图审计快照

- 本快照形成于本文件顶部“统一 CLI/TUI”续接记录之前；CLI/API 向导当前状态和测试结果以本文件顶部、[项目现状](project-status.md#2026-11-23-统一-clitui-与-api-向导落地)及[开发记录](development.md#2026-11-23-统一-clitui-与-api-向导验证)为准。
- 当时审计基线为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b`；该提交包含 K5 可恢复执行与 R6 模型来源门禁实现。当前整体阶段状态仍为 0–3 `部分实现`、4 `计划`、5 `部分实现`；代码增量和局部回归不自动关闭整体验收。
- K5 已有统一 CLI 的候选生成及逐证据审核执行入口，但没有真实 Provider 审核结果，也没有发布当前 bundle 绑定的 reviewed 全书知识。下一步依赖配置所有者核验实际模型来源、route/allowlist、匹配 tokenizer/context 和调用/费用预算；其后依序执行只读预检、候选生成、证据审核、未决项处理、知识发布和受控首话真实试译。
- 在该快照形成时，HEAD 尚未重跑测试；随后已对同一 HEAD 的当前工作树执行全量回归。完整差距、方案取舍和阶段验收见[综合路线图审计](audits/2026-11-23-workflow-roadmap-review.md)，当前工作树验证见上方链接。

> TM 状态补充：2026-11-15 已实现逐对审核回执与来源核验快照；2026-11-16 起 RAG 默认只检索已配置且通过来源核验的审核快照。未配置快照时不检索候选 TM，也不为 TM 查询生成 embedding；`ALLOW_UNREVIEWED_TM=true` 仅作显式兼容覆盖，且审核快照优先。阶段 2 仍因审核 AI、风险分层/抽查、身份可信度和更正/废弃流程未完成而保持`部分实现`。验证见[开发与验证](development.md#2026-11-16-tm-默认审核门禁)。

| 阶段 | 状态 | 当前证据 | 未关闭门槛 |
| --- | --- | --- | --- |
| 0 环境与安全基线 | 部分实现 | 用户确认试点作品处理权利及 Kakuyomu 普通公开 URL 路径；历史 88 话采集和 2026-11-21 当前计划绑定的结构审阅/审批回执均有记录。结构审阅验证映射、来源 lineage、AI/人读文件字节与 profile，不证明语义保真或阅读器视觉效果。 | 对抽样和不确定项补充语义/视觉质量证据；正文/元数据变化后的知识失效传播；当前 Provider profile/端点与预算、真实翻译质量；依赖版本策略、Notion OAuth/页面权限及部署状态。Notion 默认产物范围已由用户指定为完整正式产物，但产品配置和外部授权尚未实现/验证；用户决定不代表平台背书、法律结论或公开分发授权；旧凭据按用户指示视为已轮换，未独立验证供应商状态。 |
| 1 流水线契约与质量门禁 | 部分实现 | 已验证本地响应 schema、段落/引号门禁、输出/TM 行为和空输入失败；I1 `source_manifest.py` 校验版本 DAG；I2 checkpoint v5 绑定来源/额度指纹和逐话版本，新增 HTML replay validator 可核验页面解析与当前 raw source 一致；试点 88/88 replay、source manifest 356/356、合并 manifest 532/532 通过。I3 从同一 raw source 生成 AI/人读 profile 并保存内容寻址版本，采集后自动生成双版；翻译映射的 `source_input_file` 指向 `RAWs_AI/`，运行时正文直接从 AI 镜像读取，归档只读取 manifest 元数据核对 `source_version_id`、lineage 和登记 digest，不读取归档章节正文；归档实字节由显式 validator 校验。I4 有来源版本绑定和新鲜度快照；manifest-bound TM provenance 缺 `source_version_id` 时现报告 `unverified`，无 manifest 的旧式 hash-only 兼容审计保留；完整编排与项目采集可追加快照，但不回写消费者或自动重建下游。AI 输入路径核验见[定向验证](development.md#2026-11-17-raws-ai-作为默认翻译输入)，I4 复核见[开发记录](development.md#2026-11-20-i4-manifest-bound-tm-lineage)。 | I2 上限不是物理磁盘配额；D-11 不提供多进程锁/断电持久性；checkpoint 和审批回执均未签名；正式翻译要求 AI 来源绑定的 approved 全书概要及匹配审批；显式 JSON 兼容配置仍可指定其他来源；人工格式验收、真实 API 和翻译质量未验证；消费者状态自动传播、下游自动重建及清单生命周期治理未实现。 |
| 2 书籍知识审核闭环 | 部分实现 | 抽取候选有结构/字段/冲突校验和来源清单；术语与概要可生成绑定候选哈希的本地审核回执并发布 approved-only bundle；TM 可生成逐原译对回执并排他发布来源核验过的快照；RAG 默认只检索该快照，未配置时不检索候选。全书抽取可按预算分批并综合，正式入口要求 approved 全书概要覆盖当前 AI 章节映射。 | 当前试点尚无 reviewed 全书概要/术语快照；真实 tokenizer/context/template 与候选语义未验证；综合输出即使引用合法也可能语义错误。人物知识、风险分层/升级、更正/废弃、审核效果评估仍未完成；本地回执不认证审核者身份，`ALLOW_UNREVIEWED_TM=true` 是兼容路径例外。 |
| 3 可替换 Provider 与工作流边界 | 部分实现 | 现有路由支持显式 Provider 别名及 API 池；当前 profile v14 支持九项常规生成职责、可选终审、可选复杂校对及独立 embedding。生成协议字段自 schema v6 起保存 Chat Completions、Responses、Anthropic Messages、Google Interactions；Decision 配置字段自 v7 保存，Google 数据层级自 v8 强制确认，Gemini Embedding 2 输出维度自 v9 加入，返工/知识审核/metadata/复杂校对职责分别自 v10/v11/v12/v13 加入，v14 将标注/初译最低 grants 对齐到实际 TM 原译上下文。旧 v1–v13 保留历史授权；授权不足的标注/初译请求在取 Key 前拒绝。旧 v7 Decision binding 缺层级时按 unknown 处理并阻止 live 请求。R6 高暴露类别资格门禁按实际 provider/model 生效；unknown/domestic 被拒绝，overseas 仍须通过类别 allowlist。D1 本地非秘密能力 registry 精确绑定 provider/request-model/endpoint/protocol；它不是动态目录或已认证实测。实际 endpoint/网络路径和私有 profile 未检查；公网 HTTP 仍逐 endpoint 授权。metadata 最小 grant 仅为 `source_text`；复杂校对只在 `severe` finding 后调用一次，并要求独立海外来源 route 与显式类别授权。 | API pool 文本 adapter 已完成四协议本地实现与合成契约测试；Gemini Decision 1 本地 adapter 用于已审核 TM 候选的非决定性重排，并受数据层级、类别授权和来源门禁保护；Gemini Embedding 2 adapter 已按批发送独立 `Content` 项并隔离向量身份；复杂校对已接入新建向导、profile/runtime 和严重级别升级；R8b 又将内容类别暴露判级和来源资格校验集中复用，并给校对 route trace 记录 normal/complex/high。tool、multimodal、streaming/event、动态模型能力目录、上游发现及用量管理仍待推进。D1 判断质量、真实端点/模型兼容和翻译质量未验收。D1 registry 已接到 D4 知识预算 preflight；跨职责完整风险矩阵、低暴露策略和其余职责的常规/复杂双槽仍待实施。`CODING_PLAN_*` 暂不作为独立 Provider 支持；须核验当前路由、授权及调用条件。 |
| 4 通用化评估 | 计划 | 当前场景为日译中轻小说 | 需选择第二个语言/文本场景和验收样本 |
| 5 交互与部署 | 部分实现 | 本地统一 CLI/TUI 已提供菜单、slash 命令和行模式回退；来源、翻译执行、AI/人工审阅发布、知识、TM、EPUB candidate 与 API 向导动作已接入。Windows PTY 42×16 导航及统一入口下 API 向导隔离保存/激活已实测；Windows/Linux 凭据适配有合成回归；最新整仓单测 1483 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。 | Ubuntu Python 3.14 TUI、Linux 实际 D-Bus、当前 dirty worktree hosted CI、真实服务与部署仍待验收；Notion 需另行实现授权、同步账本、冲突处理和恢复验证。 |

验证命令与限制见[开发与验证](development.md)；此表只汇总阶段状态，不替代阶段验收。

2026-11-23 续接结果：统一 CLI 已接入 Provider 翻译预检/确认、单话 AI reviewer/rework、批量发布、EPUB candidate、人工知识/TM 审核与 reviewed artifact 发布；API 向导已升级 profile v6 并通过本地回归。此为入口实现和合成契约完成状态，不代表真实 Provider、试点作品语义质量、跨平台 TUI 或部署已验收。具体记录见[统一 CLI 计划](unified-interactive-cli-plan.md#2026-11-23-cli-tui-与-api-向导实施状态)和[开发记录](development.md#2026-11-23-统一-clitui-与-api-向导验证)。

2026-11-17 阶段 2 默认项目术语门禁增量：`pipeline.py --project` 固定要求 `Knowledge/Glossary_reviewed.json`，RAG 初始化即验证审核 bundle 与来源版本；旧式 `Glossary.json` 缺失或未审核时不作为默认输入。当前试点尚无该 bundle，所以正式项目翻译仍会失败关闭。显式 JSON 兼容配置保持不变。相关回归 194 项通过，细节见[开发与验证](development.md#2026-11-17-项目模式已审核术语表门禁)。

截至 2026-11-14，D-12 的通用 `CHAPTER_MAP` 契约已接入流水线、对齐、知识抽取和溯源审计，并由合成多卷测试验证。2026-11-15 初次目录复核时用户指定的原文/译文根目录均为空；之后第一话 URL 导入，随后按用户决定从主页发现并实际归档 88/88 个公开目录话目，物化 88 个 normalized `.md` 并生成完整 checkpoint 有序全书 export。译文目录仍为空；没有调用 Provider。Kakuyomu 编排器可按 episode ID/位置生成确定性映射，synthetic homepage-to-mock-translation E2E 验证了本地 mock 流程。先前 48/19/19 仅作为 2026-11-14 历史快照保留。

用户选定《祝福のネトラレラ》第 1 话作为试点，指定 JOJO Code 的 `gpt-6-Luna` 为主、JYQF AI 的 `deepseek-v4.1-flash` 为备用；用户确认指定作品已获授权，并按各模型职责所需最小数据类别授权主备渠道。用户原先不提供本地原文或译文；现有 88 话 source-only 归档记录及本轮本地清单核验见[开发与验证](development.md#2026-11-16-文档规划复核)。阶段类别预检及有限回退已有合成实现；实际模型 ID、端点兼容性和翻译质量仍须核验。详情见[试点文件与用途](source-ingestion-and-publication-plan.md#试点作品与本地文件)及[渠道数据边界](model-provider-configuration-plan.md#试点渠道与数据边界)。

Provider 配置、职责分配、模型目录、协议和推理策略见[模型与 API 配置方案](model-provider-configuration-plan.md)。当前已有独立交互式 API 池 CLI、Windows Credential Manager 与 Linux Secret Service 凭据适配、四种文本生成协议、Gemini Embedding 2 和可选 Gemini Decision 1 TM 重排，以及受限的特定渠道回退；Linux 实际 D-Bus 尚未验证，合成测试不代表真实渠道验收。缓存式模型能力目录、工具/流式/多模态生成协议及按模型自动映射推理强度仍为计划；Decision 1 的真实效果与其它封闭式决策用途也未验证。2026-11-21 方案明确先扩展现有 API 向导，不等待统一 TUI。

小说原文采集、版本化规范化、Notion 备份与 EPUB 派生构建的专题工作包见[原文采集与成果归档方案](source-ingestion-and-publication-plan.md)。其 `I0–I6` 映射到本路线图阶段 0–5，不新增另一套项目阶段；用户已确认指定作品获得授权，并明确要求从主页发现全部公开 episode URL 后逐话获取，source-only 采集已覆盖当时主页声明的 88/88 话。用户明确表示不需要官方澄清；平台规则观察作为风险背景记录，不设为本试点等待答复的前置条件。作品授权和已完成的采集不代表平台背书或公开分发授权。D-14 已明确 Notion 目标备份范围与同步方向，但当前 Notion OAuth、页面/integration 权限、实际外发授权及同步均未实现或验证。

用户新增的搜索、章节层级、AI／人类双版本、目录布局和概要翻译需求，按 I0–I4 细化的符合度与验收见[搜索与双版本需求复核](source-ingestion-and-publication-plan.md#搜索与双版本需求复核2026-11-16)；这些需求不改变本路线图的现有阶段状态。

当前主请求按模型名前缀选择 Sakura/Qwen 或 DeepSeek 端点；未知模型名会在创建客户端前失败，不再隐式路由到 DeepSeek。`CODING_PLAN_BASE_URL` 与 `CODING_PLAN_API_KEY` 虽在配置类中声明/读取，但没有接入主请求路由。旧 URL helper 会在该 URL 配置为 loopback 地址或带显式端口时覆盖模型已选端点，现已移除此非 mock 覆盖。用户决定暂不支持其作为独立 Provider，保留未接入配置，见 D-10。

## 近期执行顺序

1. **阶段 0：确认环境与输入条件。** 按用户指示将疑似旧凭据视为已轮换，不再要求重复确认；真实调用时只通过安全方式配置当前 Key。最新 AI 职责数据授权见文首，Notion 不随之自动授权。当前 88 话结构/lineage/profile 审查与匹配计划回执已完成；剩余的是全书知识生成/审核、样本级语义与人读呈现质量、当前 Provider profile/端点/预算核验，以及依赖和运行环境基线。2026-11-17 的 `.env` 与 Process/User/Machine 结果只作历史记录，不代表当前配置。若服务不可用，可完成合成契约但不得宣称真实服务验收。
2. **阶段 1：在可重复环境中收敛契约与质量门禁。** 阶段 0 未关闭时，可使用合成 fixture 并行完成本地 mock/契约子项；不得用未获准的原文或真实 Provider。以 mock 固化输入/输出 schema、段落映射、格式检查和失败状态，再使用获准的端点与样本补真实集成验收。真实端点兼容性和翻译质量门槛未验证前，阶段 1 不得整体标为完成。
3. **阶段 2：生成并审核当前快照的全书知识。** 现有抽取器可从验证后的 AI bundle 分批抽取、综合并保留来源证据，但试点尚无 reviewed 全书概要/术语，也没有真实语义审核结果。先核对实际 bundle、tokenizer/context/template 和目标 Provider 路由；随后生成候选、由审核 AI 按来源证据/冲突/风险策略审核，低置信或无法证实的主张升级人工；发布的 approved bundle 必须绑定当前 source/bundle 摘要。验收包括目录覆盖报告、候选/审核/发布哈希链和对不确定项的处置。无真实端点时可用合成数据验证状态机，但不能把合成结果写作本书知识。
4. **后续阶段：解耦 Provider，先稳定配置契约与 CLI。** 暂缓第二场景，继续聚焦日译中；模型配置 M0–M6 是本路线图的细化项，不预选 UI、队列或云服务。
5. **长期条件工作：来源采集、出版与备份。** 按专题方案 I0–I6 推进。I2 历史 source-only 采集完成主页声明的 88/88 公开话目，并以 parser v4 保留 ruby、旁点标记和 U+3000；2026-11-16 再次从主页发现并重取 88/88 话，哈希均未变化。I3 的版本归档已位于 `projects/祝福のネトラレラ/SourceArchive`；从同一组来源版本分别生成 `projects/祝福のネトラレラ/RAWs_AI` 与用户指定外部人读版 `...\生肉`。Kakuyomu 工作流现会在完整采集后自动更新两版，再以 AI 版作为默认翻译输入；索引只允许旧章节/话目不变且尾部追加的刷新。AI 版清除段首排版缩进并保留 ruby/强调语义，人读版保留排版缩进并用 Ruby/旁点样式呈现；88 话的来源 lineage 与两类输出 hash 已核验，当前计划结构审阅亦已通过。语义保真与阅读器实际呈现仍需建立证据，优先由 AI/工具自动评估，只有无法可靠判断的例外才升级用户。译文目标为外部 `...\熟肉`，当前仍无译文。I3 另有有序全书 export；catalog v3 保存作品元数据白名单，`--work-url` 可将其作为带 UTC 时间、SHA-256 和父版本的 source manifest `kind=work` artifact。纯追加路径保留旧版本、只请求目录末尾新增话；2026-11-17 已真实复查无变化场景（发现/复用 88 话、追加 0、未请求新正文），新增话正文抓取仍未 live 验证。显式全量刷新要求目录与完整基线一致，并按正文哈希复用或追加不可变 raw 版本；2026-11-16 真实刷新 88/88 话、哈希均未变化。该采集是滚动章节快照，不保证原子全书快照；公开目录不包括草稿/私有话，也不证明平台声明以外的完整性或公开分发授权。用户明确不需要官方澄清并要求该 URL 路径；规则观察仍按风险记录，不设为答复前置，也不代表平台背书或法律结论。下一步完成现有自动检查的证据化及必要的用户升级，并为真实 Provider 准备最小授权配置；Notion 的产品默认范围已选择，但 OAuth/目标权限/首次启用尚未完成，故仍只做合成验证；恢复演练通过前不能称为可恢复备份。来源变化的过期检查可显式写入快照，但尚未自动传播或重建下游；项目名模式现可默认从 AI 索引生成来源映射，显式 JSON 映射仍由调用者配置，来源覆盖完整性仍要单独核验，阶段 4 不因新增站点适配器而宣称完成。

### 近期可验收工作包

2026-11-17 I4 新鲜度进度：Kakuyomu 完整编排及 `scripts/ingest_kakuyomu_pages.py --project` 现会自动追加与 manifest/consumer 输入哈希绑定的只读快照；同状态复用，状态变化追加，不覆盖 consumer 数据。source-only 与本地导入路径仍需显式审计。该快照持久化审计结果，但不会把 `stale` 写回译文、TM、知识或概要，也不会自动重建派生物；各运行时入口仍执行自身来源版本校验。当前续接的 9 个 I4 定向模块 200 项通过，细节见[开发与验证](development.md#2026-11-17-kakuyomu-编排自动记录下游新鲜度)与[断点交接](handoffs/2026-11-16-pilot-plan-review.md)。阶段 2/I4 仍为`部分实现`，消费者数据状态写回和自动重建没有验收。

| 顺序 | 目标与主要任务 | 依赖与阻塞 | 交付物与验收证据 | 风险 |
| --- | --- | --- | --- | --- |
| 1 环境与试点边界 | 核对 Python/依赖、当前凭据与 Provider profile、运行时授权 allowlist、端点/模型路由和预算；保留当前计划绑定的结构审查证据。 | 旧凭据按用户指示视为已轮换；当前服务商状态未独立核验。AI 模型职责所需数据已获用户授权，Notion 不随之获授权。 | 当前计划 88/88 来源有效，结构审阅回执已绑定计划与 review 摘要；不得复用旧计划或误配 catalog。真实端点兼容性、当前 profile 和成本仍无本轮证据。 | 端点或 allowlist 不匹配会造成无调用、外发超范围或意外费用；默认拒绝，密钥不写文档。 |
| 2 契约与来源闭环 | 用合成数据验证清单、checkpoint、章节映射、格式门禁与失败恢复；完善来源更新后的持久过期状态与消费端传播。 | 本地子项可与工作包 1 并行；真实数据依赖对应授权和映射验收。 | 分别记录来源/翻译契约、测试命令、版本与结果；checkpoint 快照或目标不匹配时拒绝续传，失败不得静默报告成功。 | Kakuyomu 已按目录自动衔接来源归档与生产流水线；逐话 fetch 只请求 pending 话并验证来源版本绑定，synthetic recovery 测试覆盖失败重试；纯追加只请求新增话，显式刷新比较全部话目正文且支持暂停续传。2026-11-17 真实纯追加复查发现/完成 88 话、追加 0、复用 88；该轮验证无变化路径，没有新增正文可抓，新增话 fetch 仍只有合成证据。显式刷新另有 2026-11-16 试点真实运行记录，当时无正文变化。网络采集是滚动章节快照而非原子全书快照。I4 当前只读门禁覆盖通用映射加载、翻译运行前/提交前、章节对齐、知识审核发布、TM/知识/概要审计及 EPUB 候选构建，均要求 normalized 指向当前 raw 父版本；完整 Kakuyomu 编排自动追加翻译前/后快照，独立采集 CLI 可用 `--project` 同步来源历史并记录 AI 索引状态与下游快照。此模式不重跑双版本清洗；来源/catalog 前进时明确标记旧 AI 索引过期，默认翻译入口仍会失败关闭。快照不写回消费者或自动重建下游；版本化通用流水线已拒绝不匹配的既有译文/TM。D-11 仅支持单写入者进程中断恢复，多进程、断电及自动冲突处理仍未完成。 |
| 3 知识与质量治理 | 继续制定审核 AI 风险分层、候选/批准状态、升级及 TM 对账；按职责定义忠实度等质量门槛。 | 工作包 2 契约；真实评估依赖获准样本和渠道。 | 来源及审核状态可追溯，默认检索不使用未批准候选；效果与误判率用代表性获准样本验证。 | TM 仍自动写入候选；默认仅检索已配置且来源核验通过的审核快照，未配置则不检索，显式兼容开关是例外。局部回执不认证审核者，也不能证明语义正确；格式门禁不能替代质量评估。 |
| 4 Provider 与第一话试点 | 在全书知识审核后，无密钥输出地核验 JOJO 主渠道与 JYQF 备用渠道的实际模型路由、职责授权、端点协议和预算，再受控运行第 1 话全流程。 | 依赖当前计划结构回执、绑定当前 AI bundle 的 reviewed 全书知识、运行时 profile/allowlist 和端点可用性；确需补充凭据时仅经安全凭据入口。 | 记录运行配置标识、阶段结果、终审/返工理由、错误/回退、费用与忠实度/术语/可读性评估；结构检查不代替语义质量标准，试点门槛先以现有策略和用户认可规则执行并记录不确定项。 | 中转站协议、计费、内容审核行为及真实翻译质量未知；内容拦截不触发回退。无配置/服务时停止在本地合成验证。 |
| 5 规范化、EPUB 与 Notion | 在现有 AI/人读双版本 profile 上完成可自动化的语义/呈现评估；用目标阅读器自动化或截图评估可验证部分，仅将工具无法判断的差异升级用户。随后验证 EPUB 结构/阅读器及以本地为权威的备份和双向冲突处理。Notion 目标结构、正式产物默认范围和同步方向已选择。 | 对应 I3–I6、来源版本和阅读器设备；Notion 需实际 OAuth、页面/integration 权限、用户启用配置及凭据撤权/恢复路径。 | 双版本已绑定同源 lineage 并存独立 hash；Ruby、旁点、缩进、标题和章节顺序有机器检查及内容评估证据。EPUB 阅读器与结构检查有证据；Notion 保留冲突双方、删除逐次确认并完成隔离恢复演练。 | 排版损失、阅读器差异及外发/删除失败；按版本报告转换差异，不静默覆盖来源。 |

### 方案取舍与用户协助

- 来源与保真：继续使用当前版本化 catalog、逐话归档和双版本/合集契约，可复用既有校验，但不能靠哈希证明语义或版式；替代的人工导入可减少对站点结构的依赖，却不能验证自动采集。近期优先以合成样本补特殊格式与更新场景，再由 AI/工具对已获准试点做可复验格式和语义评估；仅对无可验证标准或结果冲突的项目请求用户判断。
- 知识与审核：沿用人工审核回执可先建立可追溯基线，但审核负担随话数增长，身份与语义仍需核验；风险分层审核 AI 可降低重复工作，却需验证误判和升级机制。先定义来源、风险及未批准隔离，再用获准样本比较效果，不把模型输出自动视为批准。
- 终审与恢复：沿用人工检查和 create-only 发布可防止静默覆盖，但没有评分和自动返工；独立审核 Agent 加有限返工能支持用户目标，却增加调用、费用和错误传播风险。先约定质量硬门槛、返工上限与人工升级，再以合成故障及获准样本验收版本链和发布门禁。
- Provider 与部署：先稳定现有 CLI 和已选渠道的配置契约，投入较小且符合当前单机环境；通用适配器、桌面界面或托管部署可延后，在实际第二渠道需求、用户规模和运维条件明确后再比较。现有 Python 环境和 Pandoc 可执行文件不证明真实 API 或出版部署已就绪。
- 来源：`scripts/ingest_kakuyomu_pages.py --work-url` 和 `scripts/run_kakuyomu_workflow.py --work-url` 可从作品主页发现公开目录，并逐话请求普通 episode URL。实现检查 robots、限速/限大小，不登录、不访问 `/read`；synthetic 目录到 mock 翻译 E2E 验证自动链路。2026-11-15 source-only live run 已归档 88/88，parser v4 保留正文标记，全书 export 已创建。用户明确无需官方澄清；该用户决定不是平台背书或公开分发许可。作者 ZIP 仅供作者账号备份自作小说，与普通读者试点不适用。人工格式验收、真实 Provider 翻译仍未完成，公开计数/checkpoint 不证明草稿/私有话或平台声明外完整性。
- 知识检索：试点需配置审核快照并核对来源；默认未配置时不检索 TM。显式兼容开关可检索完整 TM，但可能引入未审核内容。快照的本地回执也不证明审核者身份或译文正确，完整门禁仍需开发与评估。
- EPUB：现有离线候选构建可提前验证有限结构；正式交付还要补充结构工具和目标阅读器验收，不能仅凭 Pandoc 成功退出判断阅读效果。

| 优先级 | 需要人类决策或提供 | 原因和提供方式 |
| --- | --- | --- |
| 高 | 无需用户重复审批已由机器/AI 可复验证的 88 话映射和结构项。后续按用户已确认的自动化目标，先完成全书知识 AI 审核，再核验 Provider 配置并受控试译；仅在 AI/工具遇到具体不确定、冲突或质量策略失效时请求用户判断。 | 结构审阅回执已绑定当前计划；仍无 reviewed 全书知识、真实 Provider 试译或译文。用户无需提供原文、作者 ZIP 或重复确认作品/Provider 的既有授权；Notion 外发不在该授权内，公开分发另行核权。 |
| 高 | 按已选主备模型和职责最小数据原则验证真实请求与渠道兼容性。 | 已将生成流水线授权预检按阶段细化；端点、协议、模型 ID 和真实调用仍未验证。若实施发现超出最小职责类别的用途，再单独征求授权。当前 Key 仅通过安全方式提供，不写入文档或聊天。 |
| 中 | 后续增量采集前复核来源规则和已有 catalog，核对新增或变化话目。 | 用户已提供作品主页，历史 source-only 采集覆盖当时公开目录的 88/88；解析器依赖站点结构且不覆盖草稿/私有话。无需重复提供主页 URL、正文或账号凭据。 |
| 后续 | Notion 目标页面/integration 权限、MCP/OAuth 实际授权与撤权流程，以及 Calibre、Apple Books、Thorium 可用设备和版本。Notion 默认纳入的正式产物范围已选择，首次启用时仍须由用户在配置界面明确确认目标和范围。 | 在各自试点或验收前核实；当前无需访问或修改 Notion，也不阻塞本地契约工作。 |

## 阶段 0：环境与安全基线

- 目标：获得可重复的本地开发和安全配置基线。
- 任务：按用户指示将疑似旧凭据视为已轮换，不再作为当前任务阻塞；真实调用前安全配置当前凭据。已将确认的 JOJO/JYQF 最小职责类别写入本地 allowlist，后续核对其与调用阶段匹配；建立受支持 Python/依赖版本清单；验证数据/临时目录权限；由系统基于当前来源证据核验章节映射、数据来源和缺失译文处置，验证选定远端 Provider 测试环境；只有自动检查无法判定的具体例外才升级用户。
- 当前实现：`PROVIDER_DATA_POLICY` 代码默认仍为空；2026-11-17 的本地 `.env` 记录仅覆盖 JOJO/JYQF 翻译职责类别和模型选择且不含 key，本轮未读取私有配置，当前值未知。流水线读取章节前预检每阶段授权，主请求、Gemini 回退、RAG embedding、章节对齐和知识抽取在请求边界再次检查。Gemini 运行时授权配置仍须核实；Notion 默认内容范围已选择，但 OAuth、目标权限与运行时启用尚无证据。默认拒绝也不表示本地代理服务不会继续转发数据。
- `已实现` D-12 通用契约：JSON `CHAPTER_MAP` 显式记录原文路径、译文路径和 TM 键，拒绝越界/符号链接/重复项；流水线、对齐器、知识抽取及只读溯源审计共用映射。合成验证为 116 项运行、113 项通过、3 项因 Windows 符号链接权限跳过、0 项失败。缺译文策略已有方向；真实章节对应关系仍未完成。Notion 默认正式产物范围已由用户选择，但实际 OAuth/页面权限和运行时启用尚未核实。指定作品授权及 JOJO/JYQF 最小职责类别已确认，并已配置在本机忽略的 `.env`。
- 依赖：用户已指示疑似旧凭据按已轮换处理；真实 API 测试仍需安全配置当前凭据并验证端点。超出该授权范围的 Provider/数据用途须单独授权。
- 交付物：无秘密的配置说明、锁定依赖方案、环境检查记录。
- 验证命令：`python --version`、`python -m pip check`、`python tests/run_tests.py`；当前凭据、数据授权、书籍数据来源和真实端点状态分别记录，不要求用户重复确认作品授权或疑似旧凭据轮换。
- 验收：干净环境可安装依赖；不会把秘密写入 Git；mock runner 完成；书籍数据位置、来源、章节映射和完整性明确（已定位的历史忽略项目与用户指定试点目录分别核实）；真实端点与部署状态有证据记录（成功、未部署或无授权均可作为明确结论，但不得互相混称）。

## 阶段 1：流水线契约与质量门禁

- 目标：让现有日译中章节处理可观察、可拒绝不合格结果。
- 任务：定义各阶段输入/输出 schema 和错误处理；统一校验段落映射、文本非空、引号与输出文件；禁止格式门禁失败的章节写译文/TM；为关键路径补回归测试。阶段 2 的 TM 审核快照门禁已设为默认检索路径；阶段 1 的格式门禁仍不等同于人工审核或译文质量批准。
- 历史快照（2026-11-14）：`已验证` 本地契约子项覆盖标注字段/原文保真、初译必需字段、校对必需字段与枚举、反思/润色异常回退、段落数量/非空文本及提示词输出字段；保存前逐段比较引号字符种类、数量和顺序。mock E2E 验证成功时译文与 TM 原译对一致，格式门禁失败时不写译文/TM；TM 持久化失败时保留译文，重跑时仅对非空译文提示缺项。流水线空输入报错，对齐器无章节或所有译文缺失时非零退出且不保存 TM；项目名模式拒绝自动选择嵌套目录。显式章节映射后的相关单测集合 116 项运行、113 项通过、3 项因 Windows 符号链接权限跳过、0 项失败；本地 mock E2E 4 项通过。外发数据默认拒绝门禁已实现并有定向单测；该快照时 Provider 的逐目标/数据类别授权仍待确认。指定作品授权已确认。活动文档和现有代码尚未定义其他非引号格式硬规则，不能据此声称已完成未定义的格式验收。
- 2026-11-15 授权与预检更新：用户已确认指定作品获得授权，并已授权 JOJO/JYQF 各自职责所需的最小数据类别。阶段类别映射及 fail-closed 预检已实现并通过当前 checkout 合成测试；`PROVIDER_DATA_POLICY` 仍默认空，需在本地显式配置后才会发出远端请求。作品权利及上述 Provider 范围不再需要用户补充确认；端点、当前密钥、服务端行为和质量仍未验证。
- 剩余门槛：用获准的代表性章节确认是否需要其他格式规则；真实 Provider schema/API 行为、翻译语义质量与失败兼容性未验证；TM 仍自动写入，审核/发布尚未形成完整闭环；D-11 日志只支持单写入者进程中断恢复，冲突处置、多进程与断电一致性仍未解决。
- 依赖：本地合成 fixture 和 mock 契约用例可与阶段 0 并行；使用真实章节或 JOJO/JYQF 前，需落实用户已确认类别对应的本地 allowlist、当前凭据和可用端点，并核定章节来源、映射、验收样例及可接受的格式差异。超出已确认最小职责类别的发送用途仍需单独授权。若无可用真实端点，只能关闭 mock/契约子项，端点兼容性和翻译质量验收继续待验证。
- 交付物：契约文档、自动化测试、质量门禁与失败状态。
- 验证命令：`python -m unittest tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_align_chapters_unit`；`python tests/run_tests.py`。
- 验收：漏段/多段、错误 schema、引号变化、API 失败等用例可稳定触发明确失败，且不会污染正式输出/TM。

## 阶段 2：书籍知识审核闭环

- 目标：让术语/剧情/风格知识可追溯、可审查、可更正。
- 任务：定义候选与批准数据模型；为术语、概要、人物设定记录来源；建立冲突处理和 TM 发布规则；为抽取脚本增加非破坏性候选输出测试。
- 历史快照（2026-11-14）：`部分实现` `scripts/auto_extract_knowledge.py` 先验证模型响应对象、术语条目字段、概要文本及同一原词的冲突译名，再排他新建术语表/概要草稿和来源清单；清单记录提示词样本哈希、输入章节哈希/实际字符范围，并按本地段落序号定位可精确匹配的术语。翻译流水线和章节对齐器的新 TM 写入另记录源/译文哈希及段落映射；RAG 检索不消费该元数据。覆盖 TM 章节但未提供新索引时会清除旧索引，避免来源错配；共享校验拒绝重复/倒序引用；新增 `scripts/validate_tm_provenance.py` 只读核对文件哈希、映射和词对，不进行修复或质量审核。2026-11-14 对忽略项目 `projects/祝福のネトラレラ` 执行审计：TM 有 19 章，全部无来源索引（退出码 2）；19 章均有同名原文，18 章有同名译文，`第19話.md` 缺少译文。章节映射后的相关单测集合 116 项运行、113 项通过、3 项因 Windows 符号链接权限跳过；单独知识抽取测试 9 项通过，mock E2E 4 项通过。其他旧知识没有来源回填；来源线索不代表审核、批准或语义正确。审核 AI 闭环未实现；该历史时点的 D-02 授权矩阵尚未确认，因此阶段整体未完成。
- 2026-11-15 I4 增量：新增 `scripts/validate_knowledge_provenance.py` 只读核对 schema v1 知识草稿的来源文本哈希、`source_version_id` 与 manifest 最新追加版本；发现旧来源报告 `stale`，损坏的最新版本报告 `invalid`。不修改草稿或写入审核/过期状态。相关合成回归见[开发与验证](development.md)。
- 2026-11-15 D-11 子项：`chapter_transaction.py` 先排他发布含章节映射、原文/译文哈希及 TM 基线的逐章日志，再写输出和原子更新 TM；重跑优先核验并恢复日志，已提交 TM 可识别为完成，变更源文、不同输出或 TM 基线冲突时停止且不覆盖。日志包含完整译文明文并限制为 64 MiB。合成故障注入覆盖 TM 首次失败后重试、真实 `RAGEngine` 持久化恢复、部分输出写入、源文/输出冲突及外部 TM 变更拒绝。该子项为`部分实现`：未提供多进程锁、断电目录项持久性或自动冲突合并；实现与验证边界见[开发与验证](development.md#2026-11-15-d-11-逐章恢复日志)。
- 2026-11-15 阶段 2 输入保护：`RAGEngine` 与 `TranslationPipeline` 拒绝按生成器固定文件名配置知识草稿；直接 RAG 草稿和流水线草稿概要均有合成拒绝测试。该边界不覆盖改名候选，也未引入审核/批准状态 schema；详见[知识库治理](knowledge-governance.md#草稿输入保护局部实现)与[本次验证](development.md#2026-11-15-阶段-2-知识草稿输入保护)。
- 2026-11-15 阶段 2 审核回执发布：`scripts/apply_knowledge_review.py` 校验候选文件哈希、完整来源核验、manifest 版本和术语段落位置，再只发布回执明确批准的术语；输出排他新建，RAG 加载时再审计来源新鲜度。合成测试覆盖哈希/来源篡改、伪造位置、无证据批准、覆盖输出和 RAG 再验证。回执未签名、reviewer 信息不认证、不证明语义质量；不调用 Provider，完整阶段仍为`部分实现`。详情见[知识库治理](knowledge-governance.md)与[开发验证记录](development.md)。
- 2026-11-15 阶段 2 回执模板增量：新增本地 `--create-template` 模式，校验候选结构并绑定 glossary/provenance 原始字节 SHA-256，排他新建所有决定为 `pending` 的未完成回执；模板不能直接发布，不读章节/manifest，不调用审核 Provider。13 个相关单测模块 239 项运行、235 项通过、4 项因 Windows 符号链接/FIFO 能力跳过；完整 mock E2E 最近一次在该 CLI 增量之前运行，未重跑。指定作品授权已明确确认为已授权；此项不改变平台访问规则与 Provider/Notion 数据范围边界。
- 2026-11-15 阶段 2 概要审核：新增 `story_summary_review.py` 与 `scripts/apply_story_summary_review.py`。模板绑定 `STORY_SUMMARY_draft.md` 和 `KNOWLEDGE_PROVENANCE_draft.json` 字节哈希；发布只接受 `approved`，要求来源有 `source_version_id` 且在 manifest 中仍为最新 `normalized_source`。流水线在加载其他知识前验证 JSON bundle 的状态、摘要哈希、来源证明和当前版本；过期或篡改输入会拒绝启动。旧 Markdown 摘要仍兼容、没有同等审核证明。身份未认证、回执/ bundle 未签名，不调用审核 Provider；本地合成验证详见[开发记录](development.md#2026-11-15-阶段-2-概要审核与运行时来源核验)。
- 2026-11-15 阶段 2 抽取前置门禁与输入限制：历史检查点将知识抽取 Provider 固定为 DeepSeek；最新工作树增量改为按 `Config.PROOFREAD_MODEL` 调用 `get_primary_provider_route`，使模型 ID、Provider ID、URL 和专属 Key 一致，并在读取来源前拒绝未知模型。对应增量定向抽取测试 17 项、Provider 路由测试 28 项通过；后续整组回归见[开发与验证](development.md#2026-11-15-知识抽取-provider-路由对齐)。既有边界仍为最多前三章/每章 16 MiB/样本 20,000 Unicode 字符，不是 token/context 预算，也没有全书分批抽取。
- 2026-11-16 全书预读与 Kakuyomu 翻译入口门禁（历史检查点）：全书模式读取配置章节集并只具字符预算；Kakuyomu 入口要求 approved 全书概要来源与当前映射一致。该单请求实现及其 27 项定向测试、22 模块 423 项回归、7 项 mock E2E 已记录在[开发与验证](development.md#2026-11-16-全书知识预读输入模式)，后续已由 2026-11-17 分批路径扩展。
- 2026-11-17 全书知识 tokenizer/context 分批：新增 `knowledge_batching.py` 和 `tokenizers` 依赖；全书模式要求匹配目标模型的本地 tokenizer JSON 及显式 context/output/safety/message 参数，按段落 ID 排入每批最多 500 段，最多 100 个顺序调用。输入/输出预算、总字符上限、模型响应和草稿文件大小均受限；Provider 失败不写部分草稿。响应逐条引用本批来源段落，术语要求在证据段落中出现，概要审核保存 tokenizer hash、每批输入/响应 hash、精确 paragraph coverage 和 claim evidence。批次候选目前按来源顺序合并，不作跨批模型综合；source IDs 是本地段落序号而非页面 DOM `p` ID。75 项定向测试通过，`pip check` 与 `py_compile` 通过；未调用真实 Provider，不能据此确认 tokenizer/模型容量或输出质量。详见[开发与验证](development.md#2026-11-17-token预算分批全书知识预读)。
- 2026-11-15 阶段 2 TM 审核快照：新增 `tm_review.py` 与 `scripts/apply_tm_review.py`，将逐对审核回执绑定完整 TM、manifest 和 pair 哈希；发布前重验原/译文件来源，快照只含明确批准且 provenance 为 `matched` 的原译对。`TM_REVIEWED_PATH` 显式启用时，RAG 加载时再核验来源；未配置时仍使用完整可写 TM，故不是默认门禁。JSON 配置/环境变量覆盖顺序已覆盖测试。reviewer 字段未认证、无签名或 AI 调用，不提供风险分层、更正/废弃和审核历史。15 个相关模块回归 270 项运行、266 项通过、4 项因 Windows 符号链接/FIFO 能力跳过；mock E2E 4 项通过（204.831 秒）。结果和命令见[开发与验证](development.md#2026-11-15-tm-审核回执与显式检索快照)。
- 2026-11-16 TM 默认检索门禁：`RAGEngine` 默认只检索已加载并通过来源核验的审核快照；未配置快照时返回空 TM 候选并跳过查询 embedding。候选仍写入完整可写 TM；`ALLOW_UNREVIEWED_TM=true` 可显式恢复兼容检索，配置快照始终优先。该门禁不自动批准旧 TM，也不实现低风险抽查、审核 AI 或风险分层。全书预读和项目模式 reviewed 概要门禁分别见[2026-11-17 token-budgeted 全书知识预读](development.md#2026-11-17-token预算分批全书知识预读)与[默认 AI 翻译输入复核](development.md#2026-11-17-默认-ai-翻译输入复核)；真实目录完整性、真实 Provider 验收、通用显式 JSON 配置的概要治理仍待实现。
- 2026-11-17 项目默认翻译概要门禁：`pipeline.py --project <项目>` 强制将 `STORY_SUMMARY_PATH` 指向 `Knowledge/STORY_SUMMARY_reviewed.json`，并按默认 AI 版 `CHAPTER_MAP` 核验全书覆盖、来源文件名和版本 ID；未批准、缺失、过期或错配时在加载其他知识和创建 `RAGEngine` 前失败。Kakuyomu 的映射审批回执仍是额外的专用门禁；显式 JSON 兼容配置可继续使用旧 Markdown 概要，保留低层兼容边界。合成验证见[开发与验证](development.md#2026-11-17-默认-ai-清洗版翻译输入)。
- 依赖：阶段 1 的输出/失败契约；按用户选择设计审核 AI、升级规则及验证。按用户 2026-11-20 对 AI 模型履职所需数据的授权配置并明示接收方与类别；职责外用途及非 AI 接收方须单独核定。
- 交付物：知识数据规范、审核流程、迁移/兼容方案、质量测试。
- 验证命令：运行 `python -m unittest tests.test_knowledge_review tests.test_tm_review tests.test_rag_engine_unit tests.test_pipeline_contracts tests.test_tm_provenance_unit tests.test_knowledge_provenance_audit`；用 `python scripts/apply_knowledge_review.py --knowledge-root <Knowledge目录> --source-root <原文数据根目录> --manifest source_manifest.json --review <回执文件名> --output Glossary_reviewed.json` 发布明确批准的术语，按[TM 审核流程](knowledge-governance.md#tm-审核回执与显式检索快照局部实现)发布明确批准的原译对快照；用 `python scripts/validate_tm_provenance.py --project <项目名>` 核验 TM，用 `python scripts/validate_knowledge_provenance.py --root <原文数据根目录> --manifest source_manifest.json --provenance <知识目录/KNOWLEDGE_PROVENANCE_draft.json>` 核验知识候选来源。自动核验不替代人工确认审核者身份、回执可信度或知识语义。
- 验收：错误候选不会自动进入检索；批准项可追溯到源文和审核结论；更正/废弃可回溯。
- `部分实现`：进程中断后的逐章输出/TM 恢复日志已实现；后续需确定日志保留/人工冲突处理规则，并评估多进程协调和断电持久性要求。自动对账不得越过知识审核规则。

## 阶段 3：可替换 Provider 与工作流边界

- 目标：解耦日译中流程与模型供应商，保持当前场景行为。
- 历史快照（2026-11-14）：`已验证` `API_TIMEOUT` 为有限正数，环境变量和 JSON 配置生效且配置重载恢复默认值；已传至 OpenAI-compatible 聊天、Gemini 生成、RAG 和章节对齐 embedding，Gemini SDK 参数由秒换算为毫秒。现有显式 Gemini 回退只接受 SDK 连接/超时异常及 HTTP 408/429/5xx；400/401/403/404、响应 schema 错误和内容拦截不回退。Sakura、Qwen 和 DeepSeek 使用明确名称前缀路由，未知/空白模型名在客户端创建前拒绝；路由/URL 校验定向测试 23 项通过。`PROVIDER_DATA_POLICY` 已按最小类别默认拒绝远端书籍数据，并覆盖生成、回退、RAG、章节对齐和知识抽取。该时点 JOJO/JYQF 用户授权和真实服务端行为尚未核实。
- 2026-11-15 当前状态：用户已授权 JOJO/JYQF 各自职责所需最小类别；本任务加入显式别名路由与按阶段类别预检，并通过合成契约测试。allowlist 默认空，真实端点和服务端行为仍未验证。
- 2026-11-16 增量：新增 `ENABLE_JYQF_FALLBACK` 显式开关。启用后仅 JOJO 主路由可因连接错误或 HTTP 408/429/5xx 切到固定 `deepseek-v4.1-flash`；启动预检和调用边界均要求 JYQF 获准接收相同阶段数据类别。鉴权、400/403/404、响应契约错误与内容拦截不回退，JYQF 失败后不级联。相关合成测试覆盖错误分类、数据授权和配置默认关闭；真实服务与费用未验证。
- 任务：定义通用 Provider 能力接口、统一限流/用量跟踪和成本/质量评估；集中管理模型能力及响应契约。回退仍只对已授权 Provider/类别开放；评估有限重试与重复计费策略时保持 D-09 的内容拦截终止规则。
- 依赖：阶段 1 契约稳定；阶段 0 确认真实 API 访问条件。
- 交付物：Provider 接口和 mock/contract 测试、端点配置说明。
- 验证命令：`python -m unittest tests.test_pipeline_contracts`；`python tests/run_tests.py`。获批真实端点验收需单独记录，mock 结果不能替代。
- 验收：用 mock 或获批的兼容端点替换一个阶段 Provider，不需改动书籍知识格式和流程编排；失败可定位且不丢数据。

## 阶段 4：通用化评估

- 当前选择：继续聚焦日译中轻小说，第二场景暂缓；长期通用化目标保留。
- 目标：在不损害日轻体验的前提下支持其他语言对和文本类型。
- 任务：抽离语言对、文本类型、分段策略、质量规则、书籍专用上下文等配置；评估不同文本格式和长文本处理；以第二个具体场景验证抽象。
- 依赖：阶段 1-3；明确第二个目标场景、数据集和质量标准。
- 交付物：扩展点定义、迁移说明、第二场景验收记录。
- 验证命令：`python tests/run_tests.py`，并运行阶段新增的第二场景回归用例；第二场景及其测试入口在人类确认数据集后确定。
- 验收：新增场景无需复制日轻专用代码；原日译中回归测试继续通过。

## 阶段 5：交互与部署（条件阶段）

- 目标：仅在用户体验和运行需求明确后评估批量任务、交互界面或托管部署。
- 前置调查：确认用户规模、隐私边界、运行预算、任务持久化、部署责任和运维要求。
- 交付物：经人类决策批准的产品/部署方案和运行手册。
- 验证命令：本地统一入口为 `python run_translator.py`；其他部署形态尚无部署命令。选定平台后将其实际健康检查和启动命令写入运行手册，并运行 `python tests/run_tests.py` 做本地回归。
- 验收：在明确环境完成备份、恢复、权限、日志脱敏和端到端用户验收。
- 当前状态：`部分实现`。本地常驻 CLI/TUI 及部分业务入口已接入；仓库未提供应用容器或云部署清单。历史 hosted CI 验证 Ubuntu/Windows Python 3.14 测试矩阵，不代表跨平台交互或部署验收。
- 本地交互层实施路线、脚本适配契约、安全与验收标准见[统一交互 CLI/TUI 开发计划](unified-interactive-cli-plan.md)；该计划不自动启动 Web/桌面/云部署。

## 状态记录格式

阶段状态使用项目约定的 `已实现`、`部分实现`、`计划`、`未知`、`已验证`、`未验证`、`已废弃`。状态更新需记录日期、证据/测试结果、未解决风险和下一步；“代码已写”不等于验收完成。阶段整体只有满足其验收条件后才能标为 `已验证`。
