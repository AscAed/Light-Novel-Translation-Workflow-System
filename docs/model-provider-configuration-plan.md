# 模型与 API 配置方案

## 2026-11-27 Windows HTTP consent 按活动 action 路由限定

- `已实现` runtime 对完整 profile 的 HTTP route 继续做结构校验，但公网 HTTP 同意只针对进入当前 Provider 子进程环境的已分配职责及 fallback routes。未分配 route 不读取 Key，也不要求本次运行同意；子进程包含全部已分配职责 routes，故确认范围不一定只对应单个阶段的请求。
- `已实现` 只有 action 要装载 Embedding credential 时才确认 HTTP Embedding endpoint；不包含 Embedding 的 action 不装载其 binding/Key，也不为该 endpoint 请求同意。Decision route 仍遵循现有 action credential scope。
- `已验证` `tests.test_api_pool_runtime` 和 `tests.test_translator_cli` 定向 145 项运行、1 项平台能力跳过；整仓单测 1,515 项运行、9 项能力跳过；loopback mock E2E 7 项通过。证据与预期负向 fixture 说明见[开发记录](development.md#2026-11-27-windows-http-consent-按活动-action-路由限定)。
- `边界` profile 全量结构校验不等于把未分配 route 暴露给子进程；实际 HTTP 同意仍按每次运行的子进程 endpoint 取得。没有真实 profile、Credential Manager、外部 Provider 或网络路径验证。
- `回滚` 恢复 `get_profile_http_consent_targets()` 的默认全量 target 行为及 runtime loader 的全 profile consent 选择逻辑，并恢复对应 runtime 测试；不需要迁移 profile、修改 grants 或触碰已存凭据。
- `下一步` 继续补齐 R8b-1 的 action × payload × grant × source/protocol × fallback 拒绝契约。Gemini G3 的模型质量与 Embedding 检索评估前置不变。

## 2026-11-27 Windows API 授权后惰性读取凭据

- `目标` profile activation 和 child environment 不携带保存的 API key。父进程继续验证 profile、端点和用户可见的 HTTP consent；运行进程获得脱敏 route metadata、profile path 与 profile SHA-256。实际调用只在对应 route 的类别授权/模型来源 preflight 通过后读取那个 credential。
- `已实现` `api_pool_store.load_profile_credential()` 按 `pool slot`、`embedding` 或 `decision` 读取单个 secret，并要求 profile 摘要与启动快照相同。`api_pool_runtime` 暴露延迟解析器；pool API 通过 `pipeline.get_api_key()` 使用它，Decision/Embedding 通过各自 Provider preflight 后使用它。显式环境 Key 继续优先。
- `已实现` Decision trial 的 route preflight 和 key lookup 位于 durable `sent_unknown` intent 创建前；因此拒绝授权或缺失 key 不会留下“可能已发送”的错误恢复状态。Embedding async batch 在用户输入 `SEND` 后解析 key。临时 API session 不继承保存 profile 的懒解析上下文。
- `交付文件` `api_pool_store.py`、`api_pool_runtime.py`、`pipeline.py`、`embedding_provider.py`、`gemini_decision.py`、`gemini_embedding_batch.py`、`tm_decision_trial.py`、`translator_cli.py` 及其 API/runtime/CLI/Provider 测试。
- `已验证` Windows `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,500 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 mock E2E 通过。合成回归覆盖授权拒绝不读 secret、profile 摘要改变不读 secret、Decision intent 顺序、Embedding 发送确认和 CLI 子进程环境。
- `未验证` 没有用真实 Windows Credential Manager、用户 profile、API key 或外部 Provider 请求验证；截至本条记录时，profile activation 仍检查整个 profile 的公网 HTTP consent targets，后续已由[活动 action 范围修正](#2026-11-27-windows-http-consent-按活动-action-路由限定)更新。pool key 留在调用进程内存中供请求使用；D1 trial 在一次已授权 preflight 后仅在 trial 子进程环境保存该次 binding key。
- `回滚` 代码回滚仅撤销惰性解析和环境传递契约；不需迁移 profile、修改 grants、删除或轮换已保存凭据。撤销时应成组恢复 store/runtime/provider call sites 和相应测试。
- `后续` 这是 R8b-1 credential-read-order 子项，不代表逐职责 payload × grant × source/protocol × fallback 矩阵已完成。继续补尚缺的拒绝组合；复杂模型职责需先有业务触发规则；Gemini G3 需获批样本、独立标签/仲裁、接收用途授权、预算及事前门槛。

## 2026-11-27 Windows API runtime 凭据范围

- `已实现` `api_pool_store.load_profile()` 默认仍解析全部凭据，保留配置管理和重绑兼容；runtime 只解析职责分配及 fallback 引用的生成 pool slot。`load_saved_provider_environment()` 可按 action 跳过专用 Decision/Embedding 凭据。
- `已实现` metadata 生成、knowledge 生成/候选审核及 AI translation review 只装载生成 route；TM Embedding candidate 只装载 Embedding binding。常规翻译仍装载其实际可用的生成、Decision 和 Embedding routes。profile schema、grants 和已保存凭据均未改变。
- `已验证` Windows 定向回归 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_runtime tests.test_translator_cli tests.test_metadata_translation tests.test_knowledge_extraction_unit tests.test_knowledge_ai_review -q`：当前运行 238 项，1 项平台能力跳过；使用合成 profile/vault 或 mock loader，不读取真实 profile/凭据。相关 Python 编译与 `git diff --check` 结果见[开发记录](development.md#2026-11-27-windows-provider-按-action-限定专用凭据)。
- `历史边界（已由后续增量修正）` 截至本条记录时，`load_saved_provider_environment()` 的 HTTP consent target 扫描整个 profile。当前行为见[按活动 action 限定的增量](#2026-11-27-windows-http-consent-按活动-action-路由限定)。已分配 route 的密钥仍在 action 激活时读取，随后请求各自执行类别、来源、URL 与协议门禁；这不表示每条密钥库读取都发生在单请求 preflight 之后。
- `回滚` 仅需恢复 runtime loader 参数和对应 CLI action scope；本阶段不迁移 profile、不改 grants、不删除或轮换凭据。
- `下一步` R8b-1 继续覆盖各实际外部调用的 payload/grant/route 拒绝组合；未经业务触发规则与证据确认，不新增复杂模型职责。

## 2026-11-27 R8b 剩余职责矩阵与执行顺序

- `基线` 当前 Windows 工作树 HEAD 为 `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；保留既有混合修改。此轮核对没有新增运行时改动。
- `已核实` pipeline 的初译、标注、常规校对、润色均声明 `source_text`、`translation_text`、`book_knowledge`；复杂校对只在常规校对报告 `severe` 后额外执行一次且禁止 fallback；反思仅在 `STRICT_REFLECTION_MODE` 开启时进入，并声明相同类别。
- `已核实` 终审和 AI rework 因请求包含本地 review-policy definitions，使用三类完整授权；知识抽取按是否发送既有知识使用 `source_text` 或加 `book_knowledge`，知识候选审核使用原文和知识类别，metadata 翻译仅使用 `source_text`。Embedding 2 文本请求仅使用 `source_text`；D1 reviewed-TM 查询使用原文及译文类别。
- `已核实` API 池生成协议为 Chat Completions、Responses、Anthropic Messages、Google Interactions；Google Decision 1 与 Embedding 2 走各自专用 SDK/端点，不复用生成协议。pool route 的协议在解析保存项时校验，并传入统一客户端。通用 route preflight 在读取 Key 前校验 endpoint、数据类别授权和高/未知暴露模型来源。
- `已实现` Gemini Embedding 2 Developer API 同步/异步路径在发 embedding 前调用 `countTokens`；aggregate 递归计数，单项超过 8,192 或计数失败时拒绝发送。`已验证` 本地 SDK loopback 顺序和负向契约通过；真实 Google endpoint/model/account 支持仍`未验证`，额外计数请求的开销与费用也未知。详见[开发记录](development.md#2026-11-27-gemini-embedding-2-token-preflight)。
- `已验证` 当章节 query 超限或计数失败时，RAG 把它作为 context 阶段错误并停止该话；不会误报“无匹配”或跳过 TM 后继续翻译。合成 pipeline regression 验证失败报告、无正文落盘及无输出/事务。当前仍无自动切块；候选切块需先经隔离的检索与下游译文评测。
- `已验证` Windows 键盘 TTY 对 Chat Completions、Responses、Anthropic Messages、Google Interactions 分别完成已保存 API 池的模型目录查询、选模/保存及固定 synthetic 生成；loopback 精确验证 endpoints、认证、payload 和模型身份。此为 R8b-3 协议/向导子项，不代表其他职责 route/grant 矩阵已验收。
- `当前边界` 当前唯一有明确复杂度触发契约的是校对严重度 `severe`；反思由显式 strict-mode 开关控制。没有证据支持为知识、metadata、终审、Embedding 或其他职责臆造复杂模型槽/触发阈值。静态盘点未发现新的 payload/preflight 错位，但不替代逐职责契约测试或真实服务验收。

| 阶段 | 范围与交付物 | 依赖 | 完成标准与验证 | 风险与回滚 |
| --- | --- | --- | --- | --- |
| R8b-1 payload 与 grant 矩阵 | 为每个实际执行入口固定其 payload 类别、role 最低 grant、Key 读取顺序和 route identity；补足缺失的旧 profile/拒绝回归 | 从当前调用点及 prompt/context 构造确认真实输入 | 每个外部调用均在取 Key 前通过同一类别/来源门禁；逐入口授权拒绝测试及 pipeline/API pool 定向测试通过 | 不自动扩权或迁移旧 profile；回滚只撤销本阶段代码，不改用户 grants |
| R8b-2 复杂度职责策略 | 仅在有业务触发条件和收益证据的职责新增复杂 route；先保留现有校对 severe 升级与 strict reflection | 需要明确哪些职责可升复杂、触发条件、额外调用上限及失败门禁；未确认前不新增职责槽 | 每个启用职责有可复现触发器、候选来源/授权检查、协议契约和不回退测试；Windows 隔离 TTY 保存/回读通过 | 多一次调用会增加费用/延迟及数据发送面；可通过关闭新职责恢复原路径，不静默降低 gate |
| R8b-3 协议、fallback 与 Windows 集成 | 对已配置主/备用 route 验证 provider、endpoint、protocol、payload grants 与可达性；覆盖错误分类、取消/拒绝、保存回读 | R8b-1 完成；按职责确定 fallback 是否允许 | 四种生成协议本地 loopback contract、专用 Google SDK loopback、fallback 边界和隔离 TTY 场景通过；真实 Provider 不作为本地阶段的隐含前提 | URL/protocol 或 fallback 冲突应 fail closed；不改现有 profile，回退本次代码改动即可 |
| G3 Gemini 质量验收 | D1 的排序/弃权和 Embedding 检索/超长输入策略隔离评测 | 获准 development/held-out 样本、独立标签/仲裁、Google 接收端与用途授权、预算及预设门槛 | dry-run 后冻结策略；held-out 达到事前门槛；译文收益须另做配对盲评 | 条件未齐不发送项目文本；未通过保留 cosine、现有 snapshot 和当前审核边界 |

- `已补齐` 终审与公开 review、budgeted knowledge extraction、knowledge review unknown-origin、metadata source_text route、Gemini Decision rerank/shadow/trial、Gemini Embedding sync/async batch 的若干授权拒绝与 Key 读取顺序断言；各入口未授权或来源不合格时不会提前解析保存凭据，D1 shadow、trial 和 Embedding batch 也不会提前建立请求意图/发送确认状态。metadata 40 项、pipeline/review 共 266 项（1 项平台能力跳过）、knowledge extraction/review 合计 61 项、Gemini Decision 与 trial 合跑 42 项、Embedding provider/batch 42 项通过；全仓单元套件运行 1,512 项、9 项按平台能力跳过、0 失败。mock E2E 最近一次 7 项通过，本轮仅改测试而未重跑。详细证据见[开发记录](development.md#2026-11-27-r8b-1-外部调用授权拒绝与-key-读取顺序)。
- `下一步` 继续核对 R8b-1 其他职责尚未明确测试的 payload/grant/route 组合；R8b-2 的新增职责等待触发规则确认。Embedding 2 token preflight 已完成本地 SDK 契约，真实 Google synthetic endpoint/层级兼容性与额外调用开销仍待获批验证。四协议 TTY smoke 结果见[开发验证](development.md#2026-11-27-windows-api-向导四协议-loopback-全链路复验)。

## 2026-11-27 R8b fallback 按阶段可达性校验

- `已修复` pipeline preflight route matrix 显式区分阶段是否允许 fallback。复杂校对 `allow_fallback=False`，仍预检其主 route 与实际完整类别，但不授权/要求运行时不可达的备用；pool fallback 优先于 JYQF/Gemini，JYQF 仅在可达 JOJO route 上检查。
- `已验证` routing 定向 66 项、pipeline contract 182 项通过；整仓单测 1487 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过、0 失败。没有真实 Provider 请求。
- `兼容性` profile/schema 与已保存 grants 不变；启用 JYQF 但无可达 JOJO fallback stage 时明确拒绝启动，不会静默忽略该配置。
- `后续` 此项只闭合 complex-proofread fallback reachability；R8b 其他职责 actual payload × complexity × provider-source/protocol 矩阵仍待完成，R8c 与 Gemini G3 的条件不变。验证记录见[开发与验证](development.md#2026-11-27-r8b-按阶段可达性校验回退路由)。

## 2026-11-27 R8b AI rework payload 授权对齐

- `已修复` 显式 AI 终审的 runtime route preflight 现会逐项比较 `FINAL_REVIEW_MODEL` 与已配置的 `INITIAL_MODEL`、`PROOFREAD_MODEL`、`REWORK_MODEL`、`COMPLEX_PROOFREAD_MODEL`；profile 写入前既有检查之外，执行时也能发现 direct-config/runtime drift，并在授权和 Key 读取前拒绝 endpoint/model 冲突。
- `已复核` 终审及返工均会传本地 review-policy issue-code definitions；现有类别将指导定义归入 `book_knowledge`。终审/返工 preflight 与 agent 因此均保留三类完整 grant。它们不发送 glossary、summary、TM 等作品知识；当前翻译流程和架构文档已反映该边界。
- `已验证` 新测试先复现 proofread、rework、complex-proofread 三类冲突 route 均未被 runtime 拒绝；修复后 R8b pipeline contract、AI review、API pool 共 396 项通过，1 项平台能力跳过，编译及 `git diff --check` 通过。完整证据见[开发记录](development.md#2026-11-27-r8b-终审-route-独立性与-review-policy-授权)。
- `兼容性` 本增量不更改 schema v14、profile grants 或保存逻辑；既有 profile 未静默迁移/重绑定。若 direct-config 终审复用初译/校对/返工模型，运行时现在明确阻断，需配置者选择符合既有独立性规则的 route。
- `已实现` rework prompt 含作品级 review-policy definitions，因此按 `book_knowledge` 管理。preflight 与 `UnifiedAgent` 实际声明均统一为 `FULL_TRANSLATION_CATEGORIES`，并在授权失败时先于 Key 读取拒绝。
- `兼容性` profile schema v14 的 `REWORK_MODEL` 已要求三类 grants；无需迁移。历史 profile 不自动增加授权，旧绑定 grant 不足时须由用户显式确认授权后再使用。
- `已验证` pipeline contracts 179 项、默认 agent rework 失败契约 1 项通过；整仓单测 1484 项运行、9 项 Windows 能力跳过、0 失败，mock E2E 7 项通过、0 失败；编译和 `git diff --check` 通过。
- `后续` R8b 仍需逐职责完成真实 payload × complexity × provider source/protocol preflight 矩阵；本地 Gemini contract 不替代 G3 真实模型质量验收。

## 2026-11-27 R8b 风险判级与显式复杂度选择基础

- `已实现` Built-in Gemini fallback 与 API pool Google route 统一使用 `google-interactions` adapter； fallback 沿用 `gemini-3.1-flash-lite`，调用 `/v1/interactions` stable API、禁用重试、`store=false`。Decision 1/Embedding 2 仍使用模型专用端点。
- `已验证` fallback contract 检查 endpoint、header、payload、JSON schema 和拒答；当前全量单测 1483 项运行、9 项 Windows 能力跳过、0 失败，mock E2E 7 项通过。真实 Google 调用、质量和成本均未验证。
- `已修复` API preflight 不再仅因 `gemini` 有 `source_text` grant 就读取/要求 Gemini generation Key。`GEMINI_API_KEY` 仅由实际配置 route 依赖；fallback 启用时 grant/来源检查先于 Key 读取。
- `已修复` 显式 Gemini fallback 现在在读取 `GEMINI_API_KEY` 前核验数据类别 grant 与模型来源；缺 Key 的诊断发生在授权通过后。此路径不扩大 Gemini 的授权类别或 fallback 触发条件。
- `已实现` `pipeline.validate_provider_request_route()` 在 API Key 读取前校验 Base URL、请求数据类别 grant 与模型来源；主 pipeline agent、全书知识抽取、知识候选审核和元数据翻译执行路径都已接入。授权缺失时失败关闭，profile 不会静默扩权。
- `已实现` `utils.py` 按请求声明的类别集中判级：当前 `source_text`、`translation_text`、`book_knowledge`、`evaluation_samples` 均为 `high`；没有类别判为 `unknown`；`LOW_EXPOSURE_DATA_CATEGORIES` 为空。新增类别在未加入 high/low 明确分类前不会取得 low 资格。
- `已实现` high/unknown 非空内容只接受显式 `overseas` 模型来源；来源资格和逐 Provider data grant 分开检查。无类别外部请求仍被必需声明类别的既有门禁拒绝。
- `已修复` 核对 `pipeline._build_run_context()` 后发现标注/初译静态上下文含 TM 原文/译文对，但实际请求此前只声明 `source_text` 与 `book_knowledge`。当前 preflight 和 `UnifiedAgent` 均声明三类全集；schema v14 将两项职责最低 grant 扩至 `translation_text`。v1–v13 不自动增加授权，旧 grant 不足时在取 Key 前拒绝；向导重分配会先展示并逐 Provider 确认新增类别。
- `已实现` proofreading 的 normal 与 complex 模型选择由显式复杂度函数处理；complex 未配置时返回无合格 complex route，不伪装成复杂模型。阶段 trace 记录选择和判级，不存请求正文。
- `范围` R8b 只完成共享判级核与严重校对 complex route 的使用，并修复标注/初译类别声明与 TM 静态上下文的错位；其余职责的 complex slot、端到端职责矩阵和逐职责复杂度触发器仍未实现。low 白名单需逐字段批准，不能因字段名像 metadata 自动降低暴露度；R8c 推理意图单独后置。
- `已验证` Windows 定向回归：`tests.test_pipeline_contracts` 173 项、`tests.test_api_pool` 135 项、`tests.test_windows_api_pool_tui_smoke` 7 项通过；键盘 TTY `--new-profile-complex` 与 `--unified-keyboard-save-profile` 均保存/回读成功，统一 `/api` 场景没有 endpoint 请求。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1476 项运行、9 项 Windows 能力跳过、0 失败（163.089 秒）；mock `.venv\Scripts\python.exe tests\run_tests.py` 为 7 项通过（235.662 秒）。`py_compile` 与 `git diff --check` 通过；未请求真实 Provider。
- `下一步` 为各已有职责逐一盘点真实输入类别与触发器，再接入共同 preflight；每条 complex route 必须单独验证来源、类别 grants、协议能力和不回退边界。Gemini G3 继续等待外部获批样本及验收输入。

- `最新验证` 当前 checkout 的重新验收覆盖较早记录：整仓单测 1483 项运行、9 项 Windows 能力跳过、0 失败（160.525 秒）；mock E2E 7 项通过（228.201 秒）。Decision 与 Embedding 当前 profile v14 的 Windows TTY 保存/回读、单请求 loopback SDK 探针均通过；所有请求仅到本机 loopback。细节见[开发记录](development.md#2026-11-27-gemini-decision-1--embedding-2-windows-loopback-复验)。

## 2026-11-27 R8a 首次 API 向导复杂校对配置

- `已实现` 新建 API 向导可选择配置 `COMPLEX_PROOFREAD_MODEL`。候选必须同时独立于常规 `PROOFREAD_MODEL` 和已配置的 `FINAL_REVIEW_MODEL` endpoint/model；启用时要求配置者填写模型来源分类、生产方、依据和核验日期，仅显式 `overseas` 可保存绑定。未知或国内来源不被分配。
- `已实现` 向导在读取 Key 前完成所需数据类别授权。复杂校对使用 `source_text`、`translation_text`、`book_knowledge`；拒绝授权不保存 profile，也不读取 Key。当前 profile 为 v14；旧 profile 读取不自动增加职责或数据类别，配置保存仍不代表 endpoint 已连接或模型质量已验证。
- `已实现` 运行时仅在常规校对报告 `severe` 时最多额外调用一次。该调用不做自动 fallback；复杂响应契约失败时停止该话质量门禁。未配置该角色时沿用既有路径。
- `已验证` Windows keyboard TTY 新建 profile smoke 完成复杂职责选择、海外来源元数据、grant 确认、v13 保存/回读与凭据隔离；API pool、runtime、pipeline contract、Windows TTY 定向回归 318 项通过。协议、Gemini Decision/Embedding、RAG 与评测模块另有 284 项当前树回归通过。所有服务请求均为合成/loopback。
- `边界` 本次只闭合 R8 的严重校对升级路径。跨职责 low/high/unknown × normal/complex 决策矩阵、低暴露白名单及四档推理强度映射仍待实施；没有真实模型质量、端点兼容、成本或延迟证据。
- `后续阶段` R8b 已完成共享 payload 判级、来源资格 gate 和 proofreading normal/complex 选择基础；继续盘点并接入其余职责的输入类别、复杂触发器与 route preflight，再评估是否需要逐职责复杂模型槽。低暴露窄字段白名单须单独有精确字段约束和验收依据；R8c 再评估 reasoning effort 映射。每阶段继续保持授权最小化、未知来源拒绝高暴露路由并用 Windows 隔离 TTY 验证。

## 2026-11-26 R7c Metadata translation 独立职责

- `已实现` profile v12 新增 `METADATA_TRANSLATION_MODEL`，并接入配置向导、持久化、runtime、diagnostics、CLI 预检及 metadata 候选执行。该职责只授权 `source_text`，作用范围是 M0 已定义的作品/章节/话标题等 metadata 字段，不自动扩展到章节正文。
- `已实现` 读取 v1–v11 profile 时不自动补入 metadata assignment。通过向导明确绑定后才按 v12 保存，并对新职责导致的 grant 变化应用现有确认流程。
- `已实现` metadata 执行脚本拒绝临时任意 model ID；保存的 role capability 必须与实际 provider、request model、endpoint fingerprint 和 protocol 匹配，route 或 capability 变化时在加载 Key 前失败。CLI 候选也只取 metadata role，不从“所有 active source_text routes”中任意选模型。
- `已验证` API pool/runtime/diagnostics、CLI、metadata execution 定向 329 项通过、1 项平台能力跳过；Windows API TUI、Gemini Decision/Embedding 和 RAG 定向 85 项通过。
- `已验证` Windows v12 新建 profile 键盘 TUI smoke 与 metadata M1 loopback TTY smoke 均通过；M1 只访问随机 `127.0.0.1` fixture，单次请求产出 8 字段 review-pending candidate，来源计划保持不变。
- `已验证` 整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1432 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py` 的 7 项 loopback mock E2E 通过，237.221 秒，退出码 0。
- `未验证` 没有调用真实 Provider、访问真实用户配置/凭据或验证实际模型质量。模型复杂度双槽、R8 风险/复杂度路由仍是后续阶段。

## 2026-11-26 Gemini Decision / Embedding 配置连通性探测

- `已实现` `/api` 已保存配置管理中的 Decision 1 与 Gemini Embedding 2 子菜单各提供一个可选 endpoint probe；配置/保存本身仍不联网。用户须明确确认一次发送。数据固定为非项目 synthetic 文本，不发送小说、译文、知识或 TM；取消不读取 Key。
- `已实现` Decision 1 通过 `client.decisions.create()` 请求并验证 Noul probability/confidence；Embedding 2 通过 `client.models.embed_content()` 请求并验证单向量、显式截断回执和已保存维度。请求 timeout 为 10 秒，SDK retry attempts 为 1；失败不自动重试、不换 endpoint，结果不写入 API profile 或日志正文。
- `已验证` 本机 Windows SDK 经 `127.0.0.1` loopback 验证 Decisions `v1beta` 成功响应可解析、429 只发一次；管理菜单键盘路径与取消/不改 profile 已由 160 项定向回归覆盖。
- `限制` probe 只证明一次 synthetic 请求在当前配置下通过 endpoint 交换和结构校验。它不验证账号配额/计费状态、持续服务可用性、Embedding 语义效果、Decision 排序效果、R18 内容处理或真实书籍数据授权；这些仍须独立验收。真实 Google 请求没有执行。
- 具体测试命令与工作区边界见[开发记录](development.md#2026-11-26-gemini-decision--embedding-配置连通性探测)。

## 2026-11-26 API 池 v11 知识审核职责

- `已实现` profile v11 新增独立 `KNOWLEDGE_REVIEW_MODEL`，接入 `/api` 新建与职责重分配、最小数据授权、运行时环境、知识候选审核命令和诊断。该角色最小 grant 为 `book_knowledge`、`source_text`。
- `已实现` 知识审核优先使用独立职责；旧 profile 或未配置该职责时回退到 `PROOFREAD_MODEL`。v1–v11 可读取且读取不自动迁移；用户显式重分配职责后才保存为 v11，旧 Decision/Embedding 绑定与凭据引用保持原样。
- `已验证` API pool/diagnostics/runtime、Windows API smoke、CLI 与知识审核定向回归 297 项运行、1 项 Windows 能力跳过、0 失败；整仓 `scripts\run_unit_tests.py` 1410 项运行、9 项 Windows 能力跳过、0 失败。随后 Windows PTY 新建 profile v11 smoke 与 Gemini/API/RAG/evaluator 定向回归 359 项通过。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过，215.107 秒，退出码 0；负向 fixture 的 content-filter/段落数失败输出符合预期。
- `未验证` 没有验证知识审核语义质量、真实 Google endpoint 或 Gemini 质量/延迟/费用。
- `未验证` 独立职责只证明本地路由与授权路径接通，不证明知识审核语义质量，也不把 Gemini Decision 1 变为知识批准器。Decision/Embedding 的真实质量评测仍需 G3 获准数据、用途授权、预算与预设门槛。

## 2026-11-26 R7a 定向返工独立模型职责

- `已实现` API pool profile v10 增加 `REWORK_MODEL`，新建配置向导将其作为独立职责展示和授权。返工 role 使用 `source_text`、`translation_text`、`book_knowledge` 三类最小授权；终审 route 必须与初译、校对及返工 route 的 endpoint/model identity 均不同。
- `已实现` `pipeline.py` 和 AI 定向返工执行器优先使用 `REWORK_MODEL`；未配置时沿用 `PROOFREAD_MODEL`。v1–v9 profile 读取时不自动迁移或改写。用户通过 `/api` 明确重分配职责后才写入 v10；v1–v5 仍须先显式完成现有协议 v6 升级。v9 的 Decision、Embedding、维度和其他职责绑定在合成升级中保持不变。
- `已验证` Windows API pool/diagnostics/runtime/pipeline/selector 定向回归 320 项通过；AI 返工/审阅/编排回归 100 项通过、1 项平台能力跳过。PTY 新建 profile smoke 完成双 API、七项职责、grant 确认及 v10 保存/回读，Provider 请求为 0。整仓单测 1391 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。命令只用 synthetic profile/credential 和本地测试替身，不访问 Provider。
- `部分实现` 这是 R7 的最小增量。Metadata translation、knowledge review 独立 role、复杂模型槽与四档 reasoning mapping 仍未实现；不把定向返工 role 解释成这些能力已经完成。
- `风险与回滚` v10 不被旧版运行时代码识别；当前没有自动 v10→v9 反向迁移命令。启用 v10 前须保留可运行的旧程序/配置恢复方案；需要恢复旧职责路由时，当前版本可显式把返工绑定到校对 route，但这仍保存为 v10。不得用旧版程序直接打开 v10 profile。
- `下一步` 完成 R7 其余职责前，先确认 Metadata translation 与 knowledge review 的实际调用边界和数据 grant；随后设计 R8 风险/复杂度门禁。复杂模型默认不触发，Gemini Decision 1 仍限 reviewed-TM 路由及现有 G3 评测门槛。

## 2026-11-26 Gemini Developer API 与模型专用端点边界

- `已核对` 普通 Gemini 文本生成使用 Interactions API；Decision 1 仍走 Google Decisions API，Embedding 2 仍走 Embeddings API。Decision/Embedding 是模型专用端点，不应为了统一生成协议而改写成 Interactions 请求。当前代码分别通过 `client.decisions.create()`、`client.models.embed_content()` 和异步 Embedding Batch SDK 调用。
- `已核对` Gemini Embedding 2 的官方模型页列出每项输入最多 8,192 tokens，并支持默认 3,072 维及推荐的 768/1,536 维。这个服务限制不是字符数上限；本地代码不会用字符数冒充 tokenizer 预算。
- `已核对` 当前 Windows venv 的 `google-genai` 3.6.1 将 `EmbedContentConfig.auto_truncate`、`ContentEmbeddingStatistics.truncated/token_count` 和 `EmbedContentResponse.truncated` 标记为 Gemini Enterprise Agent Platform 专用；Developer API 序列化器会在联网前拒绝 `auto_truncate`。同步与异步路径现会在响应明确带有截断 `true` 标记时失败关闭，但不假设 Developer API 会返回这些字段。
- `未知` 本次没有向 Google Developer API 发送超过 8,192 tokens 的输入；其对单项超限的实际响应、SDK 是否解析逐项 token 统计，以及是否存在兼容的逐项预检方式均未验证。显式回执保护不等于预检，不能据此声称长输入会被检测、截断或拒绝。
- `下一步` 在配置/数据所有者批准具体 Google 项目、synthetic 输入与预算后，再以不含作品内容的超限输入核对 Developer API 行为；若需 token 预检，应先确认端点兼容性与额外请求延迟，再决定是否实现。当前向量写入和候选发布保持既有错误处理与人工审核门禁。

## 2026-11-26 Google Decisions 能力与计价复核

- `已核对` Google Decisions API 对一个共享输入支持 `noul`、`choice`、`score` 等 typed questions，最多 1,000 个问题；官方说明这些问题共享一次模型 forward pass，增加问题通常不会显著增加推理延迟。共享 input 按请求计量一次，但每个 question 的 instruction/criteria 仍会增加输入 tokens。官方公开价为 no-cost tier 可用、paid tier 每百万输入 tokens `$0.10`、输出 tokens 不计费；no-cost 与 paid 的数据处理条款不同。官方公告还宣称 150–250 ms 端到端延迟，这只是供应商指标，不是本项目实测。使用前应复核当前条款、目标项目 tier 和 AI Studio 账单设置。[Decisions API](https://ai.google.dev/api/decisions)、[Decisions API guide](https://ai.google.dev/gemini-api/docs/decisions-api)、[官方公告](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)、[Gemini API 定价](https://ai.google.dev/gemini-api/docs/pricing)。
- `已实现` 当前正式 RAG 对最多 8 条 reviewed-TM 候选提出 16 个 Noul 判断并共用一次请求；受控 trial 在同一请求增加 1 个 Choice 与 8 个 Score 判断，总计最多 25 个问题。D1 的共享输入能力已用于减少请求往返，但本项目仍将候选数限制为 8，不按供应商上限扩大发送数据或自动启用额外任务。
- `未验证` 官方计价不能代表本账户实际账单；SDK `provider_input_tokens` 不是费用，也不能直接乘公开单价替代实际计费口径。Trial 的 `reported_cost` 仍须来自外部账单/控制台。项目级质量、延迟和费用均待 G3 的获准样本验收。

## 2026-11-26 Gemini Decision 生产 binding 提示

- `已实现` Windows API 池向导在新增 Gemini Decision 1 binding 前明确说明保存后会自动参与正式 RAG 的 reviewed-TM Noul top-1 重排，当前 `0.8/0.15` 门槛未经项目人工 gold set 校准，且无质量、延迟或费用改善证据；保持 cosine-only 的方式是不配置或在管理菜单停用 D1。Choice/Score 仍仅限受控评测。
- `已验证` `tests.test_api_pool` 115 项通过；Windows `--decision-binding` keyboard TTY 实跑显示该提示，并完成隔离 synthetic profile v8 保存/回读，未改变普通 API route、未访问 endpoint。无 profile schema、授权或生产阈值变更。
- `未验证` 仍无获准真实样本、人工 gold set、Google endpoint 实测或质量/费用/延迟数据；G3 必须保持开放。

## 2026-11-26 Google Interactions API 版本复核

- `已核对` Google 官方 Interactions v1 reference 明列 `POST /v1/interactions`；API versions 文档说明 Interactions 核心能力在稳定 `v1` 与 `v1beta` 均受支持，Models API 列表端点为 `GET /v1beta/models`。官方指南中的 v1beta 请求示例不表示 v1 不支持 Interactions。
- `已实现` 当前 `api_protocols.py` 默认生成请求使用稳定 `/v1/interactions`，明确以 `/v1beta` 为 Base URL 时继续使用 beta 路径；模型目录使用 `/v1beta/models`。本次官方复核确认无需改动协议代码。
- `已验证` 当前 Windows TTY 四协议成功路径、Google 空目录手动 fallback 与 429 单次失败路径均通过，定向回归 157 项通过；详见[开发记录](development.md#2026-11-26-windows-api-四协议-与-google-interactions-版本复验)。
- `未验证` 本地 loopback 不证明真实 Google endpoint、账户权限、模型质量、费用或延迟。[Interactions API v1](https://ai.google.dev/api/interactions-api-v1)、[API versions](https://ai.google.dev/gemini-api/docs/api-versions)、[Models API](https://ai.google.dev/api/models)。

## 2026-11-26 Gemini Embedding 2 输出维度

- `已实现` 独立 Embedding 向导对 `gemini-embedding-2` 提供 API 默认维度、3072、1536、768 选项。Google 官方指南说明该模型默认输出 3072 维，并推荐通过 Matryoshka Representation Learning 使用 768 或 1536 维；本项目不开放未经该指南明确推荐的任意维度。
- `已实现` schema v9 只为 Gemini Embedding 2 绑定增加可选 `output_dimensionality`；旧 v1–v8 profile 不迁移，Google Decision 仍可独立使用 v8。运行时把明确值传给 `EmbedContentConfig`，响应长度需匹配；身份使用实际返回向量维度。
- `已实现` 向导要求确认该选择会改变向量身份，且不会自动重建/切换 TM。请使用现有 `scripts/rebuild_tm_embeddings.py` 隔离生成 candidate、`scripts/collect_tm_embedding_rankings.py` 和 `scripts/evaluate_tm_embeddings.py` 对照排名，并完成人工审核后再显式切换。
- `已验证` Windows 键盘 TTY synthetic smoke 以 768 维完成 v9 保存/回读；普通 API route 不变、合成凭据隔离、请求 endpoint 数为 0。整仓测试和具体计数见[开发记录](development.md#2026-11-26-gemini-embedding-2-输出维度配置)。
- `未验证` 未调用真实 Google endpoint，未对项目 TM 生成 candidate，也未测召回、存储、延迟或费用；降低维度对当前项目的质量/性能影响未知。官方技术依据：[Gemini Embeddings 指南](https://ai.google.dev/gemini-api/docs/embeddings)。

## 2026-11-26 Gemini Embedding 2 异步 Batch 路线

- `已核对` 在线 RAG query、TM 写向量和章节对齐仍使用同步 `embedding_provider.py`；交互请求必须立即获得向量。同步路径和默认 create-only TM candidate 重建行为没有改变。
- `已核对` Google Gemini Developer API 的 Batch reference 另提供 `POST /v1beta/{batch.model=models/*}:asyncBatchEmbedContent`，将 `embedContent` 请求排队处理；这不同于同步 `batchEmbedContents`。截至 2026-11-26，官方价格表列 Embedding 2 文本标准付费价 `$0.20`、Batch 付费价 `$0.10`/百万 tokens，Batch 无免费层。实际账单、项目是否满足付费层和具体请求限制尚未验证；执行前须重查官方条款与价格。[Batch API reference](https://ai.google.dev/api/batch-api)、[Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)。
- `已核对` 本机 `.venv` 安装的 `google-genai` 3.6.1 提供 `client.batches.create_embeddings()`，SDK 源码将其标为 experimental；项目依赖仍为 `google-genai>=3.2,<4`。运行时检测该方法，不支持时明确拒绝异步模式，同步重建不受影响。没有调用真实 endpoint。
- `已验证` 本机 SDK 经随机 `127.0.0.1` loopback 完成一次异步 Batch 提交/响应解析契约测试，确认 `/v1beta/models/gemini-embedding-2:asyncBatchEmbedContent`、inlined 输入及显式维度字段；此合成检查未调用 Google endpoint，也未提交真实 job。
- `部分实现` `gemini_embedding_batch.py` 与 `scripts/rebuild_tm_embeddings.py --google-async-batch-state <仓库外绝对路径>` 已提供显式离线 candidate 模式。只有新建 state 时要求交互 TTY 精确输入 `SEND`；请求前仍校验模型来源、`source_text` grant、Embedding 2 和 paid tier。绝对 state 路径的父目录必须已存在且位于仓库外。
- `部分实现` 本地 state 仅保留 request/source/manifest/output 摘要、条目/章节计数、匿名显示 ID、job resource name 和有限生命周期状态，不保存原文、译文或 Key；发往 Google 的 `display_name` 使用随机不透明值，不包含内容摘要。先持久化 `sent_unknown` intent，再发出一次请求；已知 job name 只查询/续接，提交响应丢失时按唯一 display name 对账，不能唯一匹配则停止且不自动重发。
- `部分实现` 只接受完整、有序的 inline response 列表；校验数量、逐项错误、有限向量、维度和向量身份。提交后重新读取 TM、manifest 并重跑来源审计；候选仍以 create-only 原子写入，写入前/后中断可用同一 state 恢复。异步模式不会覆盖源 TM、reviewed snapshot 或自动批准候选。
- `已验证` Windows synthetic helper 与真实来源 fixture 共 21 项定向回归通过：覆盖 paid/source 授权、SEND 确认、未知提交不重发、唯一 display-name 对账、过期/失败项拒绝、响应校验、TM/来源复验和候选写入中断恢复。没有调用真实 endpoint。
- `限制与剩余验收` SDK API 仍是 experimental；依赖下限 3.2 的安装若没有该方法只能使用同步路径。当前只支持 inline input/output；远端服务端限制、结果保留/删除行为、真实 provider 兼容、实际费用/时延和项目样本召回收益均未验证。官方文档的 Batch API 总览与 embedding 方法细节存在范围表述差异，真实提交前须重新核对当前 API reference 和账户实际可用性。
- `风险与回退` 不对在线 RAG、query embedding、章节对齐或 Decision 1 使用异步 Batch。SDK 缺少能力、来源不明、非 paid、提交状态未知、部分/无效/过期结果、TM/manifest 改变或目标文件已存在时均停止；继续沿用同步重建和现有 reviewed snapshot。候选只有经现有逐对审核、排名评估和人工显式切换后才可使用。

## 2026-11-26 Gemini Decision 与 Embedding Windows 续接

- `已实现` formal reviewed run 在 `StageReports/DecisionIntents/` 按话目和规范化请求 SHA-256 查找/持久化意图；已有 `completed` 可在不读取 API Key 的情况下复用，`sent_unknown` 或已完成的请求错误则不自动重发并回退 cosine。仅首次 dispatch 在 Key 存在时 create-only 写入 `sent_unknown`，随后才创建 SDK client；完成时原子更新为 `completed`，只存有限状态、可能提升的候选索引、SDK latency 和 input-token count，不保存 query/candidate 文本、分数或完整次序。StageReport 仍只记录状态、请求数、时延、token 和固定模型/策略身份；intent 持久化失败时不会发请求。此为客户端侧每个相同请求至多尝试一次，不是 Google 服务端 exactly-once；请求哈希也属于应随本地 run 目录保护的元数据。token 不代表成本。
- `已实现` Decisions API HTTP 400 的结构化拦截错误按当前 `google-genai` SDK 的 `BadRequestError.status_code/body` 分类，并兼容带 `code/details` 的 API error 形态；只接受 `error.code` 拦截白名单，一般 400 保持 `request_error`。原错误消息、代码和详情均不进入诊断/持久化，原异常仍交由 RAG 既有 cosine fallback 边界处理。响应对象上的 `prompt_feedback.block_reason` 路径保持不变。
- `已验证` 本次增量定向回归 213 项通过；整仓非 E2E 为 1321 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 7 项通过。构造测试确认仅 formal reviewed run 注入诊断 callback。`pipeline.py` 与相关测试通过 `py_compile`，`git diff --check` 通过。详细命令及负向 fixture 边界见[开发记录](development.md#2026-11-26-gemini-decision-正式运行观测接入)。
- `已验证` Windows 键盘 TTY 当前工作树重新走通 Gemini Embedding 2 profile v9/768 维 binding 保存/回读，以及 D1 本机盲标的 trial v2、human-score sidecar 与 dry-run；均无真实 endpoint 请求。
- `已验证` Windows API 管理 TTY 还通过 D1 profile v8 binding/grants/source evidence 保存/回读；统一 API 向导经本机 loopback 完成 Google Interactions 模型目录和一次合成生成。无 Google 外部请求；详细命令与范围见[开发记录](development.md#2026-11-26-gemini-decision-与-embedding-windows-键盘-tty-复验)。
- `已验证` pipeline/RAG 合约测试以合成 reviewed TM、embedding 和 stubbed Decision 次序贯通 `RAGEngine.query_translation_memory` 到 `TranslationPipeline._build_run_context`，确认重排后的例子顺序实际进入翻译上下文；本轮定向三模块 209 项、整仓 1318 项通过，9 项按 Windows 能力跳过。它证明模块契约，不证明真实 Decision 排序或翻译质量。
- `未验证` 上述 TTY 与跨模块测试只证明本地交互、凭据引用隔离和模块数据流契约；不证明 Google Decision/Embedding endpoint 兼容、D1 质量、Embedding 召回、成本或延迟。G3 仍依赖人工审核数据、授权和 held-out 评测。

## 2026-11-25 Gemini Decision 1 与 Embedding 2 接入状态

- `已实现` `gemini_decision.py` 使用 `google-genai` Decisions API，而非生成 API。RAG 对最多 8 条已审核 TM 候选发一个共享输入请求，并为每条分别以 `noul` 判断 query/source relevance 与 source/translation fidelity；排序分数取两项 yes 概率与 confidence 的较低值。二元 Noul confidence 按胜出答案概率校验为 `max(yes_probability, 1 - yes_probability)`，容差 0.01。两个维度都达到 `0.8` 且领先第二名至少 `0.15` 才提升首位，否则保留 cosine 顺序。请求使用裸模型 ID `gemini-decision-1`，与官方 SDK 示例一致。它不用于自由生成、批准或发布。
- `已实现` Google Decision 与 Google GenAI Embedding 使用 API profile v8 数据层级扩展，保存模型、来源声明、对应文本授权、`google_data_tier` 和独立凭据引用；schema v9 仅为显式 Gemini Embedding 2 输出维度扩展。常规生成路由仍遵循 schema v6。请求前来源/类别门禁失败、数据层级为 `unknown`、SDK 错误、无效结果或置信度不足均不改变检索顺序。旧 profile 不自动迁移；旧 Decision binding 按 `unknown` 处理，必须经向导重新确认后才可 live 请求。
- `已实现` 已保存 API 池菜单支持配置/轮换、停用或取消 Gemini Embedding 2 binding；停用清理对应的向导凭据引用并保留普通生成 route 与 Gemini Decision。拒绝停用和中途取消保持原 profile。Windows 键盘 TTY 的保存/回读与停用回归见[Embedding 管理检查点](development.md#2026-11-25-windows-gemini-embedding-2-已保存配置管理-tty)。
- `已实现` Google 层级是操作者依据当前 AI Studio 项目和具体模型条款作出的声明，程序无法远程核验。向导只接受 `paid` 或 `free`：free 需要明确同意 Google 可能将内容用于产品改进；未确认或未知状态不读取 Key 发请求。[官方 Gemini API 定价表](https://ai.google.dev/gemini-api/docs/pricing)对 Gemini Decision 1 与 Embedding 2 区分 free/paid 数据使用条款；配置前须检查当前项目显示，不能从 Key、模型 ID 或 endpoint 推断。
- `已实现` Google Decisions API 可对一个共享输入提交多项封闭问题；官方说明支持最多 1000 项问题。生产路径对最多 8 条候选提交 16 个 Noul 问题，按相关性和译文忠实度分别判断；受控 trial 另加一个 Choice 与每候选一个 Score，最多 25 个问题。当前仍保持 8 候选上限，未据 API 上限扩大批次或推断质量收益。
- `部分实现` Gemini Decision 1 的当前生产用途是已审核 TM 文本候选的 `noul` relevance/fidelity 决策；`choice` 与固定 0–4 `score` rubric 只在受控采集使用，不进入生产排序。虽然 [Gemini Decisions API 公告](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)和[Gemini Embeddings 指南](https://ai.google.dev/gemini-api/docs/embeddings)描述多模态输入能力，当前 `gemini_decision.py` 只接受字符串 query/candidate，`embedding_provider.generate_embeddings` 只接受 `list[str]`；现有来源 bundle 没有图片/音频/视频附件契约。因此本项目目前仅走文本路径。新增媒体路径还需先绑定可审核来源资产、确认对应数据授权与接收范围，并用真实合成媒体验证协议，不从模型能力宣称推导项目已支持。
- `已实现` G2 adapter/RAG 的实验性 observation callback 可向调用者提供状态、概率/置信度、候选次序、请求数、SDK 耗时和输入 token 数；正式 reviewed run 的 `StageReports` 使用更小的持久化白名单，仅含状态、单次请求数、耗时、输入 token 数及固定模型/策略身份，不写任何候选分数/顺序或文本。回调异常不应改变 RAG 结果；输入 token 缺失记为未观测，且不是账单。受控 trial 在单次请求中采集 Noul、Choice 和逐候选 Score rubric；离线 evaluator schema v5 并列校验三者，报告 Score usable 排名及 rubric 概率 Brier 分数；development-only 门槛回放仍只针对 Noul，held-out 数据不参与回放报告，实际费用仍需从外部账单单独记录。
- `已实现` `scripts/run_tm_decision_trial.py` 将人工标注的单 split 输入接入真实 D1 的受控采集：dry-run 不读 profile/key；显式 `--send` 和二次 `SEND` 确认后才读取独立 binding。单次请求同时收集 Noul、实验用 Choice 与 Score 输出；文本只留在调用者本机输入文件并按授权发送，v5 checkpoint、manifest 与评测产物不保存文本，既有 v4 工件保留。Windows 锁、逐请求 intent/checkpoint、未知完成状态阻止自动重发、人工确认开发集冻结及 held-out 输入封存均已实现。当前只用合成 fixture 验证，尚无真实样本或外发批准。
- `已实现` Windows 统一 CLI `/tm-decision-label` 与 `scripts/label_tm_decision.py` 可从仓库外 worksheet 本地生成 D1 trial-input v2；界面随机呈现候选并采集相关性/忠实度标签，receipt 绑定 worksheet SHA-256、审核者声明、UTC 时间和判断数量。该工具不调用模型；receipt 不认证审核者身份，亦未建立真实人工 gold set。schema/数据边界见[Decision 排序评测](decision-ranking-evaluation.md#windows-本地标注)。
- `已实现` 当前 D1 adapter 使用 Gemini API / Google AI Studio API key。Google Cloud / Vertex authentication 和 endpoint 未实现。生产 RAG 使用 `noul` 做 yes/no；`choice` 与 `score` 已接入受控人工标注排序对照，但不进入生产排序。
- `已核对` 2026-11-25 核对的 [Gemini Decisions API 指南](https://ai.google.dev/gemini-api/docs/decisions-api)建议原子 yes/no 使用 `noul`；官方 [Gemini Decisions API Codelab](https://codelabs.developers.google.com/getting-started-with-gemini-decisions-api)示例中的 Noul yes probability 范围为 0.01–0.99，二元 confidence 等于胜出结果的概率，即 `max(yes_probability, 1 - yes_probability)`。实现以 0.01 容差校验 confidence，并在 adapter、采集、恢复和离线评测统一约束 probability 范围。[Gemini Decisions API 公告](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)列出 `noul`、`choice`、`score` 和共享输入多问题契约。[Gemini Embeddings 指南](https://ai.google.dev/gemini-api/docs/embeddings)说明 Embedding 2 的任务说明随输入文本传递，并按独立 `Content` 项返回独立向量；逐点验证与项目状态见[开发记录](development.md#2026-11-26-gemini-decision-noul-概率范围契约)。
- `已修复` Gemini Embedding 2 对每批输入分别包装独立 `Content`，保留一段对应一个向量并减少 HTTP 往返；文档和查询分别采用任务前缀，使用新身份 `gemini-embedding-2-search-v1`。其中 TM `task_type` 是本地向量身份标签，不会作为 API `task_type` 参数发送。旧向量保持隔离，未对本机 TM 执行重建/切换。依据与测试见[批处理更正记录](development.md#2026-11-25-gemini-embedding-2-batching-correction)。
- `已实现` `scripts/evaluate_tm_embeddings.py` 离线汇总 baseline/candidate 索引排名，校验两套 embedding identity、匿名 query/candidate IDs、人工标签与可选查询耗时；报告含 relevance、译文忠实度、usable、top-1 变化及 Hit Rate/MRR。配套 `scripts/collect_tm_embedding_rankings.py` 在确认后可用不同 profile/identity 为每份 reviewed index 生成 query 向量并在本机排名；仍无人工 gold set，故没有项目质量测量。契约见[Embedding 检索评测](embedding-ranking-evaluation.md)。
- `已验证` D1 Score/Choice 受控对照见[Score 集成检查点](development.md#2026-11-25-gemini-decision-score-受控评测)；profile v8 与 Windows TTY 生命周期见[数据层级门禁检查点](development.md#2026-11-25-google-gemini-数据层级门禁与-profile-v8)。loopback/mock 只验证本地协议，不代表真实模型质量。
- `部分实现` R9 的本地 SDK 适配、配置、数据门禁、合成契约测试和 D1/Embedding 受控采集入口已落地；Google 真实服务、账户层级、Decision 质量、Embedding 召回/维度、配额/费用/延迟、Ubuntu Secret Service 尚未验证。Embedding 2 已按批发送独立内容项；批量规模和服务端限额仍需真实端点实测。切换现有 TM 前需生成并人工审核候选向量，再比较检索效果。
- Decision 1 的额外能力分阶段评估：G1 以本地 contract test 验证当前 `noul` 请求和保守 fallback；G2 本地 evaluator v5 校验匿名 Noul/Choice/Score 数值观测、SDK 输入 token 计数与冻结策略，可在 development 上对明确给出的 Noul 门槛回放比较；Choice/Score 仍只用于受控 trial，held-out 只在预先约定门槛和冻结策略后作确认性检查。工具不自动搜索/校准/选择阈值。G2 金标数据、真实请求和质量结果仍未完成。之后才可评估 Score 的生产排序或其他辅助用途。任何 D1 结果都不能单独批准知识、译文或发布；所有新用途必须先增加相应的最小数据类别 grant 和恢复/审计绑定。未建立标注集前保持现有 8 候选上限和生产扩展路径关闭。详见[离线排序评测契约](decision-ranking-evaluation.md)。
- Embedding 迁移另建 candidate，比较召回与向量身份后审核再切换；失败时保留旧 TM 和旧向量，不原地覆盖。
- 预期改进仅是待测假设：Decision 1 的批量封闭判断可能以较低输出负担改善 TM 示例排序，Embedding 2 可能改善语义召回；当前没有项目数据证明延迟、费用或翻译质量已提升。
- 当前源事实、命令与完整限制见[开发记录](development.md#2026-11-25-gemini-decision-1-与-embedding-2-接入)；旧的联合路由目标和建议仍保留为后续方案，不代表这些复杂路由已实现。

### Gemini 分阶段实施与验收

| 阶段 | 目标、范围与交付物 | 依赖 | 完成判定与验证 | 风险与回退 |
| --- | --- | --- | --- | --- |
| G0 配置与数据门禁 `已实现` | `api_pool_store.py`、`scripts/configure_api_pool.py`、`gemini_decision.py`、`embedding_provider.py`：保存独立凭据、来源和类别授权、Google 数据层级；unknown 在发送真实文本前失败关闭。 | Windows Credential Manager 或隔离测试 vault；操作者查验目标 AI Studio 项目和模型的数据条款。 | Decision/Embedding v8 round-trip，显式 Embedding 2 维度 v9 round-trip、旧版本兼容、授权拒绝不落盘；Decision 与 Embedding 均覆盖配置/拒绝/轮换/停用 TTY，Embedding 停用后 Decision binding 保留。 | 无法确认项目层级时不发送；清除 Google binding 后仍保留普通生成 route。层级声明由操作者提供，不代表系统验证账户。 |
| G1 已审核 TM 的保守重排 `已实现` | `gemini_decision.py` + `rag_engine.py`：cosine top-k 中最多 8 条已审核原译文进入单次共享输入，按相关性和忠实度判断；不确定、无效或请求失败时保持 cosine。 | G0；现有审核 TM snapshot 和用户外发确认。 | `tests.test_gemini_decision`、`tests.test_rag_engine_unit` 与 SDK loopback 验证请求形状、候选边界和 fallback。 | 当前 `0.8/0.15` 是未校准工程门槛；遇错禁用重排，RAG 仍使用原 cosine 顺序。 |
| G2 匿名观测与离线评测工具 `已实现` | `gemini_decision.py` observation callback、Decision gold v5 evaluator、`scripts/evaluate_tm_decision.py`、`scripts/run_tm_decision_trial.py`、`scripts/compare_tm_decision_labels.py`、Embedding gold v1 evaluator、`scripts/evaluate_tm_embeddings.py` 和共享 `tm_evaluation_statistics.py`：D1 采集须显式同意，评测产物只保存匿名指标。 | 不需要真实数据；真实评测另需数据所有者授权、样本范围与预算。 | evaluator/collector 单测验证 Noul/Choice/Score schema、split 隔离、隐私边界、恢复、重复请求保护、ranking 与 Score Brier 指标和 development-only Noul 门槛回放；双盲标工具校验同 worksheet/protocol 和完整覆盖，报告二元 Cohen κ 与 0–4 二次加权 κ；可选 query-group sidecar 检查全覆盖和跨 split 泄漏，并可复现地计算章节 cluster-bootstrap 区间；两个排序 evaluator 默认只输出 development，held-out 必须显式选择。 | collector 不造标签、不自动调参或切换索引。κ 不定义时报告 null，不裁决或合并标签；reviewer 声明和 group ID 不认证审核身份、独立性或章节归属。少于 20 组有警告、少于 2 组不估计；单份报告最多 2000 万 metric-group draws；统计工具不提供质量验收结果。未知请求状态阻止重发；输入越界即拒绝。 |
| G3 获准样本上的质量/成本验收 `部分实现` | D1 Noul/Choice/Score 受控采集、恢复及开发/留出冻结入口已实现；仍需按授权建立人工审核 gold set 并真实评估 D1 与 Embedding 2。评测可用率、误提升、Score 概率对齐、Hit Rate/MRR、章节 cluster-bootstrap 区间、p50/p95 延迟、请求数与外报费用。 | 操作者确认可用样本、接收端/数据授权、预算和预设通过门槛；真实请求前核对 endpoint 与模型身份。 | 只在 development 选择并冻结模型、prompt、索引和门槛，再做一次 held-out 确认。报告需给出匿名章节组数、 paired 区间和样本覆盖，不以区间替代人工标签审查或 held-out 门槛。具体命令见两份评测契约。G3 不阻断当前由操作者配置独立 D1 binding 后显式启用的保守 Noul TM 重排；G3 决定是否保留/调整策略、主张项目质量收益或扩展到 Choice/Score 等用途。mock/SDK loopback 不算质量验收。 | 未达门槛或样本不足时保留 cosine 与现有 TM snapshot；可移除 D1 binding 回到 cosine-only。Embedding candidate 单独存放，禁止覆盖旧向量。 |
| G4a 单话译文风险 shadow `已实现` | `translation_decision_shadow.py`、`scripts/run_translation_decision_shadow.py` 和统一 CLI 命令：对当前 source/candidate 以一次共享输入采集语义偏移、实质漏译、无据增译三项固定 Noul 概率；写入与 run/source/candidate/policy/request 摘要绑定的独立 `AIReviews/<episode>/DecisionShadow/` 记录。 | 活动 run、当前候选和审核策略可通过既有校验；D1 独立 binding、`source_text` + `translation_text` 授权及非 unknown Google 数据层级；操作者先确认统一 CLI，再对完整文本精确输入 `SEND`。本动作不读取项目 JSON/仓库 `.env`；超时取 `API_TIMEOUT` 环境值或默认 10 秒。 | 本地测试验证 preview 不写盘/不读 Key、发送前复核哈希与文件锁、最多 24,000 序列化字符且拒绝截断、一次请求、有限脱敏结果、完成结果复用和 `sent_unknown` 阻断/人工确认恢复。结果仅作旁路信号，不进入终审报告、不改 verdict/返工/发布。 | 当前无真实服务和模型质量证据。它不是 G3 gold-set 评测，也不自动升级审核。请求未知时禁止重发；操作者未确认 Google 收到状态前保持冻结。功能可通过不调用该 CLI 停用；回退不触碰 run、终审或发布数据。 |
| G4 Decision 质量分流与知识 triage `计划` | 在独立验证后，评估 `choice`/`score` 或译文风险信号是否适合提示现有终审/人工复核；知识 triage 是另一独立用途，不与译文风险合并。 | G3 对相应数据用途达标；每个新目的另需授权、标注集、held-out 结果及可恢复审计记录。 | 单独离线对照漏检/误报、每话延迟和费用；只有预先验证的门槛可提示升级复核。Decision 不得单独通过、批准知识或发布译文。 | 与 TM 重排和 G4a shadow 独立开关；失败或撤回时回到现有 reviewer，不能改变既有通过门槛或审核记录。 |

### Gemini Decision 1 集成顺序

- `已核对` 截至 2026-11-26，Google Decisions API reference 仍标为 beta，接口是 `/v1beta/decisions`；一份共享输入可带多项 `noul`、`choice`、`score` 问题，答案携带概率/置信度，输入拦截可由 `prompt_feedback.block_reason` 表示。官方文档：[Decisions API reference](https://ai.google.dev/api/decisions)、[Decisions API guide](https://ai.google.dev/gemini-api/docs/decisions-api)、[官方公告](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)。
- `已实现` 项目数据流是 Embedding/RAG 先产生 cosine 候选，D1 只对 reviewed TM 的至多 8 条原译对做一次共享输入判定，排序后才把 few-shot 例子放入生成模型上下文。生产问题最多 16 个 Noul；隔离 trial 再加 1 个 Choice 与每候选 1 个 Score，最多 25 个问题。继续保持本地 8 候选上限；不以供应商理论问题上限扩大上下文、候选量或外发数据。
- `策略` 第一优先级是在现有 retrieval 用途内比较 Noul、Choice 的 `none_usable` 弃权及 Score 的五档人工校准。若 held-out 证明弃权能降低错误示例污染，再单独实现“本次不注入 TM”的受控开关；若 Score 在人工 0–4 复用等级上有稳定优势，再评估替代排序。两者都不能从 `confidence` 直接推断质量或自动修改当前 `0.8/0.15` 门槛。
- `策略` 第二优先级才是对已生成译文做封闭 rubric 预检，并把风险项送入现有终审/人工复核。它需要独立的用途授权、source/draft 对照标签、严重问题漏检门槛及请求审计；模型只可升级复核，不能通过、返工或发布。其后才能评估知识证据 triage；它需要 `book_knowledge` 类别授权和候选知识到原文证据的可追溯绑定，当前 Decision binding 不具备此授权。
- `已实现` G4a 以独立 CLI 执行三项固定译文风险 Noul shadow；当前仅保存数值信号，不接入以上自动/半自动分流。须先检查脱敏 preview 并在统一 CLI 与子命令分别确认；未配置 D1 或数据 tier/grant 不满足时停止。
- `边界` Google 文档描述 Decision 1 和 Embedding 2 有多模态能力，但当前适配器、评测 schema 和书籍 bundle 都是文本契约。插图/音频/视频能力需先实现来源资产、版本/hash、内容授权和本机合成 fixture，再单独评估；本阶段不加入媒体内容。
- `G3 完成标准` 数据所有者在仓库外提供获准 query/TM 样本、独立人工 relevance/faithfulness/0–4 标签、Google 接收 endpoint 与层级确认、预算上限和数值化验收门槛。只用 development 选择/冻结 rubric、prompt、阈值与索引；held-out 只运行一次确认。排序报告比较 usable Hit Rate/MRR/NDCG、有害 top-1 变化、覆盖/弃权、Decision Score 校准、输入 token/请求数、延迟和外部账单金额。若要宣称最终译文质量提升，还须按[Decision 评测契约](decision-ranking-evaluation.md#d1-排序到译文输出的验收)在相同生成配置下做配对盲评。未满足门槛时保留 cosine 和现有 TM。
- `G4 回退` 每种新增决策独立开关，先 shadow 记录、不得影响翻译上下文；门槛通过后一次只启用一个决策。发现质量回退、费用超额、请求状态未知或服务不可用时禁用 D1/回到 cosine；不自动重试 `sent_unknown`，不修改 reviewed TM 或历史审批。
- `G4a 运行方式` 统一 TUI 菜单选择“Gemini D1 译文风险旁路”，输入 run、episode 和策略路径后先确认本机预检，再按 CLI 显示的哈希/长度核对；脚本只在第二次精确 `SEND` 后读取独立 D1 binding 并尝试单次请求。它不读取项目 JSON/仓库 `.env`，超时使用调用环境的 `API_TIMEOUT` 或 10 秒默认值。输入超过 24,000 个序列化字符时拒绝且不截断；`sent_unknown` 只能在核验 Google 请求记录确认未收到后，以 `--resolve-unknown-not-sent` 和精确 `CONFIRM NOT SENT` 解决。`request_error` 等终态按原请求摘要复用，不提供隐式重试。
- `性能边界` 当前每个 query 各发一个 D1 请求，并已在该请求内对最多 8 个候选提出多个 Noul 问题；受控 trial 也在相同请求中加入 Choice/Score，已利用多问题共享一次 forward pass 的能力。跨 query 合批不是已证实的优化：它至多减少 HTTP 请求封装/往返，还会让每个问题共享并看到其他 query 的输入，增加上下文干扰、失败耦合和恢复复杂度。只有端到端观测确认网络往返是主要瓶颈后，才用隔离的获准 development 数据评估；验收需覆盖排序质量、请求数、payload/token、p50/p95、成本、按 query 解码、intent/checkpoint、未知发送状态及失败隔离。不得仅因官方支持大量 questions 就扩大生产批次。

### Gemini Embedding 2 性能与召回顺序

- `已实现` 当前文本路径已用于 RAG query、TM 向量写入与章节对齐；查询/文档提示前缀不同，单个 API batch 中每条 `Content` 与返回向量逐项对应。`output_dimensionality` 支持 API 默认、3072、1536、768；每个维度身份隔离，不会混用旧向量。Google 官方推荐 3072 默认并支持 1536/768 MRL 输出；这是模型能力，不是本项目召回收益证据。来源：[Gemini Embeddings guide](https://ai.google.dev/gemini-api/docs/embeddings)。
- `已实现` RAG 当前将整章原文作为一个 query `Content`；同步与异步 Embedding 2 Developer API 请求前均以最终带前缀 `Content` 调用 SDK `countTokens`。aggregate 超过 8,192 时递归核验单项，单项超限、计数失败、非法结果或方法缺失均拒绝发送；异步拒绝发生在 `sent_unknown` intent 持久化前。该门禁不切分 embedding 内容，不改变向量身份。SDK loopback 验证了本地请求顺序和拒绝契约，真实 Google endpoint/model/account 兼容性与开销仍待验证。响应 `truncated`/`statistics.truncated` 标志及 `auto_truncate` 的 Developer API 限制见上一条；不得以字符数估算代替 tokenizer/端点验证。[Gemini Embeddings guide](https://ai.google.dev/gemini-api/docs/embeddings)。若未来评估 token-aware 分块或段落向量聚合，须作为隔离策略与旧单向量 baseline 比较，不能默默改变已发布向量 identity 或生产排序。
- `已核对` 截至 2026-11-26，Google 模型页列出 8,192-token 输入上限、128–3072 可选输出维度，并推荐 768/1536/3072；本项目向导只开放 API 默认及三个推荐维度。官方价格为 Standard `$0.20`/百万输入 tokens、Batch `$0.10`；Batch 不提供 free tier，free tier 数据可用于改进 Google 产品，paid tier 不用于该目的。项目离线 Batch 明确要求 paid tier；操作者仍须核对实际项目层级、条款与账单。[Gemini Embedding 2 模型页](https://ai.google.dev/gemini-api/docs/models/gemini-embedding-2)、[Gemini API 定价](https://ai.google.dev/gemini-api/docs/pricing)。
- `计划` 固定同一份 reviewed TM 与 query/人工标签，先以当前 3072/default 为 baseline；分别为 1536 与 768 创建独立 create-only snapshot，比较 usable Hit Rate/MRR、延迟与实际索引大小。只在 development 选维度，冻结后对 held-out 做一次确认；达到预设门槛并人工审核后才显式切换 `TM_REVIEWED_PATH`。
- `回退` 不覆盖旧 TM/向量。候选创建失败、身份/维度不符、held-out 未通过或存储/时延收益不足时，继续使用旧 snapshot 和旧 identity；重新绑定维度不会自行重建或切换索引。

## 2026-11-25 Windows API 池四协议与 Interactions 版本复验

- `已实现` API pool schema v6 将生成协议保存到每个 API entry；向导新增/编辑、API 目录探测、合成文本生成测试和 pipeline runtime 共用同一协议 ID：`openai-compatible-chat`、`openai-responses`、`anthropic-messages`、`google-interactions`。Chat 继续使用 OpenAI SDK；其余三个 REST adapter 保留现有流水线调用形状并归一化文本响应。旧 v1–v5 profile 经显式迁移后映射到 Chat，不静默升级。
- `已实现` 支持纯文本 user/assistant/system/developer 消息和 JSON mode/schema；不支持 stream、工具调用、多模态 content block 或供应商事件流。非 Chat adapter 不默认重试，减少结果不确定时重复生成/计费。
- `已实现` Google 选项是官方推荐用于新项目的 Interactions API；生成默认走稳定版 `/v1/interactions`，Models API 目录查询走 `/v1beta/models`，明确输入 `/v1beta` 生成 Base URL 时保留 beta 路径。Anthropic Messages adapter 发送 `x-api-key` 与 `anthropic-version: 2026-10-21`。模型目录能力因服务商不同而归一为 model ID；不对真实模型可用性作保证。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool tests.test_pipeline_contracts -q`：当前工作树 292 项通过。Windows 键盘 TTY 已分别为 Chat Completions、Responses、Anthropic Messages 和 Google Gemini Interactions 首次配置、保存 schema v6 profile 并回读核验；命令和隔离边界见[四协议 TTY 复验](development.md#2026-11-25-windows-api-四协议-tty-配置保存与回读复验)。测试覆盖请求/响应 schema、认证、JSON mode、端点映射、模型列表、错误与不自动重试。
- `已验证` 四协议管理 TTY 已逐一走通目录选择和一次生成；另以 Google 验证空目录的手动 ID 回退，以及 HTTP 429 后只发一次请求、配置不变。新增隔离场景为 `--loopback-catalog-empty-google` 与 `--loopback-generation-429-google`；详情见[TTY 空目录与 429 边界](development.md#2026-11-25-windows-api-tty-空目录回退与-429-边界)。
- `已修复` Anthropic `2026-10-21` Messages 请求不再携带流水线通用 `temperature`/`top_p` 字段；`tests.test_api_protocols` 覆盖该请求约束。最终全量非 E2E 为 1189 项运行、9 项平台能力跳过、0 失败，mock E2E 7 项通过；知识 bundle 抽取/审核的双摘要集成回归也通过。
- `未验证` 未访问真实 API endpoint 或用户凭据；外部兼容性、模型能力/来源、费率、质量和服务端限额需后续在明确授权下验收。该实施不会修改现有 profile schema version，也不迁移已保存的用户 profile。
- 官方协议核对来源（2026-11-25）：[OpenAI Chat Completions](https://platform.openai.com/docs/api-reference/chat/create)、[OpenAI Responses](https://platform.openai.com/docs/api-reference/responses/create)、[Anthropic Messages](https://platform.claude.com/docs/en/api/messages/create)、[Anthropic 2026-10-21 迁移说明](https://platform.claude.com/docs/en/api/migration-2026-10-21)、[Google Gemini Interactions v1](https://ai.google.dev/api/interactions-api-v1)、[Google Gemini API versions](https://ai.google.dev/gemini-api/docs/api-versions)、[Google Models API](https://ai.google.dev/api/models)。当前 Interactions v1 reference 列出稳定版 `/v1/interactions`；Models API reference 仍列 `/v1beta/models`。Google 快速入门仍有 v1beta Interactions 示例，所以默认版本依据当前 v1 API reference，且显式 v1beta Base URL 仍保留 beta。供应商文档确认请求字段，不代表本项目已连接或验证具体渠道。

## 2026-11-24 Windows 优先 API 配置实施路线与验收断点

此路线以当前 checkout 的 API 池、统一 CLI、凭据存储和测试为基线；阶段完成仅指本机可重复的代码/合成路径，不代替真实 Provider、用户私有 profile 或跨平台验收。

| 阶段 | 目标与交付物 | 依赖 | 完成标准与验证 | 风险、回退与剩余项 |
|---|---|---|---|---|
| W0 基线与边界核验 | 核实统一入口、`api_pool_store.py`、`scripts/configure_api_pool.py`、profile schema、凭据后端及测试约定；确定 Key 不回显、不进入 profile/日志、默认配置不联网。 | 当前 checkout、Windows Python 环境。 | `已验证` 代码/测试/交接互相核对；真实服务能力与本地 mock 严格区分。 | 文档可能落后源码；冲突以当前代码和测试为准。无生产状态变更。 |
| W1 统一入口与配置会话 | 从 `run_translator.py` 的 `/api` 进入既有向导；支持键盘 TUI/显式 line-mode、取消/EOF 区分、保存或仅本会话使用。 | W0。 | `已验证` API 配置与 selector/CLI 回归；向导可以返回统一菜单，临时配置退出即丢弃。 | 子进程/终端异常不得泄露 Key；会话中断不写入未确认配置。 |
| W2 profile、角色与凭据生命周期 | schema v6、显式旧版本迁移、职责/终审/备用重分配、授权先于 Key 读取、endpoint 变更重新授权、Key 轮换和凭据回滚/清理。 | W1；Windows 系统凭据 API 可用或测试注入 vault。 | `已验证` API 池、凭据、迁移和角色测试；Windows TTY 使用临时 profile/内存 vault 覆盖新建、编辑、协议选择、移除/重绑、v5→v6 与清理。 | 不自动迁移用户真实 profile；写入或删除失败保留原 profile/pending 记录，可重试。 |
| W3 诊断、能力与显式探测 | 增加不读取 Key/不联网的 profile 诊断；按 endpoint/model/protocol 精确登记非秘密能力；按所选协议的模型目录/合成文本生成仅在显式确认后访问 endpoint。 | W2；能力 registry 与 profile 分离。 | `已验证` diagnostics、runtime、probe 和 capability store 回归；四协议 loopback 测试验证 HTTP/JSON 边界；默认配置路径不访问网络。 | 用户声明的来源/tokenizer/limits 未认证；非 Chat 失败时不默认重试，能力 registry 不随 profile 清理。 |
| W4 Windows 本地 API 验收 | 汇总四协议配置/路由、角色、迁移、凭据时序、endpoint 更新授权、清理、unknown 来源默认和统一 CLI 契约；保留可复跑的隔离 TTY harness。 | W1–W3。 | `已验证` 四协议/API pool/probe/pipeline 定向回归 292 项通过；Windows TTY 对四种协议分别完成首次配置、schema v6 保存/回读和模型目录选择/一次 loopback 生成；Google 另覆盖空目录手动 fallback 与 HTTP 429 单次失败且配置不变。既有 API/CLI/TUI 证据见[四协议配置 TTY](development.md#2026-11-25-windows-api-四协议-tty-配置保存与回读复验)、[四协议 W4 loopback TTY](development.md#2026-11-25-windows-api-四协议-w4-loopback-tty-验收)、[空目录与 429 边界](development.md#2026-11-25-windows-api-tty-空目录回退与-429-边界)、[Windows API 四协议接入](development.md#2026-11-24-windows-api-四协议接入)及[前序 Windows API 复验](development.md#2026-11-24-windows-api-来源默认值与-tty-复验)。 | 本地合成/loopback 不验证真实模型身份/能力、费用、人类审核或译文质量。W5 真实 endpoint 与 Ubuntu/D-Bus 仍待验收。 |
| W5 外部与跨平台验收 | 由配置所有者在批准环境核验真实 profile/密钥环，并显式选择 endpoint 做连接/模型目录检查；在 Ubuntu Python 3.14 验收 TTY、D-Bus Secret Service 和 CI。 | W4；需用户提供可用 Provider、批准的合成测试输入/预算与 Linux 环境。 | 当前 `部分实现` / `未验证`；须记录日期、endpoint 类型、模型、请求类别及脱敏结果，禁止记录 Key 或不必要正文。 | 不满足条件时保持未验证、不调用真实服务；失败只影响本次探测，不自动改写 profile 或扩大数据授权。 |

2026-11-24 最新复验补充：完整非 E2E 回归为 1165 项运行、9 项跳过、0 失败（127.743 秒）；当前 API/CLI/TUI 定向回归为 302 项、4 项跳过。详细命令与 Windows 保存 profile、loopback TTY 结果见[当前工作树复验](development.md#2026-11-24-windows-api-w0w4-当前工作树复验)。

### 2026-11-24 Windows 默认键盘 TUI 统一 API 入口复验

- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-temporary-probe`：从默认键盘 TUI 主菜单进入 `/api`，配置一个 synthetic API、选择六项职责、确认授权，显式发送一次 loopback Chat，拒绝保存后继续到工作流菜单并正常退出两层菜单。
- Harness 断言请求仅一条固定 Chat payload、profile/capability registry 未持久化。完整翻译到审核发布/EPUB 仍由 line-mode TTY 闭环覆盖；此项只补足统一默认键盘入口的 API 配置和临时会话交互。
- `.venv\Scripts\python.exe -m py_compile tests\run_windows_api_pool_tui_smoke.py`、`git diff --check` 通过；没有访问用户 profile/Credential Manager、公网或真实 Provider。该复验不改变 W5 的未验证状态。

### 2026-11-24 Windows 默认键盘 TUI API 首次保存

- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-save-profile`：从统一 CLI 默认键盘菜单进入 `/api`，配置单 API 和六项职责，确认 grants、保留 unknown 来源、跳过 embedding 与 endpoint 探测，保存 schema v6 profile 并继续到工作流菜单后退出。
- Harness 用临时 `LOCALAPPDATA` 和 synthetic Key；重载 profile 检查 endpoint/model/protocol、职责、grants 与 Credential Manager 凭据，确认 profile 无 Key 明文、能力登记未被创建，并清理随机凭据和临时文件。
- 只证明 Windows 本地配置/保存/回读路径；未访问 endpoint、真实 Provider 或用户 profile，不提升 W5 状态。

### 2026-11-24 模型 ID 校验一致性增量

- `已实现` W2/W3 的模型 ID 校验边界已在生成/embedding 向导、profile、直接环境运行时路由、loopback 探测和能力登记之间统一：长度 1–256、无首尾空格、拒绝 ASCII 控制字符和 `DEL`。
- `已验证` 294 项 API/CLI/embedding 定向回归和 1158 项整仓非 E2E 回归均无失败（分别跳过 3 项和 9 项）；非法值在凭据读取和网络请求前被拒绝。
- `已验证` 本轮 Windows TTY `--new-profile` 与 `--loopback-probe` 均通过；前者覆盖首次双 API 配置/职责分配/grants/隐藏 Key/临时保存，后者覆盖本机 loopback 模型目录/模型选择/显式 Chat 请求。临时 profile、内存凭据和 loopback mock 均不触碰真实用户配置或 Provider。
- 该增量不改变 W5 状态：仍没有读取用户 profile/Key 或访问真实 Provider，下一步仍是配置所有者批准后的 Windows 真实 endpoint 合成探测。

### 2026-11-24 Windows TTY 生命周期续验

- `已验证` Windows TTY `--endpoint-edit`：修改合成 `main` endpoint，确认新接收端数据授权并输入新的隐藏 Key，保存后回到 API 管理菜单。
- `已验证` Windows TTY `--remove-api`：移除 `main`，将六项职责逐一重绑到 `secondary`，确认新增 grant 后保存；harness 校验凭据清理和剩余配置。
- `已验证` Windows TTY `--clear-all`：通过滚动键盘菜单选择全池清理并输入 `CLEAR`；仅清理 harness 临时 profile 与内存 vault，独立模型能力登记保持不变。
- 三个场景均由 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py` 对应场景参数驱动，使用隔离临时目录和进程内凭据后端，没有访问公网、用户 profile、Credential Manager 或真实 Provider。
- 本轮不提升 W5：真实 endpoint/Provider、Ubuntu TTY、Linux Secret Service 与 dirty-worktree hosted CI 尚未验证。

### 2026-11-24 W4 loopback TTY 验收增量

- `已验证` 新增 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe`：真实 Windows API TUI 在临时 profile/内存 vault 上查询本地 mock `/models`、按键选择 `synthetic-selected-model` 并确认保存，再显式确认单次固定 Chat 请求。Mock 仅绑定 `127.0.0.1`；harness 断言准确的一次 GET/POST、Authorization Key、选定模型/prompt/max_tokens 和 profile/vault 状态。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool -q`：105 项通过；harness `py_compile` 通过。现有 W4 失败/离线回退契约测试仍验证 HTTP 错误/取消时可手动输入且不误发请求。
- `已验证` 本增量后整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1147 项运行、9 项跳过、0 失败（126.255 秒）。
- 此记录不提升 W5 状态：没有真实 endpoint、真实 Provider、用户 profile/Credential Manager、Ubuntu TTY 或 Linux D-Bus 验收。

### 2026-11-24 Windows API 角色候选约束

- `已修复` 初始配置、添加 API、职责重分配和删除 API 重绑复用角色约束过滤器，防止终审与初译/校对使用相同 endpoint-model identity，防止备用路由复用主职责 API，并在删除路径中过滤会与保留终审冲突的主职责替代项。保存前的 profile 校验继续作为最终保护。
- `已验证` API 池专项 89 项通过；API/CLI/TUI 定向组合 288 项运行、4 项跳过、0 失败；整仓非 E2E 1152 项运行、9 项跳过、0 失败。相关源码/测试编译、向导帮助和 `git diff --check` 通过。具体命令与结果见[开发记录](development.md#2026-11-24-windows-api-角色候选约束)。
- 新增筛选均为本地配置行为，不发起 Provider 请求。W5 真实 profile/endpoint、Ubuntu Python 3.14 TTY、Linux D-Bus Secret Service 和 hosted CI 仍待相应环境与授权；详见[统一 CLI handoff](handoffs/2026-11-22-unified-cli.md#2026-11-24-当前断点windows-api-角色候选约束)。

### 本次断点验证

- `已修复` 统一 CLI `/api-capabilities` 将显式 line-mode 传递到隔离子进程；配置向导现在接受 `--manage-capabilities --line-mode`，防止显式编号模式在 TTY 子进程中退回键盘 selector。
- `已验证` API/CLI/TUI 定向组合 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_knowledge_ai_review -q`：283 项运行、4 项跳过、0 失败。Windows Credential Manager synthetic round-trip 两项单独运行通过。
- `已验证` Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py` 七个配置生命周期/能力登记场景：`--new-profile`、`--capabilities`、`--capabilities-line-mode`、`--migrate-v5`、`--endpoint-edit`、`--remove-api`、`--clear-all`；另有 `--loopback-probe` 实走模型目录与 Chat 的第八个场景。能力登记分别从统一 CLI dispatch 进入键盘 TUI 和编号子模式，profile 字节不变；其余场景用临时 profile/内存 vault 检查迁移、授权、路由和凭据清理边界。
- `已验证` 整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1147 项运行、9 项跳过、0 失败（123.150 秒）。本轮 `.venv\Scripts\python.exe tests\run_tests.py` 的本地 mock E2E 7 项通过（508.836 秒，退出码 0），但在 line-mode 透传修复前执行；新增路径由定向单测和 Windows TTY smoke 验证。
- `已验证` 相关 Python `py_compile`、API 向导 `--help` 与 `git diff --check` 通过。
- `未验证` 没有读取用户 profile/Key、枚举现存 Credential Manager 条目、访问公网或真实 endpoint；Linux Secret Service、Ubuntu TTY、hosted CI 与真实 Provider 仍待验收。最新检查点见[统一 CLI handoff](handoffs/2026-11-22-unified-cli.md)。

## 2026-11-24 Windows API 接收端点变更与 Key 授权

`已实现` API 向导调整了生成 Key 的读取时点：先确认全部生成职责 grant 并完成可选 embedding 配置，再读取生成 API Key。拒绝数据授权时不会读取生成 Key。

`已实现` 编辑已保存 API 时，Base URL 变更代表新的数据接收端。向导依据该 API 当前职责和 fallback 计算最小数据类别，并要求重新确认；随后要求输入新 Key，或明确确认把旧 Key 用于新 Base URL。取消授权、Key 选择或最终保存不会改写 profile。Base URL 或 model ID 改变后来源声明重置为 `unknown`。此行为复用现有 profile/vault 替换路径，没有新增 schema 字段。

`已验证` Windows API 池专项 81 项通过；API/CLI 组合 236 项运行、4 项平台能力跳过、0 失败；完整单测 1128 项运行、9 项跳过、0 失败；仓库 mock E2E 7 项通过（552.916 秒，退出码 0）；Windows endpoint 编辑 TTY smoke 已通过；`py_compile` 与 `git diff --check` 通过。真实 Provider 和 Linux/Ubuntu 平台本轮未验证。详见[开发与验证](development.md#2026-11-24-windows-api-凭据读取时序与-endpoint-更新授权)及[当前续接点](handoffs/2026-11-22-unified-cli.md#2026-11-24-当前断点windows-api-凭据时序与-endpoint-授权)。

## 2026-11-23 API 向导实施状态

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加当前未提交工作树；源码/测试状态及验证不归属 HEAD 提交。profile schema 由 `api_pool_store.py` 验证为 v6。
- `已实现` 唯一可选生成协议为 `openai-compatible-chat`，从配置 schema、profile digest 和升级流程贯通至实际请求构造；v1–v5 旧 profile 显式迁移，未迁移 profile 不被静默重写。embedding 使用既有独立协议字段。
- `已实现` `/api` 复用现有向导。职责、终审、备用 API 使用公共键盘 selector；新增/编辑 API、移除/停用、职责重绑、Key 轮换、来源信息和基于职责的最小类别授权摘要由向导完成。首次添加生成 API 时来源保持 `unknown`，可在已保存 API 池管理中单独登记或清除确切模型的来源证据；不会按模型 ID 或 endpoint 推断。Windows Key 使用 Credential Manager；Linux 使用显式 Secret Service backend，profile 使用 XDG 路径；Key 不显示在 profile 摘要中，也没有明文后备。
- `已实现` 默认配置、profile 保存和本机诊断不访问网络；W4 另提供对用户配置 endpoint 显式触发的模型目录查询和合成 Chat 检查，二者不会在打开或保存配置时自动执行。当前只验证了 loopback 合约，没有访问真实 endpoint；公网 HTTP 保留逐 endpoint、仅当前运行的显式授权，并提示缺少 TLS 保护。来源声明未知时，高暴露调用继续失败关闭。
- `已修复` profile 替换/保存回滚后旧凭据删除失败时，使用不含 Key 的 cleanup 记录保存引用；下次打开向导会重试过期引用并保护活动 profile 的引用。`--clear-all` 也会消费这些记录；全量清除自身失败时通过 pending profile 与版本化备份续清。父目录不存在时保持幂等无配置状态。
- `已修复` Ctrl+C 取消 API 向导返回主菜单，输入流 EOF 单独报告未完成；统一入口不再将显式取消显示为普通子进程失败。
- `已实现` `api_pool_runtime.py` 在统一 CLI 的五个 Provider 动作取得最终外发确认后加载保存 profile，并将当前职责/fallback 路由、类别授权、embedding 与 vault Key 放入本次 Provider 子进程环境；不传递闲置 API 槽位/Key。只读预检不读取凭据；无 profile 时沿用既有环境配置；公网 HTTP 每次逐 endpoint 再确认。profile/vault 加载失败会阻止 Provider 启动并输出不含异常详情的诊断。
- `已实现` 本机只读诊断 D0/D2：统一 CLI/TUI `/api-diagnose` 读取并验证本地 profile 结构，显示脱敏职责路由、grants、来源声明和未知能力；不读取凭据、不联网、不写文件。对真实 API Key、endpoint 连通性和模型身份不作验证。
- `已实现` D1 能力登记：`/api-capabilities` 独立安全模式只解析经校验的非秘密 route 白名单；不调用 `load_profile()` 或 Credential Manager。能力注册表与 profile 分文件保存，按 `(pool provider ID, request model ID, endpoint SHA-256, protocol)` 精确匹配，可登记本地 tokenizer 路径/hash、context/output 上限及配置者声明的来源类别/引用/日期。没有登记仍为未知；声明未认证，不改变职责、数据授权或运行时路由。
- `已实现` D4 知识预算预检绑定：`/knowledge-plan` 与 `/knowledge-generate` 在发现向导 profile 时，按有效 `KNOWLEDGE_MODEL` route 精确解析 D1 registry；旧 profile 缺少该角色时沿用运行时的 `PROOFREAD_MODEL` 回退。Tokenizer/hash/context/output 自动取自匹配登记，最大输入字符、调用上限、安全余量和消息开销仍由本次操作者设置。profile 存在但登记缺失、route/model/endpoint/protocol 不匹配、tokenizer 不匹配或 limits 不完整时失败关闭，不退回手工声明；没有向导 profile 时保留 legacy 手工预检，但标记为未验证声明。
- `已实现` `/knowledge-generate` 的正式执行参数绑定预检报告中的 provider ID、endpoint SHA-256、协议和 capability digest；最终外发确认后、读取凭据前再读一次 profile/registry，发现变化即停止。执行子进程取凭据前复核 route/能力；每个 bounded 请求在写入 `sent_unknown` intent 前再次核对 profile/registry digest、实际 provider ID、endpoint、model、protocol 与 limits，错配不发请求也不留下 intent。Tokenizer 在启动和执行加载时校验，逐请求重读 registry 时不重复解析 tokenizer。绕过统一 CLI 的旧手工脚本路径仍不声称受 D1 登记保护。
- `已实现` 同一 D4 能力登记现绑定 `/knowledge-review-plan` 与 `/knowledge-review` 的 `PROOFREAD_MODEL` route；存在 profile 时由精确登记派生审核模型/tokenizer/limits，预检、执行启动及读取凭据前均复核 route 与 capability。登记缺失或变化时失败关闭；无向导 profile 的 legacy 手动预算仍标为未验证。该登记不证明真实 endpoint 或模型能力。
- `已验证` 2026-11-24 知识审核绑定回归：`.venv\Scripts\python.exe -m unittest tests.test_api_pool_diagnostics tests.test_translator_cli tests.test_knowledge_ai_review -q` 为 138 项运行、1 项跳过、0 失败；完整非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1145 项运行、9 项跳过、0 失败。mock E2E 未在此次增量后运行；没有真实 profile/Key 或 Provider 验证。详见[开发记录](development.md#2026-11-24-windows-api-能力登记绑定知识审核)及[当前断点](handoffs/2026-11-22-unified-cli.md#2026-11-24-当前断点windows-api-能力登记绑定知识审核)。
- `已实现` 诊断能力项会检查 tokenizer 文件是否仍存在、有效且哈希匹配；登记输入拒绝本地来源路径、URL 用户凭据及明显 credential/token 字段。Windows tokenizer 路径拒绝 UNC/远程盘、链接目录和非普通文件；本地 tokenizer JSON 上限 64 MiB。来源声明、tokenizer 与 limits 仍不是上游事实或模型实测。
- `已验证` D1 对应完整非 E2E 回归为 1070 项运行、9 项平台能力跳过、0 失败（119.399 秒）。D4 当前定向回归 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_diagnostics tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_unit tests.test_translator_cli -q` 为 170 项运行、1 项平台能力跳过、0 失败；完整非 E2E 为 1085 项运行、9 项平台能力跳过、0 失败（108.891 秒），loopback mock E2E 7 项通过（212.800 秒）；相关 `py_compile` 与 `git diff --check` 通过。详情见[开发记录](development.md#2026-11-23-windows-api-d4-预算预检绑定)。
- `已验证` 此前 runtime integration 定向回归 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_runtime tests.test_api_pool tests.test_translator_cli -q`：148 项运行、1 项平台能力跳过、0 失败；该阶段完整单测 1032 项运行、9 项 Windows 平台能力跳过、0 失败；loopback mock E2E 7 项通过。合成覆盖活跃/fallback 子进程环境路由、闲置槽位排除、无 profile、HTTP 拒绝、确认时点和凭据故障隔离。
- `已实现` W4 在公网 HTTP 授权被拒、模型目录请求失败或目录为空时提供显式离线手动输入；取消不改当前设置，确认新 ID 后才更新内存或保存 profile。首次配置、已保存 API 新增/编辑和 W4 选择共用 1–256 字符、无首尾空格校验，不扩大旧 profile 的 schema 约束。
- `已验证` API 向导专项回归 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool -q` 为 91 项通过；Windows API/CLI 组合回归为 199 项运行、4 项平台能力跳过、0 失败；完整单测 1117 项运行、9 项跳过、0 失败（123.921 秒）。mock E2E 为 7 项通过（212.593 秒）。详见[当前完整回归记录](development.md#2026-11-23-windows-api-配置完整本地回归复验)。
- `已验证` Windows 默认键盘 TUI PTY 从统一菜单走通 API 向导的合成配置、职责/可选 API 列表、W4 默认不联网、拒绝保存、继续到工作流菜单和会话退出；双 API 运行中实测 Down/Enter 选择第二项。未留下 profile/能力文件，未访问真实 Provider。详见[开发记录](development.md#2026-11-23-windows-默认键盘-tui-api-向导实跑)。
- `未验证` 未读取或迁移本机 profile/凭据，未访问真实 endpoint、模型目录、余额接口或真实 Provider。Linux Secret Service 的真实 D-Bus/密钥环可用性、Ubuntu Python 3.14 TUI 和当前 dirty worktree hosted CI 仍未验收。

## 2026-11-23 R6 模型来源与数据策略边界复验

- `已验证` 来源资格必须与实际 `(provider ID, request model ID)` 同时匹配；API pool/embedding 的来源元数据不得外推给同 provider 的其他模型。Legacy direct registry、embedding 配置和 API pool JSON 重复键/无效形状失败关闭；未登记的模型来源仍为 `unknown`。
- `已修复` Provider 数据类别策略键接受点号；字符串 JSON 出现重复 provider 键时拒绝，不让解析器静默采用最后一个值。Policy 键也用于 direct provider 名称，不等同于 API pool 槽位标识。未知类别即使在 loopback route 也拒绝。
- `已实现` 公网 HTTP 可按 endpoint 由用户显式授权本次运行；授权不保存到 profile，下一次需重新确认。公网 HTTP 无 TLS 机密性/完整性，可能使 API Key 与请求/响应被中间方读取或修改。该授权不是对隧道、代理或实际网络路径的验证。
- 当前回归证据与未验证范围见[开发记录](development.md#2026-11-23-r6-模型来源绑定与策略解析复验)。合成测试不证明真实来源声明、endpoint、安全传输、allowlist、模型兼容性或翻译质量。

## 2026-11-22 R6 来源分级门禁实施

- `已实现` API profile schema v5 在每个生成池槽位和可选 embedding 绑定上保存 `model_origin_class`、`model_producer`、`model_origin_evidence`、`model_origin_verified_at`。`unknown` 只能配空依据；`domestic`/`overseas` 必须配生产方、证据和严格 `YYYY-MM-DD` 日期。分类依据由配置者声明，不按别名、模型 ID 或 endpoint 推断。
- `已实现` `require_provider_data_authorized` 对 `source_text`、`translation_text`、`book_knowledge` 及组成未定义的 `evaluation_samples` 按高暴露处理，发出前解析该 Provider 的显式来源；只有 `overseas` 可通过。`domestic`、`unknown` 和来源缺失 fail closed；本地 endpoint 也不绕过来源资格。远端请求之后仍执行既有数据类别 allowlist，来源标签不代替逐 Provider 授权。Embedding 原文走同一来源门禁；embedding 仍要求类别 grant。
- `已实现` API 池 profile 与独立 embedding 配置持久记录来源；legacy direct-provider/env route 可用 `TRANSLATORAI_MODEL_ORIGINS` 按 `(provider ID, request model ID)` 显式登记相同的来源字段。两级 ID 大小写不敏感但各自唯一；缺少任一组合仍解析为 `unknown`，同一中转 provider 承载的不同模型不会共享来源声明。不按 JOJO/JYQF/Sakura 等别名、模型 ID 或 URL 推断生产方。该环境登记不修改或迁移 API profile，来源证据仍须由配置所有者提供。
- `已验证` v5 profile 激活后，embedding runtime JSON 会携带来源元数据；`embedding_provider.py` 现在接受并严格校验完整 v5 字段集，随后在原有 Provider 来源和类别授权门禁中使用。来源字段不完整或畸形配置仍失败关闭。
- `已实现` 新建 v5 向导先完成职责和备用关系校验，再只为实际使用的模型收集来源资料，API Key 读取前完成来源及数据授权。旧 profile 加载保持 v1–v4 的返回结构兼容；v1–v3 的明确职责升级直达 v5、默认来源 `unknown` 并保留非秘密备份，v4 可单独确认来源升级；旧来源未声明时运行时仍按 `unknown` 拦截高暴露请求。底层旧职责升级函数仅接受 v1–v3。
- `已验证` 2026-11-23 模型级来源登记增量最终回归：Provider、embedding、pipeline、知识抽取、metadata 和知识审核定向测试 201 项通过；完整非 E2E 为 952 项运行、6 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。相关 `compileall`、`pip check` 和 `git diff --check` 通过。覆盖 provider ID 共享时按实际 request model ID 隔离来源声明。较早 R6 增量的分项计数保留于[分阶段开发记录](development.md#2026-11-22-r6-来源分类与高暴露门禁)；当前完整证据见[2026-11-23 开发记录](development.md#2026-11-23-r6-legacy-provider-来源登记与-embedding-runtime-修复)。
- `未验证` 未读取真实 profile/Windows Credential Manager，未迁移用户本地配置，未连接 Provider，也未验证模型来源声明、endpoint/TLS、账户授权、服务兼容、tokenizer/context、费用或语义质量。迁移前须由配置所有者核对模型生产方及证据；没有证据应保留 `unknown`，不得为了放行而猜测。
- `部分实现` 此增量只落实 R6 的来源资格和高暴露请求门禁，不实现 low/complex 联合路由、模型复杂度触发、双模型职责、Decision 1、协议/推理适配或实测质量路由；这些继续按下方 R7–R11 依赖规划。v1–v4 profile 在显式迁移前可继续加载，但其高暴露调用会因无显式来源而停止。

### 当前 metadata 字段暴露盘点

`已验证` `metadata_translation.py::create_metadata_translation_plan` 当前只生成以下源字段族；`metadata_translation_generation.py` 将每个非空值连同 field/entity ID、field name 以 JSON 放入请求批次，执行器按 `source_text` 调用现有 Provider route：

| 字段族 | 当前 field ID 形式 | 当前分类 | 依据 |
| --- | --- | --- | --- |
| 作品文本字段 | `work.title`、`work.catchphrase`、`work.introduction`、`work.genre` | `high` | 源码只要求文本或 null；不是受限枚举，不能证明内容仅为短标题或非敏感词项。 |
| 作品标签 | `work.tags.NNNN` | `high` | 保留来源标签原值；schema 只要求字符串列表，没有标签词表或脱敏约束。 |
| 章节组标题 | `chapter.<group_id>.title` | `high` | 目录来源自由文本，可能携带情节信息；field ID 不构成脱敏。 |
| 话标题 | `episode.<episode_id>.title` | `high` | 目录来源自由文本，可能含剧情/成人内容线索；没有经验证的低暴露约束。 |

`已验证` 当前执行器通过 `source_text` 请求，因而上述字段继续受 R6 `overseas` 来源资格与 Provider allowlist 双门禁。当前 low-exposure field whitelist 为空；不读取或推断试点真实字段值。`未知` 若未来加入新字段，其内容/长度/敏感度未有 schema 约束前按 `high`，不得因名称像“标题”“标签”自动降级。新增 low 白名单必须绑定稳定 field ID 和可验证的值约束、脱敏规则及对应测试；任何约束失效都应回退 `high`。

### Legacy direct-provider 来源登记

`TRANSLATORAI_MODEL_ORIGINS` 是可选 JSON 对象，外层键是 `pipeline.get_primary_provider_route` 返回的 provider ID，内层键是实际请求使用的 model ID（`route.request_model`，否则为配置模型名）。两个 ID 按大小写不敏感方式匹配，各层不能有仅大小写不同的重复项。每个 provider/model 组合必须包含完整来源字段；缺少 provider 或 model 映射都保持 `unknown`。该登记不改变模型路由、endpoint 或类别 allowlist，也不写入 API pool profile。

```json
{
  "sample-provider": {
    "sample-model-id": {
      "model_origin_class": "unknown",
      "model_producer": "",
      "model_origin_evidence": "",
      "model_origin_verified_at": ""
    }
  }
}
```

将某一 model ID 的值改为 `domestic` 或 `overseas` 前，配置所有者必须提供该模型真实生产方、可审计依据和核验日期；代码不根据 provider ID、model ID 或 URL 推断。JSON 错误、重复大小写 ID、缺字段或来源证据不完整均在门禁处失败关闭。API pool 路由优先读取 profile 槽位中的来源字段，v5 embedding runtime 优先读取绑定上的来源字段；registry 为旧式 direct-provider 或未带来源字段的 embedding 环境配置提供逐模型的显式补充入口。

## 2026-11-22 独立职责路由实施

`部分实现` API 池 profile schema v4 已把原有三条生成路由拆为六个可独立分配的职责：`ANNOTATION_MODEL`、`KNOWLEDGE_MODEL`、`INITIAL_MODEL`、`PROOFREAD_MODEL`、`REFLECTION_MODEL`、`STYLE_MODEL`；可选 `FINAL_REVIEW_MODEL` 保留。翻译流水线分别使用标注、初译、校对、反思和润色路由，知识抽取脚本使用知识路由。显式 AI 返工仍使用 `PROOFREAD_MODEL`，AI 终审仍使用 `FINAL_REVIEW_MODEL`；元数据生成仍按单次命令给定的 `--model-id` 路由，没有持久 metadata role。

v4 的职责授权矩阵为：标注、知识抽取、初译需要 `source_text` 和 `book_knowledge`；校对、反思、润色、终审需要 `source_text`、`translation_text` 和 `book_knowledge`。知识候选抽取当前主请求发送原文；较宽授权同时覆盖带书籍知识的后续路径。相同端点被多项职责复用时，profile 校验按职责取并集；备用端点仍需三类全集。反思只有在 `STRICT_REFLECTION_MODE` 启用时才预检/调用。用户对 AI 履职所需数据的授权不替代运行时按实际 Provider 配置 allowlist。

v1–v3 profile 的结构和授权校验继续按原三职责解释，不会在加载时静默改变路由。Windows 向导可在操作者确认后把旧路由预填到新职责：标注/知识沿用旧校对路由，反思沿用旧初译路由；允许逐项改派。新增数据类别逐 Provider 单独确认；保存前创建不含 Key 的原 profile 备份，沿用已保存凭据引用，不要求重新输入 Key。显式 JSON/环境变量调用的兼容回退为 `ANNOTATION_MODEL -> PROOFREAD_MODEL`、`KNOWLEDGE_MODEL -> PROOFREAD_MODEL`、`REFLECTION_MODEL -> INITIAL_MODEL`。拒绝升级会继续加载旧 profile。

`已验证` 该 v4 增量起始基线为分支 `codex/translation-workflow-audit-20261117`、HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1` 加未提交工作区修改；2026-11-22 的 schema v5 来源增量及当前 schema v6 状态见本文顶部。该历史增量定向回归 `tests.test_api_pool` 31 项、`tests.test_pipeline_contracts` 150 项及 `tests.test_knowledge_extraction_unit` 41 项通过；完整回归及 mock E2E 结果见[本次开发记录](development.md#2026-11-22-api-池职责拆分-v4)。未读取本机 profile、Credential Manager 或 Key，未连接 Provider；合成测试不证明真实 endpoint、模型质量或费用。

## 2026-11-22 R18 暴露度与复杂度联合路由计划

本节依据当前代码、用户本轮确认和此前模型目录计划整理，属于后续设计，不代表角色、路由、Google Decision 1 或推理强度已经实现。当前仓库基线为 `codex/translation-workflow-audit-20261117`、HEAD `2f36fe47cbc366f97458a470499f426faf9bb3f1`；工作区另有用户文档修改，未读取私有 API profile、Key 或书籍正文。实现前仍须重新核验代码与配置。

### 用户已确认的路由原则

- 角色资格依据**模型提供方/模型来源**而非 API 中转站所在地判断。用户指定的策略标签为：国内模型=`高审查`，海外模型=`低审查`。这是项目路由策略假设，不是对拒答率、审查强弱、法规归属或内容安全的实测结论。向导应把标签作为可审阅的模型来源元数据；来源不明时标记 `unknown`，不得自动按 endpoint 域名或中转商推断。
- 任务按两个独立轴标注：内容暴露度 `low` / `high` / `unknown`，以及复杂度 `normal` / `complex`。先校验内容暴露资格，再按复杂度选模型；复杂任务不能放宽内容路由限制。
- 每个需模型处理的职责至少配置一个必需的常规模型，并可选配置一个复杂任务模型。系统仅在职责定义的复杂度触发条件成立时提升；没有复杂模型时，只在常规模型仍符合该任务的能力、协议、来源类别和推理配置时继续，否则停止并报告，不静默换到不合格模型。
- 用户已确认所选渠道可信、传输安全，作为本计划的用户提供运行前提；本轮没有独立核验具体 endpoint、隧道/TLS 或服务商处理方式。现有代码仍按实际 URL 执行 HTTP 风险门禁：字面公网 HTTP 本身不提供 TLS 机密性/完整性；如实际安全依赖受保护隧道、代理或其他网络层，阶段验收须验证对应路径，不把用户的信任判断改写为代码已证明的传输事实。
- 任何 Provider 明确内容拦截都按现有边界停止，不因国内/海外标签、主备配置或模型复杂度改走其他渠道。路由规则不得通过删改原意、隐藏敏感内容或重试来规避服务适用政策。

### 暴露度与复杂度规则

暴露度按**实际发送给模型的字段和上下文**判定，而不是只按职责名称。日译中轻小说中，正文、章节级知识、原文与译文对照、embedding 片段以及由这些内容生成的候选/摘要，默认按 `high`；只有明确限定为不含敏感正文/摘要的结构化字段或运行状态，才可标 `low`。缺乏可靠分类依据时使用 `high`，而不是把内容发送给国内模型试探后再决定。

| 路由轴 | 规则 | 失败处理 |
| --- | --- | --- |
| 模型来源 | 显式记录 `model_origin_class`=`domestic` / `overseas` / `unknown`、提供方、依据和核验日期；中转端点与模型来源分别保存。 | 高暴露任务只允许被配置为 `overseas` 的模型。`domestic` 与 `unknown` 均不合格；缺来源信息时先拒绝该绑定。 |
| 内容暴露 | 基于被发送数据类别、字段白名单及任务模板确定 `low` / `high`；书籍正文相关完整文本默认 `high`。 | 数据内容扩大或增加原文、译文、知识时重新判级并做授权预检；未分类时 fail closed 为 `high`。 |
| 任务复杂度 | `normal` 使用必需常规模型；`complex` 使用已配置且合格的可选复杂任务模型。复杂触发器由可审计规则定义，如跨话因果/人物关系、多项证据冲突、严重校对问题、审核意见不一致或超出已验证上下文预算。 | 触发条件、模型和推理等级写入不含正文的运行记录。模型自报信心不能单独放宽规则；没有合格复杂模型则按角色策略继续常规模型或停止。 |
| 数据授权 | 对最终选定的 Provider 按职责输入最小化类别，并对备用/复杂模型分别验证；向量化也视为原文数据处理。 | Provider 未获对应类别授权、服务不可用或模型拒绝时停止并给出原因；不把授权视为服务商允许处理任意内容。 |

### 职责拆分与模型配置目标

以下“常规候选/复杂候选”是基于用户渠道目录作出的待评估配置，不是质量排序。除确定性步骤外，所有内容职责须继承实际输入暴露级别。候选模型在指定协议、端点和同样本评测通过前不得被写作默认优胜者。

| 职责 | 当前实现边界 | 暴露度与能力要求 | 配置建议 |
| --- | --- | --- | --- |
| 作品/章节元数据翻译 | profile v12 已新增持久 `METADATA_TRANSLATION_MODEL` 并接入候选生成；最小 grant 为 `source_text`，已有独立审核与发布门禁。该职责不覆盖章节正文。 | 当前 M0 字段仍按 `high` 处理且 low whitelist 为空；只有经批准的精确字段、内容约束和验收规则才可重新评估。标题/Tag 只是未来可评估的窄字段候选，概要或含敏感描述的字段继续为 high；保留中日并列、来源和字段级审核。 | R8a 已在常规校对 `severe` 后增加一个可选复杂校对槽；其他职责仍没有通用常规/复杂双路由。GPT Luna 可作为常规候选，GPT Terra 或 Claude Haiku 可作为复杂候选；协议适配和字段实测前不设默认。 |
| 上下文标注（说话人、指代、叙述视角） | API 池已有独立 `ANNOTATION_MODEL`。 | 使用章节原文/批准知识时为高；要求日语语境理解、结构化输出、段落定位。 | GPT Luna 常规候选；复杂人物视角/歧义可选 GPT Terra。按来源资格筛选；国内模型只用于严格筛除敏感内容后的低暴露任务。 |
| 全书/单话知识抽取与跨批综合 | 有 `KNOWLEDGE_MODEL` 和分批候选流程；生成、综合与语义完整性不能等同于审核。 | 全书原文、证据和情节摘要为高；需长程一致、证据定位、冲突保留和结构化输出。 | GPT Luna 常规候选；复杂跨话人物/因果冲突可选 GPT Terra 或 Anthropic 适配后的 Claude Haiku 对照。 |
| 知识候选审核 | profile v11 已增加独立 `KNOWLEDGE_REVIEW_MODEL` 并接入审核调用；旧 profile 缺少绑定时回退 `PROOFREAD_MODEL`。该绑定不代表实际审核质量已验收。 | 候选、证据原文及已有知识通常为高；要求逐条证据核对，冲突/不确定时升级，不能仅凭格式正确批准。 | 独立职责避免默认由抽取者自审；GPT Luna/ GPT Terra 仍只是待评估候选。Decision 1 的封闭标签/分值可作辅助信号，不能单独批准或发布知识。 |
| 初译 | API 池已有独立 `INITIAL_MODEL`。 | 原文和批准知识为高；“信”优先、段落完整、人物声线稳定。 | GPT Luna 常规候选；高歧义/跨话依赖可选 GPT Terra。常规与复杂模型都须通过相同样本的忠实度门槛。 |
| 忠实度/语义校对 | 有 `PROOFREAD_MODEL`，执行质量检查并可能给 findings。 | 原文、译文和知识为高；重视漏译/误译召回、错误定位、严重度和证据。 | 将校对保留为独立 `PROOFREAD_MODEL`；GPT Luna 常规，复杂问题可选 GPT Terra。 |
| 定向返工 | profile v10 已增加独立 `REWORK_MODEL`；未配置的旧 profile 仍沿用 `PROOFREAD_MODEL` 兼容回退。 | 原文、译文、findings 为高；只修改命中段落且不破坏格式/未命中段落。 | 保持 `REWORK_MODEL` 常规槽；可选复杂返工槽后置。GPT Luna 常规候选，复杂因果修订可选 GPT Terra。重审必须使用独立校对路由；修订后重新执行门禁。 |
| 反思重译 | 有可选 `REFLECTION_MODEL`，其运行受当前模式开关约束。 | 原文、现有译文、问题和知识为高；针对未解决问题重译，须遵循“信”优先。 | 常规 GPT Luna；多问题/冲突可选 GPT Terra。不得将 reflection 当作无审查的最终版本。 |
| 文风润色与读者排版 | 有 `STYLE_MODEL`；语义润色与纯格式整理尚未完全分离。 | 语义润色输入若含章节译文/原文即为高；只做换行、标题、样式的确定性排版不需 AI。 | GPT Luna 常规、GPT Terra 作为复杂候选；格式操作优先由确定性代码完成，语义改动后必须复核忠实度。 |
| 阶段审核与最终审核 | 有独立终审路由与双次审核/返工/发布机制，但不是逐职责校对 Agent。 | 审核完整原文/译文时为高；需逐项依据、严重度、稳定收敛和与候选生成端点的独立性。 | 常规候选用与当前生成 route 不同的 GPT Luna/Claude；复杂争议可选 GPT Terra。Decision 1 仅辅助封闭式 checklist，不取代文本审查、返工或最终质量门禁。 |
| 检索/向量嵌入 | 有独立 Gemini/OpenAI-compatible embedding 绑定和共享适配器，代码使用 Gemini Embedding 2 标识；当前私有绑定未核验。 | 发送原文/译文片段时一律为高；embedding 不会使内容脱敏。 | 目标默认采用 Google 官方 Gemini API + Google Gen AI Python SDK，并把 `gemini-embedding-2` 作为向量职责的标准配置候选；只有用户显式配置且授权后实际调用。价格、配额、端点和已有向量兼容性需验证；失败时用可审计的词面检索/停止，不伪造向量。 |
| 封闭选项分类/评分 | `gemini_decision.py` 以 `noul` 对已审核 TM 候选做非决定性相关性/忠实度重排。 | 输入含查询、原文片段和译文片段，按高暴露门禁及最小 grant 处理；结果需结合 confidence 和阈值，不单独批准。 | 现有 D1 仅作为候选排序辅助信号。`score` rubric、知识 triage、终审辅助和复杂度路由须在标注集与数据/审计边界验证后才可扩展。 |
| 运行汇总、哈希、完整性、用量与费用 | 以确定性程序和结构化响应为主。 | 不需要传正文；按最小结构状态处理。 | 不新增生成 Agent。金额只按用户录入价格和真实 token 用量估算；无 usage/价格时报告未知。 |

**提供方来源标签的候选初始映射**：按用户提出的厂商来源规则，GPT/OpenAI、Claude/Anthropic、Gemini/Google 暂标 `overseas`；Qwen/Alibaba、GLM/Zhipu、DeepSeek 暂标 `domestic`。这是配置目录初始化建议，实施时须保存所依据的模型生产方公开资料/用户确认以及核验日期；渠道商 JOJO、JYQF 或其他中转站不改变模型生产方标签。模型身份/来源未能确认时必须为 `unknown`，不能仅凭别名或端点 URL 赋值。国内模型仅能进入 `low` 暴露任务候选，例如经过字段白名单确认的非敏感元数据翻译；当前 M0 的作品自由文本、标签、章标题和话标题均分类为 `high`，low whitelist 为空，不能据此路由给国内模型。在 R18 作品中，正文、摘要、术语解释和章节知识不因“只做分析/审核”自动降为低暴露。

### Gemini Embedding 2 与 Gemini Decision 1

截至 2026-11-22 的原方案核对时，项目已有 Gemini Embedding 2 SDK 路径但尚无 Decision 1 调用代码；该记录现在由本文顶部的 2026-11-25 实施状态更新。用户提供的 Gemini 配额仅是参考值，不代表本机项目额度；项目价格表没有两项的人民币报价。Google 官方资料将 Embedding 2 定位为多模态向量嵌入，Decision 1 / Decisions API 定位为封闭选项与 rubric 决策，而非文本生成。公开资料访问日期：2026-11-22。

- Embedding 2 目标：保留一个规范向量适配器和稳定的向量身份；用章节/知识检索、TM 查询及语义对齐候选验证检索召回和时延。高 R18 暴露文本发送前仍须通过 Provider 来源资格和 allowlist。其可能收益是语义召回，代价是额外调用、向量空间迁移和敏感片段外发；必须与词面检索在同一获准样本上比较，并在 embedding 失败、维度变化或身份不符时隔离旧向量/显式降级。
- Decision 1 目标：仅对有限选项、批量固定 rubric、候选路由或 finding 分类进行专项实验；采用结构化问题、候选集合、置信度阈值和 `uncertain` 分支。它可能减少逐 token 生成延迟与输出量，但项目请求耗时、价格、账户额度和实际审核准确率未知；Google 公告公开的是美元计价，不能直接与用户人民币渠道价比较。先在无正文结构化样本上做契约测试，再以获准高暴露样本评估误批准/误拒绝；在批准知识、终审或发布路径中不得作为唯一审核者。
- 两个 Google 能力都应通过官方 `google-genai` SDK 和独立适配器；Decision 1 不伪装成 Chat/Responses/Gemini 生成接口，embedding 不进入生成职责下拉选项。API 池可在同一 profile/向导内统一展示 Google Provider 凭据、协议和授权，但仍对 embedding 与 Decisions 分别配置能力绑定、数据类别、用量和错误状态。

### 职责复杂度与推理强度

每个适配协议/模型的 profile 使用四个**内部推理意图**：`Light`、`Medium`、`High`、`Extra High`。它们不是跨供应商等价的原生参数。任务复杂度决定内部意图，职责和暴露度决定可选模型；两个策略不互相替代。

| 任务条件 | 内部意图 | 典型适用 |
| --- | --- | --- |
| 常规、局部、结构明确 | Light | 普通标注、简单字段翻译、格式符合契约的常规文本任务 |
| 多句上下文、需要多步比较 | Medium | 初译、常规忠实度校对、章节知识抽取 |
| 高歧义、跨话证据冲突、严重 finding 或 reviewer 不一致 | High | 复杂校对、定向返工、人物/因果关系复核、知识冲突审核 |
| 全书级综合、长链因果或高影响争议，且 High 仍无法解决 | Extra High | 可选复杂模型再次处理或要求人工/显式升级；不得自动无限提升 |

适配器只在 `endpoint × protocol × model` 的官方文档或端点 contract test 明确支持时，把内部意图映射为原生推理字段和值，并记录实际出参。模型/端点不支持该级别时按能力表降到该模型明确支持的最近较低等级；没有已证实等级时省略参数、使用服务默认并显示“实际强度未知”。不支持时不因参数错误盲目重试或换协议；Extra High 不可映射时使用配置的复杂模型或停止。复杂模型选择和 reasoning 参数均需记录可解释的触发原因、配置版本、成本/用量及降级状态，不记录思维链或正文。

### 统一配置契约与实施路线

目标是在现有 API 池向导和 profile/凭据体系中增加路由能力，不新建第二份配置、密钥存储或数据授权系统。配置对象至少表达：职责 ID；常规模型引用（必需）；复杂模型引用（可选）；模型生产方与来源级别及其证据；Provider/endpoint/protocol/model ID；协议能力；允许的数据类别；默认内容暴露规则；复杂度触发器；四档内部推理意图到协议原生值的映射；回退与停止策略。信、达、雅阶段审核及最终审核应有独立职责绑定；未知来源/能力必须显式存为未知，不能通过模型名猜能力。

截至 2026-11-27，R8b 的共享 payload 判级、proofreading normal/complex 选择基础及标注/初译 TM 上下文授权修复已在工作树实现；全职责 route/preflight 矩阵仍未完成。

| 阶段 | 目标、依赖、交付物 | 验收标准 | 风险与降级 |
| --- | --- | --- | --- |
| R6 来源与风险契约 | 依赖现有数据类别/Provider allowlist；确定模型生产方来源字段、low/high/unknown 暴露定义、R18 内容任务映射、用户已确认的信任前提记录方式。交付模型来源目录和逐职责输入/暴露矩阵。 | 覆盖所有现有调用点及新增职责；每类数据有来源/暴露等级；中转端点与模型厂商分开表示；unknown 对 high 暴露失败关闭。 | 仅由文件名或模型名称推断会误路由；来源不明时禁用高暴露路由，先允许合成数据契约工作。 |
| R7 职责与双模型绑定 `部分实现` | 依赖 R6；profile v10/v11/v12 已分别拆分 `REWORK_MODEL`、`KNOWLEDGE_REVIEW_MODEL`、`METADATA_TRANSLATION_MODEL`；R8a 在 v13 为严重校对增加一个独立、可选 `COMPLEX_PROOFREAD_MODEL`；R8b v14 对齐标注/初译实际上下文 grants。metadata 最小 grant 为 `source_text`，复杂校对按职责授予完整翻译类别。其余职责的通用常规/复杂双模型槽仍待实施。旧 profile 不自动增加新职责，显式配置才升级 schema。 | 已实现职责覆盖的合成迁移保留既有路由/授权/凭据；旧绑定不静默重路由或扩权；R8a 的 overseas、route 独立性、grant 时序与 Windows keyboard TTY profile v13 已验证；R8b 的 v14 授权与 Windows keyboard TTY 保存/回读已验证；剩余调用点唯一落到职责；未配置、资格不符或授权不足时可预期拒绝。 | 槽位膨胀、重复调用与费用增加；先只为已有严重校对触发点增加可选槽，其他职责不默认复杂升级。 |
| R8 风险门禁与复杂度路由 `部分实现` | 依赖 R6–R7。`R8a 已实现`：profile v13 可 opt-in `COMPLEX_PROOFREAD_MODEL`；候选须与 proofread/final-review endpoint/model 独立、来源显式为 overseas，并逐 Provider 确认类别 grant；运行时只在 proofread `severe` 后调用一次且不 fallback。`R8b 部分实现`：共享 exposure classifier 与来源 gate 已接入类别授权；proofreading normal/complex 选择显式化并写入无正文 trace；标注/初译静态上下文授权现已对齐，v14 最低 grants 包括三类内容。其他职责的复杂 route 和统一 preflight 尚未接入。`R8c 计划`：按 endpoint/protocol/model 实现四档 reasoning intent 映射。 | 已通过 source-origin × exposure policy matrix 的合成契约测试、复杂度选择测试；high/unknown 只接受 overseas，当前 low whitelist 为空；另有旧 profile 不静默扩权、缺授权先于 Key 读取拒绝、v14 向导授权、校对 severe 升级及 Windows TTY 覆盖。R8b 完成仍须为各职责实际 route/preflight 覆盖类别、资格、复杂触发、授权和内容拦截不回退。R8c：已知能力按协议契约映射，未知能力省略参数且显式显示未知。 | 风险分类错误会外发不合适内容；正文默认 high，分类不确定时失败关闭，不先发送给低资格模型做分类。v1–v13 默认不增加标注/初译 `translation_text` grant 或新职责；继续逐职责 opt-in。若配置变更涉及 profile 回退，应由配置所有者核验兼容性；不自动 v14→v13 降级。 |
| R9 Google 原生能力 `部分实现` | 依赖 R6–R8 的 Provider 来源/授权和 Google SDK；Gemini Embedding 2 adapter 按批发送独立 `Content` 项并隔离向量身份，Gemini Decision 1 以可选 profile v8 Decisions binding 接入已审核 TM 的非决定性排序；unknown 数据层级阻止 live 请求。 | `已验证` Windows 本地合成契约覆盖 SDK 请求/响应/错误、授权和来源门禁、数据层级拒绝、置信度回退及旧向量身份隔离。Decision 1 不能写自由文本或批准知识。真实端点须先用获准样本单独验收；embedding identity 变化时先生成并审阅候选。 | 配额/价格/服务权限/端点政策和质量效果未知；未配置或不可用时保留 cosine 顺序，不阻塞翻译。实际批量规模和服务端限额需真实端点验证；旧向量不自动迁移。 |
| R10 协议与推理策略 | 依赖现有 P1–P3 的模型目录和适配器计划；维护 Chat、Responses、Anthropic Messages、Gemini 原生 API 的能力矩阵及四档内部推理意图映射。 | 每个 endpoint/protocol/model/task 通过请求响应合约；未知能力不注入参数；各推理级别映射、降级和错误状态均可复现；现有 Chat 路由作为兼容基线。 | 供应商参数语义不同；不得跨厂商等价映射，适配器缺失时保持既有 Chat/GenerateContent 路由。 |
| R11 评测与分批启用 | 依赖 R7–R10、用户已确认的 AI 职责数据原则和获准测试端点；对职责、暴露度、复杂度、协议和模型做相同样本对照。 | 预先记录忠实度/完整度、术语一致、审核误批准/误拒绝、拒绝/拦截、延迟、token/成本指标；保存所有失败样本摘要和配置身份；仅将通过职责门槛的常规模型作为默认，复杂模型按可测增益启用。 | 公开基准和模型自评不足以证明小说翻译质量；无真实端点时只关闭合成子项，不宣称上线或审查风险已解决。 |

R6–R11 是路线图阶段 0–3 的模型/API 细化工作包，依赖关系与 P0–P5 通用目录/协议计划并行衔接；本节不改变主路线图阶段状态，也不把建议模型写为当前默认。

## 2026-11-20 API 池配置

`部分实现` `scripts/configure_api_pool.py` 在运行现有 Kakuyomu 编排器前交互登记多个 OpenAI-compatible 生成端点、模型 ID 和 Key，为初译、校对/知识抽取、润色分配端点，并可选择一个独立备用端点。可选配置 `FINAL_REVIEW_MODEL`，要求其规范化端点与实际模型 ID 均不同于初译和校对/返工路由；`scripts/review_translation_candidate.py` 可显式执行绑定策略的双次评估，`scripts/run_ai_translation_workflow.py` 可显式执行有限的 finding 定向返工、复审及通过后发布。返工复用 `PROOFREAD_MODEL`，授权 `source_text` 与 `translation_text`；终审模型需获准接收三类翻译数据。该路径只经合成测试，不证明模型质量、语义独立或实际修订效果。现可另行选择 Gemini 或 OpenAI-compatible embedding endpoint/model/Key，并在读取 Key 前单独确认该 Provider 接收 `source_text`。各职责说明能力需求，不声称模型性能已验证。缺少端点、模型、Key 或所需授权时无法执行相关远端调用。

使用 `python scripts/configure_api_pool.py -- <run_kakuyomu_workflow.py 的参数>`；知识候选抽取可使用 `python scripts/configure_api_pool.py --knowledge -- <auto_extract_knowledge.py 的参数>`。其余参数及计划/知识/发布门禁仍由既有入口处理。无参数可配置并选择保存，但不会启动翻译。

本段是职责拆分前的 2026-11-20 路由快照；记录时 profile schema 为 v12，此后曾升至 v13，当前已升至 v14。当前角色、协议字段及来源字段见本页顶部。该快照中的 `INITIAL_MODEL`/`PROOFREAD_MODEL`/`STYLE_MODEL` 默认映射、终审数据授权和用户界面描述只用于解释迁移来源，不作为当前职责状态。

本段记录的是 R7c 之前的历史缺口：当时 metadata 翻译没有独立 Provider role 或 `INITIAL_MODEL` 自动映射。当前状态已由本页顶部 v13/R8a 记录 supersede：在线候选生成需使用已保存的 `METADATA_TRANSLATION_MODEL`，并核验 route/capability、allowlist、来源、tokenizer 与预算；不可将章节初译配置默认解释为 metadata role。`scripts/import_metadata_translation_candidate.py` 仍只导入已准备好的完整双语候选；其 `provider_export` provenance 是输入方声明，不触发或认证 Provider 请求。

`部分实现` 用户选择保存时，生成池和可选 embedding 配置写入当前用户 `%LOCALAPPDATA%\TranslatorAI\api-pool.json`；Key 保存在当前用户 Windows Credential Manager 中，profile 只存凭据引用及授权。凭据绑定整份配置摘要，配置变更导致绑定不符时拒绝加载；运行期间 Key 进入当前进程环境，可能被子进程继承。配置保存失败时只回收本次已成功写入的新凭据引用，不触碰旧配置/凭据；若清理本身失败，会报告需检查 `TranslatorAI/API` 或 `TranslatorAI/Embedding` 项。schema v1–v4 可加载；确认迁移的 v1 仍可迁到 v2，确认职责拆分的 v1–v3 可迁到 v4。新配置使用旧职责映射时保存为 v2/v3，完整独立职责配置保存为 v4；embedding 字段保持兼容。角色升级备份保留原凭据引用，不在升级时删除凭据。存储依赖 Windows 用户账户及凭据服务，换账户或设备需重新配置；同一账户内运行的程序仍可能访问其凭据。真实端点诊断和真实服务验收仍为计划。不要把真实 Key 放入命令行或聊天。

配置时逐端点明示并确认本次职责所需 `source_text`、`translation_text` 和 `book_knowledge` 类别；备用端点同样须授权。备用仅对连接错误、408/429 和 5xx 尝试一次；内容拦截和认证错误不触发，可能重复计费。当前备用仅覆盖 `UnifiedAgent` 翻译调用，不覆盖独立知识抽取脚本；后者沿用校对模型的主端点。Key、端点、模型兼容性和真实质量未作线上验证。

- API 池增量（R4 前快照）本地验证：`tests.test_api_pool` 11 项通过；`tests.test_api_pool tests.test_pipeline_contracts tests.test_kakuyomu_workflow -q` 164 项通过；当时全量非 E2E 677 项运行、673 项通过、4 项跳过；loopback mock E2E 7 项通过。覆盖生成请求模型 ID、启动预检、未使用端点不取 Key、凭据写入/配置替换失败回滚、主备授权及内容拦截不回退。当前 schema v2、embedding 与迁移验证见[最新开发记录](development.md#2026-11-20-api-池-v2-与可配置-embedding)。测试不访问真实 Provider，不验证渠道兼容、账单或语义质量。

## 2026-11-21 模型目录、多协议与推理强度规划

本节是基于当前仓库基线和供应商公开资料形成的后续计划，不表示模型目录、协议适配或推理强度选择已经实现。调查基线为分支 `codex/translation-workflow-audit-20261117`、HEAD `006b1c5cf4b32b49a4b74cbf1e096be60b95e39c`。本轮只读检查 `.venv` 的 Python 3.14.7 和模块可发现性；未运行测试、读取私有 API profile/Key 或书籍正文，也未连接任何 Provider。

### 当前能力与限制

- `部分实现` `scripts/configure_api_pool.py` 是现有 API 配置入口，可登记多个 OpenAI-compatible 生成端点、手工输入模型 ID、分配当前生成职责、选择备用端点，并可单独配置 Gemini 或 OpenAI-compatible embedding。API Key 通过隐藏输入；保存能力和平台限制见上方 API 池状态。保存配置不等于端点、模型或服务已经验证。
- `部分实现` 截至本节调查基线 `006b1c5c`，`api_pool_store.py` 保存 API 池 schema v2/v3；当时的 profile 没有通用生成协议字段。当前职责、v5 来源字段和 v6 唯一生成协议字段已在本页顶部记录；动态目录、其他生成协议及 reasoning policy 仍未实现。embedding 绑定已有独立协议字段。
- `部分实现` `pipeline.py::UnifiedAgent` 的主生成请求使用 OpenAI SDK Chat Completions；Gemini 生成使用单独 Google SDK 路径。`UnifiedAgent.call(enable_thinking=...)` 目前没有把该参数传到模型请求；源码中没有通用的 Responses、Anthropic Messages 或按模型/协议配置 reasoning effort 的适配层。
- `已验证` 当前项目 `.venv` 为 Python 3.14.7；可发现 `openai`、`google`，未发现 `anthropic`、`prompt_toolkit`、Textual、Rich 或 Questionary。`requirements.txt` 含 `aiohttp`、`google-genai`、`numpy`、`openai`、`tokenizers`，不含 Anthropic SDK。CI 在 Ubuntu/Windows Python 3.14 安装 requirements 并运行本地/loopback 测试；不验证真实 Provider。
- 2026-11-21 历史快照：当时统一常驻 CLI/TUI 尚未实现；当前入口和跨平台验收状态见[统一 CLI/TUI 计划](unified-interactive-cli-plan.md#2026-11-23-clitui-与-api-向导实施状态)。本计划中的模型目录仍应接入现有配置向导，再由统一入口复用；不得并行创建第二套 Provider 配置、凭据存储或授权逻辑。
- `未知` 本机当前 API profile、Key、渠道实际模型列表、端点协议兼容、账号可见模型、推理等级、服务政策、配额、费用、真实内容拦截和翻译效果。本轮未检查私有配置或发起请求。

### 官方目录和模型 ID 来源

公开厂商目录、实际推理端点返回值和本项目验证结果是不同证据，不得混为一谈。模型记录至少保留 `source_kind`、来源地址、获取时间、厂商/端点身份、地区或 workspace、API model ID、可用协议、能力和字段可信状态。缺少公开证据的字段记为未知，不从模型名称、别名或同厂商其他模型推断。

| 厂商/来源 | 可用发现方式 | 可确认的边界 |
| --- | --- | --- |
| OpenAI / GPT | 官方 Models API 可列出当前凭据可访问的模型 ID；能力、生命周期和 reasoning 参数仍需关联相应官方模型/API 文档。 | 列表不等于每个端点/组织都能调用，也不代表模型所有能力均可由列表响应确认。 |
| Anthropic / Claude | 官方 Models API 提供模型列表；模型能力和 thinking/effort 规则需按当前 Messages API 文档与具体型号登记。 | 官方 Key 与自定义中转端点的目录可见性是两件事。 |
| Google / Gemini | 官方 `ListModels` 可提供模型及支持的方法等信息；保留模型目录中提供的具体字段和时间戳。 | 不能假定所有列出模型都支持同一种生成接口、Thinking 配置或当前账户配额。 |
| DeepSeek | 官方 `GET /models` 可列出模型 ID，并提供模型级能力元数据，包括支持的 effort 和按 API 协议声明的能力。 | 公开元数据仍需与用户所配中转端点的实际路由、型号名称和行为区分。 |
| 阿里云百炼 Model Studio / Qwen 及托管模型 | 官方模型列表 API 需要对应区域、workspace 与 Key，提供模型 ID、作者、推理服务商、能力/特性、上下文和价格等字段，并支持分页。 | “模型作者”与“推理服务商”不同；百炼可见项不等于直连原厂目录或其他渠道可用。 |
| 智谱 / GLM 直连 | 本次未确认智谱官方动态 Model List API。首版使用有来源日期的官方静态模型资料；若用户配置端点提供模型列表，则单独标为“端点返回”。 | 阿里云列表中的 `zhipu-ai` 是百炼目录记录，不能据此宣称直连智谱账户已有相同目录/API。 |
| 用户配置的中转/自定义端点 | 只有用户明确触发时，才可向配置的 endpoint 查询其本身支持的模型列表；按实际响应记录端点来源。 | 中转站可能暴露别名、虚拟 ID、过滤列表或不同能力；不得自动将其映射成官方模型 ID，也不得把中转 Key 发送至厂商文档或其他域名。 |
| 无动态目录的模型 | 以随软件发布的、带官方来源与核对日期的静态目录作为候选；允许用户手动输入 ID 并标记为未经目录/端点验证。 | 静态目录有版本滞后；不伪装成实时或账户级可用性。 |

官方资料访问日期：2026-11-21。

| 官方来源 | 在本计划中的用途 |
| --- | --- |
| [OpenAI Models API](https://platform.openai.com/docs/api-reference/models/list)、[Responses API](https://platform.openai.com/docs/api-reference/responses) 与[推理指南](https://developers.openai.com/api/docs/guides/reasoning) | 模型发现、Responses 请求边界及模型相关 reasoning 参数。 |
| [Anthropic Models API](https://platform.claude.com/docs/en/api/models/list)、[Messages API](https://platform.claude.com/docs/en/api/messages/create) 与[Adaptive Thinking](https://platform.claude.com/docs/en/build-with-claude/adaptive-thinking) | 模型发现、Messages 数据结构及模型相关 thinking/effort 能力。 |
| [Gemini ListModels](https://ai.google.dev/api/models)、[Interactions API](https://ai.google.dev/gemini-api/docs/interactions) 与[Thinking](https://ai.google.dev/gemini-api/docs/thinking) | Gemini 模型发现、原生交互协议与模型/请求相关 thinking 设置。 |
| [DeepSeek Lists Models](https://api-docs.deepseek.com/api/list-models/)、[Responses API](https://api-docs.deepseek.com/api/create-response/) 与[API 入门](https://api-docs.deepseek.com/) | 模型能力目录、Responses/兼容 API 的具体支持边界及调用 ID。 |
| [阿里云百炼模型列表 API](https://help.aliyun.com/en/model-studio/list-models) | 区域/workspace 级模型发现、分页、能力与作者/推理服务商字段。 |
| [智谱官方文档入口](https://docs.bigmodel.cn/) | GLM 静态官方资料的候选入口；本次未确认直连动态模型列表 API 或完整协议能力矩阵。实施时须精确记录实际引用的模型/API 文档页。 |

以上官方资料描述的是厂商公开接口，不代表用户的 JOJO Code、JYQF AI 或其他中转端点支持相同路径、模型 ID、字段、参数或能力。未找到或不可访问的目录接口应进入“静态官方资料/手动 ID/endpoint 返回”的有来源替代路径，不通过网页抓取伪装成稳定 API。

### 协议与能力边界

- `Chat` 在本方案中明确指 OpenAI Chat Completions 风格 API，不泛指对话任务；它是 API 池的向后兼容默认协议。API 池现已支持四种文本生成协议，具体端点和模型是否兼容仍须逐 endpoint 验证。
- `Responses` 是独立 API 协议，不视为 Chat Completions 的路径别名。当前适配器只覆盖文本请求/响应与结构化 JSON；工具调用和事件流语义尚未接入，不能将其视为已支持。
- `anthropic` 指 Anthropic Messages API。它与 OpenAI Chat/Responses 的 system、消息内容块、工具和 thinking 结构不同，使用独立协议适配器；当前只覆盖文本请求/响应与结构化 JSON，不支持工具调用或其它未实现内容块。
- `Gemini Interactions` 使用 Google 原生 API 的独立适配器，不把 Interactions 冒充 OpenAI Responses。当前 API reference 列出稳定版 `/v1/interactions`，Models API 仍使用 `/v1beta/models`；用户明确填写 beta generation Base URL 时保留 beta 路径。旧 `generateContent` 不是 Interactions 的别名，也不会由该适配器静默切换。
- 其他供应商可能提供 OpenAI-compatible 或 Anthropic-compatible 接口，但兼容范围以该供应商对具体型号和功能的官方文档、端点响应及合成 contract test 为准。能力按 `endpoint × protocol × model` 建立，而不是简单按厂商设置。
- 当前实现保留现有 `openai` SDK 的 Chat Completions 路径；Responses、Anthropic Messages 与 Gemini Interactions 由独立 REST adapter 映射为流水线文本响应，避免依赖 SDK 表面兼容来推断协议兼容。`google-genai` 仍服务于独立的 Gemini embedding/既有路径，不代表 API 池的 Interactions adapter；各端点与模型的真实兼容仍需单独验收。未来扩展工具、多模态或事件流时，必须按协议增加结构化适配和契约测试，不得为了“统一 SDK”丢弃协议独有能力。

### 推理强度能力发现与自动选择

推理能力记录粒度为 `endpoint × protocol × model`，至少包含 `supports_reasoning`、原厂接受值与顺序、Provider 默认值、实际 API 字段、来源/核对日期及验证级别。`unknown` 与“不支持”必须区分。Provider 原生 `auto` 只有在对应模型与协议的公开资料或端点验证支持时才能使用。

内部推理意图采用 `Light`、`Medium`、`High`、`Extra High`，映射与降级规则见[联合路由计划](#2026-11-22-r18-暴露度与复杂度联合路由计划)。此前的 `light` / `balanced` / `deep` 仅是 2026-11-21 草案，不作为最终四档契约。职责 profile 的推理强度与双模型路由仍未实现；实施时须覆盖现有独立职责和新增职责，不同模型/协议的原生参数不可假定等价。

- 模型支持列表已确认时，选择最接近职责意图且该协议明确接受的等级；记录最终发出的原厂参数和值。
- 支持 Native `auto` 且职责策略选择自动时，使用已证实的 Provider `auto`；不可把某 Provider 的 `auto` 语义搬到另一家。
- 能力未知、不支持或中转端点无法确认时，不注入推理参数，采用 Provider 默认值；诊断状态明确为“使用服务端默认/实际等级未知”。
- 若 Provider 返回参数/schema 错误，不用盲目重试或跨协议降级掩盖不兼容；保留失败类型，提示用户核对模型、端点和目录数据。
- 首版按职责确定性映射，不尝试让模型自行估算“该想多深”，也不因内容敏感或被拦截而自动更换 Provider。后续只能基于获准样本和显式预算评估策略调整。

### 向导、缓存与配置迁移

1. 在现有 `configure_api_pool.py` 中为每个 Provider 记录协议/适配器和目录来源；生成池、embedding、职责、备用、数据授权继续统一存储。菜单先展示 endpoint、协议和模型来源，再让用户按职责选择合法模型。
2. 动态目录只在用户主动刷新时请求；不在应用启动或保存 profile 时静默联网。端点目录使用配置给定 endpoint 和其凭据；官方文档来源通过随版本发布的静态元数据，不把用户 API Key 转发给官网。
3. 动态目录缓存单独保存在 `%LOCALAPPDATA%\TranslatorAI\model-catalog-cache.json`，不写入 API profile digest；默认缓存有效期 24 小时。过期或离线时显示最后成功更新时间并允许查看/手动输入。刷新结果缺少旧 ID 时标记“未在最新列表发现”，不自动删除、替换或重路由既有配置。
4. 目录响应严格做 schema/大小/分页/重复 ID 校验；保留 `official_catalog`、`configured_endpoint`、`curated_static`、`manual_unverified` 来源标签。调用前可做明确触发的无书籍内容验证，目录可见不能替代生成请求测试。
5. 当前 profile schema v6 在每个 API entry 保存生成协议，支持 `openai-compatible-chat`、`openai-responses`、`anthropic-messages` 和 `google-interactions`。模型目录来源、所选 ID 引用或 reasoning policy 不属于当前 profile 字段；后续实现这些能力须另行扩展 schema 和迁移。迁移 v1–v5 时显式映射到 Chat，并保留现有 endpoint、model ID、职责、授权、回退、embedding、终审和凭据引用；迁移先写非秘密备份及临时 profile，通过结构/摘要检查后原子替换，失败时保留旧 profile 与凭据。
6. Windows 使用现有 Credential Manager；Linux 使用 `keyring` 的显式 Secret Service backend，仅在当前用户 D-Bus 会话和密钥环可用时持久化。缺少依赖、服务不可用或密钥环拒绝解锁时失败关闭，不选择文件后端。不得将 Key 写入模型缓存、profile 明文、请求日志、异常或 shell 命令。

### 分阶段实施与验收

| 阶段 | 目标、依赖与交付物 | 验收条件 | 主要风险与回退 |
| --- | --- | --- | --- |
| P0 协议/目录契约 | 依赖：本计划。交付职责到协议/输入类别/推理意图矩阵、目录来源清单及能力字段规范；逐一核对官方接口与当前用户配置入口。 | 当前调用都映射到旧协议/角色；未知能力可保持 unknown；GLM 直连目录无动态 API 证据时采用官方静态目录和手动 ID，不伪称实时发现。 | 官方文档变化；按 source URL、访问日期和修订记录更新，不把静态信息作为在线可用性。 |
| P1 目录适配与缓存 | 依赖：P0。交付 OpenAI、Anthropic、Gemini、DeepSeek、百炼动态目录适配；GLM 静态资料与用户 endpoint-list/manual fallback；带分页/时间/来源的缓存。 | 合成测试覆盖成功、分页、缺项、重复/非法 ID、网络中断、401/403、429、字段未知、缓存过期和 last-good 保留；密钥只发给用户指定 endpoint。 | 不同 API/渠道目录字段不同；适配器各自解析成共同元数据，保留原始来源摘要，失败时保留旧目录并明确过期。 |
| P2 API 池文本协议适配 `已实现` | `已实现` Chat Completions、Responses、Anthropic Messages 与 Google Interactions 文本 request/response adapter；profile v6 保存协议，v1–v5 显式迁移到 Chat。 | `已验证` 各协议有 loopback request/response contract tests、结构化 JSON mapping、认证/endpoint/error mapping 和 pipeline route 覆盖；请求参数、非文本 content 或未支持响应在外发前拒绝。当前工作树定向回归 292 项通过。 | 真实 endpoint 与模型兼容仍`未验证`；tools、multimodal、streaming/event 和 `generateContent` 不属于本轮 API 池 adapter。非 Chat 默认不重试；Chat 路由保持兼容。 |
| P3 推理等级策略 | 依赖：P1 元数据、P2 请求适配器。交付逐模型协议能力映射、职责 profile 和诊断结果。 | 对多个支持等级/仅默认/未知/不支持的合成模型验证实际出参；没有公开/端点证据时不发送该字段；未知时提供默认值状态。 | 供应商参数语义不同；只通过 adapter 映射，不作跨厂商数值等价假设；按获准样本校准 profile。 |
| P4 API 向导及迁移 `部分实现` | `已实现` 基础 API 配置、四种文本生成协议选择、职责、来源/授权摘要、schema v6 和 v1–v5 显式迁移；W4 对所选协议提供用户 endpoint 模型目录和一次合成文本检查。未来协议目录缓存与 reasoning policy 仍依赖 P1/P3 的单独契约。 | 基础向导的新增/编辑/移除、协议字段、来源/授权和迁移契约有合成测试；保存失败保留旧 profile 与凭据引用；敏感值不出摘要。当前 W0–W5 状态见本页顶部。 | 本地适配不等于厂商兼容或模型能力验证；保留手动 model ID 和旧 Chat migration，不迁移或读取本机 profile。 |
| P5 跨平台和受控端点验收 | 依赖：P4；真实验收另需用户可用账户、端点、预算及授权。交付 Windows/Ubuntu CI 合成回归和单独的端点验证记录。 | 平台测试覆盖 profile 路径、Linux Secret Service fail-closed 和 API 向导契约；Linux 真正保存还要求用户会话中 Secret Service/D-Bus 可用。由配置所有者显式触发的无书籍 smoke test 才能记录真实 endpoint 当时是否接受请求；真实翻译质量、政策拦截和费用各自独立验收。 | Mock 不能证明系统密钥环已解锁、中转站兼容或翻译质量；当前 W4 入口已实现，但没有真实 endpoint 验收证据。 |

这些工作是项目路线图阶段 3 的细化计划；当前统一 CLI/TUI 已复用同一 API 向导，阶段 5 的跨平台人工验收与部署仍未完成。所有阶段均不设虚构工期。高级目录、额外生成协议和 reasoning 配置仍须先完成对应 adapter/profile 契约；不另起数据或密钥体系。

## 2026-11-20 职责细分与统一嵌入规划

本节是**基于 2026-11-20 基线的后续实施计划快照**，不是当前角色状态，也不是另一份总路线图；工作包对应下方 M1–M6 和[项目路线图](roadmap.md)阶段 0–3。复核基准为分支 `codex/translation-workflow-audit-20261117` 的 HEAD `9374fa7` 及当时未提交工作树。本轮未读取私有配置、Key 或书籍正文，也未调用外部服务。职责路由现状已由本页顶部的 2026-11-22 增量更新。

本节记录的是 Provider 配置与职责拆分工作包。K4 双次终审和显式 AI 返工/复审 CLI 已在后续增量落地，当前事实以[翻译流程](translation-workflow.md#ai-终审与发布)、[项目现状](project-status.md#2026-11-20-k4-自动返工与复审)和[最新开发记录](development.md#2026-11-20-k4-ai-返工续审工作流)为准；本文的 M/R 计划不代表 K4 整体验收完成。

### 现状、证据与边界

- `部分实现` 截至 2026-11-20 基线，向导使用三个生成绑定：上下文标注、校对、知识抽取及定向返工共用 `PROOFREAD_MODEL`，初译和反思重译共用 `INITIAL_MODEL`，润色使用 `STYLE_MODEL`。2026-11-22 已增加 v4 独立职责路由，当前实现以本页顶部增量和源码为准。路由职责不表示彼此隔离的 Agent。AI reviewer/返工 CLI 不在初译中自动触发。
- `部分实现` [向导](../scripts/configure_api_pool.py)的 `activate` 用池内授权替换当前进程 `PROVIDER_DATA_POLICY`；API 池生成条目支持 Chat Completions、Responses、Anthropic Messages、Google Interactions，embedding 仍使用独立 Gemini/OpenAI-compatible 绑定。RAG 与[章节对齐](../scripts/align_chapters.py)共用 [embedding 适配器](../embedding_provider.py)，TM 新向量带有 schema、Provider、协议、模型、task type 和维度身份；OpenAI-compatible 身份还绑定 endpoint 摘要。检索及章节语义回退忽略无身份或身份不匹配的旧向量；旧 TM 尚未重嵌入。查询 embedding 失败会阻止章节处理，TM 更新失败会整体中止；旧向量造成的空结果是隔离状态，不是语义检索成功的证明。
- `已实现` [API 池存储](../api_pool_store.py)当前写入 schema v6，每个 API entry 保存生成协议；v1–v5 旧 profile 可经显式迁移并映射到 Chat。Windows Key 使用 Credential Manager，Linux Key 使用 Secret Service；profile 与凭据引用绑定摘要，直接修改保存的 JSON 会使凭据校验失败。旧环境变量、显式 JSON 和池入口仍并存，不能假定自动共享会话授权。真实用户 profile 本轮未读取或迁移。
- `已验证` 本轮只读环境检查显示 Windows、项目 `.venv` 的 Python 3.14.7，且可定位 `openai`、`google.genai`、`numpy`；这只说明模块可发现，不证明依赖完整、服务部署、网络、API Key、协议或模型可用。用户报告已通过向导配置 `jojo_code` 供测试；本轮未检查该私有配置，不推断实际值或连通性。
- `未知` 真实端点和渠道对生成/嵌入协议的兼容性、可用模型 ID、上下文和 tokenizer、调用额度、敏感文本政策、故障率、真实费用及翻译质量；实施时由开发者用合成数据和明确触发的获准样本分别核实。需求中的 `GLM-5.3-Flash`、`Qwen3.8-Flash` 暂记用户提供名称，不推定官方 ID 或适用性。

### 职责、数据与模型选择

表中“风险”是依职责可能接触内容作出的**定性判断**，不是概率、分级保证或各地区政策结论。实际拦截受 Provider、渠道、模型、地区、政策、输入和输出内容、部署方式及其变化影响。项目路由另遵循用户 2026-11-22 已确认的来源分类策略：R18 高暴露任务仅允许显式标记为海外来源的模型，低暴露任务可使用国内或海外模型；标签是配置规则而非实测拒答率。正文、知识证据或整章译文不得因为职责名称是“分析/审核”而自动降为低暴露。不得通过删改原义、伪装请求或在内容拦截后切换渠道规避限制。

| 职责与当前状态 | 主要输入与模型要求 | 内容接触和选择建议 |
| --- | --- | --- |
| 目录、路径、哈希、段落/格式检查：`部分实现` | 目录、路径、摘要及必要文本结构；确定性程序优先，无需生成模型 | 多数检查可不外发正文；若检查具体正文，仍须明确本地/远端数据边界。 |
| 上下文标注：`部分实现`，当前与校对共用模型 | 原文、已批准知识；日语理解、说话人/指代、结构化 JSON 和段落一致性 | 可能直接接触敏感原文；轻量模型仅是候选，需验证漏标和误标。 |
| 全书知识抽取与跨批综合：`部分实现` | AI 版全文分批、候选和证据；足够上下文、长程关联、来源引用与结构化输出 | 可能覆盖整书敏感情节及其概括；应验证覆盖、证据和吞吐，不因摘要任务假定低风险。 |
| 单话知识抽取：`部分实现` | 当前话及必要书籍上下文；专名、人物与事件识别、证据定位 | 接触当前话原文及相关知识；是否适合某 Provider 取决于该话内容及政策。 |
| 知识冲突检查与审核：`计划` | 候选、已有知识和来源证据；事实对照、冲突解释、置信度及审核记录 | 证据或知识可能含敏感内容；优先验证误判，未经批准候选不得进入正式检索。 |
| 初译：`部分实现` | 原文与批准知识；日译中忠实度、角色声音、段落映射和稳定生成 | 直接处理原文并生成译文；不保证任一地区模型可处理，需按“信”优先验收。 |
| 忠实度/逻辑校对：`部分实现`，独立质量审核为`计划` | 原文、译文及知识；双语对照、漏误译和因果/术语识别、可解释 JSON | 原文和译文都可能敏感；须衡量漏检、误报和内容政策，不能只看速度。 |
| 返工与反思：`部分实现`，显式 AI 返工闭环仅经合成验证 | 当前自动返工发送原文、当前译文、blocking findings 和策略定义，逐段返回修订；现有严格反思仍属于 pipeline 内另一条路径 | 返工仅发送 `source_text`、`translation_text`，不发送 book knowledge；需要目标 Provider 的两类授权。修订有效性、真实端点和模型对上下文策略的遵循仍未验收。 |
| 润色与阅读排版：`部分实现` | 译文、原文/约束及风格知识；自然中文、人物口吻、语义不漂移 | 可能重新生成敏感译文；纯格式操作优先确定性规则，语义润色需忠实度回归。 |
| 分阶段审核与最终审核：`部分实现` | 显式策略、完整 source/candidate、候选摘要；两次结构化判定、策略 code、三阶段与八项检查门禁，有限返工时另调用定向修订 | reviewer 会接触完整原文和译文；返工模型也接收原文/译文。`none`/`low` 是定性收敛代理，没有收益计算。两次评审走相同 route；不证明忠实度或独立性。 |
| TM/知识查询嵌入与章节对齐：`部分实现` | 原文片段及待对齐段落；文本向量、批处理、稳定模型身份和维度 | 嵌入输入仍是原文，可能敏感；向量化不等于脱敏，也需遵守服务政策及用户授权。 |
| 运行汇总：`部分实现` | 状态、错误类别、用量；优先使用不含正文的结构化日志 | 仅使用非正文状态时可降低披露；若加入错误片段或摘要，按实际内容重新评估。 |

向导应逐项展示职责目的、实际输入类别、模型类型/上下文/输出能力、性能与成本取舍、接收方、敏感内容接触和当前是否可配置；未知项标为未知，不以虚构数值或国别保证适用性。用户同意 AI 模型履行职责所需的数据授权，具体执行仍将所选接收方和类别清楚展示并记录，按实际调用计算所需集合；不得把这一意向当作 Provider 政策许可或其他非 AI 服务授权。旧时间点授权记录见[决策记录](decisions/README.md)。

### 统一配置与兼容方案

1. `计划` 在同一配置流程中管理 Provider、生成模型、嵌入模型、职责绑定、备用策略、凭据引用及每个接收方的数据类别；生成与嵌入可共享或分别使用端点和 Key，但不得把 embedding 模型作为生成模型。展示模型、协议、端点与实际接收方；自定义 URL 接受 HTTP(S)，并明确提示 HTTP 不加密传输风险。
2. `计划` 先定义 Gemini SDK 适配边界并验证现有模型路径，再以合成服务验证候选 OpenAI 兼容 embeddings 接口；模型 ID、批次、向量维度与返回格式以对应渠道契约和实测为准，不假定所有“兼容”接口相同。Provider 不支持目标协议时明确报错。
3. `计划` 将各已启用职责和备用调用需要的数据类别按 Provider 合并；保留已有授权并预检本次请求，不能因启用嵌入覆盖生成授权，也不能静默授予无关用途。内容拦截不触发回退；连接、超时、408/429、5xx 的有限回退与重复计费风险继续单独呈现。
4. `计划` 定义版本化配置迁移：只读验证 v1、准备非秘密备份，读取现有凭据引用并为新配置重新绑定摘要，完整写入和验证后原子切换；任一步失败保留旧配置、旧凭据和可恢复入口，不自动删除凭据或要求用户重输既有 Key。仅新添嵌入 Provider 缺少凭据时由用户在安全入口提供。测试须覆盖中断、缺失凭据、绑定不符和重启回滚。
5. `计划` 为存储的向量记录 Provider/模型、版本或渠道身份、维度及生成参数；来源、身份或参数不兼容时拒绝混用，并显式标记需要重建或安全降级。旧 TM 无向量身份时不因维度相等而默认兼容；先隔离/保留原数据，在获准原文及可用模型条件下重建、核验后切换。TM 检索、TM 写入和章节对齐的向量生成均须接入同一身份契约。
6. `计划` 验证配置只做静态诊断；真实连通性测试须由用户明确触发，先使用合成内容并显示可能产生的费用。保存后可重启加载；避免 Key/完整请求头/书籍正文写入日志、配置或错误报告。真实服务、内容审核与语义质量各自留存独立验证结果。

### 小步实施与验收

| 顺序与目标 | 任务、前置条件与交付物 | 可验证完成条件与风险 |
| --- | --- | --- |
| R1 职责和契约，对应 M1 | 盘点调用点、可用数据与职责状态；确定独立生成/嵌入绑定、授权并集、v1 兼容与向量身份契约。交付调用矩阵和版本化契约；不依赖真实服务。 | 每个现有调用可映射到职责、输入类别及协议；尚未实现的审核职责标为计划。风险是角色拆分与质量门禁混淆，以契约测试约束。 |
| R2 统一存储和迁移，对应 M2 | `部分实现`；profile 保存、Windows 凭据摘要绑定、操作者确认迁移、无 Key 备份和失败恢复已实现；自动回退入口及本机 profile 结构诊断已接入。 | 合成 v1 迁移保持职责/授权等价；模拟替换失败后旧 profile 和旧引用仍有效。尚未在本机实际 profile 上迁移；中断后可能遗留新凭据孤儿项但不影响旧 profile。 |
| R3 细分现有生成职责，对应 M3 | `部分实现`；六项职责由 schema v4 引入并保留于 v5；显式旧 profile 升级、调用点路由和向导授权确认已实现。v5 另增加模型来源字段和高暴露来源门禁，见本文 R6 记录。依赖 R1–R2 的调用矩阵；独立质量审核 Agent 仍依赖知识/质量工作包。 | 当前合成测试验证 profile 兼容、逐职责授权、来源预检及选定模型 ID 路由；真实 profile 迁移、跨平台 CI 和受控样本质量验收未完成。风险为迁移误配、跨职责误路由和费用增加；旧 profile 备份/拒绝升级用于恢复。 |
| R4 统一嵌入和向量治理，对应 M2–M3 | `部分实现`；RAG/TM/对齐共用 Gemini 与 OpenAI-compatible 适配器，校验授权、超时、批次响应和向量身份。`scripts/rebuild_tm_embeddings.py` 对来源与译文审计通过的选定章节生成 create-only 候选，重验 TM、manifest 与来源后才写入，绝不修改源 TM；通过现有逐对审核回执才能发布 reviewed snapshot，并由操作者显式切换 `TM_REVIEWED_PATH`。`scripts/collect_tm_embedding_rankings.py` 提供显式 paired-ranking CLI，支持两个已审核索引/身份、dry-run、授权后发送、checkpoint 恢复与 development 冻结；`scripts/evaluate_tm_embeddings.py` 只输出 content-free 聚合指标。 | `tests.test_tm_review` 覆盖候选向量重建、源 TM 不变、输出 create-only、向量数量/identity 错误、输入或 TM 漂移、Provider 失败；`tests.test_tm_embedding_trial` 覆盖双身份采集、恢复、授权与冻结；`tests.test_tm_embedding_evaluation` 覆盖指标与内容拒绝。Gemini 和 OpenAI-compatible adapter 均有 loopback 契约测试，但不证明真实 Provider 兼容。尚无项目人工标注数据、真实 TM 候选重建/审批/切换或真实 Provider 质量验收；collector 是显式本地工具，不是自动调度服务。 |
| R5 向导和受控验收，对应 M5–M6 | `部分实现`；CLI 可选配置 embedding endpoint/model/Key 与单独 `source_text` 授权；支持池向导运行 TM 候选重建；尚无连接诊断、用量面板或真实样本验收。 | 新旧 profile 的合成加载/迁移和 TM 候选生成通过；真实端点兼容、内容拦截、忠实度、术语、费用和失败率仍待具备服务条件后显式触发。 |

以上不规定工期。截至 2026-11-20，K4 CLI 已实现双次 AI 终审、有限定向返工、候选绑定发布门和人工预算仲裁；相关验证使用合成数据，不证明真实 Provider 可用性或翻译质量。K5 仍需完成人类/AI 版映射验收、reviewed 知识审批及受控试译。实际模型可用性与审核风险不是由本规划确认。

> 状态：`计划`。资料访问日期：2026-11-14。本文记录用户提供的渠道报价/参考配额、公开资料核实结果、建议配置和待验证事项；不代表任何端点、账户或翻译质量已验收。
> 范围：模型与 API 选型方案及后续开发计划。2026-11-14 的后续实施已将有限正数 `API_TIMEOUT` 传入 OpenAI-compatible 聊天、Gemini 生成、RAG embedding 和章节对齐 embedding；2026-11-17 新增三阶段模型环境变量覆盖。局部实现不构成通用 Provider 配置、数据授权或真实端点评估。本文所列建议仍未通过本项目样本评测。

## 证据与判断规则

- `用户输入`：用户提供的模型名称、人民币报价、配额和 DeepSeek 时段价格。保留原值；人民币报价以每百万 token（1M tokens）计，且为用户可用渠道报价。
- `公开事实`：截至资料访问日可由供应商公开资料核验的模型标识、公开用途、API 协议和配额规则。公开描述不是本项目样本上的质量证明。
- `建议`：依据当前流水线和用户报价提出的暂定配置，须经后续契约测试和翻译样本验收后才能成为默认。
- `未知/待验证`：账户配额、渠道实际路由/协议、响应 schema、服务可用性、质量、时延和实际账单，需在获批账户/端点中确认。
- 当前代码以环境变量/JSON 和 `pipeline.py` 配置为主；`TranslationPipeline` 在单一 Python 进程中顺序执行上下文标注、初译、校对、润色和按配置启用的反思。当前工作树的 API 池 profile 为 v14：生成协议字段自 v6 引入，v4 拆分的职责路由与 v5 引入的来源证据仍保留；v10 新增独立 `REWORK_MODEL`，v11 新增独立 `KNOWLEDGE_REVIEW_MODEL`，v12 新增独立 `METADATA_TRANSLATION_MODEL`，v13 新增可选 `COMPLEX_PROOFREAD_MODEL`，v14 明确标注/初译含 TM 原译上下文所需的三类最低 grant。Google Decisions/Embedding binding 在 v8 加入，Gemini Embedding 2 显式输出维度在 v9 加入。v1–v13 可读取且读取不自动迁移；缺少 `translation_text` grant 的旧 profile 不会静默扩权，相关 runtime/preflight 在取 Key 前拒绝。v1–v5 经显式迁移后映射到 Chat，v3 是旧终审角色快照。复杂校对仅在常规校对报告 severe 后最多调用一次，不能 fallback；R8b 已增加按内容类别判级、来源 gate 与显式 normal/complex 校对路由 trace，但完整跨职责矩阵尚未完成。low category whitelist 仍为空。RAG 与章节对齐共用可配置 Gemini/OpenAI-compatible embedding 适配器，并以向量身份拒绝混用未知/不同空间。K4 审核/返工 runtime 仍由显式 CLI 驱动，不是通用多 Agent 调度或翻译入口中的自动阶段。事实依据见[职责拆分验证](development.md#2026-11-22-api-池职责拆分-v4)、[R6 来源门禁验证](development.md#2026-11-23-r6-legacy-provider-来源登记与-embedding-runtime-修复)、[架构与边界](architecture.md)及[翻译流程](translation-workflow.md)。

## 试点渠道与数据边界

以下试点渠道、`.env` 和授权描述是 2026-11-17 的历史快照；用户 2026-11-20 已进一步同意 AI 模型履行职责所需的数据授权，用户也报告已配置 `jojo_code` 供测试。当前本地 Key、授权值和真实连通性本轮未读取或核验；现行确认与实施边界见[职责细分与统一嵌入规划](#2026-11-20-职责细分与统一嵌入规划)。

用户指定 JOJO Code（`https://max2.jojocode.com/v1`）的 `gpt-6-Luna` 为主、JYQF AI（`https://jyqf.me/v1`）的渠道模型 `deepseek-v4.1-flash` 为备用，两者均为中转站；试点为《祝福のネトラレラ》第 1 话，该书已由用户明确确认获得授权。代码提供显式的 `gpt-6-luna*` → `JOJO_BASE_URL`/`JOJO_API_KEY` 和精确别名 `deepseek-v4.1-flash` → `JYQF_BASE_URL`/`JYQF_API_KEY`；通用 `deepseek-flash` 仍路由到原有 DeepSeek Provider。代码模型默认保持原值；2026-11-17 增加 `INITIAL_MODEL`、`PROOFREAD_MODEL`、`STYLE_MODEL` 环境变量覆盖后，当前忽略的本机 `.env` 将试点三阶段主模型设为 `gpt-6-Luna`，JYQF 回退开关开启。此本地选择不证明端点或模型 ID 已接通。用户授权主备模型接收各自职责所需的最小数据类别；当前代码已按实际调用阶段声明并预检：标注/初译为 `source_text` + `book_knowledge`，校对/润色为三类全集，启用严格反思时初译模型也需三类全集。本机 allowlist 对 JOJO/JYQF 只列出这些类别，不含 `evaluation_samples`；Gemini、Notion 不在授权范围。只有连接错误、HTTP 408/429/5xx 会触发一次 JYQF 回退；鉴权、请求/schema 错误和内容拦截不回退，备用失败后停止，不再调用 Gemini。回退可能产生重复费用。模型调用 ID、端点、协议兼容性及真实可用性未验证。作品授权已确认，不是待办或阻塞；平台规则、Provider/Notion 数据接收边界分别处理。

| 调用范围 | 当前代码声明的类别或待核事项 | 试点约束 |
| --- | --- | --- |
| 上下文标注、初译 | `source_text`、`book_knowledge` | `PROVIDER_DATA_POLICY` 只需对具体调用模型授予这两类；共享该模型给校对/润色时还需覆盖这些阶段的类别并集。 |
| 校对、润色 | `source_text`、`translation_text`、`book_knowledge` | 输入含当前原文和译文，不得按初译的较小集合预检。 |
| 严格反思重译 | `source_text`、`translation_text`、`book_knowledge` | 仅 `STRICT_REFLECTION_MODE` 开启时发生；启动预检同步扩展初译 Provider 所需类别。 |
| 嵌入、章节对齐与知识候选抽取 | 相关路径声明 `source_text`；现有 RAG 使用 Gemini embedding，不能假设已由两个中转站提供。 | 按 2026-11-20 用户确认的 AI 职责数据授权，明确实际接收方、协议和所需类别并配置；嵌入模型兼容性尚未验证。 |
| 评测样本 | `evaluation_samples` 是独立运行时授权类别；真实评测的数据组成和调用链尚待设计。 | 评测前明确样本、接收方与用途；属于 AI 职责所需的数据按用户确认的范围配置，职责之外的用途不能自行推定。 |

端点、账户、当前凭据、模型 ID 与端点兼容性、渠道条款、协议兼容性及通用渠道路由均`未验证`；当前按模型名路由及本机阶段选择不等于已接通上述渠道。指定书籍授权已由用户明确确认，不是本方案的阻塞；当前本机未配置 JOJO/JYQF 凭据，真实调用前仍须由凭据所有者安全设置当前 Key，并核实实际接收方/处理方式，不写入聊天、文档或日志。本轮未调用 API。

## 模型目录

### 生成与决策模型

| 名称 | 用户提供价格/配额 | 可核实的公开信息 | 对本项目的适配判断 |
| --- | --- | --- | --- |
| `gpt-6-luna` | 输入/输出：0.017/0.085 元/1M tokens | OpenAI 将 Luna 描述为较高吞吐、低成本模型；公开模型/价格资料列出该模型。 | `建议` 常规文本任务的成本优先候选。未在日译中样本上比较，不能据公开定位断言译文质量。 |
| `gpt-6.1-Terra` | 输入/输出：0.17/0.85 元/1M tokens | OpenAI 将 Terra 描述为高效视觉推理、精确计算机操作及清晰自然写作模型。 | `建议` 文风整理或需较强表达能力的候选；项目当前输入主要是文本，不能据名称推断视觉能力会带来翻译收益。 |
| `gpt-6.1-sol` | 输入/输出/缓存读取/缓存写入：0.24/1.2/0.024/0.3 元/1M tokens | OpenAI 将 Sol 定位为复杂任务的高能力推理模型；公开价格包含缓存相关计费项。 | `建议` 高风险语义审校、复杂指代/因果判断候选。价格较高，须由样本质量增益证明值得使用。 |
| 渠道名 `deepseek-v4.1-flash`；官方 API 名 `deepseek-flash` | 输入/输出/缓存读取/缓存写入：0.24/0.96/0.005/0.072 元/1M tokens。用户提供工作时段 9:00–12:00、14:00–18:00 价格为 2 倍。 | DeepSeek 公开 API 文档说明使用 `deepseek-flash`；V4.1 Flash 更新仍沿用该 API 名。官方峰时为周一至周五 01:00–04:00、06:00–10:00 UTC，中国法定节假日除外；非峰时半价。 | 按用户说明将渠道别名映射至官方 API 名，但须向渠道商验证实际映射和计费。若用户时段为中国标准时间（UTC+8），其与官方 UTC 峰时对应；官方规则另排除中国法定节假日，渠道规则是否相同待确认。可作生成备选，成本估算必须区分峰/谷时段。 |
| `Gemini Decision 1` | RPM/TPM/RPD：200/50k/10k | Google 公开说明该模型经 Decisions API 执行封闭集合 yes/no、选项或评分判断，返回结果/置信度，不是自由文本生成接口。 | 适合固定标签分类、候选路由或检查项打分；不能承担自由翻译、解释或任意总结。需使用 Decisions API 专用适配。 |
| `Gemini 3.5 Flash Lite` | RPM/TPM/RPD：15/250k/500 | Google 描述其为低延迟、高吞吐、低成本的多模态模型，面向简单抽取、文档解析和轻量 Agent 任务；公开 API ID 为 `gemini-3.5-flash-lite`。 | 可评估轻量分类、摘要和结构化抽取。用户没有提供价格，故不与人民币渠道价做确定性成本排名。 |
| `Gemma 4 31B` | RPM/TPM/RPD：30/16k/14.4k | Google 公开提供 Gemma 4 31B；Gemini API 的调用标识为 `gemma-4-31b-it`。Gemma 4 也有开放权重发布，但本方案不考虑本地部署。 | 仅作为云端生成候选；所给配额不证明质量、实际计费或当前项目协议兼容性。价格未知，不纳入性价比排名。 |

### 嵌入模型

| 名称 | 用户提供配额 | 可核实的公开信息 | 对本项目的适配判断 |
| --- | --- | --- | --- |
| `Gemini Embedding 2` | RPM/TPM/RPD：100/30k/1k | Google 的 `gemini-embedding-2` 输出向量嵌入，用于语义检索、RAG 等；不是生成式翻译模型。 | 适用于 RAG/TM 向量化。现行代码已请求 `gemini-embedding-2`，真实端点、账户权限、向量维度与已有 TM 兼容仍需验证。 |

上述 Gemini 配额仅为`用户参考值`，不保证目标 Google 项目当前可用。Google 说明配额受项目、模型和使用层级影响，并应在 AI Studio 查看当前项目限制；实施前应记录控制台值和检查日期。Embedding 的向量空间变更还可能要求重嵌入，须单独设计迁移和兼容验证。

### 用户报价与公共标价边界

- 表中人民币价格只表示用户已确认的渠道报价，不是供应商官方人民币价。不得把公开美元价直接换算成渠道价，也不将缺少人民币价格的 Google 模型排序为更便宜或更贵。
- 对所给三组 OpenAI 渠道报价，若仅比较非缓存输入/输出单价，Luna 的单位价格最低；这只是单位价格事实，不是每章成本或质量性价比结论。
- DeepSeek 报价须区分峰时倍增。官方时区规则是 UTC 周一至周五时段；将用户时段解读为 UTC+8 是基于用户提供时段与官方时段相差八小时的对应推断。
- 单次任务成本取决于各阶段输入/输出 token、缓存读取/写入是否实际发生、峰谷时段、失败重试和备用调用。缓存写入不一定发生，也不能用“缓存读取单价”替代全部输入计费。
- 后续成本对比应同时报告费用和质量/人工后编辑结果；未完成同一批样本、同一提示词和相同上下文的对照前，不使用“性价比最高”作为已证实结论。

## 阶段与职责模型

下表将产品目标转成可配置职责，不表示当前代码已经拆成独立 Agent。阶段边界依据现行 `pipeline.py` 顺序及项目目标延展；保存/写知识等非生成步骤不必强行分配生成模型。

| 职责/阶段 | 工作边界 | 选择模型时的约束 |
| --- | --- | --- |
| 需求理解与任务规划 | 识别目标语言、文本类型、输出要求和数据边界，形成可执行章节任务 | 当前主要由 CLI 参数/项目约定提供；尚无独立规划 Agent。复杂决策可评估 Sol，常规整理可评估 Luna。 |
| 任务拆解与路由 | 按章节、阶段和异常类型安排任务/模型 | 工作流规则优先使用确定性代码；Decision 1 只适合固定选项判断，不代替调度状态机。 |
| 知识检索与嵌入 | 检索词条、剧情/人物背景、翻译记忆；必要时生成文本向量 | Embedding 模型与生成模型分开配置；检索命中需作为参考而非事实校验。 |
| 上下文标注 | 推断说话人、语境提示和歧义线索 | 适合轻量结构化生成；涉及人物关系/剧情冲突时需可升级至更强生成模型或人工复核。 |
| 初译 | 基于原文、已批准术语和上下文产出 1:1 段落译文 | 忠实原文优先；禁止润色阶段反向改变事实。模型结果尚无本项目对照评测。 |
| 逻辑/忠实度校对 | 对照原文审查漏译、误译、指代、因果、术语和人物声音，给出修改建议 | 高影响语义判断可升级模型；固定类别打分可单独评估 Decision 1，但不能代替文本解释和改写。 |
| 文风润色 | 在不损害“信、达”的前提下改善中文自然度和角色声音 | 可优先评估 Luna 的单位成本，Terra 作为写作向候选；须用人工评审确认不改写事实。 |
| 格式/质量门禁 | 验证段落数、schema、标点/引号、术语一致和知识状态 | 确定性规则应优先于模型；模型只辅助识别语义问题，不能放宽 Provider 内容拦截。 |
| 总结与错误分析 | 汇总章节处理结果、未决项、失败原因和费用/用量 | 简单结构化摘要可评估 Luna 或 Flash Lite；账单和错误分类以程序记录为准。 |

## 暂定阶段模型分配

此表供未来配置界面展示“暂定推荐”；首选/备用表示候选顺序，不表示已部署、已连通或实测更优。能力类型、API 协议或数据授权不满足时必须显示不兼容，不得静默切换。

| 阶段/职责 | 暂定首选 | 暂定备用 | 选择理由与限制 |
| --- | --- | --- | --- |
| 需求理解/任务规划 | `gpt-6.1-sol`（复杂/高影响任务）；`gpt-6-luna`（常规任务） | `deepseek-flash` | Sol 的公开定位偏复杂推理，Luna 渠道价更低；DeepSeek 峰谷价及实际渠道协议需计入。项目尚无此 Agent。 |
| 任务拆解/固定选项路由 | 确定性工作流规则；需模型判断时评估 `Gemini Decision 1` | `Gemini 3.5 Flash Lite`（仅可生成解释时） | Decision 专用接口适合封闭选项，不适合开放式规划；备用模型不是同协议替换，必须有适配和错误分流。 |
| 知识检索/文本嵌入 | `Gemini Embedding 2` | 暂无可确认的同类备用模型 | 当前项目已采用此嵌入路线；候选失败时应降级到词面/非向量检索或停止相应检索，而不是调用文本生成模型伪造嵌入。 |
| 上下文标注 | `gpt-6-luna` | `deepseek-flash` | 常规结构化文本任务优先评估较低渠道单价选项；DeepSeek 是备选，但无质量或兼容性实测。 |
| 初译 | `gpt-6-luna`（暂定成本基线） | `deepseek-flash` | 依用户人民币渠道报价，Luna 的输入/输出单位价格在已报价生成模型中最低。忠实度无评测结论；默认启用前须先做同样本盲评。 |
| 逻辑/忠实度校对 | `gpt-6.1-sol`（高影响段落候选）；`gpt-6-luna`（一般段落候选） | `deepseek-flash` | 以“信”优先，复杂语义候选可给 Sol 更高优先级，但较高费用必须由漏译/误译检出收益证明。不是已验证质量排序。 |
| 文风润色 | `gpt-6-luna` | `gpt-6.1-Terra` | Luna 的单位报价低；Terra 的公开描述包含清晰自然写作。两者在中文轻小说润色上的实际差异未知。 |
| 固定类别质量标记 | `Gemini Decision 1`（仅在问题可封闭定义时） | `Gemini 3.5 Flash Lite` | Decision 不产生普通文本，不负责修订；Flash Lite 可返回解释，但价格/账户额度需核实。格式、schema、段落完整性仍由确定性校验负责。 |
| 总结/错误分析 | `gpt-6-luna` | `deepseek-flash`；轻量结构化摘要可另测 Flash Lite | 以短文本的成本和可读摘要为目标；失败分类、调用计数和费用应由程序事实提供，不让模型猜测。 |
| `Gemma 4 31B` | 暂不指定首选 | 暂不指定备用 | 缺少用户报价、渠道协议和本项目实测；先核实目标是 Google API 托管调用且具备当前配额，再决定是否纳入对照。 |

`gpt-6.1-Terra` 不因公开的写作定位直接作为默认润色模型；仅作为可比较候选。`gpt-6.1-sol` 不作为所有阶段默认模型，避免在无增益证据时按较高渠道单价扩大成本。最省钱的单位价格模型不自动等于整章总费用最低，也不自动达到可接受的“信”。

## API 配置与人机交互方案

### 配置页面/命令流程

当前仓库已有生成 API 池和 embedding 绑定的交互式 CLI，以及环境变量/JSON 配置；K4 终审角色可选配置。以下完整界面流程仍属`计划`，不代表已存在 Provider 连通性诊断、用量面板或 Web UI。建议先扩展 CLI 配置管理/诊断，再依据用户交互需求决定是否开发桌面或 Web UI。

1. **Provider 端点与凭据**：新增/编辑 Provider，填写显示名、协议类型、API URL、可选 API 版本和 Key；Key 输入后显示脱敏状态。自定义 OpenAI-compatible URL 与 Gemini 专用 API URL 应由不同协议类型承载。
2. **模型目录**：添加模型 ID、能力类型（文本生成、封闭决策、嵌入）、所属 Provider、上下文/输出约束（仅在可确认时）、价格来源/更新时间、用户自定义别名。模型类型不匹配时不得被阶段选择器接受。
3. **阶段职责分配**：按职责显示首选模型、备用模型、禁用/仅手动选项；展示来源标签（官方能力、用户渠道价、尚未验证）和切换影响。Embedding 只可分配到嵌入任务，Decision 仅可分配到封闭决策任务。
4. **验证连接**：用户明确触发后发送最小、非书籍内容的测试请求；显示 DNS/TLS/HTTP 状态、鉴权错误、端点不兼容、模型不可用、限流/配额和超时分类。不得在每次保存时自动调用付费 API。
5. **用量/配额**：显示用户录入的参考上限与 API 响应观测到的实际 429/限流信息，分开标注；以每日/每分钟限制、并发/速率状态提示暂停或降速。
6. **保存与回滚**：保存前做配置校验和差异预览；更改首选模型不自动重新处理已完成章节。允许恢复上一个有效配置版本，不保存秘密明文版本。

### 配置数据结构建议（非代码草案）

配置存储按职责拆分以下逻辑对象；实际序列化格式和迁移方式须在阶段 1 确认：

| 对象 | 建议字段 | 敏感性/规则 |
| --- | --- | --- |
| Provider | 稳定 ID、显示名、协议/适配器、API base URL、认证方式、超时、启用状态 | URL 不含 Key；支持自定义端点但限制 URL scheme。 |
| Credential reference | Provider ID、Windows Credential Manager 项标识、Key 最后更新时间/脱敏提示 | 仅引用系统凭据存储，不把 Key 放入 JSON、环境快照、日志、崩溃报告或 Git。 |
| Model | Provider ID、API model ID、显示名/别名、能力类型、用户录入价格、价格币种/单位/来源/更新时间、参考配额 | 未知字段显式为未知；不要由别名推导模型能力。 |
| Stage binding | 阶段 ID、任务类型、primary model ref、fallback model refs、数据授权标签、最大重试/超时、是否启用 | 校验能力匹配、回退协议及输入数据授权。 |
| Usage observation | 日期、Provider/模型、请求/输入/输出/缓存 token、HTTP 状态、限流头/重试提示、估算费用 | 不记录 Key、原文/译文正文；用量以 API 实际返回为准，缺字段为未知。 |

### 安全、校验与故障语义

- Windows 首选 Windows Credential Manager；如未来支持其他 OS，使用对应系统密钥库。禁止将 API Key 明文写入项目 JSON、`.env.example`、日志、命令历史或错误消息；`.env` 仅作为当前兼容开发方式，安全约束见[本地凭据风险记录](security-notes.md)。
- URL 校验要求 scheme、host、端口、路径格式合法；默认只允许 HTTPS 与 loopback HTTP。统一配置向导支持用户对单个公网 HTTP endpoint 输入精确 `yes` 后，在当前进程中放行；profile 不保存同意位，后续运行重新确认。HTTP 不加密传输，API Key 和请求/响应内容可能被读取或修改；显式选择仅表示风险接受，不代表安全传输。当前 OpenAI-compatible 客户端关闭自动重定向，要求配置规范 URL；若后续需要重定向支持，须确保不同 origin 时不携带认证头并增加回归测试。
- 配置校验包含：必需字段、Provider 协议、凭据可用性、model ID、模型能力、生成/嵌入/决策协议匹配、超时与重试范围、主备模型组合和数据授权约束。
- 错误分类至少区分本地配置错误、网络/DNS/TLS、401/403 鉴权/权限、404 模型/路径、400 请求/schema、429 限流/配额、余额/计费限制、5xx 服务端、超时及内容拦截。错误提示提供可操作修复线索，不回显密钥或完整请求头。
- 回退策略需显式配置、有限重试并记录模型切换原因。可对暂时网络错误、429 和部分 5xx 执行受限重试；鉴权失败、错误模型 ID、协议/schema 错误和内容拦截不应盲目重试。跨供应商回退可能重复计费、改变模型行为和发送数据给另一服务商，执行前需逐 Provider 授权。内容拦截仍遵循当前项目终止边界，不通过切换模型规避。
- Gemini 配额不可用静态表格硬编码为账户保证值；用户数字作为带时间戳的参考值，运行时受限作为另一个观测。DeepSeek 时段费用按供应商 UTC 规则计算，并在界面显示用户所在地时区。
- 评估配置导入/导出时，默认排除凭据值。支持用户显式清除凭据引用；不自动撤销服务商 Key。

## 分阶段开发计划

下表使用模型配置工作包 `M0–M6`，与[路线图](roadmap.md)的项目阶段编号不同。它们是模型配置的细化工作包；已完成子项以当前代码和[开发与验证](development.md)中的日期记录为准，剩余任务仍是建议而非实施承诺。须先解决项目阶段 0 的端点、数据授权和账户可用性门槛；否则可完成 schema/mock 范围，但不能宣称真实 Provider 或成本/质量验收完成。

### 既有配置与路由基线

以下保留已有路由和历史验证边界；2026-11-20 新增的 API 池见上节，不改变这些旧路由的默认行为。

- `pipeline.py::get_primary_provider_route` 集中依据模型名把 `sakura`/`sakura-`/`qwen3.6-plus` 路由到 `SAKURA_BASE_URL` 与 `SAKURA_API_KEY`，把 `gpt-6-luna*` 路由到 JOJO，把精确的 `deepseek-v4.1-flash` 路由到 JYQF，其余 `deepseek-` 路由到 DeepSeek；空白、首尾带空格和不受支持的名称会在章节扫描/客户端创建前拒绝。调用请求与启动 Key 检查共用此映射。该防误路由校验不构成通用 Provider/模型目录或阶段能力配置。
- OpenAI-compatible base URL 在流水线预检和客户端创建处校验：只接受有主机名和有效端口语法的 HTTP(S) URL，拒绝 URL 内认证信息、查询和片段。公网 HTTP 默认拒绝；统一配置向导仅在用户针对该 endpoint 输入精确 `yes` 后，于当前进程内允许该路由，保存的 profile 不保存同意位，后续运行需重新确认。显式选择不提供 TLS 机密性或完整性，API Key 和请求/响应内容仍可能被网络中间方读取或修改。API Key 继续通过 Provider 专属配置读取。SDK 自动重定向关闭，端点必须提供规范 URL。
- 已修复 `get_base_url` 曾在通用 `CODING_PLAN_BASE_URL` 配置为 loopback 地址或带显式端口 URL 时覆盖上述已选择端点的问题。仓库声明的默认 DashScope URL 没有显式端口；回归测试使用带显式端口的配置复现旧覆盖行为。当前仅测试环境显式设置 `MOCK_SERVER_PORT` 时覆盖为本地 mock URL。
- 当前显式 Gemini 回退仅允许 SDK 连接/超时异常及 HTTP 408/429/5xx；鉴权、请求/schema 错误和内容拦截不触发回退。该本地错误边界由单测和 mock E2E 验证，不构成 Provider 配置、逐阶段绑定、逐数据类别授权或真实服务兼容性验收。
- JOJO→JYQF 回退由 `ENABLE_JYQF_FALLBACK` 显式启用，默认关闭，只覆盖 JOJO 主路由；使用 `deepseek-v4.1-flash`，复用同一请求提示词与响应 schema，备用客户端设置 `max_retries=0`，避免 SDK 在单次回退调用内自动重试。阶段启动预检会校验 JYQF URL、数据类别授权和远端 Key；`UnifiedAgent` 创建 JYQF 客户端前再次检查类别，本地 loopback 按本地端点规则处理。回退失败会直接传播，不级联 Gemini。仅有合成契约测试证据，mock E2E 不覆盖该回退路径；真实中转站兼容性、费用与模型表现未验证。
- `API_TIMEOUT` 默认 10 秒且必须是有限正数；当前传入 OpenAI-compatible 聊天和 Gemini 生成、RAG embedding、章节对齐 embedding 调用。Gemini SDK `HttpOptions.timeout` 使用毫秒，由秒值换算；默认值对慢速模型可能过短，须按获准端点实测后由操作者配置。
- `PROVIDER_DATA_POLICY` 已实现为默认空的逐 Provider/数据类别 allowlist，涵盖主请求、Gemini 回退、RAG、章节对齐和知识抽取。生成流水线按阶段声明最小类别；启动预检只检查当前运行时可达的 Gemini 回退阶段，并逐阶段检查 JOJO→JYQF 回退与实际调用一致。类别未全部获准时请求在客户端边界被拒绝。2026-11-17 的历史记录中本机 `.env` 为试点列出 `source_text`、`translation_text`、`book_knowledge`；当前私有配置未在本轮核验。用户后续同意 AI 模型履职所需数据，代码默认仍为空；真实端点和实际请求尚未验收。
- 2026-11-17 配置增量（历史快照）：`Config.load_config` 允许 `INITIAL_MODEL`、`PROOFREAD_MODEL`、`STYLE_MODEL` 由环境变量覆盖 JSON 配置；当时配置系统尚未提供一般化 Provider/模型能力目录、API 池阶段向导、凭据存储或端点验证命令。当前 API 池/Windows 凭据实际能力见本文“2026-11-20 API 池配置”；模型目录、多协议及推理强度仍是“2026-11-21”计划。
- 知识抽取脚本使用 `Config.PROOFREAD_MODEL` 发起请求，并复用 `get_primary_provider_route` 选择对应 Provider ID、base URL 与专属 Key；未知模型名在读取来源前失败，避免模型 ID 与实际接收 Provider 不一致。该共用路由不自动授权知识抽取用途，仍须该 Provider 的 `source_text` 在本地 allowlist 中获准；全书预算/分批与 tokenizer 适配未实现。
- `CODING_PLAN_BASE_URL`/`CODING_PLAN_API_KEY` 仍在配置类中声明/读取，但没有接入当前主请求路由。用户决定暂不作为独立 Provider 支持，保留未接入配置；不能据此声称已实现 Coding Plan 或可替换 Provider。
- 以上是静态代码与 mock 测试基线；本轮未调用真实端点。M1 仍须定义完整 Provider/模型/凭据/阶段绑定契约，并为当前真实配置建立迁移和兼容规则。

| 工作包 | 目标与主要任务 | 依赖 | 验收标准 | 主要风险/缓解 |
| --- | --- | --- | --- | --- |
| M0. 需求、权限与基线 | 盘点现有 Config/Provider 调用；记录已确认的 AI 职责数据授权，确认用户配置入口（先 CLI/JSON 或 UI）、端点和账户；把模型报价、配额、时区、来源、未知字段建档。 | AI 模型履职所需数据按 2026-11-20 用户确认配置；仍须核实接收方、运行时配置、服务账户、渠道条款和端点，Notion 等非 AI 服务另行核定。 | 有字段/职责清单；所有价格注明 CNY/1M tokens 与“用户渠道报价”；配额标为参考；无端点时明确记录未部署/未验证。 | 价格、配额或渠道路由变化；保留来源、日期、可更新字段，禁止固化未经验证的前提。 |
| M1. 配置契约与 Provider 适配边界 | 定义 Provider、模型能力、阶段绑定、凭据引用、错误分类、配置版本和迁移规则；识别 OpenAI-compatible、Gemini generate、Gemini Embedding、Gemini Decisions 等独立协议。 | M0 的场景/数据权限；不依赖真实模型质量。 | schema/接口文档可映射现有 Sakura/DeepSeek/Gemini 配置；无效类型组合在静态校验或 mock 测试中拒绝。 | 过早抽象所有供应商；首版仅支持当前实际协议，新增协议按需纳入。 |
| M2. Provider 管理与凭据安全 | CLI/配置文件支持自定义 URL、Key 凭据引用、模型列表和本地配置诊断；先接入当前已有协议。 | M1；Windows 凭据存储访问方案。 | Key 不出现在配置导出/日志；支持新增、更新、验证和移除凭据引用；公网 HTTP 被拒绝或显式警告；兼容现有配置或提供迁移。 | 系统密钥库在不同 Windows 用户/权限下行为差异；以当前用户标准权限测试，提供不泄密的修复提示。 |
| M3. 阶段分配、能力校验与回退 | 已有 JOJO 阶段到 JYQF 的显式 opt-in 回退；剩余工作为按阶段选择多个模型、能力/协议校验、有限速率重试与统一切换记录。 | M2；阶段输入输出契约稳定。 | JOJO→JYQF 当前错误范围、数据授权和默认关闭行为由合成测试覆盖；后续测试还需覆盖备用失败、模型能力/协议不匹配及用量记录。 | 备用调用导致重复计费或跨服务商披露数据；预检授权、限一次调用、保留切换原因且允许关闭。 |
| M4. 配额、用量与成本估算 | 汇总请求量、token 用量、缓存读写、限流提示与估算费用；支持 DeepSeek 峰谷价格和用户维护的报价版本。 | M3；Provider 返回 token 使用/限流字段，渠道价可确认。 | 用量缺失时显示未知；参考配额与实时观测区分；价格/时段/缓存假设可追溯；和渠道账单样本核对后才标注“已验证”。 | 不同 Provider 计量口径、缓存和时区差异造成误算；展示公式、数据源及估算置信边界。 |
| M5. 配置交互与本地体验 | 在确认 CLI 用户体验边界后，先补完整 CLI 配置/诊断；仅当明确需要交互式界面时再做 Windows 桌面/Web UI 原型。 | M1–M4 核心配置稳定；明确使用者、存储位置、隐私和运维责任。 | 用户能配置端点/凭据引用/阶段模型、验证连通性、查看错误与回退状态；重启后配置稳定；已有 CLI 翻译入口保持可用。 | UI 先于配置模型导致双重事实源；配置和验证逻辑保持独立于 UI，首个交付以现有 CLI 路径为准。 |
| M6. 代表性样本对照与默认值决策 | 以同一批获准日译中样本比较候选阶段配置；进行盲评，度量忠实度、漏译/误译、术语一致、可读性、人工修改量、延迟、失败率和总费用。 | 获批原文/译文样本、可用账户、质量评分标准、M0–M4 完成。 | 对照集、提示词、配置、模型 ID、日期、人工评分和账单/用量可复现；根据预先定义的质量下限和预算选默认值；未达到条件时保留人工指定而非宣称胜出。 | 样本偏差、模型/渠道静默升级、主观评分；样本覆盖不同叙述/对话/歧义，记录版本并双人复核关键争议。 |

### M6 评测最低规范

- 用户选择按职责分别设定质量门槛，不以单一总分代替所有阶段；具体门槛、预算和默认模型需结合获准样本评测后确定。
- 先明确质量门槛，再评模型；忠实度错误严重度高于流畅度优化。逐章记录模型版本、Provider、提示词版本、参数、数据授权和参考知识快照。
- 对比时固定输入、上下文、温度/推理选项（若协议支持）、段落边界和重试策略；记录失败/拒答，不把失败样本从统计中删去。
- 单价最低但人工修订显著增加的配置，不得仅凭 API 账单判为最优；总成本应包括多阶段调用、回退/重试、嵌入和人工后编辑时间。
- 评测样本及输出留在获准的本地项目存储；外发或上传评测集前须按项目数据政策取得授权。

## 2026-11-22 翻译范围与模型职责复核

本节补充作品元数据翻译、本地化交付和更细职责模型。模型资料来源为用户工作区外部文件 `D:\OWN\Programming\AI\TranslatorAI\目前可以使用的AI API 模型及价格表.md`，访问日期 2026-11-22。该文件是用户提供的渠道目录/报价快照，不是官方质量、审核策略或项目连通性证明。此处新增价格不覆盖前面标注为 2026-11-14 的历史报价；渠道、模型别名、协议和价格须按各自来源及日期区分。

### 当前翻译对象及状态

- `部分实现` 当前 `pipeline.py` 仍以章节正文为核心；作品 catalog 可保存标题、作者、宣传语、概要、详细介绍、类型、Tag、连载状态等字段，但未发现字段级元数据翻译、审核与正式发布闭环。章节/话标题随来源目录采集，不代表已有对应中文译文。
- `部分实现` 截至 2026-11-22，当时 profile v6 可独立绑定 `ANNOTATION_MODEL`、`KNOWLEDGE_MODEL`、`INITIAL_MODEL`、`PROOFREAD_MODEL`、`REFLECTION_MODEL`、`STYLE_MODEL` 及可选 `FINAL_REVIEW_MODEL`，保存生成协议和生成/embedding 来源元数据；当时显式 AI 返工仍复用 `PROOFREAD_MODEL`。这些是路由职责，不等于彼此隔离的专门 Agent。Embedding 与 metadata 单次调用仍有各自配置边界；legacy direct-provider 的显式来源登记按 `(provider ID, request model ID)` 匹配。后续 v10 状态见本文顶部 R7a 检查点。
- `计划` 对作品标题、宣传语、概要、详细介绍、类型/Tag 的读者可见文本以及章节/话标题提供日文原值与中文译值并列记录；来源 ID、URL、日期、计数、状态等结构值不翻译。字段级译文绑定来源版本、配置/提示词、审核结果和更新时间；元数据与正文分别追踪，来源变更使依赖译文过期而不覆盖旧版。
- `计划` 采用忠实原意、保留作品特色并优化中文阅读体验的本地化原则。先在正文自然表达专名、俚语、梗、致敬、双关和日本文化信息；只有自然表达不能保留关键信息且确有理解需要时，才添加最少量编号文末注。注释应带来源证据，不增添未经证实的设定。该呈现偏好已由用户确认，质量门槛和注释样本仍需校准。

### 用户提供模型与渠道资料（2026-11-22）

以下逐项转录该资料中与本项目相关的价格和协议标签。人民币 token 单价依用户确认按 1M tokens；按请求价单独标记。免费/按请求价格不可与 token 价格直接横向比较。原表没有各模型质量、内容拒绝率、审核政策、可靠性、延迟或项目可用性测量；这些信息统一视为`未知`，不据模型名称或国别推断。

| 用户资料中的渠道/模型名 | 用户所列协议及价格 | 可用于规划的结论与限制 |
| --- | --- | --- |
| JOJO Code / GPT Plus / `gpt-6-luna` | `/responses`；输入/输出/缓存命中 0.017/0.085/0.0017 元/1M tokens | 用户已选择 JOJO 的 GPT Luna 为主渠道模型；价格是该渠道报价。当前主翻译调用为 Chat Completions，Responses 兼容性未验证，不能仅凭相同模型名认定可直接接入。 |
| JOJO Code / GPT Plus / `gpt-6.1-terra` | `/responses`；0.17/0.85/0.0085 元/1M tokens | 高价候选；没有本项目质量或性能对比，不能宣称优于 Luna。 |
| JOJO Code / GPT Pro / `gpt-6-luna` | `/responses`；0.028/0.14/0.0028 元/1M tokens | 同模型的另一用户渠道报价；与 Plus 价格不同，须作为不同渠道产品/计费配置记录。 |
| JOJO Code / Claude Kiro / `claude-haiku-5-5` | `/anthropic`；0.03/0.15/0.003 元/1M tokens | 可能适配需双语理解的生成/校对职责，但当前无通用 Anthropic Messages 适配；端点协议和模型别名均未验收。 |
| JOJO Code / Claude Cursor / `claude-haiku-5-5` | `/anthropic`；0.05/0.25/0.005 元/1M tokens | 与 Kiro 报价分列；不能把相同模型 ID 等同于相同服务条件。 |
| JYQF AI / `gemini-3.5-flash-lite` | `/chat/completions`；免费 | 用户列出的通道报价；免费不表示无配额、无数据处理条件或与项目 Chat 请求兼容。 |
| JYQF AI / `gemini-3.8-flash` | `/chat/completions`；0.008 元/请求 | 计价单位是请求，不可直接按 token 与其它行比较；请求口径及适用内容未核实。 |
| Work Buddy / `Qwen3.8-Flash` | `/chat/completions`；输入/输出/缓存命中 0.15/0.47/0.016 元/1M tokens | 用户提供的反代别名和报价；按用户指定策略归为国内来源候选，只可用于 `low` 暴露任务。用户确认所选渠道可信、传输安全；资料中的 URL 字面为 HTTP，实际受保护网络路径和上游 ID 映射未在本轮核验。 |
| Work Buddy / `deepseek-v4.1-flash` | `/chat/completions`；0.165/0.66/0.0033 元/1M tokens | 此报价对应 Work Buddy，不等于此前 JYQF 的 DeepSeek 渠道价或路由。按用户指定策略作为国内来源候选，只可用于 `low` 暴露任务；用户已选择的 JYQF DeepSeek 备用模型不由此报价代表。 |
| Work Buddy / `glm-5.3-flash` | `/chat/completions`；0.11952/0.41831/0.03436 元/1M tokens | 用户提供的渠道别名和价格；按用户指定策略归为国内来源候选，只可用于 `low` 暴露任务。资料未证明它是原厂模型 ID或 endpoint 映射；用户确认渠道可信、传输安全，具体受保护路径仍待技术验证。 |
| Gemini Embedding 2 | 参考配额 100 RPM / 30k TPM / 1k RPD；未提供价格 | 仅作为嵌入能力候选，配额为用户参考值而非账户保证；不能执行翻译生成，价格未知。 |
| Gemini Decision 1、Gemma 4 31B | 分别为 200/50k/10k 与 30/16k/14.4k RPM/TPM/RPD 参考配额 | 资料未提供本次候选配置的可比价格与质量；Decision 是专用决策能力候选，不能作为通用生成模型；Gemma 的项目端点/协议未验证。 |

### 细分职责与暂定模型策略

下表的候选仅用于安排后续协议验证和同样本对照，不是模型质量/审核宽松度排名。对任何可能包含 R18、暴力或血腥内容的职责，实际拦截行为仍受具体模型、Provider/中转渠道、地区、政策、请求及响应内容影响；用户资料没有足够数据估算概率。用户已确定项目资格规则按模型来源分类：国内模型标记为高审查、海外模型标记为低审查；这用于保守路由，不表示拒答率实测。不得以改写/隐藏内容、切换模型或跨 Provider 回退规避内容政策。用户已表示所选 AI 渠道可信、传输安全，且 AI 可获得履职所需授权；实现仍须将具体职责、最小必要数据类别及渠道绑定并进行技术配置检查。对字面公网 HTTP，需记录用户关于受保护传输路径的确认，并按现有逐端点机制验证实际路径；这不是再次要求用户确认渠道信任。上述决定不代表渠道已连通、已验证模型兼容/内容政策，也不替代 Notion 等非 AI 接收方的独立授权。

| 职责（建议独立观察，非已实现 Agent） | 数据与性能要求 | 模型候选与推荐条件 |
| --- | --- | --- |
| 来源、字段覆盖、章节映射、哈希、排版校验 | 以原文结构、元数据和 manifest 为输入；要求确定性、可复现、完整报告 | 优先确定性代码，不调用 LLM。缺失字段、重复/乱序和来源变化不能让模型猜测补齐。 |
| 元数据双语翻译 | 标题、宣传语、概要、详细介绍、类型/Tag 的源字段；要求短文本准确、术语一致，保留中日并列和缺失状态 | 增加持久独立 Translator role；按字段暴露度选模型。当前 M0 全部源字段按 high 处理，low whitelist 为空；只有未来字段受稳定 ID、有限值域/长度约束及脱敏规则约束，并经所有者批准和契约测试后，才可比较国内模型。具体协议和模型均需验证。 |
| 文化项、俚语、双关、致敬分析 | 原文片段、上下文和批准知识；日语/文化理解、证据引用、保守不臆造 | 小说正文/情节证据为 high，只能选合格 overseas 来源候选；JOJO Luna 可作常规对照，GPT Terra/Claude Haiku 可作复杂候选（后者须先有 Anthropic adapter）。国内模型只可处理已经过字段白名单判定的 low 暴露材料。 |
| 全书知识候选抽取与综合 | AI 版合集分批、跨话证据；需预算控制、覆盖、长程一致性和可追溯结构 | 先以 JOJO Luna 建立用户已选主渠道基线，复杂跨话任务再比较 Terra/Claude；实际 token/context 和合成质量须验证。仅经审核的知识才能进入批准快照。 |
| 单话上下文标注/说话人、指代识别 | 原文、相关批准知识；需日语理解、段落对齐和结构输出 | 当前调用使用独立 `ANNOTATION_MODEL`，但 full chapter 输入默认为 high；GPT Luna 常规候选、GPT Terra 复杂候选。不得因分析用途改用国内模型处理正文。 |
| 初译 | 原文和批准知识；首要忠实、完整，保持人物声线和结构 | 正文默认为 high，常规候选 GPT Luna、可选复杂候选 GPT Terra；Qwen/GLM/DeepSeek 等国内来源不得接收高暴露正文。仅对临时技术错误使用符合授权的有限回退；内容拦截不触发回退。 |
| 忠实度校对、语义/逻辑校验 | 原文、译文、知识；必须高召回发现漏译、误译、指代/逻辑冲突，输出证据定位 | 原文/译文对照默认为 high；GPT Luna 作常规候选，GPT Terra/Claude 作复杂候选，质量和端点能力需实测。`PROOFREAD_MODEL` 现仍与定向返工共用，不是专用 reviewer Agent。 |
| 定向返工 | 原文、译文、findings；仅修订目标段落，保留结构、不引入新错误 | 从校对职责拆出 `REWORK_MODEL`；按 high 暴露资格路由，常规 GPT Luna、可选复杂 GPT Terra；修订后必须由独立校对/终审重新审核。内容拒绝或策略不兼容时停止。 |
| 反思修订 | 原文、译文、问题反馈；针对未解决问题重译 | 当前有独立 `REFLECTION_MODEL`；输入默认为 high，常规/复杂候选分别由标准槽和可选槽提供。 |
| 文风润色 | 译文、风格知识，必要时原文约束；要求改善中文自然度但不得改变事实 | 在事实/忠实度阶段通过后比较 Luna、Terra、Claude；若只做非语义格式美化，优先确定性排版工具。所有语义改动需重新校对。 |
| “信”阶段审核 | 初译、原文及批准知识；逐句忠实/完整、漏译误译、指代和术语证据 | 规划独立 `FAITH_REVIEW_MODEL`，常规模型必需、复杂模型可选；正文为 high，只能选合格海外来源。未通过不得进入“达”。 |
| “达”阶段审核 | 已过“信”门槛的译文与格式约束；中文语义、通顺度、指代和可读性 | 规划独立 `FLUENCY_REVIEW_MODEL` 常规/复杂槽；若仍需原文对照则按 high，不能仅因阶段目标是中文表达而降为 low。未通过不得进入“雅”。 |
| “雅”阶段审核 | 已过“信、达”门槛的译文、风格指南和人物声线；检查文采提升是否越过原意边界 | 规划独立 `STYLE_REVIEW_MODEL` 常规/复杂槽；正文内容按 high。文采评分不能抵消前两阶段失败；修改后回到受影响的必要审核阶段。 |
| 最终审核 | 原文、译文、候选差异及完整质量策略；结构化判定、证据、严重度和收敛判断 | 使用独立 `FINAL_REVIEW_MODEL` 常规槽并允许复杂争议候选。Gemini Decision 1 只能提供封闭项辅助判定，不可单独批准发布；需通过相同样本误批准/误拒绝测试。 |
| 向量嵌入和检索 | 原文/知识片段可能包含敏感内容；需要稳定向量空间和版本身份 | 目标默认采用 Google 官方 Gemini Embedding 2 / `google-genai` SDK，仍需核对活动绑定与端点；全文片段为 high，向量化不是脱敏。用户已确认渠道信任与传输安全；若选择字面公网 HTTP 的 Work Buddy 端点，须验证实际受保护路径并满足现有逐端点 HTTP 门禁。 |
| 用量、成本、状态汇总 | 结构化 usage/error，不需全文 | 确定性解析，不需生成模型。无 usage 或价格字段时显示未知；按缓存、请求价、峰谷、重试和回退分开计算，不能把人民币报价当实际账单。 |

**推荐策略**：沿用用户指定的 JOJO Luna 主渠道与 JYQF DeepSeek 备用方向，但先按模型生产方而非中转渠道分类；用户提供的独立向导 transcript 曾把上下文标注/校对/知识抽取合并配置、多个职责选到同一 GPT Luna，并选 Gemini Flash Lite 作终审、Gemini Embedding 2 作嵌入。该 transcript 是用户提交的配置快照，不证明它等同于当前仓库 schema v6 或当前私有 profile。代码已支持独立职责和来源资格门禁；每项配置“必需常规模型 + 可选复杂模型”仍属规划。按职责与暴露度使用获准样本评估忠实度、术语、审核错误、拒答、延迟和费用；用户所选“国内高审查、海外低审查”只作为资格路由假设，不作为测量结论。仅临时技术错误可按既有策略回退；内容拦截必须停止并展示原因。

### 实施顺序与验收增量

| 阶段 | 工作与依赖 | 验收标准 | 风险与回退 |
| --- | --- | --- | --- |
| M7 翻译对象与字段契约 | 依赖当前 source catalog、bundle 和翻译 run 版本；列出正文/作品字段/目录字段，界定翻译、保留、缺失及过期状态；定义双语元数据记录和必要注释引用。 | 每个来源读者可见字段映射到输出或明确 `missing/not_translatable/pending`；结构字段不被翻译；字段和来源哈希绑定；纯合成数据覆盖新增、空值、缺失、冲突、改版。 | schema 不完整会漏字段；先禁止静默丢弃并保存原值，旧版本只读回退。 |
| M8 元数据翻译与审核闭环 | 依赖 M7 及已批准知识快照；将 metadata/标题作为字段级任务，独立保存候选、审核、批准版本和差异。 | 生成失败、审核拒绝、源字段变化均保留原值/旧译并显示未完成；只有绑定当前 source、知识和审核版本的值进入正式导出；中日并列、注释引用、目录/EPUB 消费契约有合成回归。 | 字段分散增加调用和成本；可先只对标题/概要试点，但不假称全字段完成。 |
| M9 本地化与读者版验证 | 依赖 M8 和现有格式 profile；制定文化项分类、正文优先/文末注判定、术语和人物声音检查；建立不包含未授权正文的合成用例及获准样本评测流程。 | 用例覆盖俚语、致敬、双关、日本文化、必要/不必要注释；检查注释与原文证据关联、无无据扩写、译文结构保真。获准样本再测语义和阅读效果。 | 模型自评可能系统性漏判；保存争议样本并收紧规则，不自动放宽“信”门槛。 |
| M10 模型/协议/渠道资格矩阵 | 依赖现有模型目录、多协议计划；逐个验证 `endpoint × protocol × model ID × task`、实际传输保护路径、认证、错误语义、内容政策可用信息和 usage 字段。 | 不匹配的协议/模型在发书籍数据前失败；不支持或未知推理能力不发送猜测字段；凭据不进文档/日志。用户已确认渠道可信和传输安全，验收核对当前配置使用的网络保护机制与向导门禁，不再次要求用户确认信任判断。 | 用户资料里的公网 HTTP URL 不能单独证明 TLS 保护；须验证实际隧道/代理或其他传输保护配置。用户表的反代名称与原厂目录可能不一致；无法验证的协议组合仅用合成数据或保持禁用。 |
| M11 职责评测与候选默认 | 依赖 M7–M10、可用账户和既有授权；同一输入对照候选模型，按职责评估忠实/完整、术语、问题召回与误报、读者体验、拒答/拦截、延迟、用量/成本。 | 记录模型/渠道/协议/提示词/来源版本和全部失败样本；按预先定义的各职责质量底线与预算选择默认；不达标则保留当前人工配置，不宣称性价比胜出。 | 模型版本和渠道策略可变；每次运行固化所选 ID/版本/日期并允许回退至既有配置。 |
| M12 端到端正式产物 | 依赖 M8–M11；整合作品元数据、正文、知识、逐阶段审核/返工及最终发布。 | 通过获准试点证明字段覆盖、源版本追踪、质量审核和正式输出门禁；源更新使译文过期；审核失败/预算耗尽不会静默发布。 | mock 不代表真实翻译验收；真实服务、账户或费用不具备时仅完成离线/合成部分并明确标记。 |

**关键限制**：用户已确认所选渠道可信且传输安全，作为本计划的运行前提；本轮未检查私有 profile、实际 endpoint 或网络路径。用户资料中的 Work Buddy 地址字面为 HTTP，当前向导仍按该实际 URL 要求逐端点确认；实施时只需验证安全传输在所选部署网络中的实现方式，不重新质疑用户对渠道的信任判断。未调用模型或验证审核拦截率。渠道价目表没有 GLM/Qwen/GPT/Claude 的拒答率、质量或延迟数据；国内/海外标签依用户选择作为保守路由策略，不是对真实审核效果的比较结论。

## 后续维护

- 模型名称、用户渠道价、Gemini 参考配额、API 端点和时段政策可能变化；每次更新目录时记录访问日期、来源和变更点，不覆盖历史价格记录。
- 已验证行为写入项目现状/开发文档；用户拍板的配置政策记入决策记录；阶段进度和验收状态只在路线图维护；凭据风险只在安全记录维护。
- 若模型只在某渠道可用，目录保留“渠道模型名 -> 官方 API ID”映射，并标出由用户/渠道商确认，避免将其写成官方 ID。
- 删除候选或改变暂定首选时，保留日期、原因、证据与替代者；用户价格/配额不得在无来源时静默更新。

## 公开资料

以下为模型候选/价格方案所引用的供应商公开资料，访问日期均为 2026-11-14。公开能力描述只支持用途/接口判断，不构成本项目翻译质量结论。2026-11-21 新查的模型目录与协议来源见“2026-11-21 模型目录、多协议与推理强度规划”。

| 来源 | 用途 |
| --- | --- |
| [OpenAI API Pricing](https://platform.openai.com/pricing/) | GPT 模型公开价格和缓存计价；与用户渠道人民币价格分开记录。 |
| [OpenAI Models](https://developers.openai.com/api/docs/models) | GPT-6 Luna、GPT-6.1 Terra、GPT-6.1 Sol 的 API 标识和公开用途描述。 |
| [DeepSeek API Pricing](https://api-docs.deepseek.com/quick_start/pricing/) | 官方 `deepseek-flash` API 名称、峰谷价格和 UTC 时段说明。 |
| [DeepSeek API Change Log](https://api-docs.deepseek.com/updates/) | V4.1 Flash API 名称及价格调整历史。 |
| [Gemini API Rate Limits](https://ai.google.dev/gemini-api/docs/rate-limits) | Gemini 配额依项目、模型和使用层级变化，应查实际项目。 |
| [Gemini 3.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite) | 模型 ID、特性和高吞吐/低延迟用途。 |
| [Gemini Embedding 2](https://ai.google.dev/gemini-api/docs/models/gemini-embedding-2) | 嵌入模型 ID、向量用途与约束。 |
| [Gemini Embeddings guide](https://ai.google.dev/gemini-api/docs/embeddings) | Embedding 2 查询/文档任务说明、独立 Content 输入和向量聚合语义。 |
| [Gemma 4 with Gemini API](https://ai.google.dev/gemma/docs/core/gemma_on_gemini_api) | Gemini API 托管调用的 Gemma 4 模型 ID。 |
| [Gemini Decisions API announcement](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/) | Decision 1/Decisions API 的封闭集合决策用途和接口定位。 |
| [Gemini Decisions API guide](https://ai.google.dev/gemini-api/docs/decisions-api) | `noul`、`choice`、`score` 问题类型及适用场景。 |
| [Google Gen AI Python SDK](https://github.com/googleapis/python-genai) | 目标 Google Gemini API 的官方 Python SDK；项目依赖中已声明 `google-genai`。 |

## 未验证事项

- 任何列出模型在目标渠道中的实际可用性、URL、鉴权方式、请求 schema、响应格式、内容政策、速率/并发和 Key 安全存储行为。
- Google 项目对列出模型的实际 RPM/TPM/RPD、是否计费、项目层级和是否需要额外开通。
- 用户提供人民币渠道报价的更新时间、是否含税/折扣、不同上下文长度/服务等级的计价差异和渠道商 DeepSeek 时段配置；表中不补造这些细节。
- 各模型在日译中轻小说各阶段的质量、耗时、稳定性、缓存命中率和单位章节总费用。
- 配置交互将采用纯 CLI、桌面 GUI 或 Web UI 的最终产品决策；本文建议先稳定配置契约与 CLI 诊断，再依需求确定 UI。

## 2026-11-23 Gemini 3.6 Flash 职责推荐与本机 API 诊断设计

### 资料边界与候选分配

- 用户工作区外部快照 `D:\OWN\Programming\AI\TranslatorAI\目前可以使用的AI API 模型及价格表.md` 曾列出 JYQF `gemini-3.6-flash`，标价“免费”、协议 `/chat/completions`。截至 2026-11-27，该路径在当前工作区上级目录不存在，无法复核原文件；这里保留的是 2026-11-22 记录的渠道信息，不是官方质量、审核策略或项目连通性证明。未访问 JYQF/JOJO endpoint，因此不据此宣称官方模型 ID、上游路由、免费额度、上下文、tokenizer、速度或质量已核实。
- 现有文本生成实现主要调用 OpenAI-compatible `chat.completions`；向导说明支持 OpenAI 兼容文本生成。[`pipeline.py`](../pipeline.py) 中的生成调用与 [`scripts/configure_api_pool.py`](../scripts/configure_api_pool.py) 的配置约束相互印证。模型表中 GPT 的 `/responses`、Claude 的 `/anthropic` 需要确认中转站是否提供 Chat 兼容转换，或先实现相应协议适配；当前不能按这些表项直接断言可运行。
- 截至本 2026-11-23 职责建议快照，Gemini Embedding 2 有独立 Google SDK/embedding 配置路径，Decision 1 尚未接入。当前实现见本文顶部；两者仍不属于普通文本生成职责。
- 路由继续遵守 R6：小说正文、知识证据、译文对照等高暴露请求只允许模型来源声明为 `overseas` 且通过 Provider 类别授权的 route；国内来源模型不处理这些内容。项目当前 low-exposure 字段白名单为空。不得在内容审核拒绝后跨模型/渠道规避拒绝。

| 职责 | 常规模型候选 | 可选复杂模型候选 | 当前建议及证据边界 |
| --- | --- | --- | --- |
| 章节/来源/结构校验、调用计数、token/费用计算 | 确定性代码 | 不需要 | 不调用 LLM；哈希、schema、调用次数和费用解析必须可复现。 |
| 上下文标注、知识候选抽取、元数据与正文初译、一般校对/润色 | `gemini-3.6-flash`（JYQF Chat，首轮成本基线） | `gemini-3.8-flash`（同渠道复杂样本对照）；GPT Plus `gpt-6-luna` 在确认协议兼容后比较 | 3.6 是用户表中免费渠道候选，不代表免费额度稳定或质量足够；3.8 每请求价格不代表它必然更强。需以同样本忠实度、术语、拒答、延迟和后编辑量验证。 |
| 跨话知识综合、复杂文化项、严重歧义、高影响校对/返工 | 常规模型先处理并产出疑难定位 | `gemini-3.8-flash` 或 `gpt-6.1-terra` | 只对复杂案例升级，避免每话固定双跑。Terra 单价较高且模型表标 `/responses`，在当前调用链支持该协议前仅是候选。 |
| 独立终审 | 必须与初译和主要校对模型/endpoint 区分 | 从已通过实际协议与授权验证的另一渠道选取 | 当前 profile 可能配置的绑定不作为本次质量证据；选择和发布必须经过 route/来源/数据类别检查及独立样本验收。若没有满足独立性和协议要求的 endpoint，终审保持阻塞，不降级门槛。 |
| 向量嵌入 | Gemini Embedding 2 独立绑定 | 暂不指定 | 需单独确认来源、`source_text` grant、模型身份及向量兼容；不得将 embedding 模型填入文本生成角色。 |
| 封闭集合决策 | Gemini Decision 1（本地 adapter 已实现，真实服务与质量待验证） | 不适用 | 当前生产调用只重排 schema 固定的已审核 TM 候选；未来可在标注集、数据授权和恢复/审计契约齐备后评估知识 triage、固定 rubric 预警或复杂度路由。任何情况下都不能负责开放式翻译、改写或单独批准/发布。 |
| 国内模型（Qwen、DeepSeek、GLM） | 暂不分配小说数据职责 | 暂不分配 | 仅在稳定字段 ID、内容约束、脱敏/暴露审查及审核通过后，才评估低暴露辅助任务；确定性工作优先程序实现。 |

**推荐顺序：**先将 JYQF `gemini-3.6-flash` 作为日译中高暴露常规任务的低成本**候选基线**；复杂任务候选为 `gemini-3.8-flash`（￥0.008/请求，渠道表报价）或在协议接通后评估 `gpt-6.1-terra`。此前用户提供的 JOJO `gpt-6-luna` 仍是价格较低的比较候选（￥0.017/1M 输入、￥0.085/1M 输出），但其表列 `/responses` 与现有 Chat Completions 路径之间的兼容必须先实测。不能仅凭免费/低单价宣布“效率最高”或“性价比最高”：默认值应由同一获准样本的质量、延迟、失败/拒答、token、缓存、调用价格和后编辑总成本共同决定。以上分配是计划建议，不表示新增模型已配置或质量评测已完成。

### 当前配置可读取的边界

- API 池配置保存职责到 slot 的映射、请求 model ID、来源声明字段、Provider 数据类别 grant，以及独立 embedding 绑定；配置向导可手工输入这些字段，但不会查询模型目录或上游实际路由。
- 不能让诊断复用 `api_pool_store.load_profile()`：该函数除了读取 profile，还通过 `read_secret()` 从 Windows Credential Manager 读取 Key。只读诊断必须采用最小字段提取器，绕开凭据读取函数，并以测试证明从不访问凭据适配器。
- profile 中的 model ID 表示**请求时提交的 ID**，不是服务商最终实际运行模型的证明。来源分类/生产方是本地声明和证据引用；没有 endpoint 网络请求或服务商可审计映射时，离线报告只能标作“已配置/用户声明”，不能标为“真实模型已验证”。
- tokenizer 路径与模型对应关系、context window、每次输出/安全余量/消息开销、每 run Provider 调用上限不由当前 API profile 保证。知识预检会逐次收集这些输入并用指定 tokenizer 估算；本地 tokenizer 哈希只能验证文件身份，不单独证明该 tokenizer 与中转站实际模型匹配。
- 费用硬上限按用户已确定的产品策略默认不设，用户可自行显式设置。若已配置渠道单价且响应提供 token usage，可作估算；不能把估算当作账单。账户余额查询只有在服务商提供已文档化接口时才可另行评估。严格本地只读诊断不发起余额/模型列表/健康检查请求，所以不报告实时余额或连通性。

### 本机只读诊断入口

`已实现 D0/D2` 统一 CLI `/api-diagnose` 输出终端摘要，不写文件、不改 profile、不联网、不访问凭据库，也不展示/导出 Key 或 credential reference。诊断分层显示“配置值”“有证据声明”“本地结构验证”“外部未验证”，不把缺失值猜成默认能力。Windows 实际命令路径以隔离合成 profile 验证；没有读取本机 profile。

实现对 profile 限制为 1 MiB、拒绝重复 JSON 字段，并复用 `api_pool_store._validate` 与当前 URL 校验器，但不调用 `load_profile()`。只输出职责到 API slot/request model、脱敏到 scheme+host 的 endpoint、数据类别 grant、来源分类/日期和结构化诊断码；来源生产方/依据文本不显示。旧 schema 会明确提示通过 `/api` 预览并显式迁移。公网 HTTP 仅显示风险状态，不代表已授权；执行时仍按 endpoint 单独确认。没有精确匹配的 D1 声明时，tokenizer/context/output 保持“未知”；调用预算和费用上限仍是独立配置，不从能力登记推断。

| 输出区块 | 只读来源 | 显示内容与缺失行为 |
| --- | --- | --- |
| Profile 状态 | `default_profile_path()` 指向的 API 池 JSON | schema 版本、profile 是否可解析；不存在/畸形/旧版本明确报出。禁止输出原始 JSON、credential reference、API Key、完整敏感路径或请求头。 |
| 职责路由 | JSON allowlist 提取 `assignments`、pool slot 的 `model`、`fallback` | 显示角色→slot→请求 model ID；报告未配置职责。可脱敏 URL，仅显示协议与 host。不得调用 `load_profile()` 或 `read_secret()`。 |
| 数据授权与来源 | `grants` 和 v6 profile 中的来源声明字段 | 逐 Provider 显示类别集合和来源声明状态/日期；缺失标为 `unknown` 并提示当前高暴露门禁会拒绝，不代替授权或迁移。 |
| Tokenizer/模型能力 | `/api-capabilities` 写入的 profile sibling `model-capabilities.json` 和用户指定本地 tokenizer 文件 | 只显示精确 provider/model/endpoint/protocol 绑定、tokenizer 文件名/hash 匹配状态、未认证的来源类型/日期及 context/output 声明。没有登记或 evidence 显示 `未知`；诊断不暴露 tokenizer 路径或来源引用。 |
| 运行预算/成本 | 当前显式 run 配置或后续只读预算登记 | 调用数/token 上限与费用硬上限（未设置则显示“未设置，按用户默认策略不限”）、计价来源和币种；字段缺失显示 `未知/未设置`。D1 不包含 call/cost 信息，也不查询账户余额。 |
| 总结 | 上述各区块 | 分列“可继续本地预检”“需要本机非秘密配置”“需要外部网络/服务商验证”，不打印正文或秘密。 |

**安全实现约束**

1. 只用直接的 JSON allowlist parser 读取 profile 非秘密字段；不调用会解析 credential reference 并读取 Key 的 `load_profile()`、`get_api_key()` 或 Windows Credential Manager 函数。只测试文件存在/结构，不验证 Key 是否有效。
2. 入口不得使用 `requests`、SDK、HTTP probe、`/models`、余额 API 或 DNS/连通性检查；不得自动生成/补齐 route、来源、allowlist、tokenizer 或预算值。
3. 对 profile 语法错误、重复/未知 schema、缺职责、旧 schema、model ID 冲突、来源缺证、grant 不足、tokenizer 缺失或 SHA 不符分别给出非秘密诊断码及修复路径。profile 版本升级应继续由现有显式向导完成，诊断不迁移、不写备份。
4. 当前 profile 只读摘要不得写入仓库文档、日志或审计附件；用户可主动复制显示的脱敏结果。诊断默认不扫描书籍目录，不读取小说文本。

**完成该能力所需的后续配套**

- 单独定义非秘密 `ModelCapability` 登记，按 `(Provider ID, request model ID)` 绑定 tokenizer 文件摘要、可信来源、上下文/输出限制、协议能力及核验日期；必须明确它是渠道声明还是官方来源，并允许 `unknown`。
- 在 API 配置/模型设置流程中收集模型请求 ID 与来源证据；在每次工作流启动时取得 run 级 token/call 配置。费用价格来自有来源和日期的用户渠道表，硬费用上限为可选字段，默认不设。
- 当前只读诊断可验证配置与本机文件的一致性；要确认上游真实模型、账号额度或端点兼容，需要**另行设计并由用户显式触发**的联网模型发现/合成连通检查。这类检查不得混入本次 `/api-diagnose`，必须说明外发字段、潜在费用和数据授权。

### 分阶段实施与验收

| 阶段 | 目标与依赖 | 交付物 | 验收标准 | 风险/回退 |
| --- | --- | --- | --- | --- |
| D0 只读字段契约 `已实现` | 直接解析 schema v1–v6；非秘密输出白名单和旧 schema 行为在诊断模块中固定 | 合成秘密哨兵不出现在输出/诊断；拒绝重复键、坏 JSON、超大文件和未知 schema；测试断言不调用 API/credential store `read_secret()` | 禁止复用 `load_profile()`；异常只映射为固定诊断码，不回显原文或路径。 |
| D1 模型/tokenizer 能力登记 `已实现` | 依赖 D0；统一入口 `/api-capabilities` 启动 `configure_api_pool.py --manage-capabilities` 的独立模式；只解析已校验非秘密路由白名单，不读凭据、不联网 | profile 旁的 `model-capabilities.json`；精确绑定 `(pool provider ID, request model ID, endpoint SHA-256, protocol)`；Tokenizer 本地 JSON SHA-256、context/output limits、来源类型/引用/日期；原子保存和安全输入校验 | 合成 profile/route 测试验证精确匹配、非法输入、无 secret reads；隔离 LOCALAPPDATA 下真实配置子进程完成保存且 profile 字节不变；诊断报告缺失/哈希变化/未知来源，不误称实测 | 能力来源只是配置者声明；目录中转身份、实际 context/tokenizer 能力不认证；失败或取消不改 profile/vault。 |
| D2 统一 CLI `/api-diagnose` `已实现` | 依赖 D0；复用统一命令注册，不改业务调用 | `/api-diagnose` 已同时可从 TUI 菜单和 slash 命令调用；仅作用于用户配置目录 profile | synthetic profile 覆盖 v6/v2、缺少当前职责、坏结构、grant 不匹配、未知来源、unsupported protocol、HTTP 状态、缺 tokenizer/budget；断言无网络、无文件写入、无 secret reads；隔离目录下真实 line-mode CLI 子进程通过 | 命令失败不能阻止旧 API 向导和工作流独立运行；诊断只验证本地结构，不验证 Key、Credential Manager、endpoint 或实际模型。 |
| D3 用户配置补齐与迁移 `部分实现` | 依赖 D1/D2；当前 profile schema 实际为 v6，v1–v5 已由向导提供显式迁移；D1 registry 是独立旁文件，不要求 profile schema migration | 既有 API profile 升级/备份与 sibling capability registry；本阶段未读取或迁移操作者的私有 profile | 合成迁移覆盖旧 schema；能力注册仅以合成 profile 验证。实际用户配置仍由所有者本机预览/确认 | 不假设用户仍使用 v3；不手改 JSON，不自动迁移或覆盖用户 profile；迁移失败保留旧 profile/credential references。 |
| D4 tokenizer/预算预检接入 `已实现` | 依赖 D1；统一 CLI 从通过 schema 校验的 profile 解析 `KNOWLEDGE_MODEL`（旧职责 profile 回退到 `PROOFREAD_MODEL`），知识审核严格解析 `PROOFREAD_MODEL`；以 provider/model/endpoint fingerprint/protocol 精确读取登记 | `/knowledge-plan`、`/knowledge-generate`、`/knowledge-review-plan`、`/knowledge-review` 从登记填入 model/tokenizer/context/output；本次调用数、字符数、安全余量和消息开销由操作者设置；执行时绑定预检报告和实际 route | 缺 profile 时保留 legacy 手工、未验证模式；profile 存在但 registry/路由/tokenizer/limits 缺失或不符时失败关闭。覆盖无 secret reads、无网络、旧角色回退、端点/Tokenizer 错配、预检后变更及执行 route mismatch | 登记是配置者声明，不等于服务实测；绕过 CLI 的旧脚本模式保持原兼容契约，但不能宣称受 registry 保护。保存 profile 与 registry 互不覆盖。 |
| D5 获准在线验证入口 `已实现`；真实 endpoint 运行 `未验证` | 依赖 D0–D4；真实运行须由配置所有者另行显式选择联网验证 | W4 提供独立 endpoint 模型目录和单次合成 Chat 操作；结果只在当前终端显示，不持久化目录/探测历史 | loopback contract tests 覆盖合成请求、授权、错误和脱敏；真实运行须单独确认 endpoint、Provider、合成数据类别和潜在费用，不上传小说内容 | 当前未访问真实 endpoint。无端点证据或服务不可用时保持“未验证”，不自动切换和计费重试。 |

用户已经确定默认不设置费用硬上限、可自行显式设置；允许查询余额仅限 Provider 具备文档化接口时另行实现，否则跳过并提示未知。D0–D5 的 Windows 本地安全路径与 W4 显式在线验证入口均已实现；D4 不改变现有职责、数据授权或 profile schema。D3 的 schema v1–v5 显式迁移已实现，但真实用户 profile 未核验/迁移；D5 的真实 endpoint 运行仍须配置所有者显式选择并确认外发与潜在费用。

## 2026-11-23 API 配置向导与职责选择体验优化（历史基线）

本节及其“仅 Chat”差距描述记录 2026-11-23 的方案基线，已由本文顶部四协议实施状态取代；保留作方案演进证据。

### 目标与范围

目标是在现有统一入口 `/api` 中改善 API 池配置与职责绑定体验，不另建配置、Provider 路由或凭据系统。用户添加一个生成 API 时只需提供 API 名称、Base URL、协议、API Key、模型 ID；职责到 API 的绑定仍是必要的配置选择，但通过列表选择完成，不要求再次键入 API 名称。能从可信资料可靠取得的非秘密信息由系统补齐；无法可靠确认的内容明确显示为 `未知`，不根据模型别名或端点名称猜测。

本工作包不代表当前已支持所有协议、动态模型目录、连通性验证或自动能力探测。规则与当前代码冲突时，以当前实现和已验证测试为事实，并在实现前更新规格。

### 当前实现核验（HEAD `634e83b` 与工作树，2026-11-27）

证据来自当前 checkout 工作树的 `translator_cli.py`、`scripts/configure_api_pool.py`、`api_pool_store.py`、`api_protocols.py`、`pipeline.py`、Gemini adapter 与 Windows smoke harness；本机验证以本文顶部 2026-11-27 检查点为准。本节不代表真实 Provider 验收。

| 项目 | 当前行为 | 对目标的差距 |
| --- | --- | --- |
| 统一入口 | `translator_cli.py` 的 `/api` 调用既有 `scripts/configure_api_pool.py` 子进程；CLI 菜单与 API 职责、终审、备用 API 选择复用 `interactive_selector.py`。 | CLI/TUI 与独立 API 向导的窄窗口、按键取消和跨平台人工体验仍需验收。 |
| 新增与维护 API | 向导支持新增/编辑、移除或停用、独立重分配现有 API 的职责/备用路由和 Key 轮换；配置名称、Base URL、模型 ID、来源声明与授权摘要均在本地处理。首次添加的生成 API 来源默认为 `unknown`；保存后可单独登记或清除生产方来源证据。公网 HTTP 需逐 endpoint 授权。 | Chat Completions、Responses、Anthropic Messages、Google Interactions 四种文本生成协议均有 adapter、profile 字段和协议专属探测路径；不包含 streaming、tools、多模态或事件流。来源声明由配置者依据可信资料提供，系统不独立认证证据。 |
| 职责绑定 | 九项常规生成职责可从现有候选列表选择；另有自 v13 起的可选 `COMPLEX_PROOFREAD_MODEL`、可选终审及备用 API。TTY 键盘操作与编号回退均可用。`REWORK_MODEL`、`KNOWLEDGE_REVIEW_MODEL`、`METADATA_TRANSLATION_MODEL` 分别自 v10/v11/v12 独立绑定；v14 令标注/初译的最低 grant 覆盖其实际携带的 TM 原译上下文，缺少 `translation_text` 的旧授权不会静默扩大。独立重分配会重新计算最小数据类别 grant，并在保存前逐项确认新增授权；取消、拒绝授权或冲突不会保存。配置保存仍不验证端点兼容或服务可用性。 |
| 来源与授权 | 新建时来源默认为 `unknown`；管理已保存 API 时可按确切模型 ID 登记或清除来源类别、生产方、依据和日期，并按职责展示 Provider 数据类别授权。未知来源不自动推断，高暴露调用仍执行来源与类别双门禁。 | 真实上游映射、来源证据和授权正确性须由配置所有者核验；目录不能替代此核验。 |
| 凭据与 profile | 当前 profile schema v14；Embedding binding 自 v2 保存，生成协议字段自 v6 保存，Decision binding 自 v7 保存，Google 数据层级自 v8 纳入显式状态，Gemini Embedding 2 输出维度自 v9 保存，返工/知识审核/metadata/复杂校对职责分别自 v10/v11/v12/v13 保存，标注/初译 TM 上下文类别最低 grant 自 v14 保存。v1–v13 可读且读取不自动迁移；缺少 `translation_text` grant 的旧配置不会被静默扩权。Windows 将 Key 放入 Credential Manager；Linux 用 Secret Service 存 Key、用 XDG config path 存 profile。 | Linux 需要可用且解锁的 D-Bus Secret Service；当前未在 Ubuntu 实机或桌面会话验证。真实用户 profile 的迁移仍需操作者本机确认；旧程序不能读取 v14 profile，当前没有自动反向迁移。 |
| 连接与目录 | 保存路径不联网，并提示 endpoint/模型尚未验证；只有用户在配置管理中显式选择时才按当前生成协议查询模型目录或发送单次合成请求。 | W4 支持协议专属目录读取和一次合成生成检查；不自动检查兼容性。目录/测试结果不持久化，真实 endpoint 兼容仍未验证。 |
| 交互依赖与测试 | `requirements.txt` 声明 `prompt_toolkit>=3.0.53,<4`；Linux 条件依赖 `keyring>=25.7,<26`。菜单与共享选择器支持 TTY 键盘交互和编号回退。API 池、选择器、CLI 路由和密钥库适配均有合成测试。 | Windows TTY 实测 42×16 菜单、统一入口 `/api` 隔离配置、四协议配置/探测与当前 profile v14；Gemini Decision 1 和 Embedding 2 binding/loopback SDK 探针仅访问本机 mock。当前整仓单测 1483 项运行、9 项平台能力跳过、0 失败（160.525 秒）；mock E2E 7 项通过（228.201 秒）。Ubuntu Python 3.14、真实 Linux D-Bus、当前 dirty worktree hosted CI 尚未验收。 |

### 配置向导目标流程

1. 从统一入口 `/api` 进入既有 API 池向导；独立脚本入口继续可用。先列出已配置 API 的名称、模型 ID、协议和状态，提供新增、编辑、删除/停用、重新分配职责与备用路由、密钥轮换和返回菜单动作。删除前显示将被解除的职责绑定；不可删除仍被必需职责使用的 API，除非先重绑。
2. 新增或编辑 API 时按顺序收集：

| 字段 | 用户输入 | 系统处理与验证 |
| --- | --- | --- |
| API 名称 | 必填 | 作为显示名/稳定 slot；复用当前字符集、长度和大小写不敏感唯一性校验。 |
| Base URL | 必填 | 复用共享 URL 校验；拒绝非法 URL、userinfo、query/fragment 等不支持结构；公网 HTTP 保留现有显式风险确认。编辑时若 Base URL 改变，按新数据接收端重新确认当前职责/fallback 的最小数据类别。 |
| 协议 | 当前由系统自动确定；有多个已实现协议时再用键盘选项 | 当前只有 `openai-compatible-chat` 一个生成适配器，因此不增加重复输入。以后出现多个已实现选项时才要求用户选择；Responses、Anthropic Messages、Gemini 生成协议须等对应适配器、profile 字段和测试落地后再启用。不得把 embedding 协议误当生成协议。 |
| API Key | 必填，隐藏输入 | Key 写入现有系统凭据存储，profile 只持凭据引用；Base URL 不变时可保留旧 Key 或显式轮换。Base URL 改变时须输入新 Key，或明确确认将旧 Key 用于新 endpoint；不回显、不放入命令参数、日志或 profile。 |
| 模型 ID | 必填 | 可直接输入；交互输入为 1–256 字符且无首尾空格。若显式查询目录且 endpoint 返回可选项，可从列表选择；查询失败、HTTP 授权拒绝或目录为空时提供离线手动输入。 |

3. 配置职责时，逐项以方向键列表绑定 API。系统按所选职责自动汇总最小必要数据类别、终审差异约束和有效回退范围；保存前显示授权摘要及配置未验证状态，并要求一次明确确认。已有用户授权原则不能自动扩大到非 AI 服务，也不能将全量数据授权静默套给每个 Provider。
4. 模型来源、生产方和协议能力仅从具备来源、版本/核验日期的可信目录按精确模型身份派生。自定义中转站返回的模型目录表示“该 endpoint 声明可见”，不证明上游真实模型、模型能力或账户权限。若无法绑定可信证据，来源/能力记为 `unknown`；配置可以保存，但不得因有名字就通过现有高暴露资格门禁。
5. 配置保存不自动发网络请求。用户可另外选择“测试连接”或“刷新模型列表”；执行前展示将访问的 endpoint、发送的合成请求字段、可能的计费和不会提交书籍正文。响应分别记录 endpoint 目录声明、请求接受/拒绝、usage 与延迟；不把目录中出现模型当作可调用或质量达标证明。

### API 选择器交互

- 对初译、知识、审阅、终审、备用等每项需要绑定 API 的职责展示同一份可用列表；菜单与 `/api` 入口共用相同 selector 组件和选择校验。
- 默认焦点在当前绑定项；方向键上下移动，Enter 确认，Esc 返回且不改变既有绑定。列表可滚动；API 数量较多时支持按名称/模型 ID 的增量筛选、Home/End 定位。若筛选后无结果，提供清除筛选和新增 API 的动作。
- 每行展示 API 名称、请求模型 ID、协议、脱敏 host、验证状态、来源资格及不兼容/未知原因。Key、credential reference、完整 URL 路径或 query 不显示。不可用项可见并说明原因，但不能确认选择。
- 没有已配置 API 时进入新增表单；没有满足职责风险/协议要求的 API 时阻止保存该绑定，说明缺少条件并允许返回编辑。保存后的 endpoint 未连通不等于结构不兼容，状态分别呈现为“配置有效/未连接验证”。
- TTY 使用 `prompt_toolkit` 的选择交互；无 TTY、依赖缺失或终端能力异常时使用编号选择，允许按数字选择，不退化为要求用户键入 API 名称。取消、EOF、Ctrl+C 不得部分替换已保存 profile。

### 配置数据与迁移边界

当前 schema v6 已为生成池 profile 保存协议标识，并保留 slot、Base URL、model ID、credential reference、来源证据、职责绑定、fallback 与 grants；当前唯一可用生成协议为 `openai-compatible-chat`。D1 能力声明存于独立的 `model-capabilities.json`，与 profile 分离并精确绑定请求 model 和 endpoint 指纹；它不等同模型目录或实测结果，也不扩展 profile schema。未获得声明/证据的能力字段为 `unknown`，不要据此自动授予高暴露资格。

v6 协议字段已贯通序列化、加载、校验、profile digest 绑定及 v1–v5 显式迁移。未来新增目录、能力或 reasoning policy 字段时，应另行扩展 schema 和迁移，不混入已完成的协议字段工作。现有 migration 保留端点、模型 ID、角色路由、fallback、grants、embedding 和凭据引用；失败时保留旧 profile 与凭据引用。embedding 字段维持独立且向后兼容。禁止手改 JSON 或通过迁移重新打印、索要旧 Key。

目录资料分三级标注：

1. `内置公开目录`：静态、带来源和日期；可补全精确匹配条目的厂商/公开能力，不证明用户渠道可调用。
2. `endpoint 声明目录`：用户触发后从配置的 Base URL 查询；只表示该服务返回的模型 ID 和字段，缓存应记录 endpoint、时间与失效状态。
3. `本地实测`：显式合成探测的请求/响应结果；仅证明当时该 endpoint 接受该请求，不证明持续可用、质量或服务政策。

本机只读 API 诊断与 API 目录刷新/连通测试必须保持为不同功能：前者不得联网或读取 Key，后者需要用户明确触发并可能访问服务、发送凭据或产生费用。

### 安全、错误和可观测性

- 保留当前 URL 安全校验和公网 HTTP 的逐 endpoint 确认；协议选择不得成为跳过 TLS/认证/data-grant 校验的旁路。
- 首次配置先完成生成职责 grant 与可选 embedding 配置，再读取生成 Key；拒绝 grant 不读取生成 Key。Key 输入前先验证表单其余字段；保存失败需维持旧 profile，清理本次写入的凭据按现有回滚边界处理，并报告非秘密错误。
- 编辑已保存 API 若更换 Base URL，必须把新地址当作新的数据接收端，重新确认按当前职责/fallback 计算的最小类别，并要求输入新 Key 或明确授权复用旧 Key。任一步拒绝都保留原 profile；模型来源标记重置为 `unknown`。
- 分类呈现字段格式错误、模型列表不支持、认证失败、权限不足、限流、服务错误、超时、协议不兼容、模型未知和旧 profile 迁移失败；错误不得回显 Key、请求头、完整敏感 URL 或小说文本。
- 模型列表超时/限流不阻止手动输入 ID；验证失败不触发自动切换 Provider，不改变已有绑定，不自动重试产生额外费用。
- 状态至少区分 `配置不完整`、`配置有效但未连接验证`、`目录已刷新`、`合成请求已接受`、`模型/能力未知`、`已禁用/不兼容`；更新时间与来源随缓存展示。
- 采集目录、连接检查和保存必须使用不同的显式动作；不得在打开向导或保存时静默对外发请求。

### 分阶段实施与验收

| 阶段 | 目标、任务与依赖 | 交付物与验收 | 风险与回退 |
| --- | --- | --- | --- |
| W0 交互/字段契约 `已实现` | 对照当前 profile v14、统一 `/api` 调用、职责和风险规则；生成协议字段自 v6 引入，支持四种协议，并保留 unknown 来源规则。标注/初译最低类别含 TM 原译对的译文授权。 | profile 字段、授权矩阵和 TUI/行模式路径与当前实现一致；模型目录声明和本地可调用能力分开；旧 profile 缺 grant 时失败关闭，不静默扩权。 | 无可信来源的模型保持 unknown；无目录时使用手动模型 ID。 |
| W1 API 键盘选择 `已实现` | 在共享 `interactive_selector.py` 中支持职责、终审、备用 API 选择，并复用统一菜单。 | 测试覆盖当前值、候选、过滤、滚动、取消、无候选和编号回退；旧 role/slot 路由契约保留。 | TUI 异常时编号回退；既有独立向导和 profile 仍可用。 |
| W2 生成协议与迁移 `已实现` | profile v6 将生成协议字段贯通序列化、profile digest、加载和运行时请求；当前支持 Chat Completions、Responses、Anthropic Messages、Google Interactions。v1–v5 经显式迁移后按 Chat 解释。 | 合成迁移测试验证路由、模型、授权、embedding、reviewer 和凭据引用；拒绝/失败不覆盖旧 profile；不支持协议拒绝。四协议的请求/响应和 pipeline route 有 loopback contract tests。 | 本地 adapter 不证明真实 endpoint 与模型兼容；streaming、tools、多模态、事件流和 Google `generateContent` 不在当前范围。 |
| W3 向导配置体验 `已实现` | 新建/编辑 API、移除、职责重绑、Key 轮换；首次新增默认来源 `unknown`，另提供按确切模型 ID 登记/清除来源证据。首次配置先授权再读取 Key；Base URL 变更视为新接收端，重新确认最小类别并要求新 Key 或显式同意复用旧 Key。 | `tests.test_api_pool` 覆盖 profile/secret-reference 失败边界、CRUD、来源证据登记/清除、迁移、授权时序、endpoint 变更 Key 确认和失败回滚；保存仍沿用现有原子 profile/vault 流程。 | 用户可能把旧 Key 授予新服务；通过明确复用确认和类别授权告知风险。拒绝任一确认或持久化失败时保留原 profile；真实 endpoint 归属/政策仍须配置者核验。 |
| W4 可选模型目录与连通验证 `已实现` | 新增 API 交互配置后及已保存 API 管理中，可分别显式选择协议专属模型目录和一次合成生成检查；两者互不隐式触发。目录可选精确请求 ID，确认后才更新设置。HTTP 授权拒绝、目录请求失败或空目录时，允许离线手动输入；首次配置只更新内存，已保存 profile 使用既有原子替换/digest/vault 路径。 | `api_pool_probe.py` 限制 JSON 响应 1 MiB、模型项展示 200 个、超时 10 秒；拒绝重定向，合成请求按选定协议映射且不重试、不展示/保存回复正文。交互输入 model ID 统一限制 1–256 字符且无首尾空格。Loopback 测试覆盖四协议目录/生成、目录故障回退、取消不变、HTTP/错误/redirect、Key 保持和目录选择。 | 目录只代表 endpoint 声明，不认证生产方或能力；合成请求可能计费且必须显式确认；查询结果不持久化；真实 endpoint 仍`未验证`。 |
| W5 平台/人工验收 `部分实现` | Windows line-mode 和键盘 TTY 已实跑；smoke 覆盖四协议配置/探测、v11 历史 profile 和职责重分配、v12 新建 profile、v13 复杂校对新建 profile、metadata M1 loopback、endpoint 编辑/Key 轮换及 v5 显式协议迁移。Linux 已增加 CI PTY smoke；Ubuntu Python 3.14 交互和真实 D-Bus 仍待验收。 | 当前 API pool/runtime/pipeline contract/Windows TTY 命令 318 项通过；协议/Gemini Decision/Embedding/RAG/评测子集 284 项通过；Windows v13 复杂校对新建 profile keyboard TTY smoke 通过。此前整仓单测和 loopback mock E2E 结果仍绑定各自记录中的 checkout/增量。 | 真实 profile/凭据、真实 endpoint、Ubuntu PTY/D-Bus 和 dirty worktree hosted CI 未验收；不把合成 TTY 冒烟或 mock E2E 解释为服务能力/翻译质量验收。 |

### 2026-11-24 已保存 API 职责重分配增量

`已实现` API 池管理菜单现在可直接重分配六项生成职责、可选终审及备用 API，不需要借助新增或移除 API。操作沿用共享选择器与既有 profile 替换/digest/vault 路径；保存前重算 grant，新增的数据类别逐项要求确认。终审共享初译/校对路由或备用 API 与主职责冲突时停止；选择取消、拒绝 grant 或拒绝最终保存均不改现有配置。

`已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：79 项通过；`py_compile scripts\configure_api_pool.py tests\test_api_pool.py` 通过。覆盖授权/最终确认拒绝、终审/备用冲突；新增 line-mode 和键盘 TUI selector 集成用例走通保存 profile 的重分配、原子替换和回读，凭据由内存后端模拟，键盘用 `prompt_toolkit` pipe input 驱动。未读取私有 profile/Key 或枚举已有 Credential Manager 条目；模块中的两个既有 Windows 平台测试仅对随机合成凭据执行写入、读取和清理。真实 endpoint 和 Provider 均未访问。

`已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py` 在 Windows `tty=true` 交互会话中实际运行：通过方向键选择重分配、Down/Enter 选择 secondary 初译 route、确认新增授权和保存、返回 API 管理菜单并退出。Harness 在临时目录创建 profile，以进程内字典模拟凭据存储，退出前重载 profile 校验 `INITIAL_MODEL=secondary`，没有触碰 Windows Credential Manager 或网络。

`已验证` API/CLI 组合回归 234 项运行、4 项平台能力跳过、0 失败；完整非 E2E 单测 1126 项运行、9 项跳过、0 失败（124.672 秒）；本机 mock E2E 7 项通过（216.292 秒，退出码 0）。E2E 输出中的 content filter 和段落错配为预期负向 fixture。

### 2026-11-24 Windows synthetic v5-to-v6 migration TTY

`已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --migrate-v5` 在 Windows TTY 中从临时 schema v5 profile 接受升级并回到 API 池管理菜单。向导显式设置 v6 Chat 协议并生成版本化备份；harness 确认备份与迁移前 profile 字节完全一致，活动 profile 为 v6，职责、fallback、grants、模型来源和 synthetic Key 均按预期保留。活动 profile 与备份使用内存 vault 分别读取凭据，profile 与备份均无明文 Key。

`已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe -q`：102 项通过（15.607 秒）；smoke harness `py_compile` 与 `git diff --check` 通过。没有访问真实用户 profile、Credential Manager、网络或 Provider；真实用户迁移仍需配置所有者在其本机审阅确认。

### 2026-11-24 Windows API 移除与职责重绑 TTY

`已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --remove-api` 在 Windows TTY 中实走管理已保存 API：移除 `main`，逐项把六项职责改绑到 `secondary`，确认新增数据类别 grant，保存并回读 profile。断言确认只保留 `secondary` API、正确的职责与最小 grant，且内存凭据库清理旧 Key、保留新 Key；profile 不含任一 synthetic Key。

`已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe -q`：102 项通过（17.795 秒），smoke harness `py_compile` 通过。只使用临时目录和进程内凭据桩，未访问 Windows Credential Manager、网络或 Provider。

### 2026-11-24 Windows API 池清空入口

`已实现` 已保存 API 池管理菜单可清除整个向导管理的 API profile、匹配的版本化迁移备份、待清理记录及其引用凭据。执行前显示清理范围并要求输入完整 `CLEAR`；拒绝后保留 profile 并返回管理菜单，成功后直接结束配置会话，不继续使用已清除的凭据。独立的非秘密模型能力 registry 保持不变。

`已实现` 清理复用 `api_pool_store.clear_profile()`：先停用活动 profile，再清理活动/备份/待处理记录引用的凭据；凭据删除失败时保留待处理状态，原有 `--clear-all` 可再次调用同一清理逻辑恢复。

`已验证` Windows TTY 执行 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --clear-all`，从临时双 API profile 实走管理菜单、滚动选择清空、输入 `CLEAR` 并退出；profile 与两条内存 synthetic Key 均已清除，能力 registry 字节不变。当前最终源码 `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：83 项通过；完整非 E2E 单测 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1130 项运行、9 项跳过、0 失败（295.476 秒）；相关 Python 文件 `py_compile` 通过。本轮未重跑 mock E2E，未访问 Credential Manager 或 Provider。

### 待确认与限制

- 当前 profile 的实际 schema、端点可用性、Key 状态及模型目录本轮均未读取/验证；实施前只读取必要的非秘密字段，Key 保持不可见。
- 合成测试覆盖 API 向导表单、保存边界、隔离的新建/保存/激活路径、临时配置续会话/Provider env 转发、保存 profile 延迟加载、共享选择器、CLI 子进程路由，以及已保存 profile 的新增、编辑、Key 轮换、移除/职责重绑、迁移和职责重分配路径；新增和职责选择使用 Windows TTY 实走，删除交互也在 Windows TTY 中重绑六项职责并验证 Key 清理。Windows TTY 还实测 42×16 导航及临时未保存配置续会话。Ubuntu Python 3.14 交互、真实 Linux D-Bus、当前 dirty worktree hosted CI 仍未验收。
- 自定义/中转端点是否提供标准模型列表 API、是否能提供稳定的模型生产方映射、各模型上下文/推理能力与费用信息均未知。没有来源的元数据只能保持未知。
- 具体启用 Responses、Anthropic Messages、Gemini 生成适配器的顺序取决于协议 adapter 实施与端点合约测试；本计划不承诺同时交付所有协议。
- v6 协议字段已从配置到请求构造端到端贯通；未来目录、能力或 reasoning policy 等新字段须在实现前定义 profile 迁移和兼容行为。

W0–W4 在当前 checkout 均有本地实现；W4 的 HTTP 合约与手动失败回退仅用 loopback/synthetic fixture 验证，未访问真实 endpoint，模型目录/能力与服务兼容性仍`未验证`。交互 model ID 长度约束只应用于向导录入，不改 legacy profile schema。W5 因 Ubuntu 交互、真实 D-Bus 和当前 dirty worktree hosted CI 未验收而保持`部分实现`。以上状态不代表本机 profile 已迁移、真实 endpoint 可用或 Provider 能力/质量已确认。
