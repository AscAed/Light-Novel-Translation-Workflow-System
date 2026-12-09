# 模型与 API 配置

本页描述本地配置边界，不证明任何外部 endpoint 当前可用。profile schema 和请求行为以 `api_pool.py`、`api_pool_store.py`、`api_pool_runtime.py`、`credential_store.py` 及测试为准。

## 配置路径

- `scripts/configure_api_pool.py` 管理本地 API profile；profile 数据结构和兼容迁移由 `api_pool.py` 校验。
- `api_pool_store.py` 负责本地 profile 持久化；`credential_store.py` 通过操作系统凭据设施处理密钥。不要把密钥写入 profile、仓库或 `.env.example`。
- `api_pool_runtime.py` 根据明确的职责 binding、endpoint、协议和能力记录构造运行时 route。
- `.env.example` 仅说明变量名和默认关闭的授权策略。`PROVIDER_DATA_POLICY` 默认 `{}`，表示不授权外发数据。
- `TRANSLATORAI_API_PROFILE_PATH` 可用于指定 profile 路径；不要把指向真实私有 profile 的值写入 tracked 配置。

## 请求门禁

一次外部请求至少要核对：

1. 当前工作流、route、请求模型、endpoint 和协议与 profile binding 一致。
2. 模型来源/能力证据满足该职责要求；未知来源按运行时规则处理。
3. 本次将发送的数据类别已由 `PROVIDER_DATA_POLICY` 明确授权。
4. 传输方式、项目数据范围、预算和用户对该请求的单独授权均已确认。

传输同意不能替代数据授权。模型目录匹配不证明中转服务实际使用该上游模型。未知请求状态不得自动重发；先按对应工作流的 intent/checkpoint 流程对账。

## 当前限制

- `已实现` profile 支持按职责配置 endpoint、协议、来源和数据类别；请求适配覆盖 Chat Completions、Responses、Anthropic Messages 与 Google Interactions 文本/结构化 JSON 路径。
- `未实现` 当前适配器不覆盖 streaming、tools、多模态生成和事件流。
- `已验证（2026-12-09 固定合成探测）` 已对现有 JYQF 与 JOJO route 发出六次仅含固定合成提示的真实 HTTPS 请求；JYQF 有截断/客户端超时，JOJO 的 Responses 路径返回 HTTP 404。未取得成功完整响应或 usage。超时请求是否在服务端执行及是否计费仍未知；本结果不验证作品内容授权、服务持续可用性、质量或实际计费条件。
- `未验证` Provider 账户、route 的最终接收方/上游映射、限额、实际费用与模型质量仍未知。
- `未验证` 真实凭据与用户 profile 不属于本次审计读取范围。
- profile 配置向导、官方模型目录和离线 capability 记录是不同证据层；只有实际 route 和运行时合同测试能说明本地适配行为，不能据此声称外部服务兼容。

## 2026-12-09 官方资料交叉核对

本节只核对公开产品资料与本机已记录的模型/能力字段；诊断仅读取 profile 中的 endpoint 配置并作脱敏分类，不连接该 endpoint 或读取凭据。

- 项目 secret-free API diagnostics 将 `KNOWLEDGE_MODEL`、`KNOWLEDGE_REVIEW_MODEL` 和 `FINAL_REVIEW_MODEL` 的配置目标分类为 `custom_or_intermediary_host`；均非 Google/OpenAI 官方主机域名。诊断只在内存中解析目标 host 并输出类别，没有打印 host、完整 URL、路径、查询参数或凭据，也没有网络请求。此结果证明本机配置指向自定义/中转主机；不证明该服务的实际供应商、最终数据接收方或上游模型。
- [Google Gemini 3.6 Flash 官方模型资料](https://docs.cloud.google.com/gemini/platform/models/gemini/3-6-flash)列出模型 ID `gemini-3.6-flash`、1,048,576 context、65,536 最大输出，并支持 Chat Completions；数值与本地 JYQF capability 登记相符。该相符不证明 JYQF endpoint 实际转发至 Google，也不证明代理端采用相同上限。
- 同一 Google Cloud Gemini Platform 页面称：新建或不活跃项目自 2026-11-19 起不能使用 Gemini 3.6 Flash，既有活跃项目在 2027-01-28 永久停用前可继续访问；页面脚注同时说明 Gemini API 可能在该日期之后继续提供，且 Gemini API 不属于 Google Cloud、适用不同条款。因此本地 route 的产品归属、上游供应商、项目活跃状态和连续性均须由配置所有者确认，不能仅依据模型名推断 route 会在 2027-01-28 停止。
- [Gemini Developer API 价格表](https://ai.google.dev/gemini-api/docs/pricing/)将 Free Tier 标为内容可用于改进产品，Paid Tier 标为不用于改进产品。若 `pool-Gemini-3.6-Flash-JYQF-pg-Gemini-Free` 确实使用 Google Gemini API Free Tier，则原创正文和提示内容的处理条件可能与项目所需不同；但该本地 slot 名称不是接收方、计费账户或数据处理条款证据。配置所有者须确认真实 endpoint、最终上游、Free/Paid/其他计费层及其数据使用条款，并确认对本作品外发具有权限，之后才可决定是否调用。
- Google Gemini Developer API 价格页显示 Gemini 3.6 Flash Standard 付费输入/输出价格分别为每百万 token `$0.75`/`$3.75`，至 2026-12-31；自 2027-01-01 为 `$1.50`/`$7.50`。这只是直连 Google 对应价格层的公开参考；本地端点、账户/促销、近似 tokenizer、输出 token 数及重试费用均未知，不能据此填入项目实际费率或账单。用户已决定不设金额预算上限。
- 本机 JYQF tokenizer 是基于 `gemini-3.5-flash` 的 approximate 登记；Google Gemini 3.6 Flash 官方模型说明称其 token efficiency 相比 3.5 有改进。官方页没有证明本地 tokenizer 文件适配 3.6，因此本地 29,895 token 预检值仍是粗略计划数据。实际接收方也未核实前，不应使用该值推断费用或远端请求可通过。
- [OpenAI 对 GPT-6.1 Terra 的官方公告](https://openai.com/index/introducing-gpt-6-1-terra/)确认模型可通过 OpenAI API 以 `gpt-6.1-terra` 调用，Standard API 价格为每百万 input `$1`、cached input `$0.05`、output `$5`。这只给 direct OpenAI API 一个公开参照；不能据此识别 JOJO 的 endpoint、上游、缓存命中或计费层，实际接收方和账单费率仍未知。JOJO profile 来源声明日期晚于当前审查日，仍须配置所有者核实。

### 当前决定门槛

在任何试点内容请求之前，负责人应基于本机实际 profile 和自定义/中转服务的合同或控制台确认：最终由谁接收并处理数据、各自上游模型及计费层、免费层是否会用于产品改进或人工审查、模型停用/可用性路径、类别 grants 的授权依据，以及实际费率或账单读取方式。金额 cap 按用户决定不设置；这不替代上述数据处理与授权确认。

## 固定合成探测验收

| 步骤 | 输入与操作 | 验收证据 |
| --- | --- | --- |
| 本地准备 | 核对已有 route 别名、协议及模型。`--probe-saved` 使用单个已保存的 HTTPS route，提示确认后读取与同一份 profile 摘要绑定的凭据。 | 构包、响应解析、取消、配置变更及拒绝任意请求体由 `tests/test_api_pool_probe.py` 覆盖。 |
| 固定探测 | 负责人于 2026-12-09 指定现有 API。程序内固定请求，单次命令发起一次请求。重定向直接拒绝。 | 已对 JYQF/JOJO 发出六次请求：JYQF 有不完整响应和超时，JOJO 返回 HTTP 404；未取得成功完整响应或 usage。实际结果见[开发与验证](development.md#2026-12-09-api-路线复验)。 |
| API L2 校准 | `计划` 首次连通后运行合成 development 包。冻结评审规则和模型参数后才评独立留出集。 | API 请求只含当前 split packet，不得带 answer key；留出金标须独立核验并隔离。报告严重问题召回、正常样本误报、放弃率和格式维度。当前仓库内通用 key 含 held-out 标签且可见，不能作为隔离留出金标。使用实际作品前完成首次外发审核和类别授权。 |

命令为 `.venv\Scripts\python.exe scripts\configure_api_pool.py --probe-saved <API 标识>`。输出只含用量、耗时、固定应答匹配或错误分类。现有配置菜单和生产工作流仍使用原发送门禁。超时后先核对服务端状态，避免重复请求。真实内容资格见[路线图](roadmap.md#下一步小批次推进)。

## API L2 资格评测契约（计划）

本节是 S3 的实现边界草案，不表示评测器、数据集资格或 API route 已就绪。

- `部分实现（S3a 本地 development 工具）` `api_l2_evaluation.py` 提供无网络的单案例请求对象构造、评审 JSON/schema 与 paragraph anchor 校验、development key 评分；版本化 result schema `translatorai.api-l2-reviewer-result.development.v1` 包含正式 reviewer 的 3 个 stage verdict、8 个 publication check verdict 和 optimization potential 字段；报告提供各 verdict 的描述性计数。`scripts/evaluate_api_l2_synthetic.py` 仅接受 `--split development`。packet/key 各自必须含 development schema 与 split tag。该模块不调用 Provider、不读取 profile/credentials、不写正式 review decision、不发布，报告固定 `qualification_claim_allowed: false`。
- 现有六条 development 标签仅用于实现/评分器联调，未经独立评审核验；仅 5 个正例和 1 个 clean case，不足以估计稳定的误报率或冻结任何门槛。维度/阶段映射覆盖 provisional fidelity 与 format 例子，未覆盖完整 fluency/style、terminology、character voice、continuity、readability 或 sensitive-content 审核面向。严重度定义沿用[项目评测计划](translation-system-evaluation-plan.md#评分与通过门槛)的初始工作定义，仍须由质量负责人核定；当前 development key 没有 `severe` 标签，因此 severe recall 报告为 `null`。没有冻结资格阈值、独立 held-out key 或 API 生成结果。不能把本地自评分数用于模型资格或生产决策。
- **隔离入口**：新增只读合成评测入口，输入只能是明确选择的 synthetic development packet 和评测配置；不得接收 run、真实作品路径、正式 review chain 或 publish 目标。入口只返回/保存资格报告，不写正式审核决定、不触发返工或发布。现有 `review_translation_candidate` 不满足此边界。
- **可复用的本地合同**：`ai_translation_review.py` 已有严格 JSON 解析、固定字段校验、stage verdict、optimization potential、publication checks、注册 issue code、段落索引证据及字节上限；assessment identity 绑定 source、candidate、policy 和 route 摘要。这些是可参考的解析/结构约束，不是已批准的 API L2 rubric，也不代表其正式审核结论可用于资格评分。
- **当前 taxonomy 映射与覆盖缺口**：S3a 的 `dimension_review_target` 明确区分 review stage 和 publication check，仍是适配开发标签的 provisional mapping。

  | 本地 development 标签维度 | 暂定目标 | 当前覆盖 |
  | --- | --- | --- |
  | `semantic_fidelity` | `stage:fidelity` | 有 1 个 major seed；无 severe seed |
  | `omission` | `stage:fidelity` | 有 1 个 major seed |
  | `title` | `stage:fidelity` | 有 1 个 major seed |
  | `paragraphs` | `check:format` | 有 1 个 minor seed |
  | `ruby` | `check:format` | 有 1 个 minor seed |

  当前正式 reviewer 源码登记 3 个阶段（`fidelity`、`fluency`、`style`）和 8 个 publication checks（`fidelity`、`completeness`、`terminology`、`character_voice`、`continuity`、`readability`、`format`、`sensitive_content`）。API request/result schema 已结构化包含所有 verdict keys；provisional finding mapping 仍只覆盖 `stage:fidelity` 和 `check:format`，未覆盖 `stage:fluency`、`stage:style`、`check:fidelity`、`check:completeness`、`check:terminology`、`check:character_voice`、`check:continuity`、`check:readability`、`check:sensitive_content`。现有 seed key 没有 verdict labels，所以报告只计数，不计算 verdict 准确率。尚未实现 optimization convergence、置信度/低置信弃权、完整错误类型 taxonomy、每千日文字符严重度统计及人工仲裁一致性。不能由未覆盖维度推断通过。
- **finding taxonomy 决策（已选择方案 B；具体 taxonomy 待质量验收）**：负责人选择建立独立版本化 API L2 taxonomy。正式生产 review policy 是运行方可选提供的策略登记表；源码校验 code 格式及其允许的 `fidelity`/`fluency`/`style` stages，但不赋予全项目固定语义，也不包含 severity 或 publication-check 映射。它可绑定一次正式 review run，不足以直接充当跨 API route 的比较基准。备选项记录如下：

  | 方案 | 做法 | 优点 | 代价与限制 |
  | --- | --- | --- | --- |
  | A. 复用运行方 policy | 每个 development/route 明确冻结一份 policy，并将评测 finding code 绑定到其摘要 | 最大程度复用正式 reviewer 和现有策略校验 | 不同 run 的 policy 可能不同；必须额外定义跨版本映射，才能比较 route 与长期结果 |
  | B. 建立 API L2 版本化 taxonomy | 单独定义稳定 finding codes、severity、stage/check 目标及版本；将 production policy codes 映射进来 | development、held-out 和 route 间可使用同一标签合同 | 需要质量负责人审定定义、边界案例、冲突与版本迁移；不能由现有 6 条 seed 自动推导 |
  | C. 保持临时维度 | 继续使用当前 5 个 dimension 和 provisional mapping，只作 parser/scorer 开发 | 不引入未批准的质量定义 | 覆盖不足，不能据此宣称完整 API L2 qualification |

  **已决定 B**：资格评测需要跨样本、route 和冻结版本使用可比的标签。已提出版本化 taxonomy 的 code、severity、定义、stage/check 映射和边界案例，见下方草案链接；待质量负责人核定。核定前不把临时维度或现有 seed labels 称为金标，`qualification_claim_allowed` 继续为 `false`。taxonomy 方案选择不等于 rubric、标签或阈值已批准。

  已形成[API L2 finding taxonomy v1 草案](evaluation/api-l2-finding-taxonomy-v1-draft.md)。其中 codes 与 target mappings 均为待核准提案，未接入 evaluator 或现有结果合同。
- **非独立的双评**：正式 reviewer 当前用同一个 `UnifiedAgent` 实例、同一模型配置与 route fingerprint 发起两次 assessment；第二次提示为 fresh adversarial review。两次输出可用于检查重复性或提示敏感性，不能描述为两个独立 reviewer、独立模型或独立 route。API 资格报告应显式记录这一设计。
- **答案隔离**：API 请求仅含当前 split 的无标签 packet、固定 reviewer 指令和 rubric；禁止携带任何 answer key、held-out 标签、参考译文、reviewer-only 内容或其他 split 的答案。请求/错误/遥测中不得记录秘密或无关作品文本。当前仓库可见的通用 `answer-key.json` 含 held-out 标签且未独立验证，不得作为确认性 held-out 金标。
- **当前 development 正例检出率**按至少有一个 finding 精确匹配种子标签的正例数除以全部有标签 finding 的正例数。匹配沿用 `dimension`、`severity` 和 `anchor` 三元组。只报告无关 finding、弃权或缺少结果的正例均算未检出。
- **结果与评分**：先对输出执行本地严格 schema 与 paragraph-index 校验，再使用独立保管的标签计算 severe/major/minor recall、正常样本误报、弃权率及格式有效率。没有某严重度金标时输出 `null`，不得视作零漏报。clean-case 假阳性率只以有 `reviewed` 结果的 clean cases 为分母；缺失和弃权数量单列，避免把未评样本计作无误报。项目现有评测计划要求严重错误为零是样本必要条件；主要/次要上限仍需 development 校准并在 held-out 前冻结。当前评测器尚无 stage 全覆盖、inconclusive verdict 或资格阈值，结果不用于 pass/fail。评测器须检测重复/缺失 case、标签集合不匹配和评测后数据变更；先在 development 上冻结 schema、prompt、模型参数、route 身份与阈值，再由独立评审者确认 held-out 标签并只执行一次确认性评估。
- **资格不得自动授权生产**：API reviewer qualification 只说明固定评测集与固定 route/configuration 上的评测结果。正式接入生产仍依赖 S2 的首次外发审查、接收方与类别授权、bundle/payload-bound 许可、失败升级规则及正式门禁设计；当前拒绝式门禁保持有效。

### Held-out 隔离设计边界（未实现）

- 当前 Gemini calibration 的 held-out packet 与含 held-out 标签的通用 `answer-key.json` 都在仓库可见；这些不能作为确认性 L2 金标。本轮只把 `local_l2` development packet/key 标成 `split=development`，没有新建或声称拥有独立 held-out 数据。
- 候选流程：质量负责人先冻结 development rubric、prompt/schema、route/model 参数和资格门槛；独立双语标签者只接收 held-out packet，不接触模型输出与 development 讨论；独立保管人审核分歧并保存 key 于仓库和 API client 均不可读的位置。API 请求构造器只读已冻结 packet，评分阶段在模型结果锁定后才由单独 evaluator 读取 key。
- 一次性确认记录须绑定 development freeze、packet/key/result hashes、route/configuration identity 和运行时间；held-out 输入/输出变化、重复运行或配置不符均拒绝复用同一确认机会。可参考 `tm_decision_trial.py`、`tm_embedding_trial.py` 的 split/freeze/checkpoint 代码作为本地状态机模式，但它们不提供独立保管、OS 访问控制或 reviewer 身份证明。
- `未实现/待确认` 仓库外保管人、访问边界、一次性执行记录的恢复/备份策略、独立标签资源及 rubric 负责人均未指定。若无法证明答案键与 API client/reviewer 访问隔离，held-out 结果只能标为探索性，不得宣称确认性资格。

### 可执行阶段与停止条件

1. **S3a 本地契约**：`部分实现` 已有 development-only parser/scorer 与 schema 负例；方案 B 已选，待核准草案见[API L2 taxonomy v1](evaluation/api-l2-finding-taxonomy-v1-draft.md)。下一步由质量负责人核定定义、severity rubric、stage/check mapping 和边界案例。严重度 recall 缺少 severe 标签的维度显示为 `null`。资格阈值及 coverage 要在 development 上预登记后再冻结；当前工具只证明本地接口可解析和计分，不调用 API。
2. **S3b route 准入**：先完成 S1 的 JYQF timeout 服务端状态/usage 对账及 JOJO endpoint/protocol 核实；再由配置所有者确认实际接收方、上游、类别 grant、数据使用条件和合成评测许可。任何条件不明都停止外部评测。
3. **S3c development 校准**：仅在 S3b 完成后，以获准 route 发送 development packet；每个 API 请求记录不含正文的 route/config 摘要、case ID、prompt/schema 版本、响应完整性和可得 usage。依据开发结果调整后重新冻结所有参数；不得据 development 成绩宣称资格。
4. **S3d held-out 确认**：由独立评审者验证标签，置于不被 API client/提示构造器读取的位置；冻结的评测器只加载 packet，结果评分阶段才读取金标。检查独立记录、输入摘要、一次性运行标记和 route/config 一致性后，才生成限定范围的资格报告。

S3a 的实现不依赖 API route，可先推进；S3b–S3d 受外部 route 与授权条件阻塞。用户已选择“用现有的” API，JYQF/JOJO 是已尝试的现有 route；此选择不等于确认其协议可用、实际接收方或评测数据授权，也不允许重试未知状态的请求。

详细审核策略见[安全记录](security-notes.md)、[知识库治理](knowledge-governance.md)和[翻译流程](translation-workflow.md)。
