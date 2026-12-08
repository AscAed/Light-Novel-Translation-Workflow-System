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
- `未验证` 本轮未连接或请求任何真实 Provider；账户、模型映射、限额、费用和质量均未知。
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

详细审核策略见[安全记录](security-notes.md)、[知识库治理](knowledge-governance.md)和[翻译流程](translation-workflow.md)。
