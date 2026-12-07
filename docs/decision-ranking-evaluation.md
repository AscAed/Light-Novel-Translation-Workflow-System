# Gemini Decision 排序评测

## 2026-11-28 官方契约与项目集成复核

- `已核对` Google 当前 Decisions API reference 仍将 API 标为 Beta，调用路径为 `/v1beta/decisions`。共享输入上的 Noul、Choice、Score 问题各自独立评估，不互相读取；1–1,000 问题上限和最多 256K-token 输入上下文是服务契约，不是本项目的候选数或正文授权目标。
- `已核对` 官方指南建议窄化每项问题，只发送完成判断所需字段；Choice 即使没有适用选项也会返回某个最高概率选项，因此应提供显式 catch-all/范围检查；Score 返回概率加权期望值，不能只读期望分而忽略各等级概率。当前公开示例的 usage 只列 `total_input_tokens` / `total_output_tokens`，没有列出 `total_cached_tokens` 或项目可设置的 cache binding；Google pricing page 标明 Decision 1 不支持 context caching 或 Batch API。兼容端点额外返回同名字段时仅按未验证的兼容性遥测处理。多项 typed question 共用一个 query 请求，是本项目已用的请求合并能力；跨 query 共享输入仍会改变判断隔离和失败恢复边界，不能仅凭模型 forward pass 或问题数上限推断可安全合并。[Decisions API guide](https://ai.google.dev/gemini-api/docs/decisions-api)、[Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)
- `已实现` 本项目已将这些结构用于 D1：生产 Noul 对每个 reviewed-TM 候选分别核验相关性和译文忠实度；最多 8 个候选、最多 16 个 Noul 问题。受控 trial 才增加 `none_usable` Choice 与五档 Score，三种输出共用一个请求；译文风险 shadow 是独立的三项 Noul 旁路。
- `决策` 保持 8 候选上限与按 query 请求边界，不因服务端问题/上下文上限扩大输入或增加跨 query 共享 payload；Decisions API 当前没有 context caching 或 Batch API。reference 当前说明 Decisions API 可接受多模态输入，但本项目 adapter 和数据流程仍仅支持文本；不把 API 模态能力视为已有项目资产、授权或实现。现有 Noul 是唯一生产 Decision 排序策略；Choice/Score 和 shadow 风险分流继续留在试验/旁路，直到对应用途的独立标签、授权、development/held-out 门槛和预算验收完成。
- `边界` 本次仅对照官方 API 资料和本地代码/测试；未访问真实 Google endpoint、账号、项目内容或账单，也没有代码运行时行为变化。

## 2026-11-28 Gemini Decision 1 cached-token trial v6

- `已实现` reviewed-run 的 RAG Noul observation 在兼容 endpoint 返回同名额外字段时，将可选 `total_cached_tokens` 作为未验证的兼容性遥测写入 `provider_cached_input_tokens`，并与输入总 token 数一起写入 request intent v2 和章节 stage report。intent v1 仍可读取；缺失或不一致数值按未知处理。
- `已实现` controlled trial 新写 `translatorai.tm-decision-gold.v6` 到 `tm-decision-gold-v6.json`；evaluator 同时接受 v5 与 v6。v5 字段与报告 schema v3–v6 保持原样；v6 按人工评分/章节分组 sidecar 组合输出报告 v7–v10，并新增 cached-token 汇总。
- `兼容` 新 checkpoint / intent 使用 schema v4；仍读取旧 v3 checkpoint / intent，并将旧 checkpoint 缺失的 cached-token 规范化为 `null`。旧 `tm-decision-gold-v5.json` 不读取、不覆盖、不删除；v6 使用新的 gold 文件名，恢复状态仍使用既有 `.d1-trial-v5-*` 命名空间以接续 v3 记录。
- `契约` v6 每条记录必须含 `provider_cached_input_tokens`，值为 `null` 或非负整数；若 `provider_input_tokens` 也存在，cached 数不得大于 input 数。未请求记录不得带该兼容字段。报告只累计收到的数值、观测条数和完整性，不推算费用或缓存命中率；它不是 Google 已验证的公开 usage 字段。
- `已验证` evaluator/trial 定向 62 项通过；Windows 整仓单测 1,539 项运行、9 项能力跳过、0 失败；mock E2E 7 项通过、0 失败。
- `边界` telemetry 不代表项目可控制 server-side cache，不影响 Decision 排名、请求数或 fallback；目前没有真实服务端缓存用量、账单或质量收益数据。
- `待办` G3 真实比较仍需获准样本、接收用途授权、独立标签/仲裁、预算及预先定义的 held-out 门槛。
- `模板` 发起 D1/Embedding 2 联合质量试验前，使用[Gemini 质量评测预登记模板](templates/gemini-quality-preregistration.md)记录授权、split、人工标签、模型/策略冻结、验收门槛、预算和配对译文盲评是否适用。空白项表示尚未满足，不代表系统可自行放行。

## 状态

- `已实现` 本地离线评测器读取 `translatorai.tm-decision-gold.v5` 与 v6，并列比较 cosine、Noul、Choice 和有序 Score rubric；底层评测函数可接受单 split 或合并 split 数据。Decision evaluator CLI 与 D1/Embedding 联合评测 CLI 要求当前输入文件只含被选 split，默认仅报告 `development`，须显式选择 `held_out` 才会输出留出指标。可选的 Noul 门槛重放只接受 development。
- `已实现` `scripts/label_tm_decision.py` 是 Windows 本地盲标入口：读取仓库外 worksheet，在终端随机排列候选展示，同时采集 relevance、translation-faithfulness 二元判断和 0–4 人工复用分；成功时生成既有 trial input v2 和独立 `translatorai.tm-decision-human-score-labels.v1` sidecar。两份输出共享 worksheet-bound 审核回执。工具不访问 API profile/凭据、不联网、不调用模型。
- `已实现` `scripts/run_tm_decision_trial.py` 提供 Windows 本地受控采集入口：默认只校验输入，不读 profile/凭据；显式 `--send` 并再次输入 `SEND` 后才按已保存 D1 binding 发请求。输出不保存 query、原文、译文或 Key。
- `已实现` 受控采集在 Noul 问题外增加一个闭集 Choice 问题和逐候选 Score rubric；三类问题共用每个 query 的一次 Decisions API 请求。Choice 与 Score 仅写入试验评测，不改变生产 RAG 排序。
- `已实现` 提供可选 `--human-score-labels` 直接校准 D1 五档 Score：逐 split 核验数据集/索引/rubric、query 与候选覆盖、二元标签一致性及 0–4 整数范围；v5 基础报告 schema 为 v3，带评分 sidecar 时为 v4。
- `已实现` 两个 evaluator 支持仓库外 `--query-groups` sidecar，对 paired top-1 质量变化和已观测延迟生成可复现的章节 cluster-bootstrap 95% 区间。v5 D1 报告 schema 为 v5/v6，Embedding 报告 schema 为 v3；带 cached-token 的 v6 D1 报告 schema 为 v7–v10。留空 sidecar 保持各自基础报告 schema。区间不改变排序或通过门槛。
- `已实现` `scripts/compare_tm_decision_labels.py` 对同一 worksheet 的两份独立 0–4 sidecar 报告 relevant、translation-faithful、usable 的观察一致率与 Cohen κ，以及 0–4 评分观察一致率、相差不超过一级比例与二次加权 κ；严格拒绝 reviewer 声明相同、worksheet/protocol/split/实验不匹配或 query/candidate 覆盖不一致。只读取无原文/译文的评分 sidecar，并只输出匿名聚合值。
- `已实现` Decision SDK 响应若带非 unspecified `prompt_feedback.block_reason`，或 HTTP 400 SDK 异常（当前 Decisions SDK 的 `status_code`/`body`，以及兼容错误的 `code`/`details`）中结构化 `error.code` 精确匹配 `safety`、`prohibited_content`、`blocklist`、`image_safety`、`content_blocked`，adapter 将此次已发送请求记录为固定状态 `prompt_blocked`，不保留原始原因、代码或消息；未知 400 仍为 `request_error`。Noul、Choice、Score 均无有效结果并回退 cosine；不会自动重试、改写 prompt 或切换服务商。Google 的 [Decisions API guide](https://ai.google.dev/gemini-api/docs/decisions-api)说明被拦截的输入会以 HTTP 400 拒绝；响应和异常形态目前只做了合成 SDK 测试，真实 Decision endpoint 行为仍未验证。
- `未验证` 当前仓库没有经人工审核的 Decision 金标排序集；本工具的合成单测不是项目质量证据，回执中的审核者是未认证声明。
- `计划` 在标注真实样本或使用真实 D1 输出前，由数据所有者确认样本使用范围、endpoint、`source_text`/`translation_text` 授权、费用上限、独立复核责任及 held-out 门槛。

## 用途与边界

G2 用于回答：在同一组查询和候选上，当前 cosine、现有 Noul 策略与试验用 Choice/Score 分别能把“相关候选”“译文忠实候选”和“可复用候选”排到什么位置，以及改变首位或弃权时造成了多少有益或有害结果。现有试验将 Decision Score 的等级 3/4 概率和与人工二元 usable 标签比较 Brier 分数；这是待验证的 rubric 映射。新增人工 0–4 评分 sidecar 后，可直接评估 Score 的有序等级分布和排序质量，并报告等级 3/4 对 `relevant && translation_faithful` 的一致率；该一致率用于发现 rubric 分歧，不强制评分与二元标签相同。

评测命令只读本地 JSON，不调用模型、网络、凭据库或项目数据。gold 输入严格限于匿名 ID、候选次序、布尔标签、请求数、毫秒耗时、SDK 报告的输入 token 数和外部记录的金额；可选人工评分 sidecar 仅增加匿名 ID、复用 0–4 分及原有二元标签。字段不匹配时拒绝整份数据。报告只输出聚合指标，不保留 query 或 candidate ID。

离线 evaluator 不是 Decision 调用器或验收判定器。可选的 development policy sweep 只重放已捕获分数并比较显式传入的门槛，不自动搜索/选择门槛；held-out 记录不会出现在 sweep 报告中。它不赋予 D1 审批知识、译文或发布内容的权限。

## 当前证据与测量盲区（2026-11-26）

- 本次只找到评测器、采集器、合成测试和文档；在仓库及其上级 TranslatorAI 工作区内，按 Decision trial、gold、human-score 和 ranking 常见文件名未找到预生成匿名评测 JSON。因此本轮没有项目质量数值可分析。
- 现有指标适合比较**给定的 2–8 个候选内部**的 cosine、Noul、Choice、Score 排序，覆盖相关性、译文忠实度、usable、首位有益/有害变化、回退状态、请求延迟分位数、输入 token 和可选外部账单金额。它测的是 reviewed-TM 重排，不测译文生成质量，也不测 Embedding 检索是否把正确候选送进该候选集。
- 可选 cluster bootstrap 已实现，但本次没有评测数据，因此没有项目区间可分析。它按匿名 group ID 整组有放回抽样、保持 query 加权并输出 percentile 95% 区间；少于 20 组会警告，少于 2 个有观测组时区间为 `null`。这不是自动验收门槛，不处理标注者不确定性，也不代替独立 held-out。
- D1 的双审核者工具能比较标签一致性，但 receipt 中 reviewer 身份只是未认证声明。agreement 高不代表标签正确；低一致性时须由数据所有者安排分歧仲裁，不能把标签均值或单人标注当作 gold truth。
- `latency_ms` 是一次 `decisions.create` 调用的 SDK 计时，不含 client 构造和 callback；当前每条 query 最多只有一个请求样本。p50/p95 在样本少或没有重复请求时仅为观测摘要，不代表稳定尾延迟。尚未测冷启动/热身、并发吞吐、限流/超时负载或整段 RAG/pipeline 耗时。
- 采集器记录 SDK 输入 token，但 `reported_cost` 初始为 `null`，不会读取账户账单或从 token 推算费用；成本完整性必须由数据所有者用账单/控制台数据补齐。没有账单时不能声称成本已评估。
- D1 trial 的本地 freeze artifact 绑定 development 输入与结果，但该独立 evaluator 仍不能阻止操作者直接访问 held-out。D1/Embedding 联合评测 CLI 新增 split-only 输入、development 冻结及 held-out 排他结果 artifact，同一 dataset ID/状态目录不能重复执行；这只是防误操作，不阻止用户查看/复制输入或聚合结果、删除状态目录，也不认证操作者、授权或数值门槛。实验治理仍依赖外部访问控制与预登记记录。

后续质量结论至少要报告每个 split 的 query/章节数、候选数、三类标签分布、标签分歧与仲裁、Noul/Choice/Score 相对 cosine 的 paired 变化及章节区间、fallback/失败数、请求数、p50/p95、token 覆盖率和真实账单覆盖率。任何阈值都应先在 development 固定，再用于 held-out；held-out 结果不足或区间跨越预设门槛时，保留现行 cosine/Noul 策略，不启用 Choice/Score。

## D1 排序到译文输出的验收

当前 evaluator 只测已给定候选中的排序；即使 D1 把更可复用的 TM 例子排到前面，也不能据此断言生成译文变好。若要验证最终输出收益，须另做本地受控的配对试译：

1. 固定 query、reviewed TM snapshot、Embedding identity、生成模型/版本、prompt、术语与概要上下文及生成参数。baseline 使用 cosine 顺序；candidate 使用同一候选集经 D1 Noul 重排后的顺序，其他变量保持一致。
2. 原文按章节划分 development 与 held-out，避免相邻段落或同章内容跨 split。development 中先冻结 D1 策略和验收门槛，再对 held-out 做一次确认性运行。
3. 将两版译文随机化并对审核者隐藏排序策略；至少两位审核者独立比较忠实度、完整性、术语一致性、上下文连贯性和可读性，分歧由预定仲裁流程处理。D1 自身输出不得充当金标。
4. 报告配对质量差、严重错误/有害退化、审核覆盖率、章节区间、额外 Provider 请求、p50/p95 与真实账单覆盖率。原文和译文留在获准的本机材料中，评测工件仅保存不透明 ID 和标签。

要分别判断 Embedding 与 D1 的作用，扩展为四组候选对照：当前 Embedding + cosine、候选 Embedding + cosine、当前 Embedding + D1、候选 Embedding + D1。若样本量不支持四组，则先只测同一检索候选池下的 cosine 与 D1，不能把检索召回收益归因给 D1。无获准样本、独立标注、仲裁、接收端授权和预设门槛时，不生成或外发真实试译，也不改变生产策略。

## 2026-11-28 Embedding 2 与 Decision 1 联合评测

本地联合 evaluator `scripts/evaluate_tm_model_ablation.py` 消费一份现有 Embedding gold 与分别基于 baseline/candidate 排名采集的两份 D1 gold；不读取正文、不联网，也不调用模型：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_tm_model_ablation.py `
  C:\private\d1\embedding-gold.json `
  C:\private\d1\baseline-decision-gold-v6.json `
  C:\private\d1\candidate-decision-gold-v6.json `
  --query-groups C:\private\d1\query-groups.json
```

三个 gold 必须属于同一 dataset；Embedding index ID 必须分别匹配 D1 gold 的 `cosine_index_id`；两份 D1 gold 必须使用完全相同的 Decision model、policy 与阈值。对每条被比较 query，D1 `cosine_order` 和 candidate IDs 必须与对应 Embedding 的实际排名完全相符，人工标签也必须一致。每个 embedding arm 独立校验：该 arm 排名至少含两个候选时必须有对应 D1 capture；少于两个候选时按运行时行为视为未调用并保留 cosine。因此两份 capture 不必覆盖完全相同的 query，但每个符合调用条件的 arm/query 组合都必须有 capture。任何不匹配均拒绝整份评测。CLI/TUI 要求三份 gold 与可选 group sidecar 都只含当前选择的一个 split，因此 development 阶段不会读取 held-out 标签。

报告分别比较两种向量索引上的 cosine、Noul、Choice、Score，计算 relevance、faithfulness、usable 的 top-1、Hit Rate@k、MRR@k，以及 Embedding 主效应、各索引下的 D1 增益和两者交互差值。它同时汇总每侧 D1 请求/状态、input/cached token、已提供的账单金额和 Embedding+D1 配对耗时；缺失费用不推算。CLI/TUI 提供三个操作：只看 development；重新计算并展示 development 报告后，输入 `FREEZE DEVELOPMENT` 创建冻结；以及冻结后输入 `RUN HELD_OUT ONCE` 运行并登记 held-out。

Freeze/held-out 命令示例要求 development 与 held-out 各自使用 split-only 文件。状态目录须预先存在、位于仓库外且不是链接；每个 dataset ID / 实验使用独立目录：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_tm_model_ablation.py `
  C:\private\d1\embedding-development.json `
  C:\private\d1\baseline-development.json `
  C:\private\d1\candidate-development.json `
  --split development `
  --state-directory C:\private\d1\ablation-state `
  --freeze-development

.\.venv\Scripts\python.exe scripts\evaluate_tm_model_ablation.py `
  C:\private\d1\embedding-held-out.json `
  C:\private\d1\baseline-held-out.json `
  C:\private\d1\candidate-held-out.json `
  --split held_out `
  --state-directory C:\private\d1\ablation-state
```

Development freeze 文件绑定三份输入原始字节 SHA-256、可选分组 sidecar SHA-256、实验身份（模型、两个 Embedding index、D1 policies 与阈值）、development 聚合报告 SHA-256、bootstrap 配置和匿名 query ID 哈希。held-out 必须与冻结身份及分组策略一致，且 query ID 不得与 development 重叠。成功时会在状态目录排他创建含聚合报告和输入摘要的 `*.held-out-result.json`；同一 dataset ID / 状态目录不能覆盖或再次评估。异常或进程中断时不得删除冻结/结果文件来重试；先检查状态目录和原始报告。

这是本地防误操作与审计记录，不是安全边界：它不能阻止操作者直接查看/复制 held-out 文件或结果、删除整个状态目录，亦不能认证操作者身份、独立 reviewer、预登记数值门槛、数据用途授权、Google 接收方授权或真实账单。结果 artifact 不含 query/candidate/group ID，但有聚合指标和实验 ID。另需遵守[质量评测预登记](templates/gemini-quality-preregistration.md)；该工具不能批准生产切换或证明真实译文质量。

## Decision 多问题与跨 query 批处理边界

当前 RAG 为每个 query 单独发送一个共享输入 Decisions API 请求，并在同一请求中对候选提出 relevance/fidelity Noul 问题；受控 trial 可再加 Choice 与 Score。Google 文档说明多个 typed questions 共享一次模型 forward pass，因此项目已利用“一个 query、多问题、一次请求”的主要能力。问题数上限不能代表可安全装入同一请求的 query 数。

把多个独立 query 与候选放入一个共享输入不是当前建议或已验证的优化。它最多减少 HTTP 请求封装/往返，但所有问题都引用同一输入，可能让每个 query 的判断暴露于其他 query 与候选，扩大 payload，并将网络错误、未知发送状态和恢复范围耦合。只有端到端测量确认网络往返是主要瓶颈，且获准 development 数据可验证排序不退化时，才立项做隔离实验。实验需按 query 独立解码排序，持久化批次 intent/completion；`sent_unknown` 不重发，失败批次不得污染其他批次。比较请求数、payload/token、p50/p95、成本、质量及恢复行为后再决定是否保留；不得仅按官方问题上限扩大生产批次。

## 匿名章节分组 sidecar

`--query-groups` 接收仓库外 UTF-8 JSON。它只保存 `dataset_id`、`grouping_policy_id`、split、query ID 和不透明的 group ID；不得包含章节名、路径、正文、译文、候选 ID 或理由。每个 dataset query 必须恰好出现一次；同一个 group 不能跨 development 与 held-out。建议 `grouping_policy_id` 明确表示“按章节分组”等构造规则，但具体 ID 不进入报告。

```json
{
  "schema": "translatorai.tm-evaluation-query-groups.v1",
  "experiment": {
    "dataset_id": "approved-dataset-01",
    "grouping_policy_id": "chapter-v1"
  },
  "records": [
    {
      "split": "development",
      "query_id": "dev-query-001",
      "group_id": "group-a"
    }
  ]
}
```

评测时可从独立脚本或统一 CLI 传入该文件：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_tm_decision.py `
  C:\private\d1\results\tm-decision-gold-v6.json `
  --query-groups C:\private\d1\development-query-groups.json `
  --bootstrap-resamples 2000 `
  --bootstrap-seed 0
```

`--bootstrap-resamples` 范围为 100–20000，默认 2000；seed 必须非负，默认 0。每份报告最多处理 2000 万 metric-group bootstrap draws，超过时需降低重采样数或分组量。区间只对显式选择的 split 输出。Decision 的质量指标是 Noul/Choice/Score 相对 cosine 的 usable top-1 准确率差，延迟指标是已观测 Decision 请求耗时均值；Embedding 则报告 candidate 相对 baseline 的 usable top-1 差和配对 query 延迟差。报告不含 query/group ID。分组依据、group 独立性和跨 split 隔离由数据准备方负责；工具无法从匿名 ID 证明它们来自不同章节。

## Windows 本地标注

先在仓库外准备 UTF-8 worksheet。它只应包含待评 query、候选原文/译文、匿名 ID 和该 query 的 cosine 次序；不要添加 Gemini 输出、概率、理由或答案。每个文件一个 split，最多 100 条 query、每条 2–8 个候选。`labeling_protocol_id` 应指向本次预先确定的人工标注准则。该文件是项目数据，须保存在访问受控的本地目录，不得提交到 Git。

统一 CLI 菜单提供“标注 Gemini Decision 样本”；确认摘要会同时显示 trial 与评分 sidecar 两个新建输出路径，并拒绝已存在的任一目标。默认在 trial 输出旁另建 `<trial 文件名主体>.human-scores.json`；独立脚本可用 `--human-score-output` 指定仓库外的新路径：

```powershell
.\.venv\Scripts\python.exe scripts\label_tm_decision.py `
  C:\private\d1\development-label-sheet.json `
  C:\private\d1\development-labeled.json `
  --reviewer reviewer-01 `
  --human-score-output C:\private\d1\development-human-scores.json
```

标注界面逐条显示 query 与原译候选，并以随机顺序呈现候选；不显示 candidate ID、cosine 顺序或模型分数。每个候选依次填写是否相关、译文是否忠实及 0–4 复用评分；`u` 表示证据不足并暂停生成，`q` 取消。评分 rubric 为 `tm-reusability-score-0-4-v1`：0 不相关且不可复用；1 相关但译文有实质忠实度问题；2 相关且大体忠实但需大量修订/上下文；3 相关且忠实、至多有轻微复用限制；4 直接相关、原译高度忠实且可直接复用。输入/输出必须是仓库外本地普通文件，两个输出均为 create-only。工具保留 query/candidate 原文以供 D1 发送，故 labeled JSON 同样是敏感项目数据。worksheet 原文件仍含 cosine 顺序，文件访问者可在界面外查看它；该交互只降低界面提示偏差，不构成权限隔离或匿名审核认证。

trial 输出使用 `translatorai.tm-decision-trial-input.v2`；评分输出使用 `translatorai.tm-decision-human-score-labels.v1`，只含实验/索引标识、split、label protocol、`score_policy_id`、相同的 `label_review_receipt` 和逐 query/candidate 的二元判断及整数 `reusability_score`。两种标签分别存在，sidecar 保留二元判断以便校验其与 trial/gold 标签一致。回执把 `reviewer_label`、UTC 时间、worksheet 字节摘要与判断数量绑定进两个输出；trial manifest 按 split 保存该回执并绑定完整输入摘要。`reviewer_label` 是操作者声明，不证明身份或审核独立性；存在争议时仍需第二位审核者或人工仲裁。旧 trial `v1` 输入仍被接受，但只有 v2 带有这份回执元数据。

## 双审核者一致性

让两位审核者分别使用同一份 rank-blind worksheet 完成独立标注；分别指定不同 `--reviewer` 标签并保存两份 `.human-scores.json` sidecar。不要让第二位审核者查看第一位的判断。通过统一 CLI `/tm-decision-agreement`，或在 PowerShell 直接运行：

```powershell
.\.venv\Scripts\python.exe scripts\compare_tm_decision_labels.py `
  C:\private\d1\reviewer-01.human-scores.json `
  C:\private\d1\reviewer-02.human-scores.json
```

工具仅读取两份仓库外 sidecar，不打开包含 query、原文、译文的 trial 输入，不调用模型/网络，也不创建或修改文件。输入必须绑定相同数据集、索引、split、标注 protocol、评分 rubric、worksheet SHA-256 和完整 query/candidate 覆盖；审核者标签必须不同。报告不包含审核者标签、worksheet digest 或 query/candidate ID。

二元 relevant、translation-faithful 及其合取 usable 标签报告观察一致率、相等/不等数量和 Cohen κ；0–4 reusability score 报告精确一致率、相差不超过一级比例和二次加权 κ。κ 的边际分布退化、公式无定义时返回 `null`，观察一致率仍保留。候选是统计观察单位，同一 query 下多个候选可能相关，因此这些聚合结果不应被解读为独立抽样的显著性检验，也不设自动通过阈值。工具不裁决分歧、不合并标签；低一致性应触发人工复核/仲裁，而不是自动改标签。reviewer 标签和 worksheet digest 都是输入者声明，不能证明审核身份、彼此隔离或 worksheet 内容未被篡改。

## 人工评分评估

先按普通流程生成 D1 gold v6。v5 文件仍可交给 evaluator，但不会包含 cached-token 汇总。将本地人工评分 sidecar 与其对应 split 的 gold 一起交给 evaluator：

统一 CLI 的“评估 Gemini Decision 排序”动作会询问可选的仓库外人工评分和匿名章节分组 sidecar 路径。对 v5 输入，无 sidecar 时输出报告 v3；只附人工评分为 v4，只附章节分组为 v5，两者都有为 v6。对 v6 输入，对应输出版本为 v7、v8、v9、v10。

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_tm_decision.py `
  C:\private\d1\results\tm-decision-gold-v6.json `
  --human-score-labels C:\private\d1\development-human-scores.json
```

默认只评 development。held-out 必须在模型、候选、prompt、索引、策略和验收标准冻结后单独指定，且 sidecar 必须来自同一 split：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_tm_decision.py `
  C:\private\d1\results\tm-decision-gold-v6.json `
  --split held_out `
  --human-score-labels C:\private\d1\held-out-human-scores.json
```

validator 严格检查 sidecar schema、data set/index/score policy、split、worksheet receipt 结构与数量、每个 query/candidate 的完整覆盖、0–4 整数分及 sidecar 二元标签与捕获 gold 一致；额外字段、布尔值冒充整数、缺失/重复/未知 ID 或 split 错配都会拒绝。sidecar 中 reviewer 和 worksheet digest 是记录，不是身份认证或原 worksheet 的密码学证明；人工评分也不会获准模型发送。

带人工评分 sidecar 时报告为 v4 或 v6，每个选中 split 新增 `human_reusability`：

- `ranking` 对 cosine、Decision/Noul、Choice、Score 分别计算 NDCG@1/3/5/8；相关性增益为 `2^human_score - 1`。
- `binary_usable_threshold_3_agreement_rate` 报告人工 0–4 评分 `>= 3` 与现有 `relevant && translation_faithful` 标签的一致率和计数。分歧是诊断数据，不由 validator 擅自改标签或丢弃评分。
- `score_calibration` 报告 Decision Score 的期望分 MAE、最高概率等级准确率、相差不超过一级的准确率、五分类 Brier 分数、预测/人工等级直方图及有效候选数。
- 所有报告的 `requests` 都包含 `mean_latency_ms`、`p50_latency_ms`、`p95_latency_ms` 和 `latency_observation_count`。分位数使用非空样本的线性插值，位置为 `(n - 1) * fraction`；没有有效观测时均值和分位数为 `null`、计数为 0。
- 不带人工评分 sidecar 时不输出 `human_reusability`。v5 输入报告为 `translatorai.tm-decision-report.v3` 到 v6；v6 输入分别为 v7 到 v10。v6 的 cached-token 汇总只含 token 总数、观测条数和完整性；排序与既有计算路径不变。所有报告仍仅含聚合值和实验标识，不含 query/candidate/group ID。

生成后先按普通 trial dry-run 检查数据契约，再由数据所有者完成样本接收方、数据类别授权与预算确认；人工标签工具不会代表数据所有者授权，也不会触发真实请求：

```powershell
.\.venv\Scripts\python.exe scripts\run_tm_decision_trial.py `
  C:\private\d1\development-labeled.json `
  C:\private\d1\results `
  --split development
```

受控采集器是独立的在线入口：它只读取调用者明确指定的本机单 split JSON 和已存在的本机输出目录。真实 query、日文原文和中文译文仅在 `--send` 时发送至当前已保存的 Google Decisions binding；每个尚未完成的 query 最多发一个请求，该请求同时包含 Noul、Choice 与 Score 问题，不估算价格。先确认数据用途、Google 接收 endpoint、`source_text`/`translation_text` grants、费用上限和人工标注责任。默认 dry-run 不读取配置或凭据，也不联网。工具不会读取项目 TM、作品文件或从 RAG 自动抓取样本。

## 受控采集

输入必须是 UTF-8 JSON，根字段严格为 `schema`、`experiment`、`split`、`labels_reviewed`、`labeling_protocol_id`、`records`。`schema` 为 `translatorai.tm-decision-trial-input.v1`；`experiment` 只含短 ID `dataset_id` 与 `cosine_index_id`。每个文件只能有一个 split，`labels_reviewed` 必须是 JSON `true`，表示调用者确认已由人工审核标签；这只是声明，不认证审核者身份。每份输入最多 100 条 query；每条须有 2–8 个候选、query、原文/译文、cosine 排序以及每个候选的 `relevant` 和 `translation_faithful` 布尔标签。query/candidate ID 必须是不透明 ASCII 标识符。输入与输出目录必须位于仓库外；输出目录必须已存在且不是链接。

先在仓库外的受保护目录创建 development JSON 和空输出目录。运行下面的 dry-run 检查样本数、ID、标签和大小；stdout 不回显 query/候选文本：

```powershell
.\.venv\Scripts\python.exe scripts\run_tm_decision_trial.py C:\private\d1\development.json C:\private\d1\results --split development
```

获得数据与发送批准后，显式启用发送并在提示符输入 `SEND`。工具再从默认 API profile 读取独立 Decision binding/Key，并复用现有模型来源、数据类别和 Google 层级门禁：

```powershell
.\.venv\Scripts\python.exe scripts\run_tm_decision_trial.py C:\private\d1\development.json C:\private\d1\results --split development --send
```

每个 query 发送前会原子写入不含文本的 `sent_unknown` intent；新观测写入 v4 checkpoint 并更新 `tm-decision-gold-v6.json`。v3 checkpoint / intent 仍可恢复，旧记录缺少的 cached-token 以 `null` 写入 v6。checkpoint、manifest、freeze 继续使用既有 `.d1-trial-v5-*` 状态命名空间；已有 `tm-decision-gold-v5.json` 不会被读取或覆盖。输出只保留匿名 ID、排序、数值分数、人工标签和遥测。API key、query、原文、译文、prompt、模型自由文本回答和异常文本不写入评测产物。Choice 或 Score 缺失/无效时仍保存有效的 Noul 结果，并分别将实验结果标记为无效；若请求完成状态不明，intent 会阻止自动重发。

同一输出目录由一个 OS 文件锁串行保护。若目标结果文件不是由该试验 checkpoint 生成，或与现有 checkpoint 不一致，采集会在读取 profile/凭据或发请求前停止，不覆盖该文件。每次请求后均可从 checkpoint 恢复并重建聚合文件。

所有 development query 均完成后，先用只含 development 记录的结果评估已冻结候选，再冻结结果；门槛复核只使用 development。冻结绑定数据集、cosine index、标注 protocol、完整输入摘要和 development 结果摘要。随后提交从未用于 development 的 held-out 文件；该文件一经首次请求即绑定输入字节摘要，只能针对同一文件恢复：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_tm_decision.py C:\private\d1\results\tm-decision-gold-v6.json
.\.venv\Scripts\python.exe scripts\evaluate_tm_decision.py C:\private\d1\results\tm-decision-gold-v6.json --dev-policy 0.8:0.15
.\.venv\Scripts\python.exe scripts\run_tm_decision_trial.py C:\private\d1\development.json C:\private\d1\results --split development --freeze-development
.\.venv\Scripts\python.exe scripts\run_tm_decision_trial.py C:\private\d1\held-out.json C:\private\d1\results --split held_out --send
.\.venv\Scripts\python.exe scripts\evaluate_tm_decision.py C:\private\d1\results\tm-decision-gold-v6.json --split held_out
```

对于 `sent_unknown`，先从 provider 控制台/请求记录确认是否收到请求。只有确认未收到后才可输入 `CONFIRM NOT SENT` 并执行 `--resolve-unknown QUERY_ID --resolution confirmed_not_sent`；否则可用 `--resolution record_as_error` 明确将该 query 固定记录为 fallback 错误且不重发。`--resolution` 与 `--resolve-unknown` 必须成对提供；不完整组合会在读取评测输入前拒绝，不能与 `--send` 或 freeze 操作混用。命令会要求与操作相符的精确确认短语。每个 run 使用 Windows/OS 文件锁；并发 run 会失败关闭。不要把评测输入、结果或含正文的标签材料加入 Git。

## 数据契约

数据集根对象只含 `schema`、`experiment` 和 `records`。`experiment` 精确记录 `dataset_id`、`decision_model_id`、`decision_policy_id`、`choice_policy_id`、`score_policy_id`、`cosine_index_id`、`minimum_useful_score` 与 `minimum_score_margin`。阈值范围为 0–1，二者必须与记录中的 Noul/Choice 状态和排序一致；Score 只按连续期望分排序，不使用生产门槛。标识字段只能是短 ASCII 标识符，不能放理由、endpoint 或其他自由文本。报告会原样保留实验标识和冻结阈值，但不会保留 query 或 candidate ID。每条记录须有以下字段：

| 字段 | 规则 |
| --- | --- |
| `split` | `development` 或 `held_out`；评测数据可只含一类，也可合并两类；同一 query ID 不得跨 split。 |
| `query_id` | 唯一的不透明 ASCII ID，不得包含查询文字。 |
| `candidate_ids` | 2–8 个互异的不透明 ASCII ID。 |
| `cosine_order` | 对每个 candidate ID 恰好排序一次，首位为 top-1。 |
| `decision_order` | D1 接受后的排序；未提升、未请求、无效响应或请求失败时为 `null`，评测时使用 cosine 顺序。 |
| `decision_status` | `not_requested`、`promoted`、`unchanged`、`uncertain`、`prompt_blocked`、`invalid_response`、`request_error` 之一；状态和捕获分数/排序按 experiment 中冻结阈值交叉校验。 |
| `decision_scores` | `null` 或按 candidate ID 映射的两项 Noul yes 概率（各为 0.01–0.99，含边界）及两项 confidence（各为 0–1）：`relevance_yes_probability`、`relevance_confidence`、`translation_faithful_yes_probability`、`translation_faithful_confidence`。仅有效模型响应可提供；每项 Noul confidence 须与 `max(yes_probability, 1 - yes_probability)` 相符，容差 0.01。 |
| `choice_status` | `not_requested`、`promoted`、`unchanged`、`uncertain`、`no_usable_candidate`、`prompt_blocked`、`invalid_response`、`request_error` 之一。无效 Choice 不使有效 Noul 输出失效。 |
| `choice_order` | 完整候选排序、`null` 或空列表。晋级时有完整排序；`no_usable_candidate` 用 `[]` 表示弃权并作为无 top-1 命中；其他状态用 `null`，Choice 指标使用 cosine fallback。 |
| `choice_probabilities` | `null` 或按 candidate ID 映射的闭集概率；与 `choice_none_probability` 之和须为 1（容差 0.01）。 |
| `choice_none_probability` | `choice_probabilities` 中额外 `none_usable` 选项的概率，或 `null`。 |
| `choice_confidence` | 有效 Choice 响应的置信度；须与最高选项概率相符（容差 0.01）。 |
| `score_status` | `not_requested`、`valid`、`prompt_blocked`、`invalid_response`、`request_error` 之一。Score 无效不会使有效 Noul 或 Choice 输出失效。 |
| `score_order` | 完整候选排序或 `null`；有效时按 API 加权期望分降序排序，平分时保持 cosine 顺序。无效/失败时评测回退到 cosine。 |
| `score_values` | `null` 或按 candidate ID 映射的 `{ "score": 0..4, "probabilities": [p0,p1,p2,p3,p4], "confidence": 0..1 }`。概率之和须为 1，score 须等于 `sum(level * probability[level])`，加权分与概率和容差为 0.01。Confidence 是独立 API 信号，只校验范围，不假设它等于最大档位概率。 |
| `judgments` | 按 candidate ID 映射到 `relevant` 和 `translation_faithful` 两个 JSON boolean。 |
| `request_count` | 该查询实际发出的 Decisions API 请求数，当前 adapter 每次最多 1 次；Noul、Choice 和 Score 共用该请求，因此只能为 0 或 1。 |
| `latency_ms` | Decisions API 调用总耗时，有限非负数或 `null`。 |
| `provider_input_tokens` | SDK 响应报告的 `usage.total_input_tokens`，为非负整数或 `null`。缺失、异常或请求失败时记为 `null`；它不是账单金额。 |
| `provider_cached_input_tokens` | 仅 v6 记录要求此字段；为 `null` 或非负整数，若 input 数也存在则不得大于它。v5 不含此字段。它只记录兼容响应可能附带的未验证额外字段，不表示公开 usage 契约、cache hit 或账单折扣。 |
| `reported_cost` | `null` 或外部账单/控制台记录的 `{ "amount": 非负数, "currency": "USD" }`。币种为三位大写代码，不做汇率换算；不会从 token 数推算或替代实际费用。 |

所有对象字段必须精确匹配 schema。v5 使用上表除 `provider_cached_input_tokens` 外的字段；v6 要求表中所有字段。`request_count=0` 时 Decision、Choice 和 Score status 必须为 `not_requested` 且不得附带响应或请求遥测；无效或失败响应不得附带对应协议的分数/排序。不得添加原文、译文、提示词、模型响应、Key、endpoint、自由文本理由或任何未声明字段。评测数据应留在本机；真实样本不得写入仓库或测试 fixture。一个 query ID 不能同时出现在两个 split。

当前 Score 试验固定使用五档 rubric，API 允许的其他档数不会自动改变本项目策略：

| 等级 | 含义 |
| --- | --- |
| 0 | 与 query 无明显相关性，不可复用。 |
| 1 | 有关，但译文存在实质忠实度问题。 |
| 2 | 有关且大体忠实，但需大量修订或上下文补足。 |
| 3 | 有关且忠实，只有轻微复用限制。 |
| 4 | 直接相关，原译高度忠实且可直接复用。 |

每个候选使用一个 `score` 问题。无效的 legend、概率、加权分或字段会使整组 Score 排名无效；有效的 Noul 与 Choice 观测仍保留。Score 等级 3/4 概率和是当前项目对二元 usable 人工标签的试验映射，不是生产路由规则。

`gemini_decision.rerank_translation_memory` 接受可选 `observation_callback`；RAG 的 `query_translation_memory` 也允许调用方按单次查询传入该 callback，便于闭包关联本机的不透明 query ID。事件只含请求数、SDK 调用耗时、SDK 返回的 `usage.total_input_tokens`、兼容 endpoint 可能附带的未验证 `usage.total_cached_tokens`、状态、与 adapter 输入候选顺序一一对应的数值分数及候选索引排序，不含 query、来源、译文、异常文字或凭据。cached-token 缺失、格式异常或超过同时报告的输入总 token 数时记为 `null`，不影响排名和 cosine fallback。该额外字段进入生产 observation/request intent 与 v6 trial record，仅供兼容性诊断；v5 输入仍兼容但不含该字段。若响应提供非 unspecified block reason，或 API 以 HTTP 400 返回已知结构化拦截代码，callback 仅收到 `prompt_blocked` 固定状态，不收到 reason/code/message；一般请求错误仍为 `request_error`。Noul、Choice 与 Score 都不产生有效结果，已发送请求按 cosine fallback；实现不重试、不改写 prompt、不换 provider。调用方可用本机 candidate ID 按列表位置映射分数，并将索引排序映射成 evaluator 的 candidate ID 排序。耗时从 SDK `decisions.create` 调用前开始，到返回/抛错后结束，不含 client 构造及 callback 自身。callback 抛错会被 RAG 既有错误边界捕获并保留 cosine 顺序；数据收集器应在失败时明确报告缺失记录，不能把缺失当作模型回退结果。

示例只含合成 ID：

```json
{
  "schema": "translatorai.tm-decision-gold.v6",
  "experiment": {
    "dataset_id": "tm-gold-v6",
    "decision_model_id": "gemini-decision-1",
    "decision_policy_id": "noul-rel-fidelity-0.8-0.15-v1",
    "choice_policy_id": "choice-noul-gated-0.8-0.15-v1",
    "score_policy_id": "tm-reusability-score-0-4-v1",
    "cosine_index_id": "tm-embedding-v1",
    "minimum_useful_score": 0.8,
    "minimum_score_margin": 0.15
  },
  "records": [
    {
      "split": "development",
      "query_id": "dev-q-001",
      "candidate_ids": ["tm-a", "tm-b"],
      "cosine_order": ["tm-a", "tm-b"],
      "decision_order": ["tm-b", "tm-a"],
      "decision_status": "promoted",
      "decision_scores": {
        "tm-a": {
          "relevance_yes_probability": 0.95,
          "relevance_confidence": 0.95,
          "translation_faithful_yes_probability": 0.06,
          "translation_faithful_confidence": 0.94
        },
        "tm-b": {
          "relevance_yes_probability": 0.92,
          "relevance_confidence": 0.92,
          "translation_faithful_yes_probability": 0.9,
          "translation_faithful_confidence": 0.9
        }
      },
      "choice_status": "promoted",
      "choice_order": ["tm-b", "tm-a"],
      "choice_probabilities": {"tm-a": 0.04, "tm-b": 0.92},
      "choice_none_probability": 0.04,
      "choice_confidence": 0.92,
      "score_status": "valid",
      "score_order": ["tm-b", "tm-a"],
      "score_values": {
        "tm-a": {
          "score": 1.0,
          "probabilities": [0.0, 1.0, 0.0, 0.0, 0.0],
          "confidence": 0.83
        },
        "tm-b": {
          "score": 4.0,
          "probabilities": [0.0, 0.0, 0.0, 0.0, 1.0],
          "confidence": 0.71
        }
      },
      "judgments": {
        "tm-a": {"relevant": true, "translation_faithful": false},
        "tm-b": {"relevant": true, "translation_faithful": true}
      },
      "request_count": 1,
      "latency_ms": 125.0,
      "provider_input_tokens": 84,
      "provider_cached_input_tokens": 16,
      "reported_cost": {"amount": 0.001, "currency": "USD"}
    },
    {
      "split": "held_out",
      "query_id": "test-q-001",
      "candidate_ids": ["tm-c", "tm-d"],
      "cosine_order": ["tm-c", "tm-d"],
      "decision_order": null,
      "decision_status": "uncertain",
      "decision_scores": {
        "tm-c": {
          "relevance_yes_probability": 0.75,
          "relevance_confidence": 0.78,
          "translation_faithful_yes_probability": 0.7,
          "translation_faithful_confidence": 0.72
        },
        "tm-d": {
          "relevance_yes_probability": 0.78,
          "relevance_confidence": 0.75,
          "translation_faithful_yes_probability": 0.74,
          "translation_faithful_confidence": 0.76
        }
      },
      "choice_status": "uncertain",
      "choice_order": null,
      "choice_probabilities": {"tm-c": 0.4, "tm-d": 0.35},
      "choice_none_probability": 0.25,
      "choice_confidence": 0.4,
      "score_status": "valid",
      "score_order": ["tm-c", "tm-d"],
      "score_values": {
        "tm-c": {
          "score": 4.0,
          "probabilities": [0.0, 0.0, 0.0, 0.0, 1.0],
          "confidence": 0.89
        },
        "tm-d": {
          "score": 1.0,
          "probabilities": [0.0, 1.0, 0.0, 0.0, 0.0],
          "confidence": 0.68
        }
      },
      "judgments": {
        "tm-c": {"relevant": true, "translation_faithful": true},
        "tm-d": {"relevant": false, "translation_faithful": false}
      },
      "request_count": 1,
      "latency_ms": 118.0,
      "provider_input_tokens": null,
      "provider_cached_input_tokens": null,
      "reported_cost": {"amount": 0.001, "currency": "USD"}
    }
  ]
}
```

## 指标定义

- `relevance`: candidate 的 `relevant` 标签，用于诊断检索相关性。
- `translation_faithful`: candidate 的 `translation_faithful` 标签，用于诊断与来源相符程度。
- `usable`: 仅当 relevance 与 translation fidelity 都为 true，才算可复用 TM 候选；这是 RAG 复用的联合指标。
- 每种标签均对 cosine、Noul decision、Choice 与 Score 计算 top-1 accuracy、Hit Rate@1/3/5/8 和 MRR@1/3/5/8。MRR 分母包含该 split 的全部 query；没有命中时记为 0。
- Score 将 rubric 等级 3/4 概率之和作为“可复用”概率，与人工 usable 标签计算候选级 Brier 分数，并报告有效候选观测数；该等级映射是当前试验定义，不能直接当作线上阈值。
- 有益提升指 Decision 改变 top-1 且从不可复用候选改为可复用候选；有害提升反之。`harmful_rate_of_changed_top1` 的分母是所有 top-1 发生变化的 query；两边都不可复用的调序不计有益或有害。
- Noul、Choice 与 Score 的 ranking 分别和 cosine 比较；Choice 的 `no_usable_candidate` 是空排序，会作为未命中参与排名指标。一次请求同时承载三类问题，`request_count` 不会因 Choice/Score 增加。各自无排序时回退 cosine。延迟只对提供了数值的已请求 query 求平均，并报告 observation count。`provider_input_token_total` 只累计 SDK 实际返回的 token 数，同时报告观测条数和完整性；它不表示费用，也不用于补齐 `reported_cost`。v6 另外汇总 `provider_cached_input_token_total`、观测条数和完整性；v5 不输出这些字段。
- `reported_cost_totals` 按币种分别累加已提供金额；`reported_cost_complete` 只有在该 split 所有已请求 query 都提供金额时才为 true。部分金额不能视作总成本，工具也不会按 token 或公开价推算费用。
- `fallback_query_count` 表示实际请求中没有可用 Decision 排序的记录，包含 `unchanged`、`uncertain`、`prompt_blocked`、无效响应与请求错误；具体原因另由 `status_counts` 区分。`not_requested` 不计入请求 fallback。Choice 状态计数同样区分拦截；Score 的无效/拦截计入请求的 Score fallback。

## 执行

将按契约整理的数据保存在仓库外本地受保护目录，不要放入 Git。默认只报告 development：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_tm_decision.py C:\path\to\local-d1-evaluation.json
```

成功时 stdout 返回 JSON 聚合报告；错误时 stderr 只报告错误类别并返回代码 2，不输出输入内容。单文件限制为 10 MiB。每次报告只包含一个 split；development 可在 held-out 采集前用当前单 split 结果评估。只有在模型、prompt、索引、策略与接受门槛冻结后，才显式输出一次 held-out 确认结果：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_tm_decision.py C:\path\to\local-d1-evaluation.json --split held_out
```

仅在 development 上对显式给定阈值重放已捕获的分数：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_tm_decision.py C:\path\to\local-d1-evaluation.json --dev-policy 0.8:0.15 --dev-policy 0.85:0.15
```

最多提供 32 组互异门槛。输入至少须含 development 记录；可以是 development-only 文件或含两类记录的合并文件。输出只含 `development_only` 汇总与 `offline_replay_of_captured_scores` 模式，不计算或输出 held-out 结果。候选策略由调用者明确指定，不会自动搜索或推荐。

## G1–G3 实施路线

| 阶段 | 交付与依赖 | 验收与边界 |
| --- | --- | --- |
| G1 合同与 fallback | 当前 Decisions API `noul` 请求、概率/置信度解析及错误时保留 cosine 顺序。 | 本地合成和 SDK loopback 契约通过；不代表模型准确率或真实 endpoint 可用。 |
| G2 评测基础设施 `已实现` | 本页定义的严格 v5 输出 schema、内容无关观测 callback、SDK 输入 token 遥测、Noul/Choice/Score 并列 evaluator、二元与 0–4 人工盲标、人工等级 NDCG/Score 校准指标、development-only Noul 门槛回放和受控采集 CLI。 | 合成测试覆盖协议一致性、split 隔离、指标、恢复、重复请求保护、文本不落盘、损坏状态拒绝、标签/回执绑定及 aggregate-only 输出；不表示真实样本/服务质量。 |
| G2 数据与策略确认 | 标注 UI 与分数 sidecar 已实现；数据所有者仍须确认样本范围、合法/业务用途、标注责任、样本量、分层方式、endpoint 和预算；在 development 上预先选定任何策略变化。 | 人工审核来源/译文配对并双重核验争议；query 不跨 split。receipt 中审核者标签未经认证。未完成前不生成真实服务质量结论。 |
| G2 留出集复核 | 冻结候选集、模型、prompt、Decision 阈值和指标门槛后，对 held-out 只做一次确认性评估。 | 先约定可接受的有害提升上限、usable top-k 改善、请求/延迟/成本限制和样本量规则。held-out 失败则保留 cosine fallback，不在同一留出集上反复调参。 |
| G3 扩展能力 | G2 已在受控 trial 加入固定 Score rubric；只有 held-out 达到事先约定门槛后，才评估是否将 Choice/Score 用于生产 TM 辅助重排，并分别设计知识证据 triage 或译文审核升级提示。 | 每个新用途须重新明确输入类别 grant、人工标签、独立 held-out 集、错误处置、恢复与审计绑定。D1 输出始终只是辅助信号。 |

## 风险与回退

- 金标标注可能泄露作品内容。评测 JSON 不装正文，但创建标签仍可能接触来源和译文；必须确认数据用途及本机访问边界，真实模型发送继续受现有 profile grant 和 endpoint 逐项授权约束。
- 过小或偏斜样本会让 top-k、MRR 和 harmful promotion rate 波动很大。报告同时显示 query 数；样本量与分层验收门槛须在查看 held-out 结果前确定。
- 延迟与价格受 endpoint、重试、计量和时间变化影响。金额必须注明来源并保留原币种；工具报告的不是账单对账，也不会把金额换算成共同币种。
- G2 不改变运行时门槛、候选数、授权、embedding 或 cosine fallback。若数据或指标不通过验收，保持现行 cosine 优先与 D1 保守提升逻辑，不扩展到知识批准、翻译发布或复杂度路由。
