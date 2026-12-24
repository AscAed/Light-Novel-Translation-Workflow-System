# 知识库治理

> `部分实现` 全书知识候选生成与逐证据 AI 审核执行已接入统一 CLI，并使用 bundle、证据、预算和请求恢复门禁；代码契约有合成验证。作品级 reviewed 知识有截至 2026-12-02 的历史发布记录，当前是否仍匹配来源和 bundle 未在本轮核验；详见[项目现状](project-status.md)。全局知识分层、审核者身份与语义质量验收、风险人工裁决及翻译中知识变更闭环仍为`计划`。跨系统契约见[全书到单话翻译目标方案](end-to-end-workflow-target.md#知识模型与审核)。

> `计划` 知识候选、已批准快照、来源变更和 TM 隔离的分步任务与验收见[知识库与翻译闭环实施计划](end-to-end-workflow-target.md#知识库与翻译闭环实施计划)。读取当前批准快照不要求每次重新人工审核；写入/更正先形成候选并审核的完整闭环尚未实现。

## 当前数据类型

| 数据 | 当前路径/格式 | 当前用途 | 状态 |
| --- | --- | --- | --- |
| 作品元信息 | `Knowledge/作品基本信息.json` | 角色/作品上下文 | 文件存在；字段规范未正式定义 |
| 术语表（兼容格式） | `Knowledge/Glossary.json` | 原文命中后提供 src/dst/info | 文件存在；启发式解析；条目内审核状态未建模 |
| 已审核术语 bundle | 项目名模式固定使用 `Knowledge/Glossary_reviewed.json`；显式 JSON 配置使用调用者指定的 `GLOSSARY_PATH` | 项目名模式的 RAG 仅消费通过来源版本核验的批准术语 | 本地回执发布与来源新鲜度校验已局部实现；回执未签名/认证 |
| 翻译指导 | `Knowledge/guidelines.txt` | 全局/章节风格与约束 | 文件存在；章节标记依赖约定文本 |
| 故事概要 | `Knowledge/STORY_SUMMARY.md` | 按章节裁剪上下文 | 文件存在；来源和审核流程未定义 |
| 翻译记忆 | `Knowledge/translation_memory.json` | 段落向量检索与 few-shot | 运行时自动写入候选并原子替换；默认只检索来源核验过的审核快照，未配置快照时不注入 TM 示例；`ALLOW_UNREVIEWED_TM=true` 仅显式兼容调用可用，正式项目会拒绝；新条目有可选文件哈希/段落映射，旧条目无回填 |
| 自动提取草稿 | 全书草稿位于 `Knowledge/`；单话草稿按来源版本与 bundle key 放在 `Knowledge/ChapterDrafts/` | 候选来源核查；单话候选可经人工回执发布并按当前章节进入翻译上下文 | 草稿不构成批准；概要审核、可选术语审核、bundle/source 绑定和翻译前全章节预检已接入。语义质量与审核者身份仍未验证 |
| 全书候选与证据审核 | `Knowledge/Candidates/<run-id>/` | `/knowledge-generate` 生成绑定 verified bundle 的候选；`/knowledge-review` 逐项审核 claim/glossary 证据 | 本地入口、请求 intent/checkpoint、并发锁和未知结果拒绝重发已实现；合成测试验证代码契约。审核报告不直接发布 reviewed 知识；候选完整性、reviewer 独立性和语义质量尚未验收 |

## 风险

- 自动把译文写回 TM 会将未审校、错位或低质量段落传播到后续章节。
- 译文/TM 是两个文件，不能由单个文件系统原子操作共同提交。`chapter_transaction.py` 现先排他创建逐章恢复日志，再排他写译文并原子更新 TM；成功后删除日志。TM 写入失败或进程中断后，重跑会先验证日志绑定的章节映射、当前源文、译文哈希、格式门禁和 TM 基线，再幂等恢复；内容冲突时停止且不覆盖，日志保留供人工处理。TM 原子写失败时 `RAGEngine` 的磁盘及内存候选状态不变。该局部机制仅支持单写入者的进程中断重试，不提供多进程锁、断电持久性或通用对账；确认原译段落对齐后仍可用 `scripts/align_chapters.py` 手动重建 TM。
- 恢复日志包含完整译文明文，保存在输出文件同目录，最大 64 MiB；完成后删除。SHA-256 仅用于内容一致性校验，不是签名或审核凭证。中断在日志发布前可能遗留临时文件；不支持硬链接的文件系统可能无法创建日志。异常输出、源文或 TM 基线冲突需人工检查，不应手动删除待处理日志后直接继续。
- 知识抽取的三个草稿文件逐个排他写入，不构成文件组事务；来源清单最后写入并标记 `artifact_status: complete`。若异常导致清单缺失/无效，其他草稿可能残留，必须人工核对后再决定是否移走或重跑；脚本不会自动覆盖或清理。
- `scripts/align_chapters.py` 使用启发式段落对齐；对齐失败/错位可能制造错误训练样例。
- 术语表清洗规则以分隔符启发式识别词条和说明，可能错误拆分合法内容。
- 概要、人物关系、语气和文化注释尚无统一来源/置信度/冲突机制。
- 单一 JSON TM 更新可能被并发写入覆盖；并发场景未验证。
- 原子替换只能防止写入中断留下半截 JSON，不能提供多进程合并、版本回滚或知识审核。

## 实施经验与约束

以下结论来自当前实现与已有验证记录，不代表已发生过具体知识污染事故：

- 外部模型数据发送由 `PROVIDER_DATA_POLICY` 明确控制，默认空策略并拒绝未授权远端请求。请求类别为 `source_text`、`translation_text`、`book_knowledge`、`evaluation_samples`；前三类书籍数据和组成未定义的评测样本按高暴露处理，仅显式 `overseas` 来源可通过来源门禁。非 loopback 请求还须通过对应 Provider 的类别 allowlist。loopback OpenAI-compatible endpoint 免类别 grant，但仍执行高暴露来源门禁；embedding 路径始终检查类别 grant，mock runner 注入的 Gemini grant 只适用于合成测试。当前没有生产调用点使用 `evaluation_samples`，低暴露字段白名单尚未定义。用户已授权 JOJO/JYQF 接收其职责所需的最小类别；该决定不包括 Gemini embedding、Notion 或其他接收方。
- 流水线完成模型阶段并通过当前格式检查后会自动更新候选 TM；当前门禁拒绝空/非文本段落、段落数错配及逐段 `「」『』` 数量或顺序变化。未通过时不写译文或 TM。候选 TM 默认不参与检索；只有已加载的来源核验审核快照可进入提示词。通过格式门禁仍不等同于人工批准，也不能证明译文语义正确。
- 正式新 run 中，只有共享 `TM_PATH` 存在某个稳定 `tm_key`、但当前 run 的 Drafts 没有对应输出时，该 TM 项不再被当成已提交章节；工作流可重新生成译文，并由逐章事务在成功提交时替换该键。若本 run 已有输出但来源/TM 不匹配，仍保留文件并停止。此规则解决跨 run 旧键阻塞，不提供 TM 历史版本；无法从旧输出恢复的孤立 TM 词对可能在成功重译时被替换。
- 章节对齐使用启发式方法。对齐结果需要保留来源并可审查；仅仅成功生成向量或写入 JSON，不构成高质量双语样本的验收。
- `auto_extract_knowledge.py` 生成的是实验性草稿：写入前校验响应结构、必填字段和同一原词的冲突译名，并拒绝覆盖既有草稿。`KNOWLEDGE_PROVENANCE_draft.json` 记录实际输入章节范围/哈希、tokenizer 与每批输入/响应哈希、段落覆盖、术语精确匹配和概要/设定/叙述候选的段落级来源指针。启用 `--full-book` 时，CLI 还要求当前 catalog、checkpoint、bundle-set、对应 AI bundle 和 human root；授权预检通过后复核 bundle 身份与逐话映射，再从 AI bundle 读取正文。`book_bundle` provenance 绑定来源快照 ID、AI bundle ID、bundle-set/AI 文件路径与哈希及 episode 数；摘要和翻译入口必须匹配当前同一组身份。全书 `input_coverage` 仍只证明已验证配置章节集覆盖，不证明其超出平台声明目录的完整性。来源指针证明模型引用了哪段输入，不证明语义主张正确；其他知识和历史 TM 条目仍可能缺来源、置信度或审核状态。不得因结构校验或来源命中就将模型建议提升为已批准知识。2026-11-18 试点 bundle loader 与合成消费路径通过；没有向真实 Provider 发送本书正文或生成真实候选。
- 候选生成前可运行 `scripts/plan_knowledge_extraction.py`，只做本地 verified bundle、章节和 tokenizer/context/call-budget 预检，不调用 `Config.load_config`、不读取 `.env` 或 Provider key、不联网/写文件。命令要求显式传入当前 catalog、checkpoint、bundle-set、AI/人读根及本地 tokenizer；`--model-id` 是操作者声明，预检不验证 tokenizer 是否匹配该模型或端点模板。输出不含章节路径/正文；`minimum_provider_calls` 是已知下限，多批综合可能需要更多请求，价格未知时不估算费用。工具需在内存读取完整已验证 AI bundle 以复用真实批次规则；它不生成候选、检查服务可用性或审核语义。
- 候选生成后可运行 `scripts/review_knowledge_candidates.py` 做证据绑定审核预检；它重新加载当前 verified AI bundle，并核验 `Glossary_draft.json`、`STORY_SUMMARY_draft.md`、`KNOWLEDGE_PROVENANCE_draft.json` 的哈希、全书覆盖、章节 map、段落 ID 和 claim/glossary evidence。默认不加载配置、不读 key、不联网/写文件；`--execute` 才按显式 `--project` 或 `--config` 加载项目配置，使用当前 `PROOFREAD_MODEL` 路由，绑定预检声明的实际 request model、来源根、AI 根、source manifest 和 `Knowledge/Candidates/<run-id>` 目录，并检查 `source_text` 与 `book_knowledge` 授权。SDK 自动重试关闭；每批请求前 create-only 写 `sent_unknown` intent，同一 run 由跨进程锁串行化；通过决定 schema 和 token budget 校验的响应写入带请求摘要的 checkpoint。完整匹配 checkpoint 可复用；只有 intent 而没有 checkpoint 时拒绝自动重发，需先人工核对 Provider 侧状态。统一入口 `/knowledge-review` 先做只读预检，再单独确认外发。每项必须得到 `approved`、`rejected` 或 `escalated`，`approved` 必须引用当前候选证据；理由不得复述来源原文，文本校验会归一化大小写/空白/标点并拒绝短证据整段复现及连续 16 个以上字母/数字字符的原文片段。该启发式不能阻止语义改写泄漏。批次 checkpoint 和最终报告不复制原文段落，绑定候选/bundle/model/tokenizer/预算并支持恢复。该报告不自动创建 reviewed glossary/summary；reviewer 独立性、候选完整性和语义质量均未证明，全部批准也仍须使用现有发布器和回执门禁。

示例（从仓库根目录运行，所有路径需替换为当前已核验输入）：

```powershell
.\.venv\Scripts\python.exe scripts\plan_knowledge_extraction.py `
  --source-root <SourceArchive> `
  --catalog <catalog-relative-path> `
  --checkpoint <complete-checkpoint-relative-path> `
  --bundle-set <bundle-set-relative-path> `
  --human-root <human-edition-root> `
  --ai-root <RAWs_AI> `
  --tokenizer-json <local-tokenizer.json> `
  --model-id <declared-model-id> `
  --max-input-characters <positive-integer> `
  --context-window-tokens <positive-integer> `
  --max-output-tokens <positive-integer> `
  --safety-margin-tokens <positive-integer> `
  --message-overhead-tokens <positive-integer>
```

候选审核默认只做预检（不加载凭据）；需显式执行真实审核时，先完成授权/预算核验，再增加 `--execute`：

```powershell
.\.venv\Scripts\python.exe scripts\review_knowledge_candidates.py `
  --knowledge-root <Knowledge> `
  --source-root <SourceArchive> `
  --catalog <catalog-relative-path> `
  --checkpoint <complete-checkpoint-relative-path> `
  --bundle-set <bundle-set-relative-path> `
  --human-root <human-edition-root> `
  --ai-root <RAWs_AI> `
  --tokenizer-json <local-tokenizer.json> `
  --model-id <declared-model-id> `
  --context-window-tokens <positive-integer> `
  --max-output-tokens <positive-integer> `
  --safety-margin-tokens <positive-integer> `
  --message-overhead-tokens <positive-integer> `
  --expected-model-id <actual-request-model-id> `
  --project <project-name> `
  --execute
```

只有在确认 `PROOFREAD_MODEL` 实际路由、Provider 来源/类别授权、匹配 tokenizer/context 和费用预算后，才通过 `/knowledge-review` 的第二次确认执行；直接脚本执行也必须显式传入与预检相同的 `--model-id`、`--expected-model-id` 和项目配置。它不会自动发布 reviewed glossary 或 summary。当前没有未知 intent 的自动重置命令。
- 2026-11-15 新增运行时 fail-closed 子项：`RAGEngine` 拒绝将精确命名为 `Glossary_draft.json` 的文件作为术语输入；翻译流水线启动时拒绝将 `Glossary_draft.json` 或 `STORY_SUMMARY_draft.md` 配置为正式输入，且在读取项目知识前失败。现有 `Glossary.json`、`STORY_SUMMARY.md` 和旧项目格式保持兼容。该检查仅基于抽取脚本的约定文件名；改名后的草稿仍可能被当作正式文件，不构成审核记录、批准 schema 或完整知识状态机。
- 流水线与章节对齐器新写 TM 时在顶层可选 `source_provenance` 中按章节记录原文/译文文本哈希及每个 TM 对应的 1-based 段落序号；哈希针对读取后的 Unicode 文本重新编码为 UTF-8（文本 I/O 会统一换行），不是原始文件字节哈希。显式 `source_version_id` 的原始字节完整性由来源 manifest 的 `content_sha256` 独立验证。对齐无法精确映射时记录 `partial`/`unmatched`，不伪造引用。覆盖章节但未提供新索引时会移除该章旧索引，保留其他章节索引，避免元数据误指向新条目。旧 TM 不迁移，既有无来源条目仍不可追溯。
- Mock 和单元测试可验证本地数据流、格式与失败行为，不能验证真实模型输出或知识正确性。任何知识发布标准都应分别说明自动测试证据与人工/真实样本验收证据。
- 运行诊断不输出生成的校对意见；RAG embedding、知识抽取 CLI 和章节对齐 CLI 的失败信息不包含异常消息正文，以降低章节文本或上游响应被写入控制台/日志的风险。此约束不控制第三方 SDK 或外围调用工具自身的日志。
- 用户选择由专门审核 AI 审核并制定升级规则；风险分层、效果验证和错误条目更正/废弃流程仍需设计。具体外部 API 数据授权仍需人类确认；不得假设审核闭环已实现。
- 后续验收须覆盖候选隔离、审核决定和升级可追溯、冲突保留及更正/废弃；低风险 TM 的门禁与抽查也须有记录。审核 AI 的错误和升级效果需要获准样本评估，不能仅以模型输出或格式校验代替。

## 抽取来源清单 v1

- `schema_version` 固定为 `1`；`producer` 和 `generated_at_utc` 记录生成脚本、Provider/模型及生成时间。
- `prompt_sample_sha256` 校验实际送入模型的完整章节样本文本；`source_files` 记录文件名、完整源文件哈希、实际纳入提示词的字符数/哈希和段落数。
- `glossary_evidence` 仅按原词精确子串匹配，段落序号从 `1` 开始；未找到时 `occurrences` 为空。它是定位线索，不判断该译名或模型说明是否正确。
- `summary_source_chapters` 仅说明概要生成时纳入的章节范围，不给概要中的单条事实提供逐句证据。
- `input_coverage` 记录输入范围标签、完整样本 Unicode 字符数/上限，以及实际列入清单的章节数。`all_configured_chapters` 表示脚本处理了其取得的完整配置章节列表，不等同于远端目录完整性证明。token-budgeted 全书模式另记录 tokenizer SHA-256、显式 context/output/safety/message 参数、各批 token 计数与 paragraph ID；预算可信度依赖操作者提供与 `Config.PROOFREAD_MODEL` 匹配的 tokenizer JSON、上下文容量和消息开销。
- `batch_claim_evidence` 保留原文批次候选及批次内段落引用；`claim_evidence` 保存最终单批或跨批综合候选及其原文引用。综合 provenance 记录每轮候选 lineage、输入/输出 ID、token 与内容摘要；概要审核器会校验候选只能继承输入候选已有的段落 ID、引用位置及调用/token 总数。该检查证明可追溯关系，不证明语义正确或引用足以支持整条主张。
- 三份草稿逐文件写入；来源清单最后写入并将 `artifact_status` 设为 `complete`。缺少清单、状态不为 `complete` 或 JSON 无法解析时，整组草稿视为不完整，先人工检查残留文件。
- 2026-11-15 输入/外发前置检查：`scripts/auto_extract_knowledge.py` 按 `Config.PROOFREAD_MODEL` 复用 `get_primary_provider_route`，在读取章节正文前解析匹配的 OpenAI-compatible base URL、Provider ID 和专属 API key，再检查该 Provider 的 `source_text` 授权；创建客户端时再次检查。未知模型名、未授权类别或缺少远端 key 时不读取章节、不创建客户端或草稿。旧模式最多读取前 3 个所选章节，每个文件最多 16 MiB；样本截到 20,000 个 Unicode 字符。字符数不是 token 估算。
- 2026-11-16 全书输入模式（历史实现）：显式 `--full-book --max-input-characters N` 读取所有配置章节但以单请求字符预算执行；该历史实现已由 2026-11-17 token-budgeted 分批路径替代。
- 2026-11-17 token-budgeted 全书模式及 2026-11-18 综合增量：除全书字符上限外，CLI 还要求本地 tokenizer JSON、context/output/safety/message 参数。原文按段落分批，候选再按同一 tokenizer 预算作分层模型综合；原文抽取和综合合计最多 100 次串行 Provider 请求。综合只接收结构化候选，要求 `source_text` 与 `book_knowledge` 授权；引用只能来自当前综合输入候选，术语还须在引用原文段落中出现。超限段落、调用数/候选大小超限、截断/结构无效回复、冲突译名或无法在预算内完成综合时不写草稿。provenance 分别记录批次候选、最终综合 claim、段落覆盖、每轮候选 lineage、token 与输入/响应摘要。该逻辑由 synthetic fixture 验证；目标 tokenizer、端点 chat template、模型语义综合质量和候选正确性仍未验收，细节见[全书跨批候选综合](history/2026-12-07-pre-refactor/development.md#2026-11-18-全书跨批候选综合)。
- 2026-11-18 全书 bundle 绑定：新增 `book_bundles.py` 和 bundle-set marker；full-book CLI 必须提供匹配的当前 catalog/checkpoint/AI bundle，不能回退到直接扫描 AI 镜像。`KNOWLEDGE_PROVENANCE_draft.json` 保留 bundle 身份，概要 loader 与 `TranslationPipeline` 项目模式核对当前 bundle 哈希。loader 返回 `verified` 只验证本地版本、文件及索引一致性，不证明目录以外覆盖、模型内容或知识质量。验证使用合成 provider response；未运行真实知识抽取。

## 知识候选来源新鲜度核验

- 执行 `python scripts/validate_knowledge_provenance.py --root <原文数据根目录> --manifest source_manifest.json --provenance <Knowledge目录/KNOWLEDGE_PROVENANCE_draft.json>`，只读核验完整的 provenance v1 草稿及每个 `source_files` 条目；源文本摘要流式计算，不将全文载入内存。
- 记录 `source_version_id` 时，审计会验证所指 manifest artifact 的原始字节哈希、`normalized_source` 类型、相对路径及文本读取哈希，再对比同一 `artifact_id` 的最新追加版本。已有版本过旧时报告 `stale`，最新 artifact 无法校验时报告 `invalid`，来源字段不匹配时报告 `mismatch`。
- provenance 没有 `source_version_id` 时，即使当前文本哈希一致也报告 `unverified`；文本哈希已变化时报告 `stale`。退出码 `0` 表示全部核验通过，`1` 表示发现 stale/mismatch/invalid 或输入无效，`2` 表示存在 unverified。
- 工具不会输出来源正文，也不修改术语草稿、概要、provenance 或版本清单；报告是运行时观察，不是持久化批准/过期状态，不证明候选语义正确或已经审核。

## 草稿输入保护（局部实现）

- 自动抽取输出固定名为 `Glossary_draft.json`、`STORY_SUMMARY_draft.md` 和 `KNOWLEDGE_PROVENANCE_draft.json`。前两个若被显式设置为运行时 glossary 或 summary 路径，程序会在翻译流水线读取项目知识前拒绝启动；直接将 glossary 草稿传给 `RAGEngine` 也会失败。
- 这仅防止直接误配生成的候选文件名，不检测文件内容或 provenance 状态，也无法阻止重命名/复制到正式路径。现有正式路径仍是兼容的旧数据格式，不能据其文件名推断每条内容已审核。
- 2026-11-15 合成回归：草稿 glossary 被 RAG 拒绝；配置草稿 summary 时流水线在读取知识和构造 RAG 前拒绝。相关 12 模块和 mock E2E 结果见[开发与验证](development.md)。

## 审核回执与已批准术语表（局部实现）

- 默认 `pipeline.py --project <项目>` 固定读取 `Knowledge/Glossary_reviewed.json`，并通过 `RAGEngine(require_reviewed_glossary=True)` 在构造 RAG 时验证批准集合、当前 AI map、全书覆盖、bundle identity 及来源新鲜度。正式 Kakuyomu run 将同次已验证 bundle 身份传给 RAG；缺失、旧式、损坏、覆盖不全或过期时停止，不静默回退到 `Glossary.json`。显式 JSON 配置仍由调用者指定术语表路径并保留兼容格式。试点当前 reviewed glossary 的存在与有效性本轮未核验；历史发布记录见[项目现状](project-status.md)。
- `scripts/apply_knowledge_review.py` 从固定的 `Glossary_draft.json`、`KNOWLEDGE_PROVENANCE_draft.json` 和显式 `--review` 回执创建一个新的术语表 bundle；输出必须是新文件，不会覆盖既有文件。它也可生成绑定候选哈希的未完成回执模板；不调用 Provider，也不替 reviewer 作决定。
- 回执 schema v1 绑定候选术语表和 provenance 的原始字节 SHA-256；每个候选词条必须且只能有一个 `approved`、`rejected` 或 `escalated` 决定、非空理由，并记录 reviewer 的 Provider/model/review ID 和 UTC 时间。这些身份字段是调用者提供的声明，不签名、不认证，也不能证明某个 AI 实际审阅过内容。
- 发布前要求 provenance 的来源审计全部为 `verified`；重新核对 manifest 中 `normalized_source` 版本、相对路径、样本前缀哈希、段落数及术语实际出现位置。AI 路径中，输入 map 的 SHA-256 验证实际 AI 镜像原始字节；来源版本仍验证当前归档 lineage，规范化解码后的 AI 文本哈希单独匹配 provenance，不错误要求 AI 镜像原始字节等于 archive normalized 字节。输入 JSON 和每个源章节各限制为 16 MiB。审核结论只用于明确批准且有来源命中的术语；没有任何批准项时拒绝发布。输出保留决定、理由、证据位置和哈希，不复制原文正文。
- `RAGEngine` 识别 `_knowledge_review_schema: 1` bundle，验证状态、批准集合、规范化术语摘要和来源新鲜度；加载这类 bundle 时必须提供 `source_root` 与 `source_manifest_path`。该术语摘要是格式/一致性检查，不是签名或防篡改证明。项目名模式自动将 `GLOSSARY_PATH` 固定为 `Knowledge/Glossary_reviewed.json` 并启用严格验证；只有显式 JSON 配置保留调用者指定的兼容格式。
- 先创建模板：`python scripts/apply_knowledge_review.py --knowledge-root <Knowledge目录> --create-template review_receipt.json`。模板为每个术语预填 `pending`，绑定候选文件原始字节哈希，不含批准结论。完成 reviewer 信息、UTC 时间、每项决定和理由后，全书 AI 候选的发布命令需要传入 `--source-root <SourceArchive> --manifest source_manifest.json --edition-manifest source_editions_manifest.json --catalog <当前 catalog 相对路径> --checkpoint <完整 checkpoint 相对路径> --bundle-set <当前 bundle-set 相对路径> --human-root <人读版根目录> --ai-root <RAWs_AI> --require-full-book-coverage`；CLI 调用 verified bundle loader，并从返回结果派生完整章节 map 与 expected identity。对单话 AI 候选可传相同 bundle 参数但省略 `--require-full-book-coverage`。`--manifest` 是原始来源版本 manifest，`--edition-manifest` 是双版本索引/lineage manifest，不能互换。基于采集原文的非 AI 通用候选仍可只使用 `--source-root <原文数据根目录> --manifest source_manifest.json`。模板和 bundle 都是排他新建，候选文件在审核期间变化会使原哈希回执失效。该 CLI 不调用 Provider；reviewer 字段是未认证声明。完整命令和测试边界见[开发与验证](history/2026-12-07-pre-refactor/development.md#2026-11-21-k5-全书知识-bundle-绑定与审核入口)。
- 概要候选可使用 `scripts/apply_story_summary_review.py --knowledge-root <Knowledge目录> --create-template summary_review.json` 创建 `pending` 回执；补全 reviewer、UTC 时间、`approved`/`rejected`/`escalated` 决定和理由后，运行 `python scripts/apply_story_summary_review.py --knowledge-root <Knowledge目录> --source-root <SourceArchive> --manifest source_editions_manifest.json --source-input-root <RAWs_AI> --review summary_review.json --output STORY_SUMMARY_reviewed.json`。AI 来源候选必须提供 `--source-input-root`；发布器从已审核 provenance 读取相对镜像路径，以 manifest 中当前 `normalized_source` artifact 的字节摘要核验 AI 镜像，不读取归档正文。非 AI 来源可省略该参数并沿用归档正文核验。发布器绑定概要和 provenance 候选哈希，只接受明确批准，并要求 `summary_source_chapters` 与带 `source_version_id` 的 provenance 来源顺序一致、manifest 中均为最新 `normalized_source`。输出不复制原文正文；候选哈希在发布时核验，概要 bundle 与来源新鲜度会在翻译流水线初始化时再次检查。Kakuyomu 编排器与 `pipeline.py --project <项目>` 都强制读取 `Knowledge/STORY_SUMMARY_reviewed.json`，要求 bundle 覆盖完整 AI 章节映射并匹配各 AI 来源文件名/版本；缺失、未批准、过期或覆盖不符时，在加载其他知识或启动翻译前失败。显式 JSON 配置仍可使用旧 Markdown 手工概要兼容路径，但该路径不提供审核/来源新鲜度证明。回执和 bundle 都是本地可编辑、未签名 JSON，哈希只检测未同步修改，不认证审核者或证明语义正确。
- 单话抽取结果位于 `Knowledge/ChapterDrafts/episode-<position>-<episode-id>-<source-version-hash>-bundle-<bundle-key>/`；保留旧目录名兼容同一 bundle 的既有审核产物。概要审核发布使用基础 `source_manifest.json` 加 `source_editions_manifest.json` 与当前 AI input map；局部术语表用 `scripts/apply_knowledge_review.py` 发布时传同一 bundle 的 `--catalog`、`--checkpoint`、`--bundle-set`、`--human-root`、`--ai-root`，但不要求全书 coverage。当前仅 `scripts/run_kakuyomu_workflow.py` 在本次 Kakuyomu run 中启用单话知识门禁，要求每个待翻译非空章节具备与当前来源和整书 bundle 匹配的单话概要；局部术语表存在时仅注入批准词条，并与全书术语表合并，译名冲突即停止。全章节预检在首个模型调用前执行，章节上下文构建时再次核验。其他入口未启用此门禁。
- 全书 provenance 可记录最多 1000 个章节，与 Kakuyomu collector 的目录上限一致。概要候选审核器校验全书覆盖计数并支持最多 1000 个来源；发布时逐个验证当前 `normalized_source`/raw lineage，并限制单文件 16 MiB、累计源文件读取 128 MiB。术语审核器同样验证全书覆盖计数，允许空正文话目以 0 字符/0 段落保留在 provenance 中；发布逐源验证并限制单文件 16 MiB、累计 128 MiB。超过数量或读取限额时拒绝发布，不会缩减候选覆盖范围。
- 这是候选隔离与局部发布机制，不是端到端 AI 审核服务或完整知识状态机。TM 默认检索门禁已实现：无审核快照时不检索候选，兼容开关需显式启用。全书预读现可按配置 tokenizer/context 限额分批提取，再对候选做分层模型综合，并保留原文段落指针和综合 lineage；Kakuyomu 正式编排入口与通用项目名翻译模式都要求已批准的全书概要 bundle，并核对其有序 AI 来源文件名/版本与当前章节映射一致。该门禁在项目模式加载时生效；显式 JSON 兼容配置仍可沿用旧 Markdown 概要，不等同于默认项目流程。真实 tokenizer/context 参数、真实目录人工映射和综合语义质量尚未验收；逐项来源指针不证明语义正确。系统不验证回执签名、审核者身份或模型质量，也未实现风险分层、升级效果评估、低风险抽查、冲突更正/废弃或历史迁移，因此阶段 2 仍为`部分实现`。

## TM 来源索引 v1

- TM 顶层的 `source_provenance` 按章节文件名索引，记录 `producer`、源/译文文件名与 SHA-256，以及 `pair_mappings`。
- 每个映射对应 `chapters[章节名]` 中相同 1-based 序号的条目；其 `raw_paragraph_indices` 和 `translation_paragraph_indices` 是相对各原始章节文件的 1-based 段落序号。
- 每一侧的段落引用必须随 TM 条目序号严格递增且不重叠；共享 schema 校验在持久化前拒绝重复或倒序映射。
- `trace_status` 为 `matched`、`partial` 或 `unmatched`，只描述文本位置是否映射成功，不表示译文正确或经过审核。
- 字段为可选，旧 TM 读取不要求迁移；带索引的新写入会替换该章节索引，不带索引的覆盖写入会清除该章旧索引。来源哈希基于应用读取的 UTF-8 文本，不含正文副本。

## TM 来源核验

- 执行 `python scripts/validate_tm_provenance.py --project <项目名>` 可只读核对来源文件哈希、段落序号与 TM 中保存的原译词对。配置 `SOURCE_MANIFEST_PATH` 时，还会验证记录的 `source_version_id`，并在同一 `artifact_id` 有更新的 `normalized_source` 版本时报告 `stale`；未配置 manifest 的版本关联报告为 `unverified`。
- 工具通过 `read_child_text` 读取配置目录内的文件，拒绝路径穿越和符号链接；不修改或修复 TM。
- 退出码 `0` 表示所有已索引章节核验一致，且没有未索引章节；`1` 表示索引结构、哈希、引用范围或词对内容不一致；`2` 表示旧 TM 无索引、来源映射为 partial/unmatched 或源文件不可读取。`2` 表示证据不完整，不代表通过。
- 核验只证明记录与当前文件的结构和文本位置一致，并可指出 manifest 中存在更新来源版本；它不自动改写或标记译文/知识状态，也不判断译文准确性、知识审核状态、原文授权或模型输出质量。

TM 与知识 provenance 的源文本摘要均针对文本模式读取后重新编码的 UTF-8，不等同于 manifest 对字节保真的 `.md` 文件计算的原始字节摘要。审计分层核验这两种摘要；尤其不能直接比较 CRLF 文件的字节哈希与换行统一后的文本哈希。

## TM 审核回执与显式检索快照（局部实现）

- 先为当前 TM 和已验证来源创建 `pending` 回执模板：`.venv\Scripts\python.exe scripts\apply_tm_review.py --tm <Knowledge\translation_memory.json> --source-root <原文数据根目录> --translation-root <译文数据根目录> --manifest source_manifest.json --chapter 第1話.md --create-template tm_review.json`。`--chapter` 可重复指定 TM 章节键；省略时选择全部章节。所选章节必须具有当前 manifest 版本、完整且新鲜的原/译文哈希与逐对映射，所有 pair embedding 维度必须一致。
- 模板绑定完整 TM 文件和 manifest 原始字节 SHA-256，并为每个原译对生成内容哈希。填写 `reviewer.provider_id`、`model_id`、`review_id`、UTC `reviewed_at_utc`，并为每一对填写 `approved`、`rejected` 或 `escalated` 及非空理由后，发布：`.venv\Scripts\python.exe scripts\apply_tm_review.py --tm <Knowledge\translation_memory.json> --source-root <原文数据根目录> --translation-root <译文数据根目录> --manifest source_manifest.json --review tm_review.json --output translation_memory_reviewed.json`。发布前重新核对候选、回执、manifest 和原/译文件；只输出明确批准且 provenance 为 `matched` 的原译对，重排其段落映射。没有批准项或输出文件已存在时拒绝发布。
- 回执模板和审核快照在 TM 所在目录排他新建，不覆盖文件。该工具不调用 Provider 或 AI；审核人、模型和审核时间是未认证声明。SHA-256 绑定用于发现不同步修改，不是签名或防篡改凭证，也不能证明内容已实际审核或译文正确。
- 显式将 `TM_REVIEWED_PATH` 设置为已发布快照路径（环境变量或配置 JSON）时，`RAGEngine` 在初始化时加载该快照，并按当前 manifest、原文和译文重新核验后用于检索。运行时新增 TM 仍写入 `TM_PATH` 的完整可写记忆，不会改写审核快照；TM 或来源变化后旧快照会因哈希/来源不匹配而拒绝加载，应重新审核并排他发布新文件。默认未设置 `TM_REVIEWED_PATH` 时不检索未审核候选，也不为查询生成 embedding。`ALLOW_UNREVIEWED_TM=true` 仅用于显式兼容调用；正式项目翻译会在读取知识前拒绝该配置。若审核快照已配置，始终以快照为准。此开关不追溯批准旧 TM，也不改变候选写入行为。
- 该原型不实现审核 AI 调用、审核者认证、风险分层与升级规则、抽查策略、更正/废弃、审核历史迁移或候选冲突解决。完整合成验证与限制见[开发与验证](history/2026-12-07-pre-refactor/development.md#2026-11-15-tm-审核回执与显式检索快照)。

## 后续候选知识状态建议

以下是全局知识状态机的设计建议，不是现有 schema；术语审核回执的局部决定格式见上节：

```text
candidate -> reviewed -> approved -> deprecated
```

每条候选知识至少应能追溯书籍、来源章节/段落、原文摘录、提出时间/流程、置信度和审核结论。持久化格式、版本兼容和审核 UI 尚待决策。

## 采集元数据与版本边界

- 来源平台元数据、章节简介、Tag 和全书预读结果都属于外部来源或模型候选，不能因进入项目目录就视为已验证知识。
- 规划中的原始采集、规范化章节、翻译和知识候选需关联来源 ID、版本、哈希及段落位置；来源版本变化时标记依赖该版本的译文/知识待复核，不静默覆盖。
- 将原文/译文备份到 Notion 属于向另一外部服务披露数据，须独立于模型 Provider 的 `PROVIDER_DATA_POLICY` 取得授权。Notion 计划定位为副本，不是批准状态或权威版本的替代品。
- 采集平台许可、来源版本、Notion 同步和删除策略见[原文采集与成果归档方案](source-ingestion-and-publication-plan.md)；本节只维护知识信任/审核规则。

## 建议写入规则

1. 翻译、对齐或抽取阶段只产生候选，不自动把新术语/剧情推断标为已批准。
2. 依据来源区分原文明确事实、译者决策、模型推断和外部解释。
3. 发生冲突时保留冲突及证据，不能以最近写入值静默覆盖。
4. TM 只有经过格式/段落验收并进入来源核验审核快照的原译对才可默认进入正式检索集合；候选写入仍自动进行。低风险 TM 的抽查与风险分层仍待设计、验证。
5. 支持更正、废弃和回溯；不得通过删除历史证据掩盖知识污染。
6. 不默认将一本书的私有术语/剧情知识跨书共享。

## 需要人类决策

- `需要人类决策`：哪些项目数据允许发送到各外部模型/API，以及是否允许保存供应商请求日志。
- `计划`：专门审核 AI 制定升级规则并执行风险分层审核；术语候选先审核，高风险人物/剧情事实逐条批准，低风险 TM 经门禁和抽查。风险分类、抽样和效果需设计验证。
- `计划`：按版本保留至用户显式删除，设计本地及远端删除和撤回处理；适用保留义务仍待核实。

具体外发授权未确认前，外发策略保持空表；候选 -> 已批准规则和目标 schema 是设计约束，不能宣称已在软件中生效。
