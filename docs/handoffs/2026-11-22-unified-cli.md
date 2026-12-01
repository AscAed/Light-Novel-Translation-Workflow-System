# 统一 CLI 检查点

## 2026-11-30 K5 费用预算续接点

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作区包含大量既有未提交修改；本增量仅触及 K5 计划/抽取预算、CLI、测试和状态文档，不暂存、提交、回退或清理。
- `已实现` 操作者输入本次输入/输出费率、共同计价单位和本地费用上限；单位标准化后进入费用估算、运行 identity 和 provenance。上限按请求 token 上限乘最大调用数估算。CLI 对照本次参数独立验证计划报告限额/费用；缺单位、超限或报告不一致时不继续 Provider 执行。
- `已验证` K5 费用/计划/CLI/抽取/摘要审核定向 unittest：244 项运行，243 项通过、1 项 Windows 能力跳过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,714 项通过、9 项 Windows 能力跳过；`.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过（249.311 秒）；`py_compile` 和 `git diff --check` 均通过。
- `当前只读 route` 安全 profile helper 确认 profile 结构有效、没有 grant mismatch；知识 route 模型为 `gemini-3.6-flash`、protocol=`openai-compatible-chat`，tokenizer compatibility=`approximate`，SHA-256 与 capability 相符。未读取 API Key/secret、未联网。
- `阶段测试` roadmap 第 1–5 阶段 focused suites 依次为 230（1 skip）、272、244（1 skip）、27、104 项；全部通过。完整命令在[开发验证](../development.md#2026-11-30-阶段验证与活动知识-route-复核)。
- `边界` 费用只按操作者申报的单位和费率估算，本地门槛不限制 API 中转账单；实际计费、Gemini 3.6 exact tokenizer 和真实 Provider 行为仍未验证。没有 Provider 请求或书籍正文外发。
- `下一步` 真实候选生成前核实接收方、数据类别、用途和当前渠道报价/单位，确认 reviewed 知识资料；届时复查本地费用预算并单独确认 Provider 请求。当前检查点不含真实账单/服务验证。

## 2026-11-30 K5 approximate CLI 接入检查点

- `历史状态` 本检查点早于上方的 K5 本地费用预算续接点；此处“尚无货币上限”只描述该早期实现状态，当前状态以顶部检查点为准。
- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作区含跨模块既有未提交修改；本次只在 CLI、知识审核测试及状态文档上继续，不暂存、提交、回退或清理。
- `已实现` `/knowledge-plan`、`/knowledge-generate`、`/knowledge-review-plan`、`/knowledge-review` 识别登记能力为 approximate 时要求本次输入 `yes`，拒绝或 Ctrl+C 即停止。接受后才给底层脚本传 `--allow-approximate-tokenizer`；脚本继续核验完整、当前的 API route/capability。generation 与 review 的预检报告必须回显来源模型、artifact ID 和 opt-in 状态；review budget、checkpoint/run identity 绑定 approximate 元数据。
- `门禁` exact tokenizer gate 仍关闭。近似 opt-in 只允许本地估算与分批，不等于模型 tokenizer 相同，不授权向 Provider 发送书籍文本。候选生成和审核执行仍分别要求 Provider 请求确认与调用数上限；当前 CLI 未提供货币费用上限，真实 K5 发送前仍需确认预算。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_knowledge_ai_review tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_unit tests.test_model_capability_store tests.test_api_pool_diagnostics -q`：运行 290 项，289 项通过、1 项 Windows 能力跳过；知识批处理/计划/抽取/审核专项另有 88 项全部通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：运行 1,706 项，1,697 项通过、9 项 Windows 能力跳过。新增用例核验确认/拒绝、登记报告、审核预算、恢复身份和批次边界探测。
- `Windows 实走` `.venv\Scripts\python.exe run_translator.py --line-mode` 的 `/knowledge-plan` 对当前 88 话 verified bundle 返回 `ready_for_extraction`、18 批和约 1.55M approximate input tokens；Provider calls / files written 均为 0，报告不含原文。之后批次规划使用候选前缀二分探测，相同直接预检耗时 50.23 秒，预算结果不变；最终 prompt 仍实际计数。
- `本次未执行` 只读全书 CLI 预检已实走；没有启动候选生成、review Provider 调用或项目正文外发，没有读取 API Key，也没有生成新的项目 artifact。
- `下一步` 如需继续缩短只读预检，先细分 bundle 校验、prompt rendering 和 tokenizer 编码耗时，同时保持 verified bundle / capability 门禁；再按项目费用预算功能状态决定是否实现货币限额。未经明确数据发送/费用授权，不运行 `/knowledge-generate` 的 Provider 阶段。exact artifact/hash 获取方案见[模型/API 配置计划](../model-provider-configuration-plan.md#2026-11-30-k5-精确-tokenizer-artifact-获取与验收方案)。
- `关键文件` [统一 CLI](../../translator_cli.py)、[审核实现](../../scripts/review_knowledge_candidates.py)、[CLI 回归](../../tests/test_translator_cli.py)、[审核回归](../../tests/test_knowledge_ai_review.py)、[当前路线](../roadmap.md#2026-11-30-gemini-35-sdk-tokenizer-近似预算路径)。

## 2026-11-30 tokenizer artifact 与本地预算 checkpoint

- `用户选择` 将 Google SDK `google-genai 3.6.1` 的 `gemini-3.5-flash -> gemma4` tokenizer artifact 用作 `gemini-3.6-flash` 的本地估算器。状态为 `approximate`，不代表两个型号 tokenizer 等价。
- `artifact` pinned revision `4ecc2ba63bcac23ba4a767fc87025b1450f84c9c`；文件大小 `32,156,428` bytes，SHA-256 `91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc`，位于 `%LOCALAPPDATA%\TranslatorAI\model-artifacts\tokenizers\google\gemma-4-E4B-it\<revision>\tokenizer.json`，未提交。
- `运行时` SDK loader 的 3.5→Gemma 4 映射已从本机源码确认；项目通过自己的 tokenizer JSON loader 读取 pinned artifact。SDK 实验性 `LocalTokenizer` 需要当前环境未安装的可选 `sentencepiece`，无需为项目路径安装。
- `本机状态` 当前 JYQF 知识/校对 API route 的非秘密 capability record 已登记 approximate tokenizer 来源、hash 与 artifact ID。JYQF 到 Google exact ID 的关系来自配置所有者确认，不是独立中转实测；未改 API profile、凭据或 grant。
- `代码入口` schema v5 保存 compatibility/source/artifact 元数据；default knowledge helper 会拒绝近似 tokenizer。统一 CLI 的知识预算、候选生成、审核预算与审核执行都要求逐次确认后才传 `--allow-approximate-tokenizer`，底层仍校验完整登记的 route/capability。真实提取之前仍需审核 bundle 和人类知识审核。
- `已验证` 本地 artifact hash/大小与项目 loader 一致；活动 helper 默认返回 `API_DIAG_TOKENIZER_APPROXIMATE`，opt-in 只开放近似能力读取。整仓单测 1,701 项通过、9 项 Windows 能力跳过；tokenizer/knowledge 定向回归 183 项通过，official catalog v5 迁移专项 36 项通过。随后以已登记 route/capability 运行本地全书 `/knowledge-plan`：88 话、8,866 段、284,171 字符，估算 18 批与 1,553,812 tokens，最大估算批次 88,958 tokens，最大请求输入 868,928 tokens，至少 19 次调用，留 82 次余量；status=`ready_for_extraction`。该计划不含原文、未写文件、`provider_calls_made=0`、费用估算为 `null`；本地计数过程读取了 verified AI bundle 正文。相关 CLI `--help`、源码/测试 `py_compile` 与 `git diff --check` 通过。详细结果见[开发验证](../development.md#2026-11-30-gemini-35-sdk-tokenizer-近似应用)。
- `下一步` 运行候选生成前仍须单独确认整书正文接收方/用途和调用预算；当前 CLI 有调用次数限制但没有货币上限字段。执行时需再次确认 Provider 请求，不能把 approximate 估算说成服务端精确计数。K5 strict gate 仍要求可信发布方对 `gemini-3.6-flash` 的 exact artifact/hash。

## 2026-11-30 最新续接：Gemini 3.6 官方资料与限额登记已验证

- `版本` 代理查询官方 PyPI 得到 `google-genai 3.6.1` latest；Windows 项目 venv 已安装 `3.6.1`，`requirements.txt` 的 `>=3.2,<4` 允许该版。没有执行包升级。
- `型号` Google Gemini 3.6 Flash 官方详情指出 Gemini 3.8 Flash 是最新 Flash；Google DeepMind 的 3.7 Flash model card 明确记载 3.7 基于 3.6。3.7 用作最近 lineage 参考，3.8 用作更新型号对照；参考数值不得作为 3.6 运行限制。
- `实施` `official_model_catalog.py` 解析每项 Capabilities/Consumption options badge 状态，将 supported、not supported、preview 和 Batch/Flex/Priority 选项写入 binding，并登记 stable version、页面更新时间与 model card。synthetic fixture 覆盖状态解析。
- `限额` Gemini 3.6 官方详情公布 `max_input=1,048,576`、`max_output=65,536`；独立 model card 公布 context window up to 1M。registry 和 binding 均分别保存 context `1,000,000` 与 max input `1,048,576` 及各自来源。预算计算仍采用更紧限制。
- `登记` route dry-run 4/4 可登记；正式同步登记 4、拒绝/跳过/失败 0。安全 loader 回读确认 JYQF route 的 Google 官方 ID `gemini-3.6-flash`，binding 含 17 项能力/消费状态，model card SHA 在当前目录缓存。API profile 与凭据未改，没有请求 Provider。
- `验证` 定向测试 99 项通过；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过（222.646 秒，退出码 0；负向 content-filter fixture 输出为预期）；最终 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1,695 项通过、9 项 Windows 能力跳过；`py_compile`、`git diff --check` 通过。
- `剩余门禁` SDK 3.6.1 LocalTokenizer 没有 Gemini 3.6/3.8 精确映射，K5 strict tokenizer gate 继续关闭。中转实际路由、真实 API 可用性、费用及翻译质量尚未验证。

## 2026-11-30 Windows 四生成协议 keyboard TTY 复验

- `已验证` 当前 Windows checkout 的 Chat Completions、Responses、Anthropic Messages、Google Interactions 四条 API pool TTY smoke 均通过。每条均从 synthetic profile 进入目录查询、选择并保存请求模型、执行一次本地 synthetic generation，再返回统一入口。
- `已验证` 定向 API pool/protocol/probe/CLI unittest 为 356 项通过、1 项 Windows 能力跳过；四个 smoke runner 均以退出码 0 结束。合成响应报告 8 prompt / 1 completion token；这仅是 loopback 协议接线证据。
- `边界` 仅访问 runner 创建的 `127.0.0.1` mock 服务，未访问用户凭据、真实 Provider、项目正文或生产 API profile；不代表第三方协议兼容、真实模型身份、账户授权、费用或质量。
- `继续点` 四协议 Windows API 配置本地阶段已复验。全项目继续从 K5 精确 tokenizer/hash 门禁以及 G3/真实试点评测前置条件推进，具体状态见[路线图](../roadmap.md)和[评测方案](../translation-system-evaluation-plan.md)。

## 2026-11-30 K5 试点输入与 tokenizer 续接

- `已核实` 文件名/目录元数据检查得到 `RAWs_AI` 有 88 个 Markdown 文件；`STORY_SUMMARY_reviewed.json`、`Glossary_reviewed.json`、`KNOWLEDGE_PROVENANCE_draft.json` 及概要/术语 draft 均不存在。本次未打开章节或知识内容。
- `已核实` 仓库可见文件中没有 `tokenizer.json` / `tokenizer.model`；官方 Gemini 3.6 model card 虽称基于 3.5，SDK v3.6.1 的 LocalTokenizer 仅映射 3.5 到 Gemma 4，没有 3.6 精确映射，不能将模型 lineage 当成 tokenizer 等价。
- `下一步` 由配置所有者提供来源/hash 可验证的精确 tokenizer artifact；或先明确将内容发送到 Google 远端 countTokens 的数据类别、用途与预算。随后补齐获批审核 bundle，才能进入 K5 真实试译。路线和验收见[路线图](../roadmap.md)与[模型/API 配置方案](../model-provider-configuration-plan.md)。

## 2026-11-30 Google API 向导失败与空数据路径

- `已验证` `--loopback-generation-429-google` TTY 场景显示 `rate_limited` / HTTP 429，runner 核对恰好一次生成请求、无自动重试或 fallback，并以退出码 0 结束。
- `已验证` `--loopback-catalog-empty-google` 场景在目录返回空时提示手动输入；保存后模型来源为 `unknown`，runner 核对恰好一次目录请求且没有生成请求，退出码 0。
- `边界` 均为本机 loopback synthetic 流程，不涉及用户凭据、生产 profile、真实 Provider 或作品文本。

## 2026-11-30 Gemini 3.7 lineage 参考已接入目录

- `实施` 精确匹配 `gemini-3.6-flash` 时，官方目录同步会额外获取固定的 Google DeepMind 3.7 Flash model card。只有标题匹配且页面明确包含“Gemini 3.7 Flash is based on Gemini 3.6 Flash”才附加 lineage 参考；保存来源 SHA 和时间。
- `能力隔离` 3.7 卡列出的 context up to 1M / output 64K 只写在明确标为 reference 的描述中，不会写入 `context_window_tokens`、`max_input_tokens`、`max_output_tokens` 或能力 registry。3.6 route 仍用 3.6 自己的 API detail/model card 数据。
- `SDK 核验` 官方 PyPI 最新和本机安装均为 `google-genai 3.6.1`；依赖范围已覆盖，不需升级。
- `正式登记与回读` 当前 API 池 route dry-run 4/4 可登记；随后正式同步登记 4，拒绝/跳过/失败均为 0。安全 loader 回读确认 4 bindings、2 generation capabilities；JYQF route 含 3.6/3.7 model card 来源 SHA，3.6 context/input/output 仍为 `1,000,000 / 1,048,576 / 65,536`，3.7 SHA 不作为 capability 字段来源。
- `验证` 定向目录、binding、capability、UI、knowledge budget 回归 100 项通过；整仓单测 1,696 项通过、9 项 Windows 能力跳过；mock E2E 7 项通过（248.036 秒）。本轮无 Provider 请求、凭据读取或项目正文外发。
- `状态校正` R8b-1 route 矩阵和 R8b-3 四生成协议 TTY 子项已有后续本地验收证据；R8b-2 暂不新增职责，除非先定义业务触发条件、调用上限与失败边界。旧条目中的“继续盘点 R8b-1”已被后续验收取代，详见[路线图](../roadmap.md#2026-11-28-windows-api--provider-矩阵本地验收)。
- `下一步` K5 strict gate 因缺少精确 tokenizer artifact/hash 仍关闭；已核对官方 Gemini 3.6 model card 与 `google-genai v3.6.1` loader，3.6 基于 3.5 不等于 tokenizer 相同，SDK 也没有 3.6 精确映射，不沿用 3.5/Gemma 4。继续条件是取得可验证的精确 artifact/hash，或在明确 Google 接收方、数据类别/用途和预算后另行决定是否使用远端 `countTokens`。G3/真实试点还需要获准且冻结的 development/held-out 材料、独立双语评审与仲裁、预登记门槛及预算；满足前不发送项目文本或声称质量收益。

## 2026-11-30 首次型号资料解析阶段（后续续接已完成）

- `版本核验` Clash 代理下显式查询官方 PyPI (`https://pypi.org/simple`) 得到 `google-genai` 最新版 `3.6.1`；本机安装 `3.6.1`，`requirements.txt` 范围 `>=3.2,<4` 已允许，无需升级。
- `最近型号资料` Google 3.6 详情页说明该型号仍可用于生产、属于上一代，并指向最新 Flash `gemini-3.8-flash`。3.6 与 3.8 的精确详情页均 HTTP 200，来源 SHA 与现存 11 月 29 日快照一致；两页各自公布的输入/输出上限均为 1,048,576 / 65,536。route 继续使用 3.6 自身字段来源。
- `parser 实施` `official_model_catalog.py` 已提取 Google 详情顶部 callout 和首段说明到 binding description；synthetic fixture 覆盖“上一代、仍可生产、后继型号”以及排除 CTA。下次正式 catalog sync 会更新公开 binding；本轮未直接写 API profile 或 binding 文件。
- `tokenizer 近邻` SDK 3.6.1 loader 只将 `gemini-3.5-flash` 映射到 Gemma 4，没有 3.6/3.8 映射。此为最接近的 SDK tokenizer 线索，不构成 3.6 精确 tokenizer，不能用于 K5 预算/分批。
- `目录同步尝试` 固定八家来源的完整 dry-run 超过 120 秒无输出后中止；正式缓存核验前后字节摘要、大小及修改时间不变，没有登记更新。
- `验证` `tests.test_official_model_catalog tests.test_public_model_binding_store`：48 项通过；整仓 `scripts\run_unit_tests.py`：1,692 项通过、9 项 Windows 能力跳过；`py_compile`、`git diff --check` 通过。官方详情页 parser 另对当前 3.6 页面实际验证并得到精确输入/输出上限和完整说明。E2E 本轮未重跑。未升级依赖、读取 Key、访问 Provider endpoint 或发送项目文本。
- `下一步` 找到精确 `gemini-3.6-flash` tokenizer artifact/hash，或明确 Google 接收方、允许计数的数据类别/用途与预算，再单独实现远端计数。此前 strict preflight 维持 `API_DIAG_TOKENIZER_UNKNOWN`，K5 与 `/knowledge-plan` 不运行；目录全量刷新可按当前代理可达情况重试。

## 2026-11-29 最新续接：统一入口官方模型目录同步

- `目标` 将已实现的第一方公开模型目录刷新与当前 API route 自动登记接入用户指定的统一 CLI/TUI 主入口。
- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作区存在大量既有代码、测试和文档变更，全部保留；没有暂存、提交、重置或清理。
- `已实现` `translator_cli.py` 新增菜单/命令 `/api-catalog-sync`。四个选项分别预览当前 routes、同步并登记当前 routes、预览完整官方目录、同步完整官方目录并登记匹配 routes。预览默认选中；正式同步须额外输入 `yes`。底层仍使用固定 argv 调用 `scripts/configure_api_pool.py --sync-public-model-catalog`，完整模式追加 `--all-model-details`。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli -q`：143 项、1 项 Windows 能力跳过、0 失败；相关 Python 文件 `py_compile` 和 `git diff --check` 通过。`tests\run_windows_api_catalog_sync_tui_smoke.py` 在真实 Windows keyboard TTY 实走主菜单到默认预览路径，假 runner 核验固定 argv；没有网络、API profile 或凭据访问。
- `边界` 此入口由用户显式运行，不做后台定时同步。公开资料仍限八家固定第一方来源；真实第三方 endpoint 身份、服务可用性、tokenizer 与模型质量未因此验证。
- `下一步` K5 继续等待与实际知识 route 精确匹配的 tokenizer artifact/hash，或先明确远端计数的数据接收方、类别/用途和预算；此前不运行真实 K5 或发送项目文本。真实 Provider 质量/成本验收、Ubuntu TTY/Secret Service 和部署仍按路线图分开处理。
- `关键文件` [统一入口](../../translator_cli.py)、[Windows TTY smoke](../../tests/run_windows_api_catalog_sync_tui_smoke.py)、[CLI/TUI 计划](../unified-interactive-cli-plan.md#2026-11-29-windows-统一入口官方模型目录同步)、[开发验证](../development.md#2026-11-29-windows-统一入口官方模型目录同步)、[路线图](../roadmap.md#2026-11-29-官方模型目录自动同步)。

## 2026-11-29 最新续接：K5 tokenizer route 证据与远端计数边界

- `当前 route` 通过不读取凭据的 `load_api_profile_role_capability(role="KNOWLEDGE_MODEL", verify_tokenizer=False, allow_input_limit_only=True)` 复核：知识 route 为 `gemini-3.6-flash`、`openai-compatible-chat`，登记最大输入 1,048,576、最大输出 65,536，context 为空，`source_kind=unknown`，tokenizer path/hash 均未登记。正常严格 `load_api_profile_knowledge_capability()` 返回 `API_DIAG_TOKENIZER_UNKNOWN`。
- `配置所有者确认` 用户明确提供 `jyqf.me` 的 `gemini-3.6-flash` 映射到 Google `gemini-3.6-flash`。按 owner-confirmed 记录，不当作官方目录或独立中转探测结果。
- `本地 tokenizer 复核` 当前 `google-genai 3.6.1` loader 没有 `gemini-3.6-flash` 映射，只将 `gemini-3.5-flash` 指向 Gemma 4；不跨型号推定。虚拟环境未安装可选 `sentencepiece`，且单独补依赖不会增加型号映射。参考[SDK v3.6.1 loader](https://github.com/googleapis/python-genai/blob/v3.6.1/google/genai/_local_tokenizer_loader.py)。
- `官方接口` Google 官方 REST reference 的 `POST /v1beta/models/{model}:countTokens` 在远端运行模型 tokenizer 并返回 input token count；待计数内容随请求发送至 Google。该接口模型身份与配置所有者确认相符，但不是本地 tokenizer artifact，Google 也是独立数据接收方。参考[REST reference](https://ai.google.dev/api/tokens)及[counting guide](https://ai.google.dev/gemini-api/docs/tokens)。
- `安全状态` 本次只做公开文档查询和本机非秘密 capability 回读；未读取 API Key、章节正文或 bundle marker，未访问 Provider endpoint。没有改 profile、registry 或代码。
- `验证` 当前完整工作树 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,692 项通过、9 项 Windows 能力跳过；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、退出码 0。E2E 的负向日志来自预期 fixture，不代表真实 Provider 调用。
- `待决` 取得适用于精确模型的 tokenizer artifact/hash，或先明确 Google 接收方、允许计数的数据类别/用途和预算后实现独立远端计数路径。未完成其一前，`/knowledge-plan`、K5 与项目正文 Provider 请求继续关闭。
- `实现进度` 官方模型目录网络刷新和当前 4 条 route 自动登记见下方“Windows 官方模型目录登记回读完成”。代码已有公开输入上限预算兼容，但 tokenizer/context 与真实 route 身份门禁仍未满足。详见[开发复核](../development.md#2026-11-29-k5-知识-route-tokenizer-与计数接口复核)和[路线图](../roadmap.md#2026-11-29-k5-公开输入上限接入)。

## 2026-11-29 最新续接：Windows 官方模型目录登记回读完成

- `目标` 延续 Windows 优先的 API 配置，核实系统可经网络读取主流厂商公开模型目录，并将当前 API 池模型 ID 精确匹配、自动登记。
- `基线` checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作树含大量既有 API/CLI/Gemini/评测/测试/文档修改；全部保留。本续接只编辑状态文档，没有暂存、提交、重置或清理。
- `已验证` 最新正式同步命令 `.venv\Scripts\python.exe scripts\configure_api_pool.py --sync-public-model-catalog --all-model-details` 在代理环境退出码为 0，登记 4 条、拒绝/跳过/失败均为 0。安全 loader 回读缓存为 265 个模型、276 份文档（8 index、258 detail、3 detail_unavailable、1 capability、6 pricing），详情状态 260 parsed、2 unrecognized、3 unavailable；四条 binding 分别为 OpenAI `gpt-6.1-terra`、Google `gemini-3.6-flash`、`gemini-decision-1`、`gemini-embedding-2`，`saved_at` 均为 `2026-11-29T14:25:04+00:00`，来源 hash 均在 `2026-11-29T14:20:26+00:00` 快照。另确认 generation capability 两条。
- `历史结果` 前一轮 dry-run 与正式刷新使用较早目录快照；详见[首次正式刷新记录](../development.md#2026-11-29-windows-官方模型目录正式刷新与登记续接)。本条记录只把当前状态更新到后续正式同步结果。
- `命令结果` CLI 明确报告 exit code 0；正式刷新只读取 API 池非秘密 route 元数据并更新公开目录缓存与非秘密 binding。没有向 Provider endpoint 发请求，也没有读取 API Key/Credential Manager。
- `Windows 交互` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-reasoning-intents` 通过，使用隔离 `LOCALAPPDATA` 与合成凭据；runner 确认意图保存/回读、凭据隔离及 no endpoint request，并正常退出嵌套和外层 TUI。
- `实现边界` 当前是可显式运行的一键网络同步与幂等自动登记，不是后台定时扫描。覆盖限于 OpenAI、Anthropic、Google Gemini、Alibaba Model Studio、智谱 GLM、DeepSeek、xAI、Mistral 的固定第一方来源和其索引可枚举内容；不承诺全网穷尽。两条详情未识别、两条详情不可用，字段仍有 source-only/unknown；官方资料不验证中转服务实际路由、价格、可用性或模型质量。
- `下一步` 补与知识 generation route 精确对应的 tokenizer artifact/hash，再处理当前 binding 的高价值 source-only/unknown 字段；若需扩展厂商，先列出可验收的第一方 provider 清单。刷新与正式回读记录见[开发验证](../development.md#2026-11-29-windows-官方模型目录退出码与登记复验)；相关阶段、限制和失败回退见[模型/API 配置方案](../model-provider-configuration-plan.md#2026-11-29-官方目录身份修正与当前-api-池登记)。

## 2026-11-29 最新续接：K5 token provenance 兼容与 TTY 状态

- `工作区` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作区包含既有多模块修改及本轮 `story_summary_review.py`、`tests/test_story_summary_review.py` 修改；未暂存、提交、重置或清理。
- `本轮修复` 摘要 provenance validator 兼容含 `model_max_input_tokens` 的 token budget，并允许仅有已验证最大输入上限的知识预算记录；两种上限同时存在时校验每请求预算取两者可用值中的较小值。新增测试同时保留旧格式审批/发布路径。
- `验证` 定向 42 项通过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1,689 项运行、9 项跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项 loopback mock E2E 通过；源码/测试 `py_compile` 和本轮目标文件 `git diff --check` 通过。
- `TTY 限制` Windows reasoning smoke 第一次因人工交互漏配 `INITIAL_MODEL` 意图被 profile 断言拒绝；第二次配置路径完成，但 PTY 下同一 smoke 与 `run_translator.py` 出现重复进程，无法可靠取得 runner 收尾结果，因此没有 TTY 通过结论。已终止本轮可确认属于该 smoke 的进程树；本次没有 Provider 请求。早期四协议 smoke 记录仍可按对应开发记录追溯。
- `下一步` 用单进程 Windows 交互终端重跑 `tests\run_windows_reasoning_tui_smoke.py --protocol openai-compatible-chat`，再依次覆盖 `openai-responses`、`anthropic-messages`、`google-interactions`；确认 runner 完成 supported 与 unknown 两次 loopback 断言后，恢复项目其他阶段。已配置 API 池不等于真实服务可用，也不能证明 tokenizer 或第三方转发身份。
- `模型资料状态` 公开目录当前八个固定第一方来源及 4/4 已配置 route 自动匹配，其范围、未解析详情与字段限制以[官方目录多 ID 身份修正](../development.md#2026-11-29-智谱多-id-与官方身份匹配续接点)为准；不得将“全部公开信息”解释为互联网穷尽。K5 仍因 tokenizer 未按实际 route 精确核验而保持阻塞。

## 2026-11-29 当前续接：K5 max_input_tokens 已接入，tokenizer 仍阻塞

- `基线` checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`，ahead origin 3。工作树有多项既有 API、CLI、Gemini、评测与文档修改；全部保留，没有暂存、提交、重置或清理。
- `本次实现` 知识预算可以使用已登记的 `max_input_tokens` 作为独立输入上限；若同时有 context，则按 context 扣除 output/safety 与 max-input 扣除 safety 后取较小值。知识角色可使用 input-only，其他角色仍要求 context。
- `当前规格` Gemini 生成 route 的缓存官方详情记录 input 1,048,576、output 65,536，未单列 context。知识 capability 可读该限制；默认 tokenizer 校验仍返回 `API_DIAG_TOKENIZER_UNKNOWN`，故未解除 K5 门禁。
- `验证` 定向九模块 unittest 为 337 项通过、1 项 Windows 能力跳过；源码/测试 `py_compile` 通过。未读取真实书籍、profile、凭据或调用 Provider；未运行真实 K5。
- `下一步` 查找可精确绑定该知识 route、来源可信且 SHA-256 可复验的 tokenizer artifact。未找到时继续阻塞，不按模型名或家族猜 tokenizer。实现与阶段记录见[开发验证](../development.md#2026-11-29-k5-公开输入上限接入)和[配置方案](../model-provider-configuration-plan.md#2026-11-29-k5-公开输入上限接入)。

## 2026-11-29 最新续接点：官方目录多 ID 身份修正

- `工作区` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；大量既有 API、CLI、Gemini、评测和文档修改均保留。没有暂存、提交、重置或清理。当前任务新增/修改 `official_model_catalog.py`、`tests/test_official_model_catalog.py` 与模型目录状态文档。
- `已完成` Alibaba 详情无调用 ID 标签时使用精确页面标题 + 官方供应商说明双证据；智谱按详情内 `Model Code` 多值字段扩展 API ID，忽略字段外 JSON decoy。分组价目只绑定精确列出的 ID，避免共享标题造成误关联。
- `已验证` 2026-11-29 官方全目录 dry-run 和正式同步均成功。最新快照 265 个 API ID、276 份文档；状态 260 parsed、2 unrecognized、3 unavailable。当前 4 条 generation/Decision/Embedding route 全部自动登记；binding 来源 SHA-256 均存在于快照。价格覆盖 OpenAI 54/108、Anthropic 4/4、Google 37/47、Alibaba 23/34、智谱 7/8、DeepSeek 2/2、xAI 7/7、Mistral 11/55。
- `回归` `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_ui -q`：66 项通过；`py_compile` 通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,683 项通过、9 项 Windows 能力跳过、0 失败。
- `边界` 两条 unrecognized 为 Lyria 页面代码冲突和 GLM-5.4 未公开 API ID；3 个详情不可用。仅访问固定第一方官方文档，不读 Key/Credential Manager、不请求 Provider endpoint、不修改 API profile、职责、grant 或凭据。Tokenizer artifact 和当前 route 的 source-only/unknown 字段仍待处理。
- `下一步` 优先核验与知识 route 精确匹配的 tokenizer artifact/hash，维持 K5 阻塞；之后根据实际 route 扩充高价值字段。运行官方目录刷新时，PowerShell 需在同一调用内注入项目 Clash 代理，再运行 `.venv\Scripts\python.exe scripts\configure_api_pool.py --sync-public-model-catalog --all-model-details`。方案与阶段记录见[模型/API 配置方案](../model-provider-configuration-plan.md#2026-11-29-官方目录身份修正与当前-api-池登记)和[开发验证](../development.md#2026-11-29-智谱多-id-与官方身份匹配续接点)。

## 2026-11-29 八家官方公开目录与当前 API 池自动登记

本节是后续“官方目录多 ID 身份修正”之前的历史检查点；续接请优先采用本文顶部最新记录。

- `状态` 已完成八家第一方目录的全索引详情刷新、已识别价格表结构化和当前池自动登记。最新缓存为 263 个模型/276 份文档；详情 225 parsed、35 unrecognized、3 unavailable；当前 generation、Gemini Decision、Gemini Embedding 四条 route 均已精确匹配登记，跳过/失败为 0。
- `验证` 八家价格 coverage：OpenAI 54/108、Anthropic 4/4、Google 37/47、Alibaba 23/34、智谱 5/6、DeepSeek 2/2、xAI 7/7、Mistral 11/55。当前四条 binding 来源哈希均存在于快照。目录/store/UI 定向 65 项与整仓单测 1,682 项通过；9 项 Windows 能力跳过。开发记录及差异检查见[本阶段开发记录](../development.md#2026-11-29-多厂商公开价格结构化与自动登记)。
- `边界` “全目录”指八个固定官方来源索引当前可枚举的模型；35 项未识别和未结构化字段仍只有原始来源证据，3 项详情不可用。tokenizer 仍 unknown，官方资料不证明代理 endpoint 的上游身份、账号权限或账单。API profile、凭据、职责和 grant 未改。
- `下一步` 基于实际 route 优先补 tokenizer artifact 与 source-only/unknown 字段；扩展来源前先确认“主流厂商”清单。实施方案见[模型/API 配置方案](../model-provider-configuration-plan.md#2026-11-29-多厂商价格结构化与正式同步)。
- `运行命令` 网络刷新需在同一 PowerShell 调用设置项目要求的 Clash HTTP/HTTPS/SOCKS 代理，然后运行 `.venv\Scripts\python.exe scripts\configure_api_pool.py --sync-public-model-catalog --all-model-details`。离线回归为 `.venv\Scripts\python.exe scripts\run_unit_tests.py`。

## 2026-11-29 最新续接点：模型字段来源隔离修正

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。既有混合工作区修改保留；本阶段没有暂存、提交、重置或清理。
- `已实现` `official_model_catalog.py` 计算未解析字段的 `source-only` 状态时，只搜索型号详情页或专用能力页，不再把厂商索引里其他型号的相同字段词关联到当前型号。`tests/test_official_model_catalog.py` 增加跨型号 context 证据隔离回归。
- `已验证` 目录、public binding、模型能力 store/UI 定向测试 72 项通过；受影响文件 `py_compile` 与目标文件 `git diff --check` 通过。随后使用 Windows line-mode `/api-capabilities` 读取安全 route 元数据，选择本机 12 文档缓存，预览并确认刷新 4/4 binding。安全 loader 回读 4 条 binding、2 条 generation capability；未读取凭据、联网、改写 API profile 或请求 Provider。
- `事实修正` Gemini 3.6 Flash 官方缓存页给出输入上限 `1,048,576` 和输出上限 `65,536`，没有独立的 context window 声明；context 继续为 unknown。缓存及已保存 binding 的 `parsed/source-only/not-published/unknown` 数一致：OpenAI generation `12/3/0/1`、Gemini generation `8/4/0/4`、Decision `9/3/0/4`、Embedding `11/3/0/5`。
- `下一步` 继续 K5 前置检查；安全 helper 当前仍返回 `API_DIAG_TOKENIZER_UNKNOWN`。需要与实际 knowledge route 精确匹配的 tokenizer artifact/hash；route 有效 context 也未公开核实，不能据输入上限或模型 ID 推断。
- `限制` 本轮只修复覆盖证据归属，不解决全主流厂商/全部公开字段结构化，也不验证第三方 endpoint 实际模型映射。整仓单测与 mock E2E 未因该小修正重跑；最新 targeted test 命令见[开发记录](../development.md#2026-11-29-公开模型资料字段覆盖与实池登记)。

## 2026-11-29 最新续接点：公开模型字段覆盖与 API 池登记

- `目标` 继续落实“网络公开模型资料精确匹配 API 池 model ID 并登记”；本检查点以当前 Windows API 池和可验证的第一方文档为范围，不将“全部公开信息”扩张为无边界的互联网抓取。
- `基线` checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`，本地领先 origin 3 个提交。工作树有多项既有 API/CLI/Gemini/评测/文档改动，全部保留；本阶段不暂存、提交、重置或清理。
- `已实现` 六家固定第一方 adapter 的目录索引、route 精确匹配、关联详情与适用定价快照保留 URL/抓取时间/SHA-256；parser 与 `public_model_binding_store.py` 为 v3 public binding 保存逐字段覆盖状态。状态包括 `parsed`、`source-only`、`not-published`、`unknown`；旧 v1/v2 缺证据项按 unknown 兼容。`scripts/configure_api_pool.py` 预览、批量登记及已有 binding 页面显示状态。
- `已验证` 安全 route reader 识别 2 generation、1 Decision、1 Embedding route；使用已刷新并哈希校验的 12 文档缓存运行 Windows line-mode `/api-capabilities`，配置者预览并确认后 4/4 登记成功，0 拒绝/跳过/失败。安全读取确认 public binding v3 有 4 条，generation capability 有 2 条。按 parsed/source-only/unknown 顺序，覆盖数为 `12/3/1`、`8/6/2`、`9/5/2`、`11/6/2`。
- `写入边界` 该次 TUI 更新公开模型登记库和 capability registry；API profile、职责、授权、凭据未改，未读取 Key/Credential Manager，未发 Provider 请求。官方来源不验证第三方端点实际转发、账户/配额/计费或模型质量。
- `验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_ui tests.test_windows_api_pool_tui_smoke -q`：62 项通过；`py_compile` 通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,666 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 loopback mock E2E 通过、0 失败。
- `范围/下一步` 当前池 route 均匹配；六家 adapter 不是所有主流厂商的穷尽集合，非当前 route 模型详情及所有价格/特性未完整结构化。先按新增或未匹配 route 和可验收 provider 清单扩源。tokenizer artifact/hash 与 K5 知识预算预检仍未就绪；整体翻译工作流的真实 Provider、评审质量及端到端试点也未因此验收。
- `关键文件` [官方目录解析](../../official_model_catalog.py)、[公开 binding store](../../public_model_binding_store.py)、[API capability TUI](../../scripts/configure_api_pool.py)、[开发验证](../development.md#2026-11-29-公开模型资料字段覆盖与实池登记)、[现状](../project-status.md#2026-11-29-当前-api-池模型字段覆盖状态)、[阶段方案](../model-provider-configuration-plan.md#2026-11-29-公开模型资料字段覆盖与实池登记)。

## 2026-11-29 最新续接点：Mistral Embedding 字段与登记契约

- `目标` 从六来源 API 池公开目录实现继续，补齐精确匹配 Mistral `codestral-embed` 时的官方能力来源和专用 binding 登记。
- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`，本地领先 origin 3 个提交。工作区已有多项 API/CLI/Gemini/评测/文档修改；均保留，未暂存、提交、重置或清理。
- `已实现` 精确匹配且类型为 Embedding 时，目录刷新按固定 URL 抓取 Mistral Codestral Embed 能力页，快照类型为 `capability`，与 index/detail 分开保存来源指纹。binding 允许最小维度 unknown、最大维度已知；最大值未知则不登记。TUI 支持 Mistral OpenAI-compatible Embedding 并展示能力来源；Google GenAI source gate 保持有效。
- `已验证` 代理下隔离实际官方目录刷新：8 份文档（六 index、一个 detail、一个 capability），`codestral-embed` 精确匹配、身份核验和 detail 解析成功，最大维度 3072、最小维度 unknown。官方页的默认 1536 与示例响应 1553 冲突，默认/推荐不结构化，TUI 显示冲突且 registry 保留能力页 URL/hash。当前 API pool 无 Mistral route；没有写入真实 profile、目录缓存、registry、凭据或 Provider。
- `验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_ui -q`：47 项通过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,664 项通过、9 项 Windows 能力跳过、0 失败（163.926 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 mock E2E 通过、0 失败（215.362 秒，退出码 0）。Windows keyboard TTY `tests\run_windows_api_pool_tui_smoke.py --profile-catalog-scan` 隔离批量登记 3 条 synthetic route，0 拒绝/跳过/失败，并核对 profile/cache 不变及无凭据读取。相关 Python `py_compile`、`git diff --check` 通过；README 与 `docs/` 的 1,225 个本地 Markdown 文件目标缺失 0，此次新增标题锚点已检查。
- `下一步` 继续按当前 route × field 覆盖矩阵补充有来源证据的字段、fixture 和适配器。当前实际 API 池无 Mistral route，因此真实池登记不发生；不能据有限 adapter 宣称覆盖全部主流厂商或所有公开资料。完整边界见[开发记录](../development.md#2026-11-29-mistral-embedding-能力字段与登记契约)。
- `关键文件` [目录适配器](../../official_model_catalog.py)、[公开 binding store](../../public_model_binding_store.py)、[Windows capability TUI](../../scripts/configure_api_pool.py)、[目录测试](../../tests/test_official_model_catalog.py)、[store 测试](../../tests/test_public_model_binding_store.py)、[TUI 测试](../../tests/test_model_capability_ui.py)、[当前方案](../model-provider-configuration-plan.md#2026-11-29-mistral-embedding-能力字段与-binding-登记修复)。

## 2026-11-29 最新续接点：六来源目录实时复核

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`，本地领先 origin 3 个提交。原有 API、CLI、Gemini、评测和文档等混合修改继续保留；本轮未暂存、提交、重置或清理。
- `已实现` 官方公开目录适配器为 OpenAI、Anthropic、Google Gemini、DeepSeek、xAI、Mistral 六家固定第一方来源；ID 精确匹配或使用官方显式 alias。Mistral HTML 仅接受与官方详情 URL 关联的显式 ID/alias，不用页面 slug 猜 model ID。全池边界为 64 routes、73 docs、32 MiB。
- `已验证` 隔离实时刷新覆盖 xAI generation、Mistral generation、Mistral embedding，三条都 `matched`、detail `parsed`。当前安全 route reader 读取 2 generation 和 2 dedicated routes，正式目录刷新 4/4 matched、4/4 detail parsed，provider 计数 OpenAI 1、Google 3，缓存 6 index、4 detail、2 pricing，共 12 份公开文档。现有登记库与当前匹配身份一致：capability 2/2、generation public binding 2/2、dedicated binding 2/2。
- `Mistral 覆盖` 已刷新索引含 82 个唯一模型详情路径；65 个路径有身份记录，55 个有可用显式 ID，27 个页面无可用 ID而跳过。当前池没有 Mistral route，故这些 55 项只有 `index only`；本轮临时解析的 Mistral 详情不保留在用户缓存中。
- `失败原因更正` 首次 Mistral 扫描的实际失败是部分条目缺少或提供空 model ID；先前把原因报告为越域重定向不准确。代码现对缺失 ID 项跳过，对有身份冲突的条目仍失败关闭；复跑后六来源扫描通过。
- `写入边界` 本轮只刷新 profile 相邻 `official-model-catalog.json`；没有修改 API profile、capability registry、public binding registry 或 credentials，没有读取 Key/Credential Manager，也没有发 Provider 请求。
- `验证` 定向目录/UI/store 回归 95 项通过；Windows keyboard TTY `tests\run_windows_api_pool_tui_smoke.py --profile-catalog-scan` 在 PTY 下通过，合成三类 route 一次确认登记 3 条。整仓 `scripts\run_unit_tests.py` 为 1,660 项通过、9 项 Windows 能力跳过；`tests\run_tests.py` 为 7 项本机 mock E2E 通过。受影响文件 `py_compile`、`git diff --check`、864 个本地 Markdown 文件目标及本次新增标题锚点检查通过。非 PTY smoke 遇 EOF，不计通过。
- `未完成` 当前六家适配器不等于全部主流厂商；价格、端点、全部特性和非 route 模型详情没有全面结构化/抓取，tokenizer 仍未知。下一步按已确认 provider 集合及实际 unmatched route 定义覆盖矩阵，逐字段补 provenance 与 fixture；不可声称互联网范围穷尽。
- `关键文件` [目录适配器](../../official_model_catalog.py)、[目录解析测试](../../tests/test_official_model_catalog.py)、[Windows capability TUI](../../scripts/configure_api_pool.py)、[当前方案](../model-provider-configuration-plan.md#2026-11-29-xai-mistral-来源扩展与当前池刷新)、[验证记录](../development.md#2026-11-29-xai-mistral-来源扩展与实际池刷新)。

## 2026-11-29 历史续接点：全池模型资料批量登记

- `历史续接点` 该检查点记录 xAI/Mistral 实施前一阶段；当前状态见上方“六来源目录实时复核”。
- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`，本地领先 origin 3 个提交。工作区原有 API、CLI、Gemini、评测和文档等混合修改均保留；未暂存、提交、重置或清理。
- `参考资料` 已读取引用的“翻译工作流计划方案”最新可见会话。可沿用约束是固定第一方 HTTPS 文档来源、精确 model ID/明确 alias 匹配、失败保留旧缓存、凭据不进入公开目录请求；“全部主流厂商/全部公开字段”没有可验证的穷尽清单，旧计划中的逐条确认已由当前批量预览入口更新。
- `已完成` `/api-capabilities` 可将所有唯一匹配、身份已核验、详情已解析且模型类型相符的 route 一次预览、一次确认并批量登记；也保留单 route 路径。generation 同时写入 capability registry 和 public binding，Decision/Embedding 写入专用 binding。public binding v2 保存精确 route 身份、结构化字段和 index/detail/pricing 文档来源哈希；v1 可读，显式写入时升级。跨 registry 文件无事务，单 route 幂等重跑可恢复。
- `已验证` 当前本地目录缓存经正式 Windows `--manage-capabilities --line-mode` 导入当前 API 池：4/4 matched、4 成功、0 拒绝、0 跳过、0 失败；安全 loader 复核 2 条 generation capability、2 条 generation public binding、2 条专用 binding。未读凭据、未改 API profile、未联网或请求 Provider。隔离 synthetic keyboard TTY 批量扫描亦通过，三类 route 均登记成功。
- `验证命令` 定向 `.venv\Scripts\python.exe -m unittest tests.test_public_model_binding_store tests.test_model_capability_ui tests.test_api_pool_diagnostics tests.test_official_model_catalog tests.test_windows_api_pool_tui_smoke -q`：91 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,656 项、9 项平台跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过。受影响 Python 文件 `py_compile` 与 `git diff --check` 通过；README 及 5 份活动 Markdown 的 856 个本地链接目标缺失 0，不含锚点检查。
- `当前边界` adapter 只有 OpenAI、Anthropic、Google Gemini、DeepSeek；已抓取页面保留完整 Markdown 与 URL/time/SHA-256，但结构化 parser 只覆盖方案矩阵中的字段，价格为 `source-only`，Tokenizer 保持 unknown。公开资料不能验证用户配置的第三方 endpoint 实际转发身份、定价或兼容性。
- `下一步` 先以项目已确认的“主流厂商”范围或当前安全 route ID 形成可验收 provider 清单，再逐家扩展官方 adapter；补字段覆盖矩阵、解析器 fixture、缓存失败回退和 schema 兼容验证。按仓库证据不要声称覆盖全部互联网信息。之后 K5 仍须单独取得并验证与知识 generation route 精确匹配的 tokenizer artifact/hash。
- `关键文件` [目录 adapter](../../official_model_catalog.py)、[公开绑定 store](../../public_model_binding_store.py)、[API 向导](../../scripts/configure_api_pool.py)、[模型/API 方案](../model-provider-configuration-plan.md#2026-11-29-全池登记与字段覆盖)、[开发验证](../development.md#2026-11-29-全池批量登记与字段覆盖补充)。

## 2026-11-29 官方模型目录与定价来源续接点

- `历史快照` 本节记录 xAI/Mistral 接入前的四来源目录状态；当前情况见本交接顶部“六来源目录实时复核”。
- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作区原有 API、CLI、Gemini、评测和文档混合修改仍在；本次没有暂存、提交、重置或清理。
- `会话依据` 已阅读“翻译工作流文档体系”“翻译工作流计划方案”和“翻译工作流开发实施（旧）”引用会话。当前方向按用户最近约束聚焦 Windows API 池公开模型资料：抓取可核验第一方信息，精确匹配已配置 route，并避免把官方型号当作第三方渠道身份认证。
- `已完成` `official_model_catalog.py` 为 OpenAI、Anthropic、Google 添加独立定价页来源；DeepSeek 定价与模型目录同页。全池刷新现抓取所有精确匹配 route 的唯一详情页，最多 64 条 route；缓存硬上限为 71 份文档、32 MiB。公开 GET 的临时连接/HTTP 故障最多重试 3 次，抓取失败、文档数或字节超限不会替换旧快照；格式不识别的详情仍保留原文并标记 `unrecognized`。
- `已验证` Clash 代理下四家目录和三份独立价格页分别 HTTP 200。安全读取当前非秘密 route 后刷新公开缓存：4/4 匹配、4/4 detail parsed，快照 4 index、4 detail、2 pricing，共 10 份。正式 line-mode 缓存导入逐条确认 4 条 route，登记 4、拒绝 0、跳过 0、失败 0；loader 复核 2 条 generation capability 与 2 条专用 binding 精确对应当前 route。之后 PTY `tests\run_windows_api_pool_tui_smoke.py --profile-catalog-scan` 使用隔离缓存完成三类 synthetic route 匹配和登记，profile/cache 字节不变、无凭据读取或网络请求。没有读取真实凭据、发送 Provider 请求或修改 API profile。
- `已验证` 目录/UI/store 定向回归 36 项通过；全池扫描六模型 fixture 证明所有匹配详情均抓取，缓存超限保持旧快照。整仓单测 1,653 项运行、9 项 Windows 能力跳过、0 失败（162.860 秒）；mock E2E 7 项通过（212.365 秒，退出码 0）；相关 `py_compile` 与 `git diff --check` 通过。E2E 的 content-filter 和段落对齐错误来自预期负向 fixture。
- `当前边界` 定价及其它未解析内容仍以带 URL/时间/hash 的完整 Markdown 缓存为主，未结构化进 generation capability / public binding registry。来源固定为 OpenAI、Anthropic、Google Gemini、DeepSeek 四家，不等于覆盖全部主流厂商或所有公开字段；Tokenizer 仍未知，官方 model ID 不验证中转渠道实际身份。下一步按当前 API 池建立 provider × model × field 覆盖矩阵，明确结构化、仅原文、未发布和未知状态；单价不得合并不同模型、token 类别、缓存/批处理、服务层级或有效期。
- `下一步` 以当前非秘密 API route 为目标建立 provider × model × field 覆盖矩阵，逐项将字段标为 `parsed`、`source-only`、`not-published` 或 `unknown`；先确定哪些字段需要可查询结构化登记，再为每个字段设计 schema 兼容、来源 provenance 和 fixture。特别是价格须保留模型、输入/输出类别、缓存/批处理、服务层级和有效时间差异，不应压成单价。保持未知 tokenizer；K5 仍须单独取得与知识 generation route 精确匹配的 tokenizer artifact/hash。
- `关键文件` [官方目录适配器](../../official_model_catalog.py)、[API 配置入口](../../scripts/configure_api_pool.py)、[目录测试](../../tests/test_official_model_catalog.py)、[模型/API 方案](../model-provider-configuration-plan.md#2026-11-29-api-池全路由公开目录实施状态)、[项目状态](../project-status.md#2026-11-29-官方目录重试与定价来源覆盖)、[开发验证记录](../development.md#2026-11-29-官方目录重试与定价来源覆盖)。

## 2026-11-29 历史续接点：当前 API 池目录登记完成

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。保留原有混合 API/CLI/Gemini/评测/文档工作区修改；没有暂存、提交、重置或清理。
- `已完成` `official_model_catalog.py` 增加 DeepSeek 固定官方文档源、索引解析及显式旧名 alias 精确匹配；单次快照上限调整为 4 份索引加 5 份详情。`public_model_binding_store.py` 接受 `documented alias` 匹配依据，相关单元测试已添加。
- `已验证` Clash 代理下将 DeepSeek 官方公开 Markdown 刷入隔离临时目录，以合成 route 完成解析。随后安全 route reader 获取当前池 4 条非秘密 route，以四家来源刷新索引和详情，4/4 精确匹配、详情均解析成功；配置所有者在 TUI 中逐条确认登记。正式 store loader 复核到 8 份文档、2 条 generation capability 和 2 条专用 public binding。
- `验证结果` 定向 `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_model_capability_ui tests.test_public_model_binding_store -q`：33 项通过；4 个受影响 Python 文件 `py_compile` 通过。`tests\run_windows_api_pool_tui_smoke.py --profile-catalog-scan` Windows keyboard TTY 全池 synthetic smoke 通过。整仓 `scripts\run_unit_tests.py`：1,650 项运行、9 项 Windows 能力跳过、0 失败；`tests\run_tests.py`：7 项 loopback mock E2E 通过（222.048 秒，退出码 0）。输出中 safety-filter/段落数量异常属于预期负向 fixture。README 及 5 份活动文档的 843 个本地链接目标检查通过，`git diff --check` 通过；未校验标题锚点。
- `当前边界` 当前配置池 4 条 route 已匹配并登记；DeepSeek 价格仍只在原始 Markdown。四家来源和受限 parser 不等于全部主流模型/全部公开信息。登记保留逐 route 确认，Tokenizer 仍未知，K5 未解锁。
- `下一步` 后续 route 若出现未匹配 provider/model ID，再按第一方来源增加 adapter 和字段解析；扩展结构化公开字段时补充来源证据及 fixture。K5 仍需与实际知识 route 精确匹配且 hash 可验证的 tokenizer artifact，不运行 `/knowledge-plan`。
- `关键文件` [官方目录 adapter](../../official_model_catalog.py)、[公开模型绑定 store](../../public_model_binding_store.py)、[目录测试](../../tests/test_official_model_catalog.py)、[binding store 测试](../../tests/test_public_model_binding_store.py)、[方案](../model-provider-configuration-plan.md#2026-11-29-deepseek-官方源接入)。

## 2026-11-29 登记后 K5 状态

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`，本地领先 origin 3 个提交。工作区原有 API/CLI/Gemini/评测/文档混合改动全部保留；本检查点仅追加文档，无暂存、提交或清理。
- `已完成` 按安全非秘密 route reader 对配置池中的 2 条 generation、2 条 Decision/Embedding route 刷新官方索引及匹配详情；4 条均精确匹配、详情解析成功。配置所有者通过 TUI 对每条记录分别确认。generation capability 与专用 public binding loader 分别复核到 2 条记录；不在本交接记录具体 route/model/endpoint。
- `实际写入边界` 官方 Markdown 目录缓存及非秘密能力/公开绑定 registry 已更新到 API profile 相邻目录；API profile、route、职责、授权和凭据没有改写。没有读取 Key/Credential Manager，也没有发 Provider 请求。profile 诊断包含 legacy schema 提示；未执行迁移。
- `当前阻断` `load_api_profile_knowledge_capability()` 返回 `API_DIAG_TOKENIZER_UNKNOWN`。尚无已登记且来源/hash 可验证、与实际知识 generation route 精确匹配的 tokenizer artifact。没有执行 `/knowledge-plan`、选择 bundle 或读取书籍内容。
- `验证` 本轮安全读取输出仅包含计数与状态码：2 generation routes、2 dedicated routes、2 generation records、2 dedicated bindings；能力状态 `API_DIAG_TOKENIZER_UNKNOWN`。相关目录实现此前定向测试 25 项通过、Windows synthetic TTY 与整仓 1,647 项单测（9 项平台跳过）、7 项 mock E2E 通过；本轮未改代码、未重复跑测试。文档链接和 `git diff --check` 在本检查点追加后待复验。
- `下一步` 先找到官方或明确用户提供、可与实际模型精确关联的 tokenizer artifact；核实其来源、SHA-256、上下文及输出限额，导入后通过安全 helper 达到 `CAPABILITY_READY`。之后只运行本地只读 `/knowledge-plan` 并记录预算；真实知识生成仍须另行满足用途、route、费用预算和操作者确认。
- `范围/回滚` 当前持久化登记覆盖 OpenAI、Anthropic、Google Gemini、DeepSeek 四家来源；详情抓取和结构化字段仍有限，不等于所有主流模型的全部公开信息。官方身份匹配不证明第三方 endpoint 实际转发。目录刷新失败保留先前有效缓存，单 route 登记可重扫续办。不要移除或迁移现有用户 registry/profile；如 tokenizer 证据不足，保持 K5 阻断。

## 2026-11-29 历史检查点：API 池 route 扫描初版

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`，本地比 origin 超前 3 个提交。工作树包含既有 API、CLI、Gemini、评测和文档混合修改；本阶段变更仍未暂存或提交，其他改动全部保留。
- `已实现` `official_model_catalog.py` 扫描安全 route descriptor，最多 64 route；单次缓存 3 份官方索引和最多 5 个详情页。扫描后可逐条审阅并确认所有已核验精确匹配项；generation、Decision、Embedding 进入各自登记库。generation 已有能力值保留，与旧 context 冲突的公开限制跳过。详情请求失败保留旧快照。
- `已验证` 当前增量 `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_model_capability_ui -q`：25 项通过；全量单测 1,647 项运行、9 项 Windows 能力跳过，mock E2E 7 项通过。Windows keyboard TTY `tests\run_windows_api_pool_tui_smoke.py --profile-catalog-scan` 从隔离缓存扫描并逐条确认三类 synthetic route，检查 profile/cache 稳定、无凭据读取和无网络请求。当前配置的 4 条安全 route 均匹配且详情解析；官方文档只写入隔离临时目录。
- `关键文件` [目录抓取、匹配与缓存](../../official_model_catalog.py)、[API 向导](../../scripts/configure_api_pool.py)、[公开资料绑定](../../public_model_binding_store.py)、[目录测试](../../tests/test_official_model_catalog.py)、[Windows TTY runner](../../tests/run_windows_api_pool_tui_smoke.py)；现状与方案分别见[项目状态](../project-status.md#2026-11-29-api-池全路由官方模型匹配)、[模型/API 配置方案](../model-provider-configuration-plan.md#2026-11-29-api-池全路由公开目录实施状态)。
- `剩余范围` 官方源仅 OpenAI/Anthropic/Google；每次最多抓取 5 个唯一详情，未覆盖全部主流厂商，也未将所有公开属性结构化。官方 model ID 匹配不认证中转端点身份，Tokenizer 仍未知。已配置 route 均匹配，按后续发现的 unmatched ID 决定是否扩源；K5 预算预检仍需精确 tokenizer/context/output 登记及安全 helper 复核。
- `验证完成` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,647 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败。`py_compile`、文档链接目标检查和 `git diff --check` 仍需在更新 handoff 文档后复跑。E2E 的 HTTP 均发往本机 mock；不代表真实 Provider 验收。
- `下一步` 复核本阶段差异和工作树状态后，依据当前已配置 route 需要补强字段来源或未来 unmatched ID 扩展第一方 adapter；不读取/记录凭据、不推断渠道映射或 tokenizer。随后继续 K5：获取精确模型匹配的 tokenizer 证据、核验 context/output 和运行 `/knowledge-plan` 只读预检。
- `回滚` 刷新或详情失败不替换有效缓存；拒绝/取消登记不更改 API profile。只调整模型目录代码、相应测试和关联状态/方案文档，继续保留其余混合工作区改动，不暂存、提交、重置或清理。

## 2026-11-29 Gemini D1/E2 公开资料绑定续接点

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。检查时 worktree 已有多项混合 API、CLI、Gemini、评测及文档改动；本阶段保留，不暂存、不提交、不重置、不清理。
- `已实现` `/api-capabilities` 选择器已包含安全读取的专用 `@decision`/`@embedding` route。新增 `public_model_binding_store.py`，独立保存公开元数据并精确绑定 route/provider/protocol/model/endpoint SHA-256，含官方详情 URL、抓取时间和正文 SHA-256。Decision 零输出 token 与 Embedding 维度字段不会进入 generation capability schema。导入需查看缓存/刷新结果并输入 `yes`；按 route 可移除登记。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_public_model_binding_store tests.test_api_pool_diagnostics tests.test_model_capability_ui tests.test_windows_api_pool_tui_smoke -q`：64 项通过；受影响 Python 文件 `py_compile` 通过。Windows keyboard TTY `tests\run_windows_api_pool_tui_smoke.py --decision-catalog-import` 与 `--embedding-catalog-import` 均通过隔离缓存导入，并检查 profile、公开目录缓存、generation registry 字节不变、未读凭据、无凭据泄漏。整仓单测 `scripts\run_unit_tests.py` 为 1,639 项通过、9 项 Windows 能力跳过；mock E2E `tests\run_tests.py` 为 7 项通过；`git diff --check` 与文档链接目标检查通过。真实网络/Provider 请求均未发送。
- `关键文件` [route reader](../../api_pool_diagnostics.py)、[API capability TUI](../../scripts/configure_api_pool.py)、[public binding store](../../public_model_binding_store.py)、[store tests](../../tests/test_public_model_binding_store.py)、[Windows TTY runner](../../tests/run_windows_api_pool_tui_smoke.py)；阶段验证见[开发记录](../development.md#2026-11-29-gemini-decision-与-embedding-公开模型资料登记-windows-tty)。
- `当前范围` 官方来源仍只有 OpenAI、Anthropic、Google Gemini；每次 refresh 抓三家索引和所选模型详情，不是全部主流供应商/所有公开字段，也未批量处理 profile 的所有模型 ID。官方资料不认证第三方转发渠道映射，Tokenizer 仍须独立核验。
- `下一步` 按[模型/API 配置方案](../model-provider-configuration-plan.md#2026-11-29-公开模型信息覆盖范围补充)，从非秘密 profile route model IDs 列出尚无第一方来源适配器的 ID；逐家确认并增加 adapter、详情字段解析和 fixture，保持 unmatched 不模糊匹配。之后才继续 K5：真实知识 generation route 的精确 tokenizer/context/output registry 和 `/knowledge-plan` 本地预检。
- `复跑` `.venv\Scripts\python.exe -m unittest tests.test_public_model_binding_store tests.test_api_pool_diagnostics tests.test_model_capability_ui tests.test_windows_api_pool_tui_smoke -q`；`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --decision-catalog-import`；`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --embedding-catalog-import`；`.venv\Scripts\python.exe scripts\run_unit_tests.py`；`.venv\Scripts\python.exe tests\run_tests.py`；`git diff --check`。

## 2026-11-29 官方模型目录缓存导入 TTY 续接

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。继续保留既有混合工作区改动；未暂存、提交或清理。
- `已实现` `tests/run_windows_api_pool_tui_smoke.py --catalog-import` 创建临时 `gpt-4.1` profile 和校验过哈希的官方文档缓存，经真实 `/api-capabilities` keyboard TUI 完成缓存读取、精确 ID 匹配、字段展示、`yes` 确认和 registry 写入。
- `已验证` smoke 断言 context/input/output 与逐字段来源、tokenizer unknown、API profile 和 catalog cache 字节不变、无凭据读取且 registry 不含凭据引用。交互运行输出 `Windows API official catalog cache import TUI smoke passed.`；相关定向单测 28 项通过，两个测试文件 `py_compile` 通过。
- `变更` `tests/run_windows_api_pool_tui_smoke.py`、`tests/test_windows_api_pool_tui_smoke.py`、`docs/development.md`、`docs/project-status.md`、`docs/roadmap.md`、`docs/model-provider-configuration-plan.md` 和本交接。
- `当前阶段` 一个生成 API route 的官方目录精确匹配与确认登记已覆盖 line mode 和 keyboard TTY；此结果只验证 synthetic 缓存导入，不验证新鲜网络抓取、真实 route 映射或 Provider 行为。
- `下一步` 按 `docs/model-provider-configuration-plan.md#2026-11-29-公开模型信息覆盖范围补充` 推进 route coverage：使用不读凭据的安全 API route metadata，把当前 profile 中的生成、Decision、Embedding 请求 ID 逐项匹配；为专用 Decision/Embedding route 设计独立的非秘密资料记录，再根据出现的模型 ID 增加第一方资料 adapter。仍缺 K5 精确 tokenizer/context/output 登记；不得把公开上游值当成中转渠道认证或猜测 tokenizer。
- `验证命令` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --catalog-import`；`.venv\Scripts\python.exe -m unittest tests.test_windows_api_pool_tui_smoke tests.test_model_capability_ui tests.test_official_model_catalog -q`；`.venv\Scripts\python.exe -m py_compile tests\run_windows_api_pool_tui_smoke.py tests\test_windows_api_pool_tui_smoke.py`。

## 2026-11-29 Gemini Decision 与 Embedding TTY 续验

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作区已有混合 API/CLI/Gemini/评测/文档改动，全部保留；未暂存、提交、重置或清理。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_model_capability_store tests.test_model_capability_ui tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_translation_decision_shadow tests.test_tm_decision_trial tests.test_embedding_provider_unit tests.test_gemini_embedding_batch tests.test_tm_embedding_trial tests.test_knowledge_extraction_plan tests.test_translator_cli -q`：526 项通过、1 项 Windows 能力跳过。
- `已验证` Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-decision-probe`：saved-binding Decision 1 probe 通过；单个 loopback 请求验证 Noul/Choice/Score，37 input tokens 与 7 cached-token compatibility telemetry；profile 不变、synthetic credentials 隔离。`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-embedding-probe`：countTokens 返回 8 后才发送 embedding，收到 768 维 synthetic vector；profile 不变、synthetic credentials 隔离。
- `已验证` Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-decision-probe-429`：单条 loopback Decisions 请求返回 HTTP 429，向导报告 `rate_limited` 且不重试、不 fallback；profile 字节不变、synthetic credentials 隔离。
- `续验` `.venv\Scripts\python.exe -m unittest tests.test_windows_api_pool_tui_smoke tests.test_api_pool_probe tests.test_api_pool -q`：186 项通过、无跳过；`git diff --check` 通过。
- `安全边界` 上述 probe 均由 runner 将 SDK 定向到 `127.0.0.1`，不读取用户真实 API profile/Key/凭据、不访问 Google endpoint，不发送项目源文或译文。cached-token 字段仅是 loopback compatibility telemetry，不代表真实服务契约、缓存能力或费用。未运行真实 Google 调用。
- `当前断点` 本地 TTY、四协议与 Gemini 专用 SDK 请求契约已验证；用户实际知识 route 的 capability 仍未知，安全 helper 保持 `API_DIAG_CAPABILITY_UNKNOWN`。继续按下方[API capability 向导续接](#2026-11-29-api-capability-向导续接)登记精确 tokenizer/context/output/source，再运行 `/knowledge-plan`；不从 API 池配置或模型别名猜测能力。

## 2026-11-29 API capability 向导续接

- `已实现` `/api-capabilities` 在采集前提示精确 API/protocol/model/endpoint binding、`/knowledge-plan` 所需的 tokenizer/context/output/source，以及 unknown 时不得按模型名推测；明确本操作不读 Key、不联网、不改 API profile。
- `已验证` capability UI/store/diagnostics/knowledge-plan 定向测试 76 项通过；交互 PTY Windows keyboard TTY `--capabilities` smoke `PASS`，临时 profile 字节保持不变，registry 只含一条 synthetic 记录。无 TTY 初次执行遇到 EOF、未保存；PTY 重跑通过。`git diff --check` 通过。
- `当前断点` 真实知识 route 能力仍未登记，旧诊断 `API_DIAG_CAPABILITY_UNKNOWN` 仍适用；这次只改善操作指引，没有登记或推断任何 capability 值。
- `下一步` 配置所有者在 `.venv\Scripts\python.exe run_translator.py` 中运行 `/api-capabilities`，为实际 `KNOWLEDGE_MODEL` 或已确认 fallback route 填入有来源依据且匹配的 tokenizer/context/output/source。完成后安全 helper 复核必须返回 `CAPABILITY_READY`，再运行 `/knowledge-plan` 本地预检。继续遵守不读 Key、不做真实 Provider 请求；试点内容生成另需独立用途授权和费用预算。

## 2026-11-29 K5 能力登记复核

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；工作树仍有混合 API、CLI、Gemini、评测与文档修改，全部保留。
- `已核实` 用户说明 API 池已配置。通过 `load_api_profile_knowledge_capability()` 安全本地路径复核，知识职责 route 可解析但无精确 capability registry 命中，结果 `API_DIAG_CAPABILITY_UNKNOWN`。此检查不读取 Key/Credential Manager、不联网；本轮未输出任何路由或 tokenizer 值。
- `未执行` 缺少可核验的 tokenizer/context/output 能力登记，未运行 `/knowledge-plan`，未读取 bundle marker 或章节正文。
- `下一步` 在 Windows 统一入口 `.venv\Scripts\python.exe run_translator.py` 中执行 `/api-capabilities`，选择分配给 `KNOWLEDGE_MODEL` 的实际 API（若该职责沿用现有 fallback，则登记对应 fallback API），并依据有来源的资料填写本地 tokenizer、context window、max output 和来源信息。不得按模型名称猜测这些值。随后重跑安全 helper；只有返回 `CAPABILITY_READY` 才继续 `/knowledge-plan` 的本地预算预检。
- `验证` 安全 helper 输出 `API_DIAG_CAPABILITY_UNKNOWN`。`.venv\Scripts\python.exe -m unittest tests.test_model_capability_ui tests.test_api_pool_diagnostics tests.test_knowledge_extraction_plan tests.test_translator_cli -q`：193 项通过、1 项平台能力跳过。Windows interactive TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --capabilities`：`PASS`；temporary profile 字节不变，sibling registry 只有一条 synthetic 能力记录且不含 credential reference/Key。首次无 TTY 启动收到 EOF、未保存；PTY 重跑通过。没有真实 Provider 请求。
- `续验` 2026-11-29 当前工作树 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,615 项通过、9 项 Windows 能力跳过；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过，runner 退出码 0（240.301 秒）。E2E 的 content-filter/段落错配日志来自预期负向 fixture，HTTP 仅访问本机 loopback。
- `复验` 本轮再次运行 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,615 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项通过、退出码 0（317.842 秒）。E2E 的拒绝/段落错配堆栈来自预期负向 fixture，请求仅发往本机 mock server；`git diff --check` 通过。
- `保留/回滚` 原能力提示实施阶段仅更新本交接和 `docs/development.md`；未触碰 profile、能力 registry、凭据、bundle 或项目文本，也未暂存、提交或回滚任何文件。

## 2026-11-29 最新续接点：Google Interactions xhigh 协议校验与 TTY

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；工作树有混合 API/CLI/Gemini/评测/文档修改，全部保留，未暂存、提交、重置或清理。用户说明 API 池已配置；本阶段未访问真实 profile、Key 或 Credential Manager。
- `依据` Google Interactions API reference 当前 `ThinkingLevel` 列出 `minimal/low/medium/high/xhigh`；thinking guide 的模型支持值不统一。参考[Interactions API reference](https://ai.google.dev/api/interactions) 和[Thinking guide](https://ai.google.dev/gemini-api/docs/thinking)。
- `已实现` Google serializer 与 capability registry 校验接受五个原生枚举值并拒绝 `extra_high` 作为原生值；职责级 Extra High 是内部意图，需精确模型能力登记映射后才变成 `xhigh` 或该 route 登记的其它值。缺少匹配记录仍保持不发送参数。Decision 1 与 Embedding 2 专用 API 不受影响。
- `已验证` 定向单测 67 项通过；Windows keyboard TTY Google runner 通过，验证 synthetic profile v15 `INITIAL_MODEL=extra_high`、synthetic registry `extra_high=xhigh`、runtime-to-loopback 原生字段和 unknown 能力省略分支。Chat Completions TTY runner 亦通过。全量 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,615 项通过、9 项 Windows 能力跳过；mock E2E `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过、退出码 0；受影响 Python 文件 `py_compile` 与 `git diff --check` 通过。E2E 的负向 fixture 会打印预期 pipeline exception 日志，全部请求均为本机 loopback。
- `未验证/风险` 未连接真实 Google 或任一 Provider。官方协议枚举不证明每个真实模型、API 版本或渠道支持 `xhigh`；如请求被拒绝，应为精确 route 清除/调整 mapping 或置为 unknown，保持服务默认。E1/G3 质量门禁、用户数据授权和真实调用预算仍是独立前置。
- `当前断点` 本地 xhigh 协议收紧与 TTY smoke 已完成；等待当前工作区回归与 diff 核查后，返回 K5：实际知识 route 尚缺 tokenizer/context/output 能力登记，需先安全核对非秘密 registry，再运行 `/knowledge-plan` 本地预算预检。现有交接见下节 K5 记录。

## 2026-11-28 最新续接点：K5 知识预算预检门禁

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作树仍含混合 API、CLI、Gemini、评测及文档改动；全部保留，未暂存、提交、重置或清理。
- `已核实` 用户说明 API 池已配置。`load_api_profile_knowledge_capability()` 仅用于非密钥 route/capability 检查：知识职责 route 可解析，但无精确能力 registry 命中，返回 `API_DIAG_CAPABILITY_UNKNOWN`。未访问 Credential Manager、未读取 Key、未联网。
- `已核实` SourceArchive、RAWs_AI 和外部人读版根目录存在；发现两个 bundle-set marker，但未读取 marker 内容、未验证哪一个代表当前输入，也未读章节原文。知识预算预检因此尚未执行。
- `已实现/验证` `tests/test_knowledge_extraction_plan.py` 覆盖 unknown capability 在 bundle planner 前停止；`tests/test_translator_cli.py` 断言 TUI 不提示、不启动子进程并给出 `/api` 与 `/api-capabilities` 恢复入口。计划器定向测试 12 项、整仓单测 1,610 项通过（9 项 Windows 能力跳过），mock E2E 7 项通过；CLI `--help` 与 `git diff --check` 通过。
- `当前断点` R8c-1 至 R8c-5 的 Windows 本地四协议配置/runtime 验收已完成；K5 本地预算预检尚未就绪。统一 CLI 已验证会在前置失败时提示恢复入口。需要配置所有者在 `/api-capabilities` 中，为知识 route 登记与精确模型/route 匹配、具有来源依据的 tokenizer 文件及 context/output 限额。
- `下一步` 用户完成能力登记后，重新调用安全 helper 确认 registry 精确命中，再经 `/knowledge-plan` 选择当前 verified bundle 并输入字符、message/safety/call limits 做无网络预检；检查结果中的调用下限与最大调用数后，才讨论独立的真实 Provider 执行授权、接收用途和费用上限。不能因 API 池已配置而跳过模型能力登记或真实调用前确认。
- `风险/回滚` 本轮仅修改测试与文档，未改 API 配置、bundle、原文、凭据或运行时代码；所有既有工作区改动保持原样，不执行 Git 回滚/清理。完整验证边界见[开发记录](../development.md#2026-11-28-k5-知识预算预检能力门禁)。

## 2026-11-28 最新续接点：R8c-5 Windows TTY 与四协议组合验收

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作树含既有混合 API、CLI、Gemini、评测和文档改动；全部保留，未暂存、提交、重置或清理。用户已说明真实 API 池配置完成；本任务未读取真实 profile、Key 或 Credential Manager。
- `已实现` `tests/run_windows_reasoning_tui_smoke.py` 对每个协议启动隔离 Windows keyboard TTY，保存 v15 `INITIAL_MODEL=high`、登记本地 synthetic supported capability，执行 runtime loopback 并检查各协议 native field；改为 unknown 后确认 native field 缺席。profile 字节发送前后相同，无明文 Key；synthetic credential 和临时 profile 由 runner 清理。
- `已验证` 四条命令均通过：`.venv\Scripts\python.exe tests\run_windows_reasoning_tui_smoke.py --protocol openai-compatible-chat`、`--protocol openai-responses`、`--protocol anthropic-messages`、`--protocol google-interactions`。定向 `.venv\Scripts\python.exe -m unittest tests.test_model_reasoning_runtime tests.test_api_pool_reasoning_intents tests.test_api_pool_runtime tests.test_api_protocols tests.test_pipeline_contracts -q` 通过 242 项；全量 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 1,609 项、退出码 0；mock E2E `.venv\Scripts\python.exe tests\run_tests.py` 通过 7 项、退出码 0；新增 smoke/runtime 测试 `py_compile` 通过。
- `当前状态` R8c-1 至 R8c-5 本地 Windows API 配置与推理意图路径已完成；拒绝授权边界由现有配置测试覆盖，但不属于新 composite TTY 测试。真实 endpoint 原生参数支持、译文质量收益、Ubuntu TTY/Secret Service、部署及整个翻译工作流仍未验收。
- `下一步` 先对照[路线图](../roadmap.md)选择 R8c 之后的下一项项目阶段；如需真实 Provider 验收，需另外确认 endpoint、合成/真实数据边界、预算和退出条件。继续前复查 Git 状态并保留混合修改，不暂存或提交。

## 2026-11-28 最新续接点：R8c-4 职责推理意图精确 runtime

- 基线仍为 Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；检查时工作树含既有 API、CLI、Gemini、评测及文档混合修改。所有用户修改保留，未暂存、提交、重置或清理。用户称 API 池已配置；未读 profile/Key/Credential Manager。
- `已实现` v15 profile 意图以非秘密 JSON 进入 runtime；saved-profile SHA-256 核验防止配置变化后使用陈旧意图。`UnifiedAgent` 按实际 provider、endpoint fingerprint、protocol、model ID 精确匹配能力 registry，仅 supported 且 evidence 为 documentation/local contract/endpoint test 时传递原生值；配置者自述不单独够格。Fallback 独立匹配，Gemini Decision 1/Embedding 2 不使用此字段。
- `已实现` 角色已绑定翻译、标注、一般/复杂校对、反思、润色、返工、终审及独立知识抽取/综合/审核调用点。Chat 使用 SDK `extra_body`，其他三协议走 REST adapter native option。知识运行身份或请求哈希绑定有效生成选项；profile/registry 映射变化会在下次发送前停止。无推理参数专项重试，既有 fallback 条件不变。
- `已验证` 最新定向回归 `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_unit tests.test_knowledge_ai_review tests.test_model_reasoning_runtime tests.test_api_pool_reasoning_intents tests.test_api_pool_runtime tests.test_api_pool tests.test_api_protocols tests.test_pipeline_contracts -q`：443 项通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,609 项运行、退出码 0；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、退出码 0。受影响文件 `py_compile` 与 `git diff --check` 通过。
- `当前断点` R8c-4 runtime 实施及验证已完成，知识抽取/审核独立调用点已纳入。R8c-5 尚未完成：新增或扩展 Windows keyboard TTY composite，先用隔离 synthetic profile 在 `/api` 保存职责意图，再为隔离 route 登记精确能力并执行四协议 loopback request，同时断言 unknown 能力不传 native 字段。R8c-3 已单独通过 TTY profile 保存/回读，但不能替代该组合验收。
- 本轮 E2E/runtime HTTP 测试均发往本机 loopback；没有读取用户 API profile/Key/Windows Credential Manager，没有外部 Provider 请求。真实 endpoint 的 native reasoning 字段和值支持性未知，registry 声明不能替代实际授权探测。继续前应先复查 Git 状态，保留全部混合用户修改，不暂存或提交。

## 2026-11-28 最新续接点：R8c-3 职责推理意图 profile v15

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作树存在 API、CLI、Gemini、评测和文档等混合修改；当前阶段未暂存、提交、重置或清理。用户已告知 API 池完成配置；没有检查真实 profile、密钥或 Credential Manager。
- `已实现` `api_pool_store.py` 支持 profile v15 的 `reasoning_intents`（职责到 `light/medium/high/extra_high`）；v1–v14 兼容读取。新建 profile 默认空映射；旧 profile 的普通编辑不升级；`scripts/configure_api_pool.py` 的职责意图菜单经逐项设置和输入 `yes` 后才显式升级，并沿用既有凭据事务。当前 production runtime 未消费此字段。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_reasoning_intents tests.test_api_pool tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_api_protocols tests.test_pipeline_contracts tests.test_translator_cli tests.test_windows_api_pool_tui_smoke -q`：556 项运行、1 项 Windows 能力跳过、0 失败。Windows keyboard TTY 命令 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-reasoning-intents` 经真实统一 CLI 菜单创建隔离 synthetic profile，保存 `INITIAL_MODEL=high`，重新打开菜单看到已存 High 高亮。runner 检查 profile v15、Key 不在 JSON、合成 Credential Manager 引用清理、无 registry 和无 endpoint request。整仓单测 1,598 项运行、9 项能力跳过；mock E2E 7 项通过、0 失败。
- `安全边界` 只写入 runner 创建的临时 `LOCALAPPDATA` profile；Windows Credential Manager 使用随机 synthetic 引用且由 smoke 清理验证。未读取用户的配置/凭据，没有真实 Provider 请求。TTY 验证不证明真实模型或转发端点能力。
- `当前断点` R8c-3 完成，下一步 R8c-4：在生产请求构造点按职责、实际 route 的 provider/endpoint digest/protocol/model 精确查 capability registry；fallback route 必须独立匹配。unknown、unsupported、证据不足、route 不匹配时仍使用服务默认并省略 native 参数。须测试四协议、逐职责和备用 route，并确认超时/参数错误不新增盲目重试或改 fallback。
- `之后` R8c-5 运行四协议 Windows keyboard TTY loopback、整仓单测和 mock E2E；再决定是否结束本项目“API 交互配置”阶段。Gemini Decision 1 与 Embedding 2 是独立 Google API，真实 synthetic probe 仍需明确确认；G3 真实数据质量评估须先满足独立授权、标签、预算与门槛。
- 复跑：上面的 556 项定向命令、`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-reasoning-intents`、`.venv\Scripts\python.exe scripts\run_unit_tests.py`、`.venv\Scripts\python.exe tests\run_tests.py`、`git diff --check`。

## 2026-11-28 最新续接点：R8c-2 原生推理能力登记

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。开始时工作区已有大量 API pool、CLI、Gemini、评测和文档混合修改；本续接未暂存、提交、重置或清理，必须继续先看当前 `git status`。
- `已实现` R8c-1 serializer 已在上一检查点完成。R8c-2 将 `model-capabilities.json` 写入 schema v2，绑定键含 provider ID、endpoint SHA-256、protocol、request model ID；reasoning 状态为 unknown/supported/unsupported，含按协议固定 native field、四档 internal intent mapping 和 evidence level。v1 仍可读取；用户显式更新后才存 v2，并把旧记录推断为 unknown。诊断只显示 status/evidence claim，不显示 native values。
- `已实现` `scripts/configure_api_pool.py --manage-capabilities` 的 line-mode 向导只处理选定 route，管理声明但不改 API profile/credential reference；route loader 不读 credential store。Decision 1 和 Embedding 2 的专用请求不使用此生成协议 reasoning schema。
- `已验证` 最终定向 `.venv\Scripts\python.exe -m unittest tests.test_model_capability_store tests.test_model_capability_ui tests.test_api_pool_diagnostics tests.test_api_protocols -q`：82 项通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,589 项运行、9 项 Windows 能力跳过、0 失败；该整仓运行早于最后新增的原子写失败单测，该用例已在最终定向集合中通过。`.venv\Scripts\python.exe tests\run_tests.py`：mock E2E 7 项通过、0 失败（227.878 秒），仅访问 `127.0.0.1`。E2E 在最后新增 test-only 写入失败断言前运行，生产代码未再变。
- `限制` 本轮没有 Windows keyboard TTY 或真实 Provider 请求，也未读取用户 API profile/Key 或 Credential Manager。配置文件与资料证据仍是配置者声明，不能证明用户中转 endpoint 接受某个 reasoning 字段/值。R8c-2 没有启用 production request 参数。
- `当前断点` R8c-2 已完成；R8c-3 尚未开始：为职责增加可选内部 reasoning intent，并按 profile version 显式升级/读取兼容。其后才可做 endpoint/model/protocol 精确 runtime join；unknown、unsupported、未匹配或缺来源时必须省略原生字段。最后 R8c-5 做 Windows keyboard TTY loopback 与完整回归。
- 复跑：定向命令如上；全量 `.venv\Scripts\python.exe scripts\run_unit_tests.py`；mock E2E `.venv\Scripts\python.exe tests\run_tests.py`。本地 API 服务不是 web app，无需启动 dev server。

## 2026-11-28 最新续接点：R8c-1 四协议推理字段序列化

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`（ahead origin 3）。工作区含既有 API pool、CLI、D1/Embedding、评测器及文档混合修改；全部保留，没有暂存、提交、重置或清理。
- `已实现` `api_protocols.py` 增加 optional `native_reasoning_effort` 精确序列化四协议；`api_protocol_client.py` 将该显式参数传给三种 REST adapter。默认不改变 payload；未修改生产调用点、profile v14 或能力 registry v1。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols -q`：20 项通过；跨模块定向回归 343 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,583 项运行、9 项 Windows 能力跳过、0 失败（166.083 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：mock E2E 7 项通过、0 失败（226.121 秒，退出码 0）。独立缓存目录下 `py_compile` 和 `git diff --check` 通过。E2E 的内容拦截/段落不匹配日志为负向 fixture 预期输出；测试 HTTP 只到本机 loopback。Windows keyboard TTY 未运行。
- `限制` 本轮未读取已配置 API 池、Credential Manager、密钥或书籍正文，未发真实 Provider 请求。已配置池是用户声明，不是本次验证事实；serializer 增量也不代表端点兼容或推理能力已知。
- `当前断点` R8c-1 完成。下一步按[阶段计划](../model-provider-configuration-plan.md#2026-11-28-r8c-分阶段实施计划与-r8c-1-状态)实施 R8c-2：能力 registry 精确绑定和兼容性；随后 R8c-3 profile 中职责意图、R8c-4 runtime 精确映射、R8c-5 Windows TTY loopback/整仓验收。未知能力必须继续省略参数。
- 复跑：`.venv\Scripts\python.exe -m unittest tests.test_api_protocols -q`、`.venv\Scripts\python.exe -m py_compile api_protocols.py api_protocol_client.py tests\test_api_protocols.py`、`git diff --check`。

## 2026-11-28 Gemini Embedding 2 自定义维度续接

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作树已有多项混合未提交改动；本次保留既有变更，仅对 Gemini Embedding 2 维度校验、测试和对应状态文档追加增量，未暂存、提交、重置或清理。
- `已实现` 维度配置接受 `null`（API default）或 128–3072 整数；向导保留 3072/1536/768 快捷选项，另有 custom 输入。共用范围校验覆盖 embedding provider、API profile v9、saved-binding probe、异步 batch state。profile version、identity schema、现有索引与 D1 route 未变。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit tests.test_api_pool tests.test_api_pool_probe tests.test_gemini_embedding_batch -q`：218 项通过，覆盖 custom 1024 维配置往返、同步/异步 SDK loopback 和范围拒绝。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,581 项运行、9 项 Windows 能力跳过、0 失败（166.310 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：本机 loopback mock E2E 7 项通过、0 失败（227.083 秒，退出码 0）。相关 Python 文件 `py_compile` 与 `git diff --check` 通过。
- `外部契约` Google Embedding 2 公开维度范围为 128–3072，推荐 768/1536/3072；Orbit discovery 仅返回旧 `text-embedding-004` 示例，未提供 Decision 1 或 Embedding 2 可用契约。Postman CLI/仓库 collection 未发现，因此以 Google 官方文档和当前仓库代码为准。
- `未完成` 用户已告知 API 池配置完成，但尚未明确确认发送真实 Gemini synthetic probe。实时 probe 会携带本机保存的 Key，固定发送不含作品内容的 synthetic 载荷，并可能消耗配额/费用；仍需用户明确答复是否执行 D1 与 Embedding 2 各一次。
- `后续` 先完成本轮代码回归和差异审查；如用户明确确认 synthetic 请求，再通过 `scripts/configure_api_pool.py --interactive` 的保存绑定管理分别执行 D1、Embedding probe。项目质量评测仍需独立 reviewer calibration、获准 development/held-out、预算和门槛；不得因池已配置而默认发送作品文本。

## 2026-11-28 Gemini Decision 1 probe 遥测标签续验

- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_gemini_decision_observation tests.test_pipeline_contracts -q`：373 项通过；相关 Python `py_compile`、`git diff --check` 通过。Windows TTY `tests\run_windows_api_pool_tui_smoke.py --loopback-decision-probe` 展示 cached-token 仅为未列入当前公开契约的可选兼容字段；one synthetic request 经本机 loopback 成功，saved profile 未变化，synthetic credential 隔离。
- `边界` 显示的 37 input / 7 cached tokens 是本机 fixture，不是 Google 实际 usage/cache/账单；cached-token 字段未列入当前公开 usage 示例。未向 Google 发请求。无 TTY 首次尝试因 stdin EOF 结束，未使用本机 profile，不计入验证。
- 下一步仍按下方 G3/E1 前置条件执行；不能把诊断遥测当作缓存优化或质量收益。

## 2026-11-28 Gemini 官方请求能力边界复核

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；保留已有混合工作树改动。
- `已核对` 通过仓库要求的 Clash HTTP 代理读取 Google Decisions API 与 Embeddings guide，并复核 Google pricing page。Decision 1 不支持 context caching 或 Batch API；当前公开 usage 示例没有列出 `total_cached_tokens`。兼容 endpoint 若返回该字段只作未验证遥测，不表示项目有服务端缓存控制。当前一条 query 中合并多项 Noul/Choice/Score 已是可用的请求合并路径。
- `已核对` Gemini Embedding 2 当前 query 前缀与官方 retrieval 指南示例一致；运行时对最终文本调用 `countTokens` 并在单项超过 8,192 或计数失败时停止，不需要改变当前文本适配器。
- `已验证` 当前代码工作树最近一次回归为相关 D1/Embedding 150 项通过、整仓单测 1,579 项运行/9 项 Windows 能力跳过/0 失败、mock E2E 7 项通过；本轮只更新文档，没有运行时变更。
- `边界` 没有真实 Google 调用、项目材料、账单或缓存/质量测量；跨 query payload、多模态项目接入和 Decision 生产职责扩展仍需各自的质量、数据授权与恢复依据。

## 2026-11-28 Gemini D1/Embedding 2 遥测续验

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。本工作树含 API pool、Gemini D1/Embedding 2、CLI、评测器及文档等既有混合改动；本次未改运行时代码，未暂存、提交、重置或清理。
- `已验证` D1 observation/trial/evaluator、Embedding adapter/trial/evaluator 定向回归：150 项通过；相关模块 `py_compile`、`git diff --check` 通过。
- `已验证` 当前工作树 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,579 项运行、9 项 Windows 能力跳过、0 失败（159.568 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：本机 loopback mock E2E 7 项通过、0 失败（219.160 秒，退出码 0）。E2E 负向 fixture 输出的 content-filter/段落错配异常是预期断言；服务只绑定本机 loopback。
- `评估` 本轮检查了以响应缓存减少 D1 重复调用的方向，未实施：生产 Noul 请求已有按请求哈希绑定的持久 intent/completion 与 `sent_unknown` 恢复边界；未经工作负载证据和兼容该审计语义的正式缓存契约，缓存可能跳过请求审计或重用不应复用的决策。
- `未验证` 未调用真实 Google/Anthropic、未发送项目材料；本次在线官方页面没有返回可核验正文，因此不据此更新 Google 最新服务契约。合成/loopback 测试不证明真实模型质量、账单或端点可用。E1 development 独立评审/仲裁/rubric 冻结及 G3 的数据用途授权、独立标签、预算和 held-out 门槛仍未完成。
- 下一步：取得符合项目授权的 development/held-out 样本和独立评审后，先按预登记完成 E1/G3 development 校准、冻结，再决定是否运行 held-out；在前置满足前保持现有保守 D1 路由与 Embedding snapshot，不宣称质量提升。API 池 TTY 已保存 profile 的既有 smoke 曾遇 stdin EOF；本次未重试或访问该 profile。

## 2026-11-28 最新续接点：Gemini API 契约与全量回归复验

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`（ahead origin 3）。工作区已有 API pool、Gemini D1/Embedding 2、CLI、评测器、测试和文档等混合修改；全部保留，未暂存、提交、重置或清理。
- `已核对` 本机 `google-genai 3.6.1`，依赖范围 `google-genai>=3.2,<4`。Decision/Embedding/probe 显式使用 `v1beta`，相关 loopback 测试核对 Decisions 与 Embedding 模型路径；普通 Interactions 生成仍使用独立 `/v1/interactions` 默认路径。本轮无请求版本或业务路由改动。
- `已验证` API/CLI/Google 定向命令 `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool tests.test_api_pool_runtime tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_embedding_provider_unit tests.test_translator_cli -q`：412 项运行、1 项 Windows 能力跳过、0 失败。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,579 项运行、9 项 Windows 能力跳过、0 失败（163.558 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 mock E2E 通过、0 失败（219.002 秒，退出码 0）。
- `未验证` 尝试 `tests\run_windows_api_pool_tui_smoke.py --loopback-probe-google` 时，TTY 询问是否使用本机已保存 API 池后 stdin EOF；没有确认、读取该 profile 或读取凭据。该 TTY 结果不计通过，按本任务范围不修改 harness/本机 profile；需要时应在无用户 profile 的隔离运行环境复验。
- `边界` 本轮未连接 Google/Anthropic、未发送项目材料或访问真实账单；synthetic/loopback 和整仓测试不证明模型能力、检索/翻译质量、费用、真实 endpoint 或部署可用性。
- 下一步：继续按[模型/API 配置方案](../model-provider-configuration-plan.md)及[评测路线图](../roadmap.md)推进。E1 尚需独立 reviewer development 校准、未匹配锚点仲裁和 rubric 冻结；G3 尚需获准样本、Google 接收用途授权、held-out、预算和事前门槛。真实调用前先完成这些外部前置，不以本地测试替代。

## 2026-11-28 最新续接点：Gemini E1 development reviewer packet 导出

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；工作区已有 API pool、Gemini D1/Embedding 2、CLI、评测器和文档等混合修改，全部保留。未暂存、提交、重置或清理。
- `已实现` 新增 `scripts/export_gemini_quality_calibration_packet.py` 与 `/gemini-quality-review-export`，只导出 development synthetic packet、空白 reviewer form 和 SHA-256 manifest 到仓库外全新目录。不会读取答案键或 held-out packet；拒绝已存在目标；manifest 最后创建，缺失即表示可能有部分输出。
- `已实现` `tests/test_gemini_quality_calibration_export.py` 覆盖固定导出文件、manifest hash、已存在目标、仓库路径、相对路径及部分写入失败；`tests/test_translator_cli.py` 覆盖菜单注册/dispatch、固定 argv、取消和仓库路径拒绝。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_quality_calibration_fixture tests.test_gemini_quality_calibration_export tests.test_translator_cli -q`：143 项运行、1 项 Windows 能力跳过、0 失败。CLI 菜单注入测试启动真实 exporter 子进程并检查三份产物。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,564 项运行、9 项 Windows 能力跳过、0 失败（159.520 秒）；相关 Python 文件 `py_compile` 与 `git diff --check` 通过。
- `边界` 本轮未运行真实键盘 TTY smoke、真实 Google 或项目文本。导出器不验证 reviewer 身份/目录访问权限；确认隔离仍是人工责任。
- `未完成` E1 独立双语评审、key 揭示前评分、错误检出/控制误报统计、仲裁及 rubric 冻结。G3 真实材料授权、预算和阈值前置条件仍未满足。
- 下一步：由评测负责人在仓库外安排两名 reviewer 盲评 development，冻结并仲裁后再考虑 held-out。工作区其他用户改动不得覆盖或纳入不相关提交。

## 2026-11-28 最新续接点：E1 原创 Gemini 质量校准材料

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；本轮开始工作区包含 API pool、Gemini、CLI、评测器和文档等既有混合修改，全部保留。未暂存、提交、重置或清理。
- `已实现` E1 新增原创合成的 `development.packet.json` / `held-out.packet.json`，各为独立故事的连续两话；`answer-key.json` 标注严重/主要错误及正确控制项；`reviewer-form.csv` 提供逐条盲评字段。新结构测试验证 split 隔离、答案锚点与严重项，操作说明见[校准材料](../evaluation/gemini-quality-calibration.md)。
- `已完成` 引用会话“翻译工作流文档体系”“翻译工作流计划方案”“翻译工作流开发实施（旧）”已通过 `read_thread` 复核；当前 E1 优先级来自现行 `docs/translation-system-evaluation-plan.md`，而非从旧会话直接照搬。
- `未完成` 独立双语评审、答案键揭示前的 development 标注、控制项误报/严重项召回统计、分歧仲裁及 rubric 冻结。答案键和 packet 同处仓库；新增导出器可将 development packet 复制到仓库外新目录，但盲法仍依赖评测负责人确保 reviewer 无法访问仓库和答案键。没有真实 Google 请求或质量结论。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_quality_calibration_fixture -v`：4 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,555 项运行、9 项 Windows 能力跳过、0 失败（162.101 秒）；7 份相关 Markdown 的本地链接目标存在；`git diff --check` 通过。仅跑单测，没有重跑 mock E2E；未调用真实 Google。
- `下一步` 人工评审由数据/质量负责人安排，先 development 后揭示 key、仲裁并冻结 rubric，之后才解封 held-out。E3/G3 仍需真实样本/接收用途、预算与事前门槛。

## 2026-11-28 最新续接点：Gemini E1/G3 预登记准备

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`（ahead origin 3）。工作区为既有混合改动；本增量只新增评测预登记模板并更新导航/状态/计划文档，其他更改均保留。
- `已实现` `docs/templates/gemini-quality-preregistration.md` 为 D1/Embedding 2 单次质量试验提供权利、接收方、数据类别、development/held-out、索引/模型/策略 hash、独立标注/仲裁、质量与成本门槛、配对译文盲评、预算停止、执行日志与回滚字段。
- `已验证` 文档链接目标检查和 `git diff --check` 通过；无运行时代码变更，未请求 Google、未读取 profile/凭据或作品内容。
- `未完成` 模板没有填充或认证任何授权、预算、阈值和评审资源，也不能技术性阻止现有 evaluator 选择 held-out。E1 的原创多话错误挑战与 reviewer 校准未完成；E3/G3 真实数据质量验收仍未开始。
- 下一步：有权利人/数据所有者及质量负责人确认后，先完成 E0/E1 和模板中的 development 设置并冻结，再决定是否执行一次 held-out；未满足时仅做合成/契约验证，不宣称 Gemini 质量或译文提升。
- 复核：本地 README/Markdown 链接目标检查；`.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_tm_model_ablation_evaluation -q`；需要复测 Windows 菜单时运行 `.venv\Scripts\python.exe tests\run_windows_tm_model_ablation_tui_smoke.py`。

## 2026-11-28 最新续接点：联合评估器接入统一 CLI/TUI

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`（ahead origin 3）。工作区有混合 tracked/untracked 修改，包含 API pool、D1/Embedding、评测器、CLI、测试及文档；全部保留，未暂存、提交、重置或清理。
- `已实现` `translator_cli.py` 注册 `/tm-model-ablation-evaluate`，菜单项从同一命令表生成，slash 与菜单 dispatch 共用 action。表单要求三份仓库外匿名 gold，可选章节分组 sidecar，默认 development、held-out 显式选择；执行前确认后以固定 argv 调用 `scripts/evaluate_tm_model_ablation.py`。拒绝、取消或不合规路径不会启动子进程。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli -q`：130 项运行、1 项 Windows 能力跳过、0 失败；覆盖菜单和 slash 注册、固定 argv、development 默认路径、显式 held-out 选择、仓库内数据拒绝与取消。CLI + evaluator 组合 138 项运行、1 项跳过、0 失败，dispatch 集成测试启动真实 evaluator 子进程并校验匿名 development 聚合。联合评测相关 65 项通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,551 项运行、9 项能力跳过、0 失败（169.649 秒）。`.venv\Scripts\python.exe tests\run_windows_tm_model_ablation_tui_smoke.py` 经真实 Windows keyboard TTY 主菜单运行 synthetic evaluator，评测结束后临时 gold 哈希不变，runner 输出 `PASS`。mock E2E 既有结果为 7 项通过、0 失败（239.334 秒）；本次未重跑。相关 Python 文件编译与 `git diff --check` 通过。
- `未验证` 没有真实 Google 请求或项目 gold/译文质量评测；评测器不改变生产 RAG 路由、Decision 策略或 Embedding snapshot。G3 仍需获准材料/接收用途授权、development/held-out 隔离、独立标签仲裁、预算和事前门槛。
- 下一步：G3 数据和授权前置满足时，先核验三份 gold 的数据契约与 held-out 冻结状态，在 CLI 选 development 输出聚合报告；冻结策略后再显式选择 held-out。前置未满足时维持仅本地 synthetic/contract 验证，不得宣称模型质量提升。
- 复跑：`.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_tm_model_ablation_evaluation -q`；`.venv\Scripts\python.exe -m unittest tests.test_tm_embedding_evaluation tests.test_tm_decision_evaluation tests.test_tm_evaluation_statistics tests.test_tm_model_ablation_evaluation -q`；`.venv\Scripts\python.exe tests\run_windows_tm_model_ablation_tui_smoke.py`（需真实 Windows keyboard TTY）；`.venv\Scripts\python.exe scripts\run_unit_tests.py`；`git diff --check`。mock E2E 在无生产代码变化时可按需重跑。

## 2026-11-28 最新续接点：Embedding 2 x Decision 1 离线联合评测

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，起始 HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。开始时有 30 个 tracked 文件修改，另有未跟踪的 `docs/translation-system-evaluation-plan.md`；包含 API pool、Embedding/D1、TUI 测试和文档增量，均予以保留，未暂存、提交、重置或清理。
- `已实现` 新增 `tm_model_ablation_evaluation.py`、`scripts/evaluate_tm_model_ablation.py`、`tests/test_tm_model_ablation_evaluation.py`。将一份 Embedding gold 与 baseline/candidate index 各自 D1 gold 严格配对，比较 cosine/Noul/Choice/Score，输出匿名分项排名、主效应/交互、bootstrap、请求/状态/token/已报告费用及组合 latency。D1 capture 必须和对应 cosine 排名、候选集、标签与策略一致。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_tm_embedding_evaluation tests.test_tm_decision_evaluation tests.test_tm_evaluation_statistics tests.test_tm_model_ablation_evaluation -q`：64 项通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,546 项运行、9 项 Windows 能力跳过、0 失败。新模块与 CLI 编译、`scripts\evaluate_tm_model_ablation.py --help` 和 `git diff --check` 均通过。`tests\run_tests.py` 本轮未重跑。
- `边界` 新工具离线处理匿名 gold，不读正文/凭据、不联网、不调用模型，不改生产策略。没有真实 Google 请求或模型质量结论；G3 仍需获准材料及用途授权、development/held-out 切分、独立标签/仲裁、预算与预登记门槛。E2 评估契约见[路线图](../roadmap.md#2026-11-28-e2-gemini-联合离线评测工具)、[评测专题](../decision-ranking-evaluation.md#2026-11-28-embedding-2-与-decision-1-联合评测)。
- `下一步` 在获准匿名 gold 可用时，先分别检查数据契约与 held-out 是否锁定，再执行 development；freeze 规则后再运行 held-out。未满足材料和人审前置条件时，不运行真实模型，不扩展 D1 生产用途，也不切换 Embedding snapshot。
- 复跑命令：`.venv\Scripts\python.exe -m unittest tests.test_tm_embedding_evaluation tests.test_tm_decision_evaluation tests.test_tm_evaluation_statistics tests.test_tm_model_ablation_evaluation -q`；`.venv\Scripts\python.exe scripts\run_unit_tests.py`；`.venv\Scripts\python.exe scripts\evaluate_tm_model_ablation.py --help`；`git diff --check`。

## 2026-11-28 最新续接点：Gemini Decision TTY v6 smoke 修复

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；工作区已有多项任务修改，均予以保留，未暂存、提交、重置或清理。
- `已修复` `tests/run_windows_tm_decision_trial_tui_smoke.py` 从 v5 gold 路径改为 v6，断言数据集 schema 和 cached-token 字段；loopback fixture 为 SDK 提供 61 input / 17 cached tokens。普通成功捕获需保存 `17`；模拟响应后进程中断并经人工 resolve 的 error 记录需为 `null`。不再由本 harness 读取 v5 文件。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision_observation tests.test_tm_decision_trial tests.test_tm_decision_evaluation -q`：76 项通过；harness `py_compile` 与 `git diff --check` 通过。真实 `google-genai` SDK 通过随机 `127.0.0.1` loopback 解码同一 fixture，HTTP 200，读取到 61 input / 17 cached tokens。
- `已验证` Windows keyboard TTY `--loopback-configure-and-send` 从统一入口配置 synthetic D1 binding 后确认发送；SDK 仅向随机 `127.0.0.1` loopback 发送一条请求并收到 200，runner PASS，v6 artifact 保存 cached tokens `17`，外部 Provider 请求数为 0。Windows keyboard TTY `--loopback-resolve-unknown` 在收到 loopback 响应后模拟进程退出，经操作者明确 `RECORD ERROR` 恢复；runner PASS，v6 artifact 的 cached tokens 为 `null`，外部 Provider 请求数为 0。
- `已验证` 当前工作树 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,539 项运行、9 项平台能力跳过、0 失败（164.223 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（232.009 秒，退出码 0）。负向 fixture 的内容拦截/段落错配日志为预期结果，E2E HTTP 仅到本机 mock server。
- `边界` 17 cached tokens 仅为 synthetic loopback fixture；不代表真实 Google cache、账单或质量结果。此改动仅修 smoke runner 和交接记录，不改变 Decision runtime 或评测策略。

## 2026-11-28 最新续接点：Gemini Decision 1 trial cached-token v6

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`（ahead origin 3）。工作树已有多项 tracked/untracked 修改；本增量只继续 Decision 遥测及对应记录，未暂存、提交、重置或清理。
- `已实现` reviewed-run 的 D1 usage 持久化至 request intent v2/stage report；controlled trial 输出 gold v6，evaluator 接受 v5/v6。v5 schema 与旧报告版本保持不变；v6 生成 report v7-v10 cached-token aggregate。新 checkpoint/intent 为 v4，读取 v3 并把旧记录字段规范化为 null。旧 v5 gold 文件不读取、不覆盖、不删除；恢复仍复用 `.d1-trial-v5-*` 状态命名空间。
- `已验证` evaluator/trial 定向测试 62 项通过；相关 Python 文件 `py_compile` 与 `git diff --check` 通过。Windows 整仓单测 1,539 项运行、9 项能力跳过、0 失败（164.627 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 的 mock E2E 7 项通过、0 失败（233.102 秒，退出码 0）。E2E 的 content-filter/段落错配日志来自预期负向夹具，HTTP 仅访问本机 mock server。
- 本增量涉及 `tm_decision_trial.py`、`tm_decision_evaluation.py`、对应两份测试及 Decision 评测、Provider 计划、开发、状态、路线图文档。工作区其他既有修改均保留，未暂存、提交、重置或清理。
- `未验证` 没有请求真实 Google、读取账号/账单或发送项目内容；cached-token telemetry 不证明 cache hit、费用折扣、延迟或质量收益。
- `下一步` G3 仍需获准 development/held-out 样本、独立标签与仲裁、Google 接收用途授权、预算及事前门槛。
- 复跑命令：`.venv\Scripts\python.exe -m unittest tests.test_tm_decision_trial tests.test_tm_decision_evaluation -q`；`.venv\Scripts\python.exe scripts\run_unit_tests.py`；`.venv\Scripts\python.exe tests\run_tests.py`；`git diff --check`。

## 2026-11-28 最新续接点：Windows API / Provider 矩阵本地验收

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；保留所有既有 tracked/untracked 修改，不暂存、提交、重置或清理。
- `已核实` 当前本地 R8b-1 route 矩阵已有跨职责覆盖：翻译流水线/fallback、终审/返工、知识抽取/审核、metadata、Gemini D1 rerank/shadow/trial、Embedding 2 sync/async/TM paired trial 和 API probe。逐项测试定位见[模型与 API 配置方案](../model-provider-configuration-plan.md#2026-11-28-r8b-1-windows-route-矩阵对照与本地验收)。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,532 项运行、9 项 Windows 能力跳过、0 失败（156.907 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（223.097 秒，退出码 0）。E2E 负向 fixture 的 content-filter 和段落错配日志为预期结果；HTTP 只访问 loopback mock。
- `范围` 本轮只追加文档交接与全量复验，没有运行时代码变更；没有读取真实 profile、Credential Manager、Key 或作品正文，也未请求真实 Google/其他 Provider。四生成协议键盘 TTY loopback 结果仍是协议接线证据，不是渠道真实兼容性验收。
- `当前阶段` API/Provider 本地 route 矩阵和 R8b-3 四生成协议 TTY 子项已验证；R8b-2 不新增复杂模型职责，直到业务触发规则、调用上限和失败处置明确。Decision 1 保持 reviewed-TM 保守 Noul rerank、失败退 cosine；Choice/Score 仅 trial，风险评估仅 shadow。
- `下一步` 若继续 Gemini G3，需先取得获准 development/held-out 样本、独立标签及仲裁办法、Google 接收端与用途授权、预算和事前门槛；随后先冻结 development 策略再运行 held-out。全流程其他试点继续按[路线图](../roadmap.md#2026-11-27-全流程差距与近期实施顺序)及[评测方案](../translation-system-evaluation-plan.md)推进。
- 复跑命令：`.venv\Scripts\python.exe scripts\run_unit_tests.py`；`.venv\Scripts\python.exe tests\run_tests.py`；`git diff --check`。

## 2026-11-28 最新续接点：Gemini D1 / Embedding 2 集成回归

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；保留既有 dirty worktree，未暂存、提交、重置或清理。
- `已验证` D1、Embedding 2、API probe/pool、TM embedding trial/evaluator、RAG 与 pipeline contracts 定向回归：`.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_api_pool_probe tests.test_api_pool tests.test_embedding_provider_unit tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation tests.test_rag_engine_unit tests.test_pipeline_contracts -q`，506 项通过。受影响 Python 文件 `py_compile` 与 `git diff --check` 通过。
- `已核对` 最新 D1 官方契约复核、cached-token probe、Embedding 2 countTokens 429 诊断和 Windows TTY 三 typed probe 的实施记录已同步到开发记录、现状、路线图和评测契约。Windows TTY usage 为 loopback fixture；本轮没有真实 Google 请求。
- `未完成` 本轮未重跑整仓测试或 mock E2E；未验证真实服务权限/配额/费用/延迟、项目检索排序质量或译文收益。G3 仍需获准开发/留出样本、独立人工标签与仲裁、接收用途授权、预算及预先门槛。
- `下一步` 保持 D1 reviewed-TM 保守 Noul 重排和 cosine fallback；Choice/Score、风险 shadow 与 Embedding candidate 不自动升级或切换。G3 前置齐备后，先冻结 development 选择，再执行一次 held-out 评估。

## 2026-11-28 最新续接点：Gemini Decision 1 官方能力到项目边界

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；保留现有 dirty worktree。
- `已核对` 官方 Decisions API reference 当前仍为 Beta `/v1beta/decisions`，三类 typed questions 在共享输入上各自独立评估，服务端问题上限 1,000、输入上下文上限 256K tokens，且接受多模态 input。当前公开 usage 示例只列 `total_input_tokens` / `total_output_tokens`，没有列出 `total_cached_tokens` 或 cache binding；兼容 endpoint 额外返回同名字段时只作为未验证兼容遥测显示，不换算费用。reference 列单请求 route，未列独立 Decisions batch route。供应商 latency/performance 说明不可代替本项目测量。
- `已验证` 缓存 token probe 增量：174 项 API probe/API pool 测试、改动文件 `py_compile` 通过；Windows `/api` TTY loopback 实际显示 37 input tokens 和 fixture 返回的 7 cached tokens，只有一条本机请求且 profile 不变。不要把该 fixture 计数表述为真实服务/账单数据。
- `已核实` 当前本地 D1 用途已覆盖生产 reviewed-TM Noul relevance/fidelity 保守重排（最多 8 候选、最多 16 问题）、受控 trial Choice `none_usable` + 五档 Score（最多 25 问题）及独立三项 Noul 单话风险 shadow。Decision 不生成文本，仍由其他生成 route 负责翻译。
- `已决定` 不因官方 1,000 questions 上限扩张候选/项目文本、采用跨 query 共用 payload，或把 Choice/Score/风险 shadow 自动接进正式路由。后者须 G3/G4 对应用途获批数据、独立标签/仲裁、预算、held-out 门槛及错误处置。多模态资产/授权/版本契约尚未建立。
- `已验证` 证据来源：Google 官方 guide/reference 与当前 checkout 的 `gemini_decision.py`、`rag_engine.py`、trial/evaluator、risk shadow 和阶段方案交叉核对。未发真实 Google 请求，没有账单、模型质量或生产延迟证据；此增量仅更新决策记录。
- 证据：[开发记录](../development.md#2026-11-28-gemini-decision-1-当前-api-契约复核)、[评测契约](../decision-ranking-evaluation.md#2026-11-28-官方契约与项目集成复核)、[Provider 计划](../model-provider-configuration-plan.md#gemini-decision-1-集成顺序)。

## 2026-11-28 最新续接点：Embedding 2 countTokens 429 诊断

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；工作区包含本任务及其他既有未提交修改，未暂存、提交、回滚或清理。
- `已实现` `embedding_provider.py` 的共享 countTokens 预检异常仅附带校验过的 HTTP 状态码；`api_pool_probe.py` 将有效状态转为既有 Google probe 分类。HTTP 429 显示 `rate_limited` 与 HTTP 429，明确标出不发送 embedding；无状态异常保持 `token_preflight`。未暴露原始错误正文或密钥。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_embedding_provider_unit -q`：203 项通过；Windows keyboard TTY `tests\run_windows_api_pool_tui_smoke.py --loopback-embedding-count-tokens-429` 显示 `rate_limited` / HTTP 429 / no embedding request，并验证只发一条 countTokens 请求、profile 字节不变、synthetic credentials 隔离。`.venv\Scripts\python.exe -m unittest tests.test_windows_api_pool_tui_smoke tests.test_api_pool_probe -q`：46 项通过；整仓单测：1,532 项运行、9 项 Windows 能力跳过、0 失败（156.997 秒）。mock E2E runner 退出码 0。
- 本轮增量文件：`embedding_provider.py`、`api_pool_probe.py`、`tests/test_api_pool_probe.py`、`tests/run_windows_api_pool_tui_smoke.py`、`tests/test_windows_api_pool_tui_smoke.py`；状态记录见开发、Provider 方案、项目现状和路线图。现有其他 dirty 文件没有改动。
- `未完成` 真实 Google endpoint/账号、项目内容、费用及质量均未验证；没有建立 D1 排序质量结论。当前状态与原始计数可见 checkpoint 并存。
- `下一步` 继续 R8b-1 尚缺的外发 route/grant/source/protocol/fallback 拒绝顺序；D1 维持 reviewed-TM 保守 Noul 重排，Choice/Score 与 G3 质量/阈值决策继续受获准样本、独立标签/仲裁、接收用途授权、预算和事前门槛约束。
- 证据：[开发记录](../development.md#2026-11-28-embedding-2-counttokens-限流诊断)、[Provider 方案](../model-provider-configuration-plan.md#2026-11-28-embedding-2-counttokens-限流诊断)、[项目现状](../project-status.md#2026-11-28-embedding-2-counttokens-限流诊断)、[路线图](../roadmap.md#2026-11-28-embedding-2-counttokens-限流诊断)。

## 2026-11-28 最新续接点：Embedding 2 probe token 计数可见

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，本轮起点 HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；工作区已有未提交修改，均予以保留，没有暂存、提交或回滚。
- `已实现` `embedding_provider.validate_gemini_embedding_2_input_tokens()` 返回 countTokens 精确总数；递归拆批只用于检查各项是否在限制内，保留父批次精确总数。`api_pool_probe.py` 将 probe 结果写入现有 `prompt_tokens`，`scripts/configure_api_pool.py` 标记为 `countTokens 预检输入 tokens`。
- `已验证` API probe 与向导 173 项、Embedding provider 29 项通过；Windows TTY `tests\run_windows_api_pool_tui_smoke.py --loopback-embedding-probe` 成功显示 8 tokens，loopback 核验 countTokens → embedding、profile 不变及 synthetic credential 隔离。整仓单测 1,530 项运行、9 项 Windows 能力跳过；mock E2E 7 项通过（222.829 秒）。未访问真实 Google。
- 本轮代码测试文件：`embedding_provider.py`、`api_pool_probe.py`、`scripts/configure_api_pool.py`、`tests/test_embedding_provider_unit.py`、`tests/test_api_pool_probe.py`、`tests/test_api_pool.py`；记录同步到开发、Provider、现状、路线图及统一 CLI 计划。
- `边界` token 数不是费用或实际响应 usage；mock/loopback 不证明真实 endpoint、召回、延迟或译文质量。全目标仍进行中，R8b-1 拒绝矩阵未整体完成，G3 仍受获批样本/授权/标签/预算/阈值限制。
- `下一步` 继续 R8b-1 尚缺的外发 route/grant/source/protocol/fallback 拒绝顺序，并保持 Decision 与 Embedding 生产策略不变；G3 前置满足后才安排真实端点用量、冻结策略检索评估与配对译文盲评。
- 证据：[开发记录](../development.md#2026-11-28-embedding-2-probe-显示预检-token-数)、[Provider 方案](../model-provider-configuration-plan.md#2026-11-28-embedding-2-probe-token-计数可见)、[路线图](../roadmap.md#2026-11-28-embedding-2-probe-token-摘要)。

## 2026-11-28 最新续接点：Windows TUI D1 配置到 trial 发送

- `已验证` `.venv\Scripts\python.exe tests\run_windows_tm_decision_trial_tui_smoke.py --loopback-configure-and-send`：Windows keyboard TTY 从统一 CLI `/api` 配置隔离的 Decision binding，随后以 `/tm-decision-trial` 发送一条 development 样本并捕获 `trial_captured` 结果；runner 输出 `PASS`。
- `已验证` synthetic profile 使用当前 schema、保存 grants/数据层级/来源声明；仅有一条真实 SDK 请求发往 runner 的随机本机 `127.0.0.1` `/v1beta/decisions` loopback。trial 原始字节不变，checkpoint 通过 schema/结果校验，artifact 不含 query/source/translation/credential，临时 intent 已清除，外部 Provider 请求数为 0。paid tier/overseas origin 均仅为 synthetic fixture。
- `本轮整仓验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_windows_api_pool_tui_smoke -q`：180 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,528 项运行、9 项 Windows 能力跳过、0 失败（169.840 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（220.506 秒）。
- `边界` 本地 TTY/SDK loopback 证明 API 配置到受控 trial 的 Windows 交互契约，不证明真实 Google 项目 tier、来源、账单、endpoint 或模型质量；没有读取用户 profile、凭据或项目内容。
- `下一步` G3 仍需获准 development/held-out 样本、独立标签/仲裁、接收用途授权、预算与预设门槛。R8b-1 的其他外发职责矩阵也仍需逐项完成。

## 2026-11-28 最新续接点：Gemini Decision 1 probe 输入 token 摘要

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，本轮开始 HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作树原有多处修改；均予以保留，未暂存、提交、重置或清理。
- `已实现` `api_pool_probe.py` 从 Gemini Decision SDK response 读取有效 `usage.total_input_tokens`，写入现有 `ApiProbeResult.prompt_tokens`；`scripts/configure_api_pool.py` 仅对 Decision 摘要显示 SDK 报告输入 token，并注明不是费用金额。缺失或无效时显示“未返回”，不推测 completion tokens。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_windows_api_pool_tui_smoke -q`：180 项通过。Windows keyboard TTY `tests\run_windows_api_pool_tui_smoke.py --loopback-decision-probe` 完整走 saved binding，loopback 回报 37 tokens，typed response 通过，profile 字节不变、凭据隔离。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,528 项运行、9 项 Windows 能力跳过、0 失败（169.840 秒）。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（220.506 秒，退出码 0）；负向 fixture 的 content-filter 和段落错配错误输出属于预期测试结果。
- 本增量文件：`api_pool_probe.py`、`scripts/configure_api_pool.py`、`tests/test_api_pool_probe.py`、`tests/test_api_pool.py`、`tests/run_windows_api_pool_tui_smoke.py`，以及开发记录、Provider 计划、项目现状、路线图和本交接。
- `边界` loopback 和 mock E2E 验证本地 SDK/UI/工作流契约，不证明真实 Google endpoint、账号用量/费用、Decision 质量或下游译文改善；没有真实 Google 请求、profile、凭据或项目内容访问。
- `下一步` 继续 R8b-1 尚未完成的外发职责拒绝矩阵。G3 需获批 development/held-out 样本、独立标签/仲裁、接收用途授权、预算和预设门槛；这些条件具备后才进行真实 endpoint 用量校验、检索评测与配对译文盲评。

## 2026-11-28 最新续接点：Gemini Embedding 2 API probe token 预检

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，开工 HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作区已有多处任务/用户修改；均予以保留，未暂存、提交、重置或清理。
- `已实现` `api_pool_probe.py` 的 Embedding 2 probe 现在复用 `embedding_provider.py` 的 `countTokens` 预检，将同一份最终带 document 前缀的输入先计数、后向量化；计数异常时停止，不发 embedding 请求。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_windows_api_pool_tui_smoke -q`：178 项通过。真实 Windows 键盘 TTY loopback `--loopback-embedding-probe` 与 `--loopback-embedding-probe-429` 均通过：token 计数先于向量请求，成功返回 768 维，429 不重试；profile 不变且 synthetic credentials 隔离。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,526 项运行、9 项 Windows 能力跳过、0 失败（157.035 秒）。真实 Google endpoint 和项目内容均未触碰；本次未重跑 E2E。
- 本检查点改动：`api_pool_probe.py`、`tests/test_api_pool_probe.py`、`tests/run_windows_api_pool_tui_smoke.py`，以及开发记录、Provider 计划、项目现状、路线图和本交接。已有其他未提交修改继续保留。
- `下一步` 继续核对 R8b-1 未完成的外发职责拒绝矩阵。Gemini G3 需获准 development/held-out 样本、独立标签/仲裁、接收用途授权、预算和预设门槛；齐备后先验证真实 synthetic endpoint，再开展冻结策略的 held-out 检索与配对译文盲评。当前 probe 和 loopback 不构成模型质量或真实服务验收。
- 证据：[开发记录](../development.md#2026-11-28-gemini-embedding-2-api-probe-与运行时预检对齐)、[Provider 计划](../model-provider-configuration-plan.md#2026-11-28-embedding-2-probe-与-runtime-token-gate-对齐)、[路线图](../roadmap.md#2026-11-28-gemini-embedding-2-api-probe-契约对齐)。

## 2026-11-28 最新续接点：R8b 普通知识抽取与 TM Embedding trial 拒绝顺序

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，开工 HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。保留既有 tracked/untracked 修改；未暂存、提交、重置或清理。
- `已补齐` 普通知识抽取在 `source_text` grant 已满足但来源为 `unknown` 时，于 API Key 读取、章节发现/读取、client 创建及输出目录创建前拒绝。TM Embedding paired trial 默认 route 同样会在 `sent_unknown` intent 前拒绝未知来源；双 profile CLI 回归覆盖 candidate origin 未知与缺少 `source_text` grant 两类拒绝，均确认 baseline Key 最多解析一次、candidate Key 不解析、不写 candidate map/trial intent/artifact、不启动向量请求。全书预算化抽取已有独立 unknown-origin 覆盖。
- `已验证` 知识抽取模块 48 项、TM Embedding trial 模块 19 项通过；R8b 职责组合 618 项运行、2 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1,524 项运行、9 项 Windows 能力跳过、0 失败（155.431 秒）。只有 loopback/synthetic 测试；未运行真实 Provider 或 E2E。
- `变更范围` 本次新增知识抽取和 TM trial/CLI 拒绝顺序测试，并更新开发记录、Provider 计划、项目现状、路线图和本交接。直接 trial 测试走 `execute_trial()` 默认路由，CLI 测试走真实双 profile 入口；本增量只增加 candidate 缺 grant 场景，其他 dirty 文件保持原样，没有读取私有凭据或项目原文。
- `下一步` 继续逐入口完成 R8b-1 的 payload × grant × source/protocol × fallback 拒绝契约；不要把此子项视为总矩阵验收。之后只有在获批 development/held-out 数据、接收用途授权、独立标签/仲裁、预算及事前门槛齐备后推进 D1/Embedding G3。
- 相关证据：[开发记录](../development.md#2026-11-28-r8b-1-普通知识抽取-unknown-origin-拒绝顺序)、[Provider 计划](../model-provider-configuration-plan.md#2026-11-28-r8b-1-普通知识抽取来源拒绝顺序)。

## 2026-11-28 最新续接点：Gemini Decision 1 Windows TTY typed probe

- `已补齐` `tests/run_windows_api_pool_tui_smoke.py` 的 Decision loopback 响应现在含 Noul、Choice、Score，并断言请求携带三种 question。常规 synthetic profile 保存后立即记录 profile-byte baseline，避免空快照导致 false failure。
- `已验证` Windows keyboard TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-decision-probe`：从保存的 Decision binding 进入 `/api` 管理菜单，显式确认后恰好发送一个 SDK 请求到本机 `/v1beta/decisions`；界面接受三类回答，profile 字节不变，exit code 0。`tests.test_windows_api_pool_tui_smoke` 8 项通过。未访问真实 Google 或用户 Credential Manager。
- 首次 TTY 运行的 probe 已成功，但 smoke 断言因 `original_profile_bytes` 未在普通 saved-profile 分支赋值而失败；现已修复并复跑通过。`py_compile` 写入 `tests/__pycache__` 遇到 `WinError 5 Access is denied`；脚本在 TTY smoke 中成功导入并执行。未清理或修改缓存目录权限。
- `下一步` 继续 R8b-1 其余外发职责拒绝矩阵；Gemini G3 仍需获批样本、接收用途授权、独立标签/仲裁、预算和事前门槛。D1 typed probe 与质量验收保持明确分离。

## 2026-11-28 最新续接点：R8b-1 AI rework 来源拒绝顺序

- `已补齐` `tests/test_pipeline_contracts.py` 覆盖显式 AI rework route 在完整类别 grants + `unknown` provider origin 下，于 API Key 读取前拒绝。
- `已验证` 新增用例通过；`tests.test_pipeline_contracts`：185 项通过；pipeline/review、knowledge、metadata、Decision、Embedding、API runtime 与 CLI 外发职责组合回归 615 项运行、2 项平台能力跳过、0 失败。HTTP fixture 仅访问 loopback。本次只有测试和文档变化，未重跑 E2E。前一检查点的整仓单测为 1,520 项运行、9 项平台能力跳过、0 失败，mock E2E 为 7 项通过；不要把它们描述成这次重跑。
- `下一步` 继续审计其余 R8b-1 外发职责拒绝矩阵。R8b-1 未整体完成；Gemini G3 仍需要获批 development/held-out 数据、独立标签/仲裁、Google 接收用途授权、预算与预设门槛。
- `Google 协议复核` 2026-11-28 官方文档确认当前推荐的 Interactions 核心协议支持 `v1`/`v1beta`，SDK 2026 年 11 月 major release 默认 `v1`，模型列表端点仍为 `v1beta/models`；仓库默认生成路径与之吻合。Decisions API 仍为 Beta `/v1beta/decisions`，支持单次请求多个 typed question；现有 D1 binding/probe 与之吻合。细节见[开发记录](../development.md#2026-11-28-google-interactions-当前版本复核)。此项仅为文档复核，没有真实 endpoint 验证或代码变更。
- `当前工作树` 开工 HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；除本次增加 `tests/test_pipeline_contracts.py` 与相关文档记录外，保留先前所有 tracked/untracked 修改，未暂存、提交、重置或清理。

## 2026-11-28 最新续接点：Gemini Decision 1 typed probe

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，开工 HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。保留了此前工作区改动；本轮没有读取真实 profile、凭据或项目文本。
- `已实现` `/api` Decision probe 现在以同一条 synthetic 输入，在一次 Decisions 请求中验证 Noul、Choice、Score 的响应结构。Choice/Score 仍仅用于受控试验，不改变 production RAG；没有新增 grant、profile schema 或 provider 路由。
- `已验证` API probe/向导/协议定向 187 项，D1/Embedding/RAG/evaluator/API/TTY 扩展回归 393 项通过；整仓单测 1,520 项运行、9 项平台能力跳过；mock E2E 7 项通过。耗时与命令见[开发记录](../development.md#2026-11-28-windows-gemini-decision-1-typed-probe-补齐)。SDK loopback 验证 `/v1beta/decisions` 一次请求；HTTP fixture 均为 `127.0.0.1`。
- 当前改动文件：`api_pool_probe.py`、`scripts/configure_api_pool.py`、`tests/test_api_pool_probe.py`、`tests/test_api_pool.py`、`docs/development.md`、`docs/model-provider-configuration-plan.md`、`docs/project-status.md`、`docs/roadmap.md`、本交接文件。
- `下一步` 做完差异和文档链接检查后，继续核对 R8b-1 余下外发入口的拒绝矩阵。G3 真实质量评测仍需获准 development/held-out 样本、独立标签/仲裁、接收用途授权、预算和事前门槛；不能用 synthetic probe 代替。

## 2026-11-28 最新续接点：R8b-1 终审来源拒绝顺序

- `已核实` AI 终审运行入口先调用 `validate_final_review_provider_configuration()`，随后才计算 route fingerprint 和读取审核上下文；模型来源为 `unknown` 时在 API Key 读取前失败。
- `已补齐` `tests/test_translation_review.py` 覆盖授权齐全但 reviewer 来源 unknown 的入口拒绝，断言不读 Key、不创建 OpenAI client、不加载 review context。运行时代码未改。
- `已验证` `tests.test_translation_review`：83 项运行、1 项平台能力跳过、0 失败；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,519 项运行、9 项平台能力跳过、0 失败（154.399 秒）。本次仅增加测试，因此 E2E 未重跑；最近一次同日结果为 7 项 mock E2E 通过，HTTP 仅访问本机 loopback。
- `当前边界` R8b-1 的 action × payload × grant × source/protocol × fallback 矩阵仍未完成；G3 仍需获批 development/held-out 样本、用途授权、独立标签/仲裁、预算及事前门槛。
- `下一步` 继续盘点其他真实 Provider 调用入口缺少的拒绝顺序断言；详情见[阶段方案](../model-provider-configuration-plan.md#2026-11-28-r8b-1-终审来源拒绝顺序)。

## 2026-11-28 最新续接点：Windows Gemini binding 脱敏诊断

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，开始时 HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。开始时工作区已有 `docs/project-status.md`、`docs/roadmap.md` 修改和未跟踪的 `docs/translation-system-evaluation-plan.md`；均保留。
- `已实现` `/api-diagnose` 对 Gemini Decision 1/Google GenAI Embedding 显示已保存的数据层级声明；Gemini Embedding 2 同时显示输出维度或 `API 默认`，并明确层级没有远端核验。tier=`unknown` 时输出 `API_DIAG_GOOGLE_TIER_UNKNOWN`，说明相应请求会被运行时授权预检拒绝。仍不展示 credential reference、生产方或来源依据。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_diagnostics -q`：36 项通过，包含隔离 profile 的真实 line-mode CLI 检查，确认 unknown tier 与专用阻断码可见，并覆盖无 secret reads、无网络和敏感字段不泄漏。
- `已补齐` Windows 真实键盘 TTY `/api-diagnose` 覆盖：`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-api-diagnose` 使用临时 v14 profile，确认 D1/E2 路由、paid 声明和 768 维显示，诊断后 profile 字节不变且不触发 endpoint probe；退出码 0。runner 参数测试 `tests.test_windows_api_pool_tui_smoke`：8 项通过。
- `已验证` 诊断/CLI/Windows smoke 定向套件 170 项运行、1 项平台能力跳过、0 失败；D1/Embedding/RAG/评测/shadow 专项 235 项通过，HTTP fixture 均为本机 loopback。相关 Python 编译及 `git diff --check` 通过。
- `已验证` 当前工作树整仓单测 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,518 项运行、9 项平台能力跳过、0 失败（159.626 秒）；mock E2E `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过、0 失败（222.533 秒，退出码 0）。E2E 负向 fixture 会打印预期 content-filter 和段落数量异常；HTTP 只访问 runner 分配的本机 loopback 端口。
- `风险记录` 首轮新增 smoke 曾把随机 synthetic pool reference 传给 Windows Credential Manager 删除接口，随后被专用 reference 的保护检查中断。没有凭据读取或网络请求；因为写入函数被进程内替身覆盖，没有为本轮创建 OS credential。无法在不检查用户凭据库的情况下确认随机目标此前是否存在。runner 已修正为诊断场景不调用任何 OS credential-store API，后续通过的 smoke 使用该修正版。
- `当前边界` 本次未读真实 profile、Key、Credential Manager 或项目正文，未发真实 Google 请求。D1 的生产用途仍限 reviewed-TM 保守 Noul 重排；Choice/Score 和风险分析仍为受控试验/旁路。G3 需要获批样本、独立标签/仲裁、Google 接收用途授权、预算及预设门槛；R8b-1 调用点拒绝矩阵仍未全部完成。
- `下一步` 继续 R8b-1 尚未完成的 action × payload × grant × source/protocol × fallback 拒绝矩阵；由配置所有者在本机查看诊断摘要并提供不含秘密的必要信息。G3 仍需获批样本、接收用途授权、独立标签/仲裁、预算和事前门槛。
- 证据：[开发记录](../development.md#2026-11-28-windows-gemini-binding-脱敏诊断补齐)、[API 配置方案](../model-provider-configuration-plan.md#本机只读诊断入口)。

## 2026-11-27 最新续接点：Windows HTTP consent 范围

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留混合 tracked/untracked 修改；未暂存、提交、重置或清理；受保护 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` 完整 profile 中的 HTTP routes 仍做结构校验；公网 HTTP 同意仅针对进入当前 Provider 子进程环境的已分配职责/fallback 生成 routes，以及本次确实加载的 Embedding route。未分配 pool slot 和被排除的 Embedding 不要求确认、不读取其 Key。生成子进程包含全部已分配职责 routes，确认范围不一定只对应一个阶段的请求。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_runtime tests.test_translator_cli -q`：145 项运行、1 项平台能力跳过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,515 项运行、9 项平台能力跳过、0 失败（159.271 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（231.342 秒，退出码 0）。负向 fixture 的 content-filter 与段落错配堆栈属于预期测试输出。
- `当前边界` 没有读取真实 profile、Credential Manager、项目正文或调用外部 Provider。R8b-1 仍未完成全部 action × payload × grant × source/protocol × fallback 组合；G3 仍需获批样本、独立标注/仲裁、用途授权、预算与事前门槛。
- `下一步` 继续从实际外发调用点补充缺失的拒绝顺序测试，再按[阶段计划](../model-provider-configuration-plan.md#2026-11-27-r8b-剩余职责矩阵与执行顺序)推进。运行命令为 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 和 `.venv\Scripts\python.exe tests\run_tests.py`；当前无需外部服务或真实凭据。
- 证据：[开发记录](../development.md#2026-11-27-windows-http-consent-按活动-action-路由限定)、[配置方案](../model-provider-configuration-plan.md#2026-11-27-windows-http-consent-按活动-action-路由限定)。

## 2026-11-27 此前续接点：Google 调用授权拒绝矩阵

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留混合 tracked/untracked 修改；未暂存、提交、重置或清理；受保护 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已补齐` Decision shadow 在完整 grants + unknown origin 下拒绝，且不读 Key、不建 SDK client、不写 request intent。Decision trial 的缺 grant 与 unknown origin 都通过实际来源/类别 preflight 拒绝，不读保存凭据、不调用 rerank、不写 `sent_unknown`。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_tm_decision_trial`：42 项通过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,512 项运行、9 项按平台能力跳过、0 失败（162.306 秒）。两测试文件 `py_compile` 与 `git diff --check` 通过。此次没有重跑 E2E；最近一次 loopback mock E2E 7 项通过，结果见开发记录。
- `当前边界` R8b-1 仍未完成所有 action × payload × grant × source/protocol × fallback 组合；没有真实 Google/Provider 请求、profile/凭据读取或模型质量证据。D1/Embedding G3 需要获批 development/held-out 样本、独立标签与仲裁、接收用途授权、预算及预设门槛。
- `下一步` 继续从实际外发调用点补尚缺的拒绝契约；不扩大 grants，不启用未经标签评测的 D1 Choice/Score 生产排序，也不引入未经授权的多模态输入。
- 证据：[R8b-1 开发记录](../development.md#2026-11-27-r8b-1-外部调用授权拒绝与-key-读取顺序)、[阶段计划](../model-provider-configuration-plan.md#2026-11-27-r8b-剩余职责矩阵与执行顺序)。

## 2026-11-27 最新续接点：Windows API route preflight 后惰性读取凭据

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。保留混合 tracked/untracked 修改；未暂存、提交、重置或清理；受保护 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` profile activation 向 child 传脱敏配置、路径和 SHA-256，不预读 active pool/Decision/Embedding keys。`api_pool_runtime.get_runtime_profile_credential()` 只有在 route 前置授权通过后才解析指定 secret，并拒绝 profile 摘要变化。pipeline pool key 显式环境值优先，缺失时再惰性解析。
- `已实现` Gemini Decision 和 Embedding 在数据类别/来源门禁之后读保存 key；Decision trial 在 durable `sent_unknown` 前完成 preflight/Key 检查；Embedding async batch 在 `SEND` 后读 key。临时 API session 移除保存 profile 的延迟解析路径。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,500 项运行、9 项 Windows 能力跳过、0 失败（160.890 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 mock E2E 通过、0 失败（233.452 秒，退出码 0）。文档编辑后，13 个受影响 Python 源码与测试文件 `py_compile` 通过，完整工作区 `git diff --check` 通过。没有真实 Provider、用户 profile 或 Credential Manager 读取。
- `关键文件` `api_pool_store.py`、`api_pool_runtime.py`、`pipeline.py`、`embedding_provider.py`、`gemini_decision.py`、`gemini_embedding_batch.py`、`tm_decision_trial.py`、`translator_cli.py`；回归覆盖位于对应 `tests/test_api_pool_runtime.py`、`tests/test_gemini_embedding_batch.py`、`tests/test_tm_decision_trial.py`、`tests/test_tm_embedding_trial.py`、`tests/test_translator_cli.py`。
- `剩余风险` profile activation 仍按完整 profile 扫描公网 HTTP consent targets；真实 Windows Credential Manager/Provider 行为未验证。R8b-1 其他职责的 payload × grant × source/protocol × fallback 组合未全部验收。
- `下一步` 继续 R8b-1 中尚无逐入口拒绝测试的契约组合。复杂度职责不新增未确认的 trigger。Gemini G3 仍需获批 development/held-out 样本、独立标签/仲裁、Google 接收用途授权、预算和预设门槛。
- 可复跑命令：`.venv\Scripts\python.exe scripts\run_unit_tests.py`；`.venv\Scripts\python.exe tests\run_tests.py`；`.venv\Scripts\python.exe -m py_compile api_pool_store.py api_pool_runtime.py pipeline.py embedding_provider.py gemini_decision.py gemini_embedding_batch.py tm_decision_trial.py translator_cli.py tests\test_api_pool_runtime.py tests\test_gemini_embedding_batch.py tests\test_tm_decision_trial.py tests\test_tm_embedding_trial.py tests\test_translator_cli.py`；`git diff --check`。
- 证据：[开发验证记录](../development.md#2026-11-27-windows-api-授权后惰性读取凭据)、[阶段计划](../model-provider-configuration-plan.md#2026-11-27-windows-api-授权后惰性读取凭据)。

## 2026-11-27 最新续接点：Windows API action 专用凭据隔离

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区已有混合 tracked/untracked 修改，全部保留；未暂存、提交、重置或清理；受保护 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` `api_pool_store.py` 支持 runtime 不读取 Embedding credential；`api_pool_runtime.py` 支持 generation action 跳过 Decision/Embedding credential。`translator_cli.py` 对 metadata/knowledge generation/review 与 AI translation review 使用 generation-only scope，对 TM Embedding candidate 使用 embedding-only scope；新增 action scope 输入校验。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_runtime tests.test_translator_cli tests.test_metadata_translation tests.test_knowledge_extraction_unit tests.test_knowledge_ai_review -q`：238 项通过、1 项 Windows 能力跳过。相关 Python `py_compile` 与 `git diff --check` 均通过。合成 runtime 测试确认只读分配给生成职责的 Key；TM Embedding CLI test mock loader。
- `已知边界` 无关公网 HTTP endpoint 仍可能因 profile-wide consent target scan 提示确认。已分配 route credentials 仍在 action 激活时读取；本轮不改 profile schema/grants，也不请求真实 Provider。
- `验证注意` 早于 TM Embedding CLI loader mock 隔离的一次同组运行，可能访问默认 profile path；其内容与 Credential Manager 均未检查，输出未包含密钥值。隔离后的当前运行通过。
- `下一步` 继续 R8b-1 action × payload × grant × source/protocol 拒绝矩阵。不要为尚未确定的职责新增 complexity trigger。Gemini G3 仍需获批 development/held-out 样本、独立标注与仲裁、Google 接收用途授权、预算及事前门槛。计划和阶段标准见[模型/API 配置方案](../model-provider-configuration-plan.md#2026-11-27-r8b-剩余职责矩阵与执行顺序)。

## 2026-11-27 最新续接点：Windows API runtime 跳过未分配凭据

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区有既有混合 tracked/untracked 修改；均保留，未暂存、提交、重置或清理。受保护 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` `api_pool_store.load_profile()` 默认仍解析全部 pool credentials，供向导管理与重绑使用；`api_pool_runtime.load_saved_provider_environment()` 以 `include_unassigned_pool_credentials=False` 只解析实际角色 assignments 和 fallback slots。未分配 API 仍留在 profile，但不进 runtime child environment。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_runtime tests.test_translator_cli tests.test_windows_api_pool_tui_smoke -q`：279 项通过、1 项平台能力跳过；相关 `py_compile` 与 `git diff --check` 通过。
- `未验证` 未读取真实 profile、Key、Credential Manager 或项目文本；没有真实 Provider 请求。已分配 pool、Decision 和 Embedding 凭据仍在用户明确启动 Provider action 时装入该次环境。具体入口和剩余矩阵见[模型/API 方案](../model-provider-configuration-plan.md#2026-11-27-windows-api-runtime-凭据范围)。
- 下一步：完成 R8b-1 剩余 action × 实际 payload × grant × source/protocol 契约。若继续延迟活跃凭据读取，先明确每类 CLI action 会触及哪些职责，并覆盖拒绝路径在 Credential Manager 读取前终止。

## 2026-11-27 最新续接点：四协议 Windows API 向导 loopback 复验通过

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。原有 tracked/untracked 修改均保留；未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已验证` Windows 键盘 TTY 四条路径均通过：`--loopback-probe`、`--loopback-probe-responses`、`--loopback-probe-anthropic`、`--loopback-probe-google`。每条做一次本机 catalog GET、选模/保存、一次固定 synthetic generation POST，随后返回统一入口。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_windows_api_pool_tui_smoke -q`：58 项通过。harness 检查 endpoint/auth/payload/model/profile；Anthropic version header 是 `2026-10-21`。无真实 Provider 请求。
- `已改进` 请求数失败诊断只显示 method/path，不输出认证头或正文。无 TTY 的首次尝试因交互 EOF 退出；真实 PTY 下四协议场景均已复验成功。
- `当前断点` 四协议 TTY/loopback 子项已完成；R8b-1 的逐职责 payload/grant/route 拒绝矩阵仍未完成。R8b-2 不新增未确认的复杂职责；Gemini G3 仍等待获批 development/held-out 数据、标签与仲裁、接收用途授权、预算及预设门槛。
- 证据：[开发验证](../development.md#2026-11-27-windows-api-向导四协议-loopback-全链路复验)、[配置阶段方案](../model-provider-configuration-plan.md#2026-11-27-r8b-剩余职责矩阵与执行顺序)。

## 2026-11-27 最新续接点：Embedding context 失败边界全量回归通过

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留原有 tracked/untracked 修改；未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,492 项运行、9 项 Windows 能力跳过、0 失败（156.712 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（224.018 秒，退出码 0）；负向 fixture traceback 为预期输出，网络仅访问本机 mock。
- `当前边界` 新 pipeline regression 覆盖 Embedding 2 超限时 context 阶段 fail closed、后续阶段不运行且不落章节输出/事务。该结果不验证真实 Google `countTokens`、账号权限、费用或检索/译文收益。
- `下一步` Gemini G3 仍需获准 development/held-out 样本、独立人工标签与仲裁、Google 接收端和用途/类别授权、预算上限及预设门槛；满足后先冻结 development 策略，再做 held-out。其余 API 工作继续按[阶段方案](../model-provider-configuration-plan.md#2026-11-27-r8b-剩余职责矩阵与执行顺序)补齐 R8b-1 逐入口 route/grant 契约。
- 证据：[开发验证](../development.md#2026-11-27-gemini-embedding-查询超限的章节失败边界)、[项目状态](../project-status.md#2026-11-27-gemini-embedding-超限失败边界全量回归)。

## 2026-11-27 最新续接点：Embedding 超限章节失败路径已锁定

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留既有 tracked/untracked 修改；未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已实现/已验证` Embedding 2 token preflight 对超限输入 fail closed；章节 query 失败经过 RAG 进入 pipeline `context` failure，并写不含章节正文的 StageReport。新增 pipeline contract 测试验证后续阶段未调用、译文与 chapter transaction 均未生成；单项测试 1 项通过。
- `当前策略` 不把超限当作空检索结果，也不自动切块；单章停止后可修复输入或计数条件并重试。未获真实 Google countTokens 契约、长查询频率或标签评测前不改策略。
- `已知限制` 测试用合成 TM 和模拟 8,192-token 错误；没有真实 endpoint 请求、项目章节 token 统计或 Embedding 质量/成本/延迟证据。
- 下一步：在明确授权的 token 样本或合成等价样本上分析超限发生率；只有存在实际需要时，才对隔离分块候选做已标注检索评测及 baseline/candidate 配对译文盲评。D1 的 G3 仍等待 development/held-out 数据、独立标签/仲裁、接收端和用途授权、预算与预设门槛。
- 代码与验证：[pipeline contract](../../tests/test_pipeline_contracts.py)、[开发记录](../development.md#2026-11-27-gemini-embedding-查询超限的章节失败边界)、[Embedding 评测契约](../embedding-ranking-evaluation.md)。

## 2026-11-27 最新续接点：Embedding 2 发送前 token preflight

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留工作区原有修改；未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已实现` `embedding_provider.validate_gemini_embedding_2_input_tokens()` 在同步 `Embedding 2` `embed_content` 前，以最终 query/document `Content` 调用 `models.count_tokens`；单项超 8,192、计数接口异常/非法或方法缺失时 fail closed。aggregate 超限递归拆分计数输入，不拆 embedding 输入。
- `已实现` `gemini_embedding_batch.generate_embeddings_async_batch()` 在写 `sent_unknown` 发送意图和创建远端 batch 前执行相同预检。新任务超限不落状态、不提交；既有任务 resume 不重复预检或发送。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit tests.test_gemini_embedding_batch -q`：38 项通过。SDK loopback 核对 `:countTokens` 先于同步 batch embedding 与 async batch submission。相关代码与测试见[开发记录](../development.md#2026-11-27-gemini-embedding-2-token-preflight)。
- `已验证` 扩大 RAG/对齐/TM/embedding 回归 155 项通过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,491 项运行、9 项 Windows 能力跳过、0 失败（156.118 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（223.996 秒，退出码 0）。负向 fixture 的内容过滤/段落错配异常为预期输出。
- `未验证/风险` 未访问真实 Google。Google Developer endpoint 对 Embedding 2 的 `countTokens` 兼容、真实 token 边界、额外请求费用和延迟未知；每个 embedding batch 会多至少一次网络往返，aggregate 过限时会递归计数。未实施自动文本切块，检索质量和最终译文未改变/未验证。
- `下一步` 本地代码与 Windows 回归已完成。只有获准 Google endpoint/tier、用途授权和预算具备时才验证真实 `countTokens` 的兼容性与调用开销；随后再用获准样本比较整章向量和候选分块策略。D1 G3 仍需仓库外获批样本、独立标签/仲裁、held-out 门槛及 paired translation 盲评。不要读取/修改 protected freshness JSON，不要将真实文本发送到未核验接收端。

## 2026-11-27 最新续接点：API route 矩阵复核

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树保留所有既有 tracked/untracked 修改；未暂存、提交、重置或清理。受保护 freshness JSON 未读取。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1487 项运行、9 项 Windows 能力跳过、0 失败（155.681 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（231.590 秒，退出码 0）。E2E 负向 fixture 的内容过滤/段落错配异常是预期输出。
- `当前基线` 四种 generation protocol 由 `api_protocols.py` 处理；Google Decision/Embedding 使用专用 bindings。pipeline 角色、终审/rework、知识与 metadata 脚本的 payload categories/route preflight 盘点见[阶段方案](../model-provider-configuration-plan.md#2026-11-27-r8b-剩余职责矩阵与执行顺序)。
- `范围` 本轮只做源码盘点和文档交接，没有更改运行时代码、profile、grants 或 credentials；没有真实 Google/Provider 请求，也没有读取作品文本。
- `下一步` 优先补齐 R8b 尚无逐入口测试的 route/授权拒绝组合；不要为未确定的职责臆造 complex route。Gemini Embedding 2 token count/超限行为须先在获准 synthetic Google endpoint/层级验证。G3 需获批 development/held-out 样本、独立标签/仲裁、接收端及用途授权、预算与预设数值门槛。路线与完成标准见[模型/API 配置方案](../model-provider-configuration-plan.md#2026-11-27-r8b-剩余职责矩阵与执行顺序)。

## 2026-11-27 最新续接点：Gemini D1/Embedding 2 当前树复验

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。本轮仅复验，未改运行时代码、未暂存或提交；既有工作树修改全部保留，受保护 freshness JSON 未读取。
- `已确认` D1 的 reviewed-TM 保守重排、Choice/Score trial、译文风险 shadow 及 Embedding 2 文本 RAG/TM/章节对齐路径均已在本地代码；Windows API 向导可独立配置 Gemini Decision/Embedding binding。D1 门槛尚未通过项目 gold set 校准；风险 shadow 不参与终审或发布；Embedding candidate 不自动切换。
- `已验证` Gemini 12 模块 222 项通过；Windows 整仓单测 1487 项运行、9 项能力跳过、0 失败（153.991 秒）；loopback mock E2E 7 项通过（226.350 秒，退出码 0）；`py_compile`、`git diff --check` 通过。详细测试和限制见[开发验证记录](../development.md#2026-11-27-gemini-decision-1-与-embedding-2-当前树复验)。
- `未验证` 没有真实 Google 请求、真实项目文本或凭据读取；真实端点、质量、Embedding 召回、成本、配额、延迟和端到端性能仍未知。
- `下一步` 仅在 G3 前置到齐后继续：仓库外获批 development/held-out 样本、独立标签/仲裁、接收方及数据用途授权、预算上限、预设数值门槛。先 dry-run、冻结 development 策略，再运行 held-out；未达标保留 cosine 与现有 Embedding snapshot。完整阶段见[模型/API 配置方案](../model-provider-configuration-plan.md#gemini-分阶段实施与验收)。
- `本轮补充` Google Embeddings guide 明确每项输入上限为 8,192 tokens，超限会静默截断；本机 `google-genai` 3.6.1 对 Gemini API 不支持响应 `truncated` 标志，也会在发请求前拒绝 `auto_truncate`，所以当前检查不能证明整章输入完整或请求非截断。同步和异步 batch loopback 现在断言请求不携带 `autoTruncate`。Decision 的多问题共享一次 forward pass 已由每 query 的 Noul 请求使用；跨 query 合批没有证据收益，且会共享 query 上下文。D1 排序指标也不代表生成译文改进。已将 Embedding token 预检/分块验证及 D1 下游配对盲评记录到开发记录与评测契约；未改变运行时向量/排序策略。续接见[新复核](../development.md#2026-11-27-gemini-d1-下游质量与-embedding-输入边界复核)。

## 2026-11-27 最新续接点：R8b 按阶段可达性校验 fallback

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留既有修改；未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已修复` `pipeline._configured_pipeline_stage_requests()` 将 `allow_fallback` 纳入每阶段契约；复杂校对为 false。`validate_provider_configuration()` 对该阶段仍验证主 route 和完整 payload，但跳过其不可达的 pool/JYQF/Gemini fallback。JYQF 仅在运行时可达且未被 pool fallback 覆盖的 JOJO route 上计入。
- `已验证` `tests.test_pipeline_contracts.TestProviderRouting` 66 项通过；`tests.test_pipeline_contracts` 182 项通过；`py_compile` 通过。整仓 `scripts\run_unit_tests.py` 1487 项运行、9 项 Windows 能力跳过、0 失败（153.871 秒）；`tests\run_tests.py` 7 项 loopback mock E2E 通过、0 失败（223.749 秒，退出码 0）；`git diff --check` 通过。负向 fixture traceback 属预期输出。
- `边界` 没有真实 Provider 请求，未读取真实 profile/Key/项目文本；不改 profile/schema 或 grants。JYQF 开关开启但无 fallback-enabled JOJO stage 时启动前失败关闭。
- `下一步` 继续 R8b 其他职责的真实 payload × complexity × provider-source/protocol 与 fallback 矩阵；R8c reasoning mapping 后置。Gemini G3 仍需外部获批样本、独立标签/仲裁、接收用途授权、预算和预设 held-out 门槛。详细记录见[开发验证](../development.md#2026-11-27-r8b-按阶段可达性校验回退路由)和[路线图](../roadmap.md#2026-11-27-r8b-fallback-按实际可达职责预检)。

## 2026-11-27 最新续接点：R8b 终审 route 独立性

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留已有全部修改；未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已修复` `pipeline.validate_final_review_provider_configuration()` 现在验证 `FINAL_REVIEW_MODEL` 不与已配置的初译、校对、返工或复杂校对 endpoint/model identity 共用。测试先证明旧 runtime guard 会漏放三种 route 冲突；修复后阻断发生在 provider authorization 和 Key 读取之前。
- `已复核` review-policy definitions 在本项目分类为 `book_knowledge`；终审和返工请求保留完整类别 grant，但不发送 glossary/summary/TM。对应数据边界见[翻译流程](../translation-workflow.md#ai-终审与发布)和[架构](../architecture.md)。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_translation_review tests.test_api_pool -q`：396 项通过、1 项平台能力跳过；`.venv\Scripts\python.exe -m py_compile pipeline.py tests\test_pipeline_contracts.py` 与 `git diff --check` 通过。
- `已验证` 修复后的整仓复验：`.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1485 项运行、9 项 Windows 能力跳过、0 失败（158.569 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项 loopback mock E2E 通过、0 失败（226.319 秒，退出码 0）。E2E 的内容过滤/段落错配 traceback 属预期负向 fixture。代码核对另确认主 pipeline 类别与 payload 对齐、metadata 仅发送 `source_text`、Embedding 请求仅发送源文本；这不是全职责矩阵验收。
- `当前状态` 这是 R8b 的一个 route-preflight 子项，不表示 R8b 整体完成。全职责 normal/complex 与 source/protocol 矩阵、R8c reasoning mapping 仍未完成。没有真实 Provider 调用，也没有读取真实 profile/Key/项目文本。
- `下一步` 依据[模型/API 配置计划](../model-provider-configuration-plan.md#2026-11-27-r8b-ai-rework-payload-授权对齐)继续盘点未覆盖职责；逐项测试 payload category、route source/protocol、复杂任务选择和内容拦截不回退。Gemini G3 仍需外部获批样本、授权、独立标签/仲裁、费用上限和预设 held-out 门槛。

## 2026-11-27 最新续接点：Gemini Decision 1 / Embedding 2 全量回归复验

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区有此前大量 tracked/untracked 修改；全部保留，未暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已确认` 本地集成已存在：`gemini_decision.py` 对 reviewed-TM 执行最多 8 候选的 relevance/fidelity Noul 保守重排；受控 trial 同请求采集 Choice/Score；译文风险 shadow 不改变正式审核结果。`embedding_provider.py`、`rag_engine.py` 与 `gemini_embedding_batch.py` 提供 Gemini Embedding 2 文本向量、RAG/TM/对齐、隔离候选重建和评测路径。
- `已验证` 12 个 Gemini Decision/Embedding/RAG/trial/evaluator/shadow 定向模块 222 项通过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1484 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、退出码 0。`git diff --check` 通过。E2E 打印的内容拦截/段落错配异常是预期负向 fixture。
- `协议复核` 当前 Google 文档确认 Decision 1 是共享输入上的 typed decisions API，支持并行隔离的 `noul`/`choice`/`score`；Embedding 2 retrieval 使用输入文本任务前缀且支持多模态。当前实现符合文本工作流契约；项目没有媒体来源资产/授权结构，故不将官方多模态能力描述为项目已支持能力。复核记录见[开发验证](../development.md#2026-11-27-gemini-decision-1--embedding-2-协议复核与全量回归)。
- `未验证` 没有请求真实 Google，未读取用户 profile、Key、TM 或作品文本；没有质量/召回、成本、配额、真实服务延迟或端到端性能证据。
- `下一步` G3 阻塞于仓库外获批的 development/held-out query/TM 样本、独立标签与仲裁、Google 接收端和用途/类别授权、费用上限及预设数值门槛。前置条件到齐后先 dry-run、冻结 development 策略，再做 held-out；在此之前不扩 D1 生产用途、不调整阈值、不切换 Embedding snapshot。继续指令：先核对上述前置条件及 [Decision 评测契约](../decision-ranking-evaluation.md)、[Embedding 评测契约](../embedding-ranking-evaluation.md)，再按计划启动 G3。

## 2026-11-27 最新续接点：R8b AI rework 授权类别对齐

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区含此前大量 tracked/untracked 修改，均保留；未暂存、提交、重置或清理，受保护 freshness JSON 未读取。
- `已修复` `ai_translation_rework._build_rework_prompt()` 提交 policy issue definitions；这些定义属于 `book_knowledge`。`pipeline.validate_translation_rework_provider_configuration()` 与实际 `UnifiedAgent` 现在都申报 `FULL_TRANSLATION_CATEGORIES`。API pool profile v14 的 `REWORK_MODEL` 已要求相同三类 grants，无需迁移或扩权。
- `已验证` 新回归先在旧实现上失败，证明只有 `source_text`/`translation_text` grants 时旧 preflight 会放行；修复后缺少 `book_knowledge` 时在 `get_api_key` 前拒绝。pipeline contract 179 项通过；实际默认 agent 路径的无效响应测试 1 项通过，确认完整类别、`allow_fallback=False` 且不写入候选。
- `已验证` `.venv\Scripts\python.exe -m py_compile pipeline.py ai_translation_rework.py tests\test_pipeline_contracts.py tests\test_translation_review.py` 与 `git diff --check` 通过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1484 项运行、9 项 Windows 能力跳过、0 失败（155.349 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（224.564 秒，退出码 0）。E2E 负向 fixture 会打印预期内容过滤/段落数错配 traceback。
- 没有真实 Provider/Google 请求，也没有读取真实凭据或项目文本。
- 下一步：全量单测和 mock E2E 已在本检查点通过；继续 R8b 其他职责的真实 payload × complexity × provider source/protocol preflight 矩阵，逐阶段验证。复验命令为 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 和 `.venv\Scripts\python.exe tests\run_tests.py`。Gemini G3 仍需要获批样本、接收用途/类别授权、独立标签、预算与预设门槛。
- 详情：[开发记录](../development.md#2026-11-27-r8b-ai-rework-授权类别对齐)、[路线图](../roadmap.md#2026-11-27-r8b-ai-rework-授权类别对齐)。

## 2026-11-27 最新续接点：Gemini Decision 1 / Embedding 2 本地接入复验

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区已有大量 tracked/untracked 用户/任务修改，全部保留；未暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已验证` D1/Embedding/RAG/trial/evaluator/shadow 12 模块 222 项通过。Windows `--embedding-binding` 键盘 TTY 保存/回读当前 v14 隔离 binding；`--loopback-embedding-probe` 单次请求到本地 `/v1beta/models/gemini-embedding-2:batchEmbedContents` 并解析 768 维合成向量；`--loopback-decision-probe` 单次请求到本地 `/v1beta/decisions` 并解析 Decision 响应。两个 saved-binding probe 都保持 profile 字节不变，外部 Provider 请求为 0。
- `已验证` 本轮整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1483 项运行、9 项 Windows 能力跳过、0 失败（160.525 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项 loopback mock E2E 通过（228.201 秒，退出码 0）。负向 fixture 的内容过滤和段落错配堆栈是预期输出。
- 本次 Windows 续接复验：D1/Embedding/RAG/trial/evaluator/shadow 12 模块 222 项通过（10.418 秒）；仓库 mock E2E 7 项通过（224.947 秒）。以交互式 PTY 重跑 `--loopback-embedding-probe` 和 `--loopback-decision-probe` 均成功，各一次 SDK 请求到随机 `127.0.0.1`；Embedding 返回合成 768 维向量，Decision 解析合成 Noul 响应，两个保存 profile 均字节不变。观察到的延迟只属于本机 loopback，不代表 Google 服务性能。
- `tests/run_windows_api_pool_tui_smoke.py` 的保存配置和 loopback probe 场景需要交互式 Windows PTY；无 PTY 时会在确认提示处 EOF，且不会发 probe 请求或修改保存配置。通过 Codex `exec_command` 重跑时需启用 `tty` 并按 runner 指引操作。
- `当前实现` D1 用于 reviewed-TM 相关性/原译忠实度 Noul 保守重排；Choice/Score 为受控试验，risk shadow 不改变审核结果。Embedding 2 文本路径用于 RAG/TM/章节对齐；缓存和 single-flight 只减少进程内重复 query 请求，不构成端到端性能数据。官方多模态能力未接入本项目来源/资产/授权契约。
- `未验证` 未访问真实 Google、真实 profile/Credential Manager、项目文本或 TM。Decision 质量与阈值、Embedding 召回、账户/数据层级、账单、配额、真实延迟和全流程性能仍未知；没有人工 gold set，也没有切换 Embedding snapshot。
- 下一步：从 G3 dry-run 开始。数据所有者须提供仓库外获准 development/held-out query/TM 样本、独立标签及分歧仲裁责任，并确认 Google endpoint/project tier、接收用途/类别授权、预算上限和预设数值门槛。输入到齐后先检查输入契约与隐私，再在 development 冻结索引/prompt/策略，最后一次性运行 held-out。条件未满足前不发项目文本、不改 D1 生产策略、不切换 TM。
- 关键命令：`.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_gemini_embedding_batch tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_tm_decision_labeling tests.test_tm_decision_label_agreement tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation tests.test_translation_decision_shadow -q`；`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --embedding-binding`；然后分别用 `--loopback-embedding-probe`、`--loopback-decision-probe` 重现本地 SDK 探针。详细结果见[开发验证](../development.md#2026-11-27-gemini-decision-1--embedding-2-windows-loopback-复验)及[路线图](../roadmap.md#2026-11-27-gemini-decision-1--embedding-2-windows-接入复验)。

## 2026-11-27 Gemini fallback Interactions 迁移续接点

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。原有大量 tracked/untracked 修改均保留；未暂存、提交、重置或清理，受保护 freshness JSON 未读取。
- `已实现` `pipeline.UnifiedAgent._call_gemini()` 从 `google-genai generate_content` 改为 `get_openai_client(... protocol="google-interactions")`，stable endpoint，`max_retries=0`，共享授权检查和 JSON schema。`get_base_url()` 保留 `MOCK_SERVER_PORT` 测试覆写。`tests/mock_server.py` 新增 Interactions mock，legacy generateContent fixture 保留。
- `已验证` 3 项 fallback/Interactions contract 通过；`tests.test_pipeline_contracts tests.test_api_protocols` 共 196 项通过；两组 E2E fallback suites 通过；最终 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1483 项、9 skip、0 失败（155.614 秒），`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项、0 失败（221.694 秒，退出码 0）。均为本机 synthetic/loopback，不是 Google 服务验收。
- `未验证` 真实 Google endpoint/model 可用性、收费、质量和时延；没有改变 Decision/Embedding 模型专用 API、阈值或向量 snapshot。
- 下一步：继续完成 R8b 其余职责实际 payload 类别、complexity trigger、provider-source/protocol preflight 矩阵；G3 等待数据授权/样本/标签/预算/门槛。Google 官方说明 Interactions 为默认且推荐的新 API、generateContent 仍受支持；记录见[开发验证](../development.md#2026-11-27-gemini-fallback-迁移到-interactions)。

## 2026-11-27 Gemini fallback 按实际路由检查凭据续接点

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树保留既有大量修改；未暂存、提交、重置或清理，受保护 freshness JSON 未读取。
- `已修复` `pipeline.validate_provider_configuration()` 不再仅因 Gemini `source_text` grant 存在就读取/要求 `GEMINI_API_KEY`。Key 需求来自当前实际配置的 routes；启用 Gemini fallback 时仍先校验 grant 和来源。`tests/test_pipeline_contracts.py` 新测试先复现旧行为的无用 Key 读取，再验证修复。
- `已验证` 三项 fallback/preflight 定向测试通过；整仓单测 1481 项运行、9 项 Windows 能力跳过、0 失败（161.311 秒）；mock E2E 7 项通过（227.007 秒，退出码 0）。E2E 的 content-filter traceback 是预期负向 fixture。测试 HTTP 只访问 loopback。
- 下一步：继续审计并补齐剩余职责的实际 payload × complexity × provider-source/protocol preflight 矩阵；不要在无用例证据时新增复杂模型槽或 lower-exposure 白名单。Gemini G3 继续等待获批样本、用途/类别授权、独立标签、预算及预设验收门槛。
- 关键命令：`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestProviderRouting.test_unused_gemini_grant_does_not_read_or_require_api_key tests.test_pipeline_contracts.TestProviderRouting.test_gemini_fallback_checks_grant_before_reading_api_key tests.test_pipeline_contracts.TestProviderRouting.test_gemini_fallback_reports_missing_key_after_authorization -v`；`.venv\Scripts\python.exe scripts\run_unit_tests.py`；`.venv\Scripts\python.exe tests\run_tests.py`。详情见[开发验证记录](../development.md#2026-11-27-gemini-fallback-按实际路由读取凭据)。

## 2026-11-27 Gemini fallback 授权顺序修复续接点

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树含大量 tracked/untracked 修改，均保留；未暂存、提交、重置或清理，受保护 freshness JSON 未读取。
- `已修复` `pipeline.py` 中 `UnifiedAgent.call()` 不再提前读取 Gemini Key；`_call_gemini()` 在读取 Key 前执行类别授权/模型来源检查。`tests/test_pipeline_contracts.py` 覆盖未授权时禁止 Key 读取，以及授权通过后的缺 Key 错误。
- `已验证` 两项定向回归通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1480 项运行、9 项 Windows 能力跳过、0 失败（165.568 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（229.926 秒，退出码 0）。E2E 输出的 content-filter traceback 来自预期负向 fixture。
- `边界` 未向真实 Google/Provider 发请求，未读取真实 profile/凭据或项目文本。Gemini fallback 启用条件、data grants、Decision/Embedding 路由和阈值未改变。
- 下一步：R8b 继续完成跨职责实际 payload 类别、normal/complex 触发器与 route preflight 覆盖；G3 继续等待获批 development/held-out 样本、Google 接收端与用途/类别授权、独立标签、预算和预设门槛。
- 关键命令：`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestProviderRouting.test_gemini_fallback_checks_grant_before_reading_api_key tests.test_pipeline_contracts.TestProviderRouting.test_gemini_fallback_reports_missing_key_after_authorization -v`；`.venv\Scripts\python.exe scripts\run_unit_tests.py`；`.venv\Scripts\python.exe tests\run_tests.py`。详见[开发验证记录](../development.md#2026-11-27-gemini-fallback-授权前置修复)。

## 2026-11-27 API 授权前置校验与 Gemini 配置复验续接点

- 基线仍是 Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`、branch `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；工作树含既有 tracked/untracked 修改，全部保留。未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已验证` 本轮单测 1478 项通过、9 项 Windows 能力跳过；mock E2E 7 项通过（222.436 秒）；相关 `py_compile`、`git diff --check` 通过。Windows `--embedding-binding` 完成当前 v14 TTY 保存/回读，无 endpoint 请求。上一条 `R8b 标注初译授权修正续接点` 记录的 `--decision-binding` 也已按 `CURRENT_PROFILE_VERSION` 断言通过。
- `当前实现` 请求端在取 Key 前统一校验 endpoint、实际数据类别授权和 high-exposure 来源；本轮另补知识 bundle 合成测试授权，并更新 Decision/Embedding smoke runner 的 profile 版本断言。
- `Gemini 边界` D1 当前仍是最多 8 条已审核 TM 候选的 Noul relevance/fidelity 保守重排；Choice/Score 仅用于受控评测，译文风险 shadow 仅旁路记录。Embedding 2 仍用于 RAG/TM/章节对齐。未做真实 Google 调用、质量收益声明、D1 阈值调整或 TM snapshot 切换。
- 下一步：继续 R8b 全职责输入类别与 complexity/preflight 矩阵。G3 需要数据所有者在仓库外提供获批 development/held-out 样本、独立标签/仲裁、Google 接收端/用途/类别授权、预算和预设门槛；条件未齐前不发送项目文本。
- 关键命令：`.venv\Scripts\python.exe scripts\run_unit_tests.py`；`.venv\Scripts\python.exe tests\run_tests.py`；`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --embedding-binding`。详细证据见[开发验证记录](../development.md#2026-11-27-api-授权前置校验与-gemini-windows-配置复验)。

## 2026-11-27 R8b 标注初译授权修正续接点

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作树原有 tracked/untracked 修改均保留；本轮未暂存、提交、重置或清理。受保护 freshness JSON 未读取。
- `已修复` `pipeline.py` 的上下文标注和初译实际包含 TM 原文/译文对；运行时 agent 与 preflight 均要求 `source_text`、`translation_text`、`book_knowledge`。`api_pool_store.py` schema v14 将这两个职责的最低 grants 对齐实际请求；v1–v13 旧 grant 未静默增加，缺授权在读取 Key 前拒绝。`scripts/configure_api_pool.py` 只会在所需三类已确认后保存 v14；其余旧绑定保持历史 schema/grants。此修正并未改变 Gemini Decision 或 Embedding 的 route、阈值和快照。
- `已验证` `tests.test_pipeline_contracts` 173 项、`tests.test_api_pool` 135 项、`tests.test_windows_api_pool_tui_smoke` 7 项通过。Windows 隔离键盘 TTY `--new-profile-complex` 与 `--unified-keyboard-save-profile` 均完成 profile 保存/回读；统一 `/api` 校验三类授权、无 profile 明文 Key、无 endpoint 请求。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1476 项运行、9 项 Windows 能力跳过、0 失败（163.089 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（235.662 秒，退出码 0）；相关 `py_compile`、`git diff --check` 通过。E2E 负向 fixture 的过滤/契约失败日志是预期路径。
- `发现并修复` 统一 TTY 第一次落盘后断言失败，原因是 runner 仍以历史 v6 计算最低 grants，而向导已正确保存当前 v14。更新 `tests/run_windows_api_pool_tui_smoke.py` 断言使用 `CURRENT_PROFILE_VERSION` 后，完整键盘场景通过。没有向真实 Provider 发请求。
- 下一步：R8b 继续补职责实际 payload × 复杂度 × 来源/协议资格矩阵与 preflight；不要默认添加 low 类别或 reasoning 参数。Gemini D1/Embedding 2 真实 G3 验收仍等待获批 development/held-out 样本、Google 接收端/用途和数据类别授权、预算、独立标签及预设门槛；在这些条件满足前不发送项目文本、不切换 D1 阈值或 Embedding snapshot。
- 关键命令：`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_api_pool tests.test_windows_api_pool_tui_smoke -q`；`.venv\Scripts\python.exe scripts\run_unit_tests.py`；`.venv\Scripts\python.exe tests\run_tests.py`。
- 详情：[开发验证记录](../development.md#2026-11-27-r8b-标注初译数据授权修正与统一-api-tty-复验)、[配置方案](../model-provider-configuration-plan.md#2026-11-27-r8b-风险判级与显式复杂度选择基础)、[路线图](../roadmap.md#2026-11-27-r8b-风险判级与显式复杂度选择基础)。

## 2026-11-27 R8b 风险判级续接点

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树含大量既有 tracked/untracked 修改；全部保留，未暂存、提交、重置或清理。受保护 freshness JSON 未读取。
- `已实现` `utils.py` 添加 payload category classifier、origin-by-exposure gate 与显式 complexity model selector。当前四个 data categories 均 high；空类别 unknown；low whitelist 空。非空 high/unknown 在 `require_provider_data_authorized` 走 source gate，逐 Provider grant 仍独立要求。
- `已实现` proofreading 使用 `normal/complex` selector；缺 complex route 返回未配置而非默默复用 normal；阶段记录新增 route、complexity、data_exposure。profile/schema 未升级，D1/E2 生产策略和向量 snapshot 未改。
- `已验证` 定向 399 项、整仓 1470 项（9 Windows 能力跳过）、mock E2E 7 项通过；Windows `tests\run_windows_api_pool_tui_smoke.py --new-profile-complex` 键盘 TTY 保存隔离 synthetic v13 profile 成功。没有外网 Provider 请求。
- `当前边界` R8b 尚不完整：通用 complex bindings 仅覆盖 proofreading，其他职责的实际 route/preflight、low whitelist 和 R8c reasoning map 待后续。Gemini G3 仍等待获准开发/留出数据、独立标签/仲裁、Google endpoint/tier/用途授权、费用上限和预设量化门槛；此前不得发送项目文本或更改 D1 阈值、生产用途、Embedding identity/snapshot。
- 下一步：先盘点所有现存 model call sites 的实际 payload category 与 normal/complex trigger，把共用判级 gate 接入职责 preflight；加入每个已实现职责的 domestic/overseas/unknown 与 unknown-exposure 拒绝/拦截不回退测试，再评估是否扩 profile。继续使用隔离 TTY 和 synthetic loopback。
- 详情：[开发记录](../development.md#2026-11-27-r8b-风险判级与显式复杂度选择基础)、[配置计划](../model-provider-configuration-plan.md#2026-11-27-r8b-风险判级与显式复杂度选择基础)。

## 2026-11-27 R8a API 首配复杂校对职责续接点

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作树包含大量已有 tracked/untracked 修改；未暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` R8a 当时的工作树 profile 为 v13，并包含复杂校对职责：新建 API 向导可 opt-in 绑定 `COMPLEX_PROOFREAD_MODEL`；候选 endpoint 和 model 均须独立于常规校对及可选终审；配置时收集模型来源证据，仅显式 `overseas` 可绑定。数据 grant 在生成 API Key 读取前确认。运行时仅在 proofread 返回 `severe` 后最多调用一次，不自动 fallback；未配置时保留旧流程。当前 profile v14 与 R8b 修正见本文件顶部续接点。
- `已验证` API pool/runtime/pipeline contract/Windows API TTY 4 模块 318 项通过；API protocol、Google probe/runtime、Gemini Decision/Embedding、RAG、trial/evaluator/shadow 15 模块 284 项通过；相关 `py_compile` 通过。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile-complex` 以 Windows 键盘 TTY 新建临时 v13 profile，写入 synthetic overseas 来源并确认两个 API 的 grants，保存后校验 assignment、来源、grant、secret vault 与 profile 无明文 Key。离线探测菜单选择保存；无真实 Provider 请求。
- `当前边界` 本地 Gemini Decision 1 已有 reviewed-TM Noul 保守重排、独立译文风险 shadow 和 Choice/Score 受控评测；Gemini Embedding 2 已接入 RAG/TM/章节对齐并提供离线对照工具。此增量没有改 D1 阈值、审核/发布策略或 Embedding snapshot。真实 Google 请求、质量/召回、成本、延迟及端到端性能均未验证。
- 下一步：R8b 以小阶段补全 low/high/unknown × normal/complex 跨职责矩阵；低暴露白名单与 reasoning effort 映射分别评审，不从模型名称推断来源或能力。Gemini G3 仍需获准 development/held-out 样本、独立标签、Google 接收端/用途/类别授权、预算和预设量化门槛；满足前不发送项目文本。
- 详情：[R8a 开发记录](../development.md#2026-11-27-windows-api-向导复杂校对职责)、[模型配置方案](../model-provider-configuration-plan.md#2026-11-27-r8a-首次-api-向导复杂校对配置)、[路线图](../roadmap.md#2026-11-27-r8a-首次-api-向导复杂校对配置)。

## 2026-11-27 Gemini Decision / Embedding 当前树集成复验断点

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区已有大量 tracked/untracked 修改；全部保留，未暂存、提交、重置或清理，受保护 freshness JSON 未读取。
- `已确认` 本地 D1/Embedding 2 集成代码及配置已在当前工作树：Decision 对已审核 TM 做保守 Noul 重排、另有不改审核结果的译文风险 shadow；Choice/Score 保持受控评测；Embedding 2 接入 RAG/TM/章节对齐并有独立 vector identity 与离线比较流程。
- `已验证` 13 个 Gemini/API/RAG/trial/evaluator unittest 模块 381 项通过；Windows 键盘 TTY shadow 请求只到随机 loopback；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1463 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项通过（232.409 秒）；相关 `py_compile` 与最终 `git diff --check` 通过。
- `已复验` 2026-11-27 续接：Gemini Decision / Embedding 定向单测 311 项、`tests.test_windows_api_pool_tui_smoke` 7 项、整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 1470 项（9 项 Windows 能力跳过）均通过；隔离 Windows 键盘 TTY 下 `--decision-binding` 与 `--embedding-binding` 均保存并重载预期配置。Embedding profile v9 保留 `gemini-embedding-2`、paid 声明、`source_text` grant、768 维和独立合成凭据；普通 API route 不变，未请求 endpoint。`.venv\Scripts\python.exe tests\run_tests.py` 在同一续接中 7 项 loopback mock E2E 通过。
- `未验证` 无真实 Google 请求、人工 held-out 质量/成本/延迟证据、真实 Embedding 召回对照或端到端性能收益；没有修改 D1 阈值、生产审核链或 TM snapshot。详见[开发记录](../development.md#2026-11-27-gemini-decision--embedding-当前树集成复验)。
- 下一步 G3 需要数据所有者提供仓库外获准的 development/held-out query/TM 样本和独立人工标签，确认接收 endpoint/project tier、用途/类别授权、费用上限、标签仲裁责任与预先量化门槛。输入到齐后依次 dry-run、development 评测并冻结策略、held-out 验收；之前不发送项目文本。R8 风险/复杂度路由属于另一阶段，不与 G3 捆绑。

## 2026-11-27 Windows API 向导 smoke 保护与 profile 恢复

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树存在大量既有 tracked/untracked 修改；均保留，未暂存、提交、重置或清理。受保护 freshness JSON 未读取或修改。
- `已修复` `tests/run_windows_api_pool_tui_smoke.py` 的 direct configure 场景不再可能误入工作流菜单：进程内替身拦截 handoff；`tests/test_windows_api_pool_tui_smoke.py` 增加替身拒绝及 `sys.modules` 恢复测试。统一 dispatch smoke 仍走临时 `LOCALAPPDATA` 子进程。
- `已验证` Google API 池 TTY 命令 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe-google` 通过。真实键盘 TTY 完成 catalog query、选模、保存、单次 synthetic generation 并拒绝工作流 handoff。SDK/HTTP 实际只访问 harness 的随机 `127.0.0.1`；每种路径一条请求：`GET /v1beta/models`、`POST /v1/interactions`。
- `已验证` API/协议/probe/runtime/TUI/CLI 定向回归 316 项运行、1 项平台能力跳过、0 失败；整仓 Windows 单测 1453 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过；`py_compile` 与 `git diff --check` 通过。详细数字见[开发记录](../development.md#2026-11-27-windows-api-向导隔离与-google-loopback-tty-复验)。
- `配置恢复记录` 更早的一次 TTY 操作误确认进入真实工作流菜单，配置工具将现有 profile 从 schema v3 自动迁移到 v6。已从该迁移自动生成的 v3 备份恢复 profile；原备份保留。只对照了两文件长度与时间戳（各 1625 bytes），未独立计算 hash。该向导路径可能曾将既有凭据载入当时进程内存；未显示/写入凭据值，未选择 Provider action、未发出外网请求。后续成功 smoke 均为临时 profile。
- `操作约束` 不删除保留的 v3 备份，不用真实 profile 做后续 smoke；如需旧版程序读取 profile，先由配置所有者核验当前文件和备份。当前真实 Google 权限、费用、模型身份及 D1/Embedding 质量均未验证。
- `下一步` API 本地交互阶段继续使用隔离 profile 和 synthetic loopback；真实 Gemini G3 仍等待获批数据、用途/endpoint、类别 grant、费用上限、独立标签流程与 held-out 验收门槛。

## 2026-11-27 Gemini Embedding 2 single-flight 断点

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留工作树已有所有 tracked/untracked 修改；未暂存、提交、重置或清理；未读取 freshness JSON。
- `已实现` `rag_engine.py` 的每实例 query-vector LRU 增加同配置/精确 query 并发 single-flight。所有调用在查 cache/in-flight 前分别重新校验授权、Key、Google tier 和 route；失败共享但不缓存，后续请求可重试；不同 Engine/route/query 不共享。
- `已验证` 修改前 RAG 单测 48 项通过；修改后 `.venv\Scripts\python.exe -m unittest tests.test_rag_engine_unit -q` 50 项通过，包含并发成功单请求、并发失败共享和失败后重试。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1452 项运行、9 项 Windows 能力跳过、0 失败（155.647 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（222.235 秒，退出码 0）；`py_compile` 与最终 `git diff --check` 通过。
- `边界` `TranslationPipeline.run_all` 当前逐章顺序执行，因此本增量不宣称完整 pipeline 加速；只减少同一实例并发重复 query。没有真实 Google 调用、性能/费用/质量测量或 Embedding snapshot 切换。
- `下一步` 继续 G3 前置：需要获准 development/held-out 样本、Google 接收端/用途授权、独立标签、预算及预先门槛，才可验证 D1 质量策略或 Embedding candidate。当前不改 D1 阈值、生产风险用途或 TM identity。
- 详情：[开发记录](../development.md#2026-11-27-gemini-embedding-2-同-query-并发-single-flight)、[Embedding 评测](../embedding-ranking-evaluation.md)。

## 2026-11-27 Gemini Decision shadow Windows TTY 闭环断点

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树存在大量既有 tracked/untracked 改动；均保留，未暂存/提交/重置/清理；受保护 freshness JSON 未读取。
- `已实现` `translator_cli.py` 新命令 `translation-decision-shadow` -> `scripts/run_translation_decision_shadow.py` -> `translation_decision_shadow.py`。只对活动审核 run 的当前 source/candidate/review-policy 执行三项固定 Noul 风险 shadow，preview hash/length，不输出文本。完整序列化输入超过 24,000 字符时拒绝。
- `已实现` 统一入口要求先确认启动本机预检；子命令再要求精确 `SEND`。仅在确认之后装载单独 D1 binding/key，并从该隔离环境解析 D1 grants 和 timeout；不调用 `Config.load_config`、不读取项目 JSON 或仓库 `.env`。发送前在每话工作流锁内重验 source/candidate/policy identity。结果限于概率/置信度、请求状态/有限遥测及内容摘要，保存在 `AIReviews/<episode>/DecisionShadow/`，不进入终审报告或发布链。
- `已实现` 请求 intent 在 SDK client 创建/请求前 create-only 保存为 `sent_unknown`。同一 request terminal record 复用；未知状态不重发。只有操作者核验 Google request records 确认无请求，并精确输入 `CONFIRM NOT SENT` 后，才恢复为 `resolved_not_sent` 并可创建下一编号 attempt。不能确认时保持冻结。
- `已验证` Windows TTY runner `tests\run_windows_translation_decision_shadow_tui_smoke.py` 完整驱动菜单、输入合成 run/episode/policy、确认 `SEND`、触发取消清屏并退出；SDK 请求仅到随机 `127.0.0.1`，仅一条 `POST /v1beta/decisions`。它检查嵌套 input JSON、固定问题、hash-bound content-free completed ledger、run/policy/manifests 不变、无发布产物、Credential Manager guard 未触发及外部 Provider 请求数为 0。
- `已修复` 首次 TTY smoke 发现完成事件额外包含 `google_data_tier`；shadow ledger 现要求它与已准备 tier 相同后才落完成结果。新增 mismatch 用例确认结果不写入、状态保持 `sent_unknown`。runner 的输入校验现解析 SDK request 的内层 JSON。
- `已验证` 定向命令 `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_api_pool_runtime tests.test_translation_decision_shadow tests.test_translator_cli -q`：159 项运行、1 项平台能力跳过、0 失败；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1450 项运行、9 项 Windows 能力跳过、0 失败（158.985 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（234.521 秒，退出码 0）。修改涉及 Python 文件 `py_compile` 与全部记录追加后的 `git diff --check` 均通过。
- `范围` G4a 是独立可选观察动作，不改 D1 reviewed-TM 排序策略、AI final reviewer 报告/verdict、返工预算、知识、TM snapshot 或 publish。D1 模型信号没有 accuracy/calibration 证据，不得用于自动复审、返工、审批或质量声明。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1448 项运行、9 项 Windows 能力跳过、0 失败（159.842 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过、退出码 0（227.121 秒）；`git diff --check` 通过。所有 HTTP 请求仅指向本机 mock；未请求真实 Google。
- `未验证` 没有请求真实 Google 或发送项目原文/译文，也没有模型质量、准确率、延迟、费用证据。真实 G3 仍待数据所有者提供获准 development/held-out 样本、独立标签、Google 接收用途授权、预算与预设门槛；门槛满足前不得发送项目数据或把 shadow 信号用于自动复审、返工、审批或发布。
- `下一步` 本地 G4a shadow 和 Windows TTY/loopback 闭环完成。下一阶段是由数据/配置所有者确认 G3 数据位置与许可、接收端/用途、预算、独立标签流程和预设 held-out 门槛；确认前不运行真实 Google 试验，也不改 Decision 阈值、Embedding snapshot 或生产流程。
- 详见[开发记录](../development.md#2026-11-27-gemini-decision-shadow-windows-keyboard-tty-闭环)、[模型配置方案](../model-provider-configuration-plan.md#gemini-分阶段实施与验收)和[路线图](../roadmap.md#2026-11-27-gemini-decision-译文风险-shadow)。

## 2026-11-26 R7c Metadata translation 职责断点

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区有大量 tracked/untracked 修改；全部保留，未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已实现` profile schema v12 增加 `METADATA_TRANSLATION_MODEL`，仅 grant `source_text`。向导、runtime、diagnostics、统一 CLI 和 metadata 执行脚本已绑定到该 role；旧 v1–v11 读取不自动迁移，明确重分配后保存 v12。
- `已验证` API pool/runtime/diagnostics/translator CLI/metadata 定向测试 329 项通过、1 项平台能力跳过；Windows API TUI/Gemini Decision/Embedding/RAG 定向测试 85 项通过。未执行真实 Provider 调用。
- `已验证` `tests\run_windows_api_pool_tui_smoke.py --new-profile` 创建并回读临时 v12 profile；`tests\run_windows_metadata_tui_smoke.py --m1-loopback` 对 8 个字段完成预算预检并只发送一次随机 localhost 请求，候选保持 review_pending，未发送章节正文、来源计划字节不变。
- `已验证` 修复后 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1432 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过，237.221 秒，退出码 0。负向 fixture 输出符合预期，所有 HTTP 请求只到本机 mock。不要访问用户真实 profile、Credential Manager、作品内容或 Google endpoint。
- 风险：旧版程序不能读取 schema v12；无自动降级/反向迁移。不要改真实 profile 来做 smoke。R8 风险/复杂度路由与 G3 Gemini 质量验收不在本增量中。
- R7c 本地验证闭环和状态文档已完成更新。下一阶段从 R8 风险/复杂度路由开始；不要读取/修改 freshness JSON。
- 详细基线：[R7c 开发记录](../development.md#2026-11-26-r7c-metadata-translation-独立职责)。

## 2026-11-26 最新续接点：Gemini saved-binding TTY probes

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树保留既有大量 tracked/untracked 修改；未暂存、提交、重置、清理或读取受保护 freshness JSON。
- `已实现` `api_pool_probe.py` 对 Google SDK 错误兼容 `status_code`、response `status_code` 和整数 HTTP `code`；Windows API TTY smoke runner 支持 Decision/Embedding 各自的 loopback 成功与 429 场景。Embedding 2 的本机 Developer API SDK 请求路径为 `v1beta/models/gemini-embedding-2:batchEmbedContents`；单项请求仍以一个 `requests[]` 表示。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_windows_api_pool_tui_smoke tests.test_api_pool_probe tests.test_api_pool -q`：162 项通过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1428 项运行、9 项 Windows 能力跳过、0 失败。真实 Windows PowerShell 键盘 TTY 手工走通 Decision 与 Embedding 的成功及 429 四个场景；每场景一个请求到 `127.0.0.1`，profile 字节不变，Embedding 429 显示 `rate_limited`。受影响文件 `py_compile`、`git diff --check` 通过。
- smoke 命令：`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-decision-probe`、`--loopback-embedding-probe`、`--loopback-decision-probe-429`、`--loopback-embedding-probe-429`。runner 提示交互步骤；SDK client base URL 被测试 harness 固定到随机本机 loopback。
- `未验证` 本轮未请求 Google、读取真实 profile/Credential Manager/TM/书籍文本或运行 G3。结果不证明真实 endpoint、账户层级/权限、费用、模型质量或召回；G3 需获准 development/held-out 样本、独立标签、接收用途授权、预算及预设门槛。当前不改 D1 生产阈值/用途，不切换 Embedding snapshot。
- 下一步：需要先让数据/配置所有者补齐 G3 输入与外发授权；其前可继续本地 API/CLI 检查和 Windows smoke。工作区含有许多与本增量无关的既有修改，继续前检查 Git status 并原样保留。
- 详细记录：[Gemini Decision / Embedding saved-binding TTY probe](../development.md#2026-11-26-gemini-decision--embedding-saved-binding-tty-probe)。

## 2026-11-26 最新续接点：Gemini Decision / Embedding 配置探测

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区已有大量 tracked/untracked 修改；均保留，未暂存/提交/重置/清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` API 池已保存 Gemini Decision 1 / Embedding 2 管理菜单添加可选一次性 synthetic probe；须逐次输入 `yes` 才发送。只携带固定合成输入和当前保存的 Google API Key，10 秒 timeout、`HttpRetryOptions(attempts=1)`、无自动重试/回退、不保存响应正文、不修改 profile。拒绝时不加载凭据。Embedding 检查向量维度及明确截断标记；Decision 检查 Noul/confidence 结构。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_windows_api_pool_tui_smoke -q`：160 项通过。实际 prompt_toolkit 键盘选择器通过 Decision/Embedding 两个管理入口；本机 `google-genai` SDK loopback 确认 Decision `v1beta` 200 响应解析和 429 单请求。HTTP 只访问测试 loopback `127.0.0.1`。受影响文件 `py_compile`、`git diff --check` 通过。
- `未验证` 没有调用真实 Google endpoint、读取真实 profile/凭据、TM 或书籍文本。probe 只证明一次 synthetic 交换和 response shape；不证明持续可用、权限/配额/账单、Decision 质量或 Embedding 召回。G3 仍需获准 development/held-out 数据、人工标签、接收用途/类别授权、预算和预设门槛。
- 下一步：如本地配置所有者确认需要真实连通性验收，再用上述菜单在已授权 Google 项目对 synthetic 输入运行一次；正式质量策略不变，G3 条件未满足前不改 D1 阈值、不扩展其生产职责、不切换 Embedding snapshot。无需真实请求时继续处理可在 Windows 本地验证的 CLI/API 缺口。
- 详细开发记录：[Gemini Decision / Embedding 配置连通性探测](../development.md#2026-11-26-gemini-decision--embedding-配置连通性探测)。

## 2026-11-26 最新续接点：Embedding 2 截断回执保护

- 基线仍为 Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；工作树有大量既存修改，均保留。未暂存、提交、重置或清理；受保护 freshness JSON 未读取或修改。
- `已实现` `embedding_provider.py` 同步 Gemini 路径和 `gemini_embedding_batch.py` 对响应级/逐项明确截断标志失败关闭；异步 batch 将任务置为 `failed`，不生成候选向量。v11 单一 profile 的 Decision/Embedding 双 binding runtime 回归同时确认各自配置和 Key 正确加载，profile 不含 Key。
- `已验证` Provider/batch/API runtime 定向 43 项通过；整仓单测 1413 项运行、9 项 Windows 能力跳过、0 失败；`tests\run_tests.py` 7 项 loopback mock E2E 通过（212.095 秒，退出码 0）。mock E2E 的 content-filter/段落数量异常输出是预期负向 fixture。
- `未验证` 未调用 Google、读取真实 profile/Key/TM/作品数据。截断回执保护只处理响应中确实出现的 `true` 标志，不是超限预检；真实 Developer API 的 8,192-token 单项边界、计数接口兼容性和截断回执行为仍未知。
- 下一步：在获准 Google 项目、用途与预算内，使用 synthetic 长输入单独验证 Developer API 超限行为和 `count_tokens` 兼容性；确认前不估算 token、切换向量 snapshot 或声称长输入安全。G3 项目排序/召回/译文质量仍需获准 development/held-out 样本与预设门槛。

## 2026-11-26 最新续接点：API 池 v11 恢复 Gemini Embedding binding

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树在本次增量前已有大量 tracked/untracked 修改，全部保留；未暂存、提交、重置或清理。受保护 freshness JSON 未读取或修改。
- `已修复` `_embedding_binding_from_profile()` 的 schema 白名单现在包含 v11。原缺口会使有 `KNOWLEDGE_REVIEW_MODEL` 的 profile 虽然保留 Gemini Embedding 2 binding，运行时 `load_saved_embedding_environment()` 却返回空值。未改 schema、grant、Key 引用或向量 identity。
- `已验证` 新增 v11 profile runtime regression：同一 profile 同时保存 Gemini Decision 1 与 Embedding 2 binding，并确认两条独立加载路径都向 Provider 子进程提供配置和 Key，profile 不含 Key。`tests.test_api_pool_runtime tests.test_api_pool tests.test_gemini_decision tests.test_embedding_provider_unit tests.test_rag_engine_unit` 207 项通过；Embedding/RAG 的 HTTP 只访问测试 loopback。整仓单测 1411 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 7 项通过（退出码 0）。
- E2E 的 content-filter/段落数量错误输出来自预期负向 fixture；runner 的 HTTP 请求只指向本机 loopback mock server。没有连接 Google 或读取用户 profile/Key/TM/作品内容。
- `未验证` 没有项目级模型质量、费用、召回或延迟结果。
- 下一步：继续处理无需真实内容的 Gemini/API 集成缺口。G3 质量验收仍需仓库外获准的 development/held-out 样本、独立标签、Google 接收用途/类别授权、预算及预设门槛；满足前不改 D1 生产阈值、不扩展其审批范围、不切换 Embedding snapshot。
- 验证详情：[开发记录](../development.md#2026-11-26-api-池-v11-gemini-embedding-binding-加载修复)。

## 2026-11-26 最新续接点：Gemini 集成与 v11 Windows 向导复验

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树有大量既存 tracked/untracked 修改；本增量只更新开发/状态/路线图/handoff 文档，没有暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已验证` Windows PTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile` 实际创建两项 synthetic API、逐项选择八项职责、保留终审/备用为空、确认两组 grants、输入隐藏 synthetic Keys、跳过联网探测、保存并回读 schema v11。profile 位于临时目录，Credential Manager 由进程内字典替代。
- `已验证` 当前工作树 API/四协议/Decision/Embedding/RAG/trial/evaluator/TUI 定向 unittest 359 项通过：`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_embedding_provider_unit tests.test_gemini_embedding_batch tests.test_rag_engine_unit tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation tests.test_windows_api_pool_tui_smoke -q`。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（215.107 秒，退出码 0）；content-filter/段落数异常来自预期负向 fixture。所有 SDK/E2E HTTP 均为本机 loopback。
- `已复验` 随后当前树完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1410 项运行、9 项 Windows 能力跳过、0 失败（143.479 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项通过（216.154 秒，退出码 0）。未读写项目私有输入或凭据。
- `已复核` Decision 生产路径仍限 reviewed-TM 候选的 Noul relevance/fidelity top-1 重排，Choice/Score 仅用于受控评测；Embedding 2 仍接入 query/TM/章节对齐文本向量。没有获批项目 gold set/held-out 样本、Google 接收端/用途授权与预算，因此不改变 D1 门槛、扩展其生产职责或切换 Embedding snapshot。
- `已核对` 普通 Gemini 生成走 Interactions；Decision 1 和 Embedding 2 走各自专用端点。当前 `google-genai 3.6.1` 的 `auto_truncate`/截断统计属于 Vertex 专用字段；Gemini Developer API 的 Embedding 2 超长输入行为尚未通过真实端点验证。限制和续接条件见[模型配置方案](../model-provider-configuration-plan.md#2026-11-26-gemini-developer-api-与模型专用端点边界)。
- `未验证` 未请求真实 Google、未读取用户 profile/Key/TM/书籍文本；没有项目排序/召回/译文质量、费用或时延证据。Postman CLI 不在本机；本次 API 合同依据 Google 官方文档与仓库本地 loopback 契约测试。
- 下一步：若质量 G3 的外部输入未就绪，继续处理能本地验收的 CLI/API 缺口；质量声称或模型策略变更前需要仓库外经授权的 development/held-out 样本、独立人工标签、Google 接收用途授权、预算和预设数值门槛。Linux PTY/D-Bus 与真实 endpoint 验收仍未完成。

## 2026-11-26 最新续接点：API 池 v11 知识审核职责

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`；当前工作树有大量既有 tracked/untracked 修改，均保留。未暂存、提交、重置或清理；受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` 源码当前 `CURRENT_PROFILE_VERSION=11`，增加 `KNOWLEDGE_REVIEW_MODEL` 独立职责、`book_knowledge`/`source_text` 最小 grants、诊断/runtime 环境及知识候选审核调用；旧 profile 未配置时回退 `PROOFREAD_MODEL`。v1–v11 可读取且读取不自动迁移，明确职责重分配后才写 v11。
- `已修复` `tests/test_api_pool.py` 中职责重排的行模式/TUI/管理流程选择序列和 `tests/run_windows_temporary_api_translation_tui_smoke.py` 中 v10 断言；改动仅修正过期测试 fixture，没有调整运行时逻辑。
- `已验证` 定向 API/知识审核/CLI 回归 297 项运行、1 项 Windows 能力跳过、0 失败；完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 1410 项运行、9 项 Windows 能力跳过、0 失败（146.498 秒）。本轮未重跑 loopback mock E2E，也未运行 v11 profile 的 TTY 新建 smoke。
- `未验证` 没有 Google 请求、真实 profile/凭据或项目文本访问；Decision/Embedding 的效果、成本和性能没有新增数据。当前可复用的实现仍是 reviewed-TM Noul 重排与 Embedding 2 向量/RAG 路径；G3 仍需获准 development/held-out 数据、独立标签、接收用途/类别授权、预算和预设门槛。
- 下一步：继续按用户当前范围核对 Gemini Decision 1 与 Embedding 2 的运行路径和官方 API 契约；只做不依赖项目文本/真实 Google 调用的本地实现与测试。若需要评估质量或费用，先取得仓库外匿名样本位置及接收/预算授权；门槛满足前不改 D1 生产阈值、不切换 Embedding snapshot。

## 2026-11-26 最新续接点：Gemini Decision / Embedding 评测盲区

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区已有大量 tracked/untracked 修改；本增量只更新 Decision/Embedding 评测、项目现状、开发记录和本 handoff 文档。未暂存、提交、重置或清理；受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已复核` 当前 D1 生产逻辑仍是 reviewed TM Top-8 候选内 Noul relevance/fidelity 重排，低置信/错误退回 cosine；Choice/Score 只进受控评测。Embedding 采集对相同 reviewed TM 原译对运行 baseline/candidate，保存各自 Top-8 排名并比较 Hit Rate/MRR、top-1 有害变化和 query latency。
- `已复核` 仓库与上级 TranslatorAI 工作区按常见 trial/gold/human-score/ranking 文件名未找到预生成匿名 JSON。没有对项目样本跑评测；39 项 evaluator 测试均用本地合成 fixture，全部通过。
- `关键盲区` 两个 evaluator 都没有统计置信区间、最小样本门槛或按章节聚类的不确定性处理。D1 的 candidate 内重排不测 Embedding candidate recall；Embedding collector 仅比较双方 Top-8 并集，不估计完整语料 recall。当前指标也不测最终译文质量、并发吞吐、稳定尾延迟、索引构建时间/大小或真实费用。
- `关键测量边界` D1 latency 是单次 SDK `decisions.create` 调用；Embedding latency 是固定 baseline-first 的单次请求加本地 cosine 排名。查询样本少时 p95 不稳定。Embedding chapter alignment 由 anchor/Gale–Church 决定，向量只在已对齐 pair 上生成；不能把 retrieval 评测当作 alignment accuracy。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_evaluation tests.test_tm_embedding_evaluation -q`：39 项通过。未运行 labeling、trial、Google collector 或外网请求；`git diff --check` 与相关 Markdown 链接仍待本增量收尾。
- 下一步输入：用户提及的匿名 trial/evaluation 产物所在目录；若不存在，则先准备仓库外 development/held-out worksheet、同 query 排名与模型响应、两位独立 reviewer 的相关性/忠实度/0–4 标签和分歧仲裁记录，并明确 Google 接收端/用途、数据 grants、费用上限及数值门槛。按章节隔离 development/held-out；如需置信区间，先决定 opaque chapter group ID 契约。完成前保持 D1 现行阈值与 Embedding snapshot，不扩展 Decision 生产权限。
- 详细契约：[Decision 评测](../decision-ranking-evaluation.md#当前证据与测量盲区2026-11-26)、[Embedding 评测](../embedding-ranking-evaluation.md#当前证据与测量盲区2026-11-26)、[开发与验证](../development.md#2026-11-26-gemini-decision--embedding-评测充分性复核)。

## 2026-11-26 最新续接点：API 池 v10 定向返工职责

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。继续前已检查工作区；存在大量既有 tracked/untracked 修改，全部保留。没有暂存、提交、重置或清理；受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取/修改。
- `已实现` 新增持久 `REWORK_MODEL` 职责并升 profile schema 到 v10。`pipeline.py`、`ai_translation_rework.py` 优先用独立返工 route；旧 v1–v9 缺少该值时回退校对模型。新建/明确重分配后角色授权、运行时环境和终审 identity guard 均包含 REWORK。v9 Decision/Embedding binding 合成升级保留。
- `已修复` 新 profile 初始化路径缺少 HTTP consent 局部变量的问题。`api_pool_diagnostics.py` 现允许解析/展示 v10 返工 route，并对旧 profile 使用 proofread capability fallback；诊断仍不读取凭据或联网。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_diagnostics tests.test_api_pool_runtime tests.test_pipeline_contracts tests.test_windows_api_pool_tui_smoke -q`：320 项通过。`.venv\Scripts\python.exe -m unittest tests.test_ai_translation_workflow_cli tests.test_translation_review tests.test_kakuyomu_workflow -q`：100 项通过、1 项平台能力跳过。
- `已验证` Windows PTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile` 完成双 API 新建、七项职责含返工绑定、grant 确认、离线探测菜单和 v10 保存/回读；只使用临时 synthetic profile/credential，Provider 请求为 0。整仓 `scripts\run_unit_tests.py` 为 1391 项运行、9 项 Windows 能力跳过、0 失败；`tests\run_tests.py` 为 7 项 loopback mock E2E 通过（退出码 0）。相关 `py_compile` / `git diff --check` 通过。
- `未验证` 没有访问真实 Provider/Google、真实用户 profile/凭据或项目内容。自动化与 TTY synthetic 验证不代表服务兼容、模型质量、费用或延迟验收。
- `风险` 当前无 v10→v9 自动反向迁移，旧版程序不能读取 v10 profile。继续修改前不要把旧代码直接搭配 v10 profile 使用。没有连接真实 Google/provider、读取用户 profile/Key 或书籍/TM 内容；Gemini D1/Embedding G3 的获批 development/held-out、用途授权、预算和预设门槛仍未满足。
- 下一步：盘点 Metadata translation 与 knowledge review 的真实调用点、数据类别及保存边界，再制定 R7 后续 role 的 schema 与兼容方案；复杂模型路由进入 R8，D1/Embedding 生产边界不因本增量改变。

## 2026-11-26 最新续接点：Gemini RAG 异步模型调用

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，工作区原有大量 tracked/untracked 修改均保留。本增量修改 `rag_engine.py`、`tests/test_rag_engine_unit.py` 与开发/状态/路线图/统一 CLI 计划/交接文档；未暂存、提交、重置或清理，受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` RAG 异步 TM 检索将 Embedding 查询、cosine 匹配与 Gemini Decision 重排整体放入线程池，防止同步 SDK 请求阻塞 pipeline 事件循环。保持 reviewed-TM 才调用 D1、最多 8 个候选、原有 Noul 门槛/授权/request-intent/观测和失败回退；取消时等待已启动线程结束后传播。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_rag_engine_unit tests.test_pipeline_contracts -q`：206 项通过。新增测试分别让合成 Embedding 与 Decision 调用阻塞，检查事件循环仍可运行；并检查取消后协程等到 Decision 线程完成。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1386 项运行、9 项 Windows 能力跳过、0 失败（145.033 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（217.790 秒，退出码 0）；预期负向用例打印的内容过滤/段落校验栈不是 runner 失败。`py_compile` 与 `git diff --check` 通过。
- `已验证` Windows venv 为 Python 3.14.7、`google-genai` 3.6.1、`prompt-toolkit` 3.0.53；`pip check` 无依赖冲突。
- `未验证` 没有真实 Google 请求或模型文本。合成并发测试不证明真实延迟/吞吐或质量提升；D1 `0.8/0.15` 未校准，Choice/Score 仍仅限试验，Embedding candidate 未切换。
- 下一步：继续 G3 准备。G3 仍需数据所有者提供仓库外获准的 development/held-out 样本、独立人工标签、Google 接收用途/类别授权、费用上限和预先量化门槛。在此之前不发送项目文本、不扩大 D1 生产用途、不改阈值、不切换 Embedding snapshot。

## 2026-11-26 最新续接点：Gemini Decision / Embedding Windows 复验

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区原有 tracked/untracked 修改均保留；本增量只更新开发记录、项目现状和本 handoff，没有改运行时代码、暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已验证` Gemini Decision、Embedding 2、RAG、pipeline、API protocol/pool/runtime、TM trial/evaluator/labeling 等 15 个定向 unittest 模块共 506 项通过；整仓 `scripts\run_unit_tests.py` 为 1383 项运行、9 项 Windows 能力跳过、0 失败；`tests\run_tests.py` 的 7 项 loopback mock E2E 通过。Windows keyboard TTY synthetic `--decision-binding` 与 `--embedding-binding` 均保存/回读成功。D1 profile v8、Embedding profile v9/768 维、数据类别授权、来源声明均符合预期，普通生成 route 未变，Google endpoint 请求为 0。`py_compile` 与 `git diff --check` 通过。
- `未验证` 本轮没有运行整仓单测或 mock E2E，也没有真实 Google endpoint、账户/profile/凭据、项目文本、费用/延迟或质量验收；Embedding index 未重建/切换，D1 `0.8/0.15` 未经 gold set 校准。
- 当前路线：Gemini Decision 1 仍只对最多 8 条已审核 TM 候选进行保守 Noul relevance/fidelity 重排；Choice/Score 只用于受控评测。Embedding 2 继续用于 RAG/TM/章节对齐，candidate 与旧向量身份隔离。下一步 G3 依赖仓库外获准 development/held-out 样本、独立人工标签、Google 接收用途/类别授权、费用上限与预先量化门槛；满足前不扩展 D1 生产用途、不改变阈值、不切换 snapshot。

## 2026-11-26 增量续接：Gemini Decision 双审核者标签一致性

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；工作区已有大量修改且均保留。本增量增加 sidecar 结构校验/一致性聚合器、独立本地脚本和统一 CLI `/tm-decision-agreement`，修改相关单测与评测/CLI/模型方案/开发/交接文档；没有暂存、提交、重置或清理。受保护 freshness JSON 未读取或修改。
- `已实现` 只从两份仓库外 human-score sidecar 读取匿名标签，不加载含 query/原文/译文的 trial 文件、profile 或凭据。要求 dataset/index/split/protocol/rubric/worksheet digest 和 query/candidate 覆盖相同，reviewer 声明不同。报告仅聚合 relevant/faithfulness/usable 的一致率与 Cohen κ、0–4 评分的近邻一致率与二次加权 κ；κ 无定义时为 `null`。不裁决分歧、不合并标签，reviewer 声明不认证身份或独立审核。
- `已验证` Decision evaluator/labeling/trial/agreement/translator CLI 定向回归 185 项通过、1 项能力跳过；Gemini Decision/Embedding/RAG/pipeline/API/CLI 跨模块定向回归 626 项通过、1 项能力跳过（该批次未包含随后增加的 CLI subprocess 用例）。最终完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1383 项运行、9 项 Windows 能力跳过、0 失败（144.188 秒）。Python `py_compile`、CLI `--help`、六份活动 Markdown 本地链接检查与 `git diff --check` 通过。
- `未验证` 没有对新增一致性菜单进行人工 TTY 实跑、没有真实双审核者标签、没有调用 Google endpoint 或读取项目内容；合成一致性不能证明真实审核独立性/标签质量或 D1/Embedding 收益。全量 mock E2E 本轮未重跑。
- 下一步：G3 仍需数据所有者提供仓库外获准 development/held-out 样本，安排真正独立的人工标注与分歧仲裁，并确认 Google 接收用途、类别授权、预算及预先量化门槛。之后先冻结 development，再一次性运行 held-out；门槛未满足前不改变 D1 `0.8/0.15`、不将 Choice/Score 用于生产、不切换 Embedding snapshot。操作契约见[Decision 评测](../decision-ranking-evaluation.md#双审核者一致性)。

## 2026-11-26 增量续接：Gemini 评测延迟分布

- 基线仍为 Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`、分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；保留工作区已有修改。本增量调整 D1/Embedding 离线 evaluator、相应测试及四份评测/开发/交接文档；没有暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` 两类报告增加 p50/p95：D1 请求延迟，以及 Embedding baseline、candidate 和 paired candidate-minus-baseline 延迟；分位数为非空样本的 `(n - 1) * fraction` 线性插值。零观测时数值为 `null`、计数为 0。没有添加决策门槛、改生产路由或触碰索引/profile。
- `已实现` 只升级输出报告 schema：D1 基础 v3、含人工 Score sidecar v4、Embedding v2；输入契约仍为 D1 gold v5 与 Embedding gold v1。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_evaluation tests.test_tm_embedding_evaluation -v`：39 项通过；`py_compile` 和 `git diff --check` 通过。仅合成输入和离线代码，无 Google 外部请求。
- `未验证` 没有项目人工金标、真实 endpoint/账户/费用或模型质量证据；均值/分位数测试不能替代项目延迟验收。D1 `0.8/0.15` 未校准，Choice/Score 不进生产，Embedding candidate 仍不切换。
- 下一步：G3 仍待数据所有者在仓库外提供获准 development/held-out 样本和独立标签，并确认接收用途、类别授权、预算与预先量化门槛；满足前保持现有 reviewed-TM 策略与 Embedding snapshot。命令及统计定义见[Decision 评测](../decision-ranking-evaluation.md)和[Embedding 评测](../embedding-ranking-evaluation.md)。

## 2026-11-26 增量续接：Gemini Embedding Batch SDK loopback

- 基线仍为 Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`、分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；工作区原有 tracked/untracked 修改保留。本增量仅扩展既有 untracked 测试文件 `tests/test_gemini_embedding_batch.py` 并同步本 handoff、`docs/development.md`、`docs/model-provider-configuration-plan.md`；未暂存、提交、重置或清理，受保护 freshness JSON 未读取或修改。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_embedding_batch -v`：10 项通过。新增测试用真实 `google-genai` 3.6.1 SDK 和 synthetic Key 向随机本机 loopback stub 提交异步 Embedding Batch，核对 endpoint、inlined text、768 维、pending job 解析，以及 state 不包含源文本或 Key。SDK 显示该 Batch API 为 experimental。
- `未验证` loopback 不调用 Google、不验证账户、paid tier、模型实际服务行为或费用，也不创建项目 TM candidate。Gemini Decision 1 的生产 Noul 排序、`0.8/0.15` 未经人工 gold set 校准，Choice/Score 不进入生产路径；真实质量与收益仍卡在 G3 获准的 development/held-out 样本、人工标签、Google 接收用途授权、预算及预设门槛。
- 下一步仍是数据/配置所有者提供上述外部验收前置条件；在此之前不发起真实 D1/Embedding 请求，不改变 D1 生产阈值，不切换 reviewed TM/Embedding snapshot。异步 Batch 续接安全边界详见下方“Gemini Decision / Embedding 实际边界与异步候选”及[模型配置方案](../model-provider-configuration-plan.md#2026-11-26-gemini-embedding-2-异步-batch-路线)。

## 2026-11-26 最新续接点：Google Decisions 能力与计价边界

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区已有大量未提交修改；本增量仅调整模型方案、开发记录、项目现状、路线图和本 handoff 五份文档，未触及运行时代码、暂存、提交、重置或清理；受保护的 freshness JSON 未读取或修改。
- `已核对` Google 官方 Decisions API 支持一次共享输入中最多 1,000 个 `noul`/`choice`/`score` 问题；共享 input 按请求计量一次，每题 instruction/criteria 仍增加输入 tokens。no-cost tier 可用；paid tier 公开价为 `$0.10`/百万输入 tokens、输出不计费，两档数据条款不同。公告所称 150–250 ms 端到端延迟不是本项目实测；使用前需复核官方当前条款。
- `已实现` 当前项目已有单请求多问题：正式 RAG 最多 8 条 reviewed TM 候选对应 16 个 Noul 判断；trial 增加 1 个 Choice 和 8 个 Score，总计最多 25 个问题。没有扩到供应商上限，也没有改变生产策略。
- `已验证` 本轮为官方资料和当前代码路径的只读复核后更新文档；5 份受影响文档的 503 个本地相对链接均通过路径检查，`git diff --check` 通过。未调用 Google endpoint、读取账户/账单/profile/凭据或项目文本；未运行代码测试，因为未改运行时代码。
- `未验证` D1 的项目质量、实际延迟/费用、账户费率和真实端点可用性均无证据；Noul `0.8/0.15` 未按项目人工标签校准，Choice/Score 仍只用于受控 trial。
- 下一步：继续 G3。数据所有者需在仓库外提供获准 development/held-out query/TM 与人工 relevance/fidelity/0–4 标签，确认 Google 接收项目/tier/用途、类别授权、费用上限和事先量化门槛；再按 development 冻结、held-out 一次确认。满足前不发送项目内容、不调整 D1 门槛、不切换 Embedding snapshot。官方参考：[API](https://ai.google.dev/api/decisions)、[公告](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)、[价格表](https://ai.google.dev/gemini-api/docs/pricing)。

## 2026-11-26 最新续接点：Gemini Decision / Embedding 实际边界与异步候选

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。当前保留大量既存 tracked/untracked 修改；本增量新增 `gemini_embedding_batch.py` 与其测试，扩展 `scripts/rebuild_tm_embeddings.py`、`tests/test_tm_review.py`，并更新模型方案、开发记录、项目现状和本 handoff。未暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` Gemini Decision 1 当前接在 reviewed-TM cosine top-k 后，最多 8 条候选通过一个共享输入请求分别作 Noul relevance/fidelity 判断；不确定/错误回退 cosine。Choice/Score 仅限隔离 trial；当前 `0.8/0.15` 未经项目人工 gold set 校准。它适合先做低风险候选排序，不得直接审批/发布或扩展到知识/译文审核。
- `已实现` Gemini Embedding 2 连接 RAG query、TM vectors 和章节对齐；维度身份隔离、create-only TM candidate、review receipt、paired-ranking collector/evaluator 已有本地实现。另新增异步 Batch candidate route：显式付费/来源授权、仓库外 content-free state、未知提交按唯一随机 display name 对账且不重发、完整输出和源 provenance 校验、create-only 候选恢复。异步路径不改变在线请求和 reviewed snapshot。
- `已核对` 当前 `.venv` 使用 `google-genai` 3.6.1，`batches.create_embeddings()` 标记 experimental；依赖下限仍是 `>=3.2,<4`，旧版本可能没有该可选方法。官方 Batch 定价截至 2026-11-26 为 Embedding 2 paid `$0.10`/百万 tokens，无免费层；真实账单、账户资格和服务端生命周期未验证。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_embedding_batch tests.test_tm_review -q`：21 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py` 当前发现 1367 项并以退出码 0 完成；`.venv\Scripts\python.exe tests\run_tests.py` 的 7 项 loopback E2E 退出码 0。测试没有提交 Google Batch 或读取真实 profile/Key/TM/书籍内容。详见[开发记录](../development.md#2026-11-26-gemini-embedding-2-异步-batch-实施)。
- `未验证` 未访问 Google endpoint，未对项目数据创建 candidate，未确认真实 paid tier/接收项目、API/SDK 兼容、费用/延迟或召回收益；D1 门槛 `0.8/0.15` 也没有项目 gold set 校准。SDK 文档仍标 experimental，官方 Batch 总览与 embedding 细节的范围描述有出入。
- 下一步：批次 live smoke 和 G3 都需配置/数据所有者先确认仓库外的获准样本、Google 接收项目/用途、数据类别授权、paid tier、费用上限及人工标签/held-out 门槛。在此之前不提交真实 job、不扩展 D1 生产用途、不切换 Embedding snapshot。续接命令与风险见[模型与 API 配置方案](../model-provider-configuration-plan.md#2026-11-26-gemini-embedding-2-异步-batch-路线)。

## 2026-11-26 最新续接点：API profile v9 诊断兼容

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区保留大量既存 tracked/untracked 修改；本增量仅调整 profile 版本常量、诊断回归与开发/路线图/handoff 记录，没有暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已修复` API 池 store 已支持 v9，但 `api_pool_diagnostics.py` 仍硬编码 v7，导致最新 D1/Embedding 2 profile 被 `/api-diagnose` 误报。store 现提供唯一 `CURRENT_PROFILE_VERSION` 与 `SUPPORTED_PROFILE_VERSIONS`，只读诊断复用该版本上限。
- `已修复` profile store 现在严格要求版本号为整数，拒绝 `1.0` 这样的非规范 JSON schema 类型。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_diagnostics tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool_runtime -q`：190 项通过。合成 v9 profile 同时含 Decision 与 768 维 Embedding 2 binding；直接诊断及统一 CLI line-mode 均通过，非整数版本在凭据访问前拒绝。相关 Python `py_compile`、`git diff --check` 通过。
- `已验证` 本轮以实际 Windows PTY 重跑 `--embedding-binding` 与 `--loopback-probe-google`：前者保存/回读 v9/768 维、普通生成 route 不变、无 endpoint 请求；后者只访问本机 stub，成功查询 `/v1beta/models` 并向 `/v1/interactions` 发送一次合成请求。无 PTY 的首次启动收到 EOF，不计通过。
- `未验证` 未读取/修改用户 profile 或 Key，未调用 Google endpoint；v9 本地诊断不证明真实 Google 服务、账户、质量、费用或延迟。D1/Embedding G3 仍需获批的 development/held-out 样本、独立人工标签、接收端/用途授权、预算及预设门槛。
- 下一步：继续按路线图处理可在本机验证的 API 配置/统一 CLI 缺口；G3 前置条件满足前不发送项目内容、不扩展 D1 生产用途或切换 Embedding snapshot。当前工作区仍有既存大量改动，继续前先复查 `git status --short --branch`，不得假定清洁或覆盖其他修改。

## 2026-11-26 最新续接点：Gemini Decision 1 与 Embedding 2

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区有既存的大量 tracked/untracked 修改；本检查点只记录验证结果和下一步，不暂存、提交、重置或清理。受保护 freshness JSON 未读取或修改。
- `已验证` Decision/Embedding/RAG/pipeline/评测/API pool 定向单测 480 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1355 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项 loopback mock E2E 通过（212.981 秒）。请求仅使用本机 loopback fixture；E2E 中负向 fixture 的安全过滤/段落校验错误属于预期日志。本轮未改运行时代码。
- `已验证` Embedding 候选重建/审核、paired ranking collector 与 evaluator 定向 `.venv\Scripts\python.exe -m unittest tests.test_tm_review tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation -q`：39 项通过。模型方案 R4 已更正为显式本地工具/合成契约已实现，真实项目金标与 Provider 质量验收仍未完成。
- 当前边界：Decision 1 仅对显式配置的 reviewed-TM 候选执行 Noul relevance/fidelity 重排；`0.8/0.15` 未按项目 gold set 校准。Choice/Score 只在受控 trial；Embedding 2 维度/identity 隔离已实现，但真实 candidate 召回未测，现有 TM snapshot 未切换。不得把本地契约或 mock 结果宣称为质量提升。
- 下一步 G3：等待数据所有者提供仓库外获准的 development/held-out query/TM 与独立人工标签，确认 Google 接收项目、用途和类别授权、预算上限及预设量化门槛；先在 development 冻结策略，再做 held-out 确认评估。此条件满足前不发送项目样本、不启用 Choice/Score 生产行为、不把 D1 用作知识或译文批准器，也不切换 Embedding snapshot。

## 2026-11-26 最新续接点：Gemini/API 当前树集成复核

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区保留既有的多文件修改；本增量增加 Google API 版本提示、D1 binding 生产效果提示及回归并更新跟踪文档，未改实际请求路由、profile schema、授权规则或生产排序策略；未暂存、提交、重置或清理。受保护的未跟踪文件 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已复核` 当前文本生成协议为 Chat Completions、Responses、Anthropic Messages、Google Gemini Interactions。Gemini Decision 1 保持独立 Decisions binding，仅做最多 8 条 reviewed TM 候选的 Noul relevance/fidelity 保守重排；Choice/Score 仅限受控评测。Gemini Embedding 2 保持接入 RAG query、TM document vectors 和章节对齐，维度选择不会自动重建或切换 TM snapshot。本轮没有运行时代码或策略变化。
- `已验证` 此前专项 API/Decision/Embedding/RAG/CLI 单测 469 项通过、1 项 Windows 能力跳过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1352 项运行、9 项能力跳过、0 失败（143.491 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项 loopback mock E2E 通过（216.730 秒，退出码 0）。Google 路由提示增量后协议/API/Windows TUI 定向 135 项通过；再之后 D1 setup disclosure 增量的 `tests.test_api_pool` 115 项通过。受影响 Python `py_compile` 与 `git diff --check` 均通过。Windows `--protocol-edit google-interactions` 和 `--decision-binding` TTY smoke 显示新提示并保持 API/profile 边界；`--loopback-probe-google` TTY smoke 完整通过，一次 GET `/v1beta/models` 与一次 POST `/v1/interactions` 均仅到本机 stub。无 PTY 和一次提前退出的尝试未计作通过。网络请求仅到本机 mock。
- `已实现` 最新 Google SDK 默认 stable `v1`，D1/Embedding client 显式 `v1beta`；API 向导现在展示 Interactions generation 与 Models catalog 的实际 endpoint，并提示默认 `v1` 生成可能遇到 beta-only 模型/能力且不会自动切换；需要 beta 时 Base URL 可显式设 `/v1beta`。
- `未验证` 未调用真实 Google endpoint、读取 profile/Key/TM/作品内容或切换 embedding index；本地测试不证明真实模型服务、质量、费用或延迟。G3 仍需要数据所有者批准的仓库外 development/held-out 样本与标签、Google 接收项目和用途授权、费用上限及预先量化门槛。
- 下一步：继续处理可在本地完成的 Windows API/CLI 集成缺口；只有 G3 前置材料就绪后，才发送获准样本做 development、冻结配置后做一次 held-out，并基于结果评估 Choice 弃权、Score 校准与 Embedding candidate。不要据 mock 结果改变生产策略或切换 TM snapshot。

## 2026-11-26 最新续接点：Gemini Decision TTY send、freeze 与 sent_unknown 恢复

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区有多项既存 tracked/untracked 修改；本增量改动 trial 授权解析、对应回归和 TTY smoke harness，并更新本开发记录、项目状态、路线图及本 handoff。未暂存、提交、重置或清理；受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已修复` `tm_decision_trial.py` 原先把 profile grants JSON list 直接交给要求 set-like 值的 provider policy 校验，首次实际 send 在网络请求前抛出 `TypeError`。改为调用 `parse_provider_data_policy`，并新增 adapter 收到规范化 `frozenset` 的回归测试。
- `已验证` Windows keyboard TTY 先从统一菜单 `/api` 配置并保存 D1 binding，再从外层菜单运行 `/tm-decision-trial`；另完成本地 loopback send + freeze，以及在 stub 已返回 HTTP 200 后模拟进程退出码 86、回到统一菜单处理 `sent_unknown` 并选择 `record_as_error`。冻结产生一个 marker；未知请求只有一次 stub 请求，最终 status 为 `request_error`、没有残留 intent 或自动重发。synthetic 输入、profile、输出和隔离 `LOCALAPPDATA` 均位于 runner 临时目录；唯一 synthetic Credential Manager refs 在 runner 退出时清理。外部 Provider 请求为 0。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_trial -q`：20 项通过；修复后完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1352 项运行、9 项能力跳过、0 失败（141.272 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（214.672 秒）。配置后发送 smoke 的 `--help`、`py_compile`、定向测试及 `git diff --check` 通过；send/freeze/recovery/configure-and-send TTY 场景均分别 PASS。
- `未验证` 未调用 Google endpoint、未读取真实用户 profile/凭据/TM/书籍内容。 synthetic Decisions response 不能证明真实模型服务、质量、账单、延迟或 G3 门槛。
- 下一步：仅在数据所有者提供仓库外获准的 development/held-out 样本及人工标签、确认 Google 接收项目/用途与文本类别授权、费用上限和预先量化门槛后，dry-run 并执行受控 G3；冻结 development 后再进行一次 held-out。此前保持当前 reviewed-TM Noul/cosine fallback、Choice/Score 仅限受控采集，Embedding identity 不切换。

## 2026-11-26 当前续接点：API 四协议复核

- 基线：Windows checkout，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区保留既有多文件 tracked/untracked 修改；本增量只更新开发记录、项目现状与 handoff，没有改运行时代码、暂存、提交、重置或清理。受保护的 freshness JSON 未读取或修改。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_pipeline_contracts -q`：203 项通过。当前四协议路径具有本地 request/response、探测和 pipeline route 覆盖；Anthropic 版本 `2026-10-21` 的 adapter 会忽略通用 `temperature`/`top_p`，避免把流水线采样配置传入该 Messages payload。
- `未验证` 未调用真实 provider/代理端点，也未读取 API profile、凭据或项目文本。该验证不证明真实服务协议兼容、模型权限或翻译质量。
- 下一步：Gemini D1/Embedding 2 的 G3 仍需获批 development/held_out 样本、人工标签、Google 接收方/项目层级、数据授权、费用上限及预先门槛；满足前不发送项目内容、不切换 TM snapshot。Windows 本地四协议与 TTY 路径已有合成验证，跨平台与真实服务验收仍须按路线图单独执行。

## 2026-11-26 当前续接点：Gemini Decision 与 Embedding 2 契约复核

- 基线仍为 Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区有大量既存 tracked/untracked 修改；本增量仅更新开发记录、路线图与本交接点，没有暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` Decision 1 仍只对 reviewed TM 使用保守 Noul relevance/fidelity top-1 重排；Choice/Score 只在受控 trial 采集。上轮已统一 SDK adapter、trial observation/checkpoint 与 evaluator 的 Noul 概率范围 0.01–0.99；生产门槛和 rerank 行为未变。
- `已验证` 2026-11-26 对照 Google Embeddings 指南后确认 Embedding 2 query/document 前缀与代码相符；本地 identity 的 `task_type` 不作为 API 字段。`.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_align_chapters_unit tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation -q`：114 项通过，含 SDK loopback、RAG、章节对齐与候选评测。
- `未验证` 本轮未访问真实 Google endpoint、用户 profile/凭据或项目内容；D1/Embedding 质量、费用、延迟和账户可用性无真实测量，TM snapshot 未重建/切换。
- 下一步：G3 仍依赖数据所有者提供仓库外获准的 development/held_out 样本及独立人工标签，并确认 Google 接收端/项目层级、用途与数据类别授权、费用上限及数值验收门槛。满足后先 dry-run，development 冻结后再进行一次 held-out；此前不发送项目内容、不扩展 Choice/Score 生产用途、不切换 Embedding identity。

## 2026-11-26 当前续接点：Windows API 四协议与 Interactions v1 复验

- 基线仍为 Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区有大量既存 tracked/untracked 修改；本次只增加验证记录，没有改 API 运行时代码、暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已验证` Windows 实际键盘 TTY 下，四个成功场景 `--loopback-probe`、`--loopback-probe-responses`、`--loopback-probe-anthropic`、`--loopback-probe-google` 均完成模型目录请求、方向键选模、profile 保存和一次 loopback 合成生成。Chat/Responses 路径为 `/v1/models` 后分别 `/v1/chat/completions`、`/v1/responses`；Anthropic 为 `/v1/models` 与 `/v1/messages`；Google 为 `/v1beta/models` 与 `/v1/interactions`。
- `已验证` `--loopback-catalog-empty-google` 在空目录时仅查询一次 `/v1beta/models`，手动输入并保存 synthetic model，不发送生成请求；`--loopback-generation-429-google` 仅发送一次 `/v1/interactions`，界面显示 `rate_limited`，不重试且 profile 字节未变化。六个 harness 均使用临时 profile、进程内 synthetic vault 和 `127.0.0.1` fixture，没有读取用户配置/凭据或访问外网。
- `已核对` Google 当前官方 v1 reference 明列 `POST /v1/interactions`；API versions 文档支持 Interactions v1 与 v1beta，Models API 列表仍为 `/v1beta/models`。本项目默认稳定 v1、显式 beta 保持 beta 的实现正确，未因 v1beta 教程示例误改路由。[开发记录](../development.md#2026-11-26-windows-api-四协议-与-google-interactions-版本复验)。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool tests.test_windows_api_pool_tui_smoke -q`：157 项通过；相关 `py_compile`、`git diff --check` 通过。harness 在 Codex 中须用交互 TTY；无 TTY 会在第一项确认提示收到 EOF，未发生 endpoint 请求。
- 下一步：Windows 本地 API W0–W4 已有当前工作树实测，后续需在真实配置所有者授权后验收具体 endpoint；未满足 G3 样本/授权/预算门槛前，不发送项目文本。Ubuntu TTY、Secret Service、真实服务兼容、作品质量与部署仍未验证。

## 2026-11-26 最新续接点：Gemini Decision trial 统一 TUI

- `已实现` `/tm-decision-trial` 已注册到统一菜单，可 dry-run、显式发送、冻结 development 和处理 `sent_unknown`；输入/已有结果目录要求仓库外绝对路径，发送前先显示数据和授权摘要，再由子进程执行原有精确 `SEND` 确认。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_tm_decision_trial -q`：138 项运行、1 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe -m py_compile translator_cli.py tests\test_translator_cli.py scripts\run_tm_decision_trial.py tests\run_windows_tm_decision_trial_tui_smoke.py` 与 `git diff --check` 通过。Windows 键盘 TTY smoke 通过统一菜单运行本地 synthetic dry-run，未创建 profile/结果、未请求 Provider。随后当前工作树整仓 `scripts\run_unit_tests.py` 为 1344 项运行、9 项跳过、0 失败（144.463 秒），`tests\run_tests.py` 的 7 项 loopback mock E2E 通过（213.619 秒）。
- `已验证` Windows `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe-google` 通过：统一 `/api` 管理 TTY 只查询一次本机 `/v1beta/models`，以方向键选择并保存 synthetic model，再向 loopback `/v1/interactions` 发一次固定合成请求；profile/key 均为 harness 隔离数据。
- `已验证` Windows `--loopback-generation-429-google` TTY smoke 通过：只发送一次 `/v1/interactions`、429 显示为 `rate_limited`、不重试，且 profile 字节未变。
- `未验证` send/freeze/resolve TTY 分支和真实 Google endpoint 未执行，也未读取用户 profile/凭据或项目内容。G3 质量/费用验收仍需获批样本与标签、endpoint/project tier、数据用途授权、预算及预先门槛。
- 下一步：优先在数据所有者提供 G3 输入后，经此统一入口跑 development、冻结策略再做一次 held-out；未获批准前保持当前 Noul 与 Embedding identity，不发送项目内容。

## 2026-11-26 最新续接点：Gemini Decision 试验参数 fail-closed

- `已修复` `scripts/run_tm_decision_trial.py` 现于读取输入前拒绝 `--resolution` 与 `--resolve-unknown` 不成对的组合，避免 `--send --resolution ...` 被静默当作正常发送流程。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_trial -q`：18 项通过；新增测试确认非法参数组合在文件访问前失败。`py_compile`、脚本 `--help` 与 `git diff --check` 通过。
- `未验证` 本增量未运行整仓/E2E/键盘 TTY 或真实 Google 请求；真实质量/费用 G3 仍未完成，所需授权样本、endpoint/project tier、预算与预设门槛见[Decision 评测契约](../decision-ranking-evaluation.md)。
- 下一步：继续按 G3 受控评测路线推进；在数据所有者提供输入前，不发送项目 TM/译文，也不启用 Choice/Score 生产行为或切换 Embedding snapshot。

## 2026-11-26 最新续接点：Windows API TUI smoke 参数保护

- 基线仍为 Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区有大量既存 tracked/untracked 修改，均保留；没有暂存、提交、重置或清理，受保护的 freshness JSON 未读取或改动。
- `已修复` `tests/run_windows_api_pool_tui_smoke.py` 先解析参数再配置隔离 vault，`--help` 与非法/冲突参数不再启动 API wizard；协议编辑保持默认 Responses 并限定支持值。
- `已验证` 聚焦 runner 参数、API pool 和 protocol 测试 133 项通过；当前完整工作树整仓 1338 项运行、9 项 Windows 能力跳过，loopback E2E 7 项通过（213.441 秒）；`py_compile`、`pip check`、`git diff --check` 通过。所有 SDK/E2E 流量限于本机 loopback fixture。
- `未验证` 没有真实 Google 请求、profile/凭据/项目样本读取；不代表 Decision/Embedding 质量或生产收益验收。Gemini 扩展 G3 前置和回滚策略仍见下方对应路线记录。
- 下一步：在配置所有者提供获准 development/held_out 样本、Google 接收项目/用途授权、预算上限和预先量化门槛前，保持 D1 现有 Noul reviewed-TM 路径及现有 Embedding identity；不发送项目内容、不启用新的 Choice/Score 生产行为、不切换向量索引。

## 2026-11-26 最新续接点：Gemini Decision 使用扩展路线

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区已有多文件修改；本续接只新增 Gemini 扩展方案、开发记录、路线图和 handoff 内容，没有改运行时代码、暂存、提交、重置或清理；受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或改动。
- `已实现` 本地实现已覆盖 D1 reviewed-TM 保守重排、Noul/Choice/Score 单请求受控采集、人工盲标和离线 evaluator；Embedding 2 已覆盖 RAG query、TM 向量写入、章节对齐、批处理和 3072/default/1536/768 维配置。D1 只影响已审核 TM 的 few-shot 排序，不翻译、不审批、不发布；无效/不确定结果回到 cosine。
- `已验证` 本轮 Gemini/RAG/API 定向 unittest 模块通过；Windows 键盘 TTY `--decision-binding` 与 `--embedding-binding` 均通过保存/回读；分别无 endpoint 请求。完整运行命令和“不重跑整仓”的边界见[开发记录](../development.md#2026-11-26-gemini-decision-能力扩展路线与-windows-配置复验)。本轮未运行整仓单测或通用 E2E。
- `计划` 首选扩展是通过人工 held-out 验证 Choice `none_usable` 是否可抑制低质量 TM 上下文，以及 Score 是否比当前 Noul 更好地对应 0–4 人工复用分。之后才考虑 D1 风险信号升级到现有译文终审；知识 triage 需新增 `book_knowledge` grant；媒体能力需增加来源资产契约。详细阶段、验收、风险与回滚见[模型与 API 配置方案](../model-provider-configuration-plan.md#gemini-decision-1-集成顺序)。
- `未验证` 未请求 Google endpoint，未读取当前用户 profile/Key/TM/书籍内容；没有经人工审核的项目 gold set，无法主张 D1 质量、Embedding 召回、费用或延迟收益。Embedding candidate 未生成/切换，生产仍保持当前策略。
- 下一步 G3 前置：数据所有者提供仓库外且获准的 development/held_out query/TM 样本与人工标签，确认 endpoint/AI Studio 项目层级、用途与数据类别授权、预算上限及 held-out 数值门槛。满足后先 dry-run；development 完成后冻结候选/prompt/阈值，再做一次 held-out 确认。未满足前不调用 Google、不改生产排序、不切换旧 TM。

## 2026-11-26 最新续接点：Gemini Embedding 2 输出维度 profile v9

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区有多个 tracked/untracked 修改，均保留；本增量未暂存、提交、重置或清理，也未读取受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json`。
- `已实现` `api_pool_store.py` schema v9 仅为 Gemini Embedding 2 显式输出维度扩展 profile；范围为 API default (`null`)、768、1536、3072。旧 v1–v8 profile 不改写；Decision-only 继续使用 v8。`scripts/configure_api_pool.py` 在读入新 Key 前确认维度身份影响，且声明不会重建或切换 TM。`embedding_provider.py` 只在明确维度时传 `EmbedContentConfig`，校验响应维度，并以实际维度形成向量身份。
- `已验证` Windows `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --embedding-binding` 真实键盘 TTY 选择 768，保存/回读 profile v9；普通 API route 和 `source_text` grant 保持预期，凭据为 runner 内存 vault，endpoint 请求 0。`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --decision-binding` 重新验证 Decision-only profile v8、双文本 grant 与普通生成 route，endpoint 请求 0。六个相关 unittest 模块 179 项通过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1328 项运行、9 项 Windows 能力跳过、0 失败（310.807 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项 loopback mock E2E 通过（482.280 秒，退出码 0）。E2E 中 content-filter/段落错配 traceback 是负向 fixture 的预期输出。受影响 Python 文件 `py_compile`、`pip check` 和 `git diff --check` 通过。
- `未验证` 未请求 Google endpoint，未读取真实 Credential Manager/profile/TM/书籍数据，未重建或切换 TM candidate；768/1536 对项目质量、召回、存储、延迟和费用的影响未知。现有 Gemini Decision 1 生产行为不变：最多 8 条 reviewed TM 候选单请求 `noul` relevance/fidelity，只有满足门槛时调整 top-1，否则保留 cosine；Choice/Score 仍只用于受控评测，不审批、不发布。
- 后续：在获准的仓库外样本和人工 development/held-out 标签就绪后，再为目标维度创建独立 candidate、采集两索引同批 query 排名、比较并人工审核；只有显式决策后才能切换，旧 reviewed snapshot 保留作回滚。D1 真实 endpoint 与质量/成本/延迟验收同样未完成，真实发送前仍需数据接收端、授权及预算确认。无服务需保留运行。

## 2026-11-26 最新续接点：Gemini Embedding API version correction

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区已有多文件修改；本续接只增量修改 Embedding client、相关 timeout/path 测试及状态文档。没有暂存、提交、重置或清理；受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已修复` 本机 `google-genai` loopback 原先实际请求 `/v1/models/gemini-embedding-2:batchEmbedContents`，而 Google `batchEmbedContents` 方法参考路径为 `/v1beta/{model}:batchEmbedContents`。`embedding_provider.py` 现在明确指定 `api_version="v1beta"`；Decision client 本来已明确指定同版本。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit -q`：19 项通过；加入章节对齐/RAG timeout 两项后共 21 项通过。整仓初次复验发现两条旧 timeout 断言未包括 API version，已更新夹具并重跑：`.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1321 项运行、9 项 Windows 能力跳过、0 失败（266.681 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项 loopback mock E2E 通过（422.258 秒，退出码 0）。E2E 的内容过滤与段落错配错误来自预期负向 fixture，流量只访问本机 mock。受影响 Python 文件 `py_compile`、本地开发记录链接/锚点与 `git diff --check` 通过。
- `未验证` 未调用真实 Google endpoint、未读取用户 profile/Key/TM/书籍数据；此处只证明本机 SDK loopback 与公开方法路由一致，不证明 Google 账户/模型权限、数据层级、质量、价格或延迟。Embedding 2 的人工 gold set、候选向量重建与切换仍待获批样本与 held-out 验收；Decision 1 仍仅以保守 Noul 路径影响 reviewed TM top-1，Choice/Score 为受控实验。
- 主要改动：`embedding_provider.py`、`tests/test_embedding_provider_unit.py`、`tests/test_align_chapters_unit.py`、`tests/test_rag_engine_unit.py`、`docs/development.md`、`docs/project-status.md`、`docs/roadmap.md` 与本交接点。
- 下一步：Embedding 客户端 API 路径修正已完成本地验证；继续本地测试及离线评估设施。后续若要对真实 Google endpoint 或 TM 发出内容，先由数据所有者确认独立 Google binding、`source_text`/`translation_text` grants、endpoint、费用上限和 development/held-out 标注。未获批前不读取用户 profile/Key/TM/书籍或发出真实模型请求。

## 2026-11-26 最新续接点：Gemini Decision 正式运行观测

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区原有多文件 tracked/untracked 修改；本续接只在相关文件上增量修改，未暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` formal reviewed run 在 `pipeline.py` 向 RAG 注入受限的 D1 observation callback；StageReports 只接收状态、单次请求数、SDK 时延、SDK 输入 token 数及固定模型/策略身份，不持久化 query、候选文本/分数/顺序、Choice/Score 或异常正文。非正式兼容路径不启用该持久化。
- `已实现` callback 检查状态和数值边界，忽略非法/溢出时延与损坏轨迹，并捕获其内部异常，避免诊断写入影响 Decision 结果。指标仍在章节报告阶段写入，没有 request-intent/exactly-once；请求结束到报告落盘之间进程中断会丢失观测，输入 token 数也不是账单金额。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_gemini_decision_observation tests.test_api_pool_runtime -q`：213 项通过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1321 项运行、9 项 Windows 能力跳过、0 失败（132.798 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（213.011 秒）。构造测试确认 formal-only callback wiring。受影响 Python 文件 `py_compile`、`git diff --check` 通过。E2E 中 content-filter/段落错配来自预期负向 fixture；未调用 Provider 或读取用户 profile/Key。
- 主要增量：`pipeline.py`、`tests/test_pipeline_contracts.py`、`docs/development.md`、`docs/project-status.md`、`docs/roadmap.md`、`docs/architecture.md`、`docs/model-provider-configuration-plan.md`、`docs/end-to-end-workflow-target.md` 与本交接文档。
- 下一步：先完成本增量的 focused/full unit tests、仓库 `tests\run_tests.py` mock E2E、`py_compile`、本地 Markdown 链接检查和 `git diff --check`，再把实际结果写入开发记录/本节。长期阻塞仍是获批的 development/held-out 人工标签、Google 真实 endpoint 和数据授权/预算；未具备前不发送真实书籍/TM 内容。CLI/API 其他阶段按现有路线图继续。

## 2026-11-26 最新续接点：Gemini API Windows TTY 增量复验

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区存在多文件 tracked/untracked 修改，均保留；本续接未暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --decision-binding`：Windows 键盘 TTY 保存并回读 Gemini Decision 1 profile v8 binding、来源、`source_text`/`translation_text` grants 与数据层级；普通生成 route 保持不变，没有 endpoint 请求。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe-google`：统一 API TUI 从本机 loopback 获取 `/v1beta/models` 目录并向 `/v1/interactions` 发出一次合成生成，模型选择与响应通过。仅 loopback，无真实 Google 请求。
- `已验证` 前一续接的整仓单测为 1318 项运行、9 项 Windows 能力跳过、0 失败；三模块 D1/RAG/pipeline 定向测试 209 项通过。该整仓结果覆盖本地测试增量，但本次只新增文档记录，未重跑整仓或 E2E。
- `未验证` 真实 Decision/Embedding endpoint、Google 项目数据层级、账户权限、人工 gold set、质量/延迟/费用、真实向量重建/切换均未验收。不得把 loopback TTY 或 stubbed rerank 合约测试表述为模型效果证明。
- 下一步：继续现有 API/CLI 与端到端工作流阶段；G3 真实模型质量验收前，需数据所有者批准仓库外 development/held-out 样本、Google 接收端、数据类别授权、费用上限和预设门槛。当前不得读取用户 profile/Key 或项目书籍/TM 数据。
- 主要记录文件：`docs/development.md`、`docs/project-status.md`、`docs/roadmap.md`、`docs/model-provider-configuration-plan.md`。复验命令如上；工作树仍是未提交状态。

## 2026-11-26 最新续接点：Gemini Decision 输入拦截观测

- 基线仍为 Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区已有多个 API/CLI/Gemini 修改，均保留；没有暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或改动。
- `已实现` `gemini_decision.py` 对 SDK response 中非 unspecified `prompt_feedback.block_reason` 记录固定 `prompt_blocked` 状态；原始 block reason/message 不进入 observation。Decision、Choice 与 Score 都无有效结果，沿用 cosine fallback；已发送请求计数为 1，不重试、不改写、不换 provider。`tm_decision_trial.py` 和 `tm_decision_evaluation.py` 接受该状态并聚合 fallback。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision_observation tests.test_tm_decision_trial tests.test_tm_decision_evaluation -q`：48 项通过，覆盖 SDK 对象及字典 response。本轮受影响文件 `py_compile` 通过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1317 项运行、9 项 Windows 能力跳过、0 失败（146.592 秒）；仓库 runner `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（218.070 秒，退出码 0）。负向内容过滤、段落错配与异常 fixture 日志为预期输出；E2E HTTP 流量仅到本机 mock。
- `已验证` 新增 RAG-to-prompt 跨模块测试，stub Decision 次序、运行实际 RAG 与 pipeline 上下文构造，确认被重排的 reviewed TM 顺序进入提示词；pipeline/RAG/Decision 三模块共 209 项通过。本轮整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1318 项运行、9 项 Windows 能力跳过、0 失败（135.531 秒）。最近一次仓库 runner `.venv\Scripts\python.exe tests\run_tests.py` 为 7 项 loopback mock E2E 通过（218.070 秒，退出码 0）；本轮未重跑 E2E，且仅改测试/文档、未改运行时代码。
- `已验证` Windows 键盘 TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --embedding-binding` 保存并回读 Gemini Embedding 2 profile v8 binding，普通生成 route 未变、无 endpoint 请求。`.venv\Scripts\python.exe tests\run_windows_tm_decision_label_tui_smoke.py` 经统一 CLI 盲标 synthetic worksheet，生成 trial v2 与 0–4 sidecar，receipt/identity 校验及 dry-run 通过，Provider 请求为 0。
- `未验证` 该路径只用合成 response 测试，未发送 Google 请求，也未加载用户 profile/Key 或项目 TM。真实 Decision endpoint 是否以该字段返回拦截状态仍待验证；这不构成质量、成本或服务可用性验收。
- 下一步：本地验证已完成。完整任务仍有人工 gold set/Google endpoint 质量验收及更广 API/CLI/翻译工作流阶段待办；真实发送前需数据所有者确认匿名样本、接收 endpoint、授权、预算和 held-out 标准。
- 主要增量文件：`gemini_decision.py`、`tm_decision_trial.py`、`tm_decision_evaluation.py`、`tests/test_gemini_decision_observation.py`、`tests/test_tm_decision_trial.py`、`docs/decision-ranking-evaluation.md`、`docs/development.md`、`docs/project-status.md`、本 handoff。

## 2026-11-25 最新续接点：Decision 0–4 人工评分校准

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区包含多个已有 Gemini/API/TUI 变更；本阶段只修改相关 D1 源码/测试/文档，没有暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` 新增共享 rubric `tm_reusability_rubric.py`；`tm_decision_labeling.py` 与 `scripts/label_tm_decision.py` 让盲标同时产出既有 trial v2 和独立 0–4 human-score sidecar。默认 sidecar 为 `<trial stem>.human-scores.json`，可指定 `--human-score-output`，都须仓库外且 create-only。
- `已实现` `tm_decision_evaluation.py` 与 `scripts/evaluate_tm_decision.py --human-score-labels <path>` 支持同 split 的有序人工评分。严格验证 sidecar 到 gold 的 experiment/split/candidate/二元标签一致性，带 sidecar 报告 v3，输出人工 reusability NDCG、Decision Score 等级与概率校准；不带 sidecar 仍报告 v2。它不修改 D1 生产 Noul 重排或 Choice/Score 开关。
- `已实现` 统一 CLI `/tm-decision-evaluate` 可选接收仓库外评分 sidecar 并传入固定 evaluator argv；`/tm-decision-label` 显示并预检 trial/sidecar 两个 create-only 输出。Embedding evaluator 不接受 D1 sidecar。
- `已验证` 当前 `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_labeling tests.test_tm_decision_evaluation tests.test_translator_cli -q`：145 项运行、1 项 Windows 能力跳过、0 失败；包含统一 dispatch 启动本地 evaluator 子进程并检查 v3 聚合报告、匿名 ID 不泄漏。Windows `.venv\Scripts\python.exe tests\run_windows_tm_decision_label_tui_smoke.py` 重新通过，生成并核对 trial/评分 sidecar 后执行 dry-run；合成输入、Provider 请求 0。当前工作区整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1314 项运行、9 项 Windows 能力跳过、0 失败（131.351 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项 loopback mock E2E 通过（214.533 秒）。完整记录见[开发与验证](../development.md#2026-11-25-gemini-decision-人工评分校准)。
- `未验证` 没有真实人工 gold set 或 Google 请求；真实 Decision 质量/评分校准、费用、配额、延迟未测量。Embedding 2 的召回 gold set、旧 TM 向量迁移/切换也仍未验收。synthetic TTY 和单测不作为模型质量证据。
- 续接：获数据所有者批准后，在仓库外准备分开的 development 与 held-out worksheet，先由 reviewer 盲标；对 trial 运行 dry-run，对应 gold v5 与 sidecar 运行离线 evaluator。只用 development 冻结候选、模型/Prompt/索引、策略及验收门槛，之后才对 held-out 发送一次确认性请求与评分。真实发送前确认 Google endpoint、数据 grants、预算、审核责任；若这些前置条件未满足，继续停留在本地验证，不读取用户 Key/profile 或项目书籍/TM。

## 2026-11-25 最新续接点：Gemini Decision 本地人工标签入口

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区原有大量 Gemini/API/TUI 修改；均作为已有工作保留。本增量未暂存、提交、重置或清理；受保护 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` D1 本地标注工具读取仓库外 worksheet，随机排列候选展示，采集 query relevance 与译文 faithfulness；对 unsure 停止，不生成二元标签。统一 CLI `/tm-decision-label` 经 create-only 确认后启动固定本地脚本；不加载 profile/凭据、不联网、不调用 Provider。
- `已实现` 输入仍兼容 v1；标注器生成 v2，并内嵌 `label_review_receipt`：reviewer label 声明、UTC 时间、worksheet SHA-256 与标签计数。manifest 按 development/held-out 分 split 保存，输入摘要绑定 trial 数据。回执不认证身份；worksheet 本身含 cosine order，显示层隐藏但不构成文件权限隔离。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_labeling tests.test_tm_decision_trial tests.test_translator_cli -q`：133 项运行、1 项按 Windows 能力条件跳过、0 失败。覆盖候选随机展示映射、schema/计数/time/SHA 校验、uncertain 失败关闭、create-only 输出、manifest receipt/双 split 绑定及 CLI 路由。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1306 项运行、9 项按 Windows 能力条件跳过、0 失败（144.129 秒）。仓库规定的 `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（209.417 秒，runner 退出码 0）；控制台 safety-filter 与段落错配 traceback 来自预期负向 fixture，请求只访问本机 mock。受影响 Python `py_compile`、标注器 `--help`、8 份相关 Markdown 535 条本地链接和 `git diff --check` 均通过。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_tm_decision_label_tui_smoke.py` 在 Windows 键盘 TTY 完整运行：筛选并选择 slash 命令入口、输入私有 worksheet 和新输出路径、完成标注/确认、从主菜单正常退出。合成 smoke 通过，核对 v2 schema、回执 digest、候选 identity、worksheet 字节不变、隔离 `LOCALAPPDATA` 与 Provider 请求数为 0；随后 `run_tm_decision_trial.py` dry-run 成功，确认不读 profile/凭据、不回显 query/原译、不写 trial state。
- `未验证` 没有真实人工 gold set、真实 worksheet、真实 Google 请求或独立 reviewer 认证。Embedding 2 的召回质量、真实 endpoint、账户权限、费用、配额和延迟也未验证。
- 续接顺序：若后续拿到数据所有者批准的私有 worksheet，使用 `/tm-decision-label` 或 `.venv\Scripts\python.exe scripts\label_tm_decision.py <worksheet.json> <new-output.json> --reviewer <opaque-id>`，再 dry-run `scripts\run_tm_decision_trial.py`。真实发送仍须另行确认样本接收方、source/translation grants、费用上限和 held-out 门槛。

## 2026-11-25 最新续接点：Gemini 离线评估入口与留出隔离

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区包含此前大量 Gemini/API/TUI 改动；均予保留，未暂存、提交、重置或清理。受保护 JSON 未读取或修改。
- `已实现` `translator_cli.py` 新增 `/tm-decision-evaluate` 和 `/tm-embedding-evaluate` 菜单/slash 命令，调用现有离线聚合脚本。仅接受仓库外普通文件；固定 argv、显式 split 选择和用户确认后运行。不读 API profile/凭据、不联网、不写输入数据、不输出匿名 ID。
- `已修复` D1 与 Embedding evaluator 均接受 development-only、held_out-only 或合并数据；默认只报告 development，显式 `--split held_out` 才报告留出指标。两者都能在 held-out 采集前输出 development 报告；D1 门槛 sweep 只接受含 development 记录的数据。
- `已验证` 聚焦 `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_evaluation tests.test_tm_decision_trial tests.test_tm_embedding_evaluation tests.test_translator_cli -q`：158 项运行、1 项 Windows 能力跳过、0 失败。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1300 项运行、9 项跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过。编译、两个 evaluator `--help`、7 份文档本地链接目标与 `git diff --check` 均通过。真实质量仍未验证。
- Windows line-mode 和默认键盘 TTY 统一入口 synthetic smoke 均已分别实跑两个 evaluator。键盘 TTY 实际筛选 D1/Embedding 命令，载入临时合并样本，选择默认 development 并确认；两个报告都只有 `development_only` 聚合指标及实验标识，返回主菜单后正常退出（exit code 0）。没有读取用户 profile/凭据或请求 Provider；临时样本目录已删除。
- 主要改动：`tm_decision_evaluation.py`、`tm_embedding_evaluation.py`、两个 `scripts/evaluate_tm_*.py`、`translator_cli.py`、`tests/test_tm_decision_evaluation.py`、`tests/test_tm_decision_trial.py`、`tests/test_tm_embedding_evaluation.py`、`tests/test_translator_cli.py`，以及 D1/Embedding 评测契约、状态、CLI 计划、开发记录和本 handoff。
- 下一步：由数据所有者准备仓库外经审核的匿名数据、Google 接收端授权、`source_text`/`translation_text` grants、费用上限、人工标注责任和预设门槛。满足前置条件后，先采集并评估 development、冻结候选及标准，最后采集并显式评估一次 held-out。命令分别是 `.venv\Scripts\python.exe scripts\evaluate_tm_decision.py <gold.json>` 和 `.venv\Scripts\python.exe scripts\evaluate_tm_embeddings.py <gold.json>`；冻结后加 `--split held_out`。当前不得将合成结果当作质量验收。

## 2026-11-25 最新续接点：Gemini Decision Noul confidence 校验

- 基线仍为 Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区保留原有多文件修改及受保护的未跟踪 JSON；本次未覆盖、暂存、提交、重置或清理，受保护 JSON 未读取或修改。
- `已修复` 对照 Google 官方 [Gemini Decisions API Codelab](https://codelabs.developers.google.com/getting-started-with-gemini-decisions-api)，Noul `confidence` 按 `max(yes_probability, 1 - yes_probability)` 校验，容差 0.01。校验覆盖 SDK response、trial observation、checkpoint 和离线 evaluator；矛盾值不会影响 cosine fallback，也不能进入评测结果。Choice 与 Score 规则保持各自定义。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_tm_decision_trial tests.test_tm_decision_evaluation -q`：48 项通过。最终整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1292 项运行、9 项按 Windows 环境能力跳过、0 失败（141.758 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（216.985 秒，退出码 0）。E2E 的 safety-filter 与段落数异常来自被断言的负向 fixture，流量只到本机 mock。
- `已验证` 受影响源码/测试 `py_compile` 与 `git diff --check` 通过。一次中间整仓运行由三个陈旧的 Noul 合成 fixture 触发失败；更新 fixture 后相关 48 项和完整回归均通过。
- 下一步：按用户最新优先级推进 Gemini Decision 1 与 Embedding 2 的 G3 质量评估准备。先由数据所有者在仓库外准备经人工审核的匿名 query/candidate 标签、确认 Google 接收 endpoint、最小数据类别授权、费用上限及 held-out 通过门槛；未具备这些输入前不加载真实 profile/Key、不发送 Google 请求。D1 当前生产仍限 reviewed TM Noul 重排，Choice/Score 为受控评测；Embedding candidate 不得替换现有 snapshot，只有独立质量验收后才由操作者显式切换。Windows CLI/TUI 其它阶段和真实 Provider 交互仍按其原验收路线续接。

## 2026-11-25 最新续接点：Windows 知识候选键盘 TTY

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区包含本任务前已有的多文件修改及受保护的未跟踪 JSON；均未覆盖、暂存、提交、重置或清理。受保护 JSON 未读取或修改。
- `已实现` 统一 CLI 的进程启动边界将 `--ai-index`、`--bundle-set`、`--catalog`、`--checkpoint`、`--edition-manifest`、`--manifest` 的相对 Windows 路径统一转换为 `/`，绝对路径保持原样，路径越界仍由原解析器拒绝。此修复覆盖知识、来源、翻译和元数据入口。`tests/test_translator_cli.py` 覆盖相对路径规范化及绝对目录保留。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli -q`：108 项运行、0 失败、1 项平台条件跳过。`tests\run_windows_knowledge_generation_tui_smoke.py --keyboard-tui` 退出码 0：主菜单键盘选择、知识生成表单、只读预算预检和第二次外发确认均走通；只向本地 loopback mock POST 一次，并验证草稿/provenance/完成回执、Key 未落盘、来源与双版本哈希不变及无 reviewed 发布。脚本 `py_compile`、`git diff --check` 通过。
- `已验证` 本次工作树整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1289 项运行、9 项按 Windows 环境能力跳过、0 失败（143.571 秒）；仓库规定的 `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（220.952 秒，退出码 0）。E2E 输出中的 safety-filter 与段落数异常是被断言的负向 fixture，HTTP 请求仅指向本地 mock。
- 排查根因：Windows 风格 bundle-set 相对路径被底层有意要求 `/` 的解析器拒绝；CLI 入口转换后解决，越界检查仍由原解析器执行。bulk PTY paste 会吞掉空回答；需逐提示输入或使用带显式默认值的答案，避免交互字段错位。
- 两次较早失败的合成 smoke 临时目录仍留在 `%LOCALAPPDATA%\Temp\translatorai-knowledge-generation-tty-thnrs6ww` 与 `%LOCALAPPDATA%\Temp\translatorai-knowledge-generation-tty-2j05g6is`。尝试清理时被执行环境策略拒绝；未重试删除。成功的 smoke 工作区由 harness 自动清理。
- `未验证` 未调用真实 Provider/Google endpoint，也未读取用户 profile、凭据或正式书籍/TM 数据。K5 实际知识候选审核/发布、真实翻译及模型质量仍未验收；Windows synthetic loopback 结果不替代这些阶段。
- 下一步：沿现有 K5 门禁继续核对获准真实 route、tokenizer/context、数据授权和调用预算；条件不满足时只推进无需外发的本地阶段。交互 smoke 命令为 `.venv\Scripts\python.exe tests\run_windows_knowledge_generation_tui_smoke.py --keyboard-tui`；整仓验证命令分别为 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 与 `.venv\Scripts\python.exe tests\run_tests.py`。

## 2026-11-25 最新续接点：已保存 API 协议切换 TTY

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区已有大量 tracked/untracked 改动；均予保留，未暂存、提交、重置或清理。受保护 JSON 未读取/修改。
- `已实现` 已保存 API 池菜单现在明确支持修改 endpoint、协议或模型 ID。保存摘要列出 old/new protocol、endpoint/model 是否改变及模型来源处置。只切换协议会保留 endpoint grant、credential、model-origin evidence 和角色分配；endpoint 变化沿用新接收方重新授权与 Key 复用确认。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_protocols tests.test_api_pool_probe -q`：150 项通过。Windows TTY 已实走四种保存后协议编辑：`--protocol-edit=openai-compatible-chat`（Responses → Chat）、`--protocol-edit=openai-responses`（Chat → Responses）、`--protocol-edit=anthropic-messages`、`--protocol-edit=google-interactions`；均保存并回读 schema v6，确认 URL/model/source/grants/assignments/Key 不变且未发 endpoint 请求。完整 Windows 非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1288 项运行、9 项平台能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（207.520 秒）。这两项是本 harness 扩展前的既有全量记录；本增量重新执行了定向测试、脚本编译和 `git diff --check`。E2E 负向错误日志来自预期 fixture；所有请求均指向本地 mock。详见[开发记录](../development.md#2026-11-25-windows-已保存-api-协议切换-tty)。
- `未验证` 未连接真实 endpoint；配置可切换协议不代表目标渠道支持该协议。W5 Provider 及 Ubuntu/D-Bus 验收仍未完成。
- 主要改动：`scripts/configure_api_pool.py`、`tests/test_api_pool.py`、`tests/run_windows_api_pool_tui_smoke.py`、`docs/development.md`、`docs/project-status.md`、交接与 CLI 计划。当前下一步仍按 API W5 条件进行，不触碰本机私有 profile/Key/作品数据。

## 2026-11-25 最新续接点：Gemini Embedding 已保存配置 TTY

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区含多处既存修改，本续接未暂存、提交、重置或清理；受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取、修改或清理。
- `已实现` 已保存 API 池管理菜单新增 Embedding 管理入口。可配置/轮换、停用或返回；保存使用 schema v8 独立 Embedding 凭据和授权，拒绝/取消不变更。停用清理 Embedding 凭据并保留普通 API route 与 Gemini Decision binding。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：108 项通过；Windows 真实交互 TTY `tests\run_windows_api_pool_tui_smoke.py --embedding-binding` 与 `--embedding-disable` 均退出码 0。全量 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1287 项运行、9 项 Windows 能力跳过、0 失败（133.525 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（205.604 秒）。`py_compile` 与 `git diff --check` 通过。
- `已复核` 官方 Decisions API 指南当前链接为 `/gemini-api/docs/decisions-api`，已替换失效的 `/docs/decisions` 引用。当前安装 `google-genai` 3.6.1 的多 `Content` `models.embed_content` 经同步 `:batchEmbedContents` 返回逐项向量；与异步 Batch job 区分。SDK loopback 已验证该路径，无真实 Google 请求。
- 主要改动：`scripts/configure_api_pool.py`、`tests/test_api_pool.py`、`tests/run_windows_api_pool_tui_smoke.py`、`docs/development.md`、`docs/project-status.md`、本 handoff，以及 API/schema 状态文档。测试只用合成 binding 和隔离凭据后端；没有请求 Google endpoint，也未读取用户 profile/Key/TM/书籍。
- 后续：真实 Google 服务与 Embedding 质量仍未验证。只有在数据所有者确认外发样本、接收端、`source_text` grant、费用上限、人工标签和 held-out 门槛后，才按[Embedding 检索评测](../embedding-ranking-evaluation.md)做独立 candidate 对照；失败时保留现有 TM snapshot/`TM_REVIEWED_PATH`。D1 Score 仍仅受控实验，production RAG 仅使用既有 Noul 门槛。统一 CLI 的真实 Provider W5、Ubuntu PTY/Secret Service 验收也仍未完成。
- 重跑本地验证：`.\.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`、`.\.venv\Scripts\python.exe scripts\run_unit_tests.py`、`.\.venv\Scripts\python.exe tests\run_tests.py`。TTY 需要交互式 Windows 终端，分别运行 `.\.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --embedding-binding` 和 `--embedding-disable`。

## 2026-11-25 最新续接点：Gemini Decision Score 受控评测

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区已有多处 API/TUI/Gemini tracked 与 untracked 修改，均保留；本续接点未暂存、提交、重置或清理。`downstream_freshness_ai_index_refreshed_2026-11-17.json` 保持未读取、未修改。
- `已实现` Gemini Decision 1 的受控 trial 在同一个 Decisions API 请求中收集每个候选的 Noul relevance/fidelity、Choice 与固定五档 Score。Score 独立校验并存入匿名评测数据；无效 Score 不废弃有效 Noul/Choice。生产 RAG 仍只由已有 Noul 高置信/领先差策略决定是否调整 cosine top-1，Choice 和 Score 均不参与生产排序、翻译审核或发布。
- `已实现` 试验输出采用 `translatorai.tm-decision-gold.v5` 与独立文件命名空间，checkpoint v3、manifest v4、freeze v3；不会读取或覆盖 v4 旧结果。离线 report v2 并列比较 cosine/Noul/Choice/Score。Score 档位 3/4 对齐人工 usable 标签的 Brier 指标仍是待验证假设。
- `已验证` D1 定向 `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_tm_decision_trial tests.test_tm_decision_evaluation -q`：45 项通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1283 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、退出码 0。SDK loopback 指向 `127.0.0.1`，不证明真实 Google endpoint、身份或质量。
- `未验证` 未发送真实 Google 请求，未读取用户 profile/Key/TM/书籍数据，也没有人工 Decision gold set。Decision 的排序质量、Score rubric 与人工判断的一致性、延迟、配额、费用和账户服务资格均未知。Embedding 2 已有 query/document adapter、候选重建及跨 identity 排名采集实现，但没有人工 gold set，也未重建或切换现有 TM 向量。
- 下一步：数据所有者先确认仓库外样本用途、Google 接收 endpoint、`source_text`/`translation_text` grants、费用上限、人工标签责任和预先约定的 held-out 门槛。使用 `.venv\Scripts\python.exe scripts\run_tm_decision_trial.py <development.json> <private-output-dir> --split development` 做本地 dry-run；获准外发后追加 `--send` 并在交互提示输入 `SEND`。development 完成后以 `--freeze-development` 冻结，再对 held-out 输入使用 `--split held_out --send`。默认 `.venv\Scripts\python.exe scripts\evaluate_tm_decision.py <gold.json>` 只报告 development；冻结验收后追加 `--split held_out` 单独报告留出结果。`--dev-policy MIN_SCORE:MARGIN` 仍只输出 development 的门槛回放报告。不要把合成测试或 dry-run 当作质量验收。
- 主要代码/数据契约：`gemini_decision.py`、`tm_decision_trial.py`、`tm_decision_evaluation.py`、`docs/decision-ranking-evaluation.md`。阶段验证与耗时见[开发记录](../development.md#2026-11-25-gemini-decision-score-受控评测实现)。

## 2026-11-25 最新续接点：Gemini Embedding 跨 identity 排名采集

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区已有 API/TUI/Gemini 多处未提交修改；本增量仅在 `tm_embedding_trial.py`、`scripts/collect_tm_embedding_rankings.py`、`tests/test_tm_embedding_trial.py` 与 Gemini Embedding 评测/状态文档继续修改。没有暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或改动。
- `已实现` baseline/candidate reviewed snapshot 可采用不同 embedding identity；仍须章节顺序和经审核原译 pair map 完全相同。两侧分别通过 `--baseline-profile` / `--candidate-profile` 加载已保存的 Embedding binding，仅读取各自 Embedding credential，并在本地独立计算 query-to-index 排名。默认 dry-run 不读 profile；发送前须 `--send` 和 `SEND`。
- `已实现` 同一规范化 profile 路径且同 identity 时只生成一次 query embedding；其它组合两侧分别调用。identity/API key/grant 逐侧校验；第一侧响应错配时不会发送到第二侧。每 query 预先记录不含文本的 intent；任一外发状态未知，两侧均不会自动重发。capture/checkpoint/freeze/candidate-map 升为 v2 命名空间，旧 v1 私有结果不覆盖。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_embedding_trial tests.test_embedding_provider_unit tests.test_api_pool_runtime -q`：40 项通过。新增测试覆盖不同模型 identity、profile authorization 隔离、取消/发送顺序和未知状态恢复。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1280 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、退出码 0。相关 `py_compile`、collector `--help` 和 `git diff --check` 通过。
- `已验证` 当前工作树差异审查确认本增量的源码/测试/文档均在目标范围；此前已有的 API/TUI/Gemini 修改完整保留。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 仍未读取、修改、暂存或清理。
- 当前待办：本地跨 identity 采集工作已完成；尚无人工 gold set、真实 Google 请求或质量/费用证据。下一阶段须由数据所有者确认 query 范围、两个 profile 的接收端、`source_text` grants、预算及 held-out 门槛；获批后先 development、冻结，再做一次 held-out。失败时保留旧 reviewed snapshot 与 `TM_REVIEWED_PATH`。
- 主要文件：`tm_embedding_trial.py`、`scripts/collect_tm_embedding_rankings.py`、`tests/test_tm_embedding_trial.py`、`docs/embedding-ranking-evaluation.md`、`docs/development.md`、`docs/project-status.md`、`docs/roadmap.md`、`docs/model-provider-configuration-plan.md`。
- 定向复验：`.venv\Scripts\python.exe -m unittest tests.test_tm_embedding_trial tests.test_embedding_provider_unit tests.test_api_pool_runtime -q`；整仓：`.venv\Scripts\python.exe scripts\run_unit_tests.py`；loopback mock：`.venv\Scripts\python.exe tests\run_tests.py`。

## 2026-11-25 最新续接点：Gemini Embedding 排名采集器

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区有先前 API/TUI/Gemini 实施的 tracked/untracked 修改；本增量延续该工作树，仅在排名采集模块、测试及状态/评测/交接文档增加内容。没有暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` 初版 `tm_embedding_trial.py`、`scripts/collect_tm_embedding_rankings.py` 和 runtime/store profile 读取支持从两份 reviewed snapshot 捕获匿名 top-8 排名、create-only send intent/checkpoint、断点续跑、未知请求处置、development freeze 与 held-out 封存。该检查点记录时只支持一个当前 Embedding provider；现在状态见本 handoff 顶部最新续接点。
- 该检查点要求 baseline/candidate identity、chapter order、reviewed raw/translation pairs 一致；当前已放宽 identity 要求，并由每侧 profile 单独产生 query vector。chapter order 与 reviewed pairs 一致仍是对照实验的必要条件。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_tm_embedding_trial tests.test_embedding_provider_unit tests.test_api_pool_runtime -q`：32 项通过；`py_compile` 和 collector `--help` 通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1272 项运行、9 项 Windows 能力跳过、0 失败（129.749 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（211.141 秒）。
- `未验证` 没有真实 Google 调用、用户 profile/Key/TM/书籍访问或人工标签；没有 service-quality 结论，也没有切换旧 vector snapshot。采集输入、输出、候选 map 和开发/留出数据都必须位于仓库外私有目录。
- 当前命令：dry-run 用 `.venv\Scripts\python.exe scripts\collect_tm_embedding_rankings.py <query.json> <baseline-reviewed.json> <candidate-reviewed.json> <private-output-dir> --source-root <root> --translation-root <root> --manifest <relative-manifest>`；经授权后追加 `--send` 并输入 `SEND`。完整 query schema、断点恢复和标注步骤见[Embedding 检索评测](../embedding-ranking-evaluation.md)；验证记录见[开发记录](../development.md#2026-11-25-gemini-embedding-paired-ranking-capture)。
- 下一步：该检查点后续已补齐跨 identity collector；具体当前完成状态和最终验证见本 handoff 顶部。真实 Gemini Embedding 2 迁移效果仍需获准样本、人工标注 development/held_out 集和显式 TM 审核切换。本地工作没有调用真实 Provider、切换 `TM_REVIEWED_PATH` 或启动需保留的服务。

## 2026-11-25 最新续接点：Gemini TM document embedding 修正

- 基线仍是 Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`、分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区此前已有大量 tracked/untracked 修改，本次只改 `rag_engine.py`、三个既有测试文件及状态/开发/handoff 文档；没有暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` `rag_engine.py` 的新 TM 写入现收集缺失向量后，以 document role 一次交给 `generate_embeddings`（每次 adapter 调用批大小 50）；query 查询保留 query role。身份缺失或向量数不符则在 TM 持久化前失败关闭，章节事务可通过现有恢复日志重试。
- `已验证` 定向 RAG/Embedding/TM review/章节对齐 93 项通过；pipeline transaction 恢复两项通过；全量单元 runner 1263 项运行、9 项 Windows 能力跳过、0 失败。E2E 首轮发现旧 fixture 只 mock query helper，已同步改 mock document helper；`.venv\Scripts\python.exe tests\run_tests.py` 复跑 7 项通过（213.008 秒）。E2E 使用本地 mock，无真实 Google 请求。
- `未验证` 既有 TM 向量不会自动重建，也未读取真实 TM/profile/Key。用户原文不应在未经许可时用于试验；未来重建仍走既有隔离候选、排名对比、逐对人工审核、显式 `TM_REVIEWED_PATH` 切换和旧 snapshot 回退。
- 下一步按[Embedding 检索评测](../embedding-ranking-evaluation.md)补获准样本的同 query baseline/candidate 排名采集；D1 真实质量仍需独立 development/held-out gold set。暂不将本地测试描述为质量提升证据。复验命令：`.venv\Scripts\python.exe -m unittest tests.test_rag_engine_unit tests.test_embedding_provider_unit tests.test_tm_review tests.test_align_chapters_unit -q`、`.venv\Scripts\python.exe scripts\run_unit_tests.py`、`.venv\Scripts\python.exe tests\run_tests.py`。

## 2026-11-25 最新续接点：Gemini 本地集成复核

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区已有大量 tracked/untracked 修改，均予保留；本次只追加 Gemini 开发记录、项目状态和本 handoff；未暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` D1 生产路径只对 reviewed TM 做最多 8 条候选的单请求双 `noul` relevance/fidelity 保守重排；Choice 仅在受控评测启用。Embedding 2 adapter 已用于 RAG、TM 向量生成、章节对齐，批次保持独立 `Content` 和逐项向量 identity。失败/不确定 D1 结果不改变 cosine 顺序，旧 Embedding identity 不参与新向量检索。
- `已实现` G0–G2 本地配置/授权门禁、D1 受控采集恢复与 Noul/Choice evaluator、Embedding candidate 重建和离线 evaluator 已就绪。`部分实现`真实质量验收 G3 仍等待获准样本和人工 gold set；Embedding 同 query 排名采集器缺失；D1 `score`/审核 triage 仍未接入。不要把这些本地设施表述成模型效果已验收。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_embedding_provider_unit tests.test_tm_embedding_evaluation tests.test_rag_engine_unit tests.test_tm_review tests.test_align_chapters_unit -q`：144 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1261 项运行、9 项 Windows 能力跳过、0 失败（129.078 秒）。loopback 与 synthetic fixture 未连接真实服务。
- `未验证` 未读取用户 profile/Key/Credential Manager、书籍/TM 数据或发真实 Google 请求；未生成/切换用户向量。真实 endpoint/账户权限、D1 排序、Embedding 召回、费用、延迟、配额均未知。
- 下一步：数据所有者确认可用样本、Google 接收 endpoint、`source_text`/`translation_text` grants、预算、人工标签责任及 held-out 门槛。先 dry-run development；批准后执行并冻结 development，再只运行一次 held-out。Embedding 先补隔离 candidate 的同 query 排名采集和人工审核，再由操作者显式切换；回滚保留原 reviewed snapshot 与 `TM_REVIEWED_PATH`。在此之前不将 D1 用于翻译放行或发布。

## 2026-11-25 最新续接点：D1 Choice 受控对照落地

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；本次未切分支、暂存或提交。工作区本来已有大量 API/TUI/Gemini 改动和未跟踪文件；本增量只在 D1 adapter/trial/evaluator、对应测试和状态/方案/交接文档继续修改。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取/修改。
- `已实现` 生产 RAG 保持现行 Noul 排序；仅受控试验 `include_choice_experiment=True` 时，在一次 Decisions API 请求中加入 `choice` 候选判断与 `none_usable`。选择只有满足闭集概率、最高选项、confidence 一致、0.8 最低概率/置信度、0.15 领先差，且获选候选通过四项 Noul 门槛时才作为试验排序；弃权用空排序表示，模糊/无效 Choice 单独 fallback，不丢弃有效 Noul 结果。
- `已实现` 受控采集结果和 evaluator 升为 schema v4，记录 Choice 概率/置信度、排序/弃权状态，并并列输出 cosine/Noul/Choice 的 ranking 与 promotion 指标。checkpoint schema v2、manifest schema v3、freeze schema v2 使用 v4 文件命名空间，输出文件为 `tm-decision-gold-v4.json`；旧 v3 私有工件保留且不自动迁移、不覆盖。
- 验证：`.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_tm_decision_evaluation tests.test_tm_decision_trial -q`：43 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1261 项运行、9 项平台能力跳过、0 失败（127.857 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（211.676 秒，退出码 0）。Google SDK loopback 使用 `127.0.0.1` 验证 `/v1beta/decisions` Choice request/response；文档 v4 JSON 示例经 evaluator 校验；相关 `py_compile` 通过。
- `未验证` 无真实 Google 请求、真实 Key/profile、项目 TM/书籍数据或人工 gold set；不声称 D1 Choice/Noul 质量、Embedding 2 召回、服务费率/配额或真实 endpoint 已验收。Embedding 2 当前有 adapter 与离线聚合器，但仍无自动 baseline/candidate 排名采集 runner，旧向量未重建/切换。
- 下一步：需要数据所有者先确认仓库外人工标签样本、Google 接收 endpoint、`source_text`/`translation_text` 授权、预算和事先的 held-out 标准。先 dry-run development；获批后采集并冻结 development，再只运行一次 held-out 和 evaluator。Choice 在其独立质量门槛满足前仍限于评测，不启用到生产 RAG。Embedding 需单独补受控匿名排名采集及隔离 candidate 生成/人工审核/回滚。

## 2026-11-25 最新续接点：Gemini D1 获批评测采集

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区有此前任务的 tracked/untracked 改动；本增量新增 `tm_decision_trial.py`、`scripts/run_tm_decision_trial.py`、`tests/test_tm_decision_trial.py`，并更新 Decision 评测契约、模型配置方案、项目现状、开发记录与本文件。未暂存、提交、重置或清理；受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取/修改。
- `已实现` G0 配置/数据门禁、G1 D1 reviewed TM 双 `noul` 保守重排、Embedding 2 批量接入，以及 G2 observer/evaluator 已存在；本增量补齐 D1 G3 受控真实采集工具。Dry-run 不读 profile/Key；线上发送须 `--send` + 输入 `SEND`，仍受 API profile 中 Google tier、来源和数据类别授权控制。
- `已实现` 输入与结果限定在仓库外。逐请求 intent/checkpoint、Windows OS 锁、断点续跑、未知请求禁重发、provider 确认未收件后的显式解锁、development 完整冻结和 held-out 输入封存已实现。目标 JSON 若不是本次 run 的 checkpoint 结果则不会覆盖。checkpoint/manifest/gold dataset 不含原文、译文、query 文本或 Key。
- 用法：先在本机授权样本上准备 development 与 held-out 两个单 split JSON，并创建仓库外空结果目录。先运行 `.venv\Scripts\python.exe scripts\run_tm_decision_trial.py C:\private\d1\development.json C:\private\d1\results --split development` 做 dry-run；仅在数据所有者批准后加 `--send` 并输入 `SEND`。development 全部完成后用 `--freeze-development`；再对 held-out 使用 `--split held_out --send`。最后运行 `.venv\Scripts\python.exe scripts\evaluate_tm_decision.py C:\private\d1\results\tm-decision-gold-v4.json`。未知请求恢复和完整 schema 见[评测契约](../decision-ranking-evaluation.md#受控采集)。
- `已验证` `tests.test_tm_decision_trial`：14 项通过；覆盖 dry-run/取消不读凭据、文本不落盘、未知状态恢复、锁、development/held-out 隔离、既有结果保护和损坏状态。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1255 项运行、9 项平台跳过、0 失败（133.839 秒）。loopback E2E `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过、0 失败（222.810 秒）。collector `py_compile` / `--help`、`pip check`、279 个已检查 Markdown 本地链接和 `git diff --check` 通过。
- `未验证` 未读取用户 profile/Windows Credential Manager/真实 Key/TM/书籍数据；未发真实 Google 请求。没有人工 Decision gold set；Decision 的实际质量、费用、延迟、端点兼容和 Embedding 2 的项目召回收益仍未知。mock/合成验证不构成 G3 质量验收。Embedding 当前只有离线 evaluator，还没有同查询排名采集 runner，也未切换旧 TM 向量。
- 下一步：数据所有者先确认具体样本、Google endpoint、`source_text`/`translation_text` grants、预算、标注协议/责任和事先的 held-out 标准。输入就绪后先 dry-run development，再依上方命令执行获批评测。之后评估 Embedding candidate 并由人工审核/显式切换。G4 的 `choice`/`score`、知识 triage、译文预警维持关闭，不把 D1 作为批准或发布判定。当前没有需保留运行的服务。

## 2026-11-25 最新续接点：D1 SDK 输入 token 遥测

- 基线仍为 Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区包含本任务既有的 tracked/untracked 改动；本增量改动 D1 observer/evaluator、对应测试、Decision 评测契约及当前状态/计划/交接文档。未暂存、提交、重置或清理；受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` `gemini_decision.py` 从 SDK response `usage.total_input_tokens` 读取非负整数，加入可选匿名 observation。缺失或格式异常记为 `null`，不会改变 Decision 排序；请求错误也不伪造 token 数。离线数据 schema 升至 `translatorai.tm-decision-gold.v3`，聚合每个 split 的 token 总量、观测数和覆盖完整性；费用仍以外部账单/控制台金额独立记录。
- `已复核` Google 官方 Decisions API 使用共享输入执行 `noul`、`choice`、`score` 闭集问题；当前 D1 集成选择 reviewed TM 相关性/忠实度的双 `noul`，其他能力等人工标注的 development/held-out 验收后再启用。Google Embedding 2 的 query/document 前缀与批处理请求也已对照官方文档核实；本地 SDK loopback 检查 `batchEmbedContents` 和逐条向量响应。详见[开发记录](../development.md#2026-11-25-gemini-decision-sdk-input-token-telemetry)。
- `已验证` D1 adapter/observer/evaluator 定向测试 23 项通过；文档 v3 JSON 示例由当前 `validate_dataset` 通过；涉及 Python 文件 `py_compile` 通过。全量 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1241 项运行、9 项平台能力跳过、0 失败（126.231 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（211.003 秒，退出码 0）。详情见[开发记录](../development.md#2026-11-25-gemini-decision-sdk-input-token-telemetry)。
- `未验证` 没有调用真实 Google endpoint，未读取用户 profile/Key、书籍正文或真实 TM，也没有经人工审核的 D1/Embedding gold set。SDK mock 用量不是实际账单、性能或质量证据；D1 G3、Embedding 候选切换、API W5 和 Ubuntu/Linux D-Bus 仍待后续验收。
- 下一步 G3：数据所有者明确允许的本地评测样本、Google 接收 endpoint、`source_text`/`translation_text` 授权范围、费用上限、人工标签责任和事先确定的 held-out 门槛；先做隔离 development 评测并冻结策略，再对 held-out 做一次确认。Embedding 2 需获准后在隔离目录生成 candidate、比较排名并经人工审核，再由操作者显式切换。不要从当前 mock 结果推断真实服务或模型质量。
- 复验命令：`.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_tm_decision_evaluation -v`、`.venv\Scripts\python.exe scripts\run_unit_tests.py`、`.venv\Scripts\python.exe tests\run_tests.py`。CLI 入口 `.venv\Scripts\python.exe run_translator.py`；本地 CLI 不需要 Web 服务。

## 2026-11-25 当前断点：Gemini D1/Embedding 2 本地阶段已完成

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区已有多项 tracked/untracked 修改；本轮收尾更新 handoff、项目现状和统一 CLI 计划文档。前一实现增量另更新开发记录/路线图，并只修改两个合成测试的 tier fixture。未暂存、提交、重置或清理；受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` Gemini Decision 1 已在 RAG 中对最多 8 条 reviewed TM 候选做单请求、多问题 `noul` 排序；低置信/错误时保留 cosine。Gemini Embedding 2 已批量适配 RAG、TM 写入和章节对齐，向量身份隔离旧数据。Google 独立配置使用 profile v8 数据层级/凭据门禁；文本生成协议保持 schema v6 四协议。
- `已实现` G0 配置门禁、G1 保守重排、G2 内容无关观测/离线 evaluator，以及当前续接点新增的 D1 受控采集/恢复 runner 均已实现。G3 真实质量/成本验收及 G4 D1 质量分流尚未完成；仍没有项目 gold set 或 real-provider 质量证据。现有 D1/Embedding 阈值与检索收益未校准，旧 TM snapshot 未切换。
- `已验证` 最新 Windows 非 E2E：`.venv\Scripts\python.exe scripts\run_unit_tests.py`，1238 项运行、9 项平台能力跳过、0 失败（127.628 秒）。Loopback mock E2E：`.venv\Scripts\python.exe tests\run_tests.py`，7 项通过、退出码 0。相关 `py_compile`、`pip check`、文档链接检查及 `git diff --check` 通过。真实 Google endpoint、用户 profile/Key/TM 与书籍正文均未读取或调用。
- `已修复` 两项章节对齐 Embedding mock 用例显式声明合成 `paid` tier，避免 SDK 调用前被未知 tier 门禁拒绝；生产门禁未放宽。当前整仓结果覆盖该测试修复。
- 下一阶段 G3 前置：由数据所有者明确可用样本、Google 接收端、`source_text`/`translation_text` 授权范围、费用上限、人工标签责任和 held-out 通过门槛。获批输入未齐前不发送真实原文/TM，不声称质量提升；随后按新采集 runner 先做 development 评测、冻结策略，最后做一次 held-out 确认。Embedding 仍须隔离生成 candidate、比较和人工审核后显式切换。
- 继续本地回归：`.venv\Scripts\python.exe scripts\run_unit_tests.py`；loopback 端到端：`.venv\Scripts\python.exe tests\run_tests.py`。当前没有需要启动的开发服务。

## 2026-11-25 最新增量：Gemini Embedding 离线检索评测基础

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。保留此前全部 tracked/untracked 修改；本增量新增 `tm_embedding_evaluation.py`、`scripts/evaluate_tm_embeddings.py`、`tests/test_tm_embedding_evaluation.py`、`docs/embedding-ranking-evaluation.md`，并更新 README、项目现状、模型方案、开发记录和本文档。未暂存、提交、重置或清理；受保护 freshness JSON 未读取或修改。
- `已实现` 内容无关 v1 契约比较 baseline/candidate 的向量身份、匿名排名、人工 relevance/faithfulness 标签及可选延迟；报告聚合 Hit Rate/MRR、usable top-1 delta、有害/有益变化和配对延迟，不保留逐 query/candidate ID。默认只报告 development；冻结候选和门槛后才显式运行 `--split held_out`。
- `已验证` evaluator 定向 10 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1233 项通过、9 项平台跳过、0 失败（126.982 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过（211.841 秒，退出码 0）。E2E 日志中的 content-filter 与段落数不匹配是预期负向夹具。
- `未验证` 没有 gold set、匿名排名采集器或真实 Google 请求；未读取本机书籍/TM/profile/Key，也未切换候选索引。评测器仅能汇总输入数据，不能证明标签真实、索引来源正确或模型提高质量。
- 下一步：先补获准样本的本地排名采集流程，固定 baseline/candidate index 和人工标签；完成 development 检查、冻结策略后，再以 `--split held_out` 做确认性报告。任何真实样本发送均须配置所有者先确认 endpoint、`source_text` grant 与预算。Embedding 候选切换仍保留现有逐对审核与显式 `TM_REVIEWED_PATH` 回退。

## 2026-11-25 最新增量：Embedding 2 候选迁移契约复验

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。已有工作树修改全部保留；本增量修改 `tests/test_tm_review.py`、`docs/development.md` 和本文档，没有暂存、提交、重置或清理。受保护 freshness JSON 未读取或修改。
- `已验证` 候选成功用例现断言每条向量都保存相同的 Embedding 2 identity；数量或 identity 不匹配用例断言候选文件不落盘、源 TM 字节不变。既有候选冲突、Provider 失败、TM 并发变化及来源漂移拒绝用例保持通过。
- `已验证` Gemini/Embedding/TM review/API runtime/RAG/protocol 合并回归 123 项通过；`.venv\Scripts\python.exe scripts\rebuild_tm_embeddings.py --help` 与 `.venv\Scripts\python.exe -m py_compile tests\test_tm_review.py` 通过。验证未触碰本机书籍数据或凭据，只使用 synthetic fixture 和 loopback。
- `已验证` 当前工作树完整非 E2E runner `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1223 项通过、9 项平台能力跳过、0 失败（128.251 秒）。
- `未验证` 未生成或切换真实候选，没有调用 Google endpoint；真实账户权限、Embedding 2 召回、Decision 排序质量、费用和延迟均未知。
- 下一步：按下方 Gemini G2 断点取得指定样本、数据 grant、endpoint 和预算批准；之后人工建立隔离 D1 development/held_out 标注集。Embedding 2 的指定试点则按候选生成、逐对审阅、召回比较、显式切换顺序执行，不覆盖源 TM 或旧 reviewed snapshot。

## 2026-11-25 最新增量：Gemini Decision 1 与 Embedding 2 集成复核

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。保留此前 tracked/untracked 工作；本增量只更新 `docs/development.md` 和本文档，没有改写代码、暂存、提交、重置或清理。受保护 freshness JSON 未读取或修改。
- `已复核` Decision 1 已接入 API 池独立配置和 RAG reviewed TM 重排；Embedding 2 已接入 RAG、TM 写入与章节对齐，批量独立 `Content` 并隔离旧向量身份。官方 Models API 路径维持 `/v1beta/models`，Interactions v1 维持 `/v1/interactions`；当前协议端点映射测试通过。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_tm_decision_evaluation tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_api_protocols tests.test_api_pool_probe -q`：116 项通过。仅为 Windows 本地/loopback 契约验证；没有访问真实 Google endpoint 或读取 profile/Key。
- `未验证` 没有经审核的 D1 项目 gold set、真实排序效果或 Embedding 召回数据；真实账户权限、模型身份、费用、延迟和配额未知。当前增量未改变实现，主要是复核和交接记录。
- 下一步：先由数据所有者明确可用于评测的样本、Google endpoint、`source_text`/`translation_text` grant 与预算；再由人工建立 development/held_out 集并预先约定门槛。Embedding 迁移继续采用隔离候选、召回比较、人工审核、显式切换；这些真实数据与接收条件到位前，不应声称质量提升或切换本机 TM。

## 2026-11-25 最新增量：G2 评测文档样例校正

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。工作树保留已有 API、CLI/TUI、D1/Embedding、测试和文档改动；本增量只修改 `docs/decision-ranking-evaluation.md` 与对应开发/交接记录。未暂存、提交、重置或清理；受保护 freshness JSON 未读取或修改。
- `已修复` held-out 合成示例原先同时声明 `not_requested` 与一次请求、耗时和费用，违反 evaluator 契约；现改为带有效分数、状态一致的 `uncertain` 样例。
- `已验证` 从文档提取 JSON 并调用当前 `tm_decision_evaluation.validate_dataset` 通过；`.venv\Scripts\python.exe -m unittest tests.test_tm_decision_evaluation -q`：11 项通过；`git diff --check` 通过。
- `未验证` 仍无经审核的真实 gold set，未发起真实 Decisions 请求；本修复只证明文档示例符合本地 schema，不产生项目质量证据。
- 下一步：依照下方 G2 数据/留出集断点，在数据所有者授权后建立 development/held_out 标注集并预先确定验收门槛；不得用合成示例替代项目标签。

## 2026-11-25 最新增量：翻译运行确认单独披露 Decision 接收端

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。工作树有既存的 API 池、CLI/TUI、D1/Embedding、测试和文档改动；本增量只调整 `/translation-run` 的外发摘要/确认提示、对应 CLI 断言和本检查点记录，修改 `translator_cli.py`、`tests/test_translator_cli.py` 及本文档。未暂存、提交、重置或清理；受保护 freshness JSON 未读取或修改。
- `已实现` 翻译运行外发摘要将 Gemini Decision 1 明确称为独立 Google Gemini API 接收端，并列明专用凭据、`source_text`/`translation_text` grant、当前原文及最多 8 条 reviewed TM 原译文的发送范围；`yes` 提示称生成接收端为本机已配置 Provider，并独立点名 Gemini Decision 1，不再暗示摘要逐项列出了生成 Provider 名称。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli -q`：107 项运行、1 项跳过、0 失败。当前工作树 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1222 项运行、9 项平台能力跳过、0 失败（126.893 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过（210.508 秒，退出码 0）。E2E 只访问 loopback mock；输出中的 content-filter 与段落数错误是预期负向 fixture。`py_compile`、变更 Markdown 的本地链接目标检查与 `git diff --check` 通过。
- 首次定向尝试暴露测试在输出流而非输入提示中检查确认文字；后续复核又发现原句声称“上文列出”Provider 但没有实际列出。测试现捕获 `input_fn` prompt 并验证收件方表述准确。
- `未验证` 没有读取用户 profile/Key、访问真实 endpoint 或发送书籍/TM 内容；真实服务能力与排序效果仍未验证。
- 下一步：继续 G2 gold set 的数据所有者授权、development/held_out 人工标注和预设验收门槛；当前目录未提供可代替人工标注的质量数据。授权与 gold set 就绪前不调用真实 Decisions endpoint、不校准阈值，也不将 D1 用于知识或译文审核门禁。Embedding 2 的旧 TM 向量仍须按隔离候选、检索比较、审核、显式切换的顺序处理。实现边界见上方 G2、profile v7、[Decision 接入](../development.md#2026-11-25-gemini-decision-1-与-embedding-2-接入)及[评测契约](../decision-ranking-evaluation.md)。

## 2026-11-25 最新断点：Gemini Decision G2 离线评测基础设施

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。工作区有此前 tracked/untracked 修改；本增量只修改 D1/RAG 观测、G2 evaluator/CLI/测试及相关状态文档。未暂存、提交、重置或清理；受保护的 freshness JSON 未读取或修改。
- `已实现` G2 输入升为 `translatorai.tm-decision-gold.v2`，记录匿名分数和 outcome，并要求每条有效结果与 experiment 中冻结的 `minimum_useful_score`/`minimum_score_margin` 一致。RAG 单次 `query_translation_memory` 可接收观测 callback；事件只含数字、候选索引、状态和耗时，不含输入文字或错误内容。新增 `--dev-policy MIN_SCORE:MARGIN` 只在 development 对捕获分数离线回放，报告明确标记 `development_only`，不输出 held_out 指标，不自动选策略。
- `已验证` evaluator 11 项、D1 observer + D1 adapter 8 项、RAG 39 项通过；涉及模块 `py_compile` 与 evaluator `--help` 通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1222 项运行、9 项平台能力跳过、0 失败（125.097 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过（211.238 秒，退出码 0；日志内负向 fixture 为预期拒绝）。7 份相关 Markdown 中 446 个本地链接目标存在。
- `未验证` 没有已审核的真实 gold set、真实 Decisions 请求或项目质量结果；没有触碰书籍正文、真实 profile/Key 或外部服务。实时模型身份/权限、排序质量、服务延迟和费用仍未知。
- 下一步：本增量本地代码、整仓单测、mock E2E、Markdown 目标检查和 `git diff --check` 均完成。由数据所有者确认本机样本范围、授权 endpoint 与预算，建立经人工审核并隔离 development/held_out 的 gold set；只在 development 比较预先指定策略，冻结后才对 held_out 做一次确认性评估。不得据合成测试宣称 D1 提升项目质量。命令、schema 和边界见[评测方案](../decision-ranking-evaluation.md)。

## 2026-11-25 最新断点：Windows Gemini Decision v7 TTY 生命周期

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。工作区存在既有 tracked/untracked 修改；本增量只扩展 `tests/run_windows_api_pool_tui_smoke.py` 并更新状态/计划/开发/交接文档，未暂存、提交、重置或清理。受保护 freshness JSON 未读取或修改。
- `已验证` Windows 键盘 TTY 四条路径：`--decision-binding` 首配并回读 v7 专用 binding；`--decision-reject` 拒绝两类 grant 后 profile 字节和原 API 凭据不变；`--decision-rotation` 清理旧 Decision credential ref 并保留主 API；`--decision-disable` 删除 Decision binding/凭据但保留 v7 profile、普通 API route/Key。
- `已验证` 各场景均未请求 endpoint。API 池单测 `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q` 为 101 项通过；harness `py_compile` 通过。整仓回归未在此 harness 增量后重跑；可复用的最近结果为 1207 项运行、9 项平台跳过及 7 项 mock E2E 通过。
- 一次停用 smoke 因按键批次过快落在默认“使用当前池”而被状态断言拒绝；逐项等待和输入后重跑通过。profile/vault 为临时合成状态，不触碰用户凭据。
- 下一步：Windows API 本地配置 W0–W4 和 Gemini Decision v7 TTY 生命周期已有交互证据。真实 API W5 仍需配置所有者批准的 endpoint、数据类别、合成输入和预算；D1 G2 排序评估仍需经审核的 TM gold set 与预先约定门槛，当前没有项目质量证据。K5 的真实 route/tokenizer/预算前置项继续见下方 Decision/K5.1 断点。

## 2026-11-25 最新断点：Windows Gemini Decision profile v7 配置 TTY

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。工作区已有 tracked/untracked 修改；本增量只扩展 `tests/run_windows_api_pool_tui_smoke.py` 并更新状态/计划/开发/交接文档，未暂存、提交、重置或清理。受保护 freshness JSON 未读取或修改。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --decision-binding` 经 Windows 键盘 TTY 配置并保存 Gemini Decision profile v7，回读 Decision model/protocol、两类 grants、来源证据和独立 credential reference；普通生成 API route 不变，profile 无 Key 明文，内存 vault 仍有两把隔离 synthetic Key。退出 API 菜单并拒绝继续到工作流，没有 endpoint 请求。
- `已验证` API 池专项 `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：101 项通过；harness `py_compile` 与文档更新后的 `git diff --check` 通过。本增量未改生产实现，整仓非 E2E/loopback E2E 未重跑；当前较新记录分别为 1207 项/9 项跳过和 7 项通过。
- 临时 profile/内存凭据为 harness 合成后端；未读取用户 profile、Credential Manager 或真实凭据，未访问网络/Provider。不能据此声称 Decision endpoint、账户权限或质量已验证。
- 下一步：Windows API 本地 W0–W4 与 Gemini Decision v7 向导路径已有验证。若继续 API，真实服务 W5 仍需配置所有者给出批准的 endpoint、允许发送的数据类别、合成请求与预算；若继续本地工作流，优先完善 K5 只读预算/来源预检，但 tokenizer、活动 route/grants 和预算仍待配置所有者核验。当前 K5.1 bundle 复验及其他 Decision/Embedding 边界见[开发记录](../development.md#2026-11-25-k51-source-and-bundle-revalidation)和[Decision 接入记录](../development.md#2026-11-25-gemini-decision-1-与-embedding-2-接入)。

## 2026-11-25 最新断点：Decision 多维度排序与 K5.1 输入复验

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。工作区有多处既有 tracked/untracked 修改；本轮只延续该工作树，没有暂存、提交、重置或清理。受保护 freshness JSON 未读取、修改或清理。
- `已修复` D1 请求现在按 Google SDK 示例传裸 `gemini-decision-1`。`gemini_decision.py` 对最多 8 条 reviewed TM 候选在同一共享输入请求中分别判断相关性和原译忠实度，共 16 个封闭问题；只有两项都答 yes、聚合概率至少 `0.8` 且比第二候选高至少 `0.15` 才提升到首位。其他情况保留 cosine 顺序。仅重排，不生成译文、不写入或批准 TM、不发布。
- `已实现` D1 当前使用 Gemini API / Google AI Studio 的 API-key client；没有自定义 endpoint、Google Cloud/Vertex 认证或 endpoint adapter。相关性与原译忠实度使用 Decisions API `noul` yes/no；`score` ordered rubric 尚未接入。当前 16 问题远低于官方公布的上限。
- `已实现` `/api` 向导可选维护独立 Decision binding、模型来源、`source_text`/`translation_text` grants 及专用 Key；首次启用生成可选 profile v7，普通生成 API 继续使用 v6。编辑普通 API 时保留 binding，显式停用时清理。Windows profile/credential/runtime/直接 CLI 激活有 synthetic vault 与子进程测试；没有读本机凭据。
- `已修复` Gemini Embedding 2 依官方 aggregation contract 按批传独立 `Content` 项，保留逐输入向量并减少 SDK HTTP 请求数。文档/查询任务前缀区分，身份为 `gemini-embedding-2-search-v1`；旧向量被隔离。本机 TM 没有重建或切换。测试及契约更正见[开发记录](../development.md#2026-11-25-gemini-embedding-2-batching-correction)。
- `已验证` 契约更正后的 Gemini/API/RAG 定向回归 322 项运行、1 项平台能力跳过；完整非 E2E 回归 1205 项运行、9 项平台能力跳过、0 失败；loopback mock E2E 7 项通过。Google SDK loopback 核对 `noul` 双问题判断、Embedding 2 Content 批次和失败回退；不证明真实服务或模型质量。最终命令/耗时见[开发验证记录](../development.md#2026-11-25-gemini-integrations-post-correction-verification)。
- `未验证` 未访问真实 Google endpoint、未使用真实 Key、未重建 TM。D1 准确率/误排率、真实 endpoint 和账户权限、Embedding 召回/维度、费用/配额/延迟均未验证；D1 阈值是保守工程门槛而非标注集校准。Embedding 批处理的服务端限制和实际吞吐尚未测量。
- `已验证` K5.1 现时复验：source manifest 356/356、edition manifest 532/532；HTML archive 与 AI/人读版重算均为 88/88 verified。真实绑定的 `source_checkpoint.raw-html-refresh-2026-11-17.json` 下，AI bundle 88 话 verified，bundle-set SHA `434b86a0...`、AI bundle SHA `173666f0...`。
- `已验证` 当前项目 `Knowledge/` 只有旧式 `Glossary.json`、`STORY_SUMMARY.md` 等材料；完整知识候选三件套、`Glossary_reviewed.json`、`STORY_SUMMARY_reviewed.json` 和 `Workflow/Runs/` 均不存在。旧格式知识与 synthetic TTY candidate 不能当作本书 reviewed 产物。
- `未验证` K5.2–K5.5 仍待与真实请求模型匹配的 tokenizer、context/output/message/safety/call 限值、费用预算，以及本机当前 route/allowlist 核验；未检查或输出 `.env`、私有 API profile、密钥或 Credential Manager。未进行真实 Provider 调用、全书知识生成/发布或首话翻译。
- 下一步：先由配置所有者提供/确认不含密钥的模型 ID、匹配 tokenizer 路径和来源、运行限值及预算，并在本机确认 route 与 `source_text`/`book_knowledge` 授权；然后运行只读 `/knowledge-plan`，通过后才生成、审核和发布当前 bundle 绑定知识，再执行受控首话试译。G1–G3 D1 服务/质量评测另需批准测试 endpoint、样本数据类别和预算；Embedding candidate 仍须独立比较及审核后才可切换。CLI 入口 `.venv\Scripts\python.exe run_translator.py`；无 Web 服务需要启动。
- D1 探索路线：先以人工标注 reviewed TM 集比较 cosine/D1 top-k、误提升率、延迟和费用；后续再评估知识证据 triage、固定译文 rubric 预警和复杂度路由。新增用途必须先补最小数据授权和恢复/审计绑定；D1 不能单独批准知识或发布译文。

## 2026-11-25 最新断点：Windows API TTY 空目录回退与 429

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。工作区有既有 tracked/untracked 修改，全部保留；未暂存、提交、重置或清理。受保护 freshness JSON 未读取或修改。
- 本增量只扩展 `tests/run_windows_api_pool_tui_smoke.py` 和同步事实/计划/交接文档，没有改生产代码。新增 `--loopback-catalog-empty-google`：空 Google catalog 后可离线输入并确认保存 synthetic model ID；新增 `--loopback-generation-429-google`：Interactions 返回 HTTP 429。
- `已验证` 空目录 TTY 只发一条 `GET /v1beta/models`，没有生成请求；新 model ID 保存成功，协议、职责、grant 和 Key 引用保持原值，profile 无 Key 明文。429 TTY 收到一条 HTTP 429、界面显示 `rate_limited`，仅发一条 `POST /v1/interactions`，没有重试；模型、协议、职责、grant、Key 引用和原 profile 字节保持不变。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe-google` 成功路径重跑通过；`.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool tests.test_pipeline_contracts -q`：292 项通过。最终 harness `py_compile` 和文档/差异检查通过。
- 三种 TTY 路径使用自动清理的临时 profile、进程内 synthetic vault 与仅绑定 `127.0.0.1` 的 mock；没有读取用户 profile/Key、枚举 Credential Manager、访问公网或真实 Provider。当前结论限于 Windows 本地交互和协议形状，不证明真实服务兼容、模型能力、来源、费用或质量。
- 下一步：Windows API W0–W4 本地配置/四协议/本地失败回退交互已有验证。真实 W5 需配置所有者提供批准的 endpoint、允许发送的数据类别、synthetic 请求和预算上限；Ubuntu TTY/Linux Secret Service 需对应环境。继续从[开发记录](../development.md#2026-11-25-windows-api-tty-空目录回退与-429-边界)和[API 阶段计划](../model-provider-configuration-plan.md#2026-11-25-windows-api-池四协议与-interactions-版本复验)接续。

## 2026-11-25 最新断点：Windows 四协议 W4 loopback TTY

- 当前工作区基线为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；既有 tracked/untracked 修改保留，没有暂存、提交、重置或清理，受保护 freshness JSON 未读取或修改。
- `已验证` Windows TTY API 管理菜单对 Chat Completions、Responses、Anthropic Messages、Google Gemini Interactions 分别执行了模型目录查询、Down/Enter 选择 synthetic model、确认保存和一次合成生成。命令：`--loopback-probe`、`--loopback-probe-responses`、`--loopback-probe-anthropic`、`--loopback-probe-google`。
- 各场景只向 harness 的 `127.0.0.1` mock 发出一条 catalog GET 和一条 generation POST；断言 URL、协议认证、payload、选中 model ID 和保存的 route。Anthropic 检查 `x-api-key`/`anthropic-version: 2026-10-21`；Google 检查 `/v1beta/models` 与稳定 `/v1/interactions`。使用临时 profile 和进程内内存 vault，未访问真实 Credential Manager、用户 profile、公网或 Provider。
- 路径、请求细节和限制见[开发记录](../development.md#2026-11-25-windows-api-四协议-w4-loopback-tty-验收)。四协议 adapter 定向回归为 292 项通过；W4 本地配置/探测交互已验证，W5 真实 endpoint/Provider、Ubuntu TTY/Linux Secret Service 仍未验证。
- 下一步：继续总计划中的其他 Windows CLI/TUI 工作流；不得将 loopback 或 synthetic 结果表述为真实供应商服务可用。进入 W5 前需配置所有者批准 endpoint、数据类别、请求内容和预算。

## 2026-11-25 最新断点：Windows TTY 四协议配置保存与回读

- 当前工作区基线仍为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；保留既有 tracked/untracked 修改，未暂存、提交、重置或清理。受保护 freshness JSON 未读取或修改。
- `已验证` Windows TTY harness 已用 `--new-profile`、`--new-profile-responses`、`--new-profile-anthropic`、`--new-profile-google` 分别创建并保存 Chat Completions、Responses、Anthropic Messages、Google Gemini Interactions profile；每次均回读 schema v6 的协议、初译职责路由、grant 和 synthetic 凭据引用，确认 Key 不在 profile 明文中。
- 四个 smoke 均选择不联网保存，使用临时 profile 与进程内内存凭据后端；没有访问 Credential Manager、endpoint、公网或真实 Provider。协议请求/响应和 pipeline 路由另由 292 项定向测试覆盖。
- 路径详情见[开发与验证](../development.md#2026-11-25-windows-api-四协议-tty-配置保存与回读复验)；总体 API 阶段见[模型与 API 配置方案](../model-provider-configuration-plan.md)。`W4` 本地协议配置与交互已具备验证；`W5` 真实 Provider/endpoint、Ubuntu TTY/Linux Secret Service 和费用/模型能力仍未验证。
- 下一步：继续统一 CLI/TUI 的其他 Windows 工作流；不得将 synthetic TTY 和协议契约结果表述为真实 Provider 已连通。若启动 W5，需配置所有者批准 endpoint、数据类别、synthetic 输入及预算。

## 2026-11-25 最新断点：Windows 知识候选双摘要与四协议能力门禁

- 基线仍为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。工作区此前已有大量未提交 tracked/untracked 修改；本增量未暂存、提交、重置或清理，受保护 freshness JSON 未读取或修改。
- `已修复` `pipeline.get_chapter_specs` 与 `scripts/align_chapters.py` 不再把 AI edition 文件摘要同 raw normalized-source manifest 摘要比较。`ChapterSpec.raw_source_sha256` 来自归档 manifest，`ChapterSpec.source_edition_sha256` 来自 chapter map；旧 AI `source_sha256` 映射仍可读。
- `已实现` `scripts/auto_extract_knowledge.py` 将两种摘要写入知识 provenance；`scripts/validate_knowledge_provenance.py`、`scripts/apply_knowledge_review.py`、`story_summary_review.py` 与摘要发布核验/保留各自的原始来源与 AI edition 绑定。能力登记和知识计划现在接受共享协议白名单中的四协议。
- `已修复` 全书知识审核从 bundle 建立的 `source_input_map` 曾遗漏双摘要；现 raw/edition digest 都随 verified bundle 传入，避免新 provenance 被误报过期。Anthropic `2026-10-21` Messages adapter 不再发送不受支持的 `temperature`/`top_p`；过期诊断测试改用真正未知的协议值。
- `已验证` 知识来源/抽取/审核定向回归 312 项通过；bundle 端到端抽取、审核及双摘要回归 15 项通过；四协议、诊断、能力和知识计划组合 66 项通过；Anthropic 请求契约 15 项通过。最终全仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1189 项运行、9 项平台能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项 mock E2E 通过、0 失败。
- `已验证` Windows `.venv\Scripts\python.exe tests\run_windows_knowledge_generation_tui_smoke.py` 通过统一 CLI、只读预算预检、独立 Provider 确认和一次 loopback 生成；candidate 记录 raw/edition 双摘要、完成状态、无 Key 泄露且来源树不变，输出仍待审核。
- 失败处理已验证：前置输入错误的合成 smoke 在预检前退出且未发送请求；其工作区保留于 `%LOCALAPPDATA%\Temp\translatorai-knowledge-generation-tty-ali3sxbd`。不要将它当作可恢复候选运行；成功 smoke 使用了另一份全新临时目录和唯一 run ID。
- 一般抽取错误提示现要求在重试前检查 candidate run record、request intent、checkpoint 和 Provider log；不会输出异常类型/文本。Bounded CLI 的早期绑定检查不重复解析 tokenizer，执行路径仍保留完整 tokenizer 检查与请求边界能力复核。
- `未验证` 未请求真实 Provider、未访问公网；Ubuntu TTY/Linux Secret Service、真实模型能力、渠道端点兼容、费用和翻译质量仍未知。知识候选 TTY 使用 loopback Chat；四协议 adapter 的契约测试不代表四个真实服务均连通。
- 下一步：Windows API 配置 W0–W4 与四协议本地路径已具备代码、单测、loopback 和 TTY 证据；继续处理其他统一 CLI/TUI 业务分支。若进入 W5，需配置所有者明确批准 endpoint、数据类别、合成请求和预算。整体阶段路线见[统一 CLI/TUI 计划](../unified-interactive-cli-plan.md)、[API 配置计划](../model-provider-configuration-plan.md)与[开发记录](../development.md#2026-11-25-最终集成回归与协议兼容修复)。

## 2026-11-25 最新断点：Windows API 四协议配置和适配

- 当前工作树基线仍为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。存在多处既有 tracked/untracked 修改；本轮只追加 API 协议适配、相应测试和事实文档，没有暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已实现` API pool 与运行时已接通 Chat Completions、Responses、Anthropic Messages、Google Gemini Interactions。schema v6 保存协议；v1–v5 显式迁移仍默认 Chat。新增 API 的键盘 TUI 可选择协议；W4 模型目录与一次合成生成按 route.protocol 选择 adapter。Google 默认生成使用稳定版 `/v1/interactions`，模型目录使用 `/v1beta/models`，明确 `/v1beta` 生成配置保留 beta。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool tests.test_pipeline_contracts -q`：当前工作树 292 项通过。Windows TTY 已分别运行 `--new-profile`、`--new-profile-responses`、`--new-profile-anthropic`、`--new-profile-google`，保存并回读四种协议的临时 v6 profile。相关 py_compile 和 `scripts\configure_api_pool.py --help` 通过。
- 协议客户端范围是文本请求/响应与结构化 JSON；不支持 streaming、工具调用、多模态输入/输出或事件流。Responses、Anthropic、Google 的真实 endpoint 与模型能力未验证；非 Chat REST 调用不做默认重试。没有接触用户 profile/Key、真实 Provider 或公网。
- 下一步：若继续扩大 API 协议阶段，先在配置所有者批准的 synthetic endpoint/模型/预算下逐 adapter 运行真实连通验收，并按实际供应商方言修正；随后补跨平台运行。统一 CLI 其他领域、真实翻译质量、Linux D-Bus/Ubuntu TTY 和部署仍是后续范围。无须启动 Web 服务。

## 2026-11-24 最新断点：API 来源默认 unknown 与 Windows TTY 复验

- 本检查点记录四协议接入前的来源默认值阶段；协议现状和最近验证以本文顶部检查点为准。
- 基线仍为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；工作区已有的 API/CLI/知识流程修改均保留，受保护 freshness JSON 未读取或修改。未暂存、提交、回滚或清理。
- `已实现` 首次配置和保存池新增 API 只询问 API 标识、Base URL、当前支持的生成协议（自动采用）、模型 ID、角色和数据类别授权、Key；不询问模型生产方来源。新来源字段为 `unknown`，来源资料可在 API 管理中单独登记；高暴露调用仍失败关闭，授权也仍须逐类别确认。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：95 项运行、0 失败。Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile` 和 `--add-api` 均通过，核对了职责选择、来源 `unknown`、grant、隔离 profile/凭据保存；两条流程没有来源输入提示，未调用公网/真实 Provider。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-save-profile`：从统一主菜单通过 Windows 默认键盘 TUI 保存 schema v6 隔离 profile，再继续并退出工作流菜单；Harness 从 Windows Credential Manager 回读随机 synthetic Key，确认 profile 无 Key 明文且临时数据已清理。该流程没有 endpoint 请求或来源声明提示。
- `已验证` API/CLI 定向组合 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_windows_api_translation_smoke tests.test_embedding_provider_unit -q`：302 项运行、4 项跳过、0 失败（20.027 秒）。相关源码/测试/harness `py_compile` 与 `git diff --check` 通过；整仓回归未在此增量后运行。
- W5 真实服务、Ubuntu TTY/Linux Secret Service 仍未验证。Windows synthetic 凭据测试使用随机隔离 target，未枚举或读取现存凭据；未请求 endpoint 或调用真实 Provider。
- `已验证` API/CLI 定向组合 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_windows_api_translation_smoke tests.test_embedding_provider_unit -q`：302 项运行、4 项跳过、0 失败（20.027 秒）。相关源码/测试/harness `py_compile` 与 `git diff --check` 通过；整仓回归未在此增量后运行。
- 下一步：按[统一交互计划](../unified-interactive-cli-plan.md)继续总项目其他 Windows TTY 路径。整仓最近一次 1165 项/9 项跳过是本增量前快照；真实 Provider 需配置所有者另行批准 endpoint、类别、合成输入和预算。

## 2026-11-24 当前优先级：Windows API 本地闭环已验收；W5 等待授权

- 用户当前指定优先落地 API 配置，并优先 Windows。核对引用会话后，API 配置目标是保留必要配置字段，可靠信息自动派生，并以方向键选择 API 绑定职责；旧计划不可覆盖当前代码事实。
- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2；存在既有 tracked/untracked 修改，本次均保留。没有暂存、提交、回滚或清理，受保护 freshness JSON 未读取或修改。
- Windows W0–W4 本地 API 配置已实现并有 TTY/loopback 与单测证据：统一 `/api`、schema v6 和显式迁移、API/职责/备用管理、授权与来源边界、凭据生命周期、只读诊断、非秘密能力登记、显式 loopback 模型目录/Chat 探测、保存与临时 profile 的翻译调用闭环。唯一生成协议 `openai-compatible-chat` 会自动采用；来源声明和数据授权属于不能自动推断/代替用户同意的项目。
- `已验证` 本次当前工作树 API/CLI/TUI/embedding 定向回归 302 项运行、4 项跳过、0 失败（20.442 秒）；Windows Credential Manager 合成 Key 往返专项 2 项通过。Windows TTY 本次重新实走 `--new-profile`：双 API 创建、Down/Enter 选择职责、确认 grants、隐藏 Key 输入并保存隔离 profile；另复跑统一入口保存 profile（synthetic Credential Manager Key 回读并清理）及 loopback 模型目录/单次 Chat。已有未保存 API 配置 → 合成翻译/审核/发布 → `/epub-candidate` 全链结果见[开发记录](../development.md#2026-11-24-windows-临时-api-配置到审核发布与-epub-候选-tty-闭环)。没有读取用户 profile/Key、枚举其他 Credential Manager 条目或访问公网/真实 Provider。
- 本次续验再次通过 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_windows_api_translation_smoke tests.test_embedding_provider_unit -q`（302 项，4 项跳过）。在 Windows 伪终端实走 `--new-profile` 双 API 配置、`--unified-keyboard-save-profile` 统一菜单保存，以及 `--loopback-probe` 模型目录/一次 Chat，均通过；loopback 仅绑定 `127.0.0.1`。这些交互 harness 必须在 TTY/伪终端运行；无 TTY 时首个提示读到 EOF 并退出是预期行为，不作为向导回归。该复验没有访问真实 Provider。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-temporary-probe`：默认 Windows 键盘 TUI 从统一主菜单进入 API 向导，完成职责/grant、loopback 单次 Chat、拒绝保存、进入工作流菜单并退出内外两层 TUI；唯一请求为固定 synthetic payload，未留下 profile/capability registry。完整 API 集成记录见[开发记录](../development.md#2026-11-24-windows-临时-api-配置到审核发布与-epub-候选-tty-闭环)。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-save-profile`：默认键盘入口完成 API 配置、schema v6 保存、synthetic Credential Manager Key 回读并退出工作流菜单；profile 无 Key 明文，随机凭据与临时文件已清理。没有执行 endpoint 探测；W5 仍待明确真实服务授权。
- synthetic review labels/checks 不是人类语义审核；EPUB sidecar 是 `candidate`/`not_evaluated`，`epubcheck` 未运行，也不代表可发行。API 配置到本地流程使用临时目录和合成 Key；loopback 服务只绑定 `127.0.0.1`。
- `未验证` W5 真实 profile/endpoint/Provider、服务兼容/身份/能力/费用/政策，以及 Ubuntu TTY/Linux Secret Service。W5 需要配置所有者明确提供批准的 endpoint、允许发送的数据类别、合成请求内容和预算上限；不能根据现有配置或旧方案推断授权。
- `已验证` Windows line-mode TTY 连续执行本地 `/source-import` 与 `/source-check`，随后另以隔离 synthetic v2 catalog 实走 `/editions-prepare` → `/editions-check`：归档 raw 与 source manifest 保持不变，双版本 manifest/hash 和 1 话 AI/人读输出复核通过；详细命令见[开发记录](../development.md#2026-11-24-windows-双版本准备与校验统一-cli-tty)。
- `已验证` 本轮补齐本地 TM 审核与发布 TTY 路径：`/tm-review-prepare` 创建全 pending 回执，经隔离 synthetic pair decisions 后，`/tm-publish-reviewed` 发布只含获批 pair 的 snapshot。首次执行暴露回执按错误目录解析的问题，已修复并由 CLI 单测与 Windows TTY 复验；细节见[开发记录](../development.md#2026-11-24-windows-tm-审核发布-tty-闭环)。
- `已验证` Windows synthetic 知识概要审核路径：`/knowledge-review-prepare` 生成 pending 回执，经 harness 核对候选摘要绑定并写入 synthetic approval 后，`/knowledge-publish` 发布来源核验通过的 reviewed summary bundle。没有调用 Provider；这不是人类语义审核。详见[开发记录](../development.md#2026-11-24-windows-知识概要审核发布-tty-闭环)。
- 本轮概要/CLI/来源定向测试 176 项运行、1 项跳过、0 失败，真实 Windows TTY smoke 通过；整仓非 E2E 未在此增量后重跑。
- 最新完整验证已在 TM 与知识概要交互增量后完成：`.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1165 项运行、9 项跳过、0 失败（132.921 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项通过、0 失败（222.199 秒，loopback mock）。两个新增 Windows TTY smoke 及其定向回归也通过，详见对应开发记录。
- 下一步：Windows API 向导 W0–W4、统一入口、本地 TM 和概要审核发布路径已有实现与验收证据。继续核验知识候选/术语表等仍未覆盖的 Windows TTY 分支；W5 真实服务需配置所有者明确提供获准 endpoint、允许发送的数据类别、合成请求内容和预算上限，不能据现有配置推断授权。Ubuntu TTY/Linux Secret Service 另需 Ubuntu/Linux 环境；无须启动 Web 服务。

- 历史快照：本断点早期完整非 E2E 回归为 1165 项运行、9 项跳过、0 失败（127.743 秒）；当前更新结果见上方“最新完整验证”。

## 2026-11-24 当前断点：Windows metadata M0–M4 synthetic TTY 成功路径

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；保留既有 tracked/untracked API、CLI、知识流程和文档修改。本增量修改 `translator_cli.py`、`tests/test_translator_cli.py`、`tests/run_windows_metadata_tui_smoke.py` 与相关状态文档；未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已修复` M4 catalog 提示说明其为译文输入根目录下的正斜杠相对路径；CLI 在继续提问前用项目现有 `resolve_relative_path` 和 `open_regular_file` 校验存在、范围和普通文件类型。绝对路径不触发确认或子进程。底层 builder 仍会复验。
- `已修复` TTY harness 的 EPUB 章节 `source_version_id` 改为从当前合成 `source_manifest.json` 中读取 episode 101 的 normalized source version；此前误用了 metadata plan 字段版本而被 EPUB builder 正确拒绝。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_metadata_translation -q`：143 项运行、1 项跳过、0 失败；Windows TTY `.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py --synthetic-approved-review-epub` 退出码 0。该 TTY 实走 M1 导入、M2 pending template 与 synthetic finalize、M3 artifact publish、M4 Pandoc 3.9.0.2 EPUB candidate 构建；Harness 校验 8-field lineage、1 章输出、sidecar/hash、ZIP/container/spine 结构和输入 catalog 不变/临时 overlay 清理。
- 审核决定由 harness 写入 synthetic fixture，不能视为人工语义审核或真实项目批准。`epubcheck` 未运行，Notion/阅读器 consumer、真实项目数据、真实 Provider、用户凭据、Ubuntu/Linux TTY 和部署均未验收。
- 下一步：按统一计划继续其他尚未覆盖的 Windows CLI/TUI 本地路径；优先选择不要求真实用户数据/Provider 的可验证分支。真实外部服务和真实语义审核保持关闭，除非配置所有者明确提供授权、允许的数据类别、合成请求与预算。

## 2026-11-24 当前断点：Windows API 保存配置 TTY 已复验

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区保留既有 tracked/untracked API、CLI、知识流程和文档修改；受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。未暂存、提交、回滚或清理。
- 当前 Windows 本地范围：统一入口 `/api`、schema v6 profile/显式迁移、来源/授权/Key 生命周期、职责与备用、诊断/能力登记/W4 显式 loopback 探测均有实现；API 池专项 95 项通过。来源元数据是配置者声明；首次配置及新增 API 默认保存 `unknown`，不从 model ID、endpoint 或协议推断；有可信证据时可在管理菜单单独登记。unknown 不推断且高暴露路径仍失败关闭。向导和 profile 保存边界拒绝常见凭据样式的来源字段输入。目前唯一生成协议是 `openai-compatible-chat`。
- `已验证` Windows TTY 新增 API 场景 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --add-api`：隔离 profile 中添加 `new`，没有来源声明输入提示，来源保存为 `unknown`，绑定知识抽取，单独授权 `book_knowledge`/`source_text`，保存后核对 profile 与 memory vault；无 endpoint probe/网络，profile 不含 Key 明文。
- `已验证` 本轮 API/CLI/embedding 定向命令增加 `tests.test_windows_api_translation_smoke` 后为 298 项运行、4 项跳过、0 失败。此前整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1160 项运行、9 项跳过、0 失败（120.961 秒）；本轮未重跑整仓。生产源码及相关 harness `py_compile` 通过。
- `已验证` 本轮重新完成 Windows 真实 TTY synthetic 配置到翻译闭环，最新记录见[开发与验证](../development.md#2026-11-24-windows-api-到翻译-synthetic-tty-复验)：从统一 `/api` 配置且不保存 profile，继续到工作流菜单并运行 `/translation-run`，实际发出 4 个 loopback Chat 阶段和 1 个 embedding 请求，生成 `review_pending` 草稿、更新隔离 TM、未发布。计划、知识、审核输入由 harness 构造的 synthetic fixture 提供，不代表人工语义审核。此前未完成重跑仍作为历史故障记录，但已被本次成功复验取代；提示已修复为显示输出目录并明确退出两层菜单的步骤。
- Windows Credential Manager 两项 synthetic round-trip 通过：仅使用随机 target 和临时 profile，`finally` 清理，未枚举或读取其他凭据。最新命令及边界见[开发与验证](../development.md#2026-11-24-windows-api-到翻译-synthetic-tty-复验)。
- `已验证` 保存 profile 的完整 Windows TTY 已通过：`.venv\Scripts\python.exe tests\run_windows_temporary_api_translation_tui_smoke.py --save-profile`。从统一 `/api` 创建隔离 v6 profile，保存 synthetic Chat/embedding 凭据并回读路由、职责、grants 和 Key；统一 `/translation-run` 实际发出 4 个 Chat 与 1 个 embedding loopback 请求，生成 `review_pending` 草稿、更新隔离 TM、未发布。结束时只清理隔离 profile 引用的随机 synthetic Credential Manager 条目，并移除整个临时工作区。审核输入是 harness fixture，不代表人工语义审核。
- 同一增量重跑 API/CLI/embedding 定向组合为 298 项运行、4 项跳过、0 失败；相关 Python 编译、`git diff --check` 和临时工作区移除检查通过。整仓非 E2E 本轮未重跑；1160 项/9 项跳过仍是此前结果。
- 下一步：Windows 本地 API W0–W4 的保存/不保存 profile 交互路径均有当前 TTY 证据。按[统一 CLI/TUI 计划](../unified-interactive-cli-plan.md)继续其他 Windows 业务入口的验收与缺口修复；真实用户 profile、endpoint/Provider、Ubuntu TTY 和 Linux Secret Service 保持未验证，须配置所有者与对应环境单独批准。不要把 synthetic fixture 结果说成人审或真实服务验收。无须启动 Web 服务。

## 2026-11-24 已通过：Windows 临时 API 翻译 TTY 闭环

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区已有多项 API/CLI/知识流程修改和受保护的未跟踪 freshness JSON；本增量只修改 `scripts/configure_api_pool.py`、`tests/test_api_pool.py`、新增的 `tests/run_windows_temporary_api_translation_tui_smoke.py` 和相关 Markdown。未暂存、提交、回滚或清理；受保护 JSON 未读取或修改。
- `已实现` 首次 API 向导为每个活动生成 API 收集模型来源类别；`unknown` 是默认值，向导要求填写可信来源依据且不根据 model ID、Base URL 或 HTTP 响应推断来源。类别、生产方、依据和核验日期仍是配置者声明，系统不认证其真实性。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：94 项通过；`.venv\Scripts\python.exe -m py_compile scripts\configure_api_pool.py tests\run_windows_temporary_api_translation_tui_smoke.py` 通过。
- 本增量后未重跑 API/CLI 合并回归或整仓非 E2E 回归；此前记录的 295 项 API/CLI/embedding 与 1158 项整仓计数是较早复验结果，不代表本增量后的计数。
- `已验证` Windows TTY `.venv\Scripts\python.exe tests\run_windows_temporary_api_translation_tui_smoke.py`：由统一 `/api` 创建本会话临时配置，明确同意将 synthetic source text 用于指定 loopback API，随后实际执行 4 个翻译 Chat 阶段和 1 个 embedding 请求。Harness 校验 Authorization、模型 ID、各阶段 prompt、synthetic source、`review_pending` 草稿、TM 更新和未发布状态；用户选择不保存 profile，且没有创建 capability registry。
- 数据、计划、review fixture、LOCALAPPDATA 与 profile/vault 均隔离在临时目录/桩中；loopback 服务只绑定 `127.0.0.1`。没有读取用户 profile/Key、枚举现存 Credential Manager 条目或访问公网/真实 Provider。synthetic plan/review fixture 不证明人类语义审核；测试也没有发布译文。
- API 配置 Windows 本地 W0–W4 与这条临时配置到业务调用路径现有合成 TTY 证据；W5 仍未完成：真实 profile/endpoint/模型身份与服务政策/费用、人工译文验收、Ubuntu TTY 和 Linux Secret Service 尚无证据。不要把 loopback 结果表述为真实 Provider 可用。
- 下一步：在配置所有者提供批准的 endpoint、数据类别、合成输入和费用预算后，才能单独触发真实 endpoint 验收；Linux 项需 Ubuntu/D-Bus 环境。Windows API 本地交互阶段可视为已覆盖，随后按总计划继续统一 CLI 的其他工作流验收。入口 `.venv\Scripts\python.exe run_translator.py`；向导从 `/api` 进入；无需启动 Web 服务。

## 2026-11-24 当前断点：Windows 统一 API 临时会话 TTY

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；保留既有 tracked/untracked 修改，受保护 freshness JSON 未读取或修改。本次只扩展 API TTY smoke harness 并同步文档，没有改生产代码或暂存/提交。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-temporary-probe`：真实 Windows TTY 从统一 `/api` 配置一个 loopback API，执行一次固定合成 Chat，选择不保存 profile 后继续进入工作流菜单并退出。Harness 确认只有一个 `POST /v1/chat/completions` 到 `127.0.0.1`，Key/model/prompt/max_tokens 符合预期，临时 profile 和 capability registry 均未创建；子进程 proxy 环境变量已移除。
- `已验证` Windows Credential Manager 原生往返两项通过：`.venv\Scripts\python.exe -m unittest tests.test_api_pool.PoolTests.test_windows_credential_round_trip_with_synthetic_key tests.test_api_pool.PoolTests.test_persisted_profile_round_trip_with_windows_store -v`。使用唯一随机 synthetic target、临时 profile 并在 `finally` 清理；无现有凭据枚举或读取。
- `已验证` Windows 统一 line-mode CLI TTY synthetic 计划链：`.venv\Scripts\python.exe tests\run_windows_translation_plan_tui_smoke.py`；CLI/计划领域测试 143 项运行、1 项跳过、0 失败。它覆盖计划、pending 双版本审核模板与精确 SHA 绑定回执，不是人工审核或真实作品验收。
- `已验证` API/CLI 定向 295 项运行、4 项跳过、0 失败；正式非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1158 项运行、9 项跳过、0 失败（122.493 秒）；harness `py_compile` 与 `git diff --check` 通过。
- 边界：loopback TTY 的 Key 是合成值，只在临时配置子进程内存和 localhost 请求中出现；未保存到 profile/vault，没有读取用户 profile/Key、枚举现有凭据或访问真实 Provider。该结果不验证真实服务政策、模型身份/能力或费用。
- 下一步：Windows API 配置 W0–W4 本地阶段已有 unified dispatch、管理生命周期、Credential Manager synthetic round-trip 与临时会话证据；W5 仍需配置所有者批准的真实 profile/endpoint/预算及 Ubuntu/Linux Secret Service 环境。然后按总计划继续补齐 Windows 其他 CLI 工作流的端到端交互验收；当前 TTY 空缺主要是 metadata M1–M4、真实 run 审核/发布等路径。无须启动 Web 服务。

## 2026-11-24 当前断点：Windows API 本地配置生命周期完成

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；工作区既有 API、CLI、知识流程和文档修改均保留。本续接补充 Windows API 管理生命周期 TTY 证据，并同步模型 ID 校验及其测试/文档；未暂存、提交、回滚或清理，受保护 freshness JSON 未读取或修改。
- `已修复` `scripts/configure_api_pool.py`、`api_pool_store.py`、`api_pool.py`、`api_pool_probe.py`、`model_capability_store.py` 和 `embedding_provider.py` 的模型 ID 边界已对齐：1–256 字符、无首尾空格、拒绝 ASCII 控制字符和 `DEL`。包括直接环境路由在内的非法值不会写凭据、写 profile 或发请求。
- `已验证` API/CLI/embedding 定向组合 294 项运行、3 项跳过、0 失败；无 PTY 整仓非 E2E 1158 项运行、9 项跳过、0 失败；相关 `py_compile` 与 `git diff --check` 通过。有效命令和完整记录见[开发与验证](../development.md#2026-11-24-windows-api-模型-id-校验一致性)。
- `已验证` Windows TTY 隔离场景集合现覆盖 `--new-profile`、`--migrate-v5`、`--endpoint-edit`、`--remove-api`、`--clear-all`、`--loopback-probe`、`--capabilities`、`--capabilities-line-mode`。本次续验实走 endpoint 新授权与 Key 轮换、移除 API 后六项职责重绑及 grant 确认、滚动菜单全池 `CLEAR`；各场景使用临时 profile/内存凭据，loopback 服务只绑定 `127.0.0.1`。
- Windows 本地 API 配置 W0–W4 可复跑路径现已有代码、定向测试和上述 TTY 证据。`已验证` 当前 API/CLI/embedding 定向组合 294 项运行、3 项跳过、0 失败；无 PTY 整仓非 E2E 1158 项运行、9 项跳过、0 失败。结果与命令见[开发与验证](../development.md#2026-11-24-windows-api-管理生命周期-tty-补验)。
- `未验证` 没有读取真实 profile/Key、枚举 Credential Manager 或访问真实 endpoint/Provider；W5 真实服务、Linux Secret Service、Ubuntu TTY 和 hosted CI 仍待批准环境。
- 下一步：Windows 本地 W0–W4 配置交互验收已完成；不自行进入真实 Provider。W5 需配置所有者在批准环境审阅 endpoint、数据授权、合成输入与预算后执行；跨平台项需 Ubuntu/Linux 环境。统一 CLI 其他非 API 工作流入口仍可按总计划继续。

## 2026-11-24 当前断点：P0 本地只读契约与 K5 合成闭环

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；既有 dirty changes 保留。此增量只运行合成/本地测试并更新开发、状态、路线图和 handoff 文档；没有代码变更、暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已验证` P0/K5 定向命令 `.venv\Scripts\python.exe -m unittest tests.test_book_bundles.BookBundleTests.test_knowledge_extraction_plan_uses_verified_current_bundle tests.test_book_bundles.BookBundleTests.test_verified_bundle_knowledge_generation_review_and_publication tests.test_api_pool_diagnostics tests.test_model_capability_store tests.test_model_capability_ui tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_execution tests.test_knowledge_ai_review tests.test_knowledge_provenance_audit tests.test_translator_cli -q`：185 项运行、1 项跳过、0 失败。仅使用临时目录、synthetic source/bundle、mock Provider client 与 synthetic review receipts。
- 该闭环证明本地结构、来源绑定、预算预检和发布门禁可按合成路径运行；不证明候选完整性、reviewer 独立性、语义质量、真实 profile/vault、服务商兼容或费用。
- `未验证` P0 外部检查仍由配置所有者在本机完成：profile/vault、实际 request model 和来源证据、活动 route/allowlist、实际匹配 tokenizer/context/output/message/call limits 与预算。未读取私有配置/Key或受保护 JSON，未访问 Provider。P1 真实知识候选、P2 真实审核/发布和 P3 首话试译保持未开始。
- 下一步：保持真实 Provider 阶段关闭，直到配置所有者本机核验前置项；本地后端/CLI 工作可继续，但不得用该合成结果伪报 P0 真实准备通过。路线依据见[审计 P0–P4](../audits/2026-11-23-workflow-roadmap-review.md#后续实施路线)。无需启动 Web 服务。

## 2026-11-24 当前断点：Windows API 角色候选约束

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。工作区原有 API/CLI/知识流程修改均保留；本增量只改 `scripts/configure_api_pool.py`、`tests/test_api_pool.py` 和状态/计划/交接 Markdown。未暂存、提交、回滚或清理；受保护 freshness JSON 未读取或修改。
- `已修复` 初始向导、添加 API、职责重分配和 API 移除重绑共用路由候选约束：终审必须与初译、校对/返工的 endpoint-model identity 不同；备用不与任一已选主职责共用；移除路径替代初译/校对时不会选用仍保留的终审模型。用户取消或无可行候选时保留原设置。另修复已保存角色重分配提示引用未定义 `title` 导致的 `NameError`。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：89 项通过；API/CLI/TUI 定向组合：288 项运行、4 项跳过、0 失败；整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1152 项运行、9 项跳过、0 失败（119.727 秒）。相关 `py_compile`、API 向导 `--help`、`git diff --check` 通过。组合命令和测试意图见[开发记录](../development.md#2026-11-24-windows-api-角色候选约束)。
- `未验证` 本轮没有读取用户 profile/Key、枚举 Credential Manager、访问公网或真实 Provider；W5 真实 profile/endpoint、Ubuntu Python 3.14 TTY、Linux Secret Service 和 dirty-worktree hosted CI 仍未验收。已有 Windows W4 loopback/TTY smoke 证据见下方旧断点，不能替代真实 Provider 验收。
- 下一步：继续 Windows API 向导本地剩余交互边界；需要真实 endpoint、profile 或 Linux 环境的工作须待配置所有者提供批准环境，并隔离 synthetic 凭据/profile 后再验证。无需启动 Web 服务。

## 2026-11-24 当前断点：Windows API W4 loopback probe TTY

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；本轮只修改 `tests/run_windows_api_pool_tui_smoke.py` 与验收文档，既有 dirty changes 均保留。未暂存、提交、回滚或清理；受保护 freshness JSON 未读取/修改。
- `已验证` 新增 `--loopback-probe` 场景，通过 Windows TTY 实走已保存合成 profile 的模型目录查询、方向键选择 model ID、确认持久化、单次 Chat 合成请求及正常返回。Harness loopback server 仅绑定 `127.0.0.1`，profile 和进程内 vault 均使用 synthetic 数据。
- `已验证` Harness 断言只有一条 `GET /v1/models` 与一条 `POST /v1/chat/completions`；Key 只出现在 Authorization header，Chat 使用所选 `synthetic-selected-model`、固定合成 prompt、`max_tokens=4`；profile 持久化 model ID 但不含 Key，vault 保留 Key。无代理转发、公网/用户 profile/Credential Manager/真实 Provider 访问。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool -q`：105 项通过；harness `py_compile` 通过；实际 TTY 命令 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe` 退出码 0。
- `已验证` 该增量后整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1147 项运行、9 项跳过、0 失败（126.255 秒）；`git diff --check` 通过。
- 真实 endpoint/服务政策/费用/模型能力仍未验证；W5 Ubuntu Python 3.14 TTY、Linux Secret Service 与 hosted CI 仍未完成。下一步若无配置所有者批准与合成请求预算，不访问真实服务；继续本地 API/CLI 回归及其他本地 CLI/TUI 缺口。

## 2026-11-24 当前断点：Windows synthetic metadata M0 TTY

- `已验证` 新增 `tests/run_windows_metadata_tui_smoke.py`：隔离临时 source root、两话 synthetic 输入、human/AI editions、verified bundle、plans 和 `LOCALAPPDATA`；Windows 默认键盘 TUI 过滤选择 `metadata-prepare` 并实走参数、影响摘要、明确确认及 create-only 创建。
- `已验证` M0 计划校验为 8 个 pending 字段、`episode_body_included=false`、`provider_calls_made=0`；加载验证器复核计划结构，正文哨兵未出现在计划字节中。运行命令：`.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py`（必须使用可交互 TTY）；`--line-mode` 可指定编号菜单。
- `已验证` 本轮 API/CLI/selector/凭据/探测/运行时回归 271 项运行、4 项跳过；metadata/bundle/CLI 回归 157 项运行、1 项跳过，均 0 失败。向导帮助、harness 编译与 `git diff --check` 通过。
- 首次 fixture 被生产 catalog validator 拒绝，是因合成 `work_id` 不符合 Kakuyomu 数字 ID 契约；fixture 已按 `tests/test_book_bundles.py` 使用的数字 ID 格式修正，未修改生产代码。Harness 的 Python 编译和 fixture 准备已通过。
- 边界：只覆盖 synthetic verified bundle 的离线 M0；未读真实作品、profile 或凭据，未调用 Provider/Notion/Pandoc。真实 bundle 及 metadata M1–M4 TTY/端到端仍待验证。
- API 配置仍按本文件其余 W0–W5 断点记录：Windows 本地 W0–W4 合成路径已验证，真实 profile/endpoint、Ubuntu TTY、Linux Secret Service 和 dirty-worktree hosted CI 仍待验收。下一步继续按用户优先级处理 Windows API 向导的可本地复验项；不自行运行真实 endpoint 或读取用户 profile。

## 2026-11-24 当前断点：Windows API 能力登记 line-mode dispatch

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；工作区保留既有 API/CLI/知识流程代码、测试和文档修改。本增量修改 `translator_cli.py`、`scripts/configure_api_pool.py`、能力登记/CLI 测试、Windows TTY harness 及状态/计划/交接 Markdown；未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已修复` `/api-capabilities` 入口会将统一 CLI 的 `line_mode` 传给隔离子进程；`configure_api_pool.py --manage-capabilities --line-mode` 显式强制共享 selector 的编号模式。新增 CLI argv 回归和 CLI 子进程集成测试。
- `已修复` `scripts/configure_api_pool.py --help` 已列明 `--manage-capabilities [--line-mode]` 及其强制编号交互行为，并由回归测试覆盖。
- `已验证` Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --capabilities` 经统一 CLI dispatch 进入键盘 TUI；`--capabilities-line-mode` 则通过同一 dispatch 进入显式编号模式。两者均选择 synthetic API、设置非秘密 capability，并断言只创建 sibling registry、profile 原始字节完全不变、registry 无 Key/credential reference。仅使用临时 LOCALAPPDATA、profile 和进程内凭据桩，未读取 credential 或联网。
- `已验证` API/CLI/TUI 定向组合 283 项运行、4 项跳过、0 失败；整仓非 E2E `scripts\run_unit_tests.py` 1147 项运行、9 项跳过、0 失败（123.150 秒）。新改动相关 `py_compile`、`git diff --check` 通过。mock E2E 7 项通过（508.836 秒），但在 line-mode 改动前运行；该增量由以上定向测试与真实 Windows TTY smoke 验证。
- Windows API 配置管理/交互现有隔离 TTY 场景：`--new-profile`、`--capabilities`、`--capabilities-line-mode`、`--migrate-v5`、`--endpoint-edit`、`--remove-api`、`--clear-all`。Harness 不支持 `--help`，必须指定场景选项。Credential Manager 只运行两项随机 synthetic target round-trip 并清理，没有枚举已有凭据。
- `部分实现` W0–W4 Windows 本地路径有代码、测试和交互证据；W5 真实 profile/endpoint、真实 Provider、Ubuntu Python 3.14 TTY、Linux D-Bus Secret Service 与 dirty-worktree hosted CI 仍未验收。能力/source/tokenizer/context 仍不可当作服务端事实。
- 下一步：继续统一 CLI/TUI 计划中其他未完成入口；只有配置所有者审阅 endpoint、数据授权、费用和匹配 tokenizer/context 后才进入真实 Provider 流程。入口为 `.venv\Scripts\python.exe run_translator.py` 或 API 管理 `.venv\Scripts\python.exe scripts\configure_api_pool.py --interactive`；无需 Web 服务。

## 2026-11-24 当前断点：Windows API 配置生命周期验收

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；工作区保留已有 API/CLI/知识流程和文档变更。本轮未改生产代码；仅同步验证状态到 Markdown，未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已验证` Windows 交互 TTY 隔离 harness 五场景通过：`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile`、`--migrate-v5`、`--endpoint-edit`、`--remove-api`、`--clear-all`。分别检查双 API 初次配置/Down-Enter 职责选择、v5→v6 旧 profile 逐字节备份、新 endpoint grant 与 Key 轮换、移除 API 后六项职责重绑/旧 Key 清除、完整 `CLEAR` 清池并保留独立能力 registry。profile 使用临时目录，交互 harness 的凭据库为进程内桩。
- `已验证` Windows Credential Manager 合成 round-trip 两项通过，随机 target 在 `finally` 中删除；没有枚举现存凭据。API/CLI/TUI 定向组合 281 项运行、4 项跳过、0 失败（30.680 秒）；完整非 E2E 1145 项运行、9 项跳过、0 失败；mock E2E 7 项通过（508.836 秒，退出码 0）。
- mock E2E 只使用本机 loopback server；runner 输出的 safety-filter 和 paragraph-count pipeline failures 是负向 fixture 的预期结果，最终 `Ran 7 tests ... OK`。没有真实 Provider、用户 profile 或真实 Key 验证。
- `部分实现` Windows W0–W4 本地 API 配置路径现有合成测试与交互证据；W5 仍有配置所有者批准的真实 profile/endpoint 验收、Ubuntu Python 3.14 TTY、Linux D-Bus Secret Service 和 dirty-worktree hosted CI。跨平台/真实服务不得声称已完成。
- TTY harness 不支持 `--help`；传入该参数会进入无场景默认交互。请使用上列五个场景参数之一并在真实 TTY 中运行。
- 下一步：从统一 CLI/TUI 计划中其他尚未实现或验收的入口继续；真实服务动作仍先经过配置所有者对 endpoint、数据授权、预算和 tokenizer/context 的确认。运行入口 `.venv\Scripts\python.exe run_translator.py`，API 管理入口 `.venv\Scripts\python.exe scripts\configure_api_pool.py --interactive`。本地 CLI 无需 Web 服务。

## 2026-11-24 当前断点：Windows API 能力登记绑定知识审核

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2；工作树含既有未提交 API/CLI/知识流程改动及文档。本增量修改 `api_pool_diagnostics.py`、`translator_cli.py`、`scripts/review_knowledge_candidates.py`、三组测试和状态/计划/交接 Markdown；未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已实现` `/knowledge-review-plan` 与 `/knowledge-review` 在有 API profile 时严格使用 `PROOFREAD_MODEL` route 的能力登记，自动派生模型、tokenizer、context/output limits，并把 provider、endpoint fingerprint、protocol 和 capability digest 传入子进程。子进程只读预检、执行启动和实际 route 分别校验；最终外发确认后的 route/capability 错配会在读取 Key 前阻断。
- `已实现` profile 存在但登记缺失/不匹配时失败关闭；无向导 profile 时保留兼容的手动声明，但标记为未验证。能力登记只代表本机配置者声明，不验证真实模型身份或 endpoint 能力。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_diagnostics tests.test_translator_cli tests.test_knowledge_ai_review -q`：最新复跑 138 项运行、1 项跳过、0 失败（6.685 秒）；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1145 项运行、9 项跳过、0 失败（270.146 秒）。相关源码/测试 `py_compile` 与 `git diff --check` 通过；新增开发、交接标题锚点及统一 CLI 计划目标标题存在。仓库未发现独立 Markdown 链接检查脚本。mock E2E 和本增量后的手工 TTY smoke 未运行。
- 未读取真实 profile/Key，未枚举 Credential Manager，未访问真实 Provider；本次未手动运行知识审核 TTY smoke。当前工作树的集成测试使用合成配置/凭据。
- 当前断点已完成本机代码与文档验证。下一步可回到统一 CLI/TUI 计划中仍未接入或未验收的入口；真实 profile、真实 Provider 和跨平台 TUI 仍需单独获准验收。运行入口 `.venv\Scripts\python.exe run_translator.py`，API 管理入口 `.venv\Scripts\python.exe scripts\configure_api_pool.py --interactive`；本地 CLI 无需 Web 服务。

## 2026-11-24 当前断点：Windows API 配置阶段复验

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2；工作树有既有未提交 API/CLI/知识流程代码、文档和测试变更。此次只运行验证并同步 API 路线/状态/开发/交接 Markdown；未暂存、提交、回滚或清理。受保护 freshness JSON 未读取/修改。
- `已验证` 本轮复跑 Windows API/CLI 定向命令 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_translator_cli -q`：254 项运行、3 项跳过、0 失败（unittest 20.363 秒）。另跑 selector/PTY 回归 6 项、1 项平台能力跳过、0 失败；相关 API/CLI 脚本 `py_compile` 通过。
- `已验证` 本轮 Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --migrate-v5` 实走隔离 schema v5 profile 的显式 v6 Chat 协议迁移，返回 API 管理菜单后退出；harness 校验 v5 备份、活动 profile 和内存 vault。没有触碰用户 profile、系统 Credential Manager 或网络。此前 `--clear-all` smoke 也已验证全池清理、完整 `CLEAR` 确认、registry 保持不变及配置进程退出。
- `已验证` `.venv\Scripts\python.exe scripts\configure_api_pool.py --help` 与 `git diff --check` 通过；整仓非 E2E 单测最近记录为 1139 项运行、9 项跳过、0 失败（212.396 秒）；mock E2E 7 项通过（421.346 秒，执行早于最终 metadata selector 来源 gate），本轮未重跑这两项宽验证。
- Windows W0–W4 本地配置路线现有本轮复验；新建、职责选择/重分配、编辑/Key 轮换、移除/重绑、v5→v6、HTTP/模型 probe、清理等交互的其余隔离 TTY 证据见下方日期记录。不要将其解释为已迁移用户真实 profile 或真实 Provider 可用。
- `部分实现` W5 仍需配置所有者批准的真实 profile/凭据验收、显式真实 endpoint 验证、Ubuntu Python 3.14 TTY、Linux D-Bus Secret Service 和 hosted CI。它们不阻塞本轮 Windows 本地 API 阶段，但没有这些证据不能声称跨平台或 Provider 端到端完成。
- 下一步：本轮用户优先的 Windows API 配置本地阶段已复验完成；它不代表真实 Provider 或翻译工作流验收。总目标继续从[路线审计 P0](../audits/2026-11-23-workflow-roadmap-review.md#p0-只读准备与契约复核)推进：先只用合成输入/代码契约完成可安全执行的 readiness 检查，不读 `.env`、真实 profile、Key 或受保护 freshness 文件；若后续要通过真实 P0，须由配置所有者在本机核验活动 route/allowlist、模型来源证据、匹配 tokenizer/context 与调用/费用条件。P0 未通过前不启动 K5 Provider 候选/审核，也不运行首话真实翻译。运行入口 `.venv\Scripts\python.exe run_translator.py`，API 管理 `.venv\Scripts\python.exe scripts\configure_api_pool.py --interactive`。本地 CLI 不需要 Web 服务。

## 2026-11-24 当前断点：Windows API 池清空 TTY

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2；工作区保留既有 API/CLI/知识流程 dirty changes 与未跟踪文件。本增量修改 `scripts/configure_api_pool.py`、`tests/test_api_pool.py`、`tests/run_windows_api_pool_tui_smoke.py` 及开发/项目现状/API/CLI/交接 Markdown；未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已实现` API 池管理菜单增加整个向导管理 profile 清理入口。显示会删除的 profile、迁移备份、待清理记录及引用凭据，并要求输入完整 `CLEAR`；取消回到菜单且不改配置，清理成功后结束配置会话，不继续使用旧 Key。复用 `api_pool_store.clear_profile()` 和其 pending 恢复行为；独立非秘密模型能力 registry 保留。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --clear-all` 在 Windows TTY 的临时双 API profile 上实走滚动选择、`CLEAR` 确认和退出；harness 断言 profile 不存在、内存 vault 为空、registry 字节不变。真实 Credential Manager 与用户 profile 未访问。
- `已验证` 当前最终源码 `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：83 项通过；完整非 E2E 回归 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1130 项运行、9 项跳过、0 失败（295.476 秒）；相关 Python `py_compile` 通过。`git diff --check` 与文档本地链接检查现均通过；mock E2E 本轮未重跑。
- API 向导 W0–W4 在当前工作树已实现；Windows TTY 覆盖新建保存、职责选择/重分配、endpoint/Key 更新、单个 API 移除/重绑、全池清理和 v5→v6 迁移。真实 endpoint、用户私有 profile/凭据、Ubuntu TTY、真实 Linux Secret Service 与 dirty worktree hosted CI 仍未验收。
- 下一步：先完成本轮差异、文档链接与工作区保留检查；随后回到完整目标，继续统一 CLI/TUI 其他入口的实现和验证。运行入口为 `.venv\Scripts\python.exe run_translator.py`；API 池清空失败留下 pending 凭据清理时，可退出后运行 `.venv\Scripts\python.exe scripts\configure_api_pool.py --clear-all` 重试。

## 2026-11-24 当前断点：Windows API 配置生命周期 TTY

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2；工作树含多项既有未提交 API/CLI/知识流程改动和未跟踪文件。本增量只扩展 `tests/run_windows_api_pool_tui_smoke.py` 的 `--remove-api` 场景并更新开发、项目现状、API 方案和本文；没有改生产代码、暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已验证` Windows 交互 TTY 执行 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --remove-api`：使用临时 schema v6 profile 与内存 vault，从管理菜单移除 `main`，将六项职责逐项重绑至 `secondary`，确认新增 grant、保存、回到菜单并退出。profile 回读、路由/grants 和 vault 清理断言通过；旧 Key 被清理，剩余 Key 保留，profile 不含 Key。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe -q`：102 项通过（17.795 秒）；smoke harness `py_compile` 通过。此次未重跑完整单测或 mock E2E，生产代码没有变化。
- Windows 本地 API 配置生命周期已有隔离验证：新建并保存双 API、键盘职责选择、独立重分配、endpoint/Key 更新、API 移除与职责重绑、v5-to-v6 显式迁移；保存 profile 路径使用临时文件和内存凭据桩。真实用户 profile/Key 未读取，Credential Manager 未枚举，真实 endpoint/Provider 未访问。
- API 向导 W0–W4 在当前工作树已实现；Windows TTY 配置生命周期的上述合成路径已实走。W5 跨平台验收仍`部分实现`，Ubuntu Python 3.14 TTY、真实 Linux Secret Service 和 dirty worktree hosted CI 未验收；真实 endpoint、模型身份/能力/费用和服务政策也未验证。不得把这些 Windows 合成证据描述成线上 Provider 可用。
- 下一步：继续统一 CLI/TUI 其他非 API 工作流入口和边界的实施、验证；如需验证用户自己的 profile 迁移或真实 endpoint，由配置所有者在本机显式审阅/触发，当前工作区不得读取私有 profile/Key。运行入口为 `.venv\Scripts\python.exe run_translator.py`；行模式为 `.venv\Scripts\python.exe run_translator.py --line-mode`；API TTY smoke 场景可分别使用 `--new-profile`、`--endpoint-edit`、`--remove-api`、`--migrate-v5`。

## 2026-11-24 当前断点：Windows API v5-to-v6 migration TTY

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2；工作区仍包含既有 API/CLI/知识流程修改与未跟踪文件。本增量只扩展 `tests/run_windows_api_pool_tui_smoke.py` 并更新相关计划、状态、开发和交接 Markdown；未修改生产代码，未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已验证` Windows TTY 运行 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --migrate-v5`：从临时 schema v5 profile 接受升级，返回 API 管理菜单后退出。v5 备份逐字节等于迁移前 profile；活动 profile 为 v6 并显式绑定当前 Chat 协议，职责/fallback/grants 和 `unknown` 来源不变；活动 profile 与备份都能从内存 vault 读取 synthetic Key，二者无明文 Key。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe -q`：102 项通过（15.607 秒）；harness `py_compile`、`git diff --check` 通过。完整单测和 mock E2E 未在此迁移增量后重跑，之前同生产源码工作树结果见下方的历史阶段记录。
- 未读取或迁移真实用户 profile/Key，未枚举 Credential Manager，未访问真实 endpoint/Provider。合成 migration smoke 不代表用户数据已经迁移。
- 下一步：若要迁移真实配置，由配置所有者在其 Windows 环境查看 profile 版本与备份并显式确认；本工作区不读取该私有配置。Windows 合成首次配置、职责选择/重分配、endpoint 更新和 v5-to-v6 迁移均已有交互证据。其他剩余平台验收为 Ubuntu Python 3.14 TTY、真实 Linux Secret Service 与 dirty worktree hosted CI；真实 endpoint/Provider 仍需单独显式操作。本地 CLI 不需要 Web 服务。

## 2026-11-24 当前断点：Windows API 凭据时序与 endpoint 授权

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2；工作区包含既有 API/CLI/知识流程修改及未跟踪文件。此前的 API 授权实现增量修改 `scripts/configure_api_pool.py`、`tests/test_api_pool.py`；本次续接只扩展 `tests/run_windows_api_pool_tui_smoke.py` 并更新 API 配置计划、统一 CLI 计划、项目现状、开发记录和本文，没有修改生产代码。其他修改均保留，未暂存、提交、回滚或清理。受保护 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` 新建向导先完成生成职责 grant 与可选 embedding 设置，再读取生成 API Key；拒绝授权时不读取生成 Key。编辑已保存 API 时，Base URL 变化视为新数据接收端，按该 API 当前职责/fallback 重新确认最小类别，并要求输入新 Key 或明确确认复用旧 Key。任何拒绝均保留已保存 profile；endpoint/model 变化重置来源为 `unknown`。profile schema v6 未变。
- `已验证` 新增 Windows TTY 命令 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile` 从空临时目录创建两个 API，并在 `INITIAL_MODEL` 职责列表实际按 Down/Enter 选中 secondary；完成双方 grant、隐藏 Key 输入、离线默认和 profile 保存。退出后重载断言确认 v6 协议、两条路由/grants、`unknown` 来源及两条 Key vault 引用，profile 不含明文 Key。未访问 Credential Manager、网络或 Provider。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q` 为 81 项通过；API/CLI 定向组合为 236 项运行、4 项平台能力跳过、0 失败；完整单测 1128 项运行、9 项跳过、0 失败（236.497 秒）；mock E2E 7 项通过（552.916 秒，退出码 0）。`py_compile` 与 `git diff --check` 通过。测试使用合成配置/凭据后端。
- `已验证` Windows TTY smoke `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --endpoint-edit` 已完成编辑 Base URL、授权新接收端类别、隐藏输入新 Key、确认保存、返回菜单并退出；profile 重载通过 URL/grants/origin/Key 断言，内存凭据只留新 Key 的 digest 信封，未访问网络或 Credential Manager。
- `未验证` 未读取私有 profile/Key、未枚举 Credential Manager、未访问真实 endpoint/Provider。
- 下一步：Windows 本地 API 配置的首次保存、职责重分配与 endpoint 更新路径已有定向测试和真实交互 TTY 证据；没有读取或迁移用户 profile，也未测试其 Credential Manager 条目。API 范围的后续验收限于配置所有者可用时的 profile 迁移核验和经明确触发的真实 endpoint 检查；Ubuntu Python 3.14 TTY、Linux Secret Service、dirty worktree hosted CI 与真实 Provider/作品验收仍待处理。本地 CLI 无需 Web 服务。

## 2026-11-24 当前断点：已保存 API 职责重分配

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2；工作区含此前既有代码、文档和测试修改。本增量只在 `scripts/configure_api_pool.py`、`tests/test_api_pool.py` 及相关状态/计划/交接 Markdown 上实施；未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已实现` 已保存 API 池管理菜单新增“重新分配职责与回退”，可以只切换六项生成职责、可选终审和备用 API。保存前重算每个 Provider 的最小 grant，对新增类别逐项确认；终审与初译/校对冲突、备用与主职责冲突均拒绝保存。取消、拒绝 grant 和拒绝最终保存均保留原 profile。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：79 项通过；`py_compile scripts\configure_api_pool.py tests\test_api_pool.py` 通过。新增合成覆盖包括独立重绑、取消、授权/最终确认拒绝、终审/备用冲突、菜单可达性，以及 line-mode/键盘 TUI selector 从已保存 profile 进入、原子替换并回读；键盘用 `prompt_toolkit` pipe input 驱动，凭据后端为内存桩。本轮另在 Windows `tty=true` 会话运行 `tests\run_windows_api_pool_tui_smoke.py`，实际完成方向键/Enter 选择、授权确认、保存、返回菜单和临时 profile 回读。
- `已验证` API/CLI 组合 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_credential_store tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：234 项运行、4 项跳过；全量 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1126 项运行、9 项跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：mock E2E 7 项通过（216.292 秒，退出码 0）。
- `未验证` 未读取本机私有 profile/Key，也未枚举已有 Credential Manager 条目或访问真实 endpoint/Provider。`tests.test_api_pool` 在 Windows 上执行了两个既有平台测试，仅对随机合成 Credential Manager target 写入、读取并清理；新增交互测试和 TTY harness 使用内存凭据后端。Ubuntu Python 3.14 PTY、Linux Secret Service、当前 dirty worktree hosted CI 仍待验收。
- 下一步继续审查 Windows CLI/TUI 与 API 向导剩余行为边界，再按缺口补测试；任何保存池交互都用注入式 profile 路径和合成凭据存储，不使用现有用户 profile。仅设置临时 `LOCALAPPDATA` 不会隔离 Windows Credential Manager。本任务无需 Web 服务。

## 2026-11-23 当前断点：Windows API 向导离线模型 ID 回退

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree。本增量修改 `scripts/configure_api_pool.py`、API 向导测试和相关状态文档；其余 dirty changes 均保留，未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已实现` W4 在 HTTP 授权拒绝、目录请求失败、目录为空时允许离线手动输入 model ID；取消不改配置。首次配置、已保存 API 新增/编辑和 W4 选择共用 1–256 字符且无首尾空格的输入校验；不扩展旧 profile schema。首次配置只改本次内存设置，已保存配置仍通过现有原子 profile/digest/vault 替换。
- `已验证` 最近一次 API 向导专项回归 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool -q` 为 91 项通过；API/CLI 组合回归为 199 项运行、4 项平台能力跳过、0 失败（13.182 秒）；完整单测 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1117 项运行、9 项平台能力跳过、0 失败（123.921 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 的本地 mock E2E 为 7 项通过（212.593 秒）。未调用真实 Provider，未读取本机 profile/Key。
- `已验证` Windows line-mode PTY 从统一菜单进入 `/api`，以合成 Key 对未监听的 `127.0.0.1:1` 请求模型目录，观察预期 network error 后手动输入并应用 `manual-model`，拒绝保存并进入工作流菜单。隔离 LOCALAPPDATA 下无 profile/registry 文件，未触碰 Credential Manager 或真实 Provider；通过外层编号菜单退出。细节见[开发记录](../development.md#2026-11-23-windows-api-向导离线模型-id-回退与长度校验)。
- `已验证` 2026-11-23 默认键盘 TUI PTY 从统一菜单走通完整 API 向导：新建合成 API、六项职责选择、可选终审/备用、授权确认、W4 默认不联网、拒绝保存、继续到工作流菜单并退出。双 API 运行中实际按 Down/Enter 在职责列表选择第二项；筛选/Home/End/Esc 未手动验证。两次隔离 LOCALAPPDATA 均未生成 profile/registry。没有读取凭据或连接真实 Provider；未 instrument 网络流量。详情见[开发记录](../development.md#2026-11-23-windows-默认键盘-tui-api-向导实跑)。
- `未验证` Ubuntu PTY、真实 D-Bus Secret Service、dirty worktree hosted CI、真实模型目录与 Provider 仍待验收。旧记录中的较早测试数字是各自时间点快照；当前回归以本节和[最新开发记录](../development.md#2026-11-23-windows-api-配置完整本地回归复验)为准。
- 继续入口：`.venv\Scripts\python.exe run_translator.py`，菜单选择“配置 API 池”；非交互终端运行 `.venv\Scripts\python.exe run_translator.py --line-mode`。也可直接运行 `.venv\Scripts\python.exe scripts\configure_api_pool.py --interactive`。CLI 无需 Web 服务。

## 2026-11-23 当前断点：Windows API W4 模型选择与连接检查

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree。工作区原有修改均保留；本增量未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已实现` `api_pool_probe.py` 的独立 `GET /models` 与单次固定 synthetic `POST /chat/completions`；重定向拒绝、1 MiB JSON 限额、200 个 model display 限额、10 秒超时、无重试/回退和日志脱敏。统一 `/api` 初次配置页默认不联网；已保存 API 管理菜单也可显式调用。
- `已验证` 模型目录选择另行确认后通过既有 profile replace/digest/vault 路径写入，更新后保留 Key、职责与 grants，旧凭据引用清理，新引用可解封；失败/拒绝不改 profile。合成请求结果只显示 request ID、响应模型声明、usage 和延迟，不保存正文或结果历史。模型来源在 model ID 变化时回到 `unknown`。
- `已验证` 当前定向回归 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_credential_store tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q` 为 219 项运行、4 项平台能力跳过、0 失败；全量 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1111 项运行、9 项跳过、0 失败（120.292 秒）。新增首次配置 loopback 集成覆盖菜单内获取模型目录、确认 model ID 并按其发送一次固定 synthetic Chat；已保存 API 管理菜单也覆盖目录选择和连接检查。保存 profile 经真实 `load_saved_provider_environment` 和 CLI 子进程包装器的合成测试确认 route 替换、活动 Key 注入、父环境不变及 Key 不泄漏。Windows Credential Manager 随机合成 profile 往返 1 项通过并清理；未读取其他用户凭据。最近一次 loopback mock E2E 7 项通过（212.884 秒，退出码 0），早于本次测试文件增量。`py_compile`、入口 `--help`、`pip check`、`git diff --check` 通过。Windows line-mode PTY 用隔离 `LOCALAPPDATA` 进入 W4 后选择不联网，拒绝保存并返回菜单。
- `未验证` 未连接真实 Provider/目录，未知模型是否可用、模型来源/能力、费用及服务端记录政策仍未知；查询结果不持久化。Ubuntu PTY、真实 D-Bus Secret Service、dirty worktree hosted CI 仍待验收。
- 本次补测只新增 `tests/test_api_pool_probe.py` 用例并同步验证记录；此前 W4 生产实现文件为 `api_pool_probe.py` 与 `scripts/configure_api_pool.py`。完整验证记录见[首次配置 loopback 补测](../development.md#2026-11-23-windows-首次-api-配置-w4-loopback-闭环补测)和[W4 实现记录](../development.md#2026-11-23-windows-api-w4-模型目录与合成连接测试)。
- 继续入口：`.venv\Scripts\python.exe run_translator.py` 或 `.venv\Scripts\python.exe run_translator.py --line-mode`，进入“配置 API 池”。已保存 profile 需从向导选择“使用已保存 API 池”再进入“管理 API 池”以访问 W4 动作。真实探测须由配置所有者在确认 endpoint、发送合成文本及可能费用后显式操作。CLI 不需要 Web 服务。

## 2026-11-23 当前断点：Windows API 向导工作流续会话

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree。本增量未暂存、提交、回滚或清理；受保护 freshness JSON 未读取或修改。
- `已实现` `/api` 使用现有 `scripts/configure_api_pool.py --interactive` 子进程，并透传行模式标志。临时未保存配置在明确选择继续后于向导进程内激活，再由固定 argv Provider 子进程接收；内部标记不会传给业务脚本。
- `已修复` 已保存 profile 直接续入统一工作流时不预读 profile 或 Key；只有选择管理配置才读取/迁移。后续 Provider action 继续经预检和最终确认后加载保存凭据。
- `已修复` 实际 PTY 显示 `--line-mode` 在 TTY 下仍走键盘 selector。共享 selector 现遵守进程内 line-mode context，覆盖 CLI 主菜单及 API 向导职责/维护选择；默认 TUI 未变。
- `已验证` 定向 API/session/凭据/CLI/selector/PTY 回归 164 项运行、2 项平台能力跳过、0 失败；完整单测 1093 项运行、9 项跳过、0 失败（109.552 秒）。loopback mock E2E 最近一次 7 项通过是在本次 selector 修改前，本轮未重跑。`py_compile` 和 `git diff --check` 通过。
- `已验证` Windows PTY 完成临时未保存配置续会话：隔离 `LOCALAPPDATA` 下从行模式菜单进入 `/api`，录入 synthetic endpoint/model/key、以编号分配六项职责、确认 synthetic 数据类别、选择不保存并继续，抵达工作流菜单后 `/quit` 以 0 退出。profile 和 registry 均未创建，也未启动 Provider action。
- `未验证` 未读取真实 profile、Credential Manager 或 endpoint。先前预填 stdin 读到 EOF 的探测不作为证据；真实 Provider、Ubuntu Python 3.14 和 Linux D-Bus Secret Service、dirty worktree hosted CI 仍未验收。
- 本增量触及 `interactive_selector.py`、`translator_cli.py`、`scripts/configure_api_pool.py`、`tests/test_interactive_selector.py`、`tests/test_translator_cli.py`，以及开发记录、项目现状、CLI/API 计划和本文。工作区原有其他修改均保留，未暂存或提交。
- 续接入口：`.venv\Scripts\python.exe run_translator.py`；TUI 中选“配置 API 池”，或行模式运行 `.venv\Scripts\python.exe run_translator.py --line-mode`。行模式与共享选择器的定向回归：`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_credential_store tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`；完整本地单测：`.venv\Scripts\python.exe scripts\run_unit_tests.py`。下一步平台验收应在 Ubuntu Python 3.14 PTY 和真实 D-Bus Secret Service 环境执行；W4 在线目录/连通测试仍是独立可选项。CLI 无需启动 Web 服务。

## 2026-11-23 Windows API D4 知识预算预检绑定

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree。本增量未暂存、提交、回滚或清理；受保护 freshness JSON 未读取或修改。
- `已实现` `/knowledge-plan`、`/knowledge-generate` 在存在向导 profile 时从精确绑定的 D1 registry 派生 knowledge model、tokenizer/hash、context/output；profile 没有 `KNOWLEDGE_MODEL` 时沿用 runtime `PROOFREAD_MODEL` 回退。缺登记/错配/Tokenizer 不可用/limits 不完整时 fail closed。无 profile 时保持旧手工/环境变量兼容，但显式显示未验证。最大字符量、调用次数、安全余量和消息开销仍由本次用户提供。
- `已实现` 只读预检不读 Credential Manager、不联网。最终 provider 确认之后、profile 凭据加载之前再次核对 capability digest；有 capability identity 的执行子进程取凭据前复核当前 registry 和实际 route，并在每个 bounded 请求写 `sent_unknown` intent 前再次核验 provider/model/endpoint/protocol/digest/limits。失配时不发送请求且不落 intent；Tokenizer 文件只在开始执行和实际加载时完整校验，逐请求核对不重复解析。
- `已验证` Windows 定向 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_diagnostics tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_unit tests.test_translator_cli -q`：170 项运行、1 项平台能力跳过、0 失败；完整单测 1085 项运行、9 项平台能力跳过、0 失败（108.891 秒）；loopback mock E2E 7 项通过（212.800 秒）。相关 Python `py_compile` 与 `git diff --check` 通过。
- 未读取真实 profile、Key、Credential Manager 或 endpoint。下一步：按当前风险选择是否另行实施 D5 合成在线模型验证；必须先独立显示 endpoint/外发合成数据/潜在费用并显式确认。另需在实际隔离 Linux/D-Bus 环境做平台验收；不可将 D4 合成测试解释为 Provider 能力认证。
- 详细记录：[开发验证](../development.md#2026-11-23-windows-api-d4-预算预检绑定)、[API 配置方案](../model-provider-configuration-plan.md#2026-11-23-api-向导实施状态)、[CLI/TUI 计划](../unified-interactive-cli-plan.md#2026-11-23-cli-tui-与-api-向导实施状态)。

## 2026-11-23 Windows API 能力登记 D1

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、领先 origin 2 个提交，代码和验证均基于 dirty worktree。未暂存/提交/回滚/清理任何修改；受保护 freshness JSON 未读取或修改。
- `已实现` 在此前 D0/D2 `/api-diagnose` 上新增 D1 `/api-capabilities`。登记文件是 profile sibling `model-capabilities.json`，绑定 provider slot ID、请求 model ID、endpoint SHA-256 和 protocol；只由配置者登记 tokenizer 文件/hash、context/output limits 与来源信息，不联网探测或断言真实性。`scripts/configure_api_pool.py --manage-capabilities` 单独安全模式仅读取通过 schema validation 的非秘密 route 白名单，不访问 Credential Manager，不修改 profile/grants。
- `已验证` 9 个 API/CLI/能力登记相关测试模块定向回归 202 项运行、4 项平台能力跳过、0 失败。含真实隔离 LOCALAPPDATA 下向导子进程保存 registry、profile byte-stability、tokenizer/hash/敏感来源校验、tokenizer 路径脱敏和统一 CLI 固定 argv。完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1070 项运行、9 项平台能力跳过、0 失败（119.399 秒）；相关 `compileall`、`pip check`、`git diff --check` 通过。8 份修改文档中的 334 个本地链接目标检查通过；loopback E2E 本轮未重跑。
- `已验证` Windows 当前工作树未读取/迁移私有 profile、Credential Manager 或 Key；未访问真实 endpoint。tokenizer/context/调用/费用能力及来源声明不是实测事实。
- 当前下一步：D4 已在后续检查点完成；续接状态见本文件顶部“2026-11-23 Windows API D4 知识预算预检绑定”。该 D1 小节只保留其记录时的状态。
- Windows 命令：`.venv\Scripts\python.exe scripts\run_unit_tests.py`；定向回归见[开发记录](../development.md#2026-11-23-windows-api-能力登记-d1)。手动运行 `/api-capabilities` 可登记 synthetic/local metadata；Registry sibling 默认位于 `%LOCALAPPDATA%\TranslatorAI\model-capabilities.json`。无服务需要启动。

## 2026-11-23 Windows API 本机只读诊断

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，领先 origin 2 个提交。工作树有既有 tracked/untracked 修改；本任务未暂存、提交、回滚或清理。受保护 freshness JSON 只从 `git status` 确认存在，未读取或修改。
- `已实现` API 配置 W0–W3 既有路径继续保留；新增 D0/D2 `api_pool_diagnostics.py` 和统一 `/api-diagnose` 菜单/slash 命令。该入口限制 profile 1 MiB、拒绝重复 JSON key、使用现有 schema validator，摘要只列路由、请求 model、脱敏 host、grant 与来源类别/日期；不调用 `load_profile()`、不访问凭据库、不联网、不写文件。
- `已验证` 诊断测试 13 项通过，真实 line-mode 子进程只使用临时 LOCALAPPDATA/XDG synthetic profile；相关 API/CLI/selector/runtime 回归 178 项运行、4 项 Windows 平台能力跳过、0 失败；完整单测 1046 项运行、9 项跳过、0 失败；`compileall`、`pip check` 通过。loopback mock E2E 本轮未重跑。
- `未验证` 未读取本机 profile/Key/Credential Manager，未连接真实 endpoint；诊断也不验证凭据引用与 vault 是否匹配。真实 Provider 能力、模型身份、tokenizer/context、调用/费用限制仍未知。W4 目录/连通测试仍是需单独设计和授权的可选工作；Ubuntu TUI、真实 Linux Secret Service、dirty worktree hosted CI 未验收。
- 下一步：在 Windows 操作者环境可显式运行 `.venv\Scripts\python.exe run_translator.py` 后选“诊断本地 API 配置”或输入 `/api-diagnose`。如继续扩展，先决定是否另行授权 W4；不得把本地诊断结果写入版本控制，也不应自动迁移私有 profile。无 Web 服务需要启动。

## 2026-11-23 API 配置优先复验（Windows）

- 基线为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加未提交工作树；代码和测试验证针对工作树，不归属 HEAD 提交。保留全部既有修改，未暂存、提交或回滚；受保护 freshness JSON 未读取或修改。
- `已验证` W0–W3 核心路径已有实现：API 名称、Base URL、模型 ID、隐藏 Key；唯一支持的 `openai-compatible-chat` 协议自动配置；职责、终审与备用通过共享方向键 selector 选择。schema v6 显式迁移 v1–v5；Windows 凭据使用 Credential Manager；默认保存不联网。
- `已验证` 相关回归 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_credential_store tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_api_pool_runtime -q`：164 项运行、4 项平台能力跳过、0 失败。完整单测 1032 项运行、9 项跳过、0 失败（118.012 秒）；loopback mock E2E 7 项通过（224.762 秒，退出码 0）。`compileall`、`pip check`、`git diff --check` 通过。
- 本轮未改动代码；只读核对已存在的 API 工作树实现并重跑验证。没有读取本机 profile/Key、没有调用真实 endpoint。Ubuntu PTY、真实 Linux D-Bus Secret Service、真实 Provider/模型能力仍未验收。
- 下一步：若仍聚焦 API 配置，先由用户决定是否启动 W4 的**可选**模型目录/合成连通测试实施；该功能必须保持显式触发、无书籍正文、带 endpoint/Key 风险确认且保存过程无网络。否则 W0–W3 的 Windows 本地实现可视为已完成，转交 Linux/真实环境验收。入口：`.venv\Scripts\python.exe run_translator.py`，向导从 `/api` 进入；非 TTY 用 `--line-mode`。

## 2026-11-23 当前断点：Windows Provider profile 运行时接线

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、领先 origin 2 个提交。工作树包含此前已有修改及本增量；没有暂存、提交、回滚或清理。受保护 JSON 只从 `git status` 确认存在，未读取或修改。
- 目标范围：Windows 上统一 CLI/TUI 与 API 向导配置的完整连接。此前入口、profile v6 向导和业务动作已存在；新发现并修复的缺口是保存 profile 不会跨 `/api` 子进程回到父 CLI，也没有进入之后 Provider action 的子进程环境。
- `已实现` `api_pool_runtime.py` 用现有 profile store/vault 生成隔离的 Provider 子进程环境；五个 Provider 动作只在只读预检及明确外发确认之后读取 profile。公网 HTTP 逐 endpoint 再确认；无 profile 时沿用现有环境变量配置。父进程环境不变，失败或取消不启动 Provider 子进程。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_runtime tests.test_api_pool tests.test_translator_cli -q`：148 项运行、1 项平台能力跳过、0 失败。完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1032 项运行、9 项平台能力跳过、0 失败（114.515 秒）；loopback mock E2E 7 项通过（224.857 秒，退出码 0）。新测试只使用临时目录、synthetic profile 与合成 vault；CLI 测试默认将 profile loader stub 为无配置，防止读取测试机私有 profile/凭据。
- 本增量文件：`api_pool_runtime.py`、`scripts/configure_api_pool.py`、`translator_cli.py`、`tests/test_api_pool_runtime.py`、`tests/test_translator_cli.py`，以及项目状态、开发记录、CLI/API 计划和本检查点。
- `未验证` 没有读取本机 profile/Credential Manager、访问真实 Provider 或试点作品。Ubuntu TUI、真实 Linux Secret Service 和 hosted CI 仍待环境验收。
- 当前断点已完成该 Windows API profile 运行时接线。后续优先由配置所有者在其环境中核验私有 profile、模型来源证据、实际 route/allowlist 和所选 HTTP/TLS，再在明确 tokenizer/context/调用费用上限后执行 K5 只读预检；不得猜测或替用户迁移私有配置。交互入口为 `.venv\Scripts\python.exe run_translator.py`，行模式为 `--line-mode`；CLI 不需要启动 Web 服务。

## 2026-11-23 Windows API 向导取消状态与完整回归

- 当前 checkout 为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、领先 origin 2 个提交。保留全部已有 dirty changes；没有暂存、提交、回滚或清理。受保护 JSON 仅通过 `git status` 确认存在，未读取或修改。
- `已修复` API 向导 Ctrl+C 与 EOF 现在有不同结果：Ctrl+C 返回取消码 `130`；EOF 返回未完成码 `1`。统一入口将取消显示为返回主菜单，并且捕获父级 Ctrl+C 时不把取消报告成一般失败。
- `已验证` Windows TTY 从菜单进入 `/api` 子进程，在隔离临时 `LOCALAPPDATA` 下于 API 标识提示处 Ctrl+C；屏幕显示取消，随后恢复主菜单。未创建 API profile、未访问本机 Credential Manager 或真实 Provider。TUI 单独启动后 End/Enter 退出并恢复终端。
- `已验证` 新增取消/EOF/session 恢复测试 4 项通过；相关 API/凭据/CLI/selector/PTY 回归 157 项运行、4 项平台能力跳过、0 失败。完整单测 1025 项运行、9 项平台能力跳过、0 失败（145.997 秒）；loopback mock E2E 7 项通过（229.018 秒，退出码 0）；`compileall`、`pip check` 与 `git diff --check` 通过。预设 content-filter/段落错配 traceback 是负向 fixture 输出。
- TTY 工具在注入 Ctrl+C 后将外层会话报告为退出码 1；该宿主状态不能单独归因到应用。单测直接验证父级 `run_session()` 捕获取消并正常以 0 返回。
- Windows 范围内统一 CLI/TUI 与 API 向导核心实现和本地验证已完成。Ubuntu Python 3.14 TUI/PTY、真实 Linux D-Bus Secret Service、当前 dirty worktree hosted CI、真实 Provider endpoint 和真实作品质量不在本次 Windows 验收证据内。私有 profile/凭据未读取或迁移。
- 入口：`.venv\Scripts\python.exe run_translator.py`；无交互终端使用 `.venv\Scripts\python.exe run_translator.py --line-mode`。配置向导参数见 `.venv\Scripts\python.exe scripts\configure_api_pool.py --help`。CLI 是本地终端应用，不需要启动 Web 服务。

## 2026-11-23 API 来源证据与完整回归续接

- 当前 checkout 为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、领先 origin 2 个提交。工作区包含本任务及此前的未提交修改；未暂存、提交、回滚。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 只在 `git status` 中确认存在，未读取、修改或清理。
- `已实现` `scripts/configure_api_pool.py` 的已保存 API 管理菜单现在可单独登记或清除精确模型 ID 的来源证据。证据由操作者提供并未经系统认证；未知模型仍保持 `unknown`，不会因 model ID 或 Base URL 自动分类。通过既有 profile 保存流程保留职责、grants 和凭据引用；新增回归以合成 profile/vault 验证这些不变量且 profile 不含 Key 明文。
- 本增量涉及 `scripts/configure_api_pool.py`、`tests/test_api_pool.py`、`docs/model-provider-configuration-plan.md`、`docs/unified-interactive-cli-plan.md`、`docs/project-status.md`、`docs/development.md` 与本检查点。
- `已验证` 新增核心管理路径 2 项通过；相关 API/凭据/CLI/selector/PTY 模块 153 项运行、4 项平台能力跳过、0 失败；完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1021 项运行、9 项平台能力跳过、0 失败（117.294 秒）。`.venv\Scripts\python.exe tests\run_tests.py` 的 loopback mock E2E 为 7 项通过、退出码 0（220.903 秒）。变更 Python 文件 `compileall`、`pip check` 和 `git diff --check` 通过。Windows 上 Linux PTY 测试按预期跳过。
- `已验证` 本次续接重新运行相关 153 项回归仍为 0 失败；另单独通过 Windows Credential Manager 合成凭据保存/读取/删除往返（1 项）。逐行入口 `/help`、`/quit` 及向导 `--help` 可正常使用，没有读取真实配置或连接 Provider。
- Linux 环境探测：Windows 上 Docker Desktop 原先未运行；本次尝试隐藏启动以使用已有镜像，状态一直是 `starting`，Engine 返回 `Docker Desktop is unable to start`。已停止本次创建的 Docker Desktop 进程树并确认服务停止；WSL 的唯一 `docker-desktop` 发行版仍为 `Stopped`。没有拉取镜像、安装发行版或修改 WSL。
- 统一 CLI/API 向导本地实现阶段已完成；后续验收仍包括 Ubuntu Python 3.14 PTY/CI、真实 Linux D-Bus Secret Service、当前 dirty worktree hosted CI，以及配置所有者在其环境中审阅/迁移私有 profile。真实 Provider endpoint、allowlist、tokenizer/费用与受控试译也未验收。继续使用 `.venv\Scripts\python.exe run_translator.py` 或显式 `--line-mode`；本地 CLI 无需启动 Web 服务。
- 续接先执行 `git status --short --branch` 并保护现存 dirty changes；可运行完整单测 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 与 loopback mock E2E `.venv\Scripts\python.exe tests\run_tests.py`。不要读取或改动上述受保护 freshness JSON。

## 2026-11-23 前一增量快照：API 池清理失败恢复

- 当前基线仍为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、领先 origin 2 个提交。保留本任务之前的所有修改和受保护 freshness JSON；没有读取该 JSON、暂存、提交或回滚。
- `已修复` profile 替换/保存回滚的旧凭据删除失败会原子保存不含 Key 的 cleanup 记录；重新打开向导先重试过期引用、保护活动 profile 的引用，若仍失败则告警但继续使用有效配置。`--clear-all` 会消费这些记录。全量清除若删除失败，则活动 profile 原子停用并保留 pending；重复 `--clear-all` 会重试活动 profile、pending 与版本化备份中的向导凭据。恢复文件只匹配专用文件名并跳过符号链接。
- `已验证` 该清理恢复增量时的 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_credential_store tests.test_translator_cli -q` 为 147 项运行、3 项平台能力跳过、0 失败；包含保存/替换双故障、无活动 profile 与活动 profile 下重新打开向导重试、CLI `--clear-all` 和缺失目录。当时完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1020 项运行、9 项平台能力跳过、0 失败（117.362 秒）；loopback mock E2E 7 项通过（219.592 秒）。此后新增 PTY 与来源证据维护验证见本文顶部；当前完整回归不是本节所列快照。
- `已实现` 新增 Linux 42×16 PTY smoke，现有 `.github/workflows/tests.yml` 的 Ubuntu Python 3.14 job 会经 `scripts/run_unit_tests.py` 自动发现；它断言 TUI 菜单可见、End/Enter 退出成功且终端属性/尺寸恢复。当前无 Ubuntu 执行证据；真实 D-Bus Secret Service 仍需桌面/密钥环环境验收。
- 本轮 Linux 环境检查：`wsl.exe --list --verbose` 只显示已停止的 `docker-desktop`；`docker info` 无法连接 `dockerDesktopLinuxEngine` named pipe。没有启动/改造内部发行版或安装其他发行版。Ubuntu TUI 和真实 D-Bus Secret Service 保存仍是环境验收缺口。
- API 池清理恢复增量涉及 `api_pool_store.py` 与 `tests/test_api_pool.py`；后续增加的跨平台菜单 smoke 位于 `tests/test_cli_pty.py`，由现有 Ubuntu CI 单测发现器运行。当前详细状态见[开发记录](../development.md#2026-11-23-api-池清理恢复补充)、[统一 CLI/TUI 计划](../unified-interactive-cli-plan.md#2026-11-23-clitui-与-api-向导实施状态)和[项目现状](../project-status.md#2026-11-23-统一-clitui-与-api-向导落地)。下一步优先取得隔离 Ubuntu Python 3.14 + D-Bus Secret Service 验收环境；不得用 Docker Desktop 内部发行版代替。

## 2026-11-23 前一增量快照：Linux API 凭据后端与完整回归

- 基线仍为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，本地领先 origin 2 个提交；继续保留已有 tracked 修改和未跟踪文件。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 仅在 `git status` 中确认存在，未读取、修改或清理；没有暂存或提交。
- `已实现` `credential_store.py` 将 Windows Credential Manager 与 Linux 显式 Secret Service 封装到同一凭据接口。Linux profile 使用绝对 `XDG_CONFIG_HOME` 或 `~/.config/TranslatorAI/api-pool.json`；默认应用目录权限过宽或 Secret Service 不可用时失败关闭。Linux 增加条件依赖 `keyring>=25.7,<26`；不选择文件型明文后备。
- `已验证` 该凭据后端增量的快照结果：`.venv\Scripts\python.exe -m unittest tests.test_credential_store -q` 为 11 项运行、2 项因 Windows 平台能力跳过、0 失败；`scripts/run_unit_tests.py` 为 1014 项运行、8 项平台能力跳过、0 失败（115.833 秒）；`tests/run_tests.py` 的 loopback mock E2E 为 7 项通过（222.607 秒，退出码 0）。`.venv\Scripts\python.exe -m compileall -q .`、`pip check` 和 `git diff --check` 通过。E2E 的 content-filter/段落错配 traceback 属于预期负向 fixture；当前工作树结果见本文件顶部。
- `未验证` 本机为 Windows；WSL 仅有 Docker Desktop 内部 Alpine 发行版。它能运行 shell/`uname`，但未找到 Python、D-Bus runner 或 keyring daemon；后续 WSL 探测因 `Wsl/Service/CreateVm/HCS/ERROR_NO_SYSTEM_RESOURCES` 未能启动，因此 Ubuntu TUI 与真实 Secret Service 解锁/写入仍未验证，也没有向该内部发行版安装软件。没有读取 API profile、Key、真实 Provider 或书籍正文，也未运行 hosted CI。没有 Web 服务；继续用 `.venv\Scripts\python.exe run_translator.py` 启动 TUI，`--line-mode` 可显式启用逐行模式。
- 主要文件：`credential_store.py`、`api_pool_store.py`、`scripts/configure_api_pool.py`、`requirements.txt`、`tests/test_credential_store.py`；当前事实和验收限制见[开发与验证](../development.md#2026-11-23-统一-clitui-与-api-向导验证)、[项目现状](../project-status.md#2026-11-23-统一-clitui-与-api-向导落地)。

## 2026-11-23 前一阶段实现快照：统一 CLI/TUI 与 API 向导

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、领先 origin 2 个提交。工作区仍包含此前用户/任务的未提交修改与本任务增量；未暂存、提交或回滚。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。续接时先运行 `git status --short --branch`。
- 当前重点已由用户指定为统一 CLI/TUI 和向导配置 API 的落地。入口 `run_translator.py`；动作路由/表单 `translator_cli.py`；共享选择器 `interactive_selector.py`；API 存储/运行时 `api_pool_store.py`、`api_pool.py`、`pipeline.py`；向导 `scripts/configure_api_pool.py`；TM AI edition 适配 `scripts/apply_tm_review.py` 与 `tm_review.py`。
- `已实现` schema v6 只启用 `openai-compatible-chat`；v1–v5 显式迁移；向导含 API CRUD、职责重绑、Key 轮换、来源与授权摘要；TUI 和逐行 fallback 共用同一命令注册。现有菜单包含 31 个业务动作，覆盖来源、已批准翻译执行、AI/人工审核与发布、知识、TM 及 EPUB candidate。
- `已实现` TM 人工审核和快照发布接受 AI edition root/manifest/index，通过当前完整 index 验证器映射来源，再在 template 与 publish 两处执行来源核验。
- 当前已跑验证：`.venv\Scripts\python.exe -m unittest tests.test_apply_tm_review tests.test_tm_review tests.test_tm_provenance_unit tests.test_translator_cli -q`（107 项、1 跳过）；完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`（1003 项、6 平台跳过，包含 42×16 selector 和隔离向导完整保存测试）；`.venv\Scripts\python.exe tests\run_tests.py`（loopback mock E2E 7 项通过，226.555 秒）。Windows PTY 实际运行 42×16 主菜单并滚动退出；再从统一菜单启动 `/api` 子进程，以临时 `LOCALAPPDATA` profile 和进程内凭据桩完成新建、职责绑定、保存、激活并返回菜单。Key 为合成值，profile 不含 Key；未读取本机配置或连接 Provider。独立向导取消、selector 选择、终端恢复、`pip check`、相关 `py_compile` 和行模式 `/help`/`/quit` 通过。
- 剩余工作：Ubuntu Python 3.14 TUI 与当前 dirty worktree hosted CI 未验收；WSL 当前只有 `docker-desktop`，Docker Engine 不可用。配置所有者须自行核验私有 profile/来源证据并决定是否迁移；其后才做真实 route/allowlist/费用核验与受控 Provider 试译。真实端点目录是可选 W4，不属于本地向导基础落地。
- 续接命令：`.venv\Scripts\python.exe run_translator.py`（TUI/行模式自动选择）；`.venv\Scripts\python.exe run_translator.py --line-mode`；完整本地验证 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 及 `.venv\Scripts\python.exe tests\run_tests.py`。本地 CLI 不需要启动 Web 服务。

本检查点之后的 K5、R6 小节是较早日期/提交状态下的历史快照；其中“下一步”和“尚未完成”仅描述各自记录时点。续接当前任务时，以本节顶部的 CLI/TUI 与 API 向导状态为准。

## 2026-11-23 当前续接：K5 逐证据审核执行

- 本任务已读取三份引用会话，并以当前代码、测试和工作树核对后续方案；不要把历史快照里的“知识审核未接入”继续当作当前代码状态。
- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`、HEAD `2f36fe47cbc366f97458a470499f426faf9bb3f1`、本地领先 origin 1 个提交。工作树现有 34 个 tracked 文件修改；另有受保护未跟踪 `downstream_freshness_ai_index_refreshed_2026-11-17.json`（未读取/修改/清理）、既有 `tests/run_aligner.py` 和本轮新文件 `knowledge_extraction_execution.py`、`tests/test_knowledge_extraction_execution.py`。未暂存或提交；续接时重新检查 `git status --short --branch`。
- `已实现` `/knowledge-review` 连接现有审核预检与显式 Provider 执行：先运行只读 bundle/evidence/tokenizer/budget 预检，再单独确认外发；执行 argv 固定、`shell=False`。执行要求 `--project` 或 `--config`，绑定配置 source/AI roots、source manifest、实际 request model 和 `Knowledge/Candidates/<run-id>` 直接子目录。使用既有 `PROOFREAD_MODEL` route、`source_text`/`book_knowledge` 授权检查、HTTP opt-in 与 SDK `max_retries=0`。
- `已实现` 每个 review run 持有跨进程锁；每个请求先原子 create-only 保存 `sent_unknown` intent，验证响应决定、证据引用和 token budget 后保存 request-digest checkpoint。匹配 checkpoint 恢复复用；只有 intent 没有 checkpoint 时拒绝自动重发。审核报告不含来源正文、不自动发布，并标记 reviewer 独立性和候选完整性未建立。
- `已验证` 定向命令：`.venv\Scripts\python.exe -m unittest tests.test_knowledge_ai_review tests.test_knowledge_extraction_execution tests.test_translator_cli -q`，69 项运行、1 项 Windows 能力跳过、0 失败。完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`，965 项运行、6 项 Windows 能力跳过、0 失败（355.247 秒）。相关 `py_compile`、审核脚本和统一入口 `--help`、实际 line-mode `/help`/`/quit`、`pip check` 均通过；没有真实 Provider 请求或读取私有配置。
- `部分实现` 本地 K5 生成和审核执行入口已接线；真实 tokenizer/model/context、活动 route/allowlist、调用/费用预算仍待配置所有者核实。未知 intent 没有人工裁决 CLI，先核对 Provider 侧请求状态，保留 candidate 目录。审核不会认证审核者/独立性，亦不证明候选完整或语义正确。逐项处置、reviewed glossary/summary 发布和受控首话真实试译仍待完成。
- 下一步：由配置所有者提供不含密钥的实际 request model、匹配 tokenizer 来源/路径、context 与 token/call/费用上限，核对活动 route、模型来源资格和两个数据类别 allowlist；之后先跑只读 `/knowledge-review` 预检，只有得到单独确认才可触发实际审核。对已存在 `sent_unknown` intent，必须先人工查询 Provider 侧状态；不要删除 intent、改写 run identity 或自动换 run 重发。入口：`.venv\Scripts\python.exe run_translator.py`，命令 `/knowledge-review`。

## 2026-11-23 当前续接：K5 候选生成与请求恢复

- checkout `codex/translation-workflow-audit-20261117`、HEAD `2f36fe47cbc366f97458a470499f426faf9bb3f1`。工作区保留既有 dirty changes 和未跟踪 `tests/run_aligner.py`；受保护 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取、修改或清理。本任务未暂存或提交。
- `已实现` 统一 CLI `/knowledge-generate` 先以只读脚本验证 bundle/tokenizer/budget，再给出批次数、模型声明、候选目录和外发类别，并单独确认 Provider 执行。bounded 执行入口要求显式 `--project` 或 `--config`，核对 source root、AI root、manifest、实际 request model、预检 tokenizer SHA 和 `Knowledge/Candidates/<run-id>` 路径。
- `已实现` `knowledge_extraction_execution.py` 对 full-book/chapter-local 每请求使用 intent/checkpoint、原子 create-only 状态和跨进程锁；模型响应经现有领域验证及 token budget 检查后才持久化。SDK `max_retries=0`；未知 intent 没有 checkpoint 时拒绝重发；已完成且请求摘要一致的响应可复用。草稿字节一致时支持恢复发布。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit tests.test_translator_cli -q`：99 项运行、1 项 Windows 能力跳过、0 失败。相关 `py_compile` 通过。全是合成响应/mock subprocess，没有读取真实 tokenizer、私有配置/凭据或书籍正文，没有 Provider/外网请求。
- `已验证` 最新工作树完整非 E2E 回归 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：960 项运行、6 项 Windows 能力跳过、0 失败（154.080 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过、退出码 0（243.021 秒）。两个入口 `--help`、相关源码/测试 `py_compile`、`pip check` 与 `git diff --check` 通过。E2E 负向 fixture 的 content-filter/段落契约日志是预期输出，不代表真实服务调用。
- `部分实现` 尚未运行真实 K5 预检/外发；模型匹配 tokenizer/context、费用上限、活动 route/allowlist 与 Provider 能力须由配置所有者核验。全书候选尚未经过逐证据审核、未决升级或发布为当前 bundle-bound reviewed 知识。未知 intent 暂无人工裁决命令；先保留目录并人工核对 Provider 侧状态。真实试译、知识语义质量、Ubuntu/窄终端和部署均未验收。
- 之后人工可用 `.venv\Scripts\python.exe run_translator.py` 进入 `/knowledge-generate`。真实 Provider 阶段仅在配置所有者核实匹配 tokenizer/context、预算和活动 route/allowlist 后，并由操作者单独确认外发时继续；未知 intent 先核对 Provider 侧状态，不要删除记录或更换 run 身份重发。逐证据审核、未决项处置、reviewed 知识发布和受控首话试译仍待完成。

## 2026-11-23 当前续接：模型级来源登记与完整回归

- checkout 为 `codex/translation-workflow-audit-20261117`，HEAD `2f36fe47cbc366f97458a470499f426faf9bb3f1`；工作区有本任务及此前的未提交修改，没有暂存或提交。受保护未跟踪 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 保持未读取、未修改；未跟踪 `tests/run_aligner.py` 保留。
- `已实现` legacy direct-provider 来源登记使用 `(provider ID, request model ID)` 两级映射。授权门禁接收实际发出的模型 ID；共享 provider endpoint 的不同模型不能共用来源标签。API pool 槽位和已绑定 embedding 的显式来源仍优先；v5 embedding runtime 附带的来源字段由 embedding parser 校验后参与同一来源/category 双门禁。
- `已验证` 定向回归 `.venv\Scripts\python.exe -m unittest --buffer tests.test_api_pool tests.test_embedding_provider_unit tests.test_pipeline_contracts.TestProviderDataPolicy tests.test_pipeline_contracts.TestProviderRouting tests.test_knowledge_extraction_unit tests.test_metadata_translation tests.test_knowledge_ai_review -q`：201 项通过（7.043 秒）。完整非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py` 退出码 0；同集合缓冲复核为 952 项运行、6 项 Windows 能力跳过、0 失败（116.178 秒）。`.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e --buffer -q`：loopback mock E2E 7 项通过（226.122 秒，退出码 0）。相关源码/脚本/测试 `compileall`、`pip check` 与 `git diff --check` 通过。
- 本次定向测试先发现知识抽取测试仍按旧 client 调用契约断言；测试已补充实际模型 ID，之后定向及完整测试均通过。没有为测试放宽来源门禁。负向 E2E 日志由预期 mock fixture 产生。
- `已验证` 本节记录的是 K5 候选执行接线前的状态快照：CLI 当时只传到只读预检，抽取器从 `Config` 取路径且没有持久请求检查点。该缺口已由上方 `2026-11-23 当前续接：K5 候选生成与请求恢复` 处理。
- `已验证` 全书抽取器没有跨请求持久检查点；批次结果在进程内存中累积，所有生成/综合完成后才写三份草稿。OpenAI 客户端调用未显式传 `max_retries`，本机 SDK 默认值为 2；超时可能导致同一请求重试，整次重跑也会重新发送已成功批次。执行入口接入前须实现并发锁、请求前 intent、逐批响应检查点和 `unknown` 结果禁止重发；现有只读预算预检可继续使用。上述结论来自源码和本机 SDK 签名检查，没有读取配置或发起 Provider 请求。
- `未验证` 没有读取 `.env`、API profile、Credential Manager、书籍正文或受保护 JSON；没有真实 Provider 请求。配置所有者仍需为实际模型提供可审计生产方来源证据，并核验/显式迁移本地 v1–v4 profile。活动 endpoint、allowlist、TLS/HTTP 选择、模型兼容、tokenizer/context、调用及费用预算和真实译文质量未知。
- 本节记录形成时，R6 的本地代码、契约测试和回归已完成；后续 K5 本地候选执行增量见本文件顶部。真实预检仍须先取得与实际 model ID 匹配的 tokenizer、context/output/message/safety/call 上限和费用预算，并由配置所有者本机核验活动 route 与 allowlist。缺任一项时停在只读/合成阶段。真实 Provider 试点及项目端到端验收尚未完成。
- 复验命令：`.venv\Scripts\python.exe scripts\run_unit_tests.py`；`.venv\Scripts\python.exe tests\run_tests.py`。

## 2026-11-23 续接：R6 未分类数据类别门禁

- 当前工作分支：`codex/translation-workflow-audit-20261117`，HEAD 仍为 `2f36fe47cbc366f97458a470499f426faf9bb3f1`；本轮代码/测试/文档修改尚未提交。继续保留原有文档 dirty changes 和受保护未跟踪 `downstream_freshness_ai_index_refreshed_2026-11-17.json`；该 JSON 未读取、修改或清理。
- 新增 `evaluation_samples` 高暴露默认：类别存在，但无生产调用点、样本组成和脱敏状态未定义；unknown/domestic 即使有类别 grant 或 loopback endpoint 也拒绝，显式 overseas 且授权后可通过。本续接后的当前工作树全量非 E2E runner 为 950 项运行、6 项 Windows 能力跳过、0 失败（127.065 秒）；loopback mock E2E 为 7 项通过（235.338 秒，退出码 0）。
- 当前字段盘点：M0 metadata schema 中 `work.title/catchphrase/introduction/genre`、`work.tags.*`、`chapter.*.title`、`episode.*.title` 都是自由文本，按 `source_text` 发送；逐项分类均为 high，low whitelist 为空。没有读取真实 metadata 值。新字段默认 high；未来只有稳定 field ID、有验证的值约束/脱敏规则和测试后，才讨论降级。详见[模型/API 字段盘点](../model-provider-configuration-plan.md#当前-metadata-字段暴露盘点)。
- `已实现` legacy direct-provider 可通过 `TRANSLATORAI_MODEL_ORIGINS` 按 `(provider ID, request model ID)` 显式登记来源证据；未登记组合仍为 unknown，profile 不会自动迁移。请求模型 ID 会贯穿 pipeline、知识和 metadata 的 OpenAI-compatible client gate；v5 embedding 的来源字段可随 runtime JSON 通过配置解析与请求授权检查，不完整字段失败关闭。接口和格式见[模型/API 方案](../model-provider-configuration-plan.md#legacy-direct-provider-来源登记)。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_embedding_provider_unit tests.test_pipeline_contracts.TestProviderDataPolicy -q`：60 项通过（最终复验 2.287 秒）。测试使用合成来源和 mock embedding，不读 `.env`、profile 或凭据。
- `已验证` `.venv\Scripts\python.exe -m compileall -q api_pool.py embedding_provider.py tests\test_api_pool.py tests\test_embedding_provider_unit.py`、`.venv\Scripts\python.exe -m pip check`、`git diff --check` 和 5 份修改 Markdown 的本地链接目标检查通过。loopback E2E 的 content-filter/段落错配日志来自预期负向 fixture；未连接真实 Provider。
- 下一步：实际来源证据仍须配置所有者核验并写入 registry/profile；旧 profile 的显式 v5 迁移与本地 endpoint/allowlist 继续未验证。R6 代码入口及本地回归已完成，按依赖推进 K5 tokenizer/context/预算预检。不得推断模型生产方或读取本机私有 profile。
- R6 当前实现：API profile 升至 v5，生成池与 embedding 记录 `model_origin_class`、生产方、证据和核验日期；高暴露类别仅允许 `overseas`，来源 unknown/domestic/缺失均 fail closed，随后照常检查 Provider category allowlist。local endpoint 也不豁免来源门禁。
- R6 分类增量历史检查点：`evaluation_samples` 没有生产调用点，且其样本组成/脱敏状态未定义；按路线图未知暴露 fail closed 原则将它归为高暴露，unknown/domestic 即使类别已授权、或使用 loopback 也会拒绝。该前序增量定向回归 195 项通过，metadata route 来源门禁测试 1 项通过，全量非 E2E 946 项运行、6 项跳过；最新总量以本续接的 950 项及 7 项 E2E 记录为准。
- 兼容和迁移：旧 v1–v4 `load_profile` 结果保持旧结构；v1–v3 显式职责拆分直达 v5，v4 可单独显式升级来源。迁移备份不含 Key，原凭据引用保持有效。仍未读取或迁移本机私有 profile。legacy direct-provider/env route 未登记来源时归为 unknown，不能发送高暴露文本；registry 不依据 Provider alias/URL 猜来源。
- 本轮修改还包括 E2E 合成来源适配器 `tests/run_pipeline.py`、`tests/run_aligner.py` 与 `tests/test_e2e.py`；生产代码未为通过测试而放宽门禁。完整续验见[2026-11-23 开发记录](../development.md#2026-11-23-r6-legacy-provider-来源登记与-embedding-runtime-修复)；本次 runner 覆盖全部非 E2E 测试和 7 项 loopback mock E2E，负向 fixture 日志属于预期测试输出。
- 静态检索确认当前 pipeline、embedding 与 metadata Provider 请求出口均经过统一授权门禁；当前 metadata 字段族已全列为 high、low whitelist 为空。未读取用户 profile、凭据或书籍正文，没有 Provider 外发。
- 下一步：如需将 metadata 字段降级为 low，先由配置所有者批准精确 field ID、内容约束和脱敏/验收标准，再实现白名单门禁；否则保持现状 high。legacy direct-provider 配置入口已实现，仍待配置所有者提供来源证据；profile 核验/迁移同样由配置所有者在本机完成。之后再推进 K5 tokenizer/context/预算输入。不得读取用户 profile 或书籍正文，不得外发内容。当前本地测试可复跑：`.venv\Scripts\python.exe scripts\run_unit_tests.py`，`.venv\Scripts\python.exe tests\run_tests.py`。
- 已知阻塞：实际模型来源必须由配置所有者提供可审计依据；用户本地 profile、当前 endpoint/allowlist、tokenizer/context、费用预算、真实服务兼容和 Ubuntu TUI 仍未验证。没有新的决策输入要求，本阶段可继续本地合成实施。

## 目标与依据

继续实施本地统一翻译入口和 API 配置职责拆分。须结合以下已读取资料和当前源码判断，不把旧计划视为现状：

- 参考会话：`01a1d41d-9f87-74b1-9589-421496c452ed`（翻译工作流文档体系）、`01a1d5a2-a18a-7381-b24a-82fc4d5d4894`（翻译工作流计划方案）、`01a1d61a-aea8-7e22-9fec-57ae32f0fc21`（旧开发实施及 2026-11-17 来源输入边界更正）。
- 当前实施方案：[统一交互 CLI/TUI 开发计划](../unified-interactive-cli-plan.md)。
- 当前接口与路由：[模型与 API 配置方案](../model-provider-configuration-plan.md)、`api_pool_store.py`、`pipeline.py`、`scripts/configure_api_pool.py`。

## 2026-11-22 最新续接：单话审核与受控发布闭环

- `/translation-review-record`、`/translation-review-prepare`、`/translation-review-finalize` 和 `/translation-publish` 已接入 `translator_cli.py`。顺序为：先记录三阶段决定，再重新准备绑定当前最终 candidate 的 checklist，然后 finalize 全部八项发布检查，最后发布。prepare 和 finalize 避免在 record 前创建的旧 schema checklist 与决定链脱节。
- 人工决定要求 policy、当前 candidate SHA-256、reviewer 声明、UTC 时间、返工上限和逐项 verdict；`fail` 必须映射到 policy issue code。Finalize 还要求独立性确认和八项全 pass；它保留 pending 模板，在 `ReviewApprovals/` 生成 create-only 的最终回执。发布前既有 publisher 重验来源、candidate、review 和 policy。
- 端到端合成测试实际调用本地脚本并验证发布字节及 receipt。未在真实项目 run 上记录审核或发布译文；AI reviewer/rework、知识候选生成/AI 审核或 Provider 翻译仍未接入。引用计划会话中用户报告 API 池向导已保存配置和 Windows 凭据引用、但职责粒度较粗；本次未读取本地 profile/Credential Manager，也未验证端点兼容、实际 role migration、allowlist 或连通性。
- `已验证` 本机逐行 CLI `/status` 报告已保存 API profile；源码仅检查 `default_profile_path().is_file()`，没有读取 profile 内容或凭据。profile 版本、职责路由/迁移、allowlist、端点连通性及服务兼容仍未知。
- `未验证` Ubuntu TUI：当前 WSL 只列出 `docker-desktop`，Docker Desktop Linux Engine named pipe 不存在；本轮没有可运行的 Ubuntu shell/container，未执行 Linux 验收。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_translation_review -q`：131 项运行、2 项 Windows 能力跳过、0 失败；完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：929 项运行、6 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过、退出码 0。E2E 负向用例打印的 content-filter/段落错配 traceback 是预期 fixture 日志。`py_compile`、两个 CLI `--help` 和 `pip check` 通过。
- `已验证` Windows 当前终端交互 TUI 实际启动并显示菜单，Ctrl+C 后以退出码 0 恢复光标和终端状态；没有启动任何配置、路径或写入动作。逐行回退也已实际处理 `/help`、`/quit`。
- `已验证` 新增 CLI 回归在 42×16 虚拟终端运行 21 项菜单，模拟 19 次向下导航并成功选中退出；证明短视口下键盘滚动可达，不作为物理终端视觉验收。
- 下一步：在实际更窄的终端验收布局，并在可用环境手验 Ubuntu TUI；ConPTY 未响应 `COLUMNS=42`、`LINES=16`，本地 PTY 仍是 80 列。取消/子进程失败的适配器测试已覆盖。真实 K5/Provider 试点仍须先取得匹配 tokenizer/model/context/template 与预算，核验活动 route/allowlist，并解决公网 HTTP 数据政策；不得据向导保存或 mock 测试宣称真实服务/语义验收。

## 2026-11-22 当前续接点

- 阶段 2 新增 `/project`、`/project-clear`：路径仅驻留当前 `run_session` 内存，应用前要求显式 `yes`，各已接入检查/预览动作可将其用作默认值并允许单动作覆盖；可选 `knowledge_root` 也保存在会话内；拒绝设置保留原上下文，退出即清空，不写持久配置。
- `已实现` `/knowledge-review-plan` 调用审核脚本的默认只读预检分支且不传 `--execute`；它收集 Knowledge 根目录、已验证 bundle、tokenizer、调用者声明的模型与 token/call 上限，核对候选证据并估算批次数，不估算货币费用、不加载 Provider 配置、不联网、不写文件或输出原文。
- `已实现` `/translation-plan-save` 排他保存不含正文的 AI 计划；`/translation-review-template` 读取当前人读 edition 索引文件并生成 all-pending、content-free 模板；`/translation-plan-approve` 展示映射、要求完整计划 SHA-256 后保存本地回执。三者均展示路径/读写摘要、要求 `yes`，预先拒绝现存输出、以固定 argv/`shell=False` 启动既有脚本，并将成功 artifact 路径只保存在进程内项目上下文。审批 reviewer 标签不能认证身份或语义质量；底层脚本负责原子 create-only 和 SourceArchive 边界。
- `已验证` 三个相关测试模块合计 78 项运行、1 项因 Windows 符号链接能力跳过、0 失败；本次完整非 E2E 回归 914 项运行、6 项 Windows 能力跳过、0 失败（114.722 秒）。CLI/相关脚本 `py_compile`、四个 CLI `--help`、实际逐行菜单 `/help`/`/quit`、`pip check`、7 份 Markdown 相对链接目标和 `git diff --check` 通过。Loopback mock E2E 7 项来自前一流水线增量；本次仅更改 CLI glue，未重跑。
- `已验证` 本次以领域 API 只读复核了已存在的 2026-11-19 计划、2026-11-21 Codex 结构审阅与对应本地回执：88 话，plan SHA-256 `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`，review SHA-256 `92a37df05a2fe6187b4304b79e6620ff8e28794e457700e2c5bb8f345f0e52b8`，v2 receipt 的 review hash 一致。只确认 lineage/结构回执，不认证 reviewer 身份或人工语义验收；没有创建新计划、审核或回执。
- `未验证` 在 `D:\OWN\Programming\AI\TranslatorAI` 树下未找到 tokenizer JSON；常见 Hugging Face/ModelScope 用户缓存目录不存在。搜索未覆盖任意其他磁盘或自定义目录，活动模型、route、allowlist 和预算仍未知。
- `已实现` `/translation-review-prepare` 为显式 run 中的单话候选调用既有审核模板工具；本地核验 run/source/candidate 后，在 `Reviews/` 生成或幂等核对所有决定为 `pending` 的版本绑定 checklist。新增可选会话默认 `translation_run`；子进程失败/中断时不更新上下文并提示检查 run 的 `Reviews/`。
- `已验证` `tests.test_translator_cli tests.test_translation_review` 共 120 项运行、2 项 Windows 能力跳过；覆盖参数/argv、确认取消、上下文与失败行为，以及领域模板 freshness/冲突契约。没有对真实 run 写入审核文件。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 918 项运行、6 项 Windows 能力跳过、0 失败（111.363 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 的 loopback mock E2E 为 7 项通过（220.665 秒，退出码 0）。CLI 源码/测试编译、入口帮助、逐行 `/help`/`/quit`、`pip check`、本地文档链接与 `git diff --check` 通过。
- 下一步可继续本地-only 工作；进入知识审核或正式 Provider 翻译前，仍须确认匹配 tokenizer/model、route/allowlist/预算，并解决下文记录的公网 HTTP 数据政策。计划结构与本地回执不替代人工语义审核或服务验收。

## 基线与已完成

- checkout：`codex/translation-workflow-audit-20261117`，HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1`。
- 新增 `run_translator.py`、`translator_cli.py`、`tests/test_translator_cli.py`；`requirements.txt` 增加 `prompt_toolkit>=3.0.53,<4`。
- 首批菜单与命令 `/api`、`/status`、`/help`、`/menu`、`/quit` 已共用白名单路由。`/api` 以固定 argv 启动现有配置向导并继承终端；`/status` 只检查本地 profile 文件是否存在，不读取配置或凭据。
- 当前 Windows Python 3.14.7 本机交互检查覆盖方向键、Enter、中文菜单、`/help`、`/status`、退出。未在实际菜单中运行 API 保存向导，避免改写本地设置。
- 本轮定向结果：CLI 单测 8 项通过；API 池和流水线契约测试 177 项通过；完整非 E2E 单测 874 项运行、5 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过、退出码 0。新增文件编译、CLI `--help`、`pip check` 和 `git diff --check` 通过。Ubuntu Python 3.14 hosted CI 尚未执行。

## 2026-11-22 API 职责拆分续接

- 起始生产代码 HEAD 仍为 `352d1e5cea3280ac60641f08590e2ef3acda07c1`；本工作树已有 API 池、HTTP 提示、统一 CLI 和多份文档的未提交改动。本轮保留这些修改，并新增 profile v4 角色路由、测试和文档同步；所有改动仍未提交。受保护 JSON 未读取/改动。
- profile v4 独立绑定 `ANNOTATION_MODEL`、`KNOWLEDGE_MODEL`、`INITIAL_MODEL`、`PROOFREAD_MODEL`、`REFLECTION_MODEL`、`STYLE_MODEL`，可选 `FINAL_REVIEW_MODEL`。v1–v3 继续旧三角色和授权规则；显式升级才迁移。默认升级映射为标注/知识→旧校对，反思→旧初译；逐角色改派可选，新增授权逐 Provider 确认，旧 profile 先备份，旧凭据引用不重输。
- runtime 已接入 annotation、reflection 和独立知识抽取路由；未配置新 role 时环境变量/旧 profile 兼容回退。AI 返工仍用校对 role，终审仍用最终 reviewer；元数据入口仍按本次 `--model-id`，没有新增持久 metadata role。
- 本次定向测试：API 池 31 项、流水线契约 150 项、知识抽取 41 项通过。完整非 E2E 回归 878 项运行、5 项因 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过、退出码 0。`pip check`、修改源码/测试 `py_compile`、11 份相关文档的本地链接目标检查和 `git diff --check` 均通过。E2E 的 content-filter/段落错配日志来自预期负向 fixture。

## 2026-11-22 统一 CLI 阶段 2 只读来源校验

- 在既有 `/api`、`/status` 首批入口上，新增 `/source-check`、`/editions-check` 和 `/knowledge-plan` 菜单项。来源清单动作只核验显式 manifest 列出的哈希；edition 动作显式收集来源归档、catalog、人读版、AI 版以及可覆盖的 manifests/index，复核 lineage/清洗结果且原文读取上限 128 MiB；K5 动作显式收集 verified bundle、tokenizer、模型声明、可覆盖的 manifests 和各项预算，调用不读凭据、不联网、不写候选的现有预检器，但会在本地读取所选 AI bundle 原文。三项均展示数据/副作用摘要并要求输入 `yes`，使用固定 argv 和 `shell=False`。
- 验证：`.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_source_manifest tests.test_source_editions tests.test_knowledge_extraction_plan -q` 为 73 项通过；覆盖菜单注册、固定 argv、含空格及 Unicode 路径、取消/确认/中断、预算参数拒绝及底层来源/预算契约。`py_compile`、两个 validator/预检器 `--help` 和 `git diff --check` 通过。另以不存在的临时根目录运行来源清单逐行菜单集成检查，验证实际子进程失败后返回菜单；没有对真实项目数据执行统一入口或 K5 预检。
- 该阶段记录时仍为`部分实现`：尚无跨动作项目上下文、知识 provenance/TM 检查或候选/翻译动作。此后已逐步接入 provenance/TM 检查及当前会话项目路径；K5 的匹配 tokenizer/context/template、活动 route、allowlist 与费用限制仍未确认，不能运行真实 bundle 预算预检或 Provider 工作。

## 2026-11-22 知识与 TM provenance 审计续接

- 保持 checkout `codex/translation-workflow-audit-20261117`，HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1`。工作树继续包含前序 API、文档、CLI 未提交修改；既有受保护 JSON 未读取、修改或清理。本次新增统一 CLI `/knowledge-check`、`/tm-check` 以及两个 validator 的显式 bundle/path 模式。
- `/knowledge-check` 调用 `scripts/validate_knowledge_provenance.py`，要求输入来源归档、catalog、完整 checkpoint、bundle-set、manifests、人读/AI 根目录与知识 provenance。含 `book_bundle`/`source_input_file` 的 provenance 必须与当前 verified bundle identity 一致，并依 verified AI edition map 审计来源哈希；旧版直接原文审计仅适用于不含 AI 输入映射的 provenance。
- `/tm-check` 调用 `scripts/validate_tm_provenance.py` 的显式参数模式，通过 `verify_ai_edition_index` 建立已验证 source map，再检查显式 TM 文件和译文目录。该入口不调用 `Config.load_config`。既有 `--project`/`--config` 模式仍兼容，但读取项目配置路径可能读取 `.env`，不得接到此统一 CLI 动作。
- 定向验证：`tests.test_translator_cli tests.test_knowledge_provenance_audit tests.test_tm_provenance_unit tests.test_source_pipeline_linkage tests.test_source_editions tests.test_book_bundles` 共 102 项通过；相关 Python 文件 `py_compile`、两项 validator `--help` 与 `git diff --check` 通过。bundle/index CLI 胶水使用 mock loader/index，底层真实结构由 `test_book_bundles`、edition 和来源审计合成用例覆盖；未对用户真实数据执行命令。
- 阶段 2 继续为`部分实现`。其后新增的 `/project` 与 `/project-clear` 及其测试见本检查点顶部“当前续接点”及最新开发记录。Provider/写入动作仍需单独确认参数、授权、副作用与恢复契约。真实 K5 预算/Provider 执行仍受匹配 tokenizer、endpoint、allowlist 和费用预算阻塞。

## 2026-11-22 翻译计划预览续接

- 当前阶段 2 新增 `/translation-plan`，显式收集 source root、已有 catalog、已有 translation root、AI edition root 和 manifests；通过固定 argv 调用 `scripts/run_kakuyomu_workflow.py --plan-only --source-edition ai`，省略 `--config` 与会写新文件的 `--plan-output`。底层预览核验当前 catalog/manifest/AI edition 与译文目标路径，只输出计划映射（话目 ID/标题、source/translation paths、状态/哈希），不输出原文，不调用 Provider 或写入文件。
- 该动作要求 translation root 已存在；对真实 source/catalog/AI edition 未执行。定向 `tests.test_translator_cli tests.test_kakuyomu_translation_plan` 40 项通过，入口源码/测试编译、计划器 `--help` 和 `git diff --check` 通过。
- 该记录形成时阶段 2 仍`部分实现`：各动作要求显式路径，尚无跨动作 project context；未接入候选生成、知识审核、正式翻译、审阅/发布或 EPUB 工作流。后续实施已加入仅当前会话有效的路径上下文，当前状态见本检查点顶部。

## 必须保留的工作区修改

启动本任务时已存在以下未提交 tracked 修改，均保留，未做重置或清理：

- `README.md`、`api_pool.py`、`api_pool_store.py`、`pipeline.py`、`requirements.txt`。
- `scripts/auto_extract_knowledge.py`、`scripts/configure_api_pool.py`、`tests/test_api_pool.py`、`tests/test_knowledge_extraction_unit.py`、`tests/test_pipeline_contracts.py`。
- `docs/architecture.md`、`docs/development.md`、`docs/end-to-end-workflow-target.md`、`docs/handoffs/2026-11-15-translation-workflow.md`、`docs/model-provider-configuration-plan.md`、`docs/project-status.md`、`docs/roadmap.md`、`docs/source-ingestion-and-publication-plan.md`、`docs/translation-workflow.md`、`docs/unified-interactive-cli-plan.md`。
- 启动时已有未跟踪 `run_translator.py`、`translator_cli.py`、`tests/test_translator_cli.py`；本任务在其上继续接入菜单动作、上下文及测试。`downstream_freshness_ai_index_refreshed_2026-11-17.json` 是既有受保护未跟踪文件；未读取、修改、暂存或清理。
- 本任务新增/修改的显式知识与 TM validator 模式及其测试为 `scripts/validate_knowledge_provenance.py`、`scripts/validate_tm_provenance.py`、`tests/test_knowledge_provenance_audit.py`、`tests/test_tm_provenance_unit.py`。本任务新建本文档。

启动阶段时本工作树另有 CLI 源码/测试和依赖的新增文件；2026-11-22 续接另补 `/source-check`、`/editions-check`、`/translation-plan`、`/knowledge-plan`、`/knowledge-check`、`/tm-check` 与合成用例，并更新 README、`docs/architecture.md`、`docs/development.md`、`docs/unified-interactive-cli-plan.md`、`docs/project-status.md`、`docs/roadmap.md`。新增 validator 显式模式涉及 `scripts/validate_knowledge_provenance.py`、`scripts/validate_tm_provenance.py`；测试增量涉及 `tests/test_translator_cli.py`、`tests/test_knowledge_provenance_audit.py`、`tests/test_tm_provenance_unit.py`。均未提交。

## 未决边界与风险

- 用户确认可以由用户显式允许 HTTP。本轮据此实现逐 endpoint、当前进程有效的 opt-in：API/embedding 向导针对公网 HTTP 说明风险并要求精确输入 `yes`；加载已保存 profile 时先逐 endpoint 确认，再读取凭据；同意位不写入 profile，拒绝时不读取 Key。默认仍拒绝；直接 `TRANSLATORAI_API_POOL` 环境 JSON 需将目标项的 `allow_insecure_http` 明确设为布尔 `true`。HTTP 不提供传输机密性或完整性，Key 和请求/响应可能被中间方读取或修改。没有读取当前私有 profile、访问此类 endpoint 或外发任何内容。
- 用户报告 API profile 已保存在当前用户本地配置位置，向导输出称 Key 已进入 Windows Credential Manager；本轮只用只读状态命令确认 profile 文件存在。没有打开 profile、读取 Credential Manager、核实 endpoint/model/grants，故该配置细节仍是用户报告，不是本轮独立验证。
- 新职责已接入 profile v4；模型目录、多协议适配、reasoning 参数和 metadata 长期 role 仍未实现。真实 metadata 执行继续要求每次显式 `--model-id`。
- 真实 Provider 试点仍缺少服务兼容与费用/调用上限的当前证据；不能由“配置已保存”推出可用或适合全书执行。

## 2026-11-22 综合自检增量

- `已实现` `pipeline.validate_provider_base_url` 默认拒绝公网 HTTP，只有明确传递当前 endpoint 的 opt-in 才放行；loopback HTTP 继续用于本地服务。API 池与 embedding 向导均提供 per-run 确认；profile 不保存同意位。相关 38 项 API 池、62 项 Provider/embedding 定向测试和编译通过；最终全量测试数字以本任务总结为准。
- `已验证` 当前工作树全量非 E2E 940 项通过、6 项 Windows 能力跳过；loopback mock E2E 7 项通过；`compileall`、`pip check`、`git diff --check` 通过。上文各阶段测试数字仍是增量历史证据，不替代当前工作树复验。

## 续接顺序

1. profile v4 的 API 池、流水线、知识抽取定向测试，完整 878 项非 E2E、7 项 loopback mock E2E、依赖/编译检查均已完成并记录；代码变化后再按影响范围重跑。
2. 统一 CLI 已接入 K5 `/knowledge-generate` 路径绑定、双确认和请求账本；本地合成回归结果见本文件顶部。AI reviewer/rework、Provider 翻译、正式知识审核/发布仍未接入；路径上下文仅保留至本进程退出。
3. K5 真实执行需要配置所有者提供与实际 request model 匹配的 tokenizer 路径/来源、context/output/message/safety/call 上限和费用预算，并在本机确认活动 route 与 allowlist。输入齐备后先用 `/knowledge-generate` 执行只读预检，确认准确候选目录与外发类别后再确认 Provider 调用。目前没有 bundle-bound reviewed 全书知识或正式翻译 run。
4. 真实 Provider 试点仍需配置所有者核验实际 endpoint 身份、账号授权、模型兼容与预算；使用公网 HTTP 时必须逐 endpoint 显式同意并接受明文传输风险。没有这些当前证据前只做本地/合成工作。
5. 对 Windows 窄终端、Esc/Ctrl+C、长任务、子进程结束和终端恢复做人验收；有 hosted runner 时再验证 Ubuntu Python 3.14。

执行入口：`.\.venv\Scripts\python.exe run_translator.py`；逐行回退：`.\.venv\Scripts\python.exe run_translator.py --line-mode`；帮助：`.\.venv\Scripts\python.exe run_translator.py --help`。

## 2026-11-24 当前断点：Windows metadata M1 loopback TTY

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。工作区有此前未提交的代码、测试和文档修改；本轮只扩展 `tests/run_windows_metadata_tui_smoke.py` 与同步开发/状态/计划/交接记录，未暂存、提交、回滚或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已验证` M0 Windows 键盘 TUI 创建 8-field source-bound plan：`.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py`。M1 Windows TUI 通过统一 `metadata-generate` 菜单执行只读预检、显式请求确认并生成候选：`.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py --m1-loopback`。两次 smoke 最终均退出码 0。
- `已验证` M1 用临时 profile v6、精确匹配的 tokenizer/capability 和 synthetic session env；profile secret 写入走内存 stub。Loopback 服务只绑定 `127.0.0.1`，单个 Chat 请求覆盖计划全部 8 个字段。候选 provenance 绑定 `pool-main`/synthetic model，candidate verifier 通过且状态为 `review_pending`；正文哨兵未出现在请求/candidate、源计划字节未变、API Key 未出 profile/candidate。没有使用 Credential Manager、用户 profile、真实书籍或外网。
- `已验证` 定向 `tests.test_api_pool tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_model_capability_store`：136 项通过；`tests.test_metadata_translation tests.test_book_bundles tests.test_translator_cli`：157 项运行、1 项跳过、0 失败。整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1160 项运行、9 项跳过、0 失败（119.808 秒）。Harness `py_compile`、`--help` 与 `git diff --check` 通过。
- `未验证` 此 loopback 证据不表示真实 Provider/模型兼容、身份、能力、费用或语义质量。M2 最终审核回执、M3 publish、M4 EPUB candidate 的 TTY 仍未验证；M1 external import 与 M2 pending review-template 的新验收见下方断点。Notion/Pandoc、真实作品和人类审核未执行。此前 M0 路径输入约定已由 harness 改为显式打印 source-root-relative catalog/checkpoint/bundle 路径。
- 下一步：按总计划继续 Windows metadata M2 finalize/receipt、M3 publish 与 M4 EPUB TTY；最终决定必须保持为明确的人工输入/审核，合成 `pass` 只能证明格式和绑定，不算人类批准。W5 真实 Provider/用户 profile、Ubuntu TTY/Linux Secret Service 仍需配置所有者与对应环境，未获授权前保持未执行。

## 2026-11-24 当前断点：Windows metadata M4 missing-artifact refusal TTY

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；工作区有此前未提交修改，本次只扩展 metadata TTY harness 与对应开发/状态/计划/交接文档，未暂存、提交、回滚或清理。受保护的 freshness JSON 未读取或修改。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py --import-review-template` 实际 Windows 键盘 TUI：M1 `metadata-import` 输入完整 8-field synthetic manual translation 并 create-only 生成 `review_pending` candidate；随后 M2 `metadata-review` 的默认 prepare 分支生成 source/plan/candidate-bound pending template。生产 candidate/template verifier 通过。
- `已验证` 所有模板质量检查为 `pending`；reviewer/time 均为空；没有生成 receipt 或发布。计划和译文输入字节不变，正文哨兵未进入输入/candidate/template，临时 API profile 和 capability registry 不存在，Provider 调用数为 0。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py --pending-finalize-refusal` 再次经统一 TUI 导入并创建 pending template，随后真实尝试 finalize 和 publish。Harness 断言 stderr 同时包含两项领域拒绝标记、无 finalize receipt/Metadata artifact、模板字节未变化；命令退出码 0。
- `已验证` `tests.test_metadata_translation tests.test_book_bundles tests.test_translator_cli`：157 项运行、1 项跳过、0 失败；Harness `py_compile`、`--help`、`git diff --check` 通过。整仓非 E2E 1160 项/9 项跳过结果来自本轮新拒绝模式之前；本轮只增改测试 harness 与文档，生产代码未变。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py --unapproved-epub-refusal` 曾通过 Windows 键盘 TTY：完成上述导入/待审模板步骤后实际尝试 M4 candidate，missing approved artifact 产生 `FileNotFoundError`；Harness 断言 artifact/output 不存在、EPUB catalog 字节不变、无 overlay 临时目录。Python executable 作为 Pandoc sentinel 输入，失败发生于 Pandoc 前。
- `已验证` 本轮 `.venv\Scripts\python.exe -m unittest tests.test_metadata_translation tests.test_book_bundles tests.test_translator_cli -q`：157 项运行、1 项跳过、0 失败；Harness `py_compile`、`--help` 与 `git diff --check` 通过。整仓非 E2E 1160 项/9 项跳过结果是本轮新 M4 拒绝模式之前运行的历史结果，不重复计为本轮验证。
- `未完成` 本轮对 M4 拒绝模式的额外复跑因真实 TTY 未自动输入交互按键而等待，后由 Ctrl+C 中止；不计为通过，也不覆盖此前成功运行记录。
- 下一步：M2 成功 finalize 必须由人类对全部字段逐项提供判断和理由；没有操作者决定前不得创建通过回执。收到真实审核结果后再验证成功 publish、M4 approved-artifact EPUB build 与 consumer。真实 Provider/用户凭据、Notion/Pandoc、Ubuntu TTY 与 Linux Secret Service 保持未验证。
