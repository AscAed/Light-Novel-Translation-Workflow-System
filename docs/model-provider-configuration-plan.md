# 模型与 API 配置方案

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

`已验证` 该 v4 增量起始基线为分支 `codex/translation-workflow-audit-20261117`、HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1` 加未提交工作区修改；后续当前 schema v5 来源增量见本文顶部。该历史增量定向回归 `tests.test_api_pool` 31 项、`tests.test_pipeline_contracts` 150 项及 `tests.test_knowledge_extraction_unit` 41 项通过；完整回归及 mock E2E 结果见[本次开发记录](development.md#2026-11-22-api-池职责拆分-v4)。未读取本机 profile、Credential Manager 或 Key，未连接 Provider；合成测试不证明真实 endpoint、模型质量或费用。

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
| 作品/章节元数据翻译 | 有候选生成、审核和发布工具，但没有持久化独立 Translator role。 | 逐字段判断；标题、Tag 等结构短字段通常可为低，概要或含敏感描述的字段按高；要求中日并列、保留来源和字段级审核。 | 增加持久 `METADATA_TRANSLATION_MODEL` 常规槽，复杂字段可选升级槽。GPT Luna 可作为常规候选，GPT Terra 或 Claude Haiku 可作为复杂候选；协议适配和字段实测前不设默认。 |
| 上下文标注（说话人、指代、叙述视角） | API 池已有独立 `ANNOTATION_MODEL`。 | 使用章节原文/批准知识时为高；要求日语语境理解、结构化输出、段落定位。 | GPT Luna 常规候选；复杂人物视角/歧义可选 GPT Terra。按来源资格筛选；国内模型只用于严格筛除敏感内容后的低暴露任务。 |
| 全书/单话知识抽取与跨批综合 | 有 `KNOWLEDGE_MODEL` 和分批候选流程；生成、综合与语义完整性不能等同于审核。 | 全书原文、证据和情节摘要为高；需长程一致、证据定位、冲突保留和结构化输出。 | GPT Luna 常规候选；复杂跨话人物/因果冲突可选 GPT Terra 或 Anthropic 适配后的 Claude Haiku 对照。 |
| 知识候选审核 | 有候选审核流程，但配置是否独立于知识生成模型须按当前实际调用核验。 | 候选、证据原文及已有知识通常为高；要求逐条证据核对、冲突/不确定升级，不能仅凭格式正确批准。 | 规划独立 `KNOWLEDGE_REVIEW_MODEL`，避免抽取者自审；GPT Luna 作常规候选，复杂冲突可选 GPT Terra。通过 Decision 1 的封闭标签/分值可作为辅助信号，不能单独发布知识。 |
| 初译 | API 池已有独立 `INITIAL_MODEL`。 | 原文和批准知识为高；“信”优先、段落完整、人物声线稳定。 | GPT Luna 常规候选；高歧义/跨话依赖可选 GPT Terra。常规与复杂模型都须通过相同样本的忠实度门槛。 |
| 忠实度/语义校对 | 有 `PROOFREAD_MODEL`，执行质量检查并可能给 findings。 | 原文、译文和知识为高；重视漏译/误译召回、错误定位、严重度和证据。 | 将校对保留为独立 `PROOFREAD_MODEL`；GPT Luna 常规，复杂问题可选 GPT Terra。 |
| 定向返工 | 当前 AI 返工复用 `PROOFREAD_MODEL`，与发现问题不是同一职责。 | 原文、译文、findings 为高；只修改命中段落且不破坏格式/未命中段落。 | 拆为 `REWORK_MODEL` 常规槽和可选复杂返工模型；GPT Luna 常规候选，复杂因果修订可选 GPT Terra。重审必须使用独立校对路由；修订后重新执行门禁。 |
| 反思重译 | 有可选 `REFLECTION_MODEL`，其运行受当前模式开关约束。 | 原文、现有译文、问题和知识为高；针对未解决问题重译，须遵循“信”优先。 | 常规 GPT Luna；多问题/冲突可选 GPT Terra。不得将 reflection 当作无审查的最终版本。 |
| 文风润色与读者排版 | 有 `STYLE_MODEL`；语义润色与纯格式整理尚未完全分离。 | 语义润色输入若含章节译文/原文即为高；只做换行、标题、样式的确定性排版不需 AI。 | GPT Luna 常规、GPT Terra 作为复杂候选；格式操作优先由确定性代码完成，语义改动后必须复核忠实度。 |
| 阶段审核与最终审核 | 有独立终审路由与双次审核/返工/发布机制，但不是逐职责校对 Agent。 | 审核完整原文/译文时为高；需逐项依据、严重度、稳定收敛和与候选生成端点的独立性。 | 常规候选用与当前生成 route 不同的 GPT Luna/Claude；复杂争议可选 GPT Terra。Decision 1 仅辅助封闭式 checklist，不取代文本审查、返工或最终质量门禁。 |
| 检索/向量嵌入 | 有独立 Gemini/OpenAI-compatible embedding 绑定和共享适配器，代码使用 Gemini Embedding 2 标识；当前私有绑定未核验。 | 发送原文/译文片段时一律为高；embedding 不会使内容脱敏。 | 目标默认采用 Google 官方 Gemini API + Google Gen AI Python SDK，并把 `gemini-embedding-2` 作为向量职责的标准配置候选；只有用户显式配置且授权后实际调用。价格、配额、端点和已有向量兼容性需验证；失败时用可审计的词面检索/停止，不伪造向量。 |
| 封闭选项分类/评分 | 未找到 Gemini Decision 1 的项目调用点。 | 不含正文的结构化 finding 或 rubric 可为低；传入全文、敏感摘录或由其可还原的上下文则为高。 | 目标默认配置官方 Google Decisions API + Google SDK 的 `gemini-decision-1`；只承担封闭 yes/no、有限选项、固定 rubric 评分、非决定性预筛/路由。结果作为辅助，需保留 confidence/uncertain 升级；不得用于翻译、开放式抽取/解释、改写或唯一发布批准。 |
| 运行汇总、哈希、完整性、用量与费用 | 以确定性程序和结构化响应为主。 | 不需要传正文；按最小结构状态处理。 | 不新增生成 Agent。金额只按用户录入价格和真实 token 用量估算；无 usage/价格时报告未知。 |

**提供方来源标签的候选初始映射**：按用户提出的厂商来源规则，GPT/OpenAI、Claude/Anthropic、Gemini/Google 暂标 `overseas`；Qwen/Alibaba、GLM/Zhipu、DeepSeek 暂标 `domestic`。这是配置目录初始化建议，实施时须保存所依据的模型生产方公开资料/用户确认以及核验日期；渠道商 JOJO、JYQF 或其他中转站不改变模型生产方标签。模型身份/来源未能确认时必须为 `unknown`，不能仅凭别名或端点 URL 赋值。国内模型仅能进入 `low` 暴露任务候选，例如经过字段白名单确认的非敏感元数据翻译；当前 M0 的作品自由文本、标签、章标题和话标题均分类为 `high`，low whitelist 为空，不能据此路由给国内模型。在 R18 作品中，正文、摘要、术语解释和章节知识不因“只做分析/审核”自动降为低暴露。

### Gemini Embedding 2 与 Gemini Decision 1

项目已在 `requirements.txt` 声明 `google-genai`，`embedding_provider.py` 通过 Google SDK 调用 `models.embed_content`，并使用模型标识 `gemini-embedding-2`；API 池向导允许独立设置 embedding，但是否启用取决于用户配置。当前没有找到 Decision 1 的调用代码。用户提供的 Gemini 配额为参考值，不是本机项目额度；用户价格表没有两项的人民币报价。Google 官方资料将 Embedding 2 定位为多模态向量嵌入，Decision 1 / Decisions API 定位为封闭选项与 rubric 决策，而非文本生成。公开资料访问日期：2026-11-22。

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

| 阶段 | 目标、依赖、交付物 | 验收标准 | 风险与降级 |
| --- | --- | --- | --- |
| R6 来源与风险契约 | 依赖现有数据类别/Provider allowlist；确定模型生产方来源字段、low/high/unknown 暴露定义、R18 内容任务映射、用户已确认的信任前提记录方式。交付模型来源目录和逐职责输入/暴露矩阵。 | 覆盖所有现有调用点及新增职责；每类数据有来源/暴露等级；中转端点与模型厂商分开表示；unknown 对 high 暴露失败关闭。 | 仅由文件名或模型名称推断会误路由；来源不明时禁用高暴露路由，先允许合成数据契约工作。 |
| R7 职责与双模型绑定 | 依赖 R6；保留现有六职责兼容映射，新增 metadata、proofreading/rework 分离、knowledge review 等持久职责；为职责定义常规模型和可选复杂模型槽。交付 schema/profile 迁移规范与用户确认摘要。 | 合成迁移保留 v1–v4 路由/授权/凭据；旧绑定不静默重路由；每个调用点唯一落到职责；缺少必需模型、复杂模型资格不符或授权不足时可预期拒绝。 | 槽位膨胀、重复调用与费用增加；先仅实现已有调用点需要的职责，复杂模型默认不触发。 |
| R8 风险门禁与复杂度路由 | 依赖 R6–R7；向导逐职责展示数据类别、暴露等级、来源资格、常规/复杂候选和升级原因；请求前按风险优先、复杂度其次选模。 | 合成测试覆盖 domestic/overseas/unknown × low/high/unknown × normal/complex 组合；高暴露绝不发送 domestic/unknown；内容拦截不回退；复杂模型只在显式规则触发并且授权后运行。 | 风险分类错误会外发不合适内容；正文默认 high、字段白名单优先，分类器不合格则停止/人工升级而非先发给国内模型分类。 |
| R9 Google 原生能力 | 依赖 R6–R8 的 Provider 来源/授权和 Google SDK 兼容性验证；把 Gemini Embedding 2 设为 embedding 默认候选并增加 Decision 1 独立 Decisions API binding。 | Windows/Ubuntu Python 3.14 合成 contract tests 验证 SDK 请求、响应、错误、配额/usage 未知态；真实端点先用无书籍样本。embedding identity 变更可隔离旧向量；Decision 1 不能写自由文本/批准知识。 | 配额/价格或 endpoint 政策未知；未配置/不可用时继续词面检索或关闭 Decision 辅助，不阻塞生成模型与确定性校验。 |
| R10 协议与推理策略 | 依赖现有 P1–P3 的模型目录和适配器计划；维护 Chat、Responses、Anthropic Messages、Gemini 原生 API 的能力矩阵及四档内部推理意图映射。 | 每个 endpoint/protocol/model/task 通过请求响应合约；未知能力不注入参数；各推理级别映射、降级和错误状态均可复现；现有 Chat 路由作为兼容基线。 | 供应商参数语义不同；不得跨厂商等价映射，适配器缺失时保持既有 Chat/GenerateContent 路由。 |
| R11 评测与分批启用 | 依赖 R7–R10、用户已确认的 AI 职责数据原则和获准测试端点；对职责、暴露度、复杂度、协议和模型做相同样本对照。 | 预先记录忠实度/完整度、术语一致、审核误批准/误拒绝、拒绝/拦截、延迟、token/成本指标；保存所有失败样本摘要和配置身份；仅将通过职责门槛的常规模型作为默认，复杂模型按可测增益启用。 | 公开基准和模型自评不足以证明小说翻译质量；无真实端点时只关闭合成子项，不宣称上线或审查风险已解决。 |

R6–R11 是路线图阶段 0–3 的模型/API 细化工作包，依赖关系与 P0–P5 通用目录/协议计划并行衔接；本节不改变主路线图阶段状态，也不把建议模型写为当前默认。

## 2026-11-20 API 池配置

`部分实现` `scripts/configure_api_pool.py` 在运行现有 Kakuyomu 编排器前交互登记多个 OpenAI-compatible 生成端点、模型 ID 和 Key，为初译、校对/知识抽取、润色分配端点，并可选择一个独立备用端点。可选配置 `FINAL_REVIEW_MODEL`，要求其规范化端点与实际模型 ID 均不同于初译和校对/返工路由；`scripts/review_translation_candidate.py` 可显式执行绑定策略的双次评估，`scripts/run_ai_translation_workflow.py` 可显式执行有限的 finding 定向返工、复审及通过后发布。返工复用 `PROOFREAD_MODEL`，授权 `source_text` 与 `translation_text`；终审模型需获准接收三类翻译数据。该路径只经合成测试，不证明模型质量、语义独立或实际修订效果。现可另行选择 Gemini 或 OpenAI-compatible embedding endpoint/model/Key，并在读取 Key 前单独确认该 Provider 接收 `source_text`。各职责说明能力需求，不声称模型性能已验证。缺少端点、模型、Key 或所需授权时无法执行相关远端调用。

使用 `python scripts/configure_api_pool.py -- <run_kakuyomu_workflow.py 的参数>`；知识候选抽取可使用 `python scripts/configure_api_pool.py --knowledge -- <auto_extract_knowledge.py 的参数>`。其余参数及计划/知识/发布门禁仍由既有入口处理。无参数可配置并选择保存，但不会启动翻译。

本段是职责拆分前的 2026-11-20 路由快照；当前角色与 schema v5 来源字段见本页顶部。该快照中的 `INITIAL_MODEL`/`PROOFREAD_MODEL`/`STYLE_MODEL` 默认映射、终审数据授权和用户界面描述只用于解释迁移来源，不作为当前职责状态。

`未实现` 元数据翻译没有独立 Provider role 或 `INITIAL_MODEL` 自动映射。`scripts/import_metadata_translation_candidate.py` 只导入已准备好的完整双语候选；其 `provider_export` provenance 是输入方声明，不触发或认证 Provider 请求。元数据在线生成必须另行显式定义调用角色，并在请求前核验当前 route、allowlist、匹配 tokenizer 与费用/调用预算；不可将章节初译配置默认解释为 metadata role。

`部分实现` 用户选择保存时，生成池和可选 embedding 配置写入当前用户 `%LOCALAPPDATA%\TranslatorAI\api-pool.json`；Key 保存在当前用户 Windows Credential Manager 中，profile 只存凭据引用及授权。凭据绑定整份配置摘要，配置变更导致绑定不符时拒绝加载；运行期间 Key 进入当前进程环境，可能被子进程继承。配置保存失败时只回收本次已成功写入的新凭据引用，不触碰旧配置/凭据；若清理本身失败，会报告需检查 `TranslatorAI/API` 或 `TranslatorAI/Embedding` 项。schema v1–v4 可加载；确认迁移的 v1 仍可迁到 v2，确认职责拆分的 v1–v3 可迁到 v4。新配置使用旧职责映射时保存为 v2/v3，完整独立职责配置保存为 v4；embedding 字段保持兼容。角色升级备份保留原凭据引用，不在升级时删除凭据。存储依赖 Windows 用户账户及凭据服务，换账户或设备需重新配置；同一账户内运行的程序仍可能访问其凭据。真实端点诊断和真实服务验收仍为计划。不要把真实 Key 放入命令行或聊天。

配置时逐端点明示并确认本次职责所需 `source_text`、`translation_text` 和 `book_knowledge` 类别；备用端点同样须授权。备用仅对连接错误、408/429 和 5xx 尝试一次；内容拦截和认证错误不触发，可能重复计费。当前备用仅覆盖 `UnifiedAgent` 翻译调用，不覆盖独立知识抽取脚本；后者沿用校对模型的主端点。Key、端点、模型兼容性和真实质量未作线上验证。

- API 池增量（R4 前快照）本地验证：`tests.test_api_pool` 11 项通过；`tests.test_api_pool tests.test_pipeline_contracts tests.test_kakuyomu_workflow -q` 164 项通过；当时全量非 E2E 677 项运行、673 项通过、4 项跳过；loopback mock E2E 7 项通过。覆盖生成请求模型 ID、启动预检、未使用端点不取 Key、凭据写入/配置替换失败回滚、主备授权及内容拦截不回退。当前 schema v2、embedding 与迁移验证见[最新开发记录](development.md#2026-11-20-api-池-v2-与可配置-embedding)。测试不访问真实 Provider，不验证渠道兼容、账单或语义质量。

## 2026-11-21 模型目录、多协议与推理强度规划

本节是基于当前仓库基线和供应商公开资料形成的后续计划，不表示模型目录、协议适配或推理强度选择已经实现。调查基线为分支 `codex/translation-workflow-audit-20261117`、HEAD `006b1c5cf4b32b49a4b74cbf1e096be60b95e39c`。本轮只读检查 `.venv` 的 Python 3.14.7 和模块可发现性；未运行测试、读取私有 API profile/Key 或书籍正文，也未连接任何 Provider。

### 当前能力与限制

- `部分实现` `scripts/configure_api_pool.py` 是现有 API 配置入口，可登记多个 OpenAI-compatible 生成端点、手工输入模型 ID、分配当前生成职责、选择备用端点，并可单独配置 Gemini 或 OpenAI-compatible embedding。API Key 通过隐藏输入；保存能力和平台限制见上方 API 池状态。保存配置不等于端点、模型或服务已经验证。
- `部分实现` 截至本节调查基线 `006b1c5c`，`api_pool_store.py` 保存 API 池 schema v2/v3；profile 没有通用生成协议字段。当前职责拆分和 v5 来源字段已在本页顶部记录；生成协议选择仍未实现。embedding 绑定已有独立协议字段。
- `部分实现` `pipeline.py::UnifiedAgent` 的主生成请求使用 OpenAI SDK Chat Completions；Gemini 生成使用单独 Google SDK 路径。`UnifiedAgent.call(enable_thinking=...)` 目前没有把该参数传到模型请求；源码中没有通用的 Responses、Anthropic Messages 或按模型/协议配置 reasoning effort 的适配层。
- `已验证` 当前项目 `.venv` 为 Python 3.14.7；可发现 `openai`、`google`，未发现 `anthropic`、`prompt_toolkit`、Textual、Rich 或 Questionary。`requirements.txt` 含 `aiohttp`、`google-genai`、`numpy`、`openai`、`tokenizers`，不含 Anthropic SDK。CI 在 Ubuntu/Windows Python 3.14 安装 requirements 并运行本地/loopback 测试；不验证真实 Provider。
- `计划` 统一常驻 CLI/TUI 尚未实现。API 模型目录功能先接入现有配置向导，后续再由统一入口复用；不得因此并行创建第二套 Provider 配置、凭据存储或授权逻辑。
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

- `Chat` 在本方案中明确指 OpenAI Chat Completions 风格 API，不泛指对话任务；它是当前生成主路径。维持现有调用契约作为兼容基线。
- `Responses` 是独立 API 协议，不视为 Chat Completions 的路径别名。适配器须保留其输入/输出 item、工具和事件语义；只在具体厂商、端点和模型均声明/验证支持时可选用其专有能力。
- `anthropic` 指 Anthropic Messages API。它与 OpenAI Chat/Responses 的 system、消息内容块、工具和 thinking 结构不同，必须使用独立协议适配器；不能只替换 URL 或把请求 JSON 原样转发。
- `Gemini Interactions` 已按用户选择纳入首版支持范围，使用 Google 原生 API 的独立适配器，不把 Interactions 冒充 OpenAI Responses。现有 `generateContent` 路径先保留为兼容路径，按模型目录/API 支持情况选择，不在无验证时静默迁移。
- 其他供应商可能提供 OpenAI-compatible 或 Anthropic-compatible 接口，但兼容范围以该供应商对具体型号和功能的官方文档、端点响应及合成 contract test 为准。能力按 `endpoint × protocol × model` 建立，而不是简单按厂商设置。
- 首版使用现有 `openai` SDK 承载已支持的 Chat 路径，并验证其 Responses 支持和依赖版本；Anthropic 优先评估官方 SDK 在 Python 3.14 与 Windows/Ubuntu 的安装/运行兼容，未满足时使用现有 `aiohttp` 建立独立 REST 适配器；Gemini 使用现有 `google-genai` SDK，新增 Interactions 前先验证当前版本接口。不得为了“统一 SDK”丢弃协议独有能力。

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
5. 增加 profile schema v5 保存生成协议、目录来源/所选 ID 引用及 reasoning policy；目录缓存与 profile 分离。迁移 v1–v4 时保留现有 endpoint、model ID、职责、授权、回退、embedding、终审和 Credential Manager 引用，并保留 v4 独立职责。迁移先写非秘密备份及临时 profile，通过结构/摘要检查后原子替换；失败保留旧 profile 和旧凭据，不在本功能中自动删除凭据。
6. 现有 Windows Credential Manager 仍是 Windows 凭据后端；Linux 可运行与 Linux 凭据持久化不是同一承诺，后者未实现/未验证时须明确报告。不得将 Key 写入模型缓存、profile 明文、请求日志、异常或 shell 命令。

### 分阶段实施与验收

| 阶段 | 目标、依赖与交付物 | 验收条件 | 主要风险与回退 |
| --- | --- | --- | --- |
| P0 协议/目录契约 | 依赖：本计划。交付职责到协议/输入类别/推理意图矩阵、目录来源清单及能力字段规范；逐一核对官方接口与当前用户配置入口。 | 当前调用都映射到旧协议/角色；未知能力可保持 unknown；GLM 直连目录无动态 API 证据时采用官方静态目录和手动 ID，不伪称实时发现。 | 官方文档变化；按 source URL、访问日期和修订记录更新，不把静态信息作为在线可用性。 |
| P1 目录适配与缓存 | 依赖：P0。交付 OpenAI、Anthropic、Gemini、DeepSeek、百炼动态目录适配；GLM 静态资料与用户 endpoint-list/manual fallback；带分页/时间/来源的缓存。 | 合成测试覆盖成功、分页、缺项、重复/非法 ID、网络中断、401/403、429、字段未知、缓存过期和 last-good 保留；密钥只发给用户指定 endpoint。 | 不同 API/渠道目录字段不同；适配器各自解析成共同元数据，保留原始来源摘要，失败时保留旧目录并明确过期。 |
| P2 协议适配 | 依赖：P0 及 P1 的协议能力字段。交付 Chat 兼容路径、Responses、Anthropic Messages、Gemini Interactions 适配器；保留 Gemini generateContent。 | 各协议有 request/response contract tests、结构化输出、工具/内容块/事件解析和错误归类；不支持的 endpoint/model/protocol 组合在发送内容前拒绝。 | SDK 在 Python 3.14 或目标 OS 不兼容；Anthropic 回退到隔离 `aiohttp` REST adapter；单协议适配器故障时原 Chat 路由继续可用。 |
| P3 推理等级策略 | 依赖：P1 元数据、P2 请求适配器。交付逐模型协议能力映射、职责 profile 和诊断结果。 | 对多个支持等级/仅默认/未知/不支持的合成模型验证实际出参；没有公开/端点证据时不发送该字段；未知时提供默认值状态。 | 供应商参数语义不同；只通过 adapter 映射，不作跨厂商数值等价假设；按获准样本校准 profile。 |
| P4 API 向导及迁移 | 依赖：P1–P3。交付现有向导内的刷新、选择、协议和 reasoning 配置，以及 schema v5 迁移；职责选择与 v4 profile 已局部实现。 | 新建/编辑/重启加载流程完整；v1–v4 → v5 的授权/路由/embedding/reviewer 不丢失；模拟失败时旧 profile 与凭据引用可继续使用；敏感值不出日志。 | 迁移错误会影响现有配置；先复制非秘密备份与临时写入，单独校验后切换，保留旧版本恢复路径。 |
| P5 跨平台和受控端点验收 | 依赖：P4；真实验收另需用户可用账户、端点、预算及授权。交付 CI 合成回归和单独的端点验证记录。 | Windows/Ubuntu Python 3.14 CI 覆盖目录漂移、协议组合、参数映射、错误与脱敏；用户触发的无书籍 smoke test 记录真实协议/模型是否可用。真实翻译质量、政策拦截和费用各自独立验收。 | Mock 不能证明中转站兼容或翻译质量；无法取得真实端点时只关闭真实验收项，不阻塞 schema 和 fixture 工作。 |

这些工作是项目路线图阶段 3 的细化计划；统一常驻 CLI/TUI 仍属阶段 5 计划。所有阶段均不设虚构工期。P4 后的配置能力先由现有 API 向导承载；统一入口实现后复用同一配置服务，不另起数据或密钥体系。

## 2026-11-20 职责细分与统一嵌入规划

本节是**基于 2026-11-20 基线的后续实施计划快照**，不是当前角色状态，也不是另一份总路线图；工作包对应下方 M1–M6 和[项目路线图](roadmap.md)阶段 0–3。复核基准为分支 `codex/translation-workflow-audit-20261117` 的 HEAD `9374fa7` 及当时未提交工作树。本轮未读取私有配置、Key 或书籍正文，也未调用外部服务。职责路由现状已由本页顶部的 2026-11-22 增量更新。

本节记录的是 Provider 配置与职责拆分工作包。K4 双次终审和显式 AI 返工/复审 CLI 已在后续增量落地，当前事实以[翻译流程](translation-workflow.md#ai-终审与发布)、[项目现状](project-status.md#2026-11-20-k4-自动返工与复审)和[最新开发记录](development.md#2026-11-20-k4-ai-返工续审工作流)为准；本文的 M/R 计划不代表 K4 整体验收完成。

### 现状、证据与边界

- `部分实现` 截至 2026-11-20 基线，向导使用三个生成绑定：上下文标注、校对、知识抽取及定向返工共用 `PROOFREAD_MODEL`，初译和反思重译共用 `INITIAL_MODEL`，润色使用 `STYLE_MODEL`。2026-11-22 已增加 v4 独立职责路由，当前实现以本页顶部增量和源码为准。路由职责不表示彼此隔离的 Agent。AI reviewer/返工 CLI 不在初译中自动触发。
- `部分实现` [向导](../scripts/configure_api_pool.py)的 `activate` 用池内授权替换当前进程 `PROVIDER_DATA_POLICY`；池条目包含 OpenAI 兼容生成模型及可选的独立 Gemini/OpenAI-compatible embedding 绑定。RAG 与[章节对齐](../scripts/align_chapters.py)共用 [embedding 适配器](../embedding_provider.py)，TM 新向量带有 schema、Provider、协议、模型、task type 和维度身份；OpenAI-compatible 身份还绑定 endpoint 摘要。检索及章节语义回退忽略无身份或身份不匹配的旧向量；旧 TM 尚未重嵌入。查询 embedding 失败会阻止章节处理，TM 更新失败会整体中止；旧向量造成的空结果是隔离状态，不是语义检索成功的证明。
- `部分实现` [API 池存储](../api_pool_store.py)按配置内容保存 schema v2 或 v3：v2 支持三个既有生成职责和可选 embedding Provider；可选终审角色进入 v3。v1/v2 均可加载，只有操作者明确确认后才备份并把 v1 迁移到 v2。配置摘要与 Windows Credential Manager 凭据绑定；直接修改保存的 JSON 会使凭据绑定校验失败。旧环境变量、显式 JSON 和池入口并存，不能假定自动共享会话授权。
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
| R2 统一存储和迁移，对应 M2 | `部分实现`；v2 profile 保存、Windows 凭据摘要绑定、操作者确认迁移、无 Key 备份和失败恢复已实现。后续补自动回退入口与 profile 无秘密诊断。 | 合成 v1 迁移保持职责/授权等价；模拟替换失败后 v1 文件和旧引用仍有效。尚未在本机实际 profile 上迁移；中断后可能遗留新凭据孤儿项但不影响旧 profile。 |
| R3 细分现有生成职责，对应 M3 | `部分实现`；六项职责由 schema v4 引入并保留于 v5；显式旧 profile 升级、调用点路由和向导授权确认已实现。v5 另增加模型来源字段和高暴露来源门禁，见本文 R6 记录。依赖 R1–R2 的调用矩阵；独立质量审核 Agent 仍依赖知识/质量工作包。 | 当前合成测试验证 profile 兼容、逐职责授权、来源预检及选定模型 ID 路由；真实 profile 迁移、跨平台 CI 和受控样本质量验收未完成。风险为迁移误配、跨职责误路由和费用增加；旧 profile 备份/拒绝升级用于恢复。 |
| R4 统一嵌入和向量治理，对应 M2–M3 | `部分实现`；RAG/TM/对齐共用 Gemini 与 OpenAI-compatible 适配器；校验授权、超时、批次响应和向量身份。`scripts/rebuild_tm_embeddings.py` 对来源与译文审计通过的选定章节生成 create-only 候选，且重验 TM/manifest/input 后才发布；不修改源 TM。使用现有逐对人工回执发布 reviewed snapshot，操作者显式切换 `TM_REVIEWED_PATH`。 | 合成测试覆盖不同响应数量/索引/维度、不同身份、缺授权、输入漂移和候选不覆盖；SDK 对本机 loopback `/v1/embeddings` fixture 通过，但不代表真实 Provider 兼容。本机真实 TM 重建、人工审批、切换和真实 Provider 未验证。 |
| R5 向导和受控验收，对应 M5–M6 | `部分实现`；CLI 可选配置 embedding endpoint/model/Key 与单独 `source_text` 授权；支持池向导运行 TM 候选重建；尚无连接诊断、用量面板或真实样本验收。 | 新旧 profile 的合成加载/迁移和 TM 候选生成通过；真实端点兼容、内容拦截、忠实度、术语、费用和失败率仍待具备服务条件后显式触发。 |

以上不规定工期。截至 2026-11-20，K4 CLI 已实现双次 AI 终审、有限定向返工、候选绑定发布门和人工预算仲裁；相关验证使用合成数据，不证明真实 Provider 可用性或翻译质量。K5 仍需完成人类/AI 版映射验收、reviewed 知识审批及受控试译。实际模型可用性与审核风险不是由本规划确认。

> 状态：`计划`。资料访问日期：2026-11-14。本文记录用户提供的渠道报价/参考配额、公开资料核实结果、建议配置和待验证事项；不代表任何端点、账户或翻译质量已验收。
> 范围：模型与 API 选型方案及后续开发计划。2026-11-14 的后续实施已将有限正数 `API_TIMEOUT` 传入 OpenAI-compatible 聊天、Gemini 生成、RAG embedding 和章节对齐 embedding；2026-11-17 新增三阶段模型环境变量覆盖。局部实现不构成通用 Provider 配置、数据授权或真实端点评估。本文所列建议仍未通过本项目样本评测。

## 证据与判断规则

- `用户输入`：用户提供的模型名称、人民币报价、配额和 DeepSeek 时段价格。保留原值；人民币报价以每百万 token（1M tokens）计，且为用户可用渠道报价。
- `公开事实`：截至资料访问日可由供应商公开资料核验的模型标识、公开用途、API 协议和配额规则。公开描述不是本项目样本上的质量证明。
- `建议`：依据当前流水线和用户报价提出的暂定配置，须经后续契约测试和翻译样本验收后才能成为默认。
- `未知/待验证`：账户配额、渠道实际路由/协议、响应 schema、服务可用性、质量、时延和实际账单，需在获批账户/端点中确认。
- 当前代码以环境变量/JSON 和 `pipeline.py` 配置为主；`TranslationPipeline` 在单一 Python 进程中顺序执行上下文标注、初译、校对、润色和按配置启用的反思。API 池 profile schema v5 保留 v4 引入的独立生成职责路由，并为生成/embedding 绑定保存模型来源证据；v3 是旧终审角色快照。RAG 与章节对齐共用可配置 Gemini/OpenAI-compatible embedding 适配器，并以向量身份拒绝混用未知/不同空间。K4 审核/返工 runtime 仍由显式 CLI 驱动，不是通用多 Agent 调度或翻译入口中的自动阶段。事实依据见[职责拆分验证](development.md#2026-11-22-api-池职责拆分-v4)、[R6 来源门禁验证](development.md#2026-11-23-r6-legacy-provider-来源登记与-embedding-runtime-修复)、[架构与边界](architecture.md)及[翻译流程](translation-workflow.md)。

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
- `部分实现` 当前 profile v5 可独立绑定 `ANNOTATION_MODEL`、`KNOWLEDGE_MODEL`、`INITIAL_MODEL`、`PROOFREAD_MODEL`、`REFLECTION_MODEL`、`STYLE_MODEL` 及可选 `FINAL_REVIEW_MODEL`，并保存生成/embedding 来源元数据；显式 AI 返工仍复用 `PROOFREAD_MODEL`。这些是路由职责，不等于彼此隔离的专门 Agent。Embedding 与 metadata 单次调用仍有各自配置边界；legacy direct-provider 的显式来源登记按 `(provider ID, request model ID)` 匹配。具体事实见本文顶部 R6 增量及[项目代码](../api_pool_store.py)。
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

**推荐策略**：沿用用户指定的 JOJO Luna 主渠道与 JYQF DeepSeek 备用方向，但先按模型生产方而非中转渠道分类；用户提供的独立向导 transcript 曾把上下文标注/校对/知识抽取合并配置、多个职责选到同一 GPT Luna，并选 Gemini Flash Lite 作终审、Gemini Embedding 2 作嵌入。该 transcript 是用户提交的配置快照，不证明它等同于当前仓库 schema v5 或当前私有 profile。代码已支持独立职责和来源资格门禁；每项配置“必需常规模型 + 可选复杂模型”仍属规划。按职责与暴露度使用获准样本评估忠实度、术语、审核错误、拒答、延迟和费用；用户所选“国内高审查、海外低审查”只作为资格路由假设，不作为测量结论。仅临时技术错误可按既有策略回退；内容拦截必须停止并展示原因。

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
| [Gemma 4 with Gemini API](https://ai.google.dev/gemma/docs/core/gemma_on_gemini_api) | Gemini API 托管调用的 Gemma 4 模型 ID。 |
| [Gemini Decisions API announcement](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/) | Decision 1/Decisions API 的封闭集合决策用途和接口定位。 |
| [Google Gen AI Python SDK](https://github.com/googleapis/python-genai) | 目标 Google Gemini API 的官方 Python SDK；项目依赖中已声明 `google-genai`。 |

## 未验证事项

- 任何列出模型在目标渠道中的实际可用性、URL、鉴权方式、请求 schema、响应格式、内容政策、速率/并发和 Key 安全存储行为。
- Google 项目对列出模型的实际 RPM/TPM/RPD、是否计费、项目层级和是否需要额外开通。
- 用户提供人民币渠道报价的更新时间、是否含税/折扣、不同上下文长度/服务等级的计价差异和渠道商 DeepSeek 时段配置；表中不补造这些细节。
- 各模型在日译中轻小说各阶段的质量、耗时、稳定性、缓存命中率和单位章节总费用。
- 配置交互将采用纯 CLI、桌面 GUI 或 Web UI 的最终产品决策；本文建议先稳定配置契约与 CLI 诊断，再依需求确定 UI。
