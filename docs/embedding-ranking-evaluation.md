# Gemini Embedding 检索评测

## 状态

- `已实现` 本地离线聚合器 `scripts/evaluate_tm_embeddings.py` 读取 `translatorai.tm-embedding-gold.v1`，比较 baseline 与 candidate 索引的排名、人工标签和可选查询耗时；报告 schema v2 提供两侧及配对时延的均值、p50 与 p95。
- `已实现` 可选 `--query-groups` sidecar 生成章节 cluster-bootstrap 95% 区间，报告 schema v3；数据格式、split 泄漏校验和限制见[Decision 评测中的共享分组契约](decision-ranking-evaluation.md#匿名章节分组-sidecar)。
- `已实现` `scripts/collect_tm_embedding_rankings.py` 可对两份当前 reviewed TM snapshot 使用各自的 query embedding identity 与 API profile，捕获同一批 query 的本地 cosine 排名；索引仍须具有相同章节顺序和完全相同的 reviewed 原文/译文对。默认 dry-run 不读取 API profile/凭据；显式 `--send` 并键入 `SEND` 后才加载 profile。
- `已实现` baseline/candidate identity 相同且 profile 路径相同时可共用一次 query 请求；不同 profile 分别生成向量并发送到各自配置的接收端。采集与恢复契约升级到 v2 文件命名空间，保留既有 v1 私有工件。
- `已实现` Gemini Embedding 2 可使用 API 默认维度，或显式请求 128–3072 的整数输出维度；768、1536、3072 是推荐档，其他值仅表示 API 能力，不表示质量/性能已评测。维度属于向量身份；向导保存设置不会重建或切换当前索引。
- `已实现` 正式 RAG 在整章 query embedding 前做 Gemini `countTokens` preflight；超出 8,192 tokens 或计数失败时，章节在 context 阶段停止。当前不切块，也不将失败降级为无 TM 匹配；合成章节级回归覆盖该边界。
- `未验证` 当前没有经过人工审核的真实 Embedding 检索评测数据；合成单测不证明 Gemini Embedding 2 的召回、语义质量、延迟、费用或服务可用性。

## 用途与边界

工具用于在同一批 query 和人工判定的候选上，比较现有 TM 索引与隔离候选索引的检索结果。报告分别显示相关性、译文忠实度和两者同时满足时的可复用性，另统计 top-1 有害变化和可选查询耗时。

降低输出维度会形成新的向量空间和新的 TM identity。生产 query 维度必须与被评测/启用的 candidate snapshot 匹配；旧向量仍保留但不参与新身份检索。先用目标 profile 生成 create-only candidate，再采集同一批 query 的 baseline/candidate 排名并评测；不得只改活动 profile 后将空结果误认为检索完成。Google 文档将 768/1536 列为 MRL 推荐输出，并以 3072 为默认维度；这只是官方能力说明，不是当前项目质量/性能数据。

离线评测器只读取本地 JSON。排名采集器会读取两份 reviewed snapshot，并可在明确确认后向 baseline/candidate 各自配置的 Embedding provider 发送 query；它不发送 TM 原文/译文。两者都不能验证标签来源、候选完整性或人工审核质量，亦不决定是否切换。真实样本授权、人工标注、预设验收门槛和最终切换仍由后续受控流程完成。

输入仅含短不透明 ID、索引身份、排名、布尔标签和可选耗时；禁止放入 query、原文、译文、向量、endpoint、Key、提示词或理由。输出保留 experiment/index/embedding identity 元数据，但不输出 query ID 或 candidate ID。

## 当前证据与测量盲区（2026-11-26）

- 本次只找到评测器、采集器、合成测试和文档；在仓库及其上级 TranslatorAI 工作区内，按 Embedding trial、gold、ranking 常见文件名未找到预生成匿名评测 JSON。因此本轮没有 Gemini Embedding 2 项目召回或延迟数值可分析。
- 当前评测在同一组 reviewed TM 原译对、相同章节顺序上做 baseline/candidate paired comparison，报告 relevance、faithfulness、usable 的 top-1、Hit Rate@1/3/5/8、MRR、首位有益/有害变化及配对 query latency。可选章节分组 sidecar 会按 opaque group 有放回重采样，报告 usable top-1 差及已观测的配对 query latency 差区间；少于 20 组会警告，少于 2 个有观测组时区间为 `null`。它仍是 pooled Top-k 描述，不创建全语料 recall 标签或项目质量证据。
- collector 对每个 identity 只保留各自 Top-8 的并集，评测标签必须覆盖这份并集。它可以比较两索引在可见候选中的 Top-8 排序，却不能估计完整 TM 语料中的绝对 recall，也看不到两个索引都排在第 8 名以后的相关候选。若验收目标包括 corpus-level recall，须另设固定的全量相关项金标或经过审核的宽候选池，并同时报告已判定/未判定候选覆盖率；没有这些数据时，应将结果称为 pooled Top-k comparison。
- 一次采集按 baseline 后 candidate 的固定顺序串行执行，没有热身、重复测量或顺序随机化。延迟含 query embedding 请求与本地 cosine 排名；它不是完整 RAG/pipeline 用户耗时。相同 identity 时会共用一次 query 向量，报告两侧相同耗时不构成独立双测。p95 在样本少时不稳定。
- 生产 `RAGEngine` 的逐实例 query-vector LRU 不参与排名采集；collector 直接调用 embedding provider，因此该缓存既不会改变这里的 paired query latency，也不应被用作 Gemini 服务延迟证据。
- 现行整章查询超限会停止章节翻译；评测分块候选时必须单独报告超限覆盖率、失败/弃权处理、检索排序和配对下游译文变化，不能只比较可运行章节的 Top-k 指标。若没有获准且能覆盖长章节的样本，切块方案仍是未验证候选。
- 现有评测不测 candidate 全量向量重建的 wall-clock、批处理吞吐、失败/重试率、索引文件大小、内存、真实 Embedding 账单或运行并发。降低到 768/1536 维虽能改变存储量和调用特征，但这些收益尚无本项目测量。
- 章节对齐脚本先用 anchor / Gale–Church 规则得到段落配对，再为已配对的原文生成 Embedding 向量写入 TM；Embedding 2 不负责决定段落如何对齐。因此本评测的检索指标不代表章节对齐准确率。若评估其对最终译文的贡献，还需独立的盲评翻译样本，比较相同译者/生成模型在 baseline 与 candidate 检索上下文下的忠实度、术语一致性和上下文错误。
- 当前数据契约接受一份人工标签集，但没有 Embedding 专属的双审核者一致性报告。标签可信度、候选池完整性及 reviewer 独立性仍需外部审核与分歧仲裁。

后续质量报告至少应按 development/held-out 分开列出 query 数、章节数、相关/忠实/usable 标签覆盖率、Top-k/MRR 变化、有害首位变化、章节区间及配对延迟样本数。性能比较需在固定硬件、并发、请求顺序和重复次数下预登记测量方法，并另外记录索引生成耗时、向量条目数、文件大小与真实账单。held-out 未通过预设门槛时，保留现有向量和 `TM_REVIEWED_PATH`。

## 数据契约

根对象只允许 `schema`、`experiment` 和 `records`。`experiment` 精确包含：

| 字段 | 含义 |
| --- | --- |
| `dataset_id` | 本地数据集的不透明标识。 |
| `baseline_index_id` | 现有索引标识。 |
| `candidate_index_id` | 候选索引标识，必须与 baseline 不同。 |
| `baseline_embedding_identity` | 向量身份 schema 1 或 2。 |
| `candidate_embedding_identity` | 候选向量身份 schema 1 或 2。 |

身份字段与 `embedding_provider.py` 一致。schema 1 不带 endpoint；schema 2 要求 64 位小写 endpoint SHA-256。`google-genai` 使用 schema 1，`openai-compatible` 使用 schema 2。API Key、完整 Base URL 和其他秘密字段不允许进入身份对象。

每条 record 精确包含：

| 字段 | 规则 |
| --- | --- |
| `split` | `development` 或 `held_out`；评测文件可只含一类，也可合并两类。 |
| `query_id` | 全数据集唯一的短 ASCII 不透明 ID，不能含 query 内容。 |
| `candidate_ids` | 1–128 个互异 ID，覆盖本条所有排名候选及已标注的相关候选。 |
| `baseline_order` | baseline 实际返回的 0–8 个候选 ID，顺序即排名；未返回的候选视作该列表之外。 |
| `candidate_order` | candidate 实际返回的 0–8 个候选 ID，顺序即排名。 |
| `judgments` | 必须逐个覆盖 `candidate_ids`；每个候选包含 JSON boolean `relevant` 与 `translation_faithful`。 |
| `baseline_latency_ms` | baseline 查询耗时，有限非负数或 `null`。 |
| `candidate_latency_ms` | candidate 查询耗时，有限非负数或 `null`。 |

候选排名可以为空，表示索引没有返回结果。候选集可以包含两个索引均未返回、但已由人工标记为相关的候选，用于计为召回未命中。重复 ID、未知排名 ID、文本字段、非 boolean 标签、重复 query 或身份 schema 不匹配时拒绝整份数据。

示例只使用合成内容：

```json
{
  "schema": "translatorai.tm-embedding-gold.v1",
  "experiment": {
    "dataset_id": "synthetic-embedding-gold",
    "baseline_index_id": "synthetic-baseline",
    "candidate_index_id": "synthetic-embedding-2",
    "baseline_embedding_identity": {
      "schema_version": 1,
      "provider": "gemini",
      "protocol": "google-genai",
      "model": "synthetic-baseline",
      "task_type": "default",
      "dimensions": 3
    },
    "candidate_embedding_identity": {
      "schema_version": 1,
      "provider": "gemini",
      "protocol": "google-genai",
      "model": "gemini-embedding-2",
      "task_type": "gemini-embedding-2-search-v1",
      "dimensions": 3
    }
  },
  "records": [
    {
      "split": "development",
      "query_id": "dev-query-001",
      "candidate_ids": ["tm-a", "tm-b"],
      "baseline_order": ["tm-a", "tm-b"],
      "candidate_order": ["tm-b", "tm-a"],
      "judgments": {
        "tm-a": {"relevant": true, "translation_faithful": false},
        "tm-b": {"relevant": true, "translation_faithful": true}
      },
      "baseline_latency_ms": 10.0,
      "candidate_latency_ms": 12.0
    },
    {
      "split": "held_out",
      "query_id": "test-query-001",
      "candidate_ids": ["tm-c"],
      "baseline_order": ["tm-c"],
      "candidate_order": [],
      "judgments": {
        "tm-c": {"relevant": true, "translation_faithful": true}
      },
      "baseline_latency_ms": null,
      "candidate_latency_ms": null
    }
  ]
}
```

## 指标定义

- `relevance` 使用 `relevant` 标签。
- `translation_faithful` 使用 `translation_faithful` 标签。
- `usable` 仅在两个标签均为 true 时成立。
- 每类标签分别对 baseline/candidate 计算 top-1 accuracy、Hit Rate@1/3/5/8 和 MRR@1/3/5/8；未返回的候选不算命中。
- `usable_top1_accuracy_delta` 是 candidate 减 baseline。
- top-1 改变时，candidate 从不可用变为可用计为 beneficial；反向变化计为 harmful。其他 top-1 排名改变不归入任一类。
- 查询耗时分别报告均值、p50、p95 与样本数；分位数使用非空样本的线性插值，位置为 `(n - 1) * fraction`。同一 query 两边耗时都有值时，先计算 candidate 减 baseline 的配对时延，再报告其均值、p50、p95 与样本数；没有样本时数值字段为 `null`。工具不推算价格、费用或索引构建成本。

## 执行

在本机受保护目录准备评测 JSON，不要将真实数据集加入 Git：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_tm_embeddings.py C:\path\to\local-embedding-evaluation.json
```

默认只输出 development 指标；冻结 candidate identity、排名采集和验收门槛后，才显式查看 held-out：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_tm_embeddings.py C:\path\to\local-embedding-evaluation.json --split held_out
```

文件可仅含 development、仅含 held-out，或合并两类记录；每次报告只包含所选 split。这样可在 held-out 尚未采集时完成 development 评估。工具不记录是否已查看 held-out，也不能阻止操作者重复运行。

成功时 stdout 只输出聚合 JSON。无 query-group sidecar 时报告 schema 为 `translatorai.tm-embedding-report.v2`，有 sidecar 时为 v3；gold 输入 schema 仍为 v1。输入文件上限 10 MiB；重复 JSON 字段、非法 schema、身份或 query-group sidecar 时返回代码 2，错误消息不包含输入内容。报告保留 experiment 元数据但不保留逐 query/candidate/group ID。

建议流程：

1. 先取得样本使用范围、接收方、`source_text` grant 和预算批准；query 保存在本机受控材料中，获批后才发送给 Embedding provider；TM 原文/译文不发送。
2. 用 `scripts/rebuild_tm_embeddings.py` 生成 create-only 候选，并经现有 TM 逐对审核流程形成隔离 reviewed snapshot。
3. 用下方受控采集器对同一批 query 生成 baseline/candidate 排名；再结合本地 candidate map 完成人工相关性/忠实度标签。跨 identity 评测须为每侧提供匹配该 reviewed index 的 profile；query 向量只在对应身份的向量空间内排名。
4. 在 development 上完成检查并冻结索引身份、标签和验收门槛，再进行 held-out 确认性评估。若不达标，保留当前 `TM_REVIEWED_PATH` 与旧 snapshot；切换只能由操作者显式执行。

## 排名采集

查询文件是仓库外的私有 UTF-8 JSON，最多 10 MiB，格式如下。`query_id` 必须是不含文本的短 ASCII 标识。

```json
{
  "schema": "translatorai.tm-embedding-ranking-input.v1",
  "experiment": {
    "dataset_id": "private-embedding-trial",
    "baseline_index_id": "baseline",
    "candidate_index_id": "candidate"
  },
  "split": "development",
  "records": [
    {"query_id": "dev-q-001", "query": "private query text"}
  ]
}
```

先对路径、来源 manifest 和 reviewed snapshot 做本地 dry-run。此步骤不读 profile/凭据，也不发送 query：

```powershell
.\.venv\Scripts\python.exe scripts\collect_tm_embedding_rankings.py `
  C:\private\queries-development.json `
  C:\private\baseline-reviewed.json `
  C:\private\candidate-reviewed.json `
  C:\private\embedding-results `
  --source-root C:\private\source `
  --translation-root C:\private\translations `
  --manifest source_manifest.json
```

只有样本接收方、`source_text` grant 和预算均获确认后，才显式加 `--send` 并键入 `SEND`：

```powershell
.\.venv\Scripts\python.exe scripts\collect_tm_embedding_rankings.py `
  C:\private\queries-development.json `
  C:\private\baseline-reviewed.json `
  C:\private\candidate-reviewed.json `
  C:\private\embedding-results `
  --source-root C:\private\source `
  --translation-root C:\private\translations `
  --manifest source_manifest.json `
  --baseline-profile C:\private\baseline-api-pool.json `
  --candidate-profile C:\private\candidate-api-pool.json `
  --send
```

每条未采集 query 最多向两个独立 profile 各发送一次；若两索引 identity 相同且 profile 路径相同，只发送一次并共用向量。请求前分别校验每个 binding 的模型 identity、API Key、来源和 `source_text` 授权。若不传 profile 参数，两侧均使用 `%LOCALAPPDATA%\TranslatorAI\api-pool.json`；跨 identity 评测应传入分别配置的 profile。每个 profile 只加载其 Embedding 凭据，不读取常规生成 API key。

Windows 向导默认把 profile 放在 `%LOCALAPPDATA%\TranslatorAI\api-pool.json`。要建立两份 profile，可在两个独立 PowerShell 会话中分别临时设置不同的 `LOCALAPPDATA` 根目录后运行 `scripts/configure_api_pool.py --interactive`；配置写入各自根目录下的 `TranslatorAI\api-pool.json`，凭据仍由 Windows Credential Manager 管理。采集时将这两个完整路径传给 `--baseline-profile` 和 `--candidate-profile`。profile 和实验输入/输出都应位于仓库外的用户私有目录。

结果与检查点写入仓库外已有输出目录；capture 不含 query/原文/译文，但私有 candidate map 含 `chapter_key` 和章节内 pair index，须按项目数据保护。标签应从本地 candidate map 对照后人工加入评测数据；未被任一 top-8 返回的相关 TM pair 也需加入 `candidate_ids`，否则 evaluator 无法计入该漏召回。

每个 query 发出请求前会 create-only 写入不含文本的 `sent_unknown` intent；任一请求结果未知时不会自动重发。只有所有已配置接收端都确认未收到该 query，才能使用 `--resolve-unknown QUERY_ID --resolution confirmed_not_sent` 解锁；双 profile 情况下两个接收端都必须确认。若不重试则可选择 `record_as_error`。同一输出目录有文件锁，重复执行会复用已完成 checkpoint。development 完整采集后用 `--freeze-development` 冻结，再以 `--split held_out --send` 运行留出集。

`--freeze-development` 与 held-out 示例（共用前述路径和授权参数）：

```powershell
.\.venv\Scripts\python.exe scripts\collect_tm_embedding_rankings.py `
  C:\private\queries-development.json `
  C:\private\baseline-reviewed.json `
  C:\private\candidate-reviewed.json `
  C:\private\embedding-results `
  --source-root C:\private\source `
  --translation-root C:\private\translations `
  --manifest source_manifest.json `
  --freeze-development

.\.venv\Scripts\python.exe scripts\collect_tm_embedding_rankings.py `
  C:\private\queries-held-out.json `
  C:\private\baseline-reviewed.json `
  C:\private\candidate-reviewed.json `
  C:\private\embedding-results `
  --source-root C:\private\source `
  --translation-root C:\private\translations `
  --manifest source_manifest.json `
  --split held_out `
  --send
```

该 collector 不构建索引、不生成标签、不估算真实费用、不自动选择索引，也不切换 `TM_REVIEWED_PATH`。它可按索引使用不同模型、Key 和 endpoint；仍须由数据所有者分别核对两个接收端、授权范围和预算。身份校验失败时不创建 send intent；请求完成状态未知时保留 intent 并拒绝自动重发。跨身份采集设施已实现，但真实质量验收仍依赖人工金标、预设门槛和获准的 held-out 数据。
