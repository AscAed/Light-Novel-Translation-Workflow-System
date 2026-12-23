# 模型与 API 配置

## 2026-12-23 API L2 centralized config checkpoint

- `历史 calibration` 2026-12-23 packet v3 calibration 的 anchor 合同缺陷及后续获批 v4 run2 结果见[开发记录](development.md#2026-12-23-api-l2-calibration)；run2 reviewer 3/4 sidecars 有效，第 4 个响应被拒且未保存，9 个 intent 均消耗、不得重放。失败字段未知，不推断 route 故障。
- `已实现/已验证（本地）` Adjudication request/result v4 将每个 case 的 `allowed_anchors` 位置 token 放进摘要绑定请求；动态 schema 以 case ID + `anyOf` enum 分支绑定 anchor。Reviewer partial-sidecar recovery 与最终 key create-race recovery 已修复。Finding-code coverage 方案 A 已实现；当前十模块 synthetic/loopback 定向回归 391 项通过（39.961 秒），未读取凭据或发真实 API 请求。
- `已完成（离线计划）` [qualification sample plan v1](evaluation/api-l2-qualification-sample-plan-v1.md) 已规定 118–156 独立 unit 规划范围、十类 code 覆盖、context 证据和 scorer 重算合同。仍未生成资格材料；任何新 API 批次须另行明确批准并使用新的 packet ID/output directory/intents，不扩大现有 grants 或发送真实作品内容。
- `已实现` `translatorai.api-l2-evaluation-config.v3` 汇总四阶段 API Pool route、prompt digest、request/result schema、parameters、policy/taxonomy digest、severity/clean sample plan、taxonomy v1 全 finding-code 最低覆盖数和 exact-bound qualification rules。`build_frozen_evaluation_config()` 从当前非秘密 `INITIAL_MODEL`/`FINAL_REVIEW_MODEL` route metadata 构建并调用严格 validator，不读取或输出凭据、不发 API 请求。
- `历史验证（config builder checkpoint）` runner 25 项、held-out/runner/route-report/receipt 四模块 74 项通过；该计数属于早期实现检查，不是当前回归总数。后续 runner 41 项、十模块 synthetic/loopback 391 项通过的记录见[开发与验证](development.md#2026-12-23-adjudicator-key-create-race-recovery)。Generation route、prompt 和非法参数 drift 在发送前 fail-closed。当前 builder 默认 `temperature=0`、`max_output_tokens=4096`；真实 qualification 前仍需明确并记录最终参数。
- `历史快照（当前不兼容）` `scratch/api-l2/api-l2-evaluation-config-v4-20261223.json` 的已记录摘要仍与本地文件一致（`6161cb64593ab1c9b317b476571256d4d38e9d73a9c199b0ec4787a50f089ba6`），但文件顶层实际为 config schema v2；当前代码的 v3 strict validator 拒绝它。文件名 v4 对应 adjudication request/result contract，不代表 config schema。较新的 `api-l2-qualification-plan-v1-20261223.json` 为 config schema v3 且通过当前 validator，但只作为 planning snapshot 保留，尚未确认为 qualification-specific frozen artifact。此核验只读本地文件，没有读取 profile 或凭据。
- `未完成` builder 不是 route qualification receipt，也不代表真实 route 已合格。获批 calibration 的 reviewer 仅 3/4 sidecars 有效，第 4 个响应被严格拒绝且字段未知；9 个 intents 已消耗且不得重放。仍缺 qualification-specific frozen artifact、足量独立 packet v3/key/完整 reviewer results、一次性 exact-bounds qualification 和 production workflow issuer；API-only、现有 grants、AI adjudication 与生产 fail-closed 边界保持不变。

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
4. 传输方式、项目数据范围和预算符合已批准工作流；通过实现后的单次 permit 与当前 run/route/payload 绑定，不将 API Pool grant 扩大到其它服务或类别。

传输同意不能替代数据授权。模型目录匹配不证明中转服务实际使用该上游模型。未知请求状态不得自动重发；先按对应工作流的 intent/checkpoint 流程对账。

## 当前限制

- `已实现` profile 支持按职责配置 endpoint、协议、来源和数据类别；请求适配覆盖 Chat Completions、Responses、Anthropic Messages 与 Google Interactions 文本/结构化 JSON 路径。
- `未实现` 当前适配器不覆盖 streaming、tools、多模态生成和事件流。
- `已验证（2026-12-09 固定合成探测）` 已对现有 JYQF 与 JOJO route 发出六次仅含固定合成提示的真实 HTTPS 请求；JYQF 有截断/客户端超时，JOJO 的 Responses 路径返回 HTTP 404。未取得成功完整响应或 usage。超时请求是否在服务端执行及是否计费仍未知；本结果不验证作品内容授权、服务持续可用性、质量或实际计费条件。
- `部分验证（API 行为，2026-12-12）` 代理 TCP/TLS 已验证；通过现有 API Pool grants 和一次性 permit 对两个已配置 role 各发送一个固定 synthetic-only 请求，关闭重试。JOJO reviewer 响应通过严格结构校验；JYQF adjudicator 返回 `ApiProtocolResponseError`，没有协议有效结果且未重试。它们不构成 held-out 评测或 route qualification。用户不要求调查中转内部上游、最终转发商或历史 usage；不重放已消耗 intent。详情见[synthetic API route capability check](development.md#2026-12-12-synthetic-api-route-capability-check)。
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

当前范围不要求调查中转服务内部上游、最终转发商或历史请求账务。2026-12-12 验证包括配置 origin 的 TCP/TLS，以及两个 role 各一次 synthetic-only API 调用：只有 JOJO reviewer 获得协议有效响应；JYQF adjudicator 尚无协议有效响应。该结果不证明质量或 route qualification。真实内容请求仍受生产 permit issuer、route-specific API L2 qualification、bundle-bound reviewed full-book Knowledge 和现有 workflow validators 控制；这些条件未满足时继续 fail-closed。数据类别沿用已批准的 API Pool grants，不扩展类别；金额 cap 按用户决定不设置。

## 固定合成探测验收

| 步骤 | 输入与操作 | 验收证据 |
| --- | --- | --- |
| 本地准备 | 核对已有 route 别名、协议及模型。`--probe-saved` 使用单个已保存的 HTTPS route，提示确认后读取与同一份 profile 摘要绑定的凭据。 | 构包、响应解析、取消、配置变更及拒绝任意请求体由 `tests/test_api_pool_probe.py` 覆盖。 |
| 固定探测 | 负责人于 2026-12-09 指定现有 API。程序内固定请求，单次命令发起一次请求。重定向直接拒绝。 | 2026-12-09 历史六次请求中，JYQF 有不完整响应和超时，JOJO 返回 HTTP 404；2026-12-10 对 JOJO 再发一次固定 synthetic probe，返回 HTTP 502，未报告 usage。没有成功完整响应。当前 route 状态见[API Pool 快照](development.md#2026-12-10-current-api-pool-snapshot)，历史探测见[开发与验证](development.md#2026-12-09-api-路线复验)。 |
| API L2 校准 | `部分完成` 2026-12-23 获批 v4 synthetic calibration 已完成 2-unit generation、whole-packet audit、blind key strict validation；reviewer 4 个 case 中 3 个有效 sidecar 保存，1 个响应被拒且未保存。 | 9 个 `sent_unknown` intents 已消耗且不重放；无完整 reviewer result、aggregate、summary 或 qualification。失败字段未知。确认性 held-out 仍需 qualification-specific frozen config、足量独立 units、完整 reviewer results 与 one-shot exact-bounds score；任何新 API batch 另行明确授权并使用 fresh artifacts/intents。详见[校准记录](development.md#2026-12-23-api-l2-calibration)。 |

命令为 `.venv\Scripts\python.exe scripts\configure_api_pool.py --probe-saved <API 标识>`。输出只含用量、耗时、固定应答匹配或错误分类。现有配置菜单和生产工作流仍使用原发送门禁。超时后先核对服务端状态，避免重复请求。真实内容资格见[路线图](roadmap.md#下一步小批次推进)。

## API L2 资格评测契约（计划）

### 2026-12-12 Route receipt 与 S2 issuer 前置

- `已选择` route-bound qualification receipt A：版本化 JSON + strict revalidation，独立于 S2 permit A。未签名 JSON 可由本地用户或同用户进程一并改写；此格式不提供真实性认证或旧状态回滚保护。
- `已实现` `api_route_qualification.py` 提供 `translatorai.api-route-qualification-receipt.v3` loader，检查 exact fields/schema、digest 格式、qualified state、UTC validity，以及当前 provider/endpoint/protocol/model/profile/grants/policy binding，并绑定 independence audit digest。`issue_production_api_outbound_permit()` 在 intent 写入前拒绝缺失或不匹配的 prerequisite。
- `已实现（离线汇总合同）` `api_route_qualification.py` 从 `translatorai.api-l2-held-out-evaluation.v3` 汇总生成 route-bound report v3，严格重验 exact-binomial severity/clean bounds、十个 code 的 unit counts 和描述性 recall，以及 route/policy/taxonomy/evaluation-config/packet/key/audit/results binding。逐 code recall 不增加统计 pass gate；`api_l2_evaluation.py` 仍只产生 development report。
- `已验证（2026-12-12 receipt/issuer）` 六模块 synthetic runner 275 项通过（18.944 秒），其中新增 9 项 receipt/issuer 合同测试。Receipt fixture 仅为合成输入。
- `已验证（2026-12-12 report v1）` `tests.test_api_route_qualification_report` 12 项通过；8 个相关模块合并定向回归 307 项通过。合成 confidence-bound 数值与闭式/手算预期匹配，development report v4、绑定漂移、篡改与 malformed JSON 均拒绝。全量单测 1,924 项中 1,911 项成功、11 项跳过、2 项因 Windows Credential Manager 错误码 1312 报错；详见[开发验证](development.md#2026-12-12-api-l2-route-qualification-report-v1)。
- `部分实现/未完成` API Pool route-bound reviewer/adjudicator caller 已实现，且只由 loopback mock 覆盖；真实 API execution、实际 held-out data/key、OS 级隔离、真实 qualification 和 qualified report 到 receipt 的 production issuer/workflow 接线仍未完成。测试构造的合格计数不构成 route evidence；生产门禁继续 fail-closed。
- `实施限制` prerequisite issuer 接收调用方经现有 validators 得到的绑定值，并检查其与 request binding 一致；它尚未自行加载 run、approval、profile 文件，也没有生产 workflow 调用点。

### 2026-12-12 held-out scorer contract

- `已实现（离线合同与 API Pool caller）` `api_l2_held_out.py` 定义 evaluation config、held-out packet/key、route reviewer request/result、results lock、consumption marker 和 versioned aggregate；`api_l2_held_out_runner.py` 提供 route-bound reviewer 与独立 adjudicator caller。Reviewer request 不带 unit assignment、key、label 或 adjudication note；adjudicator request 只带当前独立 unit，不包含 reviewer results 或 answer key。
- `已实现（严格绑定）` Reviewer result 精确绑定 case、request、prompt、evaluation config、route、policy 和 taxonomy digests。Adjudication request/result v2 绑定 packet/unit/prompt/config/route/policy/taxonomy 与 canonical request digest；held-out key v2 记录 prompt/config/request-set 与 per-unit request digests。Reviewer 和 adjudicator route 都必须声明 `source_text` 与 `translation_text` grants。
- `已验证（loopback mock）` `tests.test_api_l2_held_out_runner` 覆盖缺 grant/route 不匹配拒绝、response request digest 不匹配、permit replay、并发时每 case/unit 至多发送一次，以及 `os._exit` 后恢复拒绝重发。它不证明真实 API path/auth/model 或 route qualification。
- `已实现（一次性与恢复）` 先严格锁定完整 reviewer-results artifact，再排他写入绑定 packet/config/route/policy/results 的消费 marker，然后才读取 key。Scorer 按 unit 计 missing、abstention、mapped-verdict mismatch、severity detection 和 clean false positives。Aggregate create-only 持久化；写入后崩溃可在不重新读取 key 时恢复。marker 写入后、aggregate 保存前崩溃会消费该次机会并拒绝重跑。
- `信任边界` 这些是本地 unsigned JSON 合同和同目录 create-only 状态；不证明 AI 实际生成/盲态、API route 实际使用、OS 级 key 隔离或同用户未篡改，也不防本地状态 rollback。不能据此签发生产 receipt。

### 2026-12-10 当前状态

- `部分实现` S3a taxonomy v1、AI-adjudicated synthetic development labels、result schema v4、answer-key schema v3、report schema v4 与 stage/check verdict scorer 已实现。Key 绑定规范化 packet 内容摘要；每条 result 绑定 case 与完整 reviewer request 内容摘要（含 prompt、rubric、taxonomy、schema 和 case）。摘要不是签名，不绑定 provider/route/model 身份。代码只处理本地 development packet/key/result，不调用 Provider，`qualification_claim_allowed` 固定为 `false`。
- `已批准/已核对` 用户决定复用现有 API Pool grants 作为数据类别授权；2026-12-10 secret-free diagnostics 观察到 2 条 Provider grant 记录，均含 `source_text`、`translation_text`、`book_knowledge`。Taxonomy、development labels、资格 thresholds 和质量 adjudication/验收由 AI 按用户指示负责。API 发送与 reviewer gate 的实施方向已批准；这不表示资格门槛已满足或生产 gate 已开放。
- `部分实现` 用户已选择 S2 permit A；`api_outbound_permit.py` 实现进程内一次性 permit、binding 与 durable pre-send intent，`outbound_content_safety.py` 的共享 network gate 消费 permit。尚无 workflow issuer 调用点；生产内容预检、API L2 reviewer 与 publication guard 继续 fail-closed。API L2 真实评测、held-out 隔离评测与可用的 route-qualified receipt 未完成。
- `范围边界` 用户要求调用已配置的 API Pool 中转 API，并明确不需调查中转内部上游或历史请求账务。当前只需按本机连接、现有 route/profile/grants 和 API 请求/响应合同验证；不把中转内部调查或历史 usage 对账列为当前门槛，也不重放未知状态 intent。
- `历史下一步（截至 2026-12-10）` 先选 receipt 信任格式，再定义 loader 和 prerequisite denial tests；后续用户于 2026-12-12 选择 A 并完成对应实现与合成验证。当前状态见上方 2026-12-12 小节。

### 2026-12-09 历史提案快照

以下内容记录 API taxonomy 审定前的旧提案与实现快照；其“待质量负责人核准”“维度映射未覆盖”等状态已被 2026-12-10 当前状态和[taxonomy v1](evaluation/api-l2-finding-taxonomy-v1.md)取代。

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
- **finding taxonomy 决策（方案 B 已实施并冻结 v1；route qualification 尚未完成）**：负责人选择建立独立版本化 API L2 taxonomy。正式生产 review policy 是运行方可选提供的策略登记表；源码校验 code 格式及其允许的 `fidelity`/`fluency`/`style` stages，但不赋予全项目固定语义，也不包含 severity 或 publication-check 映射。它可绑定一次正式 review run，不足以直接充当跨 API route 的比较基准。备选项记录如下：

  | 方案 | 做法 | 优点 | 代价与限制 |
  | --- | --- | --- | --- |
  | A. 复用运行方 policy | 每个 development/route 明确冻结一份 policy，并将评测 finding code 绑定到其摘要 | 最大程度复用正式 reviewer 和现有策略校验 | 不同 run 的 policy 可能不同；必须额外定义跨版本映射，才能比较 route 与长期结果 |
  | B. 建立 API L2 版本化 taxonomy | 单独定义稳定 finding codes、severity、stage/check 目标及版本；将 production policy codes 映射进来 | development、held-out 和 route 间可使用同一标签合同 | 需要明确定义边界案例、冲突与版本迁移；不能由现有 6 条 seed 自动推导 |
  | C. 保持临时维度 | 继续使用当前 5 个 dimension 和 provisional mapping，只作 parser/scorer 开发 | 不引入未批准的质量定义 | 覆盖不足，不能据此宣称完整 API L2 qualification |

  **已决定并实施 B**：资格评测使用跨样本、route 和冻结版本可比较的版本化标签。Code、severity、定义、stage/check 映射、边界规则、当前 12-case development labels/verdicts 与预登记阈值均由 Codex AI 按用户指示裁定；其中最初六例是历史 seed，另六例后来加入，见[API L2 taxonomy v1](evaluation/api-l2-finding-taxonomy-v1.md)。这些 AI 标签不是人工审核 gold，也不是 API reviewer 的 qualification evidence；development report 仍固定 `qualification_claim_allowed=false`。

  历史草案已由实施文档与 evaluator 合同取代，见[已 supersede 的草案记录](evaluation/api-l2-finding-taxonomy-v1-draft.md)。
- **非独立的双评**：正式 reviewer 当前用同一个 `UnifiedAgent` 实例、同一模型配置与 route fingerprint 发起两次 assessment；第二次提示为 fresh adversarial review。两次输出可用于检查重复性或提示敏感性，不能描述为两个独立 reviewer、独立模型或独立 route。API 资格报告应显式记录这一设计。
- **答案隔离**：被测 API reviewer 请求仅含当前 split 的无标签 packet、固定 reviewer 指令和 rubric；禁止携带任何 answer key、held-out adjudication、参考译文、reviewer-only 内容或其他 split 的答案。请求/错误/遥测中不得记录秘密或无关作品文本。当前仓库可见的通用 `answer-key.json` 含 held-out 标签，不得作为隔离 held-out key。
- **当前 development 正例检出率**按至少有一个 finding 精确匹配种子标签的正例数除以全部有标签 finding 的正例数。匹配沿用 `dimension`、`severity` 和 `anchor` 三元组。只报告无关 finding、弃权或缺少结果的正例均算未检出。
- **结果与评分**：先对输出执行本地严格 schema 与 paragraph-index 校验，再使用由隔离 API AI adjudicator 生成的标签计算 severe/major/minor recall、正常样本误报、弃权率及格式有效率。没有某严重度金标时输出 `null`，不得视作零漏报。clean-case 假阳性率只以有 `reviewed` 结果的 clean cases 为分母；缺失和弃权数量单列，避免把未评样本计作无误报。Taxonomy v1 和 exact-binomial 阈值已冻结；route-specific evaluation config 仍须在 held-out 前冻结。当前评测器尚无 stage 全覆盖、inconclusive verdict 或资格阈值，结果不用于 pass/fail。评测器须检测重复/缺失 case、标签集合不匹配和评测后数据变更；先在 development 上冻结 schema、prompt、模型参数、route 身份与阈值，再由不接触 reviewer results 的 API AI adjudicator 确认 held-out 标签并只执行一次确认性评估。
- **资格不得自动授权生产**：API reviewer qualification 只说明固定评测集与固定 route/configuration 上的评测结果。正式接入生产仍依赖当前 API Pool route/config binding、现有 grants 的 route-specific enforcement、bundle/payload-bound 许可、失败升级规则及正式门禁设计；不要求调查中转内部上游或历史账务。类别范围已获用户批准，不新增类别。当前拒绝式门禁保持有效。

### Held-out 隔离设计边界（部分实现）

- `已实现（provenance 方案 A，当前 packet v3）` 用户选择 packet 内嵌 API generation manifest，key 绑定整包 AI independence audit receipt。合同随后升为 packet v3，在每个 case 绑定版本化 review context；manifest v2 记录 route、prompt/config/request、case coverage 与 source/candidate/context 内容摘要。AI audit 对完整 packet 检查 story-unit 独立性且不接触 reviewer results/seed targets；key v4 与 evaluation/report/receipt 绑定 audit digest。Evaluation config 绑定 canonical review policy digest；packet v2 仅保留 contract-smoke 兼容，不能进入 qualification lock 或评分。
- `已验证（live protocol smoke，2026-12-14）` 用户批准沿用现有 API Pool grants/routes、由 AI adjudicate，并批准 API 发送与 reviewer gate 的实施方向。使用当前 action loader 与全新 synthetic packet/intent，generation、whole-packet independence audit、blind key adjudication、独立 reviewer 四阶段均取得并严格校验有效响应；packet/key 落盘后再次通过严格 validator。样本为 1 个 story unit / 1 case，只证明该次 route/config 的本地连接、授权前置、请求/响应合同与 artifact 绑定可用，不证明 route qualification、阈值表现或生产门禁可开放。过程见[开发验证记录](development.md#历史实现记录2026-12-14-packet-v2-generation-与-independence-audit)。
- `边界` manifest 与 audit receipt 是未签名 JSON，不能抵御本地内容和摘要同步改写。AI 判断只能作为审计证据，不能数学证明故事独立；足量样本和 route-specific frozen evaluation config 仍未准备完成。

- `已验证（夹具盘点，2026-12-12）` `gemini_quality_calibration/held-out.packet.json` 是旧版 `translatorai.synthetic-translation-review-packet.v1`，有 2 个 case（`held-b-01`、`held-b-02`），没有 API L2 所需的 `unit_id`；通用 `answer-key.json` 没有 split，items 混有 development 与 held-out case，且未覆盖完整 held-out case 集。当前 `local_l2` 只有 12-case development packet/key。
- `已验证（严格合同与 contract smoke）` `api_l2_held_out.py` 当前资格路径要求 packet v3、`split=held_out`、unit definition、每 case review context 及 digest-bound generation manifest。packet v2 不能进入 qualification lock/score。旧 Gemini packet 与 local L2 development packet 均按预期拒绝。contract-smoke fixture 只有两个 cases 共用一个 story unit，无 key/labels/results，因此不是 qualification dataset。
- `已实现（loopback mock）` `api_l2_held_out.py` 与 `api_l2_held_out_runner.py` 提供 packet v3 generation manifest/context、API Pool generation/reviewer/adjudication caller、全 packet independence audit、key v4、results lock、one-shot scorer 和 route report/receipt binding。Reviewer caller 不接收 key；adjudicator payload 不包含 reviewer results/seed targets；reviewer/adjudicator 请求绑定 review context 和 policy digest；scorer 锁定完整 results 后才读取 key。最新十模块 synthetic/loopback regression 为 391 项通过（2026-12-23，见[开发验证记录](development.md#2026-12-23-api-l2-mixed-diff-continuation-review)）。测试覆盖这些请求边界，但不证明任意同用户代码无法读取本地 key 文件，也不替代真实 API 执行证据。
- `部分验证/未完成` qualification-ready held-out packet/key/results、route-specific frozen evaluation config 与 qualification 尚未完成。此前单 unit live smoke 使用 packet v2，generation/audit/adjudication/reviewer 四阶段与 artifacts 严格复验成功；它不验证当前 packet v3 review-context 合同，也不替代独立样本上的质量测量。本轮没有真实 API 调用。OS-level ACL 未验证；当前有效范围是 API payload 与调用接口分离，不声称本地文件系统隔离。
- `历史配置绑定边界` 此处记录的 `api-l2-evaluation-config.v1` 只绑定 reviewer route、policy/taxonomy/reviewer-prompt digest 与共享请求参数；该缺口已由后续 v2/v3 config contract 与 builder 补齐。当前仍不得把 builder 产物称为真实 route qualification receipt，除非 qualification-specific artifact 已按当前 profile 生成、复核并完成一次性评测。
- `冻结门槛` taxonomy v1、rubric 与 exact-binomial thresholds 已固定；具体 route evaluation config 仍未冻结。下一步先在 development 校准并冻结 reviewer/adjudicator/generator route、policy、prompt、parameters、packet 与 result contract 的组合摘要；冻结后才能生成确认性 held-out 材料并评分。

### 可执行阶段与停止条件

1. **S3a 本地契约**：`已实现并验证` development-only parser/scorer、taxonomy v1、AI-adjudicated labels/verdicts、预登记 thresholds、taxonomy/packet/case digest 绑定和 schema 负例。相同 case ID 下 packet 或 case 内容变更会因摘要不匹配被拒绝。严重度 recall 缺少该类标签时显示为 `null`；当前工具只证明本地接口可解析和计分，不调用 API，也不产生 qualification claim。
2. **S3b route 准入**：本机代理/TLS 检查和 2026-12-14 单 unit live protocol smoke 已验证当次现有 API Pool 配置的连接与四阶段请求/响应合同；沿用已批准 grants 和 route，不调查中转内部上游或旧账务。此项是协议 smoke，不是 held-out 质量资格；route-specific 配置冻结、qualification 与 production issuer caller 尚未完成。
3. **S3c development 校准与冻结**：通过当前 API Pool role 完成符合当前 request/result contract 的 synthetic development 请求；记录不含正文的 route/config 摘要、case ID、prompt/schema 版本、响应完整性和可得 usage。按 development 结果修订后，将 reviewer、generator、independence-audit、adjudicator 的 route、policy、prompt、parameters、packet/result contract、样本计划与 exact-bound 规则汇总为单一严格版本化冻结 artifact；不得据 development 成绩宣称资格。Taxonomy 和阈值 v1 已由 AI adjudicate 并冻结。
4. **S3d held-out 确认**：用户已选择方案 A：packet 内嵌 generation manifest，key 绑定 whole-packet independence audit receipt；当前 packet v3 还绑定 review context，evaluation config 绑定 canonical review policy。合同、generator、审计和摘要绑定已实现。此前单 unit v2 四阶段 protocol smoke 不需重放，但不验证 v3 context 合同。先冻结 route-specific evaluation config，再通过现有 API Pool `INITIAL_MODEL` route 生成全新 source/candidate/context units 并保留 route/request/content 摘要，按独立 story 聚类；由 API AI 对完整 unit 集做重复性/独立性审计。Reviewer 使用独立的 `FINAL_REVIEW_MODEL` route。材料经合同验证后按 independent source/candidate units 计数；API AI adjudicator 依据冻结 taxonomy/prompt 独立标注，不接触 reviewer results/seed targets。Reviewer caller 不接收 key；scorer 锁定 reviewer results 后才读取 key。当前 Gemini held-out 夹具不符合该合同；schema-valid contract-smoke fixture 只有一个 unit，不得用于确认性评分。零漏报/零误报情景的 v1 样本量参考为 59 severe、29 major、9 minor、59 clean independent units（类别间是否共用 units 只能按实际标签与 independence 证据核算）；出现错误时按实际计数计算 exact bounds。一次性评分通过且所有绑定重验后才可形成 route report/receipt；OS-level ACL 未验证的限制必须保留。

S3a 的实现不依赖 API route，已完成。当前 taxonomy、阈值与 finding-code coverage policy 已冻结；route-bound config v3 planning snapshot 已生成，但 qualification-ready held-out 材料与资格结果尚未完成。Contract-smoke fixture 验证 schema，不构成独立样本或资格证据。S2 production workflow issuer 仍无调用点，生产门禁继续 fail-closed。用户选择使用现有 API Pool 和 grants，由 AI adjudicate taxonomy、labels、thresholds 与质量；不调查中转内部上游或历史账务，也不重发失败或状态未知的 intent。

详细审核策略见[安全记录](security-notes.md)、[知识库治理](knowledge-governance.md)和[翻译流程](translation-workflow.md)。
