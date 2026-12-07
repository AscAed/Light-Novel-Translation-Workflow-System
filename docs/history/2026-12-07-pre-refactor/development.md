# 开发与验证

本文件按阶段追加验证记录；较靠前的增量优先于其后较早日期的历史快照，旧记录中的“下一步”不自动代表当前未完成状态。

## 2026-12-07 项目工具与依赖补充复核

- `依赖` 本次开始时 `pip check` 报告 `huggingface-hub 2.6.0` 缺少当前 Windows 平台需要的 `hf-xet`。按已安装包声明补装 `hf-xet 1.8.0` 后，`pip check`、`hf_xet` 与 `tokenizers` 导入通过；现有 `openai 3.50.0` 未更改。未确定缺失原因，未改项目依赖声明。
- `工具` 项目级 [.codex/config.toml](../../../.codex/config.toml) 覆盖 Serena 的启动命令，将可执行文件和参数分开，并启用其 Codex 上下文及工具接口。Codex CLI 读取到该覆盖；独立本地 MCP 握手返回 23 个工具，包括 `find_symbol`。握手使用禁用本地仪表盘和 GUI 的附加参数；未激活项目或验证语言服务及符号查询。
- `完整单测` 当前正常 Windows 登录上下文执行 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,806 项运行，10 项跳过，0 失败（186.926 秒）。其中包含使用随机合成凭据的 Windows 凭据测试；不代表真实账户或 Provider 验证。
- `边界` 本轮未重新运行 mock E2E；最近的独立结果见下节。未修改用户全局 MCP 配置或 Serena 全局项目注册表；当前会话是否重新加载项目 MCP 配置及后续会话的语言服务可用性尚未验证。

## 2026-12-07 SDK 异常测试兼容性复核

- `范围` 将连接异常与状态异常测试中的合成请求、响应对象补充 SDK 使用的属性；原有回退、授权和异常行为断言保留，生产代码与依赖声明未改。
- `定向验证` Windows Python 3.14.7 下，现有 `.venv` 的 `openai 3.50.0` 和独立临时环境的 `openai 3.65.0` 分别运行 API 池回退定向用例及 `tests.test_pipeline_contracts`：各 189 项通过。临时环境安装了项目声明的依赖，验证后已删除；不据此推断其他 SDK 版本或真实 Provider 行为。
- `完整单测` 最终测试文件下 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 在沙箱运行 1,806 项，2 项 Windows 凭据测试因登录会话限制报错、10 项跳过，其余通过（175.909 秒）。两项随机合成凭据测试在正常 Windows 登录上下文单独运行通过；不是一次完整测试套件通过。
- `E2E` `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（236.899 秒）。该运行与测试替身最后一次修改并行，后续修改只涉及单元测试替身，不涉及应用代码或 E2E 测试。
- `环境` 原 `.venv` 保持 `openai 3.50.0`；`pip check` 和统一 CLI `--help` 通过。依赖仍未锁定，两个版本的定向通过不等于所有解析组合均通过。

## 2026-12-07 本地开发环境恢复与验证

- `基线` Windows 沙箱中的 Python 3.14.7 虚拟环境起初仅能发现 pip；`pip check` 虽通过，但六项 Windows 直接依赖未安装，统一 CLI 无法启动。按 `requirements.txt` 恢复依赖，没有修改声明或项目源码。
- `依赖` 最终安装的直接依赖为 `aiohttp 3.14.5`、`google-genai 3.7.0`、`numpy 2.5.5`、`openai 3.50.0`、`tokenizers 0.23.3`、`prompt_toolkit 3.0.53`；版本均满足当前 Windows 适用声明，`pip check` 通过。Linux 条件依赖未在 Windows 验证。
- `兼容性` 初次安装解析到 `openai 3.65.0`，现有一个定向测试使用 `object()` 构造 SDK 异常时报缺少 `headers`；仅将本地环境恢复到历史记录的 `3.50.0` 后，该定向测试通过。此结果不证明真实 Provider 行为，也不证明其他版本范围可用。声明未锁定，未来重新安装仍可能解析到不同版本。
- `验证` 最终环境中 `.venv\Scripts\python.exe run_translator.py --help` 通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py` 在沙箱运行 1,806 项：2 项 Windows 凭据存储测试因错误码 1312 报错，10 项跳过，其余通过；这两项使用随机合成凭据的测试在正常 Windows 登录上下文单独运行均通过。不能将两种上下文的结果合称一次全套通过。
- `验证` 最终环境中 `.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 loopback mock E2E 通过（231.989 秒，退出码 0）。此前 `openai 3.65.0` 环境也运行了 7 项 mock E2E 并通过。测试中的内容过滤等失败日志属于测试覆盖的负向路径。
- `边界` 未进行真实 Provider 请求、账户或质量验收；外网包安装按本机代理要求执行。工具发现与连接状态见[工作区与工具配置](workspace-tools.md)。

## 2026-12-02 K5-5 当前审阅阻断与回执哈希绑定

- `真实 review 状态` `translation_plan_review_ai_raw_html_schema2_2026-11-19.codex-full-content-review-2026-12-02.json` 当前 SHA-256 为 `a19453a8ba210aa6723f99122804f9f5e9a8281d98ebdf99bb6586b39840c27e`，绑定计划 SHA-256 `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`。决定计数为 mapping 88 pass；AI edition 87 pass / 1 fail；human edition 87 pass / 1 fail。发现阻断项后已停止；其余既有 `pass` 值保留在文件中，但未在本轮重新核验，不据此认定全书已审。
- `审批回执失效` 现存 schema v3 receipt `translation_plan_review_ai_raw_html_schema2_2026-11-19.codex-plan-approval-2026-12-02.json` SHA-256 `a2dc3d13fcfc9013663db51e4afdce479418dcea0bde95ed207edda50784c335` 仍绑定旧 review SHA `523197e400a883e264b59394360579e80768221f91453a82e6ce97f3627471a9`。只读调用 `verify_approval_receipt(..., current_review_sha256=<当前 review SHA>)` 明确以 current-review mismatch 拒绝；旧回执未修改。
- `代码门禁` `verify_approval_receipt` 对 schema v3 强制要求当前 review SHA 并用 `hmac.compare_digest` 比较。translator CLI 和 `scripts/run_kakuyomu_workflow.py` 在 AI edition 翻译前均重新完整验证 review/human index，再核对回执；失败时不启动 Provider。没有创建新 receipt 或翻译 run。
- `验证` `.venv\Scripts\python.exe -m unittest tests.test_translation_plan_approval tests.test_kakuyomu_workflow tests.test_translator_cli -q`：194 项运行、1 项 Windows 能力跳过、0 失败。`.venv\Scripts\python.exe tests\run_tests.py`：本机 loopback mock E2E 7 项通过（286.837 秒）。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,806 项运行、10 项 Windows 能力跳过、0 失败（207.904 秒）。实际旧 receipt/current review 哈希不匹配复验通过；测试及验证没有调用真实 Provider。
- `安全与范围` 本次以 JSON 决定字段和回执摘要进行只读核对，没有重读或输出小说章节正文。审阅工作文件与 receipt 均未改动；全书语义审阅仍不完整，当前不能批准翻译或发布。
- `当前差异` 本节取代紧随其后的旧“全量 pass”记录作为现行状态；旧 review SHA 和 receipt 保留为历史审计材料，不能用于当前 plan execution。

## 2026-12-02 K5-5 旧计划完整内容审阅记录（已失效）

> 以下记录对应旧 review SHA 和旧审批回执；被本节上方的当前失败审阅取代，不代表当前审批有效。

- `工作文件` 本地忽略的 `projects/祝福のネトラレラ/Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-19.codex-full-content-review-2026-12-02.json` 已记录 88 话的 mapping、AI edition、human edition 共 264 项决定，均为 `pass`，issues 为 0。严格模板校验通过，review SHA-256 `523197e400a883e264b59394360579e80768221f91453a82e6ce97f3627471a9`；绑定 plan SHA-256 `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`。工作文件被 `.gitignore` 的 `projects/*` 规则排除，不含正文。
- `核验方法` 对每话经来源 manifest、edition indexes 和 artifact SHA 校验的 raw/AI/human 文本，逐一比较当前生产 `_prepare_ai_text(raw)` 与 AI edition、`_prepare_human_text(raw)` 与 human edition，88 话完全一致。`validate_source_editions` 独立复验返回 `verified`：88 话，raw 793,183 bytes，AI 774,253 bytes，human 799,293 bytes；AI index SHA `09da2e6cd41c549827fbf7eba15abf217cc8814a55a5a15bf9ab1524fe1c3246`，human index SHA `f8ab75632b104836f81d2fddb3c27ca498bf0fabc5dc560d617f033285dfbe6c`。
- `计划审批` 通过 Windows unified CLI 的 `/translation-plan-approve` create-only 创建并复验 schema v3 回执 `projects/祝福のネトラレラ/Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-19.codex-plan-approval-2026-12-02.json`。receipt SHA-256 `a2dc3d13fcfc9013663db51e4afdce479418dcea0bde95ed207edda50784c335`，绑定上述 plan SHA 与 review SHA；`approved_by=CodexAI/GPT-6` 是填写者自报标签，不是身份认证。
- `验收边界` 以上证明逐话映射、来源绑定及两版清洗输出与当前生成规则精确一致；不证明源文语义正确，也不构成日文校对或译文质量验收。计划审批回执已创建，但没有启动翻译任务；无 Provider 调用或网络请求，源文本未写入审核工作文件。
- `复验命令` `.venv\Scripts\python.exe scripts\validate_source_editions.py --source-root 'projects\祝福のネトラレラ\SourceArchive' --catalog source_catalog.raw-html-2026-11-17.json --human-root '..\祝福のネトラレラ(祝福的寝取系女主)\生肉' --ai-root 'projects\祝福のネトラレラ\RAWs_AI'`。严格内容回执与审批回执已分别使用 `verify_plan_review_template(..., require_complete=True)` 和 `verify_approval_receipt(...)` 复核。
- `下一步` K5-5 受控翻译试点仍需独立的译文质量验收。发起后续 Provider 请求前，按该请求重新核对授权与 PowerShell 代理配置；本次计划审批不启动外部请求。

## 2026-12-02 Windows 计划完整内容审阅 CLI

- `统一入口` 新增 `/translation-plan-content-review`，读取已保存计划、pending 内容模板和当前人读版索引；用户确认后逐话显示哈希校验过的 raw/AI/human 版本，并把决定写入单独的 resumable working review。每项决定变更后原子保存；`q` 可保存并退出，EOF/中断保留已有决定。该动作不生成审批回执，审批仍由现有命令重新完整校验。
- `会话路径` 计划模板、内容工作文件和当前审核路径使用不同上下文键；新计划/模板清除旧审核和审批路径。内容审阅确认启动后清除旧审批回执引用，成功或留下工作文件时记录可续审路径。拒绝链接目标，并阻止工作文件覆盖计划、模板或 human index。
- `Windows 字节一致性修复` 首次测试发现文本模式换行转换会令 Windows 上第二次逐项保存时的 SHA-256 与磁盘字节不一致。新工作文件以 canonical UTF-8 bytes create-only 建立，后续更新用 `write_bytes_atomically`，使每次回读摘要与实际文件 bytes 一致。
- `验证` `.venv\Scripts\python.exe -m unittest tests.test_translation_plan_content_review tests.test_translator_cli tests.test_translation_plan_approval tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow -q`：218 项运行、0 失败、2 项因当前 Windows 符号链接能力跳过；完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1,806 项运行、10 项 Windows 能力跳过、0 失败（193.473 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 的 loopback mock E2E 为 7 项通过（249.513 秒）。相关 Python 文件 `py_compile`、统一入口 `--help` 与 `git diff --check` 通过。`tests\run_windows_translation_plan_tui_smoke.py` 在 Windows TTY 中从独立 CLI 会话完成 synthetic plan、pending template、raw/AI/human 逐话审阅和 schema v3 hash-bound approval receipt。
- `验收边界` TTY smoke 只使用临时 synthetic 项目；其中的 pass 决定不代表本书内容审核。真实 88 话计划仍需逐话内容判断及翻译质量验收；本阶段没有 Provider 请求、外网访问或真实书籍内容读取。

## 2026-12-02 evidence 契约与真实 checkpoint 复核

- `审阅规则` 对综合结果逐条处理：`map` 必须选择本次综合请求实际输入、类别/术语与输出相符的候选，并且所选 `evidence_ids` 精确属于这些候选且经语义核对支持结论；`exclude` 必须记录理由并从派生结果移除；来源或语义无法确认时 `escalate`，阻止恢复。遗漏 glossary 来源只能绑定精确输入候选及其 evidence 恢复，或排除/升级。唯一候选提示和结构校验都不代替语义审核。
- `新旧请求身份` 正式 synthesis prompt 使用 `candidate-lineage-v2`，contract/prompt 版本及完整消息 payload 进入新的 ledger request SHA。旧 retry-0006 SHA `4ddb0c8773cb669106a8f3f9d57e034fbe783cbd5be8eccfa7c7259ba01eacf6` 仍绑定 v1；其恢复只创建含 `legacy_response_reviewed` 状态的隔离派生稿，recovery receipt 绑定旧 run/request/response/result/candidates/sources。provenance、glossary/summary review receipt、publisher、运行时 bundle gate 与 freshness audit 均重验 contract/receipt；不得将旧 request 追认为 v2。
- `retry-0006 只读复核` `.venv\Scripts\python.exe scripts\recover_legacy_synthesis_checkpoint.py --candidate-dir projects\祝福のネトラレラ\Knowledge\Candidates\k5-jyqf-gemini36-20261130-05 --tokenizer-json <本地 Gemma 4 artifact> --request-id synthesis-R001B0001-retry-0006 --diagnose` 成功；request/response SHA 与既有记录一致，18 个 extraction batches、319 个输入候选、113 个输出项，其中 113 项缺 candidate mapping、20 项 evidence 超出 related-candidate 范围、漏 1 个 glossary 来源词。状态仍为 `legacy_checkpoint_verified_for_review` / `not_compliant_with_v2_until_reviewed`；tokenizer compatibility=`unknown`，Provider calls=0，source run 未修改。
- `retry-0007 只读复核` `scripts\diagnose_synthesis_checkpoint.py` 验证 retry 祖先链及 run/request/response 跨文件摘要绑定；payload 未保存，故不重算 request SHA。响应 `finish_reason=length`，处置 `rejected_incomplete`，映射审阅未执行、不可发布；intent 中缺失的历史 contract/prompt metadata 保持未知，不按当前代码补写。
- `真实派生产物门禁` 对隔离 `RecoveredDraft-v7/KNOWLEDGE_PROVENANCE_draft.json` 运行 bundle-bound `scripts\validate_knowledge_provenance.py`：88 verified、0 stale/mismatch/invalid/unverified。该结果验证当前来源和 recovery receipt/contract 绑定，不证明 reviewer 身份或语义正确性；产物只在隔离候选目录。
- `验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_evidence_scope tests.test_knowledge_evidence_diagnostics tests.test_knowledge_review tests.test_story_summary_review tests.test_knowledge_provenance_audit tests.test_knowledge_extraction_unit tests.test_knowledge_extraction_execution tests.test_recover_legacy_synthesis_checkpoint tests.test_diagnose_synthesis_checkpoint tests.test_downstream_freshness_snapshot -q`：191 项通过；`.venv\Scripts\python.exe -m unittest tests.test_translation_plan_approval -q`：23 项通过。相关代码 `py_compile` 与 `git diff --check` 通过。没有 Provider 请求或 checkpoint 写入。
- `下一步` K5-2 的 contract/provenance/review/release/diagnostic/recovery 接线已具当前 checkout 的定向测试和真实本地数据复验。K5-5 仍需 88 话计划完整内容审批与翻译质量验收；retry-0007 因截断不能恢复，任何新 Provider 请求需要独立授权。

## 2026-12-02 综合 checkpoint 诊断重试链校验

- `审计发现` checkpoint 诊断器此前只比较目标 intent/checkpoint/failure 内重复的 request SHA 与 supersedes 字段，并核对 response SHA；如果这三份记录被一致改写，缺少对完整 retry 祖先链的独立验证。
- `修正` `scripts/diagnose_synthesis_checkpoint.py` 现在调用只读 `KnowledgeExtractionLedger.next_synthesis_attempt()` 校验从 base request 到当前 retry 的链，再验证目标 intent 指向预期父请求。诊断输出新增 `retry_lineage_status=validated`、`checkpoint_integrity_scope`，以及 `request_sha256_status=cross_file_consistent_payload_not_recomputed` 和 `request_sha256_recomputed=false`。账本不持久化完整 request payload，因此不声称重算或复现原请求哈希。
- `真实 checkpoint 复验` retry-0007 完整 retry 链校验通过；response SHA 仍匹配，`finish_reason=length`、`rejected_incomplete`、未执行 mapping review、不可发布。历史 contract/prompt 元数据仍为 null；诊断期间 Provider 调用 0、源 run 未修改。
- `验证` `.venv\\Scripts\\python.exe -m unittest tests.test_diagnose_synthesis_checkpoint tests.test_knowledge_extraction_execution tests.test_recover_legacy_synthesis_checkpoint -v`：31 项通过，其中诊断器 4 项覆盖截断响应、响应 SHA 不匹配、合法 retry 祖先链及一致伪造父 ID 被拒绝；诊断前后 state JSON 字节相同。受影响文件 `py_compile` 通过。真实 retry-0007 只读 CLI 诊断通过；没有 Provider 请求。

## 2026-12-02 K5-4 正式知识发布与运行时映射修复

- `运行时缺口` 首次对正式 `Knowledge/` 做只读加载时，RAG 将 glossary provenance 判为 source version mismatch。根因是 workflow 仅从 `CHAPTER_MAP` 传入三字段映射；新 contract 还校验 normalized/raw source IDs 与 edition/raw hashes。另有 map 键契约：publisher provenance 使用 SourceArchive 中的 AI 版文件名，bundle loader 则以 `RAWs_AI` 输入路径索引。
- `修复` `book_bundles.source_input_map_from_verified_ai_book_bundle()` 现要求 verified bundle 与当前 plan episodes 一起输入，逐话验证 filename、source input path、AI edition version 和 SHA，再构造含完整 normalized/raw lineage 的 map。Kakuyomu workflow 将同一 map 传给预/后 freshness、summary loader 和 `Config.SOURCE_INPUT_MAP`；pipeline 用它初始化 summary validation 与 RAG。缺话、重复路径、值不匹配或未覆盖完整 bundle 均失败关闭。
- `章节级映射续修` E2E 首次发现章节本地 summary loader 仍自行拼装三字段旧 map，导致 v2 provenance 的 normalized/raw lineage 校验失败。现从 `Config.SOURCE_INPUT_MAP` 取当前章节项，核对 edition version、AI input path/hash、normalized/raw version IDs、raw hash 和 SourceArchive 文件路径；只传该章节完整映射。SourceArchive 文件路径与 AI edition 路径语义不同，按 bundle lineage 校验，不要求二者字符串相等。映射缺失或字段不符时失败关闭，错误仅列字段名、不输出来源正文或实际值。
- `正式发布` v7 glossary evidence receipt 54/54 approved 后，标准 publisher 的 54 项 bundle 以 create-only 原子写入 `projects/祝福のネトラレラ/Knowledge/Glossary_reviewed.json`，SHA-256 `b438d9529ba910463a0a0081416efde517b256cbec34c8ef7a4490ecf739296d`。88 话 summary 的标准 publisher 输出以 create-only 原子写入 `Knowledge/STORY_SUMMARY_reviewed.json`，SHA-256 `babdabd071be9acbab838b214f7234fce9b4d2cfa9716815d2fd148b389ca329`。已存在的目标没有被覆盖；没有创建 `complete.json`。
- `实际运行时验证` 使用 bundle 所绑定的 catalog `source_catalog.raw-html-2026-11-17.json`、checkpoint `source_checkpoint.raw-html-refresh-2026-11-17.json`、bundle-set `4b051e6b...` 和当前 AI edition，`preview_translation_plan()` 返回 `ready_for_review`；verified bundle 与 source map 均覆盖 88 话。正式 summary loader 接受 26,283 字符全文；`RAGEngine(require_reviewed_glossary=True, require_full_book_coverage=True)` 接受 54 项术语。Provider 调用数为 0；源、checkpoint 和译文未修改。
- `验证` `.venv\\Scripts\\python.exe -m unittest tests.test_book_bundles tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_pool -q`：359 项通过；evidence/diagnostic/review/provenance/recovery/freshness 定向命令：189 项通过。正式两个 bundle 的 SHA-256 已回读核对，`git diff --check` 通过。测试均为本地/合成路径，未调用真实 Provider。
- `最终回归` 章节映射单测 `tests.test_pipeline_contracts.TestParagraphContracts.test_chapter_knowledge_loader_binds_current_map_and_bundle` 通过；目标 workflow E2E 通过；完整 `.venv\\Scripts\\python.exe tests\\run_tests.py` 为 7 项通过（259.193 秒，退出码 0）；完整 `.venv\\Scripts\\python.exe scripts\\run_unit_tests.py` 为 1,794 项通过、9 项 Windows 能力跳过（210.336 秒，退出码 0）。全部受影响 Python 文件 `py_compile` 与 `git diff --check` 通过。E2E 仅使用 loopback mock；全套测试没有调用真实 Provider。
- `状态边界与下一步` K5-4 的 create-only 发布及项目运行时加载已完成。两份知识仍源于 retry-0006 的 v1 请求，经逐项审阅后标记 `legacy_response_reviewed`；它们没有把旧 request hash 认作 v2 Provider 响应。retry-0007 的 `finish_reason=length` checkpoint 仍拒绝发布。K5-5 仍需 88 话计划的完整内容审批与翻译质量验收；实际渠道上游映射、费用及精确 tokenizer 兼容性仍未验证。

## 2026-12-02 K5 retry-0007 综合响应断点

- `续跑兼容` `KnowledgeExtractionLedger.adopt_legacy_system_prompt_identity_for_new_retry()` 只在显式 synthesis retry 下接受历史 v1 run：当前与旧 identity 除 `system_prompt_sha256` 外必须完全一致，且旧值必须等于 v1 prompt SHA。账本只在内存采用旧 run ID，以复用已绑定的 extraction checkpoints；不改写 `run.json`、旧 synthesis intent 或 response checkpoint。v2 synthesis request 的 prompt/contract 仍参与新 request SHA。
- `真实请求` Windows 统一 CLI 对 `k5-jyqf-gemini36-20261130-05` 复验 88 话、8,866 段、18 个抽取批次；旧 extraction checkpoints 复用。2026-12-02 02:01:49（Asia/Shanghai）创建 `synthesis-R001B0001-retry-0007`，supersedes `retry-0006`，request SHA-256 `dde812d613007f1a6993cec3709d6a4e4bb85050a4ee962788bd4b8553d8052e`。JYQF HTTP 200；响应 SHA-256 `6b2c46e1b876540e27cd908bd3967e2480893ae8b75ecaf3eba73652d467d2ec`，87,785 UTF-8 bytes，`finish_reason=length`，reported prompt tokens=36,614。response 已落盘为 checkpoint，failure status=`response_checkpointed`；没有草稿、v2 provenance 或 `complete.json`。原 retry-0006 request hash 仍绑定 v1 prompt。
- `代理边界` 启动该统一 CLI 的 PowerShell 调用没有显式设置 `http_proxy` / `https_proxy` 到 `http://127.0.0.1:7897`；虽然 CLI 收到 HTTP 200，网络 egress 是否经过 Clash 未验证。这不符合仓库终端网络规则。该新综合请求授权已经消费；后续 Provider 请求需要新授权，并须在同一次终端调用配置代理。实际渠道账单与上游型号仍未知。
- `checkpoint 处置` `length` 终止的响应被当前 validator 拒绝，不可通过 checkpoint-only revalidation 标为通过、截取后混入完整结果，或由 retry-0006 的 v1 recovery receipt 复用。retry-0006 的旧映射审核和 v6/v7 隔离恢复继续按原哈希有效，但不覆盖 retry-0007。
- `真实 checkpoint 只读诊断` `.venv\\Scripts\\python.exe scripts\\diagnose_synthesis_checkpoint.py --candidate-dir projects\\祝福のネトラレラ\\Knowledge\\Candidates\\k5-jyqf-gemini36-20261130-05 --request-id synthesis-R001B0001-retry-0007`：完整 retry lineage 与 run/request/response 跨文件绑定已核验；request payload 未持久化，request SHA 未重算。`finish_reason=length`、`response_disposition=rejected_incomplete`、`mapping_review=not_performed`、`release_eligible=false`、`provider_calls_during_diagnosis=0`、`source_run_modified=false`。该历史 intent 没有显式记录 `contract_version` / `prompt_version`，诊断如实返回 null；没有借当前代码版本补写旧请求元数据。
- `本轮验证` 抽取账本、scope contract、provenance、review receipt、release gate、recovery 与只读诊断定向集 184 项通过；`.venv\\Scripts\\python.exe scripts\\run_unit_tests.py`：1,786 项运行、9 项 Windows 能力跳过、0 失败；`.venv\\Scripts\\python.exe tests\\run_tests.py`：本机 loopback mock E2E 7 项通过（253.801 秒，退出码 0）。受影响 Python 文件 `py_compile`、文档本地链接检查与 `git diff --check` 通过。所有本地测试均未调用真实 Provider。
- `输出预算策略` 已实现共享的 `candidate-cap-v1`：综合批次候选数上限为 `max(1, min(32, max_output_tokens // 512))`；对未知综合结果显式重试时再减半，最低 1 项。该策略已接入运行时请求、intent/checkpoint 元数据、provenance 和只读 `/knowledge-plan` 报告；策略版本与每批候选上限进入 request payload 并参与 SHA-256。单抽取批次不会综合，计划报告的相关字段为 null。
- `验证边界` 512 token/候选是保守估算，不是输出长度保证；候选长短与生成内容仍会变化，`finish_reason=length` 继续失败关闭。retry-0007 的旧 request SHA 不包含此策略且 intent 未记录批次元数据，因此真实 checkpoint 诊断只能报告 `not_recorded_in_intent`，不能倒推或按新策略复验。无新 Provider 调用；任何新调用仍需单独授权，并在同一 PowerShell 进程正确注入代理。
- `回归与修正` 首次整仓回归发现单批次 provenance 写入无意义的 null 策略字段，触发 summary 的精确 token-budget 字段校验；现改为单批次省略该字段，并让 summary validator 对策略版本/范围作显式验证。最终 `.venv\\Scripts\\python.exe scripts\\run_unit_tests.py` 为 1,790 项运行、9 项跳过、0 失败；`.venv\\Scripts\\python.exe tests\\run_tests.py` 为 7 项 loopback mock E2E 通过（241.814 秒）。定向 batching/planner/extraction/ledger/diagnostic 与 summary review 回归 143 项通过；本地测试未调用真实 Provider。
- `历史 checkpoint 选择` retry-0007 创建后，legacy recovery 原先自动选取最新 retry，导致 retry-0006 不能再单独诊断。CLI 现要求显式 `--request-id`，并先验证完整 retry lineage，再绑定指定请求及其父请求。真实 retry-0006 只读诊断复验原 request/response SHA，发现 113 个缺 candidate mapping、20 个 related-candidate 范围问题和 1 个遗漏 glossary 词；`provider_calls_made=0`、`source_run_modified=false`。retry-0007 仍由 synthesis checkpoint 诊断器判为 `length` / `rejected_incomplete`，不进入映射审阅或发布。
- `恢复命令` retry-0006 的诊断、回执应用均须带 `--request-id synthesis-R001B0001-retry-0006`。恢复器不会因新增 retry 自动切换目标；不在已验证 retry lineage 内、父请求不匹配或完整性校验失败时拒绝处理。

## 2026-12-02 v7 glossary evidence 决定与全书隔离复核

- `证据判定` 唯一曾 escalated 的 glossary 项有三条精确来源：`C0062P00050` 给出原文用例，`C0062P00052` 明确释为俄语“命运”，`C0062P00053` 说明偶然际遇和不确定前途。v7 候选保留原文读音并采用中文义项“命运”，没有沿用缺少项目规范依据的中文音译；该候选表述由所绑定原文支持，故作出 item-level `approved` 决定。
- `新回执` 不改写原 `review-template-v7.json` 或 53/1 回执；新增 `review-receipt-codexai-v7-evidence-review-v1.json`，SHA-256 `570bcf33ecbb8d4ae273ce76702422d5db0703aa7af8a85ae3d9c3f7e89b5365`。schema-v2 publisher 校验其与 glossary SHA `90cde934dd0c4c7cd1aa84358364d0f5bf88410e1777f4398856958dd87e30c0`、provenance SHA `2ed57c9abb34d0ea236e03f9198c920b003cd9d8d717136118bda05bffb96411` 及 contract SHA `39fbbc1eac83bf7219d1aa330a4f1ec7917cc80b121642efd154bd39ad009c14` 一致；54 项均 approved。`CodexAI/GPT-6` reviewer 字段为自报标识，不认证身份。
- `glossary 隔离发布` 标准 `scripts/apply_knowledge_review.py` 使用当前 source manifest/catalog/checkpoint、verified bundle-set、AI/人读来源和 `--require-full-book-coverage` 成功生成 `Glossary_reviewed-v7-evidence-review-v1.json`：54 项，SHA-256 `b438d9529ba910463a0a0081416efde517b256cbec34c8ef7a4490ecf739296d`。
- `summary 隔离复验` 标准 `scripts/apply_story_summary_review.py` 用仍绑定相同 summary/provenance/contract 的已批准回执重新验证当前 AI source input，成功生成 `STORY_SUMMARY_reviewed-v7-evidence-revalidated.json`：88 话，SHA-256 `babdabd071be9acbab838b214f7234fce9b4d2cfa9716815d2fd148b389ca329`。
- `来源与边界` 独立 bundle-bound provenance audit 为 88 verified、0 stale/mismatch/invalid/unverified。glossary 与 summary 都只写在忽略的隔离候选目录；正式 `Knowledge/Glossary_reviewed.json`、`STORY_SUMMARY_reviewed.json` 和 `complete.json` 仍不存在。retry-0006 来源于旧 v1 请求，provenance 明确标注 `legacy_response_reviewed` 并保留 recovery receipt；这不等同于新 v2 综合响应。retry-0007 `finish_reason=length` 仍被拒绝，未参与映射或发布。
- `验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_evidence_scope tests.test_knowledge_evidence_diagnostics tests.test_knowledge_review tests.test_story_summary_review tests.test_knowledge_provenance_audit tests.test_knowledge_extraction_unit tests.test_knowledge_extraction_execution tests.test_recover_legacy_synthesis_checkpoint tests.test_diagnose_synthesis_checkpoint tests.test_downstream_freshness_snapshot -q`：189 项通过。两类标准 publisher 与 88 项只读来源审计通过；Provider 调用 0、源 run/checkpoint 未修改。
- `下一步` K5-3 的隔离候选审核已完成。K5-4 仍须由正式发布流程将已验证 bundle 写入正式 Knowledge create-only 目标并验证项目运行时加载；该动作尚未执行。K5-5 仍需 88 话计划内容审批与质量验收。

## 2026-12-02 v7 glossary 逐项复核与隔离发布

- `逐项比对` v7 glossary 与 v6 的 54 项中，53 项的候选值完全一致，且旧回执决定均为 `approved`；唯一变化项在 v6 中已是 `escalated`。v6 与 v7 的 provenance、recovery receipt、summary 和 summary receipt 均未变化。未把 v6 的 whole-candidate 回执直接用于 v7。
- `新回执` 保留原 `review-template-v7.json` 不变，新增 `review-receipt-codexai-v7-revalidated.json`，SHA-256 `4f482eb745f6186d59758fb2f7421033f986431521c5ebf15c14391412e44078`。该 schema-v2 回执绑定 glossary `90cde934dd0c4c7cd1aa84358364d0f5bf88410e1777f4398856958dd87e30c0`、provenance `2ed57c9abb34d0ea236e03f9198c920b003cd9d8d717136118bda05bffb96411`、contract `39fbbc1eac83bf7219d1aa330a4f1ec7917cc80b121642efd154bd39ad009c14`；决定为 53 approved、0 rejected、1 escalated。53 项沿用前一回执的逐项理由，因候选值和 provenance 均相同；唯一变化项保持 escalated，不把用户编辑当批准。`CodexAI/GPT-6` 为自报 reviewer 字段，不认证身份。
- `隔离 publisher` 标准 `scripts/apply_knowledge_review.py` 使用当前 source manifest/catalog/checkpoint、verified bundle-set、AI/人读来源和 `--require-full-book-coverage` 成功生成 `RecoveredDraft-v7/Glossary_reviewed-v7-revalidated.json`：53 项、54 条决定，SHA-256 `10a940b59ed0608e1b1872851e28a96b6dd46a881678cd2253d812f3f501d148`。输出只位于被忽略的隔离候选目录，没有写正式 `Knowledge/`。
- `来源与绑定复核` 独立 `scripts/validate_knowledge_provenance.py` audit 为 88 verified、0 stale/mismatch/invalid/unverified。回读确认 reviewed artifact 的 candidate/provenance/recovery receipt/contract 哈希均正确绑定；summary bundle 仍覆盖 88 话。正式 `Knowledge/Glossary_reviewed.json`、`STORY_SUMMARY_reviewed.json`、`complete.json` 均不存在。
- `验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_review tests.test_knowledge_provenance_audit -q`：35 项通过。直接调用官方 schema-v2 validator 确认新 receipt 为 53/1/0 且所有 54 项 provenance 合法。标准 glossary publisher 和 88 项只读来源 audit 均成功；Provider 调用数为 0，源 run 未修改。
- `下一步` 只处理唯一变化且仍 escalated 的候选；证据不足时继续升级。若新决定需要修改 candidate，另建隔离版本并生成新 hash-bound receipt，再重跑 glossary/summary publisher 与 88 话 provenance audit。正式目录仅 create-only，K5-4 和 88 话完整计划审核仍未完成。

## 2026-12-02 v7 glossary 审阅断点

- `候选差异` 当前隔离目录为 `projects/祝福のネトラレラ/Knowledge/Candidates/k5-jyqf-gemini36-20261130-05-recovery-0006-4ddb0c87-review-v3/RecoveredDraft-v7/`。与 v6 对照，只有 `スジバー` glossary 项发生变化；v7 Glossary SHA-256 `90cde934dd0c4c7cd1aa84358364d0f5bf88410e1777f4398856958dd87e30c0`。provenance SHA-256 `2ed57c9abb34d0ea236e03f9198c920b003cd9d8d717136118bda05bffb96411`、summary、recovery receipt 与 summary review receipt 均与 v6 相同。
- `旧回执边界` v6 glossary review receipt 绑定 v6 candidate bytes，不能批准 v7。v7 的 summary receipt 仍绑定未变化的 summary/provenance/contract，因此无需因 glossary 字节变化而重建该 summary 回执；summary publisher 可按标准流程复核。
- `新模板` 运行 `.venv\\Scripts\\python.exe scripts\\apply_knowledge_review.py --knowledge-root projects\\祝福のネトラレラ\\Knowledge\\Candidates\\k5-jyqf-gemini36-20261130-05-recovery-0006-4ddb0c87-review-v3\\RecoveredDraft-v7 --create-template review-template-v7.json`，退出码 0。模板含 54 个 glossary 决定且全为 `pending`，绑定 glossary SHA `90cde934dd0c4c7cd1aa84358364d0f5bf88410e1777f4398856958dd87e30c0`、provenance SHA `2ed57c9abb34d0ea236e03f9198c920b003cd9d8d717136118bda05bffb96411`、contract SHA `39fbbc1eac83bf7219d1aa330a4f1ec7917cc80b121642efd154bd39ad009c14`；模板 SHA-256 `c9de0b94abb85362d1004e478495cbea8044a7cb4cdf9e6dea3610f372ae7fa3`。
- `summary 续验` 运行 `scripts/apply_story_summary_review.py`，使用未变的 `summary-review-codexai-v6.json`、当前 AI edition manifest/source input root 与 v7 knowledge root，在隔离目录 create-only 生成 `STORY_SUMMARY_reviewed.json`：source_count=88，SHA-256 `babdabd071be9acbab838b214f7234fce9b4d2cfa9716815d2fd148b389ca329`。这只复用仍绑定当前 summary/provenance/contract 的回执，不批准 glossary。
- `来源复验` 运行 `scripts/validate_knowledge_provenance.py`，对 v7 provenance 和当前 source manifest/catalog/checkpoint/verified bundle set 执行只读审计：88 verified、0 stale/mismatch/invalid/unverified。
- `saved profile route 预检` 通过 `load_saved_provider_configuration_environment()` 在内存中激活非秘密 profile 路由后检查：`pool-Gemini-3.6-Flash-JYQF-pg-Gemini-Free`、`gemini-3.6-flash`、`openai-compatible-chat`、`jyqf.me`；profile 声明 `model_origin_class=overseas`，所以当前 `source_text` / `book_knowledge` 本地数据门禁通过。这不是独立上游映射证明。Tokenizer compatibility=`approximate`，不代表精确兼容。此前直接调用抽取脚本时读到 `.env` 的 JoJo 默认路由，该检查绕过 profile wrapper，不作为正式路由证据。
- `外网阻塞与授权` 用户对一个新独立综合请求及重复处理/费用风险的明确授权尚未消费。配置代理端口有 TCP listener，但不证明目标 TLS 可达；`curl.exe --proxy http://127.0.0.1:7897 https://jyqf.me/v1/models` 失败于 Schannel TLS 握手，没有 API key、书籍正文或 Provider 请求。没有创建新 intent，旧 retry-0006 request/checkpoint 未改。修复 JYQF/代理 TLS 连通性后，走统一 API profile 激活入口，再做当前能力/预算预检并以 v2 request identity 发新请求。profile 中的 `overseas` 由本地配置者声明，渠道至 Google 同名模型的实际映射仍未知。
- `回归` `.venv\\Scripts\\python.exe -m unittest tests.test_knowledge_review tests.test_story_summary_review -q`：52 项通过。正式 `Knowledge/` 没有 reviewed glossary/summary 或 `complete.json`；所有新 bundle 仍只在隔离 v7 目录。

## 2026-12-02 综合证据契约与正式门禁接入

- `映射审阅规则` 缺失/越界 evidence 必须逐条 `map`、`exclude` 或 `escalate`。可映射项需同时匹配输出字段/术语类别、旧请求实际输入候选、候选携带的精确 evidence ID，并经语义审阅确认支持结论；排除项写明理由；无法确认来源或语义时升级并阻止恢复。遗漏 glossary 项只能绑定精确输入候选及 evidence 恢复，或排除/升级。结构校验和唯一候选提示不代替语义审核。
- `新请求身份` synthesis v2 的 prompt/contract 版本进入 ledger `request_payload` 哈希；provider adapter 仍只接收已支持的模型、消息、格式和 token 参数。旧 retry-0006 request SHA `4ddb0c8773cb669106a8f3f9d57e034fbe783cbd5be8eccfa7c7259ba01eacf6` 绑定 `candidate-lineage-v1`，请求身份测试确认改用 v2 payload 时旧 checkpoint 被拒绝复用，且不会触发 Provider call。
- `正式链路` provenance validator、glossary review template/publisher、summary review template/publisher、运行时加载的 bundle-bound full-book glossary/summary 与 downstream provenance audit 均校验 synthesis contract。两类 review receipt 绑定 contract SHA-256；legacy recovery provenance 还要求在候选目录找到并验证绑定旧 run/request/response/result/candidate/source 的 recovery receipt。缺契约或回执、契约哈希不匹配、待审/升级或来源身份不匹配时失败关闭。
- `真实 checkpoint 只读审计` 对隔离 `RecoveredDraft-v6/KNOWLEDGE_PROVENANCE_draft.json` 以当前 source manifest、edition manifest、catalog、checkpoint、verified bundle set 和 AI/人读目录重新执行来源审计：88 verified、0 stale/mismatch/invalid/unverified。它核实 receipt 和来源新鲜度，不会把旧 v1 请求认定为 v2，也不构成正式发布。
- `集成修复` contract-aware provenance audit 的 knowledge root 必须传给知识审计器；回归曾发现它误传给 TM audit，现已修正并由 downstream freshness 模块覆盖。
- `验证` 定向契约/恢复/review/downstream regression：`.venv\\Scripts\\python.exe -m unittest tests.test_knowledge_evidence_scope tests.test_knowledge_evidence_diagnostics tests.test_knowledge_review tests.test_story_summary_review tests.test_knowledge_provenance_audit tests.test_knowledge_extraction_unit tests.test_knowledge_extraction_execution tests.test_recover_legacy_synthesis_checkpoint tests.test_downstream_freshness_snapshot -q`，180 项通过。`.venv\\Scripts\\python.exe scripts\\run_unit_tests.py`：1,782 项通过、9 项跳过。`.venv\\Scripts\\python.exe tests\\run_tests.py`：7 项 loopback mock E2E 通过；runner 捕获的 safety filter、段落对齐异常是被测失败路径。另单独复跑新 contract-bound Kakuyomu 用例，1 项通过。`py_compile` 与 `git diff --check` 通过；本轮没有 Provider 请求。
- `状态边界` 真实 K5 glossary 仍有 1 项 escalation；隔离 summary/glossary 不等于正式发布。K5-4 尚未完成，K5-5 仍需 88 话完整计划审批；tokenizer 与渠道实际映射仍未独立验证。

## 2026-12-01 retry-0006 v6 隔离候选审核与门禁续验

- `映射审阅方法` 只读复验真实 retry-0006 checkpoint：18 个抽取批次、319 个输入候选、113 个综合输出；报告 113 个缺 candidate mapping、20 个 evidence 超出所选相关候选范围、1 个遗漏 glossary 词。审阅时先按字段/术语类别和旧请求实际输入筛 eligible candidates，再逐项核对候选的精确 evidence 与语义；分别决定 `map`、`exclude` 或 `escalate`。结构 validator 可拒绝越界 ID、错类别、缺少决定和不一致 lineage，但不能证明语义支持；证据不足必须升级。诊断状态 `legacy_checkpoint_verified_for_review`，`provider_calls_made=0`、`source_run_modified=false`，tokenizer compatibility=`unknown`。
- `契约边界` retry-0006 request SHA-256 `4ddb0c8773cb669106a8f3f9d57e034fbe783cbd5be8eccfa7c7259ba01eacf6` 绑定 `candidate-lineage-v1`。v6 recovery receipt `565a23da437e5dd69f6cbf0ecdd5ef9fc726cbf5cf453dea5c503ee6cb7f1681` 保持原 request/response/candidate/source 身份，113 项为 74 map / 39 exclude / 0 pending/escalate，遗漏 glossary 词按精确候选恢复。生成的 provenance 使用 v2 contract/prompt lineage，状态为 `legacy_response_reviewed`；这只是审阅后的隔离派生稿，未把旧请求认定为 v2 Provider 调用。
- `隔离候选` 在本地忽略目录 `projects/祝福のネトラレラ/Knowledge/Candidates/k5-jyqf-gemini36-20261130-05-recovery-0006-4ddb0c87-review-v3/RecoveredDraft-v6/` 基于 v5 新建草稿与 hash-bound 模板。Glossary SHA-256 `427c983bf811d65a02b7dd1af33fde04cdd838ad54a9e726f25aba500e4a917d`；Summary SHA-256 `edbf69b8b4be8e3cd184cb3bffe2cebfa9d8a546a79e586b09bab68432e08d45`；provenance SHA-256 `2ed57c9abb34d0ea236e03f9198c920b003cd9d8d717136118bda05bffb96411`。v4/v5 保留。
- `正式候选审核` 新 glossary receipt SHA-256 `1bc9ef6a01caf5f553c68c1aa2a7043efab534db53f00687279d35cf9b861b52`：54 项中 53 approved、1 escalated。两项有来源及既有术语依据的修订获批准；`スジバー` 的词义可确定，但中文音译无项目规范依据，继续 escalation。`scripts/apply_knowledge_review.py` 在隔离目录生成 53 项 bundle，SHA-256 `8addc585398e04aea42bb33a746dd95272d09c559066e5a4885faeae2a72cd2f`。
- `概要审核` summary receipt SHA-256 `66fed3957124d7b2af7c9f468af3a3dc082616a84e73c37a31ff59cef49e3749` 绑定 v6 candidate/provenance/contract。概要删除无法由来源确认执行者的行为细节，并将 `worldbuilding-0004` 收窄为角色观察/推测；标准 `scripts/apply_story_summary_review.py` 成功在隔离目录创建覆盖 88 话的 `STORY_SUMMARY_reviewed.json`，SHA-256 `babdabd071be9acbab838b214f7234fce9b4d2cfa9716815d2fd148b389ca329`。
- `来源审核` `scripts/validate_knowledge_provenance.py` 使用当前 source manifest、edition manifest、catalog、完整 checkpoint、verified bundle set、AI/人读根目录验证 v6 provenance：88 verified、0 stale/mismatch/invalid/unverified。该结果验证来源身份与新鲜度，不认证内容语义。
- `发布边界` 上述 reviewer 字段为 `codexai/GPT-6` 自报身份，无密码学签名。产物均留在 `.gitignore` 排除的隔离目录；正式 `projects/祝福のネトラレラ/Knowledge/` 未写入 reviewed 文件或 `complete.json`。K5-4 仍未完成，因为 glossary 有 1 项 escalation；K5-5 的 88 话完整计划批准和真实试译仍未完成。没有 Provider 调用，新请求授权未使用且不由旧 retry-0006 授权延伸。
- `代码回归` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_evidence_scope tests.test_knowledge_evidence_diagnostics tests.test_recover_legacy_synthesis_checkpoint tests.test_story_summary_review tests.test_knowledge_review tests.test_knowledge_provenance_audit tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit -q`：165 项通过。恢复诊断与 provenance 命令均通过；两类标准 publisher 均只对隔离 v6 目录运行。

## 2026-12-01 retry-0006 v4 证据恢复与发布门禁续验

- `审阅规则` 对越界/缺失 evidence 映射逐条决定 `map`、`exclude` 或 `escalate`。映射必须同时满足字段/术语类别、当前综合输入候选、候选携带的精确 evidence ID，以及语义上支持结论；排除保存理由；语义或来源不明确时升级并停止恢复。遗漏 glossary 项仅可用精确输入候选及来源 evidence 恢复，或排除/升级。
- `隔离恢复` v4 recovery receipt SHA-256 `565a23da437e5dd69f6cbf0ecdd5ef9fc726cbf5cf453dea5c503ee6cb7f1681`，113 项中 74 map、39 exclude、0 pending/escalate，另恢复 1 个遗漏 glossary 项。新稿位于忽略路径 `projects/祝福のネトラレラ/Knowledge/Candidates/k5-jyqf-gemini36-20261130-05-recovery-0006-4ddb0c87-review-v3/RecoveredDraft-v4/`；原 `RecoveredDraft` 与 v3 recovery receipt 保留。原 run、intent、request/response checkpoint 与 failure 均未修改。
- `来源映射修正` 摘要 `R001B0001-summary-0003` 映射到候选 `B0004-summary-0002` 和来源 `C0020P00051`；`R001B0001-summary-0009` 映射到 `B0018-summary-0004` 和 `C0088P00169`。v4 provenance SHA-256 `349e20695934da4ca07822917be20ca5ca140c1b4a95a3393086ffa9fbb25ed1`；草稿 Glossary SHA-256 `8cf8bdaa3e45bca163bbdbeb04c24d0408658cdc1ea76d8e9739e88582129fa2`；Summary SHA-256 `119f0a1d5370488c2074c8350ef3bb256aa0cc6835493917c441ae52e88fe3a6`。
- `旧请求身份` provenance status=`legacy_response_reviewed`、contract version 2、current prompt version=`candidate-lineage-v2`。真实 retry-0006 request SHA-256 `4ddb0c8773cb669106a8f3f9d57e034fbe783cbd5be8eccfa7c7259ba01eacf6` 仍绑定 `candidate-lineage-v1`；v4 是对 legacy response 的隔离审核/恢复结果，未创建新的 Provider 请求，未将旧 checkpoint 改认成 v2 调用。Provider calls=0；Gemini 3.6 tokenizer compatibility=`unknown`。
- `正式审核` 新 glossary receipt SHA-256 `1f2fa9a37b8d0d105a11af251d0e33f4e8e7fd63bda9d661bed0e9c38ec3c5df`：54 项中 43 approved、11 escalated。标准 publisher 在隔离 v4 目录生成 43 项 `Glossary_reviewed.json`，SHA-256 `9556ff14210163b7b6ecc4326d100000f7d60325a662490ce382696ba7141648`。summary receipt SHA-256 `68c4f21ebdbbdd88a76a94a8416048e8e75f8ffdd8247c4b2c43d92b9ea9f6e9`，decision=`escalated`；仍待处理 `R001B0001-summary-0008`（行为者无法由来源确定）和 `R001B0001-worldbuilding-0004`（作者偏好被写成确定世界规则）。summary publisher 拒绝该回执且未生成 reviewed summary。
- `来源与发布边界` 使用 verified bundle set `collections/1eeeb07b599ea6f676e1bd5ec7b9d03a1af9134f47d7ea1c0a08299403d5437d/bundle-set.4b051e6b8f0ece9dee951b1c00f0a64db4f31582746bd94f88b5d9b82ba36f38.json` 运行 `scripts/validate_knowledge_provenance.py`：88 verified、0 stale/mismatch/invalid/unverified，退出码 0。正式 `projects/祝福のネトラレラ/Knowledge/` 没有 reviewed glossary、reviewed summary 或 `complete.json`；隔离输出不计为正式发布。reviewer 标签不具密码学身份认证。
- `验证命令` 定向回归 `.venv\\Scripts\\python.exe -m unittest tests.test_knowledge_evidence_scope tests.test_knowledge_evidence_diagnostics tests.test_recover_legacy_synthesis_checkpoint tests.test_story_summary_review tests.test_knowledge_review tests.test_knowledge_provenance_audit tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit -q`：165 项通过。bundle-bound provenance 命令使用 `--root projects\\祝福のネトラレラ\\SourceArchive`、`--manifest source_manifest.json`、`--catalog source_catalog.raw-html-2026-11-17.json`、`--checkpoint source_checkpoint.raw-html-refresh-2026-11-17.json`、上述 `--bundle-set`、`--human-root '..\\祝福のネトラレラ(祝福的寝取系女主)\\生肉'`、`--ai-root projects\\祝福のネトラレラ\\RAWs_AI`、`--edition-manifest source_editions_manifest.json` 和 v4 `--provenance`；验证通过。受影响文件 `py_compile` 与 `git diff --check` 通过。
- `下一阶段` 处理两项 summary escalation 与 11 项 glossary escalation；如修改任何候选或 provenance，创建新隔离版本并重做 hash-bound 正式审核。全部正式审核通过后，依次执行来源复验及 bundle-bound create-only 发布门禁。K5-5 仍依赖 88 话完整计划审批；v4 不能替代新 v2 Provider 响应，任何新 Provider 调用均不在本次执行范围内。

## 2026-12-01 K5 正式候选审核与发布门禁（v1 回执历史快照）

- `审核范围` 在真实隔离恢复草稿上逐条核对 glossary 候选、provenance 所列段落及其语义；summary 审核检查全部 claim 与所绑定的章节/段落。review receipts 分别绑定候选 SHA-256、provenance SHA-256 和 synthesis evidence contract SHA-256。审阅身份 `codexai/GPT-6` 是本地自报字段，不是签名或人类批准。
- `Glossary receipt` `review-receipt-codexai.json` 的 SHA-256 为 `22e13c62db1475337ec031fac8e0b55cbe63aa54cc0c6e096d16988c9bfb523b`；54 项中 43 项 `approved`、11 项 `escalated`。标准 `scripts/apply_knowledge_review.py` 成功创建隔离 `Glossary_reviewed.json`，仅含 43 个获批项，SHA-256 为 `448757b22b45ab535e87c28ffb116606e2cbb28d5997aed292a1aad55e2ba0ae`。
- `Summary receipt` `summary-review-codexai.json` 的 SHA-256 为 `a92bf75b7875c197753fce35b0e98e61f285a680689de8239ab7bf647008c1a7`，decision=`escalated`。`R001B0001-summary-0003` 的二年级再婚时间、`summary-0008` 的舔舐动作、`summary-0009` 的振动停止条件均缺少该 claim 自己映射的支持段落；`worldbuilding-0004` 把作者偏好写成确定的世界规则。summary publisher 退出码 1、拒绝此回执，且没有创建 `STORY_SUMMARY_reviewed.json`。
- `当前发布状态` 上述 glossary 输出和两份新回执只在 `.gitignore` 排除的 `.../RecoveredDraft`；正式 `Knowledge/` 根目录没有 reviewed glossary/summary。88 话 bundle-bound provenance audit 已验证 88/88、0 stale/mismatch/invalid/unverified；这只验证来源/身份新鲜度，不消除语义缺口。没有 `complete.json`，未改旧 request/response/checkpoint/source run，本轮 Provider 调用为 0。
- `继续步骤` 为四项 summary 问题补上精确来源证据，或收窄/删除无支持结论；对 11 个 glossary escalation 查证来源、改候选或保持升级。候选或 provenance 一旦改变，旧回执因 hash 绑定失效；应建立新的隔离候选版本并生成新回执。两类审核均通过后再运行只读 provenance/freshness audit 和正式 bundle-bound create-only publisher。retry-0006 的旧 request hash 仍绑定 v1 prompt，不能借新审核或当前 v2 代码改写为 v2 request。
- `验证` `scripts/apply_knowledge_review.py` 在隔离目录成功生成 43 项 glossary 输出；`scripts/apply_story_summary_review.py` 因 escalated 回执失败关闭且未创建输出；正式 Knowledge 路径检查为 reviewed glossary/summary 均不存在。原恢复/契约实现此前的定向 26 项、整仓单测 1,778 项（9 项 Windows 能力跳过）和 mock E2E 7 项结果见[上一阶段验证](#2026-12-01-retry-0006-逐项审阅与隔离恢复结果)。

## 2026-12-01 retry-0006 逐项审阅与隔离恢复结果

- `处理规则` 对越界或缺失映射逐项选择 `map`、`exclude` 或 `escalate`。只有候选类别/术语匹配、所选候选包含被采用的来源证据且语义有来源支持时才 `map`；不受支持的输出显式 `exclude` 并保留理由；证据不足或含糊必须 `escalate`。遗漏 glossary 词只能绑定精确输入候选和来源证据恢复，或排除/升级。唯一候选提示只是可选建议，不能替代审核决定。
- `AI 逐项审阅` 本机 v3 回执绑定 retry-0006 原 run、旧 request/response、候选结果和来源快照。113 项中 74 项映射、39 项排除、0 项 pending/escalate；另 1 个遗漏 glossary 词由精确候选恢复。审核标签为 `CodexAI` / `K5-retry-0006-evidence-review-v3`，身份未经过密码学认证。39 项排除采用保守范围，可能遗漏可单独成立的复合信息；标准 knowledge/summary 审核仍须再审。
- `隔离恢复` `scripts/recover_legacy_synthesis_checkpoint.py --request-id synthesis-R001B0001-retry-0006 --apply-review` 成功生成本地忽略目录 `projects/祝福のネトラレラ/Knowledge/Candidates/k5-jyqf-gemini36-20261130-05-recovery-0006-4ddb0c87-review-v3/RecoveredDraft`：54 项 Glossary 对象、summary 草稿、provenance、恢复回执、54 项均为 `pending` 的 knowledge review 模板和 `pending` summary review 模板。恢复回执与 legacy/v1 request lineage 校验通过。没有 `complete.json` 或 reviewed/published 知识；原 request SHA 仍绑定旧提示词，未升级为 v2 请求。
- `只读及来源复验` retry-0006 诊断仍报告 18 个抽取批次、319 个输入候选、113 个输出项；request SHA 为 `4ddb0c8773cb669106a8f3f9d57e034fbe783cbd5be8eccfa7c7259ba01eacf6`，response SHA 为 `8058b45d8fb7b7d4cdddc98cb9e602378f009ac768ce1556fb205a4bb9164feb`。结果仍标记 `not_compliant_with_v2_until_reviewed`；`provider_calls_made=0`、`source_run_modified=false`、tokenizer compatibility `unknown`。`scripts/validate_knowledge_provenance.py` 对绑定 bundle 的 88 个来源返回 `verified=88, stale=0, mismatch=0, invalid=0, unverified=0`。
- `恢复修正` 实际 checkpoint 揭示四个衔接边界：抽取 evidence ID 上限须共享 100 项契约；可选候选提示允许缺省但不能错误填写；旧 glossary ID 可由来源段落编号生成；Windows receipt 必须按原始字节复制以保住 SHA-256。正式审核模板要求 Glossary JSON object，因此恢复器只在写草稿时把 provenance 使用的键值对列表转换成对象。上述检查均失败关闭并保留 checkpoint，修正后真实恢复成功。
- `验证` 新增/受影响定向回归 26 项通过；`.venv\\Scripts\\python.exe scripts\\run_unit_tests.py`：1,778 项通过、9 项 Windows 能力跳过；`.venv\\Scripts\\python.exe tests\\run_tests.py`：本机 mock E2E 7 项通过（220.299 秒）；`py_compile`、`git diff --check` 通过。实际恢复与 provenance 审计均为本地操作，没有真实 Provider 调用。
- `当前门禁` 下一步是复核 `RecoveredDraft/review-template.json` 的 54 项 glossary 和 `summary-review.json`，再运行正式知识/summary 审核、只读 provenance audit 与 bundle-bound 发布流程。88 话翻译仍需完整人工计划审批；任何新 Provider 请求仍需新的明确授权。真实账单、上游映射和精确 Gemini 3.6 tokenizer 仍未知。

## 2026-12-01 综合证据条目级校验增量（恢复前快照）

- `已实现` 工作树基于 `b0978ff9f0ba2c9052e2e619c063b357352b1bee`。`knowledge_evidence_scope.py` 的 v2 提示词要求每个综合项声明同批次 `candidate_ids`；实际请求记录绑定提示词版本、请求/响应摘要和逐条父候选 lineage。provenance 校验、summary/knowledge 审核及发布前来源复验均调用综合契约校验；旧请求必须明确标记 v1，不能靠当前提示词哈希升级为 v2。
- `回执与门禁` 旧响应的本地恢复回执绑定 run、request/response、源结果、候选和来源快照摘要。只有逐条决定、证据范围、局部索引、审阅者字段和 UTC 时间戳均通过校验，且最终 lineage 与回执一致，才能生成隔离草稿；正式知识及 summary 审核仍是后续发布门禁。畸形或越界回执失败关闭。恢复草稿先写入审阅目录同卷的临时 sibling，完成回执、候选稿和两种审核模板写入后原子改名；已有目标拒绝覆盖。常规异常会清理本次临时目录；进程被强制终止时可能留下 `.recovered-draft-stage-*` 临时目录，不会占用正式 `RecoveredDraft` 路径，也不会修改源 run。
- `真实 checkpoint 只读诊断` `scripts/recover_legacy_synthesis_checkpoint.py --request-id synthesis-R001B0001-retry-0006 --diagnose` 重新验证 `k5-jyqf-gemini36-20261130-05` 的 retry-0006。请求 SHA-256 为 `4ddb0c8773cb669106a8f3f9d57e034fbe783cbd5be8eccfa7c7259ba01eacf6`，响应 SHA-256 为 `8058b45d8fb7b7d4cdddc98cb9e602378f009ac768ce1556fb205a4bb9164feb`；诊断发现 113 条输出、113 个缺候选映射问题、20 个相关候选范围问题及 1 个缺失 glossary 词。报告 `legacy_contract_status=not_compliant_with_v2_until_reviewed`、`tokenizer_compatibility=unknown`、`provider_calls_made=0`、`source_run_modified=false`。Tokenizer artifact 用于复建本地预算，不宣称等同 Gemini 3.6 tokenizer。
- `恢复审阅断点` 已在被 `.gitignore` 排除的目录 `projects/祝福のネトラレラ/Knowledge/Candidates/k5-jyqf-gemini36-20261130-05-recovery-0006-4ddb0c87` 建立 `recovery-review.json`、本地敏感 `review-context.json` 和无正文诊断。回执目前为 `pending`：113 项及 1 个缺失词都需显式决定；其中 62 项有唯一候选证据提示、51 项没有唯一提示，提示不等同审核决定。原 run、intent、checkpoint、failure 四个文件的 SHA-256 复验未变；没有创建 recovered draft、知识草稿或完成标记。
- `继续恢复` 审阅者应在隔离目录内编辑 `recovery-review.json`，按条目选择 `map`、`exclude` 或 `escalate`；缺失术语选择 `restore_candidate`、`exclude` 或 `escalate`，并填写 reviewer、review ID 和 UTC 时间。任何升级项、pending 项或无法通过绑定验证的回执都会阻止草稿生成。之后运行以下本地命令；它只验证回执并在新目录生成草稿与标准审核模板，不调用 Provider：

  ```powershell
  .venv\Scripts\python.exe scripts\recover_legacy_synthesis_checkpoint.py --candidate-dir projects\祝福のネトラレラ\Knowledge\Candidates\k5-jyqf-gemini36-20261130-05 --tokenizer-json "$env:LOCALAPPDATA\TranslatorAI\model-artifacts\tokenizers\google\gemma-4-E4B-it\4ecc2ba63bcac23ba4a767fc87025b1450f84c9c\tokenizer.json" --request-id synthesis-R001B0001-retry-0006 --apply-review --receipt projects\祝福のネトラレラ\Knowledge\Candidates\k5-jyqf-gemini36-20261130-05-recovery-0006-4ddb0c87\recovery-review.json
  ```
- `验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_evidence_scope tests.test_knowledge_evidence_diagnostics tests.test_story_summary_review tests.test_knowledge_review tests.test_recover_legacy_synthesis_checkpoint -q`：71 项通过，包含合法分类局部索引、畸形/越界回执拒绝及临时目录原子发布、已有目标不覆盖测试。`py_compile` 与 `git diff --check` 通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,772 项通过，9 项 Windows 能力跳过（165.916 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过（208.419 秒，runner 退出码 0）；其中打印的 safety filter 和 paragraph alignment 失败来自预期负向 fixture。checkpoint 诊断命令成功；所有测试请求均使用本地 mock，没有真实 Provider 调用。
- `真实回执拒绝验证` 对 retry-0006 当前 pending 回执运行 `--apply-review`，以 `Legacy synthesis recovery receipt is not approved` 拒绝，退出码 2；随后确认隔离 `RecoveredDraft` 仍不存在。该验证没有 Provider 调用或源 run 写入。
- `未完成与风险` 审阅回执仍待逐项填写，故恢复草稿尚未产生；其后仍需完成正式知识/summary 审核和发布门禁。结构验证不能证明映射的语义正确或 reviewer 身份真实性，也不能确认 JYQF 的上游模型映射、账单或 Gemini 3.6 tokenizer 精确性。本节所列全量单元测试与 mock E2E 已在当前工作树运行；它们验证代码路径，不替代对真实 checkpoint 的语义审核。

## 2026-12-01 仓库自检与当前差异复验

- `检查对象` 分支 `codex/translation-workflow-audit-20261117`，基线 HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；当前检查工作树有 76 个已跟踪修改文件和 32 个未跟踪文件，属于翻译工作流开发/评测增量。受保护的本机 freshness JSON 未读取，且由 `.git/info/exclude` 精确排除；未修改共享 `.gitignore`。
- `部署现状` 代码提供本地 Python CLI 和 GitHub Actions 的 Ubuntu/Windows Python 3.14 测试矩阵。仓库未发现 Dockerfile、Procfile、Render 配置或线上服务部署清单；真实 Provider 路由、账户、费用、输出质量和部署 artifact 仍未验证。
- `人工静态复核` 涵盖 API profile v15、凭据和 route 环境、四种文本协议、HTTP 同意、公开模型目录/能力登记、知识预算与 checkpoint/provenance、翻译审核/发布门禁、评测输入输出和 CLI 子进程边界。审查保持离线，没有调用真实 Provider 或官方目录网络同步。
- `验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,756 项运行、9 项 Windows 能力跳过、0 失败（167.838 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：本机 loopback mock E2E 7 项通过（207.237 秒，退出码 0）；日志中的安全过滤和段落映射异常为负向 fixture。未调用真实 Provider。
- `文档一致性修正` README 收敛为项目摘要和文档导航；`project-status.md` 记录当前 K5/retry 状态与最新验证数；架构说明更新到 profile v15，并补录无凭据官方目录同步模块。更早日期的验证条目保留为历史快照。
- `自动安全扫描限制` Codex Security diff scan 的 4 项 preflight 已通过，但工作台仍为 0/40 审阅回执且没有最终报告；候选列表接口返回 artifact unavailable。人工复核和测试不能替代完整扫描，因此本记录不声明自动安全扫描通过。扫描快照排除了受保护 JSON；该文件未读取，亦未调用网络或 Provider。后续需在扫描器可生成对应候选/回执后重跑并审阅最终报告。
- `未解决` K5 综合候选仍因 evidence scope 校验失败而未完成；retry-0006 授权已消费。正式知识审核/发布、88 话完整人工计划审批、真实试译与质量验收仍未完成。实际服务端费用和上游模型映射未知；Linux Secret Service 交互会话未实测。held-out 评测的一次性状态文件是本地流程门禁，不是抗篡改的权限边界。

## 2026-12-01 Windows API 目录与 TUI 续验

- `当前边界` API profile schema 为 v15；生成、Decision 和 Embedding route 经无凭据读取器抽取非秘密字段。官方目录同步固定覆盖源码声明的八家第一方来源，不代表互联网上所有厂商或全部公开信息。自动登记只接受身份已验证、详情解析成功且 route 类型相符的模型；不确定项保留为跳过。
- `只读预览` `.venv\Scripts\python.exe scripts\configure_api_pool.py --sync-public-model-catalog --dry-run` 将目录临时写入系统临时目录，并清理后退出；仅检查匹配结果，不改 profile、持久目录缓存或登记库。已核对其路由读取调用链，不读取 Credential Manager 或调用配置的 Provider endpoint。
- `定向回归` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_api_pool_probe tests.test_api_pool_reasoning_intents tests.test_api_protocols tests.test_translator_cli tests.test_model_capability_store tests.test_model_capability_ui tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_gemini_decision_observation tests.test_embedding_provider_unit tests.test_gemini_embedding_batch tests.test_tm_decision_trial tests.test_tm_embedding_trial tests.test_tm_decision_evaluation -q`：655 项运行、1 项跳过、0 失败。包含“当前 API 池同步并登记”的 yes 确认、固定 argv 与无 shell 单测。Google SDK 成功路径及预期 429/503 错误路径均使用本机 loopback；未调用真实 Provider。
- `Windows 键盘 TUI` 在真实 Windows 键盘终端交互运行 `.venv\Scripts\python.exe tests\run_windows_api_catalog_sync_tui_smoke.py`：成功进入官方模型目录同步菜单并选中默认 dry-run；harness 核对固定 argv、`shell=False` 和单次调用后通过。该 smoke 使用 fake process runner，没有联网、改写 profile 或登记资料。
- `边界与后续` 本节的 TUI smoke 使用 fake runner，没有联网或改写登记资料；官方源可达性、目录 dry-run 与正式登记的最新证据见[本页后续记录](#2026-12-01-xai-官方文档迁移与全目录正式刷新)。真实 Provider 协议、模型质量、Ubuntu TTY/D-Bus 与 K5 语义验收仍待完成。K5 综合请求恢复状态以本节下方最新综合记录为准。

## 2026-12-01 xAI 官方文档迁移与全目录正式刷新

- `源地址修复` 旧索引 `https://docs.x.ai/developers/models.md` 不再可用；普通页面请求 `https://docs.x.ai/developers/models` 返回 301 到 `docs.grok.com`。canonical index 改为 `https://docs.grok.com/developers/models`，详情使用其 `.md` 路径。host allowlist 明确列出旧域名和 canonical 文档域名，只允许两者之间跳转；其它 host 仍拒绝。
- `实时 parser 复验` 经仓库固定 `fetch_public_markdown` helper 抓取并解析 canonical index 与 `grok-4.7.md`：索引 7 个文本模型；`grok-4.7` identity verified、context 500,000、1 个 alias。没有把整页正文复制进仓库或日志。
- `回归` `.venv\\Scripts\\python.exe -m unittest tests.test_official_model_catalog -q`：37 项通过；新增断言覆盖旧 host -> canonical host、其它 host 拒绝、canonical index URL 和模型详情路径。
- `完整 dry-run` 同一 PowerShell 调用设置 Clash `http_proxy`/`https_proxy`，执行 `.venv\\Scripts\\python.exe scripts\\configure_api_pool.py --sync-public-model-catalog --all-model-details --dry-run`，退出码 0。8 个固定第一方索引和全部枚举详情通过；264 模型、277 文档，详情 262 parsed、2 unrecognized；route 预览可登记 4、跳过 0。dry-run 临时缓存已清理，没有改持久缓存或 binding。
- `正式同步` 使用相同代理设置执行 `.venv\\Scripts\\python.exe scripts\\configure_api_pool.py --sync-public-model-catalog --all-model-details`，退出码 0；登记 4、拒绝 0、跳过 0、失败 0。缓存 `refreshed_at=2026-11-30T19:18:36+00:00`；安全 loader 读回 264 模型、277 文档及 4 条 binding。API profile、凭据与 Provider route 均未修改；未读取 Key 或调用模型 endpoint。
- `Gemini Decision 1` binding 字段为 `official_provider=google`、`official_model_id=request_model_id=gemini-decision-1`，详情/索引/价格来源 hash 已保存。官方字段为最大输入 262,144、最大输出 0，说明该模型返回 Noul/Choice/Score 概率型结构，不是文本生成。`gemini_decision.py` 通过 `client.decisions.create` 调用；生产只消费 Noul 概率/置信度，Choice/Score 只用于受控实验。该契约由 SDK mock/loopback 覆盖，真实 API 路由、校准和质量仍未验证。
- `SDK` 当前 Windows venv 安装 `google-genai=3.6.1`；官方 PyPI 和 SDK 发布页核验的最新版本为 3.6.1（2026-11-18 发布）。`requirements.txt` 下限从 3.2 提高至 3.6.1，范围保持 `<4`；CI 当前使用 Python 3.14；未创建 lockfile。
- `完整回归` `.venv\\Scripts\\python.exe -m unittest tests.test_official_model_catalog -q`：37 项通过；相关跨模块定向回归：204 项通过。`.venv\\Scripts\\python.exe -m pip check`、相关文件 `py_compile` 和 `git diff --check` 均通过。`.venv\\Scripts\\python.exe scripts\\run_unit_tests.py`：1,741 项运行、9 项 Windows 能力跳过、其余通过（202.823 秒）；`.venv\\Scripts\\python.exe tests\\run_tests.py`：本机 loopback mock E2E 7 项通过（265.154 秒，退出码 0）。E2E 中打印的内容过滤和段落映射异常属于负向 fixture；runner 汇总成功。未调用真实 Provider。
- `剩余限制` 固定 catalog 当前只覆盖源码声明的 8 家第一方来源和各站点可枚举资料，不是全网所有厂商或字段的穷尽。2 个详情保持 unrecognized，不猜测登记。官方目录不能验证 JYQF/JOJO 等中转真实上游身份、可用额度、账单、协议兼容或 Gemini Decision 1 的真实质量。

## 2026-12-01 K5 批次恢复与综合超时断点

- `综合 retry 时限` 新增独立 `KNOWLEDGE_SYNTHESIS_RETRY_API_TIMEOUT`，默认 600 秒，仅用于明确创建的综合 retry；常规知识抽取仍用 120 秒。timeout 纳入 retry 请求摘要和 intent/checkpoint/failure，checkpoint 重验不重发请求。K5 回归 `.venv\\Scripts\\python.exe -m unittest tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit tests.test_knowledge_extraction_plan tests.test_knowledge_ai_review tests.test_knowledge_review tests.test_story_summary_review tests.test_pipeline_contracts -q`：342 项通过。
- `用户选择` 跳过 JYQF 对 `-01..04` 的旧 run 对账；旧目录与资料保持原样。该选择不改写 `-05` 的新请求账本状态。
- `实现修正` `scripts/auto_extract_knowledge.py` 对“术语未出现在该候选所列引文中”的 glossary 记录，不再让整个批次失效：原候选、精确 batch/evidence 定位和 `term_absent_from_cited_evidence` 拒绝码写入 `batch_excluded_candidates`；只有被拒术语不进入可综合 glossary。范围外/重复/缺失证据、无效 schema 和其它结构错误仍失败关闭。`story_summary_review.py` 在 provenance 结构校验和发布前来源复验时验证被拒候选身份、批次归属、段落位置及其 `src` 确实未出现在引用段落里。
- `测试与回归` K5 定向命令 `.venv\\Scripts\\python.exe -m unittest tests.test_knowledge_extraction_unit tests.test_knowledge_extraction_execution tests.test_knowledge_ai_review tests.test_story_summary_review tests.test_translator_cli -q`：261 项通过、1 项跳过；综合 timeout 增量后的扩大定向回归 342 项通过。超时改动后 `.venv\\Scripts\\python.exe scripts\\run_unit_tests.py`：1,742 项运行、9 项 Windows 能力跳过、其余通过（198.191 秒）；`.venv\\Scripts\\python.exe tests\\run_tests.py`：本机 loopback mock E2E 7 项通过（262.835 秒，退出码 0）。Windows TTY 命令 `.venv\\Scripts\\python.exe tests\\run_windows_knowledge_generation_tui_smoke.py` 完成：合成 run ID `windows-knowledge-generation-dc84e77a58b54c70bcab6eb9fdfbdde2`，精确 1 次 `127.0.0.1` loopback `/v1/chat/completions` 请求返回 HTTP 200；候选草稿、provenance、完成标记、来源哈希不变及未发布 reviewed 知识均通过 smoke 断言。该测试未访问真实 Provider。
- `TTY fixture 修正与失败边界` 合成 chapter map 现从 edition manifest 读取 AI edition artifact 路径，并分别绑定 AI edition、normalized source、raw parent ID/hash。此前 run ID `windows-knowledge-generation-6fe2cb40ab104dc9aa0514ca9539e2ea` 与 `windows-knowledge-generation-cd61f3e2dea34e13af3d27d3840dd124` 在 chapter-map lineage 校验失败；第一个的临时候选目录不存在，异常位置在来源 map 校验，尚未进入 Provider 请求调用。其进程内 mock 计数没有持久化；回归 runner 现在在失败摘要中只输出请求数、不输出请求体。之后 smoke 成功证明修正后的 TTY 路径只发 1 次 loopback 请求。下一次运行脚本时进程启动会自动创建新的 UUID run ID；使用该 runner 仍只会连到本机合成 loopback，不会调用 JYQF。
- `-05 本地续跑` 使用 Windows unified CLI `/knowledge-generate`、原 run ID/bundle/route/capability/tokenizer 身份、approximate opt-in、最多 100 次调用、空费率（费用未知）和无本地 cap。只读预检最终通过：88 话、8,866 段、18 批、至少 19 次请求；`source_manifest.json` 与 `source_editions_manifest.json` 分别传入对应字段。B1–B18 均从本地 checkpoint 复用，没有新建 batch intent。新 Provider 尝试在同一 PowerShell 启动命令显式设置 `http_proxy`/`https_proxy=http://127.0.0.1:7897`，清除 `all_proxy`；这是客户端代理配置证据，不是第三方上游模型映射或账单证明。
- `综合请求结果` 原请求 `synthesis-R001B0001`、`retry-0001`、`retry-0002` 分别在 00:34:50、01:35:36、03:00:57 记录 `APITimeoutError`/`sent_unknown`；到达状态及费用未知。基于用户明确授权创建的 `retry-0003` supersedes `retry-0002`，请求超时为 600 秒；2026-12-01 04:23:04 收到 JYQF HTTP 200 并先写入响应 checkpoint，随后因 `_validate_full_book_synthesis_result` 检查失败而停止：输出 glossary 来源术语集合与输入术语集合不相等。Checkpoint 元数据为 response id `msg_01W2cMvyjfrNWYF0GRYeICN5`、SHA-256 `7de777a1f9337620806c53de5b23fbdd4887e727bf1e402cadd512f616cd9cfb`、finish reason `stop`、prompt tokens 36,317、响应大小 69,181 bytes；未读取或记录响应正文/术语。failure 为 `response_checkpointed`/`ValueError`，failure 文件未含 HTTP 状态。
- `授权后 retry-0004` 首次启动因 SOCKS `all_proxy` 对应的 httpx transport 缺少可选依赖而在 SDK client 初始化阶段失败；账本没有该次 intent/failure/checkpoint，Provider 未收到该次内容。清除 `all_proxy`、保留同命令 HTTP/HTTPS 本机 Clash 代理后，OpenAI SDK 本地 client 初始化通过（无请求）；统一 CLI 预算预检通过后，用户新授权被用于创建 `synthesis-R001B0001-retry-0004`，supersedes `retry-0003`。JYQF 于 2026-12-01 返回 HTTP 200，response id `msg_01d1FGm0IIa5T3gFRy0444Lz`，响应 SHA-256 `03a2913f7cc934684d3ee5597bb6eb1c64a30b18f397d97a1665b8dbac00c868`，finish reason `stop`，reported prompt tokens 36,414，响应 34,400 bytes。响应解析到 85 个唯一 glossary 来源词，无重复或非字符串项；已知输入集合为 86 个唯一来源词。`_validate_full_book_synthesis_result` 仍以来源词集合不相等失败，状态为 `response_checkpointed`/`ValueError`；未记录术语值，未生成综合草稿或 `complete.json`。该次授权已消费；retry-0005 需新的单独授权。
- `本地只读诊断` run identity 指定的 AI bundle 已在 `projects/祝福のネトラレラ/RAWs_AI/collections/1eeeb07b599ea6f676e1bd5ec7b9d03a1af9134f47d7ea1c0a08299403d5437d/a18583594b3596270b8655c7c5e6534daab686d3a47defa1fb6f0e1ea7740f27/book-ai.json` 找到；实际 SHA-256 与记录的 `173666f05cb172cca71d751c161db91e33496409fac78e626356fc8623069bb0` 一致。结合完整 batch checkpoint 本地重建后，综合输入含 86 个唯一 glossary `src`，已保存响应含 76 个唯一 `src`：无重复、非字符串或多余来源，缺少 10 个；其中 9 个缺项只有一个候选译名，1 个有两个竞争译名。只记录计数，未输出术语值，也未修改源、账本或 checkpoint。
- `恢复规则与下一步` 原综合请求及 retry-0001..0006 的 intent/failure 均保留，retry-0003..0006 的响应 checkpoint 也保留；没有 `Glossary_draft.json`、`STORY_SUMMARY_draft.md`、`KNOWLEDGE_PROVENANCE_draft.json` 或 `complete.json`。综合提示词要求完整保留输入唯一 `src` 集合、每项恰好一次且只用已有候选译名；账本/TUI 仅允许显式创建关联 retry，已验证成功 checkpoint 不可 supersede。retry-0006 授权已消费；下一次 Provider 请求须另行明确授权。K5-2 仍阻塞于综合输出证据范围，K5-3 逐证据审核、升级项处理、K5-4 bundle-bound reviewed 知识发布以及实际翻译的完整人类计划审批仍未完成。费率、最终账单和真实上游映射仍未知。
- `Windows TTY smoke` `.venv\\Scripts\\python.exe tests\\run_windows_knowledge_generation_tui_smoke.py` 通过，合成 run ID `windows-knowledge-generation-77207c9533dc427fa0bd61629d35b8a7`；隔离 profile 发出恰好 1 次 `127.0.0.1` loopback `/v1/chat/completions` HTTP 200 请求。脚本验证候选、provenance、`complete.json`、来源哈希未变化及未发布 reviewed 知识。未访问真实 Provider，测试临时目录按 runner 在成功后删除。
- `2026-12-01 本地 checkpoint 续验` 新增无凭据的 profile 路由读取器供 checkpoint-only 子进程使用；只加载非秘密路由/模型职责，不加载 Secret Store、凭据 profile 懒加载路径或外发数据。账本沿已记录 retry lineage 找到最新 checkpoint；已本地校验的 checkpoint 会复用，不重复处理，并保留历史 failure。retry-0004、retry-0005 与 retry-0006 的 checkpoint-only 复验均失败关闭。retry-0005 的只读内存诊断只输出计数：1 个 glossary 项含 1 个候选输入外 evidence ID；该 ID 不在源书段落索引中，同一来源词有多个候选证据，且没有唯一精确文本匹配。retry-0006 的 checkpoint-only 路径在内存中恢复一项唯一候选后，因 evidence ID 超出候选输入而失败。没有 `.revalidation.json`、知识草稿、provenance 或 `complete.json`。
- `用户授权后的 retry-0005` 用户最新“明确授权”用于创建独立关联请求 `synthesis-R001B0001-retry-0005`，supersedes retry-0004。Windows unified CLI 预检绑定 88 话、8,866 段、18 个抽取批次、登记路由 `pool-Gemini-3.6-Flash-JYQF-pg-Gemini-Free`、模型 ID `gemini-3.6-flash` 和 tokenizer SHA `91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc`；最少 19、最多 100 次总请求，本地费用上限不设，因无费率而不估算费用。HTTP 请求经 Clash HTTP/HTTPS 代理配置发送到 `jyqf.me`，于 2026-12-01 08:20:19 返回 HTTP 200。响应 checkpoint SHA-256 `20f7d467d7c991829109a97e672d5f6b93418a4dae7f83ca99ddd2f2bfd82b31`、finish reason `stop`、reported prompt tokens 36,414；严格校验产生 `response_checkpointed`/`ValueError`。未读取或记录响应正文，未生成草稿；实际账单及 JYQF 上游映射未知。该次授权已消费；retry-0006 或任何新 Provider 请求需要新授权。
- `用户批注授权后的 retry-0006` 用户“明确授权”用于创建独立关联请求 `synthesis-R001B0001-retry-0006`，supersedes retry-0005。Windows CLI 只读预检沿用 `-05` 身份：88 话、8,866 段、18 个抽取批次、模型 `gemini-3.6-flash`、登记 route `pool-Gemini-3.6-Flash-JYQF-pg-Gemini-Free`、近似 tokenizer SHA `91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc`；预算为至少 19、最多 100 次请求，费率未知、本地费用上限不设。HTTP 请求经 Clash HTTP/HTTPS 代理发送至 `jyqf.me`；2026-12-01 09:00（Asia/Shanghai）返回 HTTP 200，response id `msg_01t1j5Fq2PmApvhlXAydWwFu`，响应 SHA-256 `8058b45d8fb7b7d4cdddc98cb9e602378f009ac768ce1556fb205a4bb9164feb`，finish reason `stop`，reported prompt tokens 36,414。严格校验因 glossary 来源词集合不一致失败。随后执行本地 `checkpoint yes`，复用 18 个抽取 checkpoint，并在内存中恢复一个具有唯一候选译名的缺失来源词；校验继续至 evidence scope 时失败，因 cited evidence 不属于该轮候选输入。没有读取或记录响应正文，未生成 `.revalidation.json`、草稿、provenance 或 `complete.json`；checkpoint 与 failure 均保留。该次授权已消费，retry-0007 或任何新的 Provider 请求需要新授权。
- `本地完整性验证` 最终定向 `.venv\\Scripts\\python.exe -m unittest tests.test_api_pool_runtime tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit tests.test_story_summary_review tests.test_translator_cli -q`：276 项运行、1 项 Windows 能力跳过、其余通过。`.venv\\Scripts\\python.exe scripts\\run_unit_tests.py`：1,752 项运行、9 项 Windows 能力跳过、其余通过（198.988 秒）。`.venv\\Scripts\\python.exe tests\\run_tests.py`：本机 loopback mock E2E 7 项通过（276.635 秒，退出码 0）。Windows TTY smoke 使用隔离合成 profile 和本机 loopback，恰好 1 次合成请求，知识草稿、provenance 与来源哈希断言通过；未调用真实 Provider。受影响 Python 文件 `py_compile` 与 `git diff --check` 通过。

## 2026-11-30 K5 独立运行续接与证据契约

本节是 2026-11-30 续跑前的状态快照；B12 证据缺陷已由 2026-12-01 的可审计排除记录处理，当前断点见本页顶部。

- `继续顺序` 用户明确选择跳过旧 `-01..04` 的 JYQF 服务端对账。四个旧目录与其未知状态均保留；新的独立 `-05` 作为当前执行源，不把旧日志截图改作 checkpoint，也不让旧运行阻止本次续跑。
- `运行身份与代理` Windows unified CLI `run_translator.py --line-mode` 以 `http_proxy=http://127.0.0.1:7897`、`https_proxy=http://127.0.0.1:7897` 启动；`all_proxy` 留空，避免当前 `httpx2` 缺少 `socksio` 的 SOCKS 初始化错误。第一次本地续接误填了不存在的 `Workflow\Sources` 路径，预算预检退出 1，确认未启动 Provider 调用；随后使用 `-05/run.json` 保存的真实来源根、bundle、AI/human 根和 run ID 重进，预检通过：88 话、8,866 段、18 批、Gemini 3.6 Flash、approximate tokenizer SHA `91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc`。费率未知、无本地费用 cap。
- `批次结果` `-05` 现有 B1–B12 intent 与响应 checkpoint。CLI 重开后 B1–B11 均在本地验证通过，未重新发送这些已有 checkpoint；B12 于 2026-11-30 23:37:40 收到 HTTP 200，finish reason `stop`，响应先写 checkpoint。JSON 结构有效，但第 4 个 glossary 条目的 `src` 不在其引用的两段 batch 原文中；NFC/NFKC 规范化比较也未匹配。failure 为 `ValueError`/`response_checkpointed`。该数据质量错误不应通过删改响应、放宽术语来源核验或自动丢弃候选来消除；当前未生成最终 drafts、synthesis 或 `complete.json`。
- `契约修正` `knowledge_contracts.py` 新增共享 `MAX_KNOWLEDGE_EVIDENCE_PER_ITEM=100`，供全书抽取、AI 知识审核及 summary provenance 共用。输入 citation 列表仍限 50 项；canonical ID 范围仅允许同章、最多 100 段、每一段在当前 batch 唯一存在，展开后的单条证据总数也不得超过 100。该上限承接 B11 已保存的 55 段同章范围；范围外、跨章、缺段、重复、跨批与无原文术语仍拒绝。
- `定向验证` `.venv\\Scripts\\python.exe -m unittest tests.test_knowledge_extraction_unit tests.test_knowledge_extraction_execution tests.test_knowledge_ai_review tests.test_story_summary_review -q`：107 项通过。`py_compile` 覆盖共享契约、抽取/审核/provenance 模块和对应测试；`git diff --check` 通过。
- `集成验证` `.venv\\Scripts\\python.exe scripts\\run_unit_tests.py`：1,734 项运行、9 项 Windows 能力跳过、其余通过，181.670 秒。`.venv\\Scripts\\python.exe tests\\run_tests.py`：7 项本机 loopback mock E2E 通过，238.450 秒，退出码 0。E2E 只使用本地 mock，不证明 JYQF 或上游模型能力。
- `下一步` `-05` 的 B12 checkpoint 是可复验但业务校验失败的原始响应，保留不变。需要设计带独立 request ID、单独 intent/checkpoint/provenance 的显式纠错请求，或建立经审阅的拒绝/排除记录；不能静默修改已 checkpoint 的 Provider 响应。旧 `-01..04` 对账按用户选择跳过。只有所有 18 批有效且综合/完整标记写入后才可进入 K5-3；当前 K5-3 尚未开始。

## 2026-11-30 K5 超时与响应校验续接

- `基线` checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作区已有混合未提交改动；没有覆盖、暂存、提交、重置或清理。
- `预算预检` 使用 bundle 实际绑定的 catalog/checkpoint 和 PowerShell 参数数组重新运行后得到 `ready_for_extraction`：88 话、8,866 段、284,171 字符、18 批、approximate 估算 1,484,692 输入 tokens、最大批次 85,118 tokens、最多 100 次、最低 19 次 Provider 调用；无费率、估价未知、本地 cap 不设。报告为 `provider_calls_made=0`、`files_written=0`。省略正确 catalog/checkpoint 会被 bundle 校验拒绝，没有网络请求或候选写入。
- `时限改动` 在 `pipeline.py` 新增独立 `KNOWLEDGE_EXTRACTION_API_TIMEOUT` 默认 120 秒，支持进程环境变量和项目 JSON；`get_openai_client` 增加正数校验的 `api_timeout` override。只对有预算的全书知识抽取应用该值；一般 Provider 调用维持 `API_TIMEOUT` 10 秒默认。`scripts/auto_extract_knowledge.py` 将有效时限纳入 run identity，并保留 `max_retries=0`。`.env.example` 增加变量示例。
- `真实执行` 新唯一 run `k5-jyqf-gemini36-20261130-04` 的 `run.json` 绑定 `request_timeout_seconds=120`。首批 intent 于 2026-11-30 20:30:28（Asia/Shanghai）创建；CLI 在 20:30:54 收到 JYQF `/v1/chat/completions` HTTP 200。该命令未显式注入仓库要求的 Clash 代理变量，实际请求是否经过 `127.0.0.1:7897` 未验证。响应随后在 `auto_extract_knowledge.py:validate_response` 的 `json.loads` 分支失败；未进入知识 claim/evidence 校验。由于旧实现仅在响应通过全部校验后写 checkpoint，`-04` 目录没有 response checkpoint、候选或完成标记。HTTP 200 不能证明 Google 上游模型映射；费用未知。
- `恢复性改动` `knowledge_extraction_execution.py` 现先校验响应大小并原子写入带 SHA-256、finish reason、prompt token 元数据的 checkpoint，再运行内容校验。若响应对象提供符合长度与字符集限制的 `id`，新 checkpoint 会一并保存；缺失或异常 ID 会忽略，旧 checkpoint 无该字段仍兼容。解析/业务校验失败仍阻断候选，但重开运行只重验本地 checkpoint，不会再次发送相同请求。
- `验证` 时限/共享客户端/知识抽取聚焦集合 `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_knowledge_extraction_unit tests.test_knowledge_extraction_execution -q`：244 项通过。增加 checkpoint-before-validation 后重跑 `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit -q`：57 项通过。随后 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,727 项运行、9 项 Windows 能力跳过，其余通过（210.357 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：本机 loopback mock E2E 7 项通过（249.950 秒，退出码 0）。相关 Python `py_compile` 与 `git diff --check` 通过。E2E 输出中的 safety-filter、段落计数失败为预期负向 fixture。
- `JYQF 日志更新` 用户补充截图显示 18:12:28（70,063/3,932 tokens，25.0 秒）与 20:06:44（70,063/4,167 tokens，16.0 秒）两条记录，分别与 `-02`、`-03` 的 intent 时间及首批输入规模强相关；无唯一 request ID，不能据此恢复响应或把本地 `sent_unknown` 改为成功。20:31:30 行是 2,052/5,122 tokens，虽时间接近 `-04`，输入规模不足以绑定，暂记未归属。各行显示费用 0，仅为截图字段，不证明总账单。详细截图证据见[项目现状](project-status.md#2026-11-30-k5-当前执行状态与本地费用策略)。
- `当前断点` 用户已授权 JYQF 传输本次小说原文且默认无本地预算上限，但 `-01` 至 `-04` 的请求/响应和账单不完整；`-04` 响应未保存在本地，且该次命令未显式注入 Clash 代理变量，实际网络路径未验证。配置所有者需核对 20:30:54 调用的 finish reason/响应格式状态及能否取回响应；不需要在聊天中粘贴响应正文或书籍内容。确认是否为内容过滤、服务 JSON-mode 兼容问题或其他原因后，再确定恢复方式。后续网络命令需在同一次调用中显式配置仓库代理。K5 仍未生成 reviewed 全书知识；实际翻译仍需计划人工审批。
- `本续接增量验证` 增加 Provider response ID 白名单保存、异常 ID 忽略和无该字段的旧 checkpoint 兼容回归；failure 摘要按证据区分 `sent_unknown`、`response_received_uncheckpointed` 与 `response_checkpointed`。`.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit -q`：58 项通过。response ID 只用于服务端对账，不能单独恢复响应或证明调用映射。

## 2026-11-30 翻译计划审批范围修正

- `基线` checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。保留混合未提交工作；没有覆盖、暂存或提交既存修改。
- `已实现` review schema v2 增加 `review_scope`。自动结构审阅使用 `machine_structural`，只把映射项设为 `pass`，AI 版和人读版语义决定仍为 `pending`；人工完整审阅模板使用 `full_content_review`。审批 CLI 只接受通过当前计划、人读索引和完整三类 `pass` 校验的完整审阅。
- `已实现` AI 版审批回执升为 schema v3，显式绑定 `review_scope=full_content_review` 和 review SHA。AI 版计划不再接受旧 schema v1/v2 回执；非 AI 版 schema v1 行为保留。回执与 reviewer 标签仍是未签名本地 JSON，不能认证身份；该 schema 区分审阅范围，不取代身份认证。
- `已验证` 既有试点 schema v2 回执只读复核结果为拒绝执行，报 `AI edition plans require a full content review approval receipt.`；原回执 SHA-256 `57e2eb4d9da0c43827b070c8f49dba4341813fabfe88c237c8f1b2d6af769a25` 与修正前记录一致，未改写。新建机器审阅件 `projects/祝福のネトラレラ/Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-19.machine-structural-v2-2026-11-30.json` SHA-256 `ece2f8723119784215e53a6920e879c7c9f1474acc788233ef008cf2c25e286e`，绑定计划 SHA `63b286ca...`，88 项映射通过、语义决定待审；新建完整审阅模板 `projects/祝福のネトラレラ/Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-19.full-content-review-v2-2026-11-30.json` SHA-256 `048f15f9f5e248a94f1d41f5234912e7c90b786bfaa5be7dd66a1c608cc52814`，264 项决定全部 `pending`。两份输出均不含章节正文，采用 create-only 写入。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translation_plan_approval -v`：23 项通过；`tests.test_kakuyomu_workflow tests.test_kakuyomu_translation_plan tests.test_pipeline_contracts`：218 项通过；`.venv\Scripts\python.exe tests\run_tests.py`：本机 loopback mock E2E 7 项通过（242.185 秒）。`.venv\Scripts\python.exe tests\run_windows_translation_plan_tui_smoke.py` 在 Windows TTY 中完成合成计划保存、pending 模板创建、完整审阅回执生成与 schema v3 验证。修改文件 `py_compile` 通过。mock 中的 content-filter 和段落映射错误日志来自预期负向用例。
- `待做` 本轮未运行完整整仓单测；当前实际审批仍未完成。审核者需检查新建完整审阅模板中的计划映射与两版语义/阅读呈现，并由获授权者使用 `scripts/approve_translation_plan.py` 创建新的 schema v3 回执。机器审阅不能代填 AI/人读语义决定。
- `边界` 本次没有启动真实 Provider、重试 K5 `-01`/`-02`、改写旧计划/审批、更新 reviewed 知识或生成译文。JYQF 用量截图与两个缺失响应的对账状态见[当前 handoff](2026-11-15-translation-workflow.md#2026-11-30-翻译计划审批范围修正)。

## 2026-11-30 API 配置与 Gemini Windows 交互验证

- `基线` checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作树已有混合未提交修改；本轮只补记验证，不暂存、提交、重置或清理。
- `API 定向回归` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_diagnostics tests.test_api_pool_runtime tests.test_api_pool_reasoning_intents tests.test_api_protocols tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_model_reasoning_runtime tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_embedding_provider_unit tests.test_gemini_embedding_batch tests.test_translator_cli tests.test_windows_api_pool_tui_smoke -q`：611 项运行，1 项 Windows 能力跳过，其余通过（58.150 秒）。
- `Windows TTY 实走` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe-google`：通过。交互流程使用隔离合成 profile/内存凭据与本机 mock，完成 Google 模型列表读取、模型选择、profile 保存、固定合成请求、响应 token/request ID 展示及当前 API 池选择；没有读取真实 API profile/Credential Manager、真实 Key 或访问外部 Provider。
- `整仓单测` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,723 项运行、9 项 Windows 能力跳过，其余通过（177.020 秒）。
- `本地 mock E2E` `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过（228.237 秒，退出码 0）。HTTP 请求仅连接本机 loopback mock server；runner 显示的 content-filter 和段落映射失败日志来自预期负向 fixture。
- `验证边界` 这些回归验证本地 API 池、协议适配、能力登记和 UI 契约，不证明 JYQF 的真实上游映射、可用性、账单或翻译质量。K5 综合请求的当前恢复边界见[当前交接](2026-11-15-translation-workflow.md#2026-12-01-最新断点-k5-综合响应已保存但校验失败)。

## 2026-11-30 K5 来源谱系修复与首次真实请求

- `授权状态` 用户已明确授权本次将书籍原文发送至 JYQF，并指定系统默认不设本地费用上限。实际费率、配额和账单仍未知；无本地 cap 不代表零费。
- `实现修复` 明确区分 AI-edition `source_version_id`、manifest `normalized_source_version_id` 与 raw-parent `raw_source_version_id`。候选生成保留三者；审核、发布和只读 provenance audit 以 `source_input_file` 找到 bundle 章节，再分别校验 AI input hash、规范化归档路径、raw parent ID/hash。raw hash 不再与 normalized artifact hash 比较。旧合成 fixture 缺少新增字段时保持受限兼容。
- `聚焦验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_provenance_audit tests.test_book_bundles.BookBundleTests.test_verified_bundle_knowledge_generation_review_and_publication tests.test_knowledge_extraction_unit tests.test_story_summary_review tests.test_knowledge_ai_review -q`：103 项通过。
- `整仓验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,720 项运行、9 项 Windows 能力跳过，其余通过（164.168 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过（212.700 秒，退出码 0）；输出中的内容过滤与段落计数堆栈来自负向 fixture。
- `只读预检` Windows 统一 CLI `/knowledge-generate` 对当前 verified bundle 返回 `ready_for_extraction`：88 话、8,866 段、18 批、至少 19/最多 100 次请求。近似 tokenizer SHA-256=`91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc`；本次上限为 300,000 输入字符、8,192 safety tokens、256 message overhead、100 次调用。费率留空、费用未知、无本地 cap。
- `网络与 Provider 尝试` 通过仓库指定 HTTP 代理请求 `https://jyqf.me/v1/models` 得到 HTTP 401，证明该次 TLS/HTTP 连通，但不证明模型端点认证或可用。随后 CLI 启动 18 批执行；首批 intent `extract-B0001` 在 2026-11-30 16:48:04（Asia/Shanghai）为 `sent_unknown`。候选目录 `projects/祝福のネトラレラ/Knowledge/Candidates/k5-jyqf-gemini36-20261130-01/` 只含 `run.json`、intent 与锁文件，没有响应 checkpoint、完成标记或候选草稿；本轮重查到这三项的最后写入时间均为 2026-11-30 08:48:04 UTC。原文可能已发送，费用和 Provider 接收状态未知。
- `恢复边界` ledger 按设计拒绝未知 intent 的自动重发。本次不重跑、不删除或改写 intent；需要配置所有者核对 JYQF 在该时间附近的请求/用量记录，再以可验证回执决定恢复路径。实际费率、配额、收费及 Gemini 3.6 中转身份仍未知。逐证据审核、升级项人工处理和 bundle-bound 发布尚未开始；实际翻译仍受正式人工计划审批约束。详见[handoff](2026-11-15-translation-workflow.md#2026-11-30-用户授权后-k5-执行断点)。
- `安全失败诊断` 本次发现原 ledger 只有 `sent_unknown` intent，没有安全 Provider 错误摘要。后续执行异常会 create-only 写 `extract-*.failure.json`：只含 run/request ID、阶段、model ID、请求 SHA、异常类型、可识别 HTTP 状态及时间；不记录异常消息、请求/响应正文、headers 或密钥。没有 Provider 响应证据时状态为 `sent_unknown`；收到响应但未能保存 checkpoint 时为 `response_received_uncheckpointed`；checkpoint 已保存但后续校验失败时为 `response_checkpointed`。所有状态仍阻止自动重发。当前 16:48 运行早于该改动，未补造 failure 文件，原因仍需查 JYQF 请求/用量记录。
- `失败诊断验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_execution -v`：6 项通过；抽取、bundle、provenance、review、plan 与 CLI 组合回归 276 项通过、1 项 Windows 能力跳过；整仓单测 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,721 项运行、9 项 Windows 能力跳过，其余通过（168.445 秒）。相关文件 `py_compile` 与 `git diff --check` 通过。
- `后续对账更新` 用户提供的 JYQF 通用日志截图显示 `gemini-3.6-flash` 非流式请求在 2026-11-30 16:49:16 完成，输入/输出 70,063/6,597 tokens，34.0 秒，该行费用为 0。时间、模型与 token 量和 `-01` 首批 intent 相符；截图没有唯一 Provider request ID 或响应正文，本地仍无 checkpoint，因此不能恢复批次结果或严格绑定 intent。该行费用 0 不代表渠道承诺免费。
- `后续恢复尝试` `-02` 的前三次启动曾因命令额外设置 SOCKS `all_proxy`、而本机 `httpx2` 缺少可选 `socksio`，在 SDK `_init_proxy_transport` 阶段抛出 `ImportError`；这些尝试没有候选目录/intent，未发出 POST。移除额外 SOCKS 变量并仅设置 HTTP/HTTPS 代理后，SDK 本地初始化通过。统一 CLI 于 18:11:25 为 `-02` 写入首批 intent，18:11:36 抛出 `APITimeoutError`；安全 failure 摘要存在，无 checkpoint、complete 或草稿，请求是否送达未知。
- `当前恢复边界` 保留 `-01` 和 `-02` 两份 intent/failure 现场；二者都没有响应 checkpoint。不得自动重试或复用 run。需要 JYQF 请求/用量记录核对两次调用，才能恢复批次或决定后续路线。K5 候选生成未完成；逐证据审核、升级处理和 bundle-bound 发布尚未开始。
- `诊断输出` 新增脱敏异常诊断，只显示白名单异常类型与源码文件/函数/行号，不输出异常消息、局部变量、请求/响应正文、headers 或 Key。
- `本次定向复验` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit -q`：56 项通过；`.venv\Scripts\python.exe -m py_compile scripts\auto_extract_knowledge.py tests\test_knowledge_extraction_unit.py` 与 `git diff --check` 均通过。本轮未重跑整仓或 mock E2E。

## 2026-11-30 当前工作树整仓复验

- `基线` checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作树已有混合未提交修改；本次未暂存、提交、重置或清理。
- `整仓单测` 后续 lineage 修复后的最新结果为 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,720 项运行、9 项 Windows 能力跳过，其余通过（164.168 秒）；此前 1,717 项是修复前的快照。
- `本地 mock E2E` 最新 `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过（212.700 秒，退出码 0）。输出中的 content-filter 和段落映射异常来自 runner 的负向 mock fixture；HTTP 请求仅指向本机 `127.0.0.1` mock server。
- `SDK/tokenizer 复核` 当前 venv `google-genai=3.6.1`；已安装 loader 仅映射 `gemini-3.5-flash -> gemma4 -> google/gemma-4-E4B-it`，没有 3.6 精确映射。本地固定 artifact 存在，32,156,428 bytes，SHA-256 `91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc`。这确认近似文件身份未漂移，不证明跨型号 tokenizer 等价。
- `边界` 本条是首次真实 Provider 尝试前的整仓复验快照；其 JYQF TLS 失败状态已被本文件顶部的后续请求记录取代。单测与 E2E 不验证真实模型路由、账单、翻译质量或部署。正式翻译仍需人类计划审批；渠道费率/额度和实际账单未知。当前断点见[工作流交接](2026-11-15-translation-workflow.md#2026-11-30-用户授权后-k5-执行断点)。

## 2026-11-30 官方模型目录重定向重试修复

- `问题` 全目录详情抓取遇到被策略拦截的跨域重定向时，会把该模型详情标为 unavailable。对短暂中间响应而言，这会造成不稳定结果；不能通过放宽主机 allowlist 或请求跳转目标来规避。
- `实现` `official_model_catalog.py` 对详情页被拦截的重定向，在原始 URL 上最多尝试 3 次，使用现有有界退避；达到上限后仍记录 `blocked_redirect`。HTTP 404/410 仍立即记录 unavailable。重试不读取或请求 Location 目标，不改变索引、详情身份校验或登记规则。
- `测试` `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog -q`：37 项通过，覆盖重试次数、只请求原 URL、重试后详情解析成功及 404 失败状态。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,717 项运行、9 项 Windows 能力跳过，其余通过（162.801 秒）。随后 `.venv\Scripts\python.exe tests\run_tests.py`：mock E2E 7 项通过（209.843 秒，退出码 0）；输出中的内容过滤和段落对齐堆栈来自预期负向 fixture。
- `公开目录复验` 经 Clash 代理先运行全目录 dry-run，再执行正式同步。最终安全回读 `refreshed_at=2026-11-30T04:02:51+00:00`，265 个模型、278 份文档、详情 262 parsed/1 unavailable/2 unrecognized；正式登记 4 条 route，拒绝/跳过/失败均为 0。binding `saved_at=2026-11-30T04:06:29+00:00`，4 条来源 hash 均存在于快照。
- `保留的不确定项` `mistral/codestral-2405` 因 404 unavailable；`google/lyria-3-pro-preview` 与 `zhipu/glm-5.4` 因详情身份/代码未确认保持 unrecognized，不猜测 API ID。没有 Provider 请求或读取 API 凭据；目录同步不证明第三方 route 的实际转发身份或费用。

## 2026-11-30 Gemini 3.6 精确 tokenizer 来源复查

- `检查范围` 固定版本 Google Gen AI Python SDK `v3.6.1` 本地 loader、Google DeepMind Gemini 3.6 Flash model card、Google Gemini token guide 与 REST tokens reference；此外读取了仓库现有方案和本机已安装 SDK loader。网络查询只请求公开资料，没有传入项目文本。
- `已核实` SDK loader 明确把 `gemini-3.5-flash` 映射到 Gemma 4 tokenizer `google/gemma-4-E4B-it`，没有 `gemini-3.6-flash` 映射。model card 虽称 Gemini 3.6 基于 3.5，但未声明 tokenizer 等价，也未提供 3.6 tokenizer 下载文件；所以 SDK 3.5 映射只能支撑项目已登记的 approximate 路径。
- `远端替代` Google `POST /v1beta/models/{model}:countTokens` 按指定模型在 Google 服务端运行 tokenizer 并返回 input token count。它不会提供本地 artifact/hash；当前 JYQF 知识 route 是 OpenAI-compatible-chat，不能推断该中转 endpoint 支持 Google countTokens。改由 Google 计数会改变文本接收方，需要独立授权、数据类别/用途和预算。
- `结论` 本次核查的官方来源范围内未找到 Gemini 3.6 精确本地 tokenizer artifact；这不证明其他未检查位置不存在文件。继续保留 Gemma 4 artifact 为 approximate、strict K5 gate 关闭。来源及可执行验收步骤见[精确 tokenizer artifact 获取与验收方案](model-provider-configuration-plan.md#2026-11-30-k5-精确-tokenizer-artifact-获取与验收方案)。
- `生命周期` Google Cloud 页面另外通知新建及不活跃项目于 2026-11-19 起被阻止使用 Gemini 3.6，活跃项目计划于 2027-01-28 停止。该直接 Google Cloud 政策对 JYQF 中转的上游适用性未验证；真实试译前由 route 所有者确认，项目不自动迁移模型。来源与日期详见[模型配置方案](model-provider-configuration-plan.md#2026-11-30-k5-精确-tokenizer-artifact-获取与验收方案)。

## 2026-11-30 Gemini Embedding 2 token preflight 复核

- `当前实现` 同步 Gemini Embedding 2 对最终带 query/document 前缀的 `Content` 调用 SDK `models.count_tokens`，成功后才发送 embedding；aggregate 超过 8,192 tokens 时递归检查各项，单项超限、计数失败/无效或 SDK 缺少计数方法均失败关闭。异步候选批处理在写 `sent_unknown` intent 和提交远端 job 前复用同一校验器。
- `RAG 失败边界` query embedding 异常会被 `RAGEngine` 记录异常类型并提升为“本章未处理”错误，不会伪装成无 TM 命中继续翻译。当前 RAG 不会自动拆分超长章节，超限章节保持停止状态。
- `异步授权顺序` 新任务先校验 `source_text`、模型来源和 paid tier，再要求 TTY 精确输入 `SEND`；确认发生在解析保存凭据、创建 SDK client、远端 `countTokens` 与创建 job 之前。取消路径的测试确认不会解析凭据或创建远端 job；已有状态的恢复不重复提交。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit tests.test_gemini_embedding_batch tests.test_rag_engine_unit -q`：94 项通过。合成 SDK loopback 观察到同步 `:countTokens` → `:batchEmbedContents`、异步 `:countTokens` → `:asyncBatchEmbedContent`；RAG 查询 embedding 失败测试确认章节处理错误会向上传播。
- `限制` 计数使用远端 Google `countTokens`，把待计数输入交给配置的 Google 接收端，并增加请求延迟/可能费用；它不是本地 tokenizer artifact。真实 Developer API 兼容性、账户费用/配额和实际章节超限频率未验证，测试未发送项目内容或访问 Provider。Gemini Embedding 2 每项 8,192-token 上限见[官方指南](https://ai.google.dev/gemini-api/docs/embeddings)；此门禁与 Gemini 3.6 Flash 知识抽取的本地 approximate tokenizer 是两条独立路径。

## 2026-11-30 阶段验证与活动知识 route 复核

- `活动 route 只读复核` 使用 `api_pool_diagnostics` 安全 helper 检查本机配置；profile 结构有效且无 grant mismatch。`KNOWLEDGE_MODEL` 回读为 `gemini-3.6-flash` / `openai-compatible-chat`，tokenizer compatibility=`approximate`、SHA-256=`91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc`，context/input/output 为 `1,000,000 / 1,048,576 / 65,536`。未读取 Key 或发起网络请求；模型映射仍依据配置所有者确认。
- `阶段 1 Provider 契约` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_translator_cli -q`：230 项运行，229 项通过、1 项 Windows 能力跳过。
- `阶段 2 推理/runtime` `.venv\Scripts\python.exe -m unittest tests.test_model_reasoning_runtime tests.test_gemini_decision_observation tests.test_gemini_embedding_batch tests.test_pipeline_contracts tests.test_rag_engine_unit -q`：272 项通过。
- `阶段 3 K5` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_cost_budget tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_unit tests.test_story_summary_review tests.test_translator_cli -q`：244 项运行，243 项通过、1 项 Windows 能力跳过。
- `阶段 4 Gemini 评测工具` `.venv\Scripts\python.exe -m unittest tests.test_tm_model_ablation_evaluation tests.test_gemini_quality_calibration tests.test_gemini_quality_calibration_fixture tests.test_gemini_quality_calibration_export -q`：27 项通过。
- `阶段 5 来源/归档` `.venv\Scripts\python.exe -m unittest tests.test_source_ingestion tests.test_source_markdown_materialization tests.test_book_bundles tests.test_epub_builder -q`：104 项通过。五阶段命令和边界见[路线图](roadmap.md#2026-11-27-全流程差距与近期实施顺序)。
- `边界` 以上 focused suites 使用 synthetic/mock 数据；没有真实 Provider 请求、项目正文外发、Notion 写入或目标阅读器验收。阶段范围和命令见[总体实施顺序](roadmap.md#2026-11-27-全流程差距与近期实施顺序)。

## 2026-11-30 K5 source 与 budget preflight 复验

- `源数据复验` 当前 `source_manifest.json` 为 356/356、`source_editions_manifest.json` 为 532/532；`validate_source_editions.py` 返回 `verified`、88 话，AI 输出 774,253 bytes、人读输出 799,293 bytes。只读取本地原文以重算清洗一致性，stdout 仅含摘要。
- `计划复验` `scripts/run_kakuyomu_workflow.py --plan-only` 绑定 `source_catalog.raw-html-2026-11-17.json` 与完整 `source_checkpoint.raw-html-refresh-2026-11-17.json`，返回 `ready_for_review`、88/88、0 issues、plan SHA `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`；0 网络请求、0 Provider calls、0 文件写入。计划输出不含正文。
- `知识预算复验` 较早阶段对 bundle-set `4b051e6b...` 使用本机固定 Gemma 4 tokenizer 和已登记 Gemini 3.6 capability，显式 `--allow-approximate-tokenizer --require-registered-capability`：`ready_for_extraction`，88 话、8,866 段、284,171 字符，18 批、估算 1,553,812 输入 tokens，最大 batch 88,958 tokens、最大请求输入 868,928 tokens，至少 19 次调用/100 上限，余 82 次。tokenizer SHA-256 为 `91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc`；费用为 null，0 Provider calls、0 文件写入、报告不含原文。当前按 bundle 绑定 catalog/checkpoint 的估算为 1,484,692 tokens，见本页顶部。
- `未越过的门禁` Workflow/Approvals 只有 Codex structural receipt，没有正式的人类计划审批回执；Knowledge 中没有 reviewed summary、reviewed glossary 或 provenance draft。外部价格表将 JYQF `gemini-3.6-flash` 标为免费，同时注明实际费用和配额未知，因此未把单价假设成 0，也未开始候选生成。当前 route/model 映射是用户确认信息，不是中转运行时探测。
- `复现入口` manifest、双版本及 Kakuyomu plan-only 命令见同日[工作流断点](2026-11-15-translation-workflow.md#2026-11-30-k5-预算预检与人工审批断点)；预算脚本须传当前 catalog/checkpoint/bundle-set、人读根、`RAWs_AI` 根、固定 tokenizer 和 capability limits。不要使用其它 bundle-set，也不要改写审批/知识数据。

## 2026-11-30 K5 默认无本地费用上限

- `已实现` `/knowledge-plan`、`/knowledge-generate`、`/knowledge-review-plan`、`/knowledge-review` 的费率和费用上限均可选。费率留空时费用估算为 `null`/未知且无本地 cap；填写费率与单位但不填 cap 时估算费用但不拦截；只有显式 cap 才执行本地费用门禁。价格未知不会被按零处理。
- `已实现` `/knowledge-generate` 保留每次最多 100 次 Provider 调用的技术限制、source bundle/route/capability 绑定、逐次 approximate opt-in、只读预检、单独 Provider 确认、create-only intent/checkpoint 与未知结果停止自动重发语义。
- `实现修复` 首次真实 CLI 预检通过后，执行器因把 `source_manifest.json` 错与项目配置的 `source_editions_manifest.json` 比较而失败；分开核验来源清单与 edition 清单后，离线执行预检又发现章节映射比较了 raw-source lineage 与 AI-edition lineage。现在按 `source_input_file`、`source_edition_version_id`、AI-edition hash 和话序绑定；bundle loader 继续验证 raw-to-AI 来源谱系。
- `验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_cost_budget tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit tests.test_knowledge_ai_review tests.test_translator_cli -q`：242 项运行、1 项 Windows 能力跳过，其余通过；bundle lineage、清单分离和章节抽取回归通过。相关脚本与测试 `py_compile` 通过。离线完整抽取预检至创建 Provider client 前通过；测试拦截器没有发出网络请求或创建运行状态。
- `先行真实执行（历史快照）` 用户明确允许将书籍原文发送到 JYQF，并指定默认无预算上限。Windows 统一 CLI `/knowledge-generate` 只读预检通过：88 话、8,866 段、18 批、至少 19/最多 100 次请求，费用 `null`/未知；但这次先行执行在 ledger/intent 创建前因到 `jyqf.me` 的代理 TLS 握手失败停止。HTTP 与 SOCKS 代理 HEAD 均未得到 HTTP 状态，urllib 也无法连通。当时候选 ID `k5-jyqf-gemini36-20261130-01` 目录不存在，因此该次为 0 Provider calls、0 原文外发、0 候选写入；随后创建的同 ID 运行及当前状态见本文件顶部“来源谱系修复与首次真实请求”。实际费率、配额和账单未知。

## 2026-11-30 K5 本地费用预算门禁

- `已实现` `/knowledge-plan`、`/knowledge-generate`、`/knowledge-review-plan` 与 `/knowledge-review` 要求操作者输入本次渠道的输入/输出单价、共同计价单位及费用上限。单位限为短 ASCII 标识并标准化大写；按每请求最大输入/输出 token 限额乘以最大 Provider 调用数估算；缺单位或超预算时失败关闭。
- `已实现` CLI 独立复算每请求输入/输出及调用限额和费用估算，核对计划与执行报告，避免使用报告自报的较低限额。审核运行 identity、预算报告与 provenance 绑定费用参数，恢复运行不能悄悄改变预算。
- `费用边界` 单价由操作者申报；该数字是本地预算门槛，不会约束 Provider 或 API 中转的真实计费，实际路由价格与账单仍未知。估算路径继续受 approximate tokenizer 标记与逐次确认约束；费用输入不授权外发书籍内容。
- `验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_cost_budget tests.test_knowledge_extraction_plan tests.test_translator_cli tests.test_knowledge_extraction_unit -q`：216 项运行，215 项通过、1 项 Windows 能力跳过。新增回归覆盖预检报告低报输入限额时在 Provider 执行前拒绝。
- `集成修正` 首次整仓回归发现摘要审核 schema 未接纳可选费用预算 provenance；已让审核器严格复算并验证其结构，且对没有费用字段的旧版/直接调用 provenance 保持兼容。增加费用数据被改写时的拒绝断言。
- `验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,713 项通过、9 项 Windows 能力跳过；`.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，250.749 秒，退出码 0。源码/测试 `py_compile` 与 `git diff --check` 通过。K5 定向回归在集成修正后 244 项运行，243 项通过、1 项 Windows 能力跳过。
- `外部调用边界` 全部验证均使用本地 synthetic/mock 数据；没有请求真实 Provider 或发送书籍文本。
- `单位修正与回归` 为避免把 USD/CNY 等不同币种的相同数值当作相同预算，估算对象现在必须带显式计价单位；缺少或格式异常时拒绝。单位贯穿 planning/generation argv、独立报告复算和 summary provenance。K5 focused suite：244 项运行，243 项通过、1 项 Windows 能力跳过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,714 项通过、9 项 Windows 能力跳过；`.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过（249.311 秒）。源码/测试 `py_compile` 与 `git diff --check` 通过。验证使用 synthetic/mock 数据。
- `审核门禁补齐` `scripts/review_knowledge_candidates.py` 在读取配置、密钥或候选源前估算申报费用；执行模式缺少费率/单位/上限或超过本地上限时失败关闭。计划与执行报告携带预算，恢复 identity 绑定费用估算；统一 CLI 使用已确认 route 的 max-input 限额并独立复算报告。此上限只做本地门禁，不约束 Provider/中转账单。
- `最终回归` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli -q`：148 项运行、1 项 Windows 能力跳过；`.venv\Scripts\python.exe -m unittest tests.test_knowledge_ai_review tests.test_knowledge_cost_budget -q`：21 项通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,716 项运行、9 项 Windows 能力跳过，其余通过（187.113 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项本地 mock E2E 通过（246.374 秒，退出码 0）。首次整仓回归发现官方目录用例依赖实际日期，已固定至 `_FETCHED_AT`；另一次整仓出现一次 Gemini loopback transport error，单独重跑该用例及最终整仓复跑均通过。相关 Python `py_compile` 与 `git diff --check` 通过。

## 2026-11-30 Windows K5 CLI approximate opt-in

- `已实现` 统一 CLI 的 `/knowledge-plan`、`/knowledge-generate`、`/knowledge-review-plan`、`/knowledge-review` 在发现登记能力使用 approximate tokenizer 时，逐次要求输入 `yes`；拒绝或 Ctrl+C 会在启动子进程前停止。确认后才传递 `--allow-approximate-tokenizer`，脚本仍要求完整且当前的 route/capability binding。默认 API capability loader 仍保持 strict。
- `已实现` generation 与 review 预检校验返回报告中的 tokenizer compatibility、来源模型、artifact ID 和 opt-in 标记。审核预算和恢复 identity 绑定 approximate 元数据，不能以精确 tokenizer 的 checkpoint/resume 状态续跑；review artifact 会保留该预算来源。
- `调用边界` tokenizer opt-in 只允许近似本地预算/分批估算，不授权发送原文。候选生成及审核执行仍有独立 Provider 确认和既有调用次数上限；本次没有启动这些动作、读取项目章节或请求 Provider。本检查点早于 K5 本地费用预算阶段；当前费用边界见本节上方费用门禁记录。
- `实现` `knowledge_batching.py` 将累计批次从逐段重计改为对候选前缀做二分探测；每个入选前缀仍由原 tokenizer 对完整序列化 prompt 计数，保留段落顺序、每批 500 段上限、请求 token 上限和最大 Provider 调用数。非单调 tokenizer 计数可能令某批次不是理论上最大装箱，但只会影响批次数，不会接纳未验证的超限请求。
- `性能验证` Windows `/knowledge-plan` 首次实走在这项优化前耗时数分钟。优化后对当时的 verified 88 话 bundle 与限额重跑 `scripts/plan_knowledge_extraction.py`，耗时 50.23 秒；当时报告 18 批、估算 1,553,812 tokens、至少 19 次调用，0 Provider calls、0 文件写入，报告标记 approximate。后续按 bundle 实际绑定的 catalog/checkpoint 复核，当前估算为 1,484,692 tokens，见本页顶部“K5 超时与响应校验续接”。
- `Windows 入口实走` 通过 `.venv\Scripts\python.exe run_translator.py --line-mode` 进入 `/knowledge-plan`，对近似 tokenizer 输入一次确认，报告中的 route/capability identity、artifact ID 和 approximate 状态均与登记一致。没有联网、读取凭据或生成候选。
- `验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_knowledge_ai_review tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_unit tests.test_model_capability_store tests.test_api_pool_diagnostics -q`：运行 290 项，289 项通过、1 项 Windows 能力跳过；知识批处理/计划/抽取/审核专项另运行 88 项且全部通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：运行 1,706 项，1,697 项通过、9 项 Windows 能力跳过。测试覆盖 approximate 接受/拒绝、report binding、审核预算 provenance、恢复 identity 和批次边界探测。源码/测试 `py_compile` 及文档 `git diff --check` 在本记录完成前复核。

## 2026-11-30 Gemini 3.5 SDK tokenizer 近似应用

- `用户选择` 用户要求“使用 SDK 的 3.5 套用到 3.6 上”。实现复用 `google-genai 3.6.1` loader 的 `gemini-3.5-flash -> gemma4` 映射线索，将 loader 指向的 Hugging Face tokenizer 固定为项目 artifact，供活动 `gemini-3.6-flash` route 本地预算估算；兼容性明确登记为 `approximate`，不推断 tokenizer 等价。
- `artifact` SDK loader 指向 `google/gemma-4-E4B-it`；项目固定该 Hugging Face 仓库中的 `tokenizer.json`，revision `4ecc2ba63bcac23ba4a767fc87025b1450f84c9c`，大小 `32,156,428` bytes，SHA-256 `91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc`。该文件不是 SDK 随包 artifact。本地文件位于 `%LOCALAPPDATA%\TranslatorAI\model-artifacts\tokenizers\google\gemma-4-E4B-it\<revision>\tokenizer.json`，未加入 Git。
- `SDK/runtime 边界` 映射来自本机安装的 SDK loader 源码；运行时由项目 `knowledge_batching.load_tokenizer_json` 读取固定 artifact。没有启用 SDK 实验性 `LocalTokenizer` 包装器：Gemma 4 路径要求 `google-genai[local-tokenizer-transformers]`，其依赖包括 `transformers`、`torch`/`torchvision`、`sentencepiece`、`protobuf` 和 `Pillow`；当前项目只用 `tokenizers` 读取固定 JSON，不需要安装这组大型 SDK 可选依赖。
- `本机登记` 通过只读安全 route reader 核实活动 `KNOWLEDGE_MODEL` / `PROOFREAD_MODEL` 均指向 JYQF `gemini-3.6-flash` / `openai-compatible-chat`。按用户的配置所有者确认，该 route 对应 Google `gemini-3.6-flash`；此确认不是独立中转运行时证明。仅在活动 route 与旧 capability 条件匹配、旧 tokenizer 为空后，使用结构化 registry API 更新本机非秘密 capability record；保留原 context/input/output 限额、来源及两条记录，不改 API profile、凭据或 grant。回读 SHA、字节数、source model、compatibility 与 artifact ID 均通过。
- `实现范围` `model_capability_store.py` 升级写入 schema v5，保留 tokenizer source model、compatibility 和 artifact ID；旧 registry 可读取，未标明来源的旧 tokenizer 路径迁移为 `legacy_unverified`。`api_pool_diagnostics.py` 默认拒绝 approximate，并提供显式 opt-in 参数。`scripts/plan_knowledge_extraction.py` 与 `scripts/auto_extract_knowledge.py` 仅允许带有界预算、完整已登记 route/capability identity 的 opt-in 路径。计划、token budget provenance 和 summary-review 校验保存并检查近似来源及授权状态。
- `验证` SDK source map、固定文件 SHA/大小、项目 tokenizer loader 和 capability 绑定回读通过；合成短文本得到稳定正数 token 计数。实际 active capability helper 默认失败为 `API_DIAG_TOKENIZER_APPROXIMATE`；`allow_approximate_tokenizer=True` 后只开放带近似标记的限额读取，不触发 Provider 请求、不读取书籍正文。实现、存储、诊断、UI、计划与审核定向回归 183 项通过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,701 项通过、9 项 Windows 能力跳过、0 失败。该整仓回归先暴露 official catalog 迁移测试仍断言 v4；更新为当前 v5 后，`tests.test_official_model_catalog` 36 项通过，整仓复跑通过。两个 CLI `--help` 均展示显式 opt-in 参数，相关源码/测试 `py_compile` 与 `git diff --check` 通过。
- `已验证：本地只读全书预算预检` 该阶段使用 verified AI bundle（88 话、8,866 段）和 pinned Gemma 4 artifact 执行 `scripts/plan_knowledge_extraction.py`，显式启用 approximate，预算参数为最大输入字符 1,000,000、context 1,000,000、max input 1,048,576、max output 65,536、安全余量 65,536、消息开销 4,096、最多 100 次调用。结果为 `ready_for_extraction`：输入 284,171 字符、18 个批次、估算 1,553,812 tokens，最大批次估算 88,958 tokens，最大请求输入 868,928 tokens，至少 19 次 Provider 调用并留 82 次调用余量。计划不含原文，`provider_calls_made=0`、`files_written=0`、费用估算为 `null`；本地规划器读取 verified AI bundle 正文用于计数。该历史预检之后按 bundle 绑定 catalog/checkpoint 复核的当前估算为 1,484,692 tokens，见本页顶部。
- `未验证/门禁` 该本地 tokenizer 不是 Gemini 3.6 exact artifact，token 估算可能偏差；默认 strict helper 继续拒绝，K5 strict preflight 与真实 K5 未运行。没有 Google `countTokens` 请求或 Provider 调用，也没有发送项目文本。真实章节抽取仍缺 reviewed bundle 和逐项人类审核。
- `Windows TTY 合成集成` `.venv\Scripts\python.exe tests\run_windows_knowledge_generation_tui_smoke.py`（line mode）及同命令加 `--keyboard-tui` 均通过：人工接受 synthetic 的 3.5→3.6 approximate 提示，完成费用预算输入与预检，然后只向随机本机 `127.0.0.1` loopback 发送一次合成请求。runner 核对产物 provenance 中的 source model、artifact ID、SHA 和 opt-in，并确认源树未变、无密钥泄露、未发布 reviewed 知识；成功 fixture 自动清理。未调用 Google/JYQF、未发送项目章节。
- `验证` `.venv\Scripts\python.exe -m unittest tests.test_model_capability_store tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_unit tests.test_translator_cli -q`：238 项运行、237 项通过、1 项 Windows 能力跳过。runner `py_compile`、相关文件 `git diff --check` 与两种 Windows TTY 合成 smoke 均通过。

## 2026-11-30 Google SDK 最新版与 Gemini 近邻资料

- `版本核验` 在 Clash 代理下查询官方 PyPI：`.venv\Scripts\python.exe -m pip index versions --index-url https://pypi.org/simple google-genai`，结果为 `LATEST: 3.6.1`；本机回读安装版本也是 `3.6.1`。`requirements.txt` 约束 `google-genai>=3.2,<4` 已覆盖当前最新版本，没有安装或升级依赖。
- `最近型号拆分` 2026-11-30 经代理读取 Google Gemini 3.6 Flash 与 3.8 Flash 官方详情页，均返回 HTTP 200；两页 SHA-256 分别为 `9dca1bffb0e4608af857b4ee2ea562a6b07ab6ad9fc937680b88c6a564265d33` 和 `586a8c17a6e5e8659b4f2bcd270fc171b17e283905963c687d7c1f402f2875f9`，与 11 月 29 日目录快照中相同 URL 的摘要一致。3.6 页指向最新 Flash 3.8；另外，3.7 Flash 的 DeepMind model card 明确称 3.7 基于 3.6。故 3.7 是最近的 lineage 参考，3.8 是更新型号对照。
- `近邻参考实施` `official_model_catalog.py` 对精确匹配的 `gemini-3.6-flash` 自动获取 3.7 Flash 官方 model card，只在验证页面标题与“3.7 is based on 3.6”后附加参考说明和来源 SHA。3.7 卡列出的 context up to 1M、output 64K 明确标为参考，不能作为 3.6 限制。3.6 route 能力仍由 3.6 API 详情给出 max input `1,048,576`、max output `65,536`，其 context `1,000,000` 继续来自自身 model card；近邻来源不参与 capability 导入。
- `精确字段拆分` 3.6 自身官方详情页明确 `max_input_tokens=1,048,576`、`max_output_tokens=65,536`；其官方 model card 另写 context window up to 1M tokens。两字段分别保留各自 URL、抓取时间和 SHA-256；没有用 3.8 规格补 3.6。能力 registry 和 public binding 均已登记 context `1,000,000`、max input `1,048,576`、max output `65,536`。
- `已实现` `official_model_catalog.py` 从 Google 型号详情提取顶部 callout、首段说明、stable model ID、最后更新日期、model card，以及 Capabilities/Consumption options 中逐项带状态的公开信息。当前 3.6 资料含代码执行、电脑使用、上下文缓存、文件搜索、函数调用、Google Search/Maps grounding、结构化输出、Thinking、URL context、工具检索预览，以及 Batch/Flex/Priority；也保留音频生成、图片生成和 Live API 明确不支持的状态。fixture 验证支持/不支持/Preview、消费选项、版本元数据均按条目解析，CTA 不进入描述。同步后已登记到当前 JYQF route 的公开 binding。
- `能力约束修正` 登记器不再要求 `max_input_tokens <= context_window_tokens`，且允许逐字段来源类型 `model_card`。CLI 的兼容提示只对超过 context 的输出上限报警，避免显示“跳过”但实际已保留输入上限。批处理预算仍取 context 扣除输出与安全余量、max input 扣除安全余量两者中的较小值；新 Gemini 组合得到 934,208 token 预算上限。
- `tokenizer 候选（后续已应用为近似）` [Gemini 3.6 官方 model card](https://deepmind.google/models/model-cards/gemini-3-6-flash/)称其基于 Gemini 3.5；但这只是模型 lineage，不是 tokenizer 契约。[google-genai v3.6.1 本地 loader](https://github.com/googleapis/python-genai/blob/v3.6.1/google/genai/_local_tokenizer_loader.py) 将 `gemini-3.5-flash` 映射到 `gemma4`，没有 `gemini-3.6-flash` 精确映射。按用户随后选择，固定 Gemma 4 tokenizer artifact 已登记给 3.6 route 并标为 `approximate`，仅用于显式 opt-in 的本地估算；不能当作 exact tokenizer。Google token 文档描述的 `count_tokens`/`:countTokens` 是远端计数 API，不是本地 artifact。
- `目录刷新与回读` 经代理执行 route dry-run 后 4/4 可登记；正式 `--sync-public-model-catalog` 登记 4、拒绝/跳过/失败均为 0。安全 loader 回读确认 JYQF route 对应官方 `google/gemini-3.6-flash`，binding 含 17 项能力/消费状态，model card 来源 hash 存在于当前缓存。同步只更新公开快照及非秘密 registry，没有修改 API profile、读取凭据或请求 Provider。
- `当前 binding 回读` 安全 loader 读到 4 条 binding、2 条 generation capability。JYQF route 精确绑定 `google/gemini-3.6-flash`；描述含已验证的 3.7 lineage 参考，source_documents 含 3.6 model card SHA `1b2f6fb70b5fa9a8a4a53fd1b0138512f11ba948eaf187c348e99cad07b89931` 与 3.7 model card SHA `38177d03d7d92e71c49f906e675d53eafceac626fb8e520a8138c7d67cc033be`。context/input/output 仍为 `1,000,000 / 1,048,576 / 65,536`；3.7 SHA 不在 `supported_features` 来源中。
- `验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_knowledge_batching -q`：100 项通过，覆盖精确 lineage、错误近邻关系拒绝、能力来源隔离、model card 逐字段来源与批量预算。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,696 项通过、9 项 Windows 能力跳过（199.137 秒）。mock E2E `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过（248.036 秒，退出码 0；内容拦截及段落映射日志来自负向 fixture）。`py_compile` 和 `git diff --check` 通过。本轮只请求第一方公开文档/本机 loopback mock；没有读取 API Key、调用 Provider 或发送项目内容。K5 strict tokenizer gate 仍关闭。

## 2026-11-30 官方模型目录全量详情 dry-run 复验

- `命令` Windows PowerShell 同一调用设置 Clash HTTP/HTTPS/SOCKS 代理后执行 `.venv\Scripts\python.exe scripts\configure_api_pool.py --sync-public-model-catalog --all-model-details --dry-run`。
- `dry-run` CLI 退出码 0；八家固定第一方来源列出 265 个模型。详情状态 parsed 261、unavailable 2、unrecognized 2；文档类型为 8 index、259 detail、2 detail_unavailable、1 capability、2 model_card、6 pricing，共 278 份。四条 route 全部精确匹配，可登记 4、跳过 0。
- `正式同步` `.venv\Scripts\python.exe scripts\configure_api_pool.py --sync-public-model-catalog --all-model-details` 在同一 PowerShell 调用配置 Clash HTTP/HTTPS/SOCKS 代理后成功退出；登记 4、拒绝 0、跳过 0、失败 0。最终缓存时间 `2026-11-30T01:55:17+00:00`，详情状态 parsed 262、unavailable 1、unrecognized 2，文档类型为 8 index、260 detail、1 detail_unavailable、1 capability、2 model_card、6 pricing，共 278 份。
- `binding 回读` 不读凭据的安全 loader 回读四条 binding，登记时间均为 `2026-11-30T01:58:52+00:00`，分别对应 `gpt-6.1-terra`、`gemini-3.6-flash`、`gemini-decision-1` 和 `gemini-embedding-2`；四条均按 exact official ID 匹配，来源 SHA-256 均存在于本次缓存。
- `失败与复验` 首次 dry-run 报告页面非 UTF-8，未写持久数据。之后完整扫描与 CLI dry-run、正式同步均成功；Anthropic 跨域重定向和 Mistral 404 按既有策略记录为 unavailable 并继续。UTF-8 报错未复现，因此没有更改解析器。
- `边界` 正式同步只更新公开目录缓存和非秘密 binding，不改 API profile、grant 或凭据，没有读 Key 或请求 Provider。Google 官方价格/免费层不证明 JYQF 的中转价格、配额或实际账户层级；公开 ID 匹配也不证明真实转发或模型质量。剩余 1 条 unavailable、2 条 unrecognized 不猜测补齐。

## 2026-11-30 Windows 四生成协议 API pool TTY 复验

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作树仍含此前未提交修改，未暂存、提交、重置或清理。
- `已验证` 使用 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py` 依次运行 `--loopback-probe`、`--loopback-probe-responses`、`--loopback-probe-anthropic`、`--loopback-probe-google`，四条 keyboard TTY 路径均通过。每条路径在隔离 synthetic profile 上执行模型目录查询、模型 ID 选择/保存、一次固定 synthetic generation，然后返回统一入口；mock endpoint 限于 `127.0.0.1`。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_protocols tests.test_api_pool_probe tests.test_windows_api_pool_tui_smoke tests.test_translator_cli -q`：356 项通过、1 项 Windows 能力跳过、0 失败。输出中的 HTTP 429/200 来自本地 Decision/Embedding mock fixtures。
- `边界` 没有连接真实 Provider；smoke 使用临时隔离 profile 和合成凭据，不证明外部端点兼容、上游模型身份、账户权限、账单或译文质量。Google Decisions/Embeddings 专用端点不属于这四种生成协议。
- `下一步` API 配置本地 TTY 阶段已复验；当前工作流继续按[K5/G3 门禁](roadmap.md)推进。K5 仍缺精确 tokenizer artifact/hash；远端 Google 计数须先明确接收方、数据类别/用途和预算；真实质量试点仍须冻结样本、独立评审/仲裁和预登记门槛。

## 2026-11-30 Google API 向导 429 与空目录 TTY 边界

- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-generation-429-google`：Windows TTY 对单次 Google Interactions 合成生成返回 `rate_limited` / HTTP 429，无自动重试或 fallback，回到 API 池菜单并退出成功。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-catalog-empty-google`：空模型目录仅发一个 loopback `GET /v1beta/models`，显式选择手动回退并保存 `synthetic-manual-fallback-model`；没有生成请求，模型来源显示/保存为 `unknown`。
- `边界` 两条路径均使用隔离 synthetic profile 和 `127.0.0.1` loopback；不访问用户凭据、生产 API profile、真实 Provider 或项目内容，不证明外部服务兼容。

## 2026-11-30 K5 试点文件状态回读

- `已验证` 仅检查试点路径和文件名：`projects\祝福のネトラレラ\RAWs_AI` 当前有 88 个 Markdown 文件；`STORY_SUMMARY_reviewed.json`、`Glossary_reviewed.json`、`KNOWLEDGE_PROVENANCE_draft.json`、`STORY_SUMMARY_draft.md`、`Glossary_draft.json` 均不存在。未打开章节或知识文件内容。
- `tokenizer` 仓库可见路径搜索未发现 `tokenizer.json` 或 `tokenizer.model`；SDK v3.6.1 也没有 `gemini-3.6-flash` 精确映射。工作区外是否存在配置所有者持有的匹配 artifact 未验证。
- `版本复核` 同一 PowerShell 调用内设置项目 Clash 代理后运行 `.\.venv\Scripts\python.exe -m pip index versions --index-url https://pypi.org/simple google-genai`：官方 PyPI `LATEST: 3.6.1`；本机 venv 读回 `3.6.1`，`requirements.txt` 的 `>=3.2,<4` 已覆盖。
- `下一步` K5 需由配置所有者提供可核验的精确 tokenizer artifact/hash，或先明确 Google 远端计数的数据接收方、类别/用途与预算。之后仍需生成并审核绑定当前 bundle 的全书知识，方可进入受控真实试译。

## 2026-11-29 Windows 统一入口官方模型目录同步

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作区已有大量 API、CLI、Gemini、评测和文档修改，均保留；本增量只改统一入口、CLI 测试、TTY smoke 与对应文档。
- `已实现` 统一 CLI/TUI 新增 `/api-catalog-sync` 和“同步官方模型资料”菜单项，提供当前 route 预览、当前 route 同步、完整目录预览、完整目录同步四种模式。预览默认选中且不写持久缓存；正式同步需要单独输入 `yes`。命令通过固定 argv 调用现有 `configure_api_pool.py --sync-public-model-catalog`，可选 `--all-model-details`，不经过 shell。
- `安全边界` 新入口不加载 API profile 或凭据；同步子命令只读取已校验的非秘密 route 字段和固定第一方公开资料，不向 Provider 发送请求。正式同步只写公开目录缓存及通过核验的非秘密 binding；全目录模式仍受既有文档/字节/单页限制。该入口为显式交互操作，不是后台定时同步。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli -q`：143 项运行、1 项 Windows 能力跳过、0 失败。`py_compile` 与 `git diff --check` 通过。`.venv\Scripts\python.exe tests\run_windows_api_catalog_sync_tui_smoke.py` 在 Windows keyboard TTY 实走主菜单、默认预览选项与返回路径；使用假子进程 runner 核验固定 argv，没有联网、读取 profile 或访问凭据。
- `后续` API 配置的本地 CLI/TUI 与四协议 loopback 阶段已覆盖；真实 Provider 兼容、项目内容试译/质量门槛、Ubuntu TTY/Secret Service 和部署仍按现有路线图单独验收。知识预算仍因实际 route tokenizer artifact/hash 未精确匹配而保持 `API_DIAG_TOKENIZER_UNKNOWN`。

## 2026-11-29 Windows 官方模型目录退出码与登记复验

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作区已有跨模块未提交修改，均保留；本次只续写状态文档，未暂存、提交、重置或清理。
- `正式同步` 在同一 PowerShell 调用确认本地 Clash 代理可达并设置 HTTP/HTTPS/SOCKS 代理后，执行 `.venv\Scripts\python.exe scripts\configure_api_pool.py --sync-public-model-catalog --all-model-details`。CLI 明确退出码为 `0`；匹配并自动登记 4 条 route，拒绝、跳过、失败均为 0。
- `当前快照` 安全 loader 回读的官方目录时间为 `2026-11-29T14:20:26+00:00`：265 个 API ID、276 份文档（8 index、258 detail、3 detail_unavailable、1 capability、6 pricing）；详情状态为 260 parsed、2 unrecognized、3 unavailable。265 个 ID 由八家索引列出的 263 个候选和智谱详情 `Model Code` 明确列出的 2 个变体构成。
- `binding 回读` 四条 binding 的 `saved_at` 均为 `2026-11-29T14:25:04+00:00`，分别对应 OpenAI generation `gpt-6.1-terra`、Google generation `gemini-3.6-flash`、Google Decision `gemini-decision-1`、Google Embedding `gemini-embedding-2`；来源 SHA-256 均存在于本次快照。安全 loader 还确认 2 条 generation capability 与 4 条 public binding。
- `边界` 同步仅读取 API 池非秘密 route 元数据及固定第一方公开资料，只写公开目录快照和非秘密登记；没有读取 API Key/Credential Manager、修改 API profile 或向 Provider endpoint 发请求。公开来源不证明第三方中转 endpoint 的实际转发、账户计费、可用性或模型质量。
- `验证` 正式 CLI 退出码 `0`；目录/store/UI 定向测试最近一次为 88 项通过，整仓单测最近一次为 1,689 项通过、9 项 Windows 能力跳过；Windows reasoning-intent smoke 通过。文档修改后另运行 `git diff --check`。
- `继续点` 当前公开目录与四条 route binding 已正式同步并回读。知识 route tokenizer 仍未精确登记，严格 helper 仍返回 `API_DIAG_TOKENIZER_UNKNOWN`；不得因此运行真实 K5 或发送项目正文。下一步仍是取得与实际中转 route 精确匹配的 tokenizer artifact/hash，或先明确远端计数的数据接收方、用途及预算。

## 2026-11-29 Windows 官方模型目录正式刷新与登记续接

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。开始时已有跨模块未提交修改，均保留；本续接只更新项目状态文档，不暂存、提交、重置或清理。
- `网络预览` 按仓库要求在同一 PowerShell 调用配置 Clash HTTP/HTTPS/SOCKS 代理，执行 `.venv\Scripts\python.exe scripts\configure_api_pool.py --sync-public-model-catalog --all-model-details --dry-run`。八家固定第一方来源返回 265 个 API ID、276 份文档；详情状态为 262 parsed、2 unrecognized、1 unavailable；当前 generation、Decision、Embedding route 预览 4 条可登记、0 条跳过。临时缓存已清理，profile 和持久登记库不变。
- `正式刷新与回读` 随后执行同一命令并去掉 `--dry-run`。正式缓存回读时间为 `2026-11-29T13:48:47+00:00`，含 265 个模型、276 份文档（8 index、259 detail、2 detail_unavailable、1 capability、6 pricing）；详情为 261 parsed、2 unrecognized、2 unavailable。四条 binding 的 `saved_at` 均为 `2026-11-29T13:53:25+00:00`；安全 loader 确认它们分别精确对应当前 2 generation、1 Decision、1 Embedding route，四条来源 SHA-256 均存在于该缓存，并确认 generation capability 2 条。终端会话句柄在摘要取回前失效，因此不记录未观察到的 CLI 退出码或 stdout 登记计数。两个 Gemini route 分别对应 Google Decision 与 Embedding binding。
- `Windows TUI` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-reasoning-intents` 在隔离 `LOCALAPPDATA` 和合成凭据环境下通过：保存及回读意图、凭据隔离、使用当前池、退出嵌套与外层 TUI 均完成；runner 报告 no endpoint request。该结果只验证本地 Windows 交互路径。
- `范围与风险` 官方自动匹配按固定第一方来源中的精确 ID/已验证别名、详情身份和模型类型检查执行。八家来源及索引可枚举信息不是全网穷尽，仍有 2 个详情未识别、2 个详情不可用及 source-only/unknown 字段；官方文档也不能证明第三方 endpoint 的实际转发、账户限制、账单或可用性。同步只需要 profile 的非秘密 route 元数据；没有发 Provider 请求。跨 registry 文件写入不是单一事务，命令可幂等重跑。
- `验证` `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_store tests.test_model_capability_ui -q`：88 项通过。`git diff --check` 对本续接 5 份文档通过。
- `继续点` 现有显式网络刷新及自动登记入口已在当前 Windows API 池执行并通过安全 loader 回读。下一步先按实际 route 补 tokenizer 的精确 artifact/hash 和高价值 source-only/unknown 字段；扩展厂商前先定义可验收的第一方来源清单。整仓单测最近一次结果见上方 K5 记录。

## 2026-11-29 K5 知识 route tokenizer 与计数接口复核

- `基线` 沿用本文件顶部的 Windows checkout、HEAD 与既有 dirty worktree；本增量只记录 route/capability 复核及公开接口边界，不修改 API profile、能力 registry、凭据或代码。
- `当前 route` 使用不读取凭据的 `load_api_profile_role_capability(role="KNOWLEDGE_MODEL", verify_tokenizer=False, allow_input_limit_only=True)` 读取到 `pool-Gemini-3.6-Flash-JYQF-pg-Gemini-Free` / `gemini-3.6-flash` / `openai-compatible-chat`。能力记录的 `source_kind=unknown`，`max_input_tokens=1,048,576`、`context_window_tokens=null`、`max_output_tokens=65,536`；tokenizer path 与 SHA-256 均未登记。正常严格的 `load_api_profile_knowledge_capability()` 仍返回 `API_DIAG_TOKENIZER_UNKNOWN`。
- `配置所有者确认` 用户确认 `jyqf.me` 上的 `gemini-3.6-flash` 映射到 Google `gemini-3.6-flash`。此项是 route 上游身份的配置所有者确认，尚无独立的中转运行时证明；不代表已登记 tokenizer 文件或 hash。
- `本地 tokenizer 候选复核` 当时环境安装 `google-genai 3.6.1`。该版官方实验性 `LocalTokenizer` 型号映射含 `gemini-3.5-flash -> gemma4`，没有 `gemini-3.6-flash`；不把 3.5 的映射推定给 3.6。当前虚拟环境也缺少可选 `sentencepiece`，但补装此依赖不会添加缺失的模型映射。证据见[SDK v3.6.1 loader](https://github.com/googleapis/python-genai/blob/v3.6.1/google/genai/_local_tokenizer_loader.py)和[本地计数文档](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/list-token)。
- `官方接口` Google 官方[Counting tokens REST reference](https://ai.google.dev/api/tokens) 描述 `POST /v1beta/models/{model}:countTokens`，在 Google 服务端运行模型 tokenizer 并返回输入内容 token count；[token counting guide](https://ai.google.dev/gemini-api/docs/tokens)示例也把待计数 input 传入该调用。这是远端计数接口，不是可供当前本地 tokenizer 校验器核验的 tokenizer 文件。基于配置所有者确认的映射，其模型身份与当前 route 声明相符；Google 仍是独立数据接收方。
- `安全结论` 本轮没有调用 `countTokens` 或 Provider，没有读取项目正文/章节数据或 API 密钥。未发现可对当前中转 route 精确核验的本地 artifact；这不证明全网不存在该 artifact。输入/输出公开限额不能解除 tokenizer 门禁，公开 context 仍未知。
- `剩余决策` 可取得适用于该精确模型的 tokenizer artifact/hash，或在明确 Google 为接收方、允许计数的数据类别/用途和预算后，再实现独立远端计数路径。此次映射确认不构成该数据授权；决策前保持 `/knowledge-plan` 和 K5 真实调用关闭。
- `验证` 只读能力复核确认 input/output 记录仍可读取而严格 helper 失败关闭；未运行 `/knowledge-plan`、未读取 bundle marker/章节正文、未发送外部请求。官方 token 文档的当前路径与边界已核对。

## 2026-11-29 K5 token 预算来源兼容与集成回归

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；工作树已有多模块未提交修改，均保留。本增量只修复摘要 provenance 对新增输入上限字段的读取兼容，并补充回归覆盖。
- `发现` 全仓单测首次发现 `test_verified_bundle_knowledge_generation_review_and_publication` 失败：K5 规划器新写入的 token budget 可包含 `model_max_input_tokens`，且当官方详情只发布最大输入上限时 `context_window_tokens` 可以为 `null`；摘要审核器此前只接受旧字段集合并强制要求 context。
- `已修复` `story_summary_review.py` 继续接受历史 token budget 格式，也接受带 `model_max_input_tokens` 的新格式；允许 input-only 记录但拒绝没有任何正值输入上限的记录，并验证每次请求上限等于可用限制中更严格的值。`tests/test_story_summary_review.py` 覆盖 context 与独立模型输入上限取小值、context 缺失但输入上限存在，以及既有摘要发布路径。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_story_summary_review tests.test_book_bundles -q`：42 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,689 项运行、9 项跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 loopback mock E2E 通过；受影响源码/测试 `py_compile` 与目标文件 `git diff --check` 通过。
- `未通过/未验证` 本轮 Windows reasoning keyboard TTY smoke 的第一次尝试因交互中遗漏职责推理意图被 runner 正确拒绝；第二次完成隔离 profile 与能力登记步骤后，PTY 下出现重复 smoke/TUI 进程，runner 未能稳定退出并收集最终断言，故不计为通过。已停止本轮可确认属于该 smoke 的进程；没有连接真实 Provider。历史四协议 TTY 结果仍按各自原有记录引用，不由本轮重试背书。
- `后续` 通过 Windows 交互终端或修复后的单进程 TTY runner 重做 Chat、Responses、Anthropic Messages、Google Interactions reasoning smoke；要求确认 supported 时 loopback 请求包含协议原生字段、unknown 时省略，并由 runner 自动清理隔离 profile。该 smoke 仅验证本地契约，不证明真实 endpoint 能力。
- `模型目录边界` 当前已登记的八家第一方来源、265 个模型 ID、276 份来源文档及 4/4 当前 API route 匹配状态沿用[官方目录身份修正记录](#2026-11-29-智谱多-id-与官方身份匹配续接点)；它不构成互联网所有主流厂商或所有公开字段的穷尽抓取。

## 2026-11-29 K5 公开输入上限接入

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作树已有多模块未提交改动；本增量扩展知识预算/capability 读取与对应测试，并更新阶段文档，未暂存、提交、重置或清理。
- `已实现` 知识预算现在可使用精确登记的 `context_window_tokens`、`max_input_tokens` 或两者；两者均存在时采用更严格的输入上限。只有知识职责显式允许 input-limit-only；其他职责仍要求 context。已登记 route 的 `max_input_tokens` 必须精确一致，CLI 将可用限制传给规划器。
- `来源事实` 当前 Gemini 生成 route 的已缓存官方详情给出 `max_input_tokens=1,048,576`、`max_output_tokens=65,536`，未给独立 context window，故 context 保持 unknown。公开目录与 route binding 仍受八个固定第一方来源和当前可解析字段范围约束，不能据此声称互联网信息穷尽。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_batching tests.test_api_pool_diagnostics tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_unit tests.test_translator_cli tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_store tests.test_model_capability_ui -q`：337 项通过、1 项 Windows 能力跳过。相关源码和测试 `py_compile` 通过。测试使用合成数据；未读取真实书籍、凭据或调用 Provider。
- `当前阻塞` 普通严格 capability 读取仍要求 tokenizer 核验；当前 route 的 tokenizer 状态为 unknown，K5 仍返回 `API_DIAG_TOKENIZER_UNKNOWN`。本改动只解决“无独立 context 声明但有最大输入上限”的预算接口，不解除 tokenizer、route 身份或真实服务验收门禁。
- `下一步` 先查找可验证且与实际知识 route 精确绑定的 tokenizer artifact/hash；若找不到，保持阻塞并记录可用来源，不用模型家族或名称推断兼容性。目录刷新命令及代理约束见[当前模型/API 配置方案](model-provider-configuration-plan.md#2026-11-29-k5-公开输入上限接入)。

## 2026-11-29 智谱多 ID 与官方身份匹配续接点

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`；工作树已有跨模块修改均保留。本增量修改官方目录 parser、目录测试和模型目录状态文档。
- `已实现` Alibaba 详情页没有 `模型调用 ID` 标签时，仅当页面标题精确等于官方索引 ID 且正文明确写出该型号由“阿里云百炼”提供时才通过身份核验；显式 ID 与候选冲突仍失败关闭。
- `已实现` 智谱详情中的 `Model Code` 列表作为可枚举 API ID 集合解析；代码示例只验证详情页关联 ID，不扩展目录。共享详情的每个 ID 独立生成记录和 exact ID 显示名，避免型号组标题把基础型号价格误配到 FlashX 变体。
- `已验证` Clash 代理下先以 `--all-model-details --dry-run` 预览，再正式执行 `.venv\Scripts\python.exe scripts\configure_api_pool.py --sync-public-model-catalog --all-model-details`。最新官方快照含 265 个 API ID、276 份文档：8 index、258 detail、3 detail_unavailable、1 capability、6 pricing；状态为 260 parsed、2 unrecognized、3 unavailable。两个未识别项分别是 Google Lyria 页面代码与索引 ID 冲突、智谱 GLM-5.4 页面未提供 API ID。全池 4 条 route 预览和正式登记均为 4/4，拒绝/跳过/失败均为 0。
- `已验证` 价格覆盖为 OpenAI 54/108、Anthropic 4/4、Google 37/47、Alibaba 23/34、智谱 7/8、DeepSeek 2/2、xAI 7/7、Mistral 11/55。缓存回放、route matcher 与 binding loader 复核 4/4 route 精确匹配，4 条 binding 的全部来源文档 SHA-256 均存在于同一快照，价格状态均为 parsed。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_ui -q`：66 项通过；`.venv\Scripts\python.exe -m py_compile official_model_catalog.py tests\test_official_model_catalog.py` 通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,683 项通过、9 项 Windows 能力跳过，退出码 0。新 fixture 覆盖 Alibaba 无显式调用 ID 的双证据身份验证、智谱多个 API ID 精确匹配、忽略 JSON decoy ID，以及价格只绑定到官方价目列出的基础 Flash 型号。
- `安全/边界` 官方目录刷新只访问固定第一方 HTTPS 文档，写公开目录缓存及非秘密 route binding；未读取 API Key/Credential Manager、未请求 Provider endpoint，未修改 API profile、职责、grant 或凭据。官方型号页不能证明中转 endpoint 的实际映射、账户价格、可用性或模型质量。
- `当前续办` 本记录将智谱详情明确列出的变体加入“官方文档可证实 API ID”，不增加抓取详情 URL 数。八家来源与结构化字段仍非互联网穷尽，3 个详情不可用，Tokenizer 仍缺与实际知识 route 精确绑定的 artifact/hash；后续优先处理 tokenizer 及当前 route 的高价值 source-only/unknown 字段。

## 2026-11-29 多厂商公开价格结构化与自动登记

以下数据是本阶段完成时的历史快照；当前目录身份与计数见本文顶部的“智谱多 ID 与官方身份匹配续接点”。

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`，工作区原有 API、CLI、Gemini、评测、测试和文档修改均保留。本阶段集中于官方目录 parser、其测试和模型目录状态文档；没有覆盖其他未提交修改。
- `已实现` 八个固定第一方来源为 OpenAI、Anthropic、Google Gemini、Alibaba Model Studio、智谱 GLM、DeepSeek、xAI、Mistral。详情身份只接受精确官方 ID、已验证别名或来源限定的确定形式；无匹配/冲突详情不登记。价格表保留 `schedule + columns + rows` 和原始单元格；DeepSeek/xAI 从官方模型索引中的限定区域解析，Anthropic/Mistral 使用官方价目页，其他四家沿用各自官方来源 parser。
- `已验证` 前一阶段正式快照包含 263 个索引候选、276 份文档：8 index、258 detail、3 detail_unavailable、1 capability、6 pricing；其当时解析状态为 225 parsed、35 unrecognized、3 unavailable。自动登记当前 API 池 generation、Gemini Decision 和 Gemini Embedding 共 4 条 route，拒绝、跳过、失败均为 0；之后新增的智谱多 API ID 身份规则和最新解析结果见本文件顶部续接点。
- `已验证` 前一阶段快照的价格 coverage 为 OpenAI 54/108、Anthropic 4/4、Google 37/47、Alibaba 23/34、智谱 5/6、DeepSeek 2/2、xAI 7/7、Mistral 11/55。该次安全 loader 回读确认 4 条 binding 的价格状态均为 parsed，来源 URL/SHA-256 均存在于当时快照。route 字段覆盖仍有 source-only/unknown，tokenizer 保持 unknown。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_ui -q`：65 项通过。相关 parser、store、CLI 和测试的 `py_compile` 通过。随后 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,682 项通过、9 项 Windows 能力跳过，退出码 0（162.656 秒）。本阶段没有改翻译流水线调用行为，因此没有重跑 mock E2E。
- `已验证` 最终 `git diff --check` 通过；本阶段涉及的 6 份入口/状态文档共核对 896 个本地 Markdown 文件目标，缺失 0。
- `安全/边界` 同步仅获取固定第一方 HTTPS 页面并更新公开目录缓存和非秘密 binding；未读取 API Key/Credential Manager、未访问 Provider endpoint，未改 API profile、职责、grant 或凭据。公开价目不能证明第三方 endpoint 的上游模型映射、账户折扣、账单或服务可用性。
- `范围/续接` 本阶段覆盖的是八家固定官方来源、索引当前可枚举的 263 个模型及 parser 明确支持的字段，不等于互联网中所有主流提供商或所有公开字段都已结构化。35 个详情未识别、3 个详情不可用；未解析内容仍留在带 URL/时间/SHA-256 的官方快照中。后续按新增实际 route、明确的供应商清单和高价值字段扩展 parser；优先核验 tokenizer artifact 和当前 route 的 source-only/unknown 字段。修正后可幂等重跑同步；不要删除现有公开快照与 v4 binding。

## 2026-11-29 阿里云与智谱公开价格结构化

- `基线/范围` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`；工作区原有跨模块未提交修改保留。本增量只改 `official_model_catalog.py`、其定向测试和模型目录状态文档；没有改 API profile、职责、grant、凭据或生产 Provider 请求。
- `已实现` Alibaba Model Studio 增加固定官方价格 URL。HTML parser 限制在实际表格内，忽略 script/style，按明确模型首列与价格列解析精确 ID/已验证别名；重复内容去重、不同表头分别保留。智谱价格 Markdown 解析同样要求精确型号行及带价格单位的列。表格都原样保存 `schedule + columns + rows`；原始页面继续存 URL/time/SHA-256，UI 和 binding v4 可携带原结构。
- `已验证` 同代理隔离 route 刷新从当前官网获取八家索引、Qwen/GLM 详情及两家价目，共 12 文档。Qwen `qwen3.8-max` identity/detail 验证通过，价格 4 表/9 行；GLM `glm-5.3` identity/detail 验证通过，价格 1 表/1 行；两者价格 coverage 均 parsed 且含来源 SHA。真实阿里价格页约 1.46 MiB，小于 2 MiB 单页限制。
- `已验证` 正式命令（代理与网络操作在同一 PowerShell 调用）：`.venv\Scripts\python.exe scripts\configure_api_pool.py --sync-public-model-catalog --all-model-details`。返回 263 模型、275 文档：8 index、257 detail、4 detail_unavailable、1 capability、5 pricing；详情 224 parsed、35 unrecognized、4 unavailable。当前配置池 4 route 自动登记，拒绝/跳过/失败均为 0。
- `已验证` `load_catalog_cache()` + `load_public_model_bindings()` 安全回读确认 263 模型/275 文档，Qwen 和 GLM 价格分别解析为 4/9 与 1/1；4 条当前池 binding 的逐条来源 URL/SHA 全能在同一快照中找到。仅读取校验后的非秘密 route 字段，不读 Key/Credential Manager、不请求 Provider endpoint。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog -q`：32 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,681 项通过、9 项 Windows 能力跳过（167.309 秒）；`.venv\Scripts\python.exe -m py_compile official_model_catalog.py scripts\configure_api_pool.py tests\test_official_model_catalog.py` 通过。
- `限制/续接` 官方价格只说明上游页面当前公开表，不证明代理 endpoint 的转发身份、地域、账号层级、折扣或账单。阿里 HTML/智谱 Markdown parser 若遇格式变化会返回无结构表并保留 source-only 原文；其它厂商价格、未解析属性、tokenizer artifact、真实 provider 可用性与生产部署仍待按 provider × route × field 矩阵继续处理。最终 `git diff --check` 通过，README 新开发记录链接指向本节标题。

## 2026-11-29 Alibaba 与智谱官方目录 adapter

以下数据记录智谱分组 API ID 解析实施前的阶段快照；当前身份规则见本文顶部续接点。

- `已实现` `official_model_catalog.py` 将固定第一方来源扩展为八家。Alibaba Model Studio 目录只收录 Qwen/Tongyi 自有文本模型；详情页必须明确声明 `模型调用 ID` 才核验身份。智谱从 `llms.txt` 提取模型文档，详情页须有唯一且与链接一致的 API `model` ID；没有明确 ID 的模型不具备登记资格。
- `已实现` Qwen parser 读取型号/说明、快照别名、上下文和无冲突输入输出限制；不同模式值冲突时不推断。GLM parser 读取显式请求 ID、上下文、最大输出、输入模态、官方 API 协议名、能力列表和 reasoning effort。Alibaba/智谱公开原文进入同一 URL/time/SHA-256 快照；智谱价格页目前保留为 source-only，Qwen 当前详情的价格 coverage 为 unknown。
- `已验证` Windows Clash 代理下隔离刷新 2 个合成 route，使用真实官方 Qwen `qwen3.8-max` 和 GLM `glm-5.3` 文档：2/2 matched、身份核验、detail parsed；Qwen context/output `1,000,000/131,072`，GLM `1,000,000/128,000`。GLM 解析出文本输入、OpenAI Chat Completion/Response 与 Anthropic Message 协议、能力列表及 `reasoning_effort: low, high, max`。共取回八份索引、两个详情和一份智谱价目来源，11 文档；结果写入并清理隔离临时目录。
- `已验证` 当前 API 池 `scripts/configure_api_pool.py --sync-public-model-catalog --dry-run` 真实刷新后 4/4 route 可登记、0 跳过；结束清理临时目录，没有更改 profile、持久目录快照或登记库，也没有读取凭据或访问 Provider endpoint。
- `已验证` `.venv\\Scripts\\python.exe -m unittest tests.test_official_model_catalog -q`：31 项通过。fixture 覆盖官方页面字段、协议表表头过滤、`reasoning_effort`、价格 source-only、歧义值和缺少 API ID；后续全目录实刷和整仓验证结果见本节以下记录。
- `已验证` 隔离临时目录的八来源 `include_all_model_details=True` 实时刷新成功：8 index、259 detail、2 detail_unavailable、1 capability、4 pricing，共 274 份文档；索引列出 263 个模型，详情状态为 226 parsed、35 unrecognized、2 unavailable。模型数按来源为 OpenAI 108、Anthropic 4、Google 47、Alibaba 34、智谱 6、DeepSeek 2、xAI 7、Mistral 55。两条目标 probe route 均匹配且 parsed；刷新期间缓存只写临时目录并于进程结束清理。
- `已验证` 完成整仓测试后，在同一 PowerShell 调用注入 Clash 代理执行正式 `.venv\\Scripts\\python.exe scripts\\configure_api_pool.py --sync-public-model-catalog --all-model-details`：263 模型、274 文档；本次实时快照为 225 parsed、35 unrecognized、3 unavailable。当前 API 池 generation 2、Decision 1、Embedding 1 共登记 4 条，拒绝/跳过/失败 0；命令无 Provider endpoint 请求或凭据读取。
- `已验证` 用 `load_catalog_cache()` 和 `load_public_model_bindings()` 安全回读正式快照：8 index、258 detail、3 detail_unavailable、1 capability、4 pricing；模型按来源为 OpenAI 108、Anthropic 4、Google 47、Alibaba 34、智谱 6、DeepSeek 2、xAI 7、Mistral 55。4 条 binding 的官方 provider/model ID 与当前 route 一致，每条 source URL/SHA-256 都能在对应 provider 的快照中找到。当前快照中 Qwen `qwen3.8-max` 与 GLM `glm-5.3` 均 identity verified、detail parsed；各自 context/output 是 `1,000,000/131,072` 与 `1,000,000/128,000`，价格 coverage 分别 unknown/source-only。
- `已验证` `.venv\\Scripts\\python.exe -m py_compile official_model_catalog.py scripts\\configure_api_pool.py tests\\test_official_model_catalog.py` 通过；`.venv\\Scripts\\python.exe scripts\\run_unit_tests.py`：1,680 项运行、9 项 Windows 能力跳过、0 失败（164.675 秒）。全量单测之前的目录定向测试为 31 项通过。
- `阶段与边界` provider adapter、身份规则、route 刷新、全目录抓取、当前 API 池正式登记均已验证。公开模型信息只覆盖八家固定官方来源及索引链接；35 项未识别、3 项不可用，完整源页保留不等于每个字段已结构化。tokenizer、第三方上游映射、未知/未列字段继续保持未验证。文档修改后的 `git diff --check` 通过。方案和完成标准见[模型与 API 配置方案](model-provider-configuration-plan.md#2026-11-29-alibaba-与智谱官方来源扩展)。

## 2026-11-29 六家官方模型目录全详情抓取

- `基线` Windows checkout 为 `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，本地领先 origin 3 个提交；工作树已有 API、CLI、Gemini、评测、测试及文档混合修改。本增量只触及模型目录抓取、CLI、针对性测试和相关状态文档。
- `已实现` `--sync-public-model-catalog --all-model-details` 从六个固定第一方索引枚举并抓取全部唯一详情链接；默认 route-only 同步继续保持原来的请求量。全量详情分批处理，限制为 3 个并发、12 页一批、每页 2 MiB、256 份文档和 128 MiB 缓存。404/410 和详情页被拒绝的跨主机跳转保存成 `detail_unavailable` 快照元数据；跳转目标不被请求，未解析或不可用详情不具备 route 登记资格。索引、价格和普通 route 刷新中的跨主机跳转，以及其它抓取/验证错误中止并保留旧快照。CLI 失败信息显示固定适配器的安全诊断，不显示响应正文或凭据。
- `已实现` CLI 支持 `--dry-run` 与 `--all-model-details` 任意顺序组合。dry-run 用临时目录，汇报模型详情状态及文档种类，不持久化缓存和登记库；正式全量模式仍只登记已配置 route 中身份明确、详情解析成功、类型匹配且满足专用 route 限制的模型。
- `已验证` 2026-11-29 本地代理下对当前 profile 的安全非秘密 route reader 执行真实 `refresh_catalog_routes(..., include_all_model_details=True)`，刷新成功并写入 profile 相邻缓存：6 index、220 detail、1 detail_unavailable、1 capability、3 pricing，共 231 文档；223 模型的详情状态为 218 parsed、4 unrecognized、1 unavailable。随后匹配当前 4 条 route，4/4 `eligible`；从该快照运行现有幂等登记器，登记 4、跳过/失败 0。
- `已验证` 随后通过真实 Windows route-only CLI 命令完成六索引、当前 route 详情与适用资料刷新并自动登记 4/4。快速刷新后安全回读仍为 223 个模型和 231 份文档，4 条 public binding 的每个 source hash 都存在于缓存；profile 和凭据未改，未访问 Provider endpoint。
- `已验证` 真实全目录 CLI dry-run 刷新六家共 223 个模型、231 份文档，当前四条 route 均可登记；临时目录清理且未写持久目录缓存和登记库。随后正式 `--sync-public-model-catalog --all-model-details` 成功：6 index、219 detail、2 detail_unavailable、1 capability、3 pricing，共 231 文档；223 模型状态为 217 parsed、4 unrecognized、2 unavailable；当前 4/4 自动登记成功，拒绝、跳过、失败均为 0。
- `已验证` 正式快照复核有 2 条 generation capability、4 条 public binding；4 条 binding 的所有来源 hash 均存在于 231 文档缓存。不可用详情分别是 HTTP 404 和受阻的跨主机跳转；跳转目标没有被请求。没有读取 Credential Manager/Key、调用 Provider endpoint 或修改 API profile/职责/grant；当前同步入口只写公开缓存与登记 sidecar。
- `已验证` 针对性 `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_model_capability_ui -q`：47 项通过；相关 Python 文件 `py_compile` 与目标文件 `git diff --check` 通过。回归覆盖跨主机跳转详情在全目录模式隔离留痕并继续、普通目录/route 跳转仍拒绝、缓存回滚、参数/dry-run 语义、失败诊断、route 精确登记，以及 Google 详情页精确 ID 交叉验证。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,678 项运行、9 项 Windows 能力跳过、0 失败（164.669 秒）。在不重新下载文档的情况下重载已校验的 231 文档快照，当前代码将 223 个模型解析为 220 parsed、1 unrecognized、2 unavailable；新增规则仅接受索引 ID、官方详情 URL slug、页面 H2 ID 与页面内精确代码全部一致的 Google 页面。3 个 Deep Research/Antigravity 详情因此通过解析；Lyria 页面因显式 Model code 与目录 ID 冲突仍被隔离。
- `已验证` Windows keyboard TTY 对四条生成协议分别执行模型目录读取、请求模型选择/保存和一次固定合成生成 loopback 请求：Chat Completions、Responses、Anthropic Messages、Google Gemini Interactions 均通过。Gemini Decision 1 与 Embedding 2 的专用 TUI/loopback smoke 已在本检查点前通过。以上只证明本地 mock 合约与交互路径，不证明真实 Provider 兼容、质量或账号可用性；本增量未重跑 mock E2E。
- `范围/后续` 六家第一方目录当前索引共枚举 223 个模型，不代表全网全部主流提供商。完整详情原文按 URL、时间和 SHA-256 保存；1 个 Google 页面因身份冲突未解析、2 个详情不可用，source-only/unknown 仍表示待结构化或证据缺失。快速 route-only 刷新保留仍列于索引中的其它模型详情、能力页和未刷新的价目页；索引已移除项会被清理。后续依据明确的主流厂商集合和高价值字段覆盖矩阵扩展，不把有限第一方 adapter 宣称为互联网穷尽。

## 2026-11-29 官方模型目录自动同步 CLI

- `已实现` `scripts/configure_api_pool.py --sync-public-model-catalog` 安全读取 API profile 的非秘密 route 元数据，刷新固定六家第一方公开来源和当前已配置 route 的匹配详情，再自动登记身份、详情与类型均通过校验的 generation、Decision、Embedding route。登记复用现有 capability/public binding store，保持 API/协议/model/endpoint 指纹绑定，并保留已有非空能力值和 tokenizer。
- `已实现` `--sync-public-model-catalog --dry-run` 也执行官方来源刷新，但使用进程结束即清理的临时目录；不写持久目录缓存或登记库。默认同步更新 profile 相邻公开目录缓存及适用登记文件；没有读取 Credential Manager/Key、调用 Provider endpoint 或修改 API profile、职责、grant、凭据。
- `已验证` Clash 代理端口 `127.0.0.1:7897` 可用。在同一次 PowerShell 调用设置代理后，dry-run 从固定第一方来源刷新成功，匹配当前 4 条 route，4 条可登记、0 跳过；临时目录清理后 profile 和登记库没有变化。
- `已验证` 默认同步刷新后自动登记 4 条，跳过 0、失败 0。缓存有 6 份官方索引、4 份匹配详情和 2 份定价文档。安全 loader 复核 2/2 generation capability、2/2 generation public binding、2/2 专用 binding；同步前后 API profile SHA-256 相同。登记只更新公开目录缓存及非秘密模型登记，不向 route endpoint 发请求。
- `已验证` 登记函数不要求交互确认；单测证明同一批资料连续同步两次仍保持 1 条 generation capability、3 条 public binding，并且不读取任何交互输入。命令级测试覆盖无提示同步与 dry-run 临时刷新；既有用例覆盖身份不明、详情解析失败、类型不匹配、字段保留和旧 registry 兼容。
- `已验证` `.venv\Scripts\python.exe -m py_compile scripts\configure_api_pool.py tests\test_model_capability_ui.py` 通过；`.venv\Scripts\python.exe -m unittest tests.test_model_capability_ui tests.test_official_model_catalog tests.test_public_model_binding_store -q`：55 项通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,672 项运行、9 项 Windows 能力跳过、0 失败（162.032 秒）。mock E2E 不涉及此公开目录 CLI，本增量未运行。
- `范围/风险` 六家官方来源只代表当前固定 adapter；抓取匹配模型的完整源页面和哈希，结构化字段仍限于 parser 支持集合。未覆盖的主流厂商、非当前 route 的全部模型详情和 source-only/unknown 字段仍待按厂商 × route × field 清单扩展。公开资料不能认证第三方 endpoint 的真实上游映射、能力、价格或可用性。多文件登记不是跨文件事务；失败可重跑补齐，保留 v4 登记和目录快照，不做降级删除。

## 2026-11-29 公开模型价格结构化与 v4 登记

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`。工作树原有 API、CLI、Gemini、评测、测试和文档混合修改均保留；本次只增加公开目录价目解析、binding 兼容层、TUI 预览、对应测试及状态记录。
- `已实现` `official_model_catalog.py` 为 OpenAI 解析精确模型 ID 对应的 Standard/Batch/Flex/Fast 表格；为 Google 解析精确型号章节内 Standard/Batch/Flex/Priority 的 Free/Paid 表。保存 `schedule + columns + rows` 单元格原文，保留服务层、上下文层、缓存/模态/工具项目及生效日期；价格 coverage 只有存在型号专属表格记录且引用 pricing 文档 SHA-256 时才为 `parsed`。没有唯一型号表格的供应商继续 source-only/unknown。
- `已实现` `public_model_binding_store.py` 新写 v4，模型数据严格校验价目表维数、字符串长度、列数和行数；v1/v2/v3 读取时填入空价目表，v1-v3 的字段覆盖证据仍保留。TUI 批量确认前展示价目来源 URL、抓取时间、SHA-256 和最多六条记录；单 route 详情最多展示 24 条。价目原文仍保留在 profile 相邻的官方目录缓存。
- `已验证` 检查本机代理端口后，在同一 PowerShell 调用注入 Clash 代理并真实刷新官方来源：六家固定索引、4 条匹配详情和 OpenAI/Google 两份价格页共 12/12 获取成功；缓存时间 `2026-11-29T06:31:26+00:00`，四条 route 全部精确匹配、detail parsed，价目表数为 `4/4/1/2` 且均 parsed。随后 Windows line-mode `/api-capabilities` 使用该哈希校验缓存完成 4 route 批量预览/确认，登记 4、拒绝/跳过/失败 0。安全 loader 回读 registry v4 四条记录，价格 coverage 均 parsed 且各有一份来源 SHA-256。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_ui -q`：53 项通过；fixture 覆盖 OpenAI 精确 ID 与多档表、Google 各 schedule/免费和付费层/未来生效日期、旧 v1-v3 迁移、字段来源哈希、畸形表拒绝和 TUI 摘要。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,670 项运行、9 项 Windows 能力跳过、0 失败。受影响 Python 文件 `py_compile` 通过；最终文档修改后的 `git diff --check` 另行复核。
- `安全与边界` 公开目录刷新只向固定第一方 HTTPS 来源发送无认证 GET，不携带 Key；TUI 导入随后仅使用本机缓存。没有读取 Credential Manager 或请求 Provider，未改 API profile/职责/授权。TUI 只写非秘密公开登记库。公开上游价格不能证明中转端点的映射、折扣、账户 tier 或账单。缓存价格可能过期；继续使用前应主动刷新官方目录并复核来源时间。当前只有 OpenAI 和 Google 当前 route 价目进入结构化记录；其它 provider、所有未配置模型详情、parser 未识别的公开字段及 tokenizer 不因此视为完成。此次未重跑 mock E2E；以前的 E2E 结果只作为对应历史快照。
- `回退/续接` v4 文件保留已登记价格和来源证据；旧代码不能写回降低 schema。若解析器需调整，修改代码后从官方缓存重新预览并登记；不要删除或降级用户的 v4 binding。下一步按真实新增/未匹配 route 和明确的厂商验收集合扩展 parser，而不是宣称全网穷尽。

## 2026-11-29 公开模型资料字段覆盖与实池登记

- `基线` Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `3d38478334d6dbe37a98ab792fa904efb51c35b5`，本地领先 origin 3 个提交。工作树包含既有 API、CLI、Gemini、评测、测试和文档混合修改；本增量仅维护模型目录相关实现及状态文档，不暂存、提交、重置或清理。
- `已实现` `official_model_catalog.py` 增加 parser 字段覆盖计算与摘要；`public_model_binding_store.py` 升级新写 registry 为 v3，并继续读取 v1/v2。旧记录没有字段证据时迁移为 `unknown`；校验要求非未知状态引用已保存来源 SHA-256、`parsed` 字段对应模型值。没有充分官方证据时不把缺字段写为 `not-published`。
- `已实现` `scripts/configure_api_pool.py` 的 `/api-capabilities` 将覆盖状态加入 route 详情、批量登记预览和已有 binding 显示。覆盖状态以 parser 已知字段为范围；完整官方文档继续按来源 URL、时间、SHA-256 保留。tokenizer 未由模型名或上下文数字推断。
- `已验证` 首次登记时 Windows API 池有 2 generation、1 Decision、1 Embedding route。line-mode TUI 复用本机先前通过代理刷新并校验 hash 的 12 文档目录缓存，预览后输入确认并将 4 条 route 全部登记；拒绝、跳过、失败均为 0。安全回读确认 public binding registry v3 有 4 条、generation capability registry 有 2 条，profile 与凭据未改、未读取 Key/Credential Manager、未请求模型 Provider。首次登记时各 route `parsed/source-only/unknown` 数为 OpenAI generation `12/3/1`、Gemini generation `8/6/2`、Decision `9/5/2`、Embedding `11/6/2`。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_ui tests.test_windows_api_pool_tui_smoke -q`：62 项通过；受影响 Python 文件 `py_compile` 通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,666 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 loopback mock E2E 通过、0 失败。负向夹具中的内容过滤和段落错配输出为预期测试结果。
- `已修正/验证` 未解析字段的来源状态不再扫描整份厂商索引，以免把其他型号的描述计入当前 route；现在只检查型号详情页和专用能力页。合成回归验证了 Google embedding 详情未声明 context、但全局索引另一个型号声明 context 时，结果为 `unknown` 且无误关联来源哈希。当前本地 12 文档快照重算后的 `parsed/source-only/not-published/unknown` 数为 OpenAI generation `12/3/0/1`、Gemini generation `8/4/0/4`、Decision `9/3/0/4`、Embedding `11/3/0/5`。`gemini-3.6-flash` 官方缓存页明确输入上限 `1,048,576`、输出上限 `65,536`，没有单独的 context 声明；不把输入上限当作 context。
- `已验证` 字段来源修正后的定向 `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_store tests.test_model_capability_ui`：72 项通过；受影响文件 `py_compile` 与目标文件 `git diff --check` 通过。整仓单测和 mock E2E 是修正前结果，本次未重跑。
- `已验证` 随后从 `/api-capabilities` 使用本机缓存全池预览并确认登记，4 条成功、拒绝/跳过/失败均为 0。安全 loader 回读 4 条 public binding、2 条 generation capability，binding 覆盖数与当前缓存重算一致；K5 helper 返回 `API_DIAG_TOKENIZER_UNKNOWN`。未刷新网络、读取凭据、修改 API profile 或请求 Provider。
- `范围/剩余风险` 当前配置池 4 条 route 均可精确匹配；这不证明六个 adapter 覆盖所有“主流”provider，也不抓取 provider 下每个未配置模型的详情。字段状态只对已知字段给出分类，定价/其它资料未全部结构化；`not-published` 尚未由本轮证据触发，tokenizer 仍未知。官方资料不能证明第三方 endpoint 实际转发、服务可用、账户权限、价格或译文质量。
- `后续` 根据真实 API 池新增或未匹配的非秘密 model ID 决定 adapter 扩展；先明确来源/字段验收集合，再为每个新增字段补 fixture、provenance、版本兼容与刷新失败保护。全流程继续沿用预览/确认登记、未知不推断、旧快照可恢复的边界。
- `关键文件` [官方目录解析与覆盖](../../../official_model_catalog.py)、[binding v3 store](../../../public_model_binding_store.py)、[API capability TUI](../../../scripts/configure_api_pool.py)、[目录测试](../../../tests/test_official_model_catalog.py)、[store 测试](../../../tests/test_public_model_binding_store.py)、[UI 测试](../../../tests/test_model_capability_ui.py)、[实施方案](model-provider-configuration-plan.md#2026-11-29-公开模型资料字段覆盖与实池登记)。

## 2026-11-29 Mistral Embedding 能力字段与登记契约

- `当前检查点` 从六来源目录刷新继续；当前 Windows API 池仍没有 Mistral route。工作区是已有混合未提交修改，本增量只改目录解析、公开 binding、API capability TUI、相关测试及状态文档。
- `已实现` `official_model_catalog.py` 为精确匹配 `codestral-embed` route 加入固定 Mistral 官方能力页，作为独立 `capability` 来源快照保存。能力页只结构化最大输出维度；embedding binding 可以最小值 unknown、最大值有值，但最大值缺失或范围无效会拒绝写入。OpenAI-compatible 专用 embedding route 可绑定非 Google 官方来源；Google GenAI 仍限制 Google 来源。
- `已验证` 代理下隔离刷新 route `codestral-embed`：六份索引、一个详情、一个能力页，共 8 份文档；结果 `matched`、身份核验、detail `parsed`，最大维度 3072，最小值 unknown。官方同页写有默认 1536，却在示例返回 1553；解析器标记 `conflicting_default`，不把 1536 存成推荐值，来源 URL/hash 保留在 binding。隔离目录清理后，没有改动实际 API profile、用户目录缓存、registry、凭据或 Provider。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_ui -q`：47 项通过，包含能力页精确身份、冲突默认值、未知最小维度持久化、无最大值拒绝、Mistral TUI 导入和不读取凭据。
- `已验证` Windows keyboard TTY `tests\run_windows_api_pool_tui_smoke.py --profile-catalog-scan` 使用隔离 synthetic profile 和本机公开目录缓存完成全池预览、一次确认与登记：generation、Decision、Embedding 共登记 3 条，拒绝/跳过/失败均为 0；runner 复核 profile/cache 字节不变，且无网络请求或凭据读取。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,664 项通过、9 项 Windows 能力跳过、0 失败（163.926 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 loopback mock E2E 通过、0 失败（215.362 秒，runner 退出码 0）；负向 fixture 的拦截和段落错配日志为预期输出。
- `已验证` 相关 Python 文件 `py_compile`、`git diff --check` 通过；README 与 `docs/` 的本地 Markdown 文件目标检查为 1,225 个引用、缺失 0。此次新增方案与开发记录的标题锚点已单独检查。mock 和官方文档解析不验证第三方 endpoint 的实际映射、账户权限或 Provider 请求。
- `后续边界` 当前 API 池没有 Mistral route，因此实际池未登记 Codestral Embed。本次仅为一个公开模型增加一个能力来源；最小维度保持未知，页面内部冲突的默认值不结构化。总体仍只有六家有限 adapter，不等于覆盖全部主流模型或全部公开信息；价格、其它 Mistral 字段、未匹配厂商与 tokenizer 仍待按 route × field 矩阵扩展。

## 2026-11-29 xAI Mistral 来源扩展与实际池刷新

- `当前检查点` 初次隔离扫描失败的原因是 Mistral 部分索引条目缺少或提供空 model ID；之前一度误报为越域重定向。实现现跳过不可核验的空身份条目，并继续对冲突身份失败关闭。实池刷新复跑成功。
- `已实现` `official_model_catalog.py` 固定来源扩展为六家。xAI 解析第一方 Markdown 模型索引/详情；Mistral 使用 `docs.mistral.ai` 的 HTML `/models` 索引，并通过匹配详情 URL 的显式 `modelIds` 与 `aliases` 记录构造候选项。厂商命名空间按来源隔离，避免相同后缀跨来源误配；无身份记录、空 ID、detail 身份冲突均不登记。
- `已验证` PowerShell 同一调用注入 Clash 代理后，隔离临时目录实时执行 `refresh_catalog_routes()`：xAI generation、Mistral generation、Mistral embedding 三条合成 route 均 `matched`、`identity_verified=True`、`detail_status=parsed`。Mistral 官方索引计数：82 个唯一模型详情路径、65 条含身份记录、55 条有可用显式 ID、27 条无可用 ID 跳过；这些页面不会以 slug 自动推断 ID。
- `已验证` 通过 `load_api_profile_routes()`、`load_api_profile_dedicated_model_routes()` 读取当前池（2 generation、2 dedicated），以同一代理执行实际全池 refresh：4/4 `matched`、4/4 `parsed`，provider 计数 OpenAI 1、Google 3；缓存 12 文档（6 index、4 detail、2 pricing）。仅写 profile 相邻 `official-model-catalog.json`。安全读取并交叉核对 store 后，当前 2 条 generation capability、2 条 generation public binding、2 条 dedicated binding 与最新官方身份均一致；没有改写登记库或 API profile，也没有读取凭据或请求 Provider。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog -q`：23 项通过，覆盖 xAI/Mistral 显式 ID、别名、类型、命名空间隔离、缺失 ID 和详情身份冲突。真实网络扫描只确认目录页面访问和公开身份解析，不证明第三方 endpoint 映射、账户可用性或模型质量。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_model_capability_ui tests.test_public_model_binding_store tests.test_api_pool_diagnostics tests.test_windows_api_pool_tui_smoke -q`：95 项通过。Windows keyboard TTY `tests\run_windows_api_pool_tui_smoke.py --profile-catalog-scan` 在 PTY 下完成 generation、Decision、Embedding 合成 route 扫描和一次批量确认，3 登记、0 拒绝/跳过/失败；runner 检查 profile/cache 不变和无凭据读取。非 PTY 首次运行遇 EOF，不计为通过。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,660 项通过、9 项 Windows 能力跳过、0 失败（168.063 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 loopback mock E2E 通过、0 失败（222.245 秒，退出码 0）；负向 fixture 中 content-filter、段落错配和服务错误日志均由测试场景预期触发。
- `已验证` 相关文件 `py_compile` 和 `git diff --check` 通过；README、方案、项目状态、路线图、开发记录及 handoff 共检查 864 个本地链接文件目标，缺失 0；本次新增的方案/开发记录标题锚点定向检查通过。未检查其余历史链接的 GFM 锚点。
- `限制/下一步` Mistral 当前只解析索引 ID、按需详情的名称/简介/context 与有限类型；不会获取全部 55 个详情页，价格与其它未识别字段仍 source-only。六家来源不等于全部主流厂商；下一阶段按当前 route × field 覆盖矩阵和可确认的 provider 范围扩展。缓存上限为 73 文档/32 MiB，单次最多 64 routes。

## 2026-11-29 全池批量登记与字段覆盖补充

- `历史验证` 下方 91 项/1,656 项测试和 856 个链接的结果对应本节当时的代码快照；本次增量的最新验证见顶部“xAI/Mistral 来源扩展与实际池刷新”。

- `已实现` `public_model_binding_store.py` registry v2 可登记 generation route 的公开来源绑定，保留官方 ID/别名及 index/detail/pricing 文档 URL、抓取时间和 SHA-256；旧 v1 读取时规范化，显式写入时升级。生命周期校验与目录 parser 对齐，支持 `shutdown`。
- `已实现` `/api-capabilities` 扫描结果支持“预览后一次确认批量登记”及单 route 登记。generation capability 与 public binding、专用 route binding 均幂等更新；两个 generation sidecar 分别原子写入，异常时可重跑恢复。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_public_model_binding_store tests.test_model_capability_ui tests.test_api_pool_diagnostics tests.test_official_model_catalog tests.test_windows_api_pool_tui_smoke -q`：91 项通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,656 项运行、9 项 Windows 能力跳过、0 失败（164.082 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（213.995 秒）；输出中的 content-filter 和段落对齐异常是预期负向 fixture。
- `已验证` Windows keyboard TTY `tests\run_windows_api_pool_tui_smoke.py --profile-catalog-scan` 在隔离合成 profile 中一次确认登记 generation、Decision、Embedding 三类 route，3 成功、0 拒绝/跳过/失败；检查 profile/cache 字节稳定、无凭据读取和无网络。随后正式 `scripts\configure_api_pool.py --manage-capabilities --line-mode` 使用当前本地目录缓存，全池预览并一次确认登记 4 条 route，4 成功、0 拒绝/跳过/失败。安全 loader 复核 2 条 generation capability、2 条 generation public binding、2 条专用 binding；未读取凭据、未修改 API profile、未联网、未请求 Provider。
- `已修复` 新 public binding store 的生命周期集合先前未接受 catalog parser 已支持的 `shutdown`，会使此类 generation 登记失败；现与 parser 状态对齐，新增持久化回归。实现见[登记 store](../../../public_model_binding_store.py)和[store 测试](../../../tests/test_public_model_binding_store.py)。
- `已验证` 受影响 Python 文件 `py_compile`、`git diff --check` 通过；README 与 5 份活动 Markdown 共检查 856 个本地链接目标，缺失 0。链接检查只校验文件目标，不验证标题锚点。
- `限制/下一步` 当前只有四家固定第一方 adapter；价格及部分字段仍为哈希保护的原文快照，Tokenizer 仍未知。下一阶段确认主流厂商验收集合后扩展 adapter，并按模型字段补齐解析覆盖；官方上游资料不证明中转 endpoint 的实际映射或服务能力。

## 2026-11-29 官方目录重试与定价来源覆盖

- `历史快照` 本节记录 xAI/Mistral 接入前的四来源、71 文档上限和当时缓存计数；当前状态见本文顶部。
- `已实现` `official_model_catalog.py` 为 OpenAI、Anthropic、Google 配置官方定价 Markdown 来源；DeepSeek 模型与价格同页。全池扫描会抓取每条精确匹配 route 的唯一详情页；一次最多处理 64 条 route，缓存硬上限为 71 份文档和 32 MiB。超限或抓取失败时保留旧快照；详情格式不识别时仍保存原文并标记 `unrecognized`。解析后的 route metadata 带有匹配 provider 的索引、详情和价格页 URL、抓取时间及 SHA-256；价格全文仍按 source-only 保存，未做统一价目猜测。
- `已实现` 固定官方主机上的公开 GET 对 TLS/连接中断、超时和临时 HTTP 状态最多尝试三次，退避分别为 0.2 秒和 0.4 秒；永久 HTTP 错误、响应主机校验失败及越域重定向不重试。每次仍不带 Authorization、Cookie、API Key 或凭据引用。
- `已验证` 代理端口 7897 可达；通过 Clash 对 7 个固定官方索引/定价 URL 分别请求，7/7 返回 HTTP 200。随后使用 `load_api_profile_routes()` 与 `load_api_profile_dedicated_model_routes()` 读取当前池非秘密 route，并真实刷新 profile 相邻的官方目录缓存：4 条 route 全部精确匹配且 4 份详情均解析，缓存为 4 index、4 detail、2 pricing（共 10 份）。之后通过正式 `/api-capabilities` line-mode 缓存导入逐条确认 4 条 route；CLI 汇总为登记 4、拒绝 0、跳过 0、失败 0。安全 loader 复核 2 条 generation capability 与 2 条 dedicated binding 均精确匹配当前 route。API profile、职责和授权未改；未访问 Credential Manager 或调用 Provider。
- `已验证` 36 项定向回归通过，包含 6 个匹配模型均抓取详情、缓存预算超限不覆盖旧快照、临时连接/HTTP 503 后成功、HTTP 404 和拒绝重定向不重试。Windows PTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --profile-catalog-scan` 使用隔离缓存跑通三类 route 的匹配和登记，登记 3、拒绝 0、跳过 0、失败 0；profile/cache 字节不变、无凭据读取和网络请求。`.venv\Scripts\python.exe -m py_compile official_model_catalog.py tests\test_official_model_catalog.py` 通过。
- `已验证` 当前工作树 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,653 项运行、9 项 Windows 能力跳过、0 失败（162.860 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项本地 mock E2E 通过（212.365 秒，退出码 0）。E2E 中 content-filter 和段落对齐错误来自预期负向 fixture。
- `限制/下一步` 官方价格页目前完整保存在缓存，并由 TUI 展示来源 URL/hash，但价格未写入 capability/binding registry，也未结构化成按模型、token 类别、批处理/服务层级、生效日期等区分的计价表。当前 adapter 范围只覆盖四家固定来源；公开资料仍不能认证第三方 endpoint 的实际模型映射、计费或可用性。下一阶段建立实际 API 池的 provider × model × field 覆盖矩阵。

## 2026-11-29 DeepSeek 官方目录适配

- `历史快照` 本节记录 xAI/Mistral 接入前的来源和验证结果；当前基线见本文顶部。
- `已实现` `official_model_catalog.py` 增加固定 HTTPS 主机 `api-docs.deepseek.com` 的第一方目录适配，读取官方 pricing Markdown 表格中的公开模型 ID、版本、上下文、最大输出和支持特性；只接受可解析且唯一的模型表结构，结构变化时失败关闭。明确列出的旧模型名按 `documented alias` 精确匹配，不按名称相似度猜测。
- `已验证` 通过本机 Clash 代理抓取 DeepSeek 官方公开 Markdown，并在隔离临时目录对合成 route 完成精确匹配；结果解析到 `deepseek-flash`、context `1000000`、max output `384000`，max input 保持未知。没有改写实际 API profile、其目录缓存或 registry，也未读取凭据或请求 Provider。
- `已验证` DeepSeek adapter 加入后，通过 `load_api_profile_routes()` 与 `load_api_profile_dedicated_model_routes()` 安全读取当前配置的 4 条非秘密 route，并用四家官方索引及匹配详情完成刷新；4/4 状态为 `matched`，详情均为 `parsed`，快照共 8 份文档。配置所有者随后在 Windows `/api-capabilities` TUI 中逐条确认登记。
- `已验证` DeepSeek 页面原文以 URL、抓取时间和 SHA-256 保存在目录快照中；价格仍仅保留在原始 Markdown，没有结构化价格字段。相关解析、失败关闭、别名及持久化测试见本次验证记录。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --profile-catalog-scan`：Windows keyboard TTY 从隔离缓存扫描并逐条确认 generation、Decision、Embedding 三类 synthetic route；结果 `Windows API profile route catalog scan TUI smoke passed.`，profile/cache 字节不变、无凭据读取和无外网请求。
- `验证` `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_model_capability_ui tests.test_public_model_binding_store -q`：33 项通过；4 个受影响 Python 文件 `py_compile` 通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,650 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（222.048 秒，退出码 0）。E2E 输出中的 safety-filter 和段落数量异常来自预期负向 fixture。
- `验证` 文档补丁后 `git diff --check` 通过；README 及 5 份活动方案/状态/交接文档共检查 843 个本地链接目标，缺失 0。该检查验证文件目标，不校验标题锚点。测试没有访问真实 Provider；E2E HTTP 仅访问本机 loopback。
- `边界/下一步` 当前共有 4 个第一方索引源；这不是全部主流供应商或全部公开资料覆盖。当前池 4/4 匹配、详情解析并已逐条登记。后续按安全扫描出现的未匹配 provider/model ID 扩展来源，不自动更改 profile、职责、授权或凭据。

## 2026-11-29 实际 API 池公开资料登记与 K5 续接

- `历史快照` 本节是前次实际池/K5 检查；当前 route 数与官方匹配结果见本文顶部。K5 tokenizer 状态尚未在本轮重新运行诊断。
- `已验证` Windows 配置池通过安全非秘密 route reader 读取到 2 条 generation route 和 2 条专用 route。经 Clash 代理刷新 OpenAI、Anthropic、Google Gemini 官方索引及匹配详情后，4 条 route 均精确匹配且详情解析成功；配置所有者在 TUI 中逐条确认登记。
- `已验证` 用正式 store loader 复核到 2 条 generation capability 记录和 2 条 Decision/Embedding public binding。登记只写 profile 相邻的能力、公开绑定与目录缓存文件；未改 API profile、职责、授权或凭据，没有读取 Key/Credential Manager，也没有发送 Provider 请求。文档不记录 route/model/endpoint 值。
- `已验证` `load_api_profile_knowledge_capability()` 仍返回 `API_DIAG_TOKENIZER_UNKNOWN`；诊断同时提示 profile schema 旧于当前版本。前者说明公开目录登记没有解决 tokenizer 匹配，后者未触发自动迁移。没有运行 `/knowledge-plan`，没有读取 bundle marker 或书籍正文。
- `验证` 本地安全读取计数为 `generation_routes=2`、`dedicated_routes=2`、`generation_capability_records=2`、`dedicated_public_bindings=2`；能力 helper 返回 `API_DIAG_TOKENIZER_UNKNOWN`。本轮未改代码，故未重复整仓测试；目录/UI 实现的定向、整仓及 mock E2E 结果见上方[全池目录实现记录](#2026-11-29-api-池全路由公开模型扫描与缓存失败保护)。
- `限制/下一步` 最新实际池登记覆盖 OpenAI、Anthropic、Google Gemini、DeepSeek 四家来源；4 条当前 route 已逐条登记。详情页抓取和字段解析有明确上限，这不是“全网全部主流模型及全部公开信息”的覆盖。K5 仍须先取得与实际 generation route 精确匹配的 tokenizer artifact/hash，再核验 context/output，通过 helper 达到 `CAPABILITY_READY` 后才运行 `/knowledge-plan`。未经证据不得补值、迁移 profile 或调用 Provider。

## 2026-11-29 API 池全路由公开模型扫描与缓存失败保护

- `历史快照` 本节记录全 route 扫描初版的五份详情页上限；当前覆盖范围、缓存预算与验证见本文件顶部“官方目录重试与定价来源覆盖”。
- `已实现` Windows `/api-capabilities` 使用安全 route reader 读取已校验的生成、Decision、Embedding route 请求模型 ID，对最多 64 条 route 一次执行官方索引匹配。目录请求只访问固定第一方 HTTPS 文档主机，不读取或发送 API 凭据。
- `已实现` 单次快照最多保存 9 份文档：4 家厂商索引及最多 5 个唯一匹配详情页。超出详情上限的 route 仍可精确按索引匹配，但详情保持 `index only`，可逐 route 单独刷新。详情请求失败会让本次刷新失败，旧缓存不被替换；界面可在用户确认后改用旧缓存。`expected_kind` 类型和模型类型均经校验。
- `已实现` 全池扫描后可选逐条审阅并登记全部已核验的精确匹配 route。每条独立输入 `yes`；generation 写入 capability registry，Decision/Embedding 写入专用 binding store。已有 generation 值保留；若公开 max input/output 超出既有 context，则跳过冲突字段并提示。详情不足、身份/类型不符和歧义匹配不导入；每条独立原子保存，中断后可重扫续办。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_model_capability_ui -q`：25 项通过；相关 Python `py_compile` 通过。新增回归验证单 route/全 route 详情抓取失败均保留旧缓存、拒绝非法 route descriptor、三类 route 分库登记，以及既有 context 与公开限制冲突时安全跳过。
- `已验证` Windows keyboard TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --profile-catalog-scan`：隔离缓存扫描合成 generation、Decision、Embedding route，三条均精确匹配且详情解析成功；逐条确认后分别写入 generation registry 与两个专用 binding。profile/cache 字节稳定、无凭据读取、无外网请求。
- `已验证` 当前 API profile 经安全非秘密 route reader 扫描到 4 条 route（2 条生成、1 条 Decision、1 条 Embedding），四家官方目录索引均精确匹配，4 份详情均解析成功；8 份文档已写入官方目录缓存。配置所有者在 TUI 中逐条确认后，正式 store loader 复核到 2 条 generation capability 和 2 条专用 public binding；按 route/provider/protocol/model/endpoint 指纹交叉核对，4/4 route 均已有精确登记。没有读取凭据或发送 Provider 请求。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,647 项运行、9 项 Windows 能力跳过、0 失败（159.031 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（211.285 秒）。E2E 请求仅到本机 loopback；其中 content-filter 与段落对齐异常来自预期负向 fixture。
- `已验证` 受影响 Python `py_compile`、`git diff --check` 与六份相关 Markdown 的 834 个本地文件链接目标检查通过。没有启动应用或访问真实 Provider。
- `边界` 当前官方来源为 OpenAI、Anthropic、Google Gemini、DeepSeek；扫描不是全网资料枚举，每次最多抓五份唯一详情，超出项须逐 route 补抓。当前 API 池四条 route 已由四家来源重扫并登记；后续新 route 仍按精确匹配结果扩展来源。逐条审阅确认仍是登记条件。官方模型 ID 匹配不能证明中转渠道的实际转发身份。结构化字段仅是解析器支持的子集，Tokenizer 仍为 unknown。

## 2026-11-29 Gemini Decision 与 Embedding 公开模型资料登记 Windows TTY

- `已实现` `api_pool_diagnostics.py` 增加安全的专用 route reader，只返回已校验的 Decision/Embedding provider、protocol、model、endpoint 和来源分类；Google SDK route 使用固定 Google API 主机作为 endpoint 身份，OpenAI-compatible embedding 使用 profile 中已校验的 base URL。
- `已实现` 新增 `public_model_binding_store.py` 与 `public-model-bindings.json`，将 Decision/Embedding 官方公开字段与专用 route 精确绑定。记录包含 provider、protocol、请求模型 ID、endpoint SHA-256、官方模型 ID、匹配依据、详情 URL、抓取时间与详情正文 SHA-256。Decision `max_output_tokens=0` 可以准确保存；该登记不写入 generation-only `model-capabilities.json`。
- `已实现` `/api-capabilities` 的 route 选择器可选择 `@decision` 和 `@embedding`。用户明确选择 refresh/cache 后查看官方匹配、模型类型、来源及字段，并输入 `yes` 才登记；支持只移除当前 route 资料。profile、凭据、数据授权和生成 tokenizer/capability 都不受影响。
- `已验证` `.venv\Scripts\python.exe -m py_compile public_model_binding_store.py api_pool_diagnostics.py scripts\configure_api_pool.py tests\test_public_model_binding_store.py tests\test_api_pool_diagnostics.py tests\test_model_capability_ui.py tests\run_windows_api_pool_tui_smoke.py tests\test_windows_api_pool_tui_smoke.py`：通过。`.venv\Scripts\python.exe -m unittest tests.test_public_model_binding_store tests.test_api_pool_diagnostics tests.test_model_capability_ui tests.test_windows_api_pool_tui_smoke -q`：64 项通过。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --decision-catalog-import`：Windows keyboard TTY 精确导入 D1 `max_input=262144`、`max_output=0`；`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --embedding-catalog-import`：Windows keyboard TTY 导入 E2 `max_input=8192`、输出维度 `128–3072`、推荐 `768/1536/3072`。两个 smoke 均检查 profile/cache/generation registry 字节稳定、无凭据读取和无凭据内容进入 public binding registry；均未发网络请求。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,639 项通过、9 项 Windows 能力跳过，退出码 0（183.479 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项本地 mock E2E 通过，退出码 0（254.728 秒）。负向 fixture 的 content-filter 和段落对齐错误日志属于预期输出；HTTP 均访问 runner 启动的 loopback mock。
- `已验证` 本阶段 `git diff --check` 与更新文档的本地 Markdown 链接目标检查通过。没有读取用户实际 API profile、密钥或 Credential Manager，没有发真实 Provider 请求。
- `范围` TTY 使用隔离 synthetic profile 与哈希校验过的本地 Google Markdown cache，证明 Windows 路由选择、资料解析、确认和持久化交互；不证明实时目录刷新、用户真实 route 映射、Google endpoint 可用性、tokenizer 或服务商能力。
- `当前断点` D1/E2 专用资料登记已接入。官方来源仍限 OpenAI、Anthropic、Google，逐次抓取三家索引与所选模型详情；全量主流厂商/全部字段结构化、批量登记和缓存历史治理未完成。K5 generation route 仍须精确 tokenizer/context/output 能力后才能运行本地预算预检。

## 2026-11-29 官方模型目录缓存导入 Windows 键盘 TTY

- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --catalog-import`：通过 Windows keyboard TTY 从隔离缓存匹配 `gpt-4.1`，展示公开字段和来源，确认后写入唯一 registry 记录；context/input/output 和逐字段来源符合 fixture，tokenizer 保持 unknown。API profile 与缓存字节不变，未读凭据、未发网络请求。
- `已验证` `.venv\Scripts\python.exe -m py_compile tests\run_windows_api_pool_tui_smoke.py tests\test_windows_api_pool_tui_smoke.py` 通过；`.venv\Scripts\python.exe -m unittest tests.test_windows_api_pool_tui_smoke tests.test_model_capability_ui tests.test_official_model_catalog -q`：28 项通过。
- `边界` 这是缓存数据下的交互与持久化验证，不是官方站点实时抓取或真实 API route 验证。来源范围和专用 Google Decision/Embedding 绑定缺口见[当前项目状态](project-status.md#2026-11-29-官方公开模型目录匹配)及[模型/API 配置方案](model-provider-configuration-plan.md#2026-11-29-公开模型信息覆盖范围补充)。

## 2026-11-29 官方模型目录自动匹配与 Windows 命令行验证

- `已实现` `/api-capabilities` 可无凭据刷新 OpenAI、Anthropic、Google Gemini 官方 Markdown 模型索引，并为所选模型抓取详情页。请求模型 ID 只按官方 ID、官方明确列出的别名、`models/{id}` 或已知厂商命名空间后缀精确匹配；不做模糊匹配，含歧义或无匹配时不导入。界面先展示来源、字段和缺项，操作者输入 `yes` 后才登记。
- `已实现` 完整公开 Markdown 快照存入 profile 同目录 `official-model-catalog.json`，含 URL、抓取时间和 SHA-256；缓存只允许固定 HTTPS 主机和同主机重定向，限制单页/缓存大小和文档数。刷新失败时可由操作者选择最近一次有效缓存。此路径不读取 Credential Manager/API Key，也不修改 API profile。
- `已实现` capability registry v4 为 `context_window_tokens`、`max_input_tokens`、`max_output_tokens` 分别保留字段级来源和核对日期；公开信息仅补空字段，不覆盖现存值。Tokenizer 保持 `unknown`，官方模型与中转渠道中的实际型号映射仍须人工核对。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_model_capability_store tests.test_model_capability_ui`：39 项通过；`.venv\Scripts\python.exe -m py_compile official_model_catalog.py model_capability_store.py scripts\configure_api_pool.py tests\test_official_model_catalog.py tests\test_model_capability_ui.py`：通过。测试覆盖公开 GET 不带认证头、URL/重定向限制、精确和别名匹配、缓存校验、逐字段来源、旧 registry 兼容、确认后导入、保留既有字段，以及 Windows line-mode CLI 子进程对 profile/cache 字节稳定性的检查。`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --capabilities` keyboard TTY 手动登记路径通过，使用合成 profile/内存凭据且 profile 字节不变；公开目录导入的 TTY 交互尚未单独演练。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,629 项通过、9 项 Windows 能力跳过，退出码 0（182.284 秒）。该整仓结果覆盖目录功能新增测试和现有跨模块回归。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：mock E2E 7 项通过，退出码 0（247.693 秒）；runner 使用本机 loopback。负向 fixture 产生的 content-filter 与段落对齐错误是预期日志，不是 runner 失败。
- `已验证` 通过本机 Clash 代理对三家官方目录及四个选中模型详情进行无凭据抓取与解析；每次快照为三份厂商索引和一份所选详情，且只存入隔离临时目录。Decision 1 精确匹配为 `gemini-decision-1`，文档给出 `max_input=262144`、`max_output=0`，未提供本项目所需的 context window；Embedding 2 精确匹配为 `gemini-embedding-2`，给出 `max_input=8192`、维度 `128–3072`；GPT-6.2 Astra 为 `context=1050000`、`max_input=922000`、`max_output=128000`；Claude Sonnet 5.5 为 `context=1000000`、`max_output=128000`，max input 未公开。数值按本次所抓官方文档快照解析，不代表第三方 endpoint 的运行时行为。
- `限制` 索引覆盖与详情页字段取决于官方公开文档；当前仅缓存所支持厂商索引及本次选中型号的详情，不遍历所有详情页或第三方服务。公开资料不能证明中转渠道的模型身份、可用性、费用、配额或 tokenizer；未识别字段继续未知。

## 2026-11-29 模型目录限制字段发现

- `历史快照` 本节只说明 API 池 endpoint 自述目录解析完成时的状态；官方公开目录独立刷新与自动匹配见本文顶部当前阶段。
- `已实现` 已确认的 API 池模型目录响应可按协议解析精确模型项的显式 `context window`、`max input` 和 `max output` 字段。Google Interactions/Anthropic 的 input limit 与 context window 分开保存，不将二者混为一谈；OpenAI-compatible 目录也仅读取明确命名的字段。数值必须是正整数；布尔值、字符串、范围外值或同义字段冲突均按未知处理。
- `已实现` 用户已显式确认目录请求并选择模型后，向导显示该精确模型项中的限制；未知字段显示未知，并明确目录响应不认证上游模型身份、不推断 tokenizer、不写入知识 route 能力登记。目录列表/选择和 API profile 行为保持兼容。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe -q`：39 项通过；覆盖精确 ID 绑定、三协议数据形状、缺失/类型错误/冲突限制及 UI 不虚构 tokenizer 的提示。`git diff --check -- api_pool_probe.py scripts/configure_api_pool.py tests/test_api_pool_probe.py` 通过。测试使用本机 loopback/synthetic 数据，没有访问真实 Provider。
- `限制` 这是读取用户所选 endpoint 目录返回内容，不是对上游公开模型目录的独立查询；常见 OpenAI-compatible 目录可能只提供模型 ID。未获取或匹配 tokenizer，也未将发现值持久化为带逐字段来源的 capability 记录。因此 `/knowledge-plan` 仍要求现有精确 registry 中具有有效 tokenizer、context、output；没有证据时保持失败关闭。不得按 request model ID 推导 tokenizer 或上下文。

## 2026-11-29 Gemini Decision 与 Embedding saved-binding TTY 复验

- `已验证` Windows keyboard TTY Gemini Decision 1 saved-binding probe：一次 SDK 请求只发到本机 loopback，确认请求含 Noul、Choice、Score 三类 typed question；合成 usage 为 37 input tokens 和兼容性遥测 7 cached tokens。profile 字节不变，凭据为隔离的 synthetic 值。
- `已验证` Windows keyboard TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-decision-probe-429`：loopback 返回 HTTP 429 后，向导显示 `rate_limited` / HTTP 429；runner 确认无重试、无 fallback，profile 字节不变且 synthetic credentials 隔离。
- `已验证` Windows keyboard TTY Gemini Embedding 2 saved-binding probe：先对同一 synthetic 输入调用 `countTokens`，返回 8 tokens 后再调用 embedding，返回 768 维向量；两次请求均只发到本机 loopback，profile 字节不变，凭据为隔离的 synthetic 值。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_model_capability_store tests.test_model_capability_ui tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_translation_decision_shadow tests.test_tm_decision_trial tests.test_embedding_provider_unit tests.test_gemini_embedding_batch tests.test_tm_embedding_trial tests.test_knowledge_extraction_plan tests.test_translator_cli -q`：526 项通过、1 项 Windows 能力跳过。
- `续验` `.venv\Scripts\python.exe -m unittest tests.test_windows_api_pool_tui_smoke tests.test_api_pool_probe tests.test_api_pool -q`：186 项通过、无跳过；覆盖 TTY scenario dispatch、probe 分类和 API profile 行为。
- `边界` 这些 TTY probe 使用 smoke runner 提供的 synthetic profile、凭据和 loopback endpoint；没有读取用户真实 API 池或 Credential Manager，没有访问 Google endpoint、书籍内容或已审核 TM。它们只验证配置到 SDK 请求的本地契约，不证明真实服务兼容、实际质量收益或账单。
- `当前断点` Gemini 两个专用接口及四种通用生成协议的本地 Windows 配置/请求路径已有回归；K5 知识 route 仍因缺少精确能力 registry 命中而为 `API_DIAG_CAPABILITY_UNKNOWN`。继续路径见[API capability 向导恢复记录](#2026-11-29-api-capability-向导恢复提示)。

## 2026-11-29 API capability 向导恢复提示

- `已实现` `/api-capabilities` 在编辑前说明能力登记按 API、协议、模型和 endpoint 精确绑定；API 池配置完成不代表 tokenizer/context/output 已知。向导列出 `/knowledge-plan` 所需的匹配 tokenizer、context window、最大输出和资料来源，并说明无法核实时保留未知。
- `安全边界` 提示确认该流程只保存非秘密能力声明，不读取 Key、不查询 Provider、不修改 API profile；现有 registry schema、unknown 失败关闭和运行时路由均未改变。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_model_capability_ui tests.test_model_capability_store tests.test_api_pool_diagnostics tests.test_knowledge_extraction_plan -q`：76 项通过；Windows keyboard TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --capabilities`：`PASS`，临时 profile 字节不变，能力 registry 仅写 synthetic 记录。首次无 TTY 运行因 stdin EOF 未保存；改在交互 PTY 重跑通过。`git diff --check` 通过。
- `未完成` 用户的知识 route 仍需提供可核验的精确能力来源和 tokenizer/context/output 值；本轮没有登记这些值、读取真实 profile/凭据、运行 `/knowledge-plan` 或发 Provider 请求。

## 2026-11-29 K5 知识 route 能力登记复核

- `已核实` 用户已说明 API 池配置完成。通过 `load_api_profile_knowledge_capability()` 的非密钥本地路径复核时，知识职责 route 可解析，但精确的 model capability registry 绑定仍不存在；只输出受控诊断码 `API_DIAG_CAPABILITY_UNKNOWN`。未读取 Credential Manager/API Key、未联网，也未输出模型、endpoint 或 tokenizer 路径。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_model_capability_ui tests.test_api_pool_diagnostics tests.test_knowledge_extraction_plan tests.test_translator_cli -q`：193 项通过、1 项平台能力跳过。Windows interactive TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --capabilities`：`PASS`；统一 CLI 在临时 profile/内存凭据下登记 synthetic capability，profile 字节不变，registry 无 credential reference/Key。该 smoke 需要交互 TTY；首次非 TTY 运行在输入处 EOF、未保存，随后 PTY 复跑通过。
- `已验证` 2026-11-29 随后对同一工作树运行 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,615 项通过、9 项 Windows 能力跳过，退出码 0；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过，退出码 0（240.301 秒）。E2E 的 content-filter/段落错配异常来自负向 fixture，HTTP 均访问 runner 启动的本机 loopback。
- `未验证` 因 tokenizer、context window 和 max output 未能由精确登记核验，本轮没有运行 `/knowledge-plan`，也没有读取 bundle marker 或章节正文。
- `下一步` 在统一入口 `/api` 通过 `/api-capabilities` 选择实际分配给 `KNOWLEDGE_MODEL`（若未单独分配则按现有 fallback 规则）的 API，依据配置者可追溯资料登记匹配的本地 tokenizer 与 context/output 限额；不得从模型名称或 API 池已配置这一事实推断。保存后重新运行安全能力检查，再执行本地 `/knowledge-plan` 预检。
- `未验证` synthetic TTY registry 记录只验证向导保存边界，不对应用户实际知识模型能力；真实 endpoint、调用额度、账单或项目文本处理授权仍未验证。候选生成/审核仍须单独满足用途、接收方与费用门槛。

## 2026-11-29 Google Interactions xhigh 与 Windows TTY 复验

- `依据` Google Interactions API reference 的 `ThinkingLevel` 列出 `MINIMAL`、`LOW`、`MEDIUM`、`HIGH`、`XHIGH`；官方 thinking guide 按模型列支持值，只有部分型号支持 `xhigh`。见[官方 API reference](https://ai.google.dev/api/interactions) 与[thinking guide](https://ai.google.dev/gemini-api/docs/thinking)。
- `已实现` `api_protocols.py` 在序列化前校验 Google 原生 `thinking_level` 枚举；`model_capability_store.py` 对登记值使用相同的五值并集。内部 `extra_high` 仅在 route 精确匹配 `supported` 能力记录后才映射为登记值；其余 unknown/unsupported/不匹配路径仍省略参数。决策与嵌入专用请求不使用该字段。
- `已验证` 定向命令 `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_model_capability_store tests.test_model_reasoning_runtime tests.test_model_capability_ui tests.test_api_pool_reasoning_intents -q`：67 项通过。Windows keyboard TTY `.venv\Scripts\python.exe tests\run_windows_reasoning_tui_smoke.py --protocol google-interactions`：`PASS`；从隔离配置向导保存 profile、设置 `INITIAL_MODEL=extra_high`、登记 synthetic `xhigh` capability，并验证支持分支与 unknown 分支的 loopback payload。
- `边界` TTY route/model/key 均为临时 synthetic 数据，Credential Manager 引用和 profile 由 runner 清理。测试不证明任一真实 Google 模型或转发端点支持 `xhigh`；没有读取用户 API 池、凭据或作品，也没有发真实 Provider 请求。用户已说明真实 API 池已配置；知识预算预检仍需知识 route 的精确 tokenizer/context/output 能力登记。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,615 项通过、9 项 Windows 能力跳过，退出码 0（173.826 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：mock E2E 7 项通过、退出码 0（241.215 秒）；`.venv\Scripts\python.exe -m py_compile api_protocols.py model_capability_store.py tests\test_api_protocols.py tests\test_model_capability_store.py tests\test_model_reasoning_runtime.py tests\run_windows_reasoning_tui_smoke.py` 与 `git diff --check` 通过。E2E 负向 fixture 的 content-filter 与段落数异常为预期日志，请求均访问本机 loopback。
- `下一步` 从 K5 knowledge capability checkpoint 继续，先为实际知识 route 核对 capability registry，再运行本地预算预检。真实 Provider 与质量收益需另外授权和验收。

## 2026-11-28 K5 知识预算预检能力门禁

- `已核实` 用户已说明 API 池配置完成。本轮仅通过 `load_api_profile_knowledge_capability()` 的非密钥诊断路径检查知识职责：本地 profile 可解析且知识 route 存在，但没有匹配的 model capability registry 记录，结果为 `API_DIAG_CAPABILITY_UNKNOWN`。未读取 Credential Manager/API Key、未联网，也未输出 route 或凭据字段。
- `已核实` 试点的 SourceArchive、RAWs_AI 与外部人读版根目录存在，SourceArchive 下有两个 bundle-set marker；未读取 marker 内容、未选定或验证当前 bundle，也未读取章节原文。能力缺失时不继续真实数据预算预检。
- `已实现` 增加回归，保证要求 registered capability 时解析失败会在调用全书 bundle planner 前停止；异常对 CLI 仅输出类型，不泄露内部诊断或配置字段。
- `已实现` `/knowledge-plan` 在能力缺失时于交互表单和子进程之前停止，并提示用户检查 `/api` 与 `/api-capabilities`；输出只含受控诊断码，不含 route、endpoint 或 tokenizer 路径。相关 CLI 回归断言未提示输入、未启动 runner 且显示恢复入口。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_plan -q`：12 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,610 项通过、9 项 Windows 能力跳过；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过（216.859 秒，runner 退出码 0）；预检 CLI `--help` 与 `git diff --check` 通过。测试数据为 synthetic；所有 HTTP 仅访问本机 mock，不调用真实 Provider。
- `下一步` 在统一入口 `/api` 为实际知识 route 精确登记来源可追溯的 tokenizer、context window 与 max output；然后 `/knowledge-plan` 对当前 verified bundle 做本地预算预检。能力登记、预检均不等于真实端点/价格/预算已验证；候选生成仍须另行核对用途授权、请求上限与费用。

## 2026-11-28 R8c-5 Windows TTY 与四协议组合验证

- `已验证` Windows keyboard TTY runner 对每种生成协议分别创建临时 API profile，显式保存 `INITIAL_MODEL=high`，登记隔离的 supported 能力并通过本机 loopback 发送真实 runtime 请求；Chat Completions、Responses、Anthropic Messages、Google Interactions 分别验证 `reasoning_effort`、`reasoning.effort`、`output_config.effort`、`generation_config.thinking_level`。再把同一路由能力改为 unknown，确认请求省略原生推理字段。
- `已验证` 四个独立命令均通过：`.venv\Scripts\python.exe tests\run_windows_reasoning_tui_smoke.py --protocol openai-compatible-chat`、`--protocol openai-responses`、`--protocol anthropic-messages`、`--protocol google-interactions`。Runner 使用临时 `LOCALAPPDATA` 和 synthetic Credential Manager 引用，确认 profile schema/职责意图、能力 registry、无明文 Key、发送后 profile 字节不变，并在结束时清理临时数据。
- `已验证` 定向回归 `.venv\Scripts\python.exe -m unittest tests.test_model_reasoning_runtime tests.test_api_pool_reasoning_intents tests.test_api_pool_runtime tests.test_api_protocols tests.test_pipeline_contracts -q`：242 项通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,609 项运行、退出码 0；mock E2E `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过、退出码 0。Runner 与 runtime 测试 `py_compile` 通过。
- `边界` 这组 TTY composite 未调用真实 Provider，也未读取用户 API profile、Key 或 Credential Manager。loopback 证明本地配置至请求构造契约，不证明真实 endpoint 接受原生推理字段/值或提升翻译质量。拒绝授权等路径由既有配置测试覆盖，并非本 composite 的 TTY 覆盖。
- `状态` R8c 本地验收完成；真实服务兼容性、Ubuntu TTY/Secret Service 及生产使用和质量收益仍待独立授权与验收。

## 2026-11-28 R8c-4 职责推理意图精确运行时映射

- `已实现` 已保存 profile v15 的非秘密职责意图随 API runtime 环境传递；子进程读取前核对 profile SHA-256，profile 在激活后变化则拒绝使用旧配置。旧 profile 与未配置意图保持默认行为。
- `已实现` 共享 runtime helper 在生成请求前仅按实际 route 的 `provider_id + endpoint_sha256 + protocol + request_model_id` 查询 capability registry。仅 `supported`、协议字段精确一致且证据等级为 `documentation`、`local_contract_test` 或 `endpoint_test` 时，才把职责意图对应的 native value 传入 serializer；配置者自述、unknown、unsupported、未映射、registry 无效或任一身份不匹配均省略字段。fallback 每次用自身 route 独立查询。Gemini Decision 1/Embedding 2 专用请求不经过此生成逻辑。
- `已实现` 推理意图已接入翻译、标注、普通/复杂校对、反思、润色、返工、终审，以及独立的知识抽取、全书批次综合与知识审核请求。Chat Completions 经 SDK `extra_body` 传字段，其余三协议走既有 `native_reasoning_effort` 参数；知识运行身份/请求哈希包含有效生成选项，并在每次请求前检查 profile/能力结果未变。没有新增推理失败重试或改变 fallback 条件。
- `已验证` 定向回归 `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_unit tests.test_knowledge_ai_review tests.test_model_reasoning_runtime tests.test_api_pool_reasoning_intents tests.test_api_pool_runtime tests.test_api_pool tests.test_api_protocols tests.test_pipeline_contracts -q`：443 项通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,609 项运行、退出码 0；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、退出码 0。受影响文件 `py_compile` 与 `git diff --check` 通过。
- `边界` Windows keyboard TTY 已单独验证 profile v15 的意图录入/保存/回读（R8c-3 记录）；本阶段尚未做一次性 TTY + registry + 四协议生成 composite smoke。真实 API 池未读取，未访问真实 Provider。
- `下一步` R8c-5 在 Windows keyboard TTY 下完成 profile/registry 精确能力与 unknown 默认分支到四协议 loopback request 的组合验收；随后按最终 checkout 复跑整仓单测与 mock E2E。真实 Provider 参数支持仍需独立授权与预算。
- `边界` registry 来源及 evidence 等级是配置者声明并经本地 schema 校验；文档或 loopback 不证明真实中转 endpoint 接受该字段。没有读取真实 API profile/Key/凭据，没有发外部 Provider 请求。

## 2026-11-28 R8c-3 API 职责推理意图配置

- `已实现` `api_pool_store.py` 将新 profile schema 升至 v15，增加按已分配职责保存的内部推理意图。v1–v14 仍可读取；既有 profile 的普通编辑不自动升级。新配置写入空意图对象，只有 `/api` 已保存池管理中的显式职责意图操作并确认后才升级 v15。v15 普通编辑保留仍已分配的意图。
- `已实现` `scripts/configure_api_pool.py` 增加逐职责 Light/Medium/High/Extra High 选择、取消和二次确认；提示该值不是厂商原生参数，当前阶段不会改变请求。`tests/test_api_pool_reasoning_intents.py` 覆盖旧 schema 读取、v15 往返、普通编辑不升级、显式升级、无效字段前置拒绝、取消不写入和凭据写入失败原状态保留。
- `已验证` Windows keyboard TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-reasoning-intents` 从隔离统一入口新建 synthetic profile，设置 `INITIAL_MODEL=high`，重新打开操作并回读高亮，确认其余职责仍 unset；profile 为 v15、Key 未明文落盘、临时 synthetic Credential Manager 引用清理，无能力 registry 或 endpoint 请求。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_reasoning_intents tests.test_api_pool tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_api_protocols tests.test_pipeline_contracts tests.test_translator_cli tests.test_windows_api_pool_tui_smoke -q`：556 项运行、1 项 Windows 能力跳过、0 失败。`py_compile` 覆盖 `api_pool_store.py`、`scripts\configure_api_pool.py` 和相关测试文件，通过。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,598 项运行、9 项 Windows 能力跳过、0 失败（168.762 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（230.432 秒，runner 退出码 0）；mock HTTP 仅访问本机 loopback。负向 pipeline fixture 输出的 content-filter 与段落不匹配异常为预期测试日志。
- `限制` 没有读取用户真实 profile、Key 或 Credential Manager 项，没有发送 Provider 请求。内部意图仍未接生产 runtime。
- `下一步` R8c-4 实现 registry 与实际 primary/fallback route 的精确 join；缺能力/证据/匹配时不传 native effort。R8c-5 再完成四协议键盘 TTY loopback 全链路。

## 2026-11-28 R8c-2 推理能力登记

- `已实现` `model_capability_store.py` 写入 registry v2，能力身份按 `provider_id + endpoint_sha256 + protocol + request_model_id` 精确匹配。新增 reasoning unknown/supported/unsupported、协议 native field、Light/Medium/High/Extra High 映射及 evidence claim。v1 保持只读兼容；显式保存时升级到 v2，并为旧记录补入 unknown reasoning。
- `已实现` API capability 向导可登记该模型的状态、原生值和证据等级；全 record 来源类型/引用/日期仍由现有字段保存。supported/unsupported 必须同时具备资料来源、引用、日期及非 unknown evidence claim。diagnostics 仅显示状态/evidence claim，不暴露映射、引用或路径。
- `安全边界` 向导只处理所选、已验证的非秘密 route；不访问 Credential Manager/Key、不联网、不修改 profile。资料和 evidence claim 由配置者提供，系统不认证；未登记能力始终 unknown。Gemini Decision 1 与 Embedding 2 是专用 API，不接受本登记中的文本生成 reasoning 字段。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_model_capability_store tests.test_model_capability_ui tests.test_api_pool_diagnostics -q`：62 项通过；最终强化后 `.venv\Scripts\python.exe -m unittest tests.test_model_capability_store tests.test_model_capability_ui tests.test_api_pool_diagnostics tests.test_api_protocols -q`：82 项通过。覆盖 v1 读取/v2 显式升级、四元组匹配、协议字段、证据/秘密拒绝、写入失败保留旧 registry、line-mode 无凭据/不改 profile。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,589 项运行、9 项 Windows 能力跳过、0 失败（171.679 秒）。此整仓结果先于最后新增的一项原子写失败断言；该断言已在上述最终 82 项定向回归中通过。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（227.878 秒，退出码 0）。负向 fixture 的内容拦截和段落不匹配输出为预期；HTTP 仅访问 `127.0.0.1`。此次 E2E 发生在最后新增的纯 store 测试之前，生产代码未再变化。
- `未验证` 本轮没有 Windows keyboard TTY；line-mode 仅使用隔离 synthetic profile。未读取用户 profile/Key、未访问 Credential Manager 或真实 Provider。serializer 仍未接 runtime；endpoint 实际支持和值域未知。
- `下一步` R8c-3 为职责加入可选内部推理 intent，并实现明确的 API profile 升级/兼容；不得自动迁移旧 profile 或启用 registry 中的配置声明。其后才按 route 精确映射并做 Windows TTY loopback。

## 2026-11-28 R8c-1 四协议原生推理字段

- `实现` `api_protocols.build_generation_request()` 接受可选 `native_reasoning_effort`：Chat Completions 输出 `reasoning_effort`，Responses 输出 `reasoning.effort`，Anthropic Messages 合并 `output_config.effort`，Google Interactions 输出 `generation_config.thinking_level`。它只接受短 ASCII 标识符；该参数是端点/模型专属原生值，不是四档内部意图。
- `兼容` 不传值时生成 payload 保持原样。`pipeline.UnifiedAgent` 未传该参数，API profile v14、模型能力 registry v1 和 Windows 向导没有改变；当前生产路线不会因本改动增加推理配置。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols -q`：20 项通过；`.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_pipeline_contracts tests.test_api_pool -q`：343 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,583 项运行、9 项 Windows 能力跳过、0 失败（166.083 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：mock E2E 7 项通过、0 失败（226.121 秒，退出码 0）。E2E 负向 pipeline fixture 会输出内容拦截和段落不匹配异常，均为预期测试日志；HTTP 仅访问本机 loopback。独立缓存目录下 Python `py_compile` 与 `git diff --check` 均通过。
- `未验证` 本轮未运行 Windows TTY；未读取已保存 API 池/凭据、未连接任何真实 endpoint。loopback 不证明模型/中转站支持该参数或具体值。
- `下一步` R8c-2 在非秘密能力 registry 中按 provider、endpoint digest、protocol、model ID 登记原生能力与证据；R8c-3 才为职责增加显式内部意图配置；R8c-4 接 runtime 精确匹配，未知时省略而不是猜测。阶段与验收标准见[模型/API 配置方案](model-provider-configuration-plan.md#2026-11-28-r8c-分阶段实施计划与-r8c-1-状态)。

## 2026-11-28 Gemini Embedding 2 自定义维度

- `已实现` 统一校验器按 Google 模型页的 128–3072 整数范围校验 Gemini Embedding 2 输出维度；向导仍提供 API 默认和 3072/1536/768 快捷档，并支持自定义值。profile v9、embedding identity 和旧数据格式不变；同步请求、saved-binding probe 与异步 Batch 共用该范围校验。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit tests.test_api_pool tests.test_api_pool_probe tests.test_gemini_embedding_batch -q`：218 项通过。自定义 1024 维通过向导、profile 保存/回读、SDK loopback 同步请求、synthetic probe 及异步 batch 请求；127、3073、浮点和布尔维度被拒绝。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,581 项运行、9 项 Windows 能力跳过、0 失败（166.310 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 mock E2E 通过、0 失败（227.083 秒，退出码 0）。E2E 负向 fixture 的内容过滤与段落错配输出是预期日志，HTTP 仅访问本机 loopback。相关 Python `py_compile` 与 `git diff --check` 通过。
- `边界` loopback 仅验证本机请求构造、配置往返和响应维度，不访问 Google、不证明任意维度质量/性能/价格，也不切换活动索引。

## 2026-11-28 Gemini Decision 1 probe 遥测标签续验

- `已修复` Windows `/api` probe 将 cached-token 显示标成未列入当前公开 API 契约的可选兼容字段；不会将其表述为已验证的 Google usage/cache 能力，也不推算费用或改变 Decisions 请求、D1 排名和 fallback。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_gemini_decision_observation tests.test_pipeline_contracts -q`：373 项通过（39.891 秒）；相关 Python `py_compile` 与 `git diff --check` 通过。Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-decision-probe` 经本机 loopback 显示 37 input / 7 fixture cached tokens 和 Noul/Choice/Score 响应，saved profile 字节不变、synthetic credential 隔离。
- `边界` TTY 数值来自本机 fixture，不是 Google 服务端缓存命中、真实用量或费用；没有调用 Google endpoint、读取用户凭据或发送项目内容。本轮未重跑整仓单测或翻译 mock E2E；无 TTY 的首次尝试因 stdin EOF 退出，不计入通过结果。

## 2026-11-28 Gemini Decision 缓存/批处理能力边界复核

- `已核对` Google [Decisions API guide](https://ai.google.dev/gemini-api/docs/decisions-api)与官方 Codelab 将多问题单请求作为核心模式，示例 usage 列 `total_input_tokens` / `total_output_tokens`，没有列出 `total_cached_tokens`；Google [pricing page](https://ai.google.dev/gemini-api/docs/pricing)列明 Decisions 不支持 Batch API、context caching unavailable。若兼容端点额外返回同名字段，项目仅按未验证的兼容性遥测处理。多项 Noul/Choice/Score 共用同一 query 请求是当前已实现的合并边界；跨 query 组合仍需独立质量、隔离和恢复实验。
- `已核对` Google [Gemini Embeddings guide](https://ai.google.dev/gemini-api/docs/embeddings)中的 `task: search result | query: ...` 检索前缀与当前 query encoder 一致；`gemini-embedding-2` 的 token 限制及 `countTokens` fail-closed 预检与本地 adapter 一致。项目没有媒体资产/授权契约，仍只实施文本路径。
- `已验证` 当前工作树最近一次完整回归：定向 Decision/Embedding trial/evaluator 150 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1,579 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py` 为 7 项本机 mock E2E 通过、0 失败。Python `py_compile` 与 `git diff --check` 通过。此轮仅同步文档，没有运行时或协议变更。
- `未验证` 没有真实 Google endpoint、项目材料、账号账单、服务端缓存用量或真实延迟/质量测量；E2E 只访问本机 loopback。

## 2026-11-28 Gemini API 与 Windows 回归复验

- `已核对` 当前 Windows 环境安装 `google-genai 3.6.1`，`requirements.txt` 允许 `google-genai>=3.2,<4`。Decision、Embedding 与 Google probe client 均显式设置 `api_version="v1beta"`；现有 SDK loopback/协议测试锁定 `/v1beta/decisions`、`/v1beta/models/...:countTokens` 和 `batchEmbedContents`。普通 Gemini Interactions 生成仍是独立协议，默认 `/v1/interactions`；此次没有改协议或生产路由。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool tests.test_api_pool_runtime tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_embedding_provider_unit tests.test_translator_cli -q`：412 项运行、1 项 Windows 能力跳过、0 失败。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,579 项运行、9 项 Windows 能力跳过、0 失败（163.558 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（219.002 秒，退出码 0）；负向 fixture 的内容拦截、段落错配等日志为预期输出，HTTP 请求只到本机 loopback。
- `未验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe-google` 在 TTY 接受阶段遇到本机已保存 API 池提示并因 stdin EOF 退出；没有接受/读取该 profile 或访问凭据，故本轮不计为 TTY 通过。按本任务范围未修改 harness 或本机 API 配置。
- `范围` 本轮未请求真实 Google/Anthropic endpoint，未读取作品或凭据，也未改变代码、依赖、profile schema、provider 路由、Decision 阈值或 Embedding identity。整仓和 loopback 通过不构成账户、账单、模型质量、召回或翻译质量验收。
- `后续` 若需 Windows TTY 复验，应使用明确隔离且不含用户 API profile 的运行环境；D1/Embedding 2 真实质量仍须先完成 E1 独立评审校准及 G3 获准样本、接收用途授权、development/held-out、预算和事前门槛。

## 2026-11-28 E1 development reviewer calibration analyzer

- `已实现` 新增 `gemini_quality_calibration.py` 与 `scripts/evaluate_gemini_quality_calibration.py`，只读取 development packet 和独立的 `development.answer-key.json`；不会打开 held-out packet/key。要求 2-10 份仓库外 UTF-8 CSV、唯一 reviewer ID、覆盖每个 development case、有效 finding disposition 与 1-5 分项评分；拒绝 held-out case、重复输入、冲突 disposition、无效 anchor 和超限输入。
- `已实现` 分析按规范化 source/candidate anchor 对匹配植入项与控制项；多义、无匹配的错误保持未判定，不强行映射。输出每位评审的严重/总植入错误检出率、severity/category 命中、控制项误报、弃权/未匹配/多义数、分项分数均值，以及检出与控制判断的一致度。报告只保存合成 packet/key ID、输入 SHA-256 和聚合数值，不含评审 ID、理由、源文、候选译文或 anchor；不自动判定通过。
- `已实现` 统一 CLI/TUI 新增 `/gemini-quality-review-analyze`；先检查所有表单和新报告路径都位于仓库外，展示范围并要求 `yes`。子工具再次要求精确输入 `ANALYZE DEVELOPMENT CALIBRATION`，报告排他创建；取消、拒绝或无效路径不启动分析。
- `安全边界` 分析只读取原始 reviewer 表和 development 答案键，须在盲评表冻结并由独立评审提交后执行。它不证明表单创建时的盲化、评审者身份/独立性或答案键保管，也不自动仲裁未匹配发现；原表和输出报告均含评审资料摘要，应继续在受控仓库外保存。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_quality_calibration tests.test_gemini_quality_calibration_fixture tests.test_gemini_quality_calibration_export -q`：17 项通过。覆盖植入错误/严重项/控制项统计、一致度、隐私字段剔除、未知错误保留未匹配、重复评审者与表单、held-out 拒绝、冲突 disposition、精确确认、排他输出及仓库路径拒绝。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_gemini_quality_calibration_tui_smoke.py`：Windows keyboard TTY 从主菜单实际进入分析动作，输入两份仓库外 synthetic 表，确认分析并通过报告隐私契约；runner `PASS`，无 Provider 请求。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,579 项运行、9 项 Windows 能力跳过、0 失败（161.154 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（228.150 秒，runner 退出码 0）。
- `已验证` `.venv\Scripts\python.exe -m py_compile gemini_quality_calibration.py scripts\evaluate_gemini_quality_calibration.py translator_cli.py tests\test_gemini_quality_calibration.py tests\test_gemini_quality_calibration_fixture.py tests\test_translator_cli.py tests\run_windows_gemini_quality_calibration_tui_smoke.py`、evaluator `--help`、`git diff --check` 均通过。
- `未验证` 单测与 TTY smoke 使用自动生成的 synthetic 表单并创建临时报告；尚无独立评审者提交的真实评分表、reviewer calibration 或人工仲裁结果。没有调用 Google、没有使用项目材料，也不能据此声称 Gemini 模型或翻译质量提升。

## 2026-11-28 E2 联合评测 development 冻结与一次性 held-out

- `已实现` 联合 evaluator CLI/TUI 现在分为只看 development、复核并冻结 development、冻结后一次性运行 held-out 三个操作。CLI 必须为所选 split 使用独立的三份 gold 与可选 group sidecar，拒绝混合 split 文件；因此 development 命令不会加载 held-out 标签。
- `已实现` development freeze 绑定三份输入字节 SHA-256、可选 group 文件摘要、实验身份、聚合报告摘要、匿名 query ID 哈希及 bootstrap 配置。held-out 必须与该身份/配置匹配、query ID 不与 development 重叠，并通过精确短语二次确认；成功后在仓库外状态目录排他创建含匿名聚合报告的结果 artifact。重复执行拒绝覆盖。
- `安全边界` 这是防误操作和可审计的一次性执行门禁，不是安全访问控制：不能阻止直接读取/复制 held-out 文件、查看已保存聚合结果或删除外部状态目录；不认证 reviewer，不验证外部预登记阈值、数据用途授权、Google 接收方授权或真实账单。每个 dataset ID/实验需使用专属状态目录；失败后先检查产物，不得删状态记录重试。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_model_ablation_evaluation tests.test_translator_cli -q`：144 项运行、1 项 Windows 能力跳过、0 失败。覆盖 split-only 输入、冻结到 held-out 的完整合成路径、query/report 隔离、重复运行拒绝、统一 CLI 参数与取消路径。相关 Python `py_compile` 和 evaluator `--help` 通过。
- `已验证` Windows keyboard TTY `.venv\Scripts\python.exe tests\run_windows_tm_model_ablation_tui_smoke.py`：Development、development freeze、held-out 三操作实际从主菜单运行；freeze/report hash、held-out artifact、匿名 report 和全部输入 hash 均通过，3 次 evaluator 子进程、无 Provider 请求。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,566 项运行、9 项 Windows 能力跳过、0 失败（164.177 秒）。`git diff --check` 通过。
- `未验证` 本轮没有真实 Google 请求、项目 gold、人工盲评或质量门槛验收；mock E2E 未重跑，且不直接覆盖本地离线评测功能。
- `回滚` 不改变 D1/Embedding 生产路由、模型策略、快照或已有 gold；该变化只收紧离线 CLI/TUI 评测生命周期。遇到工具缺陷应保留外部状态和原始输入，换新 dataset ID/状态目录前先调查冻结/结果工件。

## 2026-11-28 E1 development 盲评包安全导出

- `已实现` 新增 `scripts/export_gemini_quality_calibration_packet.py`，只读取固定的原创合成 development packet 和空白 reviewer 表；不读取 answer key 或 held-out packet。它只在仓库外、已有父目录下排他创建新目录，导出 `review-packet.json`、`reviewer-form.csv` 和含前两者 SHA-256 的 manifest；manifest 最后写入。拒绝覆盖已存在目录；中断留下的部分目录不自动删除，且缺少 manifest 表示导出未完成。
- `已实现` 统一 CLI/TUI 新增 `/gemini-quality-review-export`。菜单与 slash 命令使用同一注册/dispatch；运行前显示范围、校验绝对新目录路径并要求 `yes`。失败、取消或路径无效不启动子进程。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_quality_calibration_fixture tests.test_gemini_quality_calibration_export tests.test_translator_cli -q`：143 项运行、1 项 Windows 能力跳过、0 失败。菜单路径用例通过真实子进程运行导出脚本并核对三份产物；其余测试覆盖 hash、排他目标、仓库内/相对路径拒绝、部分失败标记、确认与取消。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,564 项运行、9 项 Windows 能力跳过、0 失败（159.520 秒）。涉及 Python 文件 `py_compile` 与 `git diff --check` 通过。
- `边界` 导出目录隔离不能证明 reviewer 无法访问仓库、答案键或其他评审结果；盲评隔离仍由评测负责人保证。未运行真实 Google、未发送项目文本、未收集人工评审结果。
- `回滚` 此工具只生成仓库外新目录，不改 fixture、既有项目数据或生产模型路由。若导出错误，保留部分目录用于检查，确认不再需要后由其所有者自行清理；不可自动重用或覆盖。

## 2026-11-28 E1 原创 Gemini 质量评审者校准包

- `已实现` 新增 `tests/fixtures/gemini_quality_calibration/`：development 与 held-out 两份原创合成日译中 packet，各含按故事分组的连续两话；独立 answer key 标记严重/主要错误与正确控制项；`reviewer-form.csv` 提供空白盲评记录字段。材料未使用真实作品、模型输出、Provider 或项目数据。
- `已实现` 为开发集校准另存 split-only `development.answer-key.json`，确保校准分析器不会读取 held-out 答案；原组合 key 仍供 fixture 契约测试使用。表单 disposition 为 `error`、`no_error`、`abstain`、`preference` 或 `question`；每个 case 至少一项 `error`、`no_error` 或 `abstain`，植入项和控制项发现需要提供源文/候选锚点。
- `已实现` 新增 `tests/test_gemini_quality_calibration_fixture.py`，约束 packet/key schema、development/held-out 故事级隔离、章序、源文/译文锚点、每组至少一个严重植入项和 packet 不泄露答案字段。
- `已实现` 新增[评审者校准操作说明](../../evaluation/gemini-quality-calibration.md)，明确仓库外独立分发、先 development 后揭示答案键、双人独立标注、控制项误报、仲裁、成本表和失败后保留旧版本。
- `边界` 这是 E1 材料交付，不是人审：尚无评审者提交、严重错误检出率、仲裁或 rubric 冻结结果。答案键与 packet 同在仓库；reviewer 若能读取仓库或 key，就不能称为盲评。真实 Gemini/Embedding 质量未测试。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_quality_calibration_fixture -v`：4 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,555 项运行、9 项 Windows 能力跳过、0 失败（162.101 秒）。7 份相关 Markdown 的本地链接目标均存在，`git diff --check` 通过。
- `范围` 本轮未重跑 mock E2E：新增内容是评测 packet、校验测试和文档，不改运行代码或翻译路径。整仓单测输出中的 HTTP 状态/失败注入来自已有 loopback/mock 测试；没有真实 Google 请求、真实模型输出或评审者数据。
- `回滚` 新增项限于 E1 fixture、单测和说明/状态文档，不改变运行代码、API route、费用、项目数据或生产路由；若评分锚点有误，保留已分发版本与原始评分，新建修订 ID，不覆盖历史材料。

## 2026-11-28 Gemini 质量评测预登记模板

- `已实现` 新增 `docs/templates/gemini-quality-preregistration.md`，把现有 Decision/Embedding 专题与端到端评测方案的前置条件整理成单次实验记录：权利与接收方、数据类别和 split、人工双标/仲裁、系统身份/策略冻结、预登记指标门槛、账单/预算、paired translation blind review、停止条件、运行日志和回退责任。
- `已保持` 所有作品、接收方、endpoint、层级、预算、评审者、样本量和数值阈值留空；未批准或不存在的业务事实不作填充。模板仅供仓库外复制填写，不含样本或凭据。
- `边界` 文档不实施技术性 held-out 权限控制，不授权真实外发，不构成 E1/E3/G3 验收；原创多话挑战材料和 reviewer calibration 仍未完成。
- `已验证` README 和相关文档新增的本地 Markdown 链接目标存在；本轮只改文档，没有代码/配置或 runtime 行为变化。标题锚点依赖项目 Markdown 渲染规则，本次目标检查不验证标题锚点。
- `下一步` 在真实模型发送或 held-out 运行前，由数据所有者、质量负责人补齐适用字段并在仓库外保存权利/预算依据与冻结记录；未满足时仅继续合成和本地契约验证。

## 2026-11-28 Embedding 2 x Decision 1 联合消融评测器

- `已实现` 新增 `tm_model_ablation_evaluation.py` 与 `scripts/evaluate_tm_model_ablation.py`，以同一匿名数据集、baseline/candidate Embedding 排名和两份策略一致的 D1 capture，比较两索引上的 cosine、Noul、Choice、Score 四臂。输出 relevance、faithfulness、usable 的 top-1/Hit Rate/MRR、两因素主效应与交互、请求/状态/token/已报告费用和 Embedding+D1 latency；可选按章节组 paired bootstrap。复用现有 gold 校验器，索引/策略/candidate 顺序/标签或 capture 覆盖不匹配时拒绝。
- `已实现` 统一入口新增 `/tm-model-ablation-evaluate` 菜单/slash 命令；交互收集 3 份仓库外匿名数据和可选分组 sidecar，默认 development、held-out 显式选择，展示摘要并确认后用固定 argv 启动。路径校验失败、取消或拒绝确认不启动子进程；不加载 API profile/凭据、不联网、不写入输入。
- `边界` 工具仅离线读匿名评测 JSON，不读书籍正文、profile 或凭据，不联网、不调用模型；只在 development 或显式选择 held-out split 后输出聚合值。不生成译文质量结论、不自动选择策略、不授权生产切换。完整输入契约与命令见[Decision 排序评测](../../decision-ranking-evaluation.md#2026-11-28-embedding-2-与-decision-1-联合评测)。
- `已验证` evaluator 定向回归 65 项通过；`.venv\Scripts\python.exe -m unittest tests.test_translator_cli -q`：130 项运行、1 项 Windows 能力跳过、0 失败；CLI 与 evaluator 组合 138 项运行、1 项跳过、0 失败。组合测试经统一 dispatch 启动 evaluator 子进程并验证临时合成 gold 的匿名 development 汇总。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,551 项运行、9 项能力跳过、0 失败（169.649 秒）。Windows keyboard TTY `.venv\Scripts\python.exe tests\run_windows_tm_model_ablation_tui_smoke.py` 经菜单过滤进入此动作、选择 Development、确认执行并检查输入 gold 哈希未变化；runner 输出 `PASS`。相关 Python 文件 `py_compile` 及 `git diff --check` 通过。mock E2E 既有结果为 7 项通过（239.334 秒，退出码 0），本次未重跑；E2E 不覆盖此本地评估菜单动作。
- `未验证` 本轮未请求真实 Google、未使用获准项目 gold、未进行人工盲评。G3 仍需确认接收方/用途授权、development 与 held-out 样本、独立标签和仲裁、预算及事前门槛。
- `回滚` 该评估器不改生产路由或持久项目数据；如验收发现问题，可单独移除本增量的 evaluator、CLI、测试和对应文档记录，既有 gold 与 D1/Embedding 实验工件不受影响。

## 2026-11-28 Windows Gemini Decision trial TTY v6 harness

- `已修复` `tests/run_windows_tm_decision_trial_tui_smoke.py` 原先仍从 `tm-decision-gold-v5.json` 读取结果，和 trial 当前写入的 v6 文件不一致。harness 现在检查 v6 schema，并让 loopback fixture 返回 61 input / 17 cached tokens；成功结果须保存 17，发送结果未知后人工恢复为 error 时须为 `null`。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision_observation tests.test_tm_decision_trial tests.test_tm_decision_evaluation -q`：76 项通过；smoke harness `py_compile` 及 `git diff --check` 通过；确认该 harness 不再引用 v5 gold 文件名。真实 `google-genai` SDK 使用相同 fixture 经随机 `127.0.0.1` loopback 解码成功，返回 200 且读取到 61 input / 17 cached tokens。
- `已验证` Windows keyboard TTY `.venv\Scripts\python.exe tests\run_windows_tm_decision_trial_tui_smoke.py --loopback-configure-and-send`：统一入口 `/api` 配置 synthetic D1 binding，再从 `/tm-decision-trial` 确认发送；仅一条 SDK 请求到随机 `127.0.0.1` loopback 并返回 200，capture artifact 为 v6 且 cached tokens 为 17，runner PASS、外部 Provider 请求数为 0。`.venv\Scripts\python.exe tests\run_windows_tm_decision_trial_tui_smoke.py --loopback-resolve-unknown`：模拟 SDK 收到响应后进程退出，再人工将 `sent_unknown` 固定为 `request_error`；结果为 v6 且 cached tokens 为 `null`，runner PASS、外部 Provider 请求数为 0。
- `已验证` 当前 Windows 工作树 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,539 项运行、9 项平台能力跳过、0 失败（164.223 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（232.009 秒，runner 退出码 0）；内容拦截和段落错配堆栈来自预期负向夹具，HTTP 仅访问本机 mock server。
- `边界` 新增的 17 cached tokens 是本机 synthetic SDK loopback fixture 值，不是 Google 服务用量；本修复只更新验收脚本，不改变生产 Decision 请求或 trial 策略，也没有真实 Google 请求或质量收益证据。

## 2026-11-28 Gemini Decision 1 trial cached-token v6

- `已实现` controlled trial 新写 `translatorai.tm-decision-gold.v6` / `tm-decision-gold-v6.json`；evaluator 同时接受 v5 与 v6。v5 的对象字段和报告 v3-v6 保持不变；v6 报告 v7-v10 按人工评分/章节分组 sidecar 组合选择，并只增加 cached-token 总量、观测条数和完整性。
- `兼容` 新 checkpoint/intent schema v4；v3 checkpoint/intent 仍可读，缺失的 cached-token 在 v6 记录中规范化为 `null`。旧 `tm-decision-gold-v5.json` 不读取、不覆盖、不删除，状态文件继续沿用 `.d1-trial-v5-*` 命名空间。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_trial tests.test_tm_decision_evaluation -q`：62 项通过；相关源文件 `py_compile` 与 `git diff --check` 通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,539 项运行、9 项 Windows 能力跳过、0 失败（164.627 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（233.102 秒，退出码 0）。
- `边界` cached-token telemetry 不代表 cache hit、项目可控的服务端缓存、账单折扣或质量收益；没有真实 Google 请求。此版本只扩展离线采集/评估契约，不改变 Decision 请求、排序或 fallback。
- `下一步` G3 仍等待获准 development/held-out 样本、Google 接收用途授权、独立标签与仲裁、预算及预先设定的门槛。

## 2026-11-28 Gemini Decision 1 生产缓存 token 遥测

- `已实现` reviewed-run 的生产 RAG D1 observation 在 response 额外带有 `usage.total_cached_tokens` 时，将该未列入当前公开 usage 示例的字段与 `total_input_tokens` 一起写入 request intent schema v2 和章节 stage report。旧 schema v1 intent 仍可读取；字段缺失保留为 `null`。负数、布尔值、非整数或大于输入总数时按无效值忽略。
- `已保持` 遥测只含数值、状态和既有匿名排序数据，不保存 query、原文、译文或 SDK 自由文本；只用于后续用量观察，不控制 API cache、不推算费用，也不影响候选分数、Noul 门槛、cosine fallback、请求数或 provider 路由。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision_observation tests.test_pipeline_contracts -q`：199 项通过。覆盖 response usage/额外字段解析、cached > total/无效字段、RAG observation 到 intent/stage report 持久化及 schema v1 兼容。相关 Python 文件 `py_compile` 与 `git diff --check` 通过。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,532 项运行、9 项 Windows 能力跳过、0 失败（157.563 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（222.701 秒，退出码 0）；E2E 打印的 content-filter 与段落错配堆栈来自预期负向夹具，HTTP 仅访问 runner 的本机 mock server。
- `历史时点` 本条记录成立时，controlled trial 的 `tm-decision-gold.v5` 仅收集 `provider_input_tokens`；随后完成的 v6 兼容实现见本文件顶部“trial cached-token v6”。
- `边界` 未请求真实 Google；没有真实缓存用量、账单、延迟或质量收益证据。

## 2026-11-28 R8b-1 Windows Provider 矩阵集成复验

- `已核实` 按[模型与 API 配置方案](model-provider-configuration-plan.md#2026-11-28-r8b-1-windows-route-矩阵对照与本地验收)逐项核对了所有实际 Provider 调用族及已有拒绝测试：常规/复杂翻译流水线与 fallback、AI 终审/返工、知识抽取/审核、metadata、Gemini Decision 1 rerank/shadow/trial、Embedding 2 同步/异步/paired trial，以及配置 probe。此轮确认 D1 shadow 的缺 grant 和 unknown-origin 测试已存在，不重复添加同类用例。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,532 项运行、9 项 Windows 能力跳过、0 失败（156.907 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（223.097 秒，退出码 0）。E2E 的 content-filter、段落错配等失败堆栈来自预期负向夹具；HTTP 仅访问 runner 的 `127.0.0.1` mock server。
- `范围` 本次是已有契约矩阵的代码/测试交叉核对与集成复验，没有新增运行时行为；未读取真实 profile、Credential Manager、Key 或书籍内容，也未请求真实 Provider。Windows 四生成协议 TTY loopback 与 Gemini 专用 SDK loopback 见各自记录。
- `当前边界` 本地授权、协议、fallback 和工作流测试不构成真实 endpoint、实际费用、模型质量或部署验收。R8b-2 不新增复杂职责，除非先有明确业务触发规则；G3 仍需要获准 development/held-out 样本、独立标签/仲裁、接收用途授权、预算及事前门槛。
- `续接` 本地 API/Provider 契约矩阵的当前覆盖映射和完成判定见[阶段方案](model-provider-configuration-plan.md#2026-11-28-r8b-1-windows-route-矩阵对照与本地验收)；下游 Gemini 质量评测继续按其前置条件等待，不将 synthetic loopback 结果用于调参或质量结论。

## 2026-11-28 Gemini D1 / Embedding 2 集成回归

- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_api_pool_probe tests.test_api_pool tests.test_embedding_provider_unit tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation tests.test_rag_engine_unit tests.test_pipeline_contracts -q`：506 项通过（38.322 秒）。覆盖 Decision typed response/回退与观测、API 向导 probe、Embedding 2 countTokens/batch vector、TM trial/evaluator、RAG 与 pipeline contracts。
- `已验证` 本次相关 Python 文件 `py_compile` 与 `git diff --check` 通过。Windows `/api` 键盘 TTY loopback 的 D1 三类型响应和 input/cached token 摘要另有同日记录；其中 usage 数值为本机 fixture。
- `边界` 本次未运行整仓单测或 mock E2E，也未请求真实 Google endpoint、读取账号/账单或发送项目文本；测试通过不代表 D1 排序、Embedding 召回、翻译质量、延迟或费用收益。
- `下一步` G3 仍需获准 development/held-out 数据、独立人工标签与仲裁、Google 接收用途授权、预算及事前门槛。前置条件满足前，保持当前保守 Noul/cosine fallback、Choice/Score 受控 trial、风险 shadow 与 Embedding candidate 显式切换门禁。

## 2026-11-28 Gemini Decision 1 当前 API 契约复核

- `已核对` Google 当前 Decisions API 官方 guide/reference 仍将 `/v1beta/decisions` 标为 Beta。Noul、Choice、Score 针对共享输入独立评估；问题数 1–1,000 是 API 上限，不代表本项目应扩大候选或 query 输入。
- `已核对` 本地实现使用生产 Noul relevance/fidelity 两题/候选，最多 8 个已审核 TM 候选；trial 增加 `none_usable` Choice 与五档 Score，风险 shadow 对 source/draft 做三项 Noul。Choice catch-all 与 Score 全分布均有解析/评测路径；三类实验不能绕过 G3 进入生产。
- `已核对` 当前官方 Decisions guide/Codelab 示例没有列 `total_cached_tokens` 或可设置的 cache binding；Google pricing page 标明该模型没有 context caching，且不支持 Batch API。仅当兼容端点额外返回同名 usage 字段时，`/api` probe 才显示该值，并标为未列入公开契约的可选兼容遥测。不得据此推断缓存命中、缓存控制或费用折扣。reference 当前列单请求 `POST /v1beta/decisions`；真实账单仍需账户侧核对。供应商延迟/准确度说明不作为本地服务等级或质量证据。
- `决策` 保持文本输入、最多 8 候选、单 query 请求、Noul 保守重排。跨 query 合并要另证端到端往返瓶颈，并有获准样本、隔离意图/恢复设计和排序非劣门槛；多模态需先补资产来源、版本、授权与数据处理契约。缓存 token 遥测不改变请求策略。
- `边界` 官方契约复核没有发起真实 Google 请求、模型试验或账单读取；后续的 cached-token probe 修改只影响 synthetic `/api` 诊断摘要，不改变生产 Decision 请求或排序策略。官方来源：[Decisions API guide](https://ai.google.dev/gemini-api/docs/decisions-api)、[Decisions API reference](https://ai.google.dev/api/decisions)、[Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-decision)。

## 2026-11-28 Gemini Decision 1 缓存 token probe 遥测

- `已实现` 保存 binding 的 `/api` synthetic probe 分开显示 SDK 报告的 `total_input_tokens` 与未列入当前公开 API 契约的可选 `total_cached_tokens`。字段缺失、负数或非整数时显示“未返回”；该兼容字段不证明 Google 缓存能力，不估算费用，也不影响请求或 D1 策略。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool -q`：174 项通过；本次改动涉及的 Python 文件 `py_compile` 通过。Windows keyboard TTY `tests\run_windows_api_pool_tui_smoke.py --loopback-decision-probe` 显示 37 input tokens、7 cached tokens 和 Noul/Choice/Score；只有一条本机 loopback 请求，profile 字节不变，synthetic credential 隔离。
- `边界` 7 个 cached tokens 是本机 SDK loopback fixture 返回值，不是 Google 服务端或真实账单观察；未调用真实 Google endpoint、读取用户凭据或发送项目内容。

## 2026-11-28 Embedding 2 countTokens 限流诊断

- `已修复` Gemini Embedding 2 共享 token 预检器现在只保留 Google SDK 异常中经校验的 HTTP 状态码；probe 将 429 等状态映射到既有错误类别，并显示 HTTP 状态及“未发送 embedding 请求”。异常正文、Key 和其他 Provider 内容仍不向用户暴露；状态缺失时继续使用 `token_preflight`。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_embedding_provider_unit -q`：203 项通过。真实 `google-genai` SDK loopback 对 countTokens 返回 429 时，实际仅发一条 countTokens 请求，probe 返回 `rate_limited` / HTTP 429，且不发 embedding 请求。
- `已验证` Windows keyboard TTY `tests\run_windows_api_pool_tui_smoke.py --loopback-embedding-count-tokens-429`：向导显示 `rate_limited`、HTTP 429 和“no embedding request was sent”；loopback 只收到 countTokens 请求，saved profile 字节不变、synthetic credential 隔离。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_windows_api_pool_tui_smoke tests.test_api_pool_probe -q`：46 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,532 项运行、9 项 Windows 能力跳过、0 失败（156.997 秒）。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：mock E2E runner 退出码 0。负向 fixture 打印的 content-filter 和段落错配堆栈属于预期测试输出。
- `边界` 所有请求均定向本机 loopback，未访问真实 Google endpoint；loopback 不证明账号配额、服务端行为、费用或质量。没有读取项目内容、用户 profile 或凭据。
- `下一步` 继续未完成的 R8b-1 外发拒绝矩阵。Decision 1/Embedding 2 的 G3 仍需获准 development/held-out 数据、独立标签与仲裁、接收用途授权、预算和事前门槛。

## 2026-11-28 Embedding 2 probe 显示预检 token 数

- `已实现` `validate_gemini_embedding_2_input_tokens()` 返回 SDK `countTokens` 校验的精确总数；若批次超出单项限制，会先递归校验子批次，但返回最初完整批次的 countTokens 总数。已有运行时调用方忽略返回值，行为不变。
- `已实现` 保存的 Gemini Embedding 2 `/api` probe 将该计数传入 `ApiProbeResult.prompt_tokens`；Windows TUI 明确标为 `countTokens 预检输入 tokens`，缺失值显示“未返回”，并注明这不是费用金额。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool -q`：173 项通过；`.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit -q`：29 项通过。Windows PTY `tests\run_windows_api_pool_tui_smoke.py --loopback-embedding-probe` 实际显示 8 tokens，countTokens 后发送 embedding 到本机 loopback，profile 字节不变、凭据隔离。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,530 项运行、9 项 Windows 能力跳过、0 失败（157.260 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（222.829 秒，退出码 0）。E2E 中 content-filter 与段落数错配错误堆栈属于预期负向 fixture。
- `边界` 所有新验证均使用合成内容和本机 loopback；未访问真实 Google endpoint、profile、凭据或项目正文。countTokens 数值不构成实际计费、检索效果、服务延迟或译文质量证据。
- `下一步` G3 仍等待获准的 development/held-out 数据、独立标签与仲裁、接收用途授权、预算和事前门槛；准备真实调用时须分别核对账号用量/费用与检索、译文质量。

## 2026-11-28 Windows TUI D1 配置到 trial 发送闭环

- `已验证` `.venv\Scripts\python.exe tests\run_windows_tm_decision_trial_tui_smoke.py --loopback-configure-and-send`：真实 Windows 键盘 TTY 从统一入口 `/api` 配置隔离 Decision binding（grants、Google tier 与来源字段均为 synthetic fixture），然后执行 `/tm-decision-trial` 的 development split。trial 捕获成功，runner 输出 `PASS`，外部 Provider 请求数为 0。
- `已验证` harness 将真实 Google SDK client 定向到随机 `127.0.0.1`，只收到一条 `POST /v1beta/decisions`。校验当前 profile schema 与 Decision route/grants/source metadata、Key 不写入 profile、trial 输入哈希不变、Decision response/checkpoint 合法、结果 artifact 不含输入文本或凭据、无残留 intent。
- `范围与边界` 这证明 Windows 键盘 TUI 的 API binding 配置到 D1 受控 trial 数据流可运行，不证明真实 Google 项目 tier/来源、endpoint 能力、账单或模型排序质量；所有 tier/origin/label 与 query 内容均为合成数据。
- `整仓回归` 同一工作树 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_windows_api_pool_tui_smoke -q`：180 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,528 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（220.506 秒）。
- `下一步` G3 真实质量评测仍须获准 development/held-out 数据、独立标签与仲裁、接收用途授权、预算和事前门槛；满足前不把 synthetic trial 结果用于调整生产阈值或主张翻译质量提升。

## 2026-11-28 Gemini Decision 1 probe 输入 token 观测

- `已实现` 保存 binding 的 `/api` Decision probe 从 SDK 响应读取有效的 `usage.total_input_tokens`，复用 `ApiProbeResult.prompt_tokens` 传到 TUI 摘要；缺失或非有效非负整数时显示“未返回”。摘要注明该数字不是费用金额；completion tokens 不作推断。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_windows_api_pool_tui_smoke -q`：180 项通过。Windows keyboard TTY `tests\run_windows_api_pool_tui_smoke.py --loopback-decision-probe` 显示 SDK 回报 37 input tokens，Noul/Choice/Score 结构通过，profile 字节不变，合成凭据隔离。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,528 项运行、9 项 Windows 能力跳过、0 失败（169.840 秒）。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（220.506 秒，退出码 0）；negative fixture 打印的 content-filter 和段落数错配堆栈属于预期输出。
- `范围与边界` 使用本机 loopback、mock E2E 和固定 synthetic probe；不访问真实 Google endpoint、用户凭据、项目原文或译文。E2E 验证本地工作流回归，不验证 D1 真实模型质量。SDK 用量字段缺失时保持未知；输入 token 数不等于价格、总账单、质量或性能结论。
- `下一步` G3 仍需获准 development/held-out 样本、独立标签与仲裁、接收用途授权、预算及事前门槛。probe telemetry 只能辅助后续用量分析，不能代替真实 endpoint 或检索/译文质量验收。

## 2026-11-28 Gemini Embedding 2 API probe 与运行时预检对齐

- `已修复` `/api` 的 Gemini Embedding 2 probe 现在复用运行时 token 预检，并将同一份最终带 document 前缀的 `Content` 先传给 `countTokens`、再传给 embedding。计数异常时转换为脱敏的 `token_preflight` probe 错误，不发送 embedding 请求；响应向量仍按既有维度和截断规则校验。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_windows_api_pool_tui_smoke -q`：178 项通过。SDK loopback 断言 countTokens 先于 embedding、两者输入相同；覆盖计数失败后不发送 embedding，以及向量请求 429 不重试。
- `已验证` Windows 交互式 TTY `tests\run_windows_api_pool_tui_smoke.py --loopback-embedding-probe` 和 `--loopback-embedding-probe-429` 均通过。成功场景先收到 countTokens 200，再收到 embedding 200 并解析 768 维向量；失败场景先收到 countTokens 200，再收到 embedding 429 且只发送一次。两者均确认 saved profile 未变化、synthetic credential 隔离。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,526 项运行、9 项 Windows 能力跳过、0 失败（157.035 秒）。
- `边界` loopback 证明当前 SDK 的本地请求顺序和 probe 行为，不证明真实 Google Developer API、账号配额/费用、服务延迟或检索质量。未读取真实凭据、profile 或项目内容；本次未重跑 mock E2E。
- `下一步` G3 仍需获准 development/held-out 样本、独立人工标签与仲裁、接收项目和用途授权、预算上限及预设门槛。具备条件后先验证真实 synthetic endpoint，再评估 Embedding 召回与 D1 对下游译文的配对盲评；不得以 probe 代替质量验收。

## 2026-11-28 Google Interactions 当前版本复核

- `已核对` Google 当前官方文档称 Interactions API 自 2026 年 6 月 GA 并推荐新项目使用；`generateContent` 仍受支持但标记为 legacy。API version 表列明 Interactions 核心能力支持 `v1` 与 `v1beta`，并说明 2026 年 11 月 major SDK 默认切换到 `v1`；Models API 的 `listModels` 当前仍列为 `GET /v1beta/models`。
- `已确认` 仓库 `api_protocols.py` 的 Google 生成默认 endpoint 为 `/v1/interactions`，显式填写 `/v1beta` Base URL 时保留 beta 路径，模型目录使用 `/v1beta/models`。本项目 REST adapter 仍是 stateless text-only 路径并发送 `store=false`；此次没有代码改动，也没有请求真实 Google endpoint。
- `已核对` Gemini Decisions API 仍为 Beta，专用方法是 `POST /v1beta/decisions`；一次请求接受共享输入上的 `noul`、`choice`、`score` typed questions。现有 Gemini Decision 1 binding 与 `/api` typed probe 使用独立 Decisions route，版本和请求形状吻合。
- `边界` 官方 API 可用性说明不证明特定账号、模型、配额或实际请求成功；当前 adapter 不实现 Interactions stateful conversation、tool call、multimodal 或 event-stream 能力。
- 官方依据（2026-11-28 复核）：[Interactions API guide](https://ai.google.dev/gemini-api/docs/interactions)、[API versions](https://ai.google.dev/gemini-api/docs/api-versions)、[Models API](https://ai.google.dev/api/models)、[Decisions API](https://ai.google.dev/api/decisions)。

## 2026-11-28 R8b-1 普通知识抽取 unknown-origin 拒绝顺序

- `已补齐` 普通（非预算化）知识抽取在 `source_text` grant 齐全但 provider origin 为 `unknown` 时，必须在 API Key 读取、章节发现、章节读取及客户端创建前拒绝；新增 `tests/test_knowledge_extraction_unit.py::test_unknown_origin_is_rejected_before_key_or_chapter_discovery` 锁定入口顺序，并断言不创建输出目录。此前已有的 unknown-origin 覆盖只针对全书预算化路径。
- `已补齐` TM Embedding paired trial 的默认执行入口也覆盖 unknown-origin 拒绝：`tests/test_tm_embedding_trial.py::test_unknown_embedding_origin_rejects_trial_before_key_or_intent` 验证 API Key 不被解析、发送函数不启动、输出目录不写 manifest/intent/artifact。此用例直接调用 `execute_trial()` 默认路由；原 CLI happy-path 测试 mock 了 `_query_binding()`，不能证明 CLI 的真实 route 预检顺序，由下方双 profile CLI 回归补足。
- `已补齐` paired trial 的双 profile CLI 回归覆盖 candidate 来源 `unknown` 与缺少 `source_text` grant 两种拒绝。baseline 先通过实际 route/origin/grant/Key 预检；candidate 拒绝时 baseline Key 恰好解析一次，candidate Key 不解析，`write_candidate_map()`、`execute_trial()`、向量生成和 trial 输出均未发生。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_embedding_trial.TranslationMemoryEmbeddingTrialTests.test_cli_rejects_candidate_binding_before_key_or_artifacts -v` 单项通过；`tests.test_knowledge_extraction_unit` 48 项与 `tests.test_tm_embedding_trial` 19 项通过。R8b 职责组合回归（`tests.test_pipeline_contracts`、`tests.test_translation_review`、`tests.test_knowledge_extraction_unit`、`tests.test_knowledge_ai_review`、`tests.test_metadata_translation`、`tests.test_gemini_decision`、`tests.test_tm_decision_trial`、`tests.test_embedding_provider_unit`、`tests.test_gemini_embedding_batch`、`tests.test_tm_embedding_trial`、`tests.test_api_pool_runtime`、`tests.test_translator_cli`）：618 项运行、2 项平台能力跳过、0 失败。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,524 项运行、9 项 Windows 能力跳过、0 失败（154.988 秒）。测试只用 synthetic fixture 和本机 loopback；E2E 本次未重跑，因为运行时代码没有变更。
- `边界` 此增量只补齐普通知识抽取入口的一种来源拒绝顺序；不表示 R8b-1 的所有 action × payload × grant × source/protocol × fallback 组合已完成。没有读取真实凭据、项目内容或调用外部 Provider。
- `下一步` 继续按实际外发入口检查尚缺的拒绝契约；G3 仍等待获批 development/held-out 样本、独立标签/仲裁、接收用途授权、预算与预设门槛。

## 2026-11-28 R8b-1 AI rework unknown-origin 拒绝顺序

- `已补齐` `validate_translation_rework_provider_configuration()` 对显式 rework route 的完整类别 grants 已有缺 grant 拒绝测试；本次补上 grants 齐全但模型来源为 `unknown` 的组合，断言来源 gate 先于 `get_api_key()` 拒绝。
- `已验证` 新用例单独通过；`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts -q`：185 项通过。外发职责组合回归 `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_translation_review tests.test_knowledge_extraction_unit tests.test_knowledge_ai_review tests.test_metadata_translation tests.test_gemini_decision tests.test_tm_decision_trial tests.test_embedding_provider_unit tests.test_gemini_embedding_batch tests.test_tm_embedding_trial tests.test_api_pool_runtime tests.test_translator_cli -q`：615 项运行、2 项平台能力跳过、0 失败；HTTP fixture 仅访问本机 loopback。改动仅在测试，无运行时代码变更，本次未重跑 E2E。整仓单测 1,520 项、mock E2E 7 项是前一检查点的结果。
- `当前边界` 此项只覆盖 explicit rework route 的 unknown-origin 与 Key 读取顺序，不表示所有 R8b-1 action × payload × grant × source/protocol × fallback 组合已完成。未访问外部 Provider、用户凭据或项目内容。
- `下一步` 继续从实际外发入口逐项确认尚缺的拒绝组合；Gemini G3 仍等待获批 development/held-out 样本、独立标签/仲裁、接收用途授权、预算和预设门槛。

## 2026-11-28 Windows Gemini Decision 1 typed probe 补齐

- `已实现` `/api` 已保存的 Gemini Decision 1 连通性探测从单一 Noul 扩为同一次共享输入中的 Noul、Choice、Score。probe 仅发送固定算术文本，并分别校验答案类型、概率分布、confidence、Score legend 和加权期望值；不会按答案语义给模型打分。
- `已实现` probe 结果列出通过结构校验的三种类型；发送确认明确告知一条请求含三类问题。Embedding 2 probe 仍只发一个 synthetic embedding 输入。
- `已补齐` Windows smoke 的 Decision loopback mock 改为返回三种 typed answers，并在请求断言中核对 question 名称/类型；seed profile 的字节快照现在在创建后立即捕获，避免把 `bytes` 与未初始化的 `None` 比较。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_api_protocols -q`：187 项通过；D1/Embedding/RAG/evaluator/API/TTY 扩展回归：393 项通过。测试含真实 `google-genai` SDK 指向随机本机 loopback 的 `v1beta/decisions` 请求，核对单次请求、三类 typed questions、成功/畸形响应和 429 单次失败；未请求 Google endpoint。
- `已验证` Windows 真实键盘 TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-decision-probe`：完成保存 binding 选择、显式 `yes` 确认、一次 `POST /v1beta/decisions` loopback，并确认 Noul/Choice/Score 被接受且 profile 字节不变。首轮 smoke 暴露基线快照未设置，修复后复跑通过；HTTP 仅访问本机 `127.0.0.1`。`tests.test_windows_api_pool_tui_smoke`：8 项通过。`py_compile` 因 Windows `__pycache__` 写入 `WinError 5 Access is denied` 未能运行成功；脚本在上述 TTY smoke 中实际执行成功。
- `已验证` 整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,520 项运行、9 项平台能力跳过、0 失败（158.910 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（224.207 秒，退出码 0）；runner 的负向 safety/段落错配夹具会打印预期异常堆栈。相关文件 `py_compile`、`git diff --check` 通过。
- `范围` `api_pool_probe.py`、`scripts/configure_api_pool.py` 及对应 probe/API pool 测试；不改 profile schema、凭据、grants、RAG D1 Noul 门槛、Choice/Score 生产边界或 Embedding snapshot。
- `未验证` 没有读取用户 profile、Credential Manager 或 API Key；未发送项目数据。真实 Decision 模型质量、实际 endpoint/tier、费用、延迟和 D1 对最终译文的收益仍未验证。
- `下一步` G3 仍依赖获准 development/held-out 数据、独立人工标签和仲裁、接收端用途授权、预算与事前门槛；probe 成功不能替代这些质量验收。

## 2026-11-28 R8b-1 终审来源拒绝顺序

- `已核实` `ai_translation_review._review_translation_candidate_locked()` 在 `_load_review_context()` 前调用 `validate_final_review_provider_configuration()`；该校验执行 reviewer 来源 gate 后才读取 Key。此次没有运行时行为改动。
- `已补齐` `tests/test_translation_review.py` 新增完整 grants 但 reviewer 来源为 `unknown` 的入口回归，断言拒绝发生在 `get_api_key()`、`get_openai_client()` 与 `_load_review_context()` 之前；与缺少 `book_knowledge` grant 的既有拒绝用例组成配对覆盖。
- `已验证` 两条定向拒绝用例通过；`.venv\Scripts\python.exe -m unittest tests.test_translation_review -q`：83 项运行、1 项平台能力跳过、0 失败。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,519 项运行、9 项平台能力跳过、0 失败（154.399 秒）；测试文件 `py_compile` 与 `git diff --check` 通过。
- `验证边界` mock E2E 最近一次运行在本次测试文件增量前：7 项通过、0 失败、退出码 0；本次仅增加测试，无运行时代码变化，未重跑 E2E。没有真实 Provider 请求或凭据读取。
- `下一步` R8b-1 仍未完整：继续从其他实际外发调用点补缺少的 payload/grant/source/protocol/fallback 拒绝组合；不扩大任何 grant 或 Gemini 生产用途。

## 2026-11-28 Windows Gemini binding 脱敏诊断补齐

- `已实现` `/api-diagnose` 对 Gemini Decision 1 与 Google GenAI Embedding binding 显示本机保存的 Google 数据层级声明；Gemini Embedding 2 另显示请求输出维度或 `API 默认`。输出明确注明层级未远端核验，不显示 credential reference、生产方或来源依据文本。Decision/Embedding tier 为 `unknown` 时额外输出 `API_DIAG_GOOGLE_TIER_UNKNOWN`，指出对应请求会被运行时授权预检拒绝。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_diagnostics -q`：36 项通过。新增隔离合成 profile 检查确认诊断不读取任一凭据适配器、不联网、不泄露凭据引用或来源证据；覆盖 tier=`unknown` 的阻断提示、768 维和 API 默认维度；真实 `run_translator.py --line-mode` 子进程断言 unknown tier 和专用阻断码可见。
- `已实现/已验证` `tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-api-diagnose` 新增真实统一菜单 TTY 路径：临时 schema v14 profile 含合成 Gemini Decision 1 与 Embedding 2 binding，键盘选择 `/api-diagnose` 后显示两项 `paid` 声明、Embedding 768 维及未远端核验提示；退出后逐字节确认 profile 未变，无 capability 文件或 endpoint probe。2026-11-28 Windows PTY 实跑退出码 0。runner 参数单测现为 8 项通过。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_windows_api_pool_tui_smoke tests.test_api_pool_diagnostics tests.test_translator_cli -q`：170 项运行、1 项平台能力跳过、0 失败。Gemini 专项 `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_gemini_embedding_batch tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_tm_decision_labeling tests.test_tm_decision_label_agreement tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation tests.test_translation_decision_shadow -q`：235 项通过；HTTP fixture 均访问本机 `127.0.0.1`。
- `已验证` 当前工作树全量单测 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,518 项运行、9 项平台能力跳过、0 失败（159.626 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败（222.533 秒，退出码 0）；runner 分配随机本机端口，负向 fixture 的 content-filter/段落错配堆栈属于预期输出。
- `已修正` 首轮 smoke 暴露该 runner 的旧统一交互清理分支会把合成 profile 的随机 pool credential reference 交给 Windows Credential Manager 删除，随后才拒绝专用 Decision/Embedding reference。诊断场景现跳过所有 OS credential-store 清理；它的写入仅使用进程内凭据替身，profile 由临时目录回收。首轮没有读取凭据或发网络请求；曾对随机生成的 pool reference 调用 OS 删除接口，无法在不检查用户凭据库的情况下确认该目标是否原先存在。
- `当前边界` 本次没有读取真实 profile、Credential Manager、模型 Key 或项目正文，也没有访问 Google。此诊断报告的是已保存配置值，不证明实际数据层级、模型身份、endpoint、额度或账号可用性。
- `下一步` 继续 R8b-1 尚未覆盖的外发调用授权拒绝组合；D1/Embedding 2 的 G3 仍需获批样本、独立标签/仲裁、接收端与用途授权、预算及预设 held-out 门槛。D1 不扩大到知识批准、译文通过或发布。

## 2026-11-27 Windows HTTP consent 按活动 action 路由限定

- `已实现` profile activation 仍对完整 profile 中的 HTTP endpoint 做结构校验；公网 HTTP 同意只针对进入当前 Provider 子进程环境的已分配职责和 fallback routes。未分配 pool route 不读取 Key，也不触发确认。该子进程包含全部已分配职责 routes，确认范围不一定只对应单个阶段的实际请求。
- `已修复` 只有当前 action 加载 Embedding credential 时，才对 HTTP Embedding endpoint 请求同意；排除 Embedding 的 action 仍可校验已保存的 embedding URL，但不装载 embedding binding/Key，也不触发其公网 HTTP 确认。
- `已验证` HTTP consent 边界 4 项通过；`.venv\Scripts\python.exe -m unittest tests.test_api_pool_runtime tests.test_translator_cli -q`：145 项运行、1 项平台能力跳过、0 失败。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,515 项运行、9 项按平台能力跳过、0 失败（159.271 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 mock E2E 通过、0 失败（231.342 秒，退出码 0）。E2E 控制台中的 content-filter 与段落错配堆栈来自被断言的负向 fixture；HTTP 请求只到随机 loopback mock。
- `当前边界` 未调用真实 Provider，未读取用户 profile、Credential Manager 或作品数据。HTTP 是否得到同意仍是每次运行、按进入子进程环境的 endpoint 逐项确认；这不验证外部网络路径或明文 HTTP 的安全性。
- `下一步` 继续 R8b-1 未覆盖 action 的 payload/grant/source/protocol/fallback 拒绝矩阵；Gemini D1/Embedding 2 的 G3 质量评估仍需获批样本、独立标签/仲裁、用途授权、预算与预设门槛。

## 2026-11-27 R8b-1 外部调用授权拒绝与 Key 读取顺序

- `已核实` `validate_final_review_provider_configuration()` 先检查终审 route 与已配置翻译职责的 endpoint/model 独立性，再验证完整翻译类别授权，最后才读取终审 route 的 API Key。
- `已补齐` 缺少 `book_knowledge` grant 时，终审 preflight 拒绝且 `pipeline.get_api_key()` 未调用；公开 review 入口也在相同授权拒绝时不加载 review context。测试只用合成 route、策略和临时工作流 fixture，没有 Provider 请求或真实凭据读取；运行时逻辑未变。
- `已补齐` 知识抽取的 budgeted 全书与章节局部入口，在缺少 `book_knowledge` grant 时分别断言不读取 API Key、不读取源章节、不加载 verified bundle，且不创建 Provider client。
- `已补齐` 知识全书抽取在必要 grants 齐全但模型来源 unknown 时，仍在读取 API Key、源章节、verified bundle 或创建 Provider client 前拒绝；知识候选审核 CLI 也按实际 provider/model 核验来源，并在读取 Key 和审核输入前拒绝。CLI 只输出脱敏后的错误类型。
- `已补齐` metadata execution route 在缺少 `source_text` grant 时先拒绝；回归断言 API Key 与 Provider client 均未读取/创建。
- `已补齐` Gemini Decision 1 rerank 分别覆盖 unknown-origin 与缺少 grant；译文风险 shadow 也覆盖 unknown-origin 与缺少 grant。四种拒绝均断言不解析保存 Decision key、不创建 SDK client；风险 shadow 还断言不生成 request intent。
- `已补齐` Decision trial 的缺 grant 与 unknown-origin 均通过真实来源/类别预检拒绝；两条回归都断言不解析保存凭据、不调用 rerank，也不写 `sent_unknown` intent。
- `已补齐` OpenAI-compatible 与 Gemini Embedding 2 的缺少 grant 用例断言不解析保存 Embedding key、不创建 client；Gemini Embedding 2 同步和 async batch 还覆盖 unknown-origin。batch 来源拒绝早于 key 解析、client 创建、发送确认和 durable state 创建。
- `已验证` metadata 定向模块 `.venv\Scripts\python.exe -m unittest tests.test_metadata_translation -q`：40 项通过；单独新增的拒绝顺序用例也通过。`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_translation_review -q`：266 项通过、1 项平台能力跳过。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_unit tests.test_knowledge_ai_review -q`：61 项通过；包含全书/章节局部 grant/key-read-order，以及 knowledge review grant/route/origin 拒绝用例。
- `已验证` 新增 shadow 与 trial unknown-origin 拒绝用例均通过；`.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_tm_decision_trial`：42 项通过。Embedding provider 与 async batch 模块合计 `.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit tests.test_gemini_embedding_batch -q`：42 项通过。Google SDK 请求均使用本地 loopback fixture。
- `已验证` 知识抽取/review 与 Embedding 2 同步/异步来源拒绝的 4 项入口回归通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：运行 1,512 项，其中 9 项按平台能力跳过，0 失败（162.306 秒）。mock E2E 最近一次 7 项通过（230.639 秒，退出码 0）；本轮仅改测试与阶段记录，未重跑 E2E。
- `当前边界` 本轮继续补齐终审、知识抽取、knowledge review、metadata 和 Gemini D1/Embedding 入口的授权/来源拒绝顺序断言，不代表所有 payload × role × protocol × fallback 组合已逐入口全部验收；真实 Provider 和真实凭据路径仍未验证。
- `下一步` 继续从实际外部调用点核对其他职责的 payload/category、来源、协议和 fallback 拒绝测试；不因本地 contract 测试扩大任何 grant 或 Gemini 生产用途。

## 2026-11-27 Windows API 授权后惰性读取凭据

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留工作区已有 tracked/untracked 修改；未暂存、提交、重置或清理；受保护 freshness JSON 未读取或修改。
- `已实现` `load_saved_provider_environment()`、`load_saved_embedding_environment()` 和 `load_saved_decision_environment()` 只把脱敏配置、profile path 与规范化 profile SHA-256 交给子进程，不预读 pool、Embedding 或 Decision secret。加载期间 profile 摘要发生变化时停止启动。
- `已实现` `api_pool_runtime.get_runtime_profile_credential()` 在凭据读取前核对 profile 摘要，再只读取指定 pool slot/专用 binding。`pipeline.get_api_key()` 保留显式环境 Key 优先级；无显式 Key 时才延迟解析保存的 pool key。Decision 和 Embedding 在各自数据授权/来源门禁之后解析保存 Key。
- `已实现` Gemini Decision trial 在创建 `sent_unknown` intent 前执行相同授权 preflight 并解析 Key；缺 grant 或 Key 时不会留下误导性的发送未知状态。Gemini Embedding async batch 把凭据解析放到 `SEND` 确认之后；临时 API session 会移除保存 profile 的惰性解析上下文。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,500 项运行、9 项 Windows 能力跳过、0 失败（160.890 秒）。覆盖 profile digest 变化拒绝读取、D1/Embedding grant 拒绝不读 secret、trial intent 顺序、批任务发送确认与 CLI runtime 环境。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 mock E2E 通过、0 失败（233.452 秒，退出码 0）。负向 fixture 打印的 content-filter 与段落数量错误属于预期断言；HTTP 仅访问随机 `127.0.0.1` mock。文档编辑后，对 13 个受影响 Python 源码与测试文件运行 `py_compile`，并对完整工作区运行 `git diff --check`，均通过。
- `当前边界` 未读取真实 profile、Credential Manager 条目或作品数据，未连接真实 Provider。profile 激活仍扫描完整 profile 的 HTTP consent targets，未选 route 仍可能触发确认；实际 Windows Credential Manager 读取路径未用用户凭据验证。
- `下一步` R8b-1 继续逐 action 补 payload、grant、来源、protocol 与 fallback 拒绝矩阵；不据本阶段扩大 grants 或新增复杂模型职责。Gemini G3 仍需获批样本、独立标签/仲裁、接收方用途授权、预算和预设 held-out 门槛。

## 2026-11-27 Google Gemini 协议当前文档复核

- `已核对` Google 当前文档将 Interactions API 作为新 Gemini 项目的默认接口，并将 `generateContent` 标为 legacy；API version 表列出 Interactions 同时支持稳定 `v1` 与 `v1beta`。本项目普通 Gemini generation adapter 默认使用 `/v1/interactions`，显式 beta Base URL 使用 `/v1beta/interactions`，模型目录使用 `/v1beta/models`。[Gemini API](https://ai.google.dev/gemini-api/docs)、[API versions](https://ai.google.dev/gemini-api/docs/api-versions)
- `已验证` 项目 Interactions request 固定 `store: false`，协议和 loopback 合约测试断言该字段；请求不依赖服务端对话状态。该设置控制 Interaction state，不据此声称 Google 不进行任何服务端处理或保留。
- `已核对` Gemini Decision 1 属于独立的 Gemini Developer API Decisions route，SDK 配置 `v1beta`；一个共享输入可附多条 `noul`、`choice`、`score` 判断。项目正式 RAG 当前每条 query 最多 8 个 reviewed-TM 候选、16 条 Noul relevance/fidelity 问题；受控 trial 增加 Choice/Score，总计最多 25 条。`gemini_decision.py` 只接收文本，未实现 Vertex/Agent Platform route 或多模态文件输入。[Decisions API codelab](https://codelabs.developers.google.com/getting-started-with-gemini-decisions-api)、[Google Decisions API 公告](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)
- `已核对` Gemini Embedding 2 的 Developer API 模型 ID 仍为 `gemini-embedding-2`，官方文档列出每项 8,192 token 上限及 128–3,072 的可用输出维度。项目的同步/异步 text binding、dimension identity 与 `countTokens` fail-closed 逻辑和该契约一致；本项目还没有多模态来源资产/授权契约。[Gemini Embeddings](https://ai.google.dev/gemini-api/docs/embeddings)
- `实施结论` 本轮无 Google adapter、model ID 或 profile schema 变更。D1 适合把共享内容转换为封闭式排序/分级信号，不替代译文生成；TM reranking 已上线代码路径，额外的 triage 或 review 自动动作仍须由 G3 标签、弃权和下游盲评证明后才可接入。
- `未验证` 官方文档与 loopback 不能证明真实账号/endpoint 接受当前请求、实际账单、延迟或该项目的译文收益；这些门槛保持在 G3。

## 2026-11-27 Windows Provider 按 action 限定专用凭据

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区已有大量 tracked/untracked 修改，均保留；未暂存、提交、重置或清理；受保护 freshness JSON 未读取或修改。
- `已实现` `api_pool_store.load_profile()` 增加可选的 Embedding 凭据读取开关，默认行为保持不变。`api_pool_runtime.load_saved_provider_environment()` 现在可只创建生成环境、跳过专用 Decision/Embedding credential reference 的读取。
- `已实现` CLI 对 metadata 生成、knowledge 生成/候选审核和 AI translation review 使用生成-only 环境；TM Embedding candidate 使用 embedding-only 环境。其他 provider action 保留原 profile scope。非 Provider 动作不读取 profile。
- `已验证` runtime 合成 vault 测试确认生成-only action 只读取实际分配的生成 key，不读取 Decision/Embedding key；CLI mock loader 测试覆盖生成-only、embedding-only 和无效 scope 拒绝。TM Embedding CLI 测试 mock 专用 loader，避免访问默认本机 profile。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_runtime tests.test_translator_cli tests.test_metadata_translation tests.test_knowledge_extraction_unit tests.test_knowledge_ai_review -q`：238 项运行、1 项 Windows 能力跳过、0 失败。输出中的 Knowledge 文件均位于 Python 临时目录。
- `已验证` 扩大回归 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_runtime tests.test_translator_cli tests.test_metadata_translation tests.test_knowledge_extraction_unit tests.test_knowledge_ai_review tests.test_windows_api_pool_tui_smoke -q`：380 项运行、1 项 Windows 能力跳过、0 失败。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：7 项本地 mock E2E 通过、0 失败，runner 退出码 0（235.494 秒）；content-filter 和段落数量异常日志来自预期负向 fixture，HTTP 只访问本地 mock。
- `已验证` `.venv\Scripts\python.exe -m py_compile api_pool_store.py api_pool_runtime.py translator_cli.py tests\test_api_pool_runtime.py tests\test_translator_cli.py` 与 `git diff --check` 通过。
- `验证范围` 本轮未跑整仓 unit runner；此增量限于 action scope/配置 runtime，相关 API pool、CLI、metadata、knowledge、Windows TUI 模块和本地 mock E2E 已覆盖。
- `已知边界` profile activation 仍对完整 profile 收集 HTTP consent targets，因此未选用的公网 HTTP route 仍可能显示确认提示；已分配 route 的凭据仍在 action 启动时读取。未改 profile schema、grants、授权规则或凭据内容。
- `验证注意` 更早一次同组测试运行发生在 TM Embedding CLI 测试替换为 mock loader 之前；当时测试可能访问默认 profile path，但本轮未检查该文件、Credential Manager 或其状态，也没有凭据值进入输出。本记录中的当前验证已确认该 loader 被隔离。
- `下一步` 继续 R8b-1 的逐 action payload、grant、来源、协议拒绝矩阵。真实 Provider、实际 HTTP consent 场景以及真实 API Key 读取路径不属于这些合成验证。

## 2026-11-27 Windows API 运行时跳过未分配凭据

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留原有混合修改；未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已修复` `load_profile()` 保留原默认行为，配置/管理调用仍加载所有 pool credentials；Provider runtime 传 `include_unassigned_pool_credentials=False`，只从系统密钥库读取已分配职责和 fallback slots 的凭据。未分配 API 仍保留在 profile，Provider child environment 本来也不会激活它们。
- `已验证` 新增 runtime 回归确认只有 active slot 的合成凭据被读取、未分配 slot 的引用未访问且 Key 不进入 child environment。`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_runtime tests.test_translator_cli tests.test_windows_api_pool_tui_smoke -q`：279 项通过、1 项平台能力跳过；受影响文件 `py_compile` 与 `git diff --check` 通过。
- `边界` 已分配 pool slots 及配置中的 Decision/Embedding 凭据仍在显式 Provider 操作激活 profile 时装入该次环境；随后每条实际外发路径仍独立校验来源、数据类别、URL 和协议。这个改动只减少未绑定 API 的密钥库读取，不表示全部凭据读取已延迟到单条请求。
- `未验证` 未使用真实 profile、Windows Credential Manager 项或真实 Provider 请求；不会从合成 vault 测试推断用户配置状态。
- `下一步` 继续补 R8b-1 实际执行入口与数据类别/来源/协议拒绝矩阵；若要把已分配 route 的 vault 读取也延迟至 route preflight 之后，需要按 Provider action 建立更细的 activation 契约并覆盖所有直接 API 调用方。

## 2026-11-27 Windows API 向导四协议 loopback 全链路复验

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留工作区已有修改；未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已验证` 使用 Windows 键盘 TTY 分别执行 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe`、`--loopback-probe-responses`、`--loopback-probe-anthropic`、`--loopback-probe-google`，四条均退出码 0。每条都从已保存 synthetic profile 进入 `/api` 管理，查询模型目录、选择并保存模型 ID、确认一次固定合成生成请求，然后退出且不进入工作流。
- `已验证` loopback harness 精确检查一次目录 GET、一次生成 POST、协议 endpoint、认证头、请求 payload、模型 ID 与 profile 状态；Anthropic 请求携带 `anthropic-version: 2026-10-21`。profile 不含 Key 明文。所有请求只访问各场景随机的 `127.0.0.1` mock。
- `已改进` TUI harness 的请求数断言失败消息现在仅列出观察到的 method/path，避免调试错误时暴露 Key 或请求正文。一次无 PTY 的启动因交互输入 EOF 失败；改用真实 PTY 后 Chat、Responses、Anthropic、Google 四场景均通过。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_windows_api_pool_tui_smoke -q`：58 项通过。此验证只证明本机路由/适配器和向导交互契约，不证明任何真实 Provider endpoint、模型质量、费用或服务可用性。
- `下一步` 四协议的 Windows 向导/模型目录/单次 synthetic probe 子项已验证；继续完成 R8b-1 其余逐职责 payload/grant/route 拒绝矩阵。R8b-2 仍需明确业务触发条件；Gemini G3 仍需获批数据、独立标签/仲裁、接收用途授权、预算及预设 held-out 门槛。

## 2026-11-27 Gemini Embedding 查询超限的章节失败边界

- `已确认` RAG 为整章原文生成一个 query embedding。Gemini Embedding 2 token preflight 对超限输入 fail closed；`RAGEngine` 将 query embedding 错误提升为 TM context 错误，`TranslationPipeline.run_chapter()` 记录 `failure_stage=context` 后停止该章。
- `已验证` 新增 `tests.test_pipeline_contracts.TestParagraphContracts.test_embedding_query_failure_stops_chapter_at_context_stage`，使用合成 TM 和模拟 8,192-token 超限错误验证：annotation/translation/refinement 均未调用，没有译文或 chapter transaction；StageReport 记录 `RuntimeError/context`，不含章节原文。定向命令 `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestParagraphContracts.test_embedding_query_failure_stops_chapter_at_context_stage -v`：1 项通过。
- `已验证` 当前工作树全量 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,492 项运行、9 项 Windows 能力跳过、0 失败（156.712 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（224.018 秒，退出码 0）。E2E 中 content-filter 与段落错配异常来自预期负向 fixture，测试 HTTP 仅访问本机 mock。
- `行为边界` 超限时当前整章会停止，不能继续为该章生成译文；系统不把它降级成“无 TM 匹配”，也不会静默只跳过检索。修复输入/计数服务后可直接重试，因为该路径尚未写译文或事务。
- `未验证` 没有真实 Google 请求，也没有读取试点章节来确认实际超限频率；本测试模拟计数拒绝，并不证明 Developer API 的 `countTokens` 兼容性或项目文本质量。
- `下一步` 在不访问未授权作品正文的前提下，先取得允许的 token 计数样本或合成等价样本，再比较整章与分块候选的检索质量、失败率、延迟及调用量。切块策略未通过隔离评测前，维持当前 fail-closed 行为。

## 2026-11-27 Gemini Embedding 2 token preflight

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留工作区既有 tracked/untracked 修改；未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已实现` Gemini Embedding 2 同步向量化与异步候选批任务在发送 embedding 前，对最终带 query/document 前缀的 `Content` 调用 `models.count_tokens`。累计计数超过 8,192 时递归拆分计数输入；每个单项仍超限则失败关闭，不自动切块，不改变 embedding 内容或向量身份。计数异常、无效响应或 SDK 缺少计数方法时不发送 embedding。
- `已实现` 异步批量路径在写 `sent_unknown` intent 和提交远端 job 前完成计数；超限不会留下状态文件或 job。已有 durable intent 的恢复流程不重新计数，也不重发原 batch。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit tests.test_gemini_embedding_batch -q`：38 项通过。SDK loopback 实际验证 `:countTokens` 先于同步 `:batchEmbedContents` 和异步 `:asyncBatchEmbedContent`；测试覆盖最终前缀、aggregate 递归计数、8,193-token 单项拒绝、计数失败 fail-closed、旧截断响应拒绝及异步拒绝早于 durable intent。
- `已验证` 扩大回归 `.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit tests.test_gemini_embedding_batch tests.test_rag_engine_unit tests.test_align_chapters_unit tests.test_tm_review tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation -q`：155 项通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,491 项运行、9 项 Windows 能力跳过、0 失败（156.118 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（223.996 秒，退出码 0）。E2E 的 content-filter 与段落错配异常来自预期负向 fixture。
- `已验证` 受影响 Python 文件 `.venv\Scripts\python.exe -m py_compile embedding_provider.py gemini_embedding_batch.py tests\test_embedding_provider_unit.py tests\test_gemini_embedding_batch.py tests\test_rag_engine_unit.py tests\test_align_chapters_unit.py tests\test_tm_review.py`、`git diff --check` 与五份修改文档的 638 个本地链接目标检查通过；fixture 缩进修正后 `tests.test_embedding_provider_unit` 26 项通过。
- `性能与范围` 正常路径每个同步 embedding batch 至少增加一次 Google API 请求；aggregate 超限时增加递归计数请求。可能增加延迟及费用，当前没有真实账户测量。没有缓存 token 结果，也没有实施章节/段落切块，以免未验证地改变检索语义。
- `未验证` 没有请求真实 Google Developer API；SDK loopback 只证明本地 SDK 请求序列和 schema。真实 Gemini Embedding 2 endpoint 是否支持相同 `countTokens` 请求、账户配额/费用、tokenization 边界及整章检索收益仍待独立验证。用户数据继续只按现有 `source_text` grant 发送给已配置 embedding Provider。
- `下一步` 在获准 Google synthetic 请求、tier/用途确认和预算到位后验证真实 `countTokens` 契约与调用开销；随后用获准样本比较整章向量和候选分块策略。G3 D1 的独立标签、development/held-out 与 paired translation 盲评前置保持不变。

## 2026-11-27 API route 矩阵复核与整仓验证

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留所有已存在的 tracked/untracked 修改；未暂存、提交、重置或清理，未读取受保护 freshness JSON。本轮只更新计划、状态和交接文档。
- `已核实` pipeline 阶段清单覆盖初译、标注、常规校对、润色、可选复杂校对和 strict-mode 反思；主 pipeline 对这些实际请求声明三类完整翻译类别。复杂校对在 severe 后最多额外执行一次并关闭 fallback。终审/rework 有独立 runtime preflight；知识抽取、知识候选审核和 metadata 生成在各自执行脚本中使用 route preflight；D1/Embedding 使用独立 Google binding 校验。
- `已核实` 普通生成 API 池协议分别由 `api_protocols.py` 适配 Chat Completions、Responses、Anthropic Messages、Google Interactions；Google Decisions 与 Embeddings 仍走专用接口。当前配置来源、endpoint、payload categories、协议与回退路径已在[阶段方案](model-provider-configuration-plan.md#2026-11-27-r8b-剩余职责矩阵与执行顺序)逐项记录。
- `本轮审计结论` 在抽查到的调用点及其现有契约测试范围内，没有发现新的实际 payload 与 preflight 类别错位；这不等于全职责矩阵已经验收。其他职责的复杂度触发器没有明确业务规则，未增设模型槽、阈值或额外外发行为。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1487 项运行、9 项 Windows 能力跳过、0 失败（155.681 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（231.590 秒，退出码 0）。E2E 输出的 content-filter 与段落错配 traceback 来自预期负向 fixture；HTTP 请求只访问本机 mock。
- `未验证` 本轮没有新增代码，也未执行真实 Google/Provider 请求、读取真实 profile/凭据或项目文本。Gemini D1 的项目级排序/译文收益、Embedding 召回/长输入完整性、成本、配额、外网延迟和端到端性能仍未知。
- `下一步` 先为尚未有逐入口拒绝/来源/协议契约测试的 route 组合补测试，再按发现的具体错位实施最小修正。复杂职责扩展需要触发条件和调用预算；G3 需要获准样本、标签/仲裁、接收方与用途授权、预算和预设 held-out 门槛。当前阶段计划与回滚边界见[模型/API 配置方案](model-provider-configuration-plan.md#2026-11-27-r8b-剩余职责矩阵与执行顺序)。

## 2026-11-27 Gemini D1 下游质量与 Embedding 输入边界复核

- 基线：Windows checkout `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；保留工作区既有改动，未暂存、提交、重置或清理，受保护 freshness JSON 未读取。
- `已实现` 当前 RAG 先对整章 `raw_text` 生成单个 query embedding，再取 cosine 候选并可交给 D1 重排；D1 上限 8 个候选、单 query 最多 24,000 序列化字符。现有 D1 evaluator 测排序，不测生成译文质量。
- `部分实现` `embedding_provider.py` 会拒绝响应明确报告的 truncation；但本机 `google-genai` 3.6.1 的 `EmbedContentResponse.truncated` 文档写明 Gemini API 不支持，`ContentEmbeddingStatistics.truncated` 与 `token_count` 仅标注 Gemini Enterprise Agent Platform。Google [Embeddings guide](https://ai.google.dev/gemini-api/docs/embeddings)说明每项输入上限为 8,192 tokens，超限会被静默截断。故 Developer API 上现有标志检查不是可靠的超长输入保护。
- `已验证` 同一 SDK 的 `EmbedContentConfig.auto_truncate` 也只适用于 Gemini Enterprise Agent Platform；Developer API 的同步与 Batch 请求转换器会在 HTTP 前抛出 unsupported `ValueError`。Embedding loopback 测试现在断言同步和异步 batch 请求均不携带 `autoTruncate`。不能通过设置 `auto_truncate=False` 关闭 Gemini Developer API 的静默截断。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_gemini_embedding_batch tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_tm_decision_labeling tests.test_tm_decision_label_agreement tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation tests.test_translation_decision_shadow -q`：222 项通过；两项 loopback 请求契约新增了不发送 `autoTruncate` 的断言。相关测试 `py_compile` 与 `git diff --check` 通过。
- `未验证` 整章单项输入没有精确 token 预检或分块；实际试点章节是否超过限制、Gemini Embedding 2 Developer API 是否接受可用的 token count 预检均未验证。本轮没有读取章节或真实 profile，也没有发 Google 请求。
- `已实现` D1 每个 query 共用一个 [Decisions API](https://ai.google.dev/gemini-api/docs/decisions-api)请求，对候选分别提出 relevance/fidelity Noul 问题；trial 可在同一请求添加 Choice/Score。Google 文档说明多问题共享一次 forward pass，项目已使用该能力。跨 query 合批尚无证据表明能提升端到端性能，且有共享输入干扰风险，暂不列为实施项。
- `计划` D1 评测契约新增同一候选池 cosine/D1 排序的配对盲评，用于验证下游最终译文；这不是运行时质量保证或已验证收益。
- `下一步` 在获准 synthetic 样本、接收 endpoint/层级确认和预算具备后，核验 Gemini Embedding 2 token 计数/拒绝契约，再设计超长章节策略并与整章向量 baseline 做 retrieval 与盲评。D1 配对译文盲评仍需 G3 获准数据、独立标签/仲裁和 held-out 门槛。

## 2026-11-27 Gemini Decision 1 与 Embedding 2 当前树复验

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。本轮只复验既有工作树，没有新增运行时代码；原有 tracked/untracked 修改均保留，未暂存或提交。受保护 freshness JSON 未读取。
- `已确认` Gemini Decision 1 已用于 reviewed-TM 的最多 8 项相关性/译文忠实度 Noul 保守重排；可选 Choice/Score 只进入受控 trial，单话译文风险 Decision shadow 不改变审核、返工或发布。配置 binding 与 Embedding 2 独立，均有单独授权和 Google 数据层级门禁。
- `已确认` Gemini Embedding 2 文本路径已接入 RAG/TM 与章节对齐；查询/文档使用不同 retrieval 前缀，批量响应逐项核对并按向量身份隔离。异步 Batch 只生成隔离候选，不自动替换活动 snapshot；RAG query LRU/single-flight 仅减少同一进程内重复请求。
- `已验证` Gemini Decision、Embedding、RAG、trial、evaluator、label agreement 与 shadow 12 模块 222 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1487 项运行、9 项 Windows 能力跳过、0 失败（153.991 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（226.350 秒，退出码 0）。相关 `py_compile` 与 `git diff --check` 通过。测试中的 400/429/503、内容拦截和段落错配是合成负向场景。
- `未验证` 本轮未调用真实 Google，未读取 profile、Key、TM 或作品文本；真实端点权限、项目级质量/召回、延迟、配额、账单及 pipeline 性能均无新证据。D1 的 `0.8/0.15` 生产 Noul 门槛仍未由本项目 gold set 校准；不应据本地测试声称质量或性能改善。
- `下一步` G3 仍需仓库外获批的 development/held-out 样本、独立人工标签及分歧仲裁、Google 接收端和用途/类别授权、费用上限与预设量化门槛。先 dry-run 并冻结 development 策略，再进行 held-out；之前不扩展 D1 生产用途、不调整门槛、不切换 Embedding snapshot。阶段与验收细节见[模型/API 配置方案](model-provider-configuration-plan.md#gemini-分阶段实施与验收)、[Decision 评测契约](../../decision-ranking-evaluation.md)和[Embedding 评测契约](../../embedding-ranking-evaluation.md)。

## 2026-11-27 R8b 按阶段可达性校验回退路由

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留既有 tracked/untracked 修改；未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已修复` pipeline 阶段请求清单现在明确记录 `allow_fallback`。复杂校对实际构造 `UnifiedAgent(..., allow_fallback=False)`，所以启动 preflight 仍校验其主 route 的 URL、完整 payload grants、来源与主凭据，但不再检查它无法调用的 API-pool、JYQF 或 Gemini fallback。JYQF 只在存在可回退且没有更高优先级 pool fallback 的 JOJO 阶段时算作可达；未配置可达 JOJO 阶段时，启用 JYQF fallback 会给出明确配置错误。profile/schema 未改。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestProviderRouting -q`：66 项通过；`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts -q`：182 项通过；`.venv\Scripts\python.exe -m py_compile pipeline.py tests\test_pipeline_contracts.py` 与 `git diff --check` 通过。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1487 项运行、9 项 Windows 能力跳过、0 失败（153.871 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（223.749 秒，退出码 0）。E2E 输出的内容过滤及段落错配 traceback 来自预期负向 fixture；所有网络测试均访问本机 loopback。
- `范围/风险` 这是 fallback 可达性修正，不扩大任何 Provider 授权，不读取真实 profile/Key/作品文本，也不访问真实 Provider。复杂校对主 route 授权不足仍按既有 fail-closed 行为阻断；显式启用但没有可达 JOJO fallback 的配置现在会失败关闭。
- `下一步` R8b 其余职责 payload × complexity × provider-source/protocol 与错误回退矩阵仍未完成；之后继续 R8c reasoning 映射。Gemini G3 仍需获批 development/held-out 样本、独立标签/仲裁、接收用途授权、预算及预设门槛。

## 2026-11-27 R8b 终审 route 独立性与 review-policy 授权

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留所有既有 tracked/untracked 修改；未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已修复` API 池保存时已校验终审与初译、校对、返工及复杂校对 route 独立，但显式终审 CLI 的 runtime preflight 只复查了初译。`pipeline.validate_final_review_provider_configuration()` 现在对每个已配置 route 分别核对规范化 endpoint/model identity；冲突时在授权检查及读取 API Key 前失败关闭，不改 profile schema、role assignment 或普通翻译路径。
- `已复核` 终审与返工 prompt 都会发送原文、译文和本地 review-policy issue-code definitions。项目现有类别将指导定义归入 `book_knowledge`，所以 preflight 和 agent 维持三类 `FULL_TRANSLATION_CATEGORIES`。用户流程/架构文档已更正：policy definitions 属于该类别，但不发送 glossary、summary、TM 等作品知识。
- `已验证` 新回归先在旧实现上失败，proofread/rework/complex-proofread 三种共用 route 情形都未被拒绝；修复后 `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestProviderRouting tests.test_translation_review -q`：145 项通过、1 项平台能力跳过。扩大回归 `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_translation_review tests.test_api_pool -q`：396 项通过、1 项平台能力跳过；`.venv\Scripts\python.exe -m py_compile pipeline.py tests\test_pipeline_contracts.py` 与 `git diff --check` 通过。
- `已验证` 本次续接在上述修复后的同一工作树执行 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1485 项运行、9 项 Windows 能力跳过、0 失败（158.569 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（226.319 秒，退出码 0）。E2E 输出的内容过滤与段落数错配 traceback 来自预期负向 fixture。补充代码核对确认主翻译 pipeline 按完整实际 payload 声明类别、metadata 翻译仅发送 `source_text`、Embedding 请求只发送原文/源段落，未发现新的 payload/preflight 不一致；这不是职责矩阵全部完成的证据。
- `风险/回滚` 按现行契约，direct-config 中与生成/返工 route 冲突的旧终审绑定现会拒绝运行；操作者需显式换成独立 endpoint/model。profile v14 已有等价保存门禁，无自动迁移或静默重绑定。
- `范围` 此项只补齐终审 runtime 独立性检查与 payload 文档一致性；R8b 其他职责的 complexity/provider-source/protocol 矩阵、R8c reasoning mapping 仍未完成。未访问真实 Provider，也未读取 profile、Key 或项目文本。

## 2026-11-27 Gemini Decision 1 / Embedding 2 协议复核与全量回归

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区保留所有既有 tracked/untracked 修改；未暂存、提交、重置或清理。受保护 freshness JSON 未读取。
- `已复核` 官方 Decisions API 当前将 Gemini Decision 1 定义为结构化判断接口：共享输入上的 `noul`、`choice`、`score` 问题并行且彼此隔离，返回类型化概率/答案，不生成文本 token。当前 `gemini_decision.py` 的生产路径对最多 8 个 reviewed-TM 候选以单请求询问 16 个原子 Noul 问题（相关性、原译忠实度），在本地按既有门槛组合结果；Choice/Score 同请求采集仅属于受控评测。未扩大候选数或将实验题型接入生产，因为当前没有项目 gold set。该设计对应官方建议的窄问题、代码侧组合方式，但不证明本项目质量或实际延迟收益。[Decisions API](https://ai.google.dev/gemini-api/docs/decisions-api)
- `已复核` 官方 Embedding 2 文档推荐把 retrieval task 前缀放入 query/document 文本，不传 `task_type`；它还支持跨文本、图片、视频、音频与文档的多模态 embedding。当前 `embedding_provider.py` 与 `RAGEngine` 落地的是文本 query/TM document 向量路径，包含独立 `Content` 输入、身份隔离和候选比较流程；本项目目前没有媒体资产与授权的数据契约，因此未接入多模态，也未切换生产向量快照。[Embeddings 指南](https://ai.google.dev/gemini-api/docs/embeddings)
- `已验证` Gemini Decision、Embedding、RAG、trial、evaluator、shadow 定向 12 模块 222 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1484 项运行、9 项 Windows 能力跳过、0 失败（156.123 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（222.511 秒，退出码 0）；`git diff --check` 通过。E2E 的 content-filter 与段落数错配 traceback 来自预期负向 fixture。
- `未验证` 未请求真实 Google、未读取真实 profile/Key/TM/作品文本；没有人工 gold set 或真实 Decision 质量、Embedding 召回、费用、配额、服务延迟与端到端性能结果。此次复核未发现需要改变现有协议适配器或生产策略的代码差距，因此没有运行时代码改动。
- 下一步：G3 仍需数据所有者在仓库外准备获准的 development/held-out 样本和独立标签/仲裁，确认 Google 接收端、数据类别/用途授权、费用上限及预设量化门槛。先 dry-run、development 冻结策略，再进行 held-out；通过前不发送项目文本、不改 D1 门槛/生产用途、不切换 Embedding candidate。既有实现与阶段计划见[Decision 排序评测](../../decision-ranking-evaluation.md)、[Embedding 检索评测](../../embedding-ranking-evaluation.md)及[模型/API 配置方案](model-provider-configuration-plan.md#gemini-分阶段实施与验收)。

## 2026-11-27 R8b AI rework 授权类别对齐

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区原有 tracked/untracked 修改继续保留；未暂存、提交、重置或清理，受保护 freshness JSON 未读取。
- `已修复` rework prompt 除 source/current translation 与 findings 外，还包含 review policy issue definitions。它们是作品级规则，按 `book_knowledge` 处理；pipeline preflight 和实际 `UnifiedAgent` 请求现在都使用 `FULL_TRANSLATION_CATEGORIES`（`source_text`、`translation_text`、`book_knowledge`）。profile schema v14 已包含 `REWORK_MODEL` 三类最低授权，无需 schema migration；旧 grant 不会静默扩展。
- `已验证` 新增负向回归先在旧代码失败（只授予原文/译文时未拒绝），修复后在读取 API Key 前因缺少 `book_knowledge` 拒绝，`get_api_key` 未调用。`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts -q`：179 项通过；默认 rework agent 的契约失败测试 1 项通过，并确认类别声明完整、禁止 fallback、无效响应不创建候选。
- `已验证` `.venv\Scripts\python.exe -m py_compile pipeline.py ai_translation_rework.py tests\test_pipeline_contracts.py tests\test_translation_review.py` 与 `git diff --check` 通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1484 项运行、9 项 Windows 能力跳过、0 失败（155.349 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（224.564 秒，退出码 0）。E2E 中的内容过滤和段落数错配 traceback 属于预期负向 fixture。
- `未验证` 未请求真实 Provider/Google，也未读取真实 profile、Key 或项目文本。AI rework 的真实端点、语义质量和成本仍未验证。
- `当前阶段` 仅修正 R8b 中 rework 的 payload 类别与 preflight 对齐。完整的其他职责 payload × complexity × source/protocol 矩阵仍待继续；Gemini G3 仍等待获批样本、用途/类别授权、独立标签、预算与预设 held-out 门槛。

## 2026-11-27 Gemini Decision 1 / Embedding 2 Windows loopback 复验

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区原有 tracked/untracked 修改全部保留；未暂存、提交、重置或清理；受保护 freshness JSON 未读取或修改。
- `已验证` Gemini Decision、Embedding、RAG、trial、evaluator 与 shadow 定向 unittest 12 个模块共 222 项通过：`.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_gemini_embedding_batch tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_tm_decision_labeling tests.test_tm_decision_label_agreement tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation tests.test_translation_decision_shadow -q`。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --embedding-binding` 经 Windows 键盘 TTY 保存并回读 profile v14 的独立 Embedding binding、来源、授权、数据层级与 768 维；普通生成 route 未变，配置路径请求数为 0。首次输入当前日期不符合该 synthetic harness 固定的 `2026-11-25` fixture；按 runner 指示重跑后通过，未触碰用户 profile。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-embedding-probe` 在保存的隔离 binding 上实际驱动 `google-genai` SDK；仅向随机 `127.0.0.1` 发送一次 `POST /v1beta/models/gemini-embedding-2:batchEmbedContents`，本地回执含 768 维向量，profile 字节保持不变。`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-decision-probe` 仅向随机 loopback 发送一次 `POST /v1beta/decisions`，合成 `gemini-decision-1` 响应解析成功，profile 字节保持不变。
- `已验证` 本轮 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1483 项运行、9 项 Windows 能力跳过、0 失败（160.525 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（228.201 秒，退出码 0）。E2E 输出的 content-filter 与段落数错配堆栈来自预期负向 fixture。所有请求仅指向 loopback。
- `边界` TTY 配置/loopback 只证明当前 Windows 菜单、隔离凭据、SDK 序列化和本地响应校验路径。未读取真实 Key/profile/TM 或作品文本，没有请求 Google，也未测项目质量、召回、账单、配额或真实服务延迟。
- `范围` 当前 D1 最合适的已实现用途仍是 reviewed-TM 候选 relevance/fidelity 的保守重排；Noul 不确定时保留 cosine。Choice/Score 只在受控标注试验收集，译文风险 shadow 只作旁路信号。Gemini Embedding 2 当前用于文本 RAG、TM 向量和章节对齐；官方模型支持的多模态能力尚无本项目媒体来源/授权/索引契约，暂不接入。官方 Decisions API 公告描述共享输入、多问题和多模态决策；Embedding 指南要求将任务说明写入输入而非 API `task_type` 字段。代码当前遵循文本契约，但供应商能力描述不是本项目效果证据：[Decisions API 公告](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)、[Gemini Embeddings 指南](https://ai.google.dev/gemini-api/docs/embeddings)。
- 下一步：G3 需数据所有者在仓库外准备获准的 development/held-out 样本和独立标签/仲裁，确认 Google 接收端、用途与类别授权、费用上限及预设数值门槛。先 dry-run、development 冻结策略，再运行一次 held-out；条件到齐前不发送项目文本、不改 D1 阈值/生产用途，也不切换 Embedding candidate。

## 2026-11-27 Gemini fallback 迁移到 Interactions

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留既有 tracked/untracked 修改；受保护 freshness JSON 未读取。
- `已实现` `UnifiedAgent` 显式 Gemini fallback 从 SDK `generateContent` 改为复用 `google-interactions` adapter，使用 stable `/v1/interactions`、Gemini API key header、`store=false`、统一 timeout、禁用重试，并沿用 JSON schema 与结构化拒答解析。用户配置的四种生成协议不变；Decision 1/Embedding 2 继续使用各自模型专用端点。
- `已修复` 首轮 E2E 暴露 fallback 绕开 `MOCK_SERVER_PORT` 且 mock server 没有 Interactions 路由，导致 5 个既有显式 fallback 场景失败。fallback 现在复用 `get_base_url()` 的测试 loopback 覆写；`tests/mock_server.py` 增加 `/v1/interactions` 合成响应，旧 generateContent fixture 保留作兼容测试。两组 fallback E2E 定向方法现通过（185.512 秒）。
- `已验证` Gemini fallback loopback 契约验证稳定 endpoint、认证头、模型、系统指令、user input、`store=false`、temperature 和 JSON schema；授权前拒绝 Key、缺 Key、schema 响应和 safety refusal 定向测试通过。pipeline/protocol 196 项通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1483 项运行、9 项 Windows 能力跳过、0 失败（155.614 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（221.694 秒，退出码 0）。E2E 输出的 content-filter traceback 属于预期负向 fixture。
- `边界` 所有 HTTP 测试只访问本机 loopback；未请求真实 Google/Provider。官方说明 Interactions API 是 Google Gemini API 的默认、推荐新项目使用接口；generateContent 仍受支持，但前沿长时/agent 能力预期优先落在 Interactions。[Google 官方公告](https://blog.google/innovation-and-ai/technology/developers-tools/interactions-api-general-availability/)
- `未验证` 真实 Google account/model access、服务端实际 schema 接受、质量、费用、延迟和配额均未验收。生产 fallback model 仍为既有 `gemini-3.1-flash-lite`；本轮只切协议，不声称模型升级或效果提升。
- 下一步：继续 R8b 跨职责 payload × complexity × source/protocol preflight 矩阵；Gemini G3 继续等待获批 development/held-out 数据、接收用途/类别授权、独立标签、预算和预设门槛。

## 2026-11-27 Gemini fallback 按实际路由读取凭据

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。保留既有 tracked/untracked 修改；受保护 freshness JSON 未读取。
- `已修复` `validate_provider_configuration()` 不再仅因 `PROVIDER_DATA_POLICY["gemini"]` 有 `source_text` grant 就读取或要求 `GEMINI_API_KEY`。密钥只加入实际配置 route 的 required-key 集合；启用 Gemini fallback 时，每个 eligible stage 仍先通过 grant/来源检查才读取 Key。运行时 `_call_gemini()` 也会在 Key 前重复校验授权。
- `已验证` 新增回归先在旧实现上失败，确认未使用 grant 也会调用 `get_api_key("GEMINI_API_KEY")`；修复后通过。三个 fallback/preflight 定向测试通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1481 项运行、9 项 Windows 能力跳过、0 失败（161.311 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（227.007 秒，退出码 0）；负向 content-filter fixture 会打印预期 traceback。
- `边界` 测试 HTTP 只访问本机 loopback；未连接真实 Provider，未读取真实凭据或项目文本。本次未改变 fallback 授权范围/触发条件，也未改 Decision/Embedding 生产策略。
- 下一步：继续审计各 API 职责的实际 payload、复杂度触发和 route preflight 一致性。Gemini G3 仍需要获批 development/held-out 样本、接收用途/类别授权、独立标签、预算和预设门槛。

## 2026-11-27 Gemini fallback 授权前置修复

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树已有大量 tracked/untracked 修改，均保留；本增量只改 Gemini fallback 的凭据读取顺序、两项回归测试和相关状态/交接文档。未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已修复` `UnifiedAgent.call()` 不再在授权校验前读取 `GEMINI_API_KEY`；`_call_gemini()` 先核对 Gemini 的数据类别 grant 与模型来源，再读取 Key，并在授权通过但 Key 缺失时给出明确错误。
- `已验证` 新增两项回归：无授权时 `get_api_key()` 未调用；授权后无 Key 时抛出可识别配置错误。两项定向测试通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1480 项运行、9 项 Windows 能力跳过、0 失败（165.568 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（229.926 秒，退出码 0）。runner 打印的 content-filter traceback 属于预期负向 fixture。
- `边界` 所有 HTTP 测试请求均指向本机 loopback；未连接真实 Google 或其他 Provider，未读取真实 profile/凭据/项目文本。本次只修复显式 Gemini fallback 的授权与 Key 读取顺序，不扩大其类别 grants 或启用范围。
- 下一步：继续 R8b 各职责实际 payload、复杂度触发、模型来源与 route preflight 矩阵；Gemini G3 仍等待获批 development/held-out 数据、接收用途/类别授权、独立标签、预算和预设门槛。

## 2026-11-27 API 授权前置校验与 Gemini Windows 配置复验

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树已有大量 tracked/untracked 修改；保留原有改动，本轮只调整授权时序回归测试、Windows smoke 版本断言和相关状态/交接记录。未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已实现` `pipeline.validate_provider_request_route()` 先校验 Base URL、数据类别 grant 与模型来源，再取 API Key。`UnifiedAgent._call_primary()`、`scripts/auto_extract_knowledge.py`、`scripts/review_knowledge_candidates.py` 与 `scripts/generate_metadata_translation_candidate.py` 已在各自请求路径使用该顺序；旧 profile 的 grant 不足时拒绝而不扩权。
- `已修复` 全量回归发现 `tests.test_book_bundles.BookBundleTests.test_verified_bundle_knowledge_generation_review_and_publication` 的合成 provider 没有声明新的授权/来源前提。只为该测试夹具添加 `source_text`/`book_knowledge` grants 与合成 overseas 来源，运行时门禁保持不变；该完整 bundle 生成、审核、发布测试现已通过。
- `已修复` `tests/run_windows_api_pool_tui_smoke.py` 的 Gemini Decision/Embedding 版本断言和成功信息改为引用 `api_pool_store.CURRENT_PROFILE_VERSION`；Embedding 的保存后断言不再固定为历史 v9。旧 profile v6 输入仍保留为迁移兼容夹具。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_knowledge_extraction_unit tests.test_knowledge_ai_review tests.test_metadata_translation -q`：272 项通过；Gemini/API/RAG/trial/evaluator 聚焦模块：376 项通过。Windows keyboard TTY `--embedding-binding` 已实跑并保存/回读当前 profile v14、paid 声明、768 维、`source_text` grant、来源证据和隔离 synthetic credential；普通 API route 不变，endpoint 请求为 0。Decision binding 场景也已通过同一当前版本断言。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1478 项运行、9 项 Windows 能力跳过、0 失败（154.198 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败、退出码 0（222.436 秒）；输出中的拒答、段落错配及其他 pipeline 失败来自预期负向 fixture。相关文件 `py_compile` 与 `git diff --check` 通过。
- `边界` Gemini Decision 1 的共享输入多问题能力用于 reviewed-TM 的 relevance/fidelity Noul 重排及隔离 Choice/Score 评测；译文风险 shadow 不改变审核 verdict。Gemini Embedding 2 继续服务 RAG/TM/章节对齐，candidate 不自动替换生产向量。Google 的[Decisions API 公告](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)描述多项 typed decision 共用输入；这解释当前“让 D1 做封闭决策、生成仍由生成 API 承担”的系统边界，不构成项目效果证据。
- `未验证` 本轮没有真实 Google 请求、付费/免费层级核验、质量/召回对照、实际费用/延迟或端到端性能数据。D1 `0.8/0.15` 门槛未经项目人工 gold set 校准。G3 仍等待获批 development/held-out 样本、接收端及用途/类别授权、独立标签、预算和预设门槛。
- 下一步：按 R8b 继续核对其余模型职责的真实输入类别、复杂度触发与 preflight；G3 前置条件满足后，先 development 冻结再做 held-out 验收。在此之前不发送项目文本、不调整 D1 阈值、不切换 Embedding snapshot。

## 2026-11-27 R8b 标注/初译数据授权修正与统一 API TTY 复验

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树已有大量 tracked/untracked 修改；只在既有 R8b 工作上增加本次必要修正，未暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已修复` 对照 `pipeline._build_run_context()` 后确认标注/初译静态上下文含 TM 原文/译文对，二者运行时 `UnifiedAgent` 与 preflight 现在都声明 `source_text`、`translation_text`、`book_knowledge`。profile schema v14 将这两个职责的最低授权同步扩展到三类；v1–v13 读取保持原 grants，授权不足时在读取 Key 前拒绝，旧 profile 不静默扩权。
- `已修复` v14 只影响显式新建/重分配或已具有完整三类 grants 的向导保存；仅有旧授权的 API 自动保存不会升级到 v14 或增加 `translation_text`。重分配、清除职责导致类别扩大时，向导先展示并逐 Provider 要求明确确认。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts -q`：173 项通过；`.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：135 项通过；`.venv\Scripts\python.exe -m unittest tests.test_windows_api_pool_tui_smoke -q`：7 项通过。`--new-profile-complex` 和 `--unified-keyboard-save-profile` 两条 Windows keyboard TTY 隔离场景均通过；后者核对 v14、职责、三类授权、synthetic credential 隔离并确认 endpoint 请求数为 0。首次 unified TTY 重跑暴露的是 runner 仍按 v6 计算预期 grants；修正测试断言后完整键盘路径通过。
- `已验证` 整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1476 项运行、9 项 Windows 能力跳过、0 失败（163.089 秒）；仓库 runner `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败、退出码 0（235.662 秒）。E2E 输出中的内容过滤、段落数不匹配和类似错误来自预期负向 fixture，runner 最终通过。相关文件 `py_compile` 与 `git diff --check` 已通过。
- `范围` 未调整 Gemini Decision 1 的生产阈值/审核策略或 Gemini Embedding 2 的 identity、快照和路由，也没有真实 Google/Provider 请求。本地 Gemini 集成、评测与 Windows 配置路径仍是当前树已有功能；质量/召回、费用、外网延迟和端到端性能未由本轮证明。
- 下一步：完成全量验证并更新项目状态/路线图/handoff；之后按 R8b 计划继续职责输入分类和 normal/complex route preflight。Gemini G3 仍等待获批 development/held-out 样本、接收端/用途授权、独立标签、费用上限及预设门槛。

## 2026-11-27 R8b 风险判级与显式复杂度选择基础

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树包含此前已有的大量 tracked/untracked 修改；本增量只改 `utils.py`、`pipeline.py`、对应契约测试与状态文档，未暂存、提交、重置或清理。受保护 freshness JSON 未读取。
- `已实现` `utils.classify_provider_data_exposure()` 根据实际声明的数据类别判级：`source_text`、`translation_text`、`book_knowledge`、`evaluation_samples` 全部为 `high`；无类别为 `unknown`；当前 `LOW_EXPOSURE_DATA_CATEGORIES` 为空，因此没有任何 payload 可被误判为 `low`。未知类别仍拒绝。
- `已实现` `require_provider_data_authorized()` 复用统一判级；非空 high/unknown payload 只有模型来源显式 `overseas` 才通过，类别 grants 仍逐项检查。无类别外部请求仍由原有“必须声明类别”规则拒绝；无内容 loopback 兼容行为保持不变。
- `已实现` `select_model_for_complexity()` 只把正常任务映射到必需常规模型，把 complex 映射到明确配置的复杂模型；缺少复杂模型返回未配置，不隐式复用 normal。校对 stage trace 记录 `route`、`complexity`、`data_exposure` 和严重度触发原因，不记录请求正文。
- `已验证` 6 个相关 unittest 模块 399 项通过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1470 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、退出码 0（225.292 秒）。`.venv\Scripts\python.exe -m py_compile utils.py pipeline.py tests\test_pipeline_contracts.py` 与 `git diff --check` 通过。
- `已验证` Windows keyboard TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile-complex` 在隔离临时 profile 中完成两个 synthetic API、独立复杂校对 route、overseas 来源声明、两组 grants、v13 保存/回读及离线探测菜单；未发出 Provider 请求。
- `范围` 这是 R8b 的共享判级与校对复杂度选择基础，不是完整跨职责路由：除严重校对外仍没有其他复杂 role；low whitelist 仍空；reasoning intent 未映射；所有实际内容请求仍依靠逐 Provider grants 和现有 preflight。未改 profile schema、D1 阈值、Decision 审核用途或 Embedding identity/snapshot。
- `未验证` 无真实 Google/Provider 请求、模型质量、成本、服务延迟、Embedding 召回或端到端性能结果。Gemini G3 仍需获准 development/held-out 样本、独立标签/仲裁、接收端与用途/类别授权、预算及预设门槛；输入到齐前不发送项目文本。
- 下一步：继续将判级/复杂度策略接入已有职责的统一 route preflight，并逐项验证复杂模型资格、授权、协议与拦截不回退；保持 low whitelist 为空。G3 独立等待外部验收前置条件。

## 2026-11-27 Windows API 向导复杂校对职责

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作树已有大量 tracked/untracked 修改；本增量仅更新状态、路线图、开发记录、模型配置计划和 handoff 文档，不暂存、提交、重置或清理；受保护 freshness JSON 未读取。
- `已实现` 新建 API 向导可 opt-in `COMPLEX_PROOFREAD_MODEL`，只接受与 proofread/final-review endpoint/model 独立且显式登记为 overseas 的候选。profile v13 保存绑定；授权确认先于 Key 读取；旧 profile 不会因读取自动增加职责。运行时仅在常规校对报告 `severe` 后调用一次，无自动 fallback。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_runtime tests.test_pipeline_contracts tests.test_windows_api_pool_tui_smoke -q`：318 项通过（18.764 秒）。相关 Python 文件 `py_compile` 通过。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_embedding_provider_unit tests.test_gemini_embedding_batch tests.test_rag_engine_unit tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_tm_decision_labeling tests.test_tm_decision_label_agreement tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation tests.test_translation_decision_shadow -q`：284 项通过（30.217 秒）。SDK HTTP contract fixture 仅访问测试启动的 `127.0.0.1` loopback。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile-complex`：Windows keyboard TTY 新建临时 profile，选择复杂复核 API，录入 synthetic overseas 来源、确认 grants、保存并回读 v13；断言职责、来源、授权、凭据与 profile 不含 Key 均符合预期。选择离线继续/保存路径，没有真实 Provider 请求。
- `边界` 本增量没有修改 Gemini D1/Embedding 运行策略或 TM snapshot。D1 reviewed-TM 重排与风险 shadow、受控 Choice/Score 评测，以及 Embedding 2 的 RAG/TM/章节对齐和离线评测仍为当前工作树实现；真实模型质量、Embedding 召回、费用、服务延迟及端到端性能仍未验证。G3 前置条件见上方 Gemini 检查点。
- `下一步` R8b 定义并测试跨职责风险/复杂度矩阵；低暴露白名单和 reasoning effort 映射独立后置。若推进 Gemini G3，先取得获准 development/held-out 数据、Google 接收端与用途授权、独立标签、预算和预设门槛；条件未满足前不发送项目文本。

## 2026-11-27 Gemini Decision / Embedding 当前树集成复验

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区已有大量 tracked/untracked 修改；本轮保留全部既有改动，只更新本记录、状态/路线图/续接文档，没有暂存、提交、重置或清理，也未读取受保护 freshness JSON。
- `已验证` Gemini Decision/Embedding、RAG、API pool/runtime/probe、trial/evaluator 共 13 个 unittest 模块：381 项运行、0 失败。运行时 Python 文件未修改；相关 Python 模块 `py_compile` 与最终 `git diff --check` 通过。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_translation_decision_shadow_tui_smoke.py` 经 Windows 键盘 TTY 完成统一菜单、双重确认及一次 synthetic Decision 请求；实际 SDK HTTP 仅到随机 `127.0.0.1` loopback。完成 ledger、hash binding 与 run/review/publish 不变性断言通过，外部 Provider 请求为 0。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1463 项运行、9 项 Windows 能力跳过、0 失败（158.200 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败、退出码 0（232.409 秒）。E2E 的 content-filter 与段落映射异常日志来自预期负向 fixture。
- `范围` 本轮确认当前树已有 D1 reviewed-TM 保守重排、独立译文风险 shadow、Choice/Score 受控评测，以及 Embedding 2 RAG/TM/章节对齐与隔离评测能力；未改运行时策略、阈值或 TM snapshot。所有模型请求测试均为 synthetic/loopback，不加载真实用户凭据或项目书籍/TM 数据。
- `未验证` 没有真实 Google 请求、人工 gold/held-out 质量结果、账单、真实服务延迟、召回增益或端到端翻译性能证据。RAG 查询缓存与 single-flight 不代表当前逐章串行 pipeline 已加速。
- `下一步` G3 需数据所有者提供仓库外获准 development/held-out 样本及独立人工标签，并确认 Google 接收端/项目层级、用途与数据类别授权、费用上限和事先量化门槛。此前保持 D1 当前保守策略、shadow 仅提示、Embedding identity/snapshot 不切换。

## 2026-11-27 Windows API 向导隔离与 Google loopback TTY 复验

- `已修复` Windows API TUI smoke 的 direct wizard 调用现在用进程内 stub 拦截 `translator_cli.run_session`；误确认工作流 handoff 会失败关闭，不会启动主菜单或访问真实配置。统一 CLI dispatch smoke 使用独立子进程和临时 `LOCALAPPDATA`，不受此保护替身影响。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe-google`：Windows 键盘 TTY 接受隔离 synthetic profile，经已保存 API 池管理执行 Google Interactions 模型目录查询、方向键选择模型并保存、一次固定合成文本请求，再拒绝进入工作流菜单并退出。Harness 对随机 `127.0.0.1` loopback 精确断言一个 `GET /v1beta/models` 和一个 `POST /v1/interactions`，均为成功响应；不是 Google 请求。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool tests.test_api_pool_runtime tests.test_windows_api_pool_tui_smoke tests.test_translator_cli -q`：316 项运行、1 项平台能力跳过、0 失败。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1453 项运行、9 项 Windows 能力跳过、0 失败（155.117 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、退出码 0（228.411 秒）。负向 fixture 输出的内容过滤/段落映射错误为预期结果，所有 HTTP 只到本机 loopback。相关 `py_compile` 和 `git diff --check` 通过。
- `配置恢复记录` 一次较早的 TTY 操作误在“是否继续到工作流菜单”提示输入 yes，进入使用当前 profile 的 API 管理流程并将本机 profile 从 schema v3 自动迁移到 v6。之后用迁移工具自动生成的 v3 备份恢复 profile，备份保留；只核对 profile 与备份文件长度、时间戳一致（各 1625 bytes），没有独立计算 hash。按代码调用路径判断，向导可能曾把 profile 中的凭据载入该进程内存；本轮未打印或记录凭据值，未发出 Provider/Google 请求。后续成功 smoke 均使用临时隔离 profile。
- `限制` 此验证证明 Windows 交互与本地协议契约，不证明真实 endpoint/账户/模型身份/费用/翻译质量。profile 恢复未经散列独立校验；不要删除保留的 v3 备份，也不要将真实 profile 用于 smoke。
- `下一步` 继续 API/TUI 测试时使用 runner 管理的临时 profile；若配置所有者要恢复旧程序兼容性，先核验当前 profile/备份状态。Gemini D1/Embedding 2 的真实质量试点仍需获批数据、接收方/用途授权、预算、独立标签和预设门槛。

## 2026-11-27 Gemini Embedding 2 同 query 并发 single-flight

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区已有大量 tracked/untracked 修改，全部保留；本增量只改 `rag_engine.py`、RAG 单测和相关状态/架构/路线图/交接文档，未暂存、提交、重置或清理，也未读取受保护 freshness JSON。
- `已实现` 同一个 `RAGEngine` 生命周期里，对相同已验证 Embedding route + 精确 query 的并发 cache miss 共用一个 in-flight future，只由 leader 发起向量请求；其余调用等待并取得同一向量副本。路由配置摘要与逐实例随机 HMAC query 指纹仍构成缓存/flight key，不持久化原文或 Key。
- `已保持` 每次调用均先运行 `validate_embedding_request`，所以 grant、Google tier、Key 与 route 检查仍在 cache/flight 命中前执行。只有 identity 与当前配置兼容的 leader 结果进入最多 64 项 LRU；异常不缓存、同批等待者共享失败，flight 被移除，后续独立调用可重试。不同 query、配置或 `RAGEngine` 不合并；TM 文档向量和 Decision 请求不受影响。
- `已验证` 修改前 `.venv\Scripts\python.exe -m unittest tests.test_rag_engine_unit -q`：48 项通过。修改后同命令：50 项通过；新增并发成功单请求与并发失败共享/后续重试用例。测试使用合成向量和同步事件，不访问 Provider。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1452 项运行、9 项 Windows 能力跳过、0 失败（155.647 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败、退出码 0（222.235 秒）；负向 fixture 中 content-filter 和段落错配日志符合预期。`py_compile` 和最终 `git diff --check` 通过。
- `未验证` 仓库当前 `TranslationPipeline.run_all` 逐章顺序执行；本优化提供共享 RAGEngine 被并发调用时的去重保证，不应宣称当前完整翻译命令已获得可测端到端加速。真实 Google 延迟、费用、吞吐、质量及多进程去重仍未验证。
- `下一步` 与其他 Gemini 质量工作相同，G3 仍需获批 development/held-out 样本、接收端/用途授权、独立标签、预算和预设门槛；本增量不改变 D1 策略或 Embedding snapshot。

## 2026-11-27 Gemini Decision shadow Windows keyboard TTY 闭环

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区在本增量前已有大量 tracked/untracked 修改；保留全部既有状态，未暂存、提交、重置或清理，也未读取受保护 freshness JSON。
- `已实现` 新增 `tests/run_windows_translation_decision_shadow_tui_smoke.py`，用合成 run、policy、profile 与进程内凭据替身，实际驱动 Windows keyboard TTY 的统一 CLI 菜单和 Gemini Decision shadow 双重确认。SDK client 固定指向随机 `127.0.0.1` loopback，环境移除外网代理和常见 API Key 变量；credential-store guard 验证测试没有访问 OS 凭据库。请求断言覆盖单次 `POST /v1beta/decisions`、固定问题及精确原文/译文输入；运行后验证 hash-bound content-free ledger 完成、run/policy/manifests 不变、没有发布产物，外部 Provider 请求数为 0。
- `已修复` 首次真实 TTY loopback 执行发现 Decision SDK 成功回调比持久化 result schema 多携带 `google_data_tier`。`translation_decision_shadow.py` 现要求该 tier 与已准备记录一致后才完成 attempt，并仅持久化既定结果字段；新增 tier mismatch 回归使 attempt 保持 `sent_unknown`、不记录结果。runner 同时按结构解析 Decisions `input` 内层 JSON，避免仅依赖 SDK 转义后的文本表示。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_translation_decision_shadow_tui_smoke.py`：实际键盘 TTY + Google SDK loopback 一次请求通过，ledger 和不变性断言通过。`.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_api_pool_runtime tests.test_translation_decision_shadow tests.test_translator_cli -q`：159 项运行、1 项平台能力跳过、0 失败。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1450 项运行、9 项 Windows 能力跳过、0 失败（158.985 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败、退出码 0（234.521 秒）；输出中的 content-filter 与段落数错配来自预期负向 fixture。所有相关 HTTP 请求仅到本机 loopback。
- `已验证` `.venv\Scripts\python.exe -m py_compile translation_decision_shadow.py tests\test_translation_decision_shadow.py tests\run_windows_translation_decision_shadow_tui_smoke.py` 与追加全部记录后的 `git diff --check` 均通过。
- `边界` 本 smoke 使用完全合成数据、临时 profile 和 loopback 响应，不访问真实 Google、Credential Manager、项目 profile、书籍/TM 数据；不证明端点可用、账单/延迟、风险准确率或质量提升，也不改变审核 verdict、返工、排序、审批、发布或 Embedding snapshot。
- `下一步` G3 质量评估仍需数据所有者提供获准 development/held-out 样本、用途与接收端授权、独立标签、预算和预设门槛。完成前不将 D1 shadow 信号用于自动复审/返工/发布，不以本地 mock 宣称质量收益。

## 2026-11-27 Gemini Decision 译文风险 shadow

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。当前工作区在本次续接前已含大量 tracked/untracked 修改；本增量只补充 Gemini Decision shadow 实现和相关文档，未暂存、提交、重置、清理或读取受保护 freshness JSON。
- `已实现` 新增 `translation_decision_shadow.py` 和 `scripts/run_translation_decision_shadow.py`。它复用 AI review 的 run/source/current candidate/policy loader；preview 只返回接收方、哈希、修订号和文本长度，不建 sidecar、不读取配置或 Key。发送前需要统一 CLI 本地确认及精确 `SEND`；在每话工作流锁内重验输入身份，配置单独的 Gemini Decision binding 后，最多提交一次请求。
- `已实现` 每话 `AIReviews/<episode_id>/DecisionShadow/` 以 create-only attempt ledger 保存 source/candidate/policy/request/input hashes、固定风险 policy、有限数值信号及状态；不持久化原文/译文、Key、endpoint 或自由文本错误。序列化请求输入上限 24,000 字符，超限拒绝、不截断。已完成/失败终态不自动重发；`sent_unknown` 阻止重试，只有操作者检查 Google request records 并精确输入 `CONFIRM NOT SENT` 后才可创建后续 attempt。
- `已实现` `translator_cli.py` 注册“Gemini D1 译文风险旁路”，并经现有固定 argv 子进程适配器调用。独立 runtime loader 只注入 Decision binding/key，不继承普通生成路由、Embedding binding 或其他 API Key；shadow 从该环境解析 D1 grants 与 `API_TIMEOUT`（默认 10 秒），不调用通用 `Config.load_config`，不读取项目 JSON 或仓库 `.env`。输出不进入 AI final-review report、不改变审核 verdict/返工/发布，不操作 TM 或知识。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_api_pool_runtime tests.test_translation_decision_shadow tests.test_translator_cli -q`：158 项运行、1 项平台能力跳过、0 失败（4.201 秒）。覆盖 D1 请求契约、专用环境、preview 只读、双重确认取消、重复调用复用、未知发送冻结及显式人工消歧、超限拒绝、确认后候选变化拒绝、不读项目配置和 CLI dispatch。
- `已验证` `.venv\Scripts\python.exe -m py_compile gemini_decision.py api_pool_runtime.py translation_decision_shadow.py scripts\run_translation_decision_shadow.py translator_cli.py tests\test_gemini_decision.py tests\test_api_pool_runtime.py tests\test_translation_decision_shadow.py tests\test_translator_cli.py` 与 `.venv\Scripts\python.exe scripts\run_translation_decision_shadow.py --help` 通过。上述 unit SDK HTTP fixture 只请求随机 `127.0.0.1`；没有向 Google/外网发请求，没有加载本机真实 profile/Credential Manager、书籍或译文数据。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1449 项运行、9 项 Windows 能力跳过、0 失败（168.184 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过、0 失败、退出码 0（243.140 秒）；全部 mock HTTP 请求仅发往本机 `127.0.0.1`。`git diff --check` 与本次新增文档标题锚点检查通过。
- `未验证` 本轮没有通过真实键盘 TTY 驱动该新菜单的 loopback send smoke；CLI menu registration/confirmation/argv 有 unittest 覆盖。没有向 Google/外网发请求，没有加载真实用户 profile/Credential Manager，也未发送项目原文/译文。
- `风险与回退` 本地测试不证明 Google endpoint、账单、风险分类准确度、D1 confidence 校准或质量提升。当前没有人工标签或 held-out 对照；不得把信号用作自动通过、返工或发布条件。此动作默认不运行，停用时不调用 CLI/移除菜单即可；失败不影响既有终审/发布记录。
- `下一步` G4a 本地 shadow 入口及 Windows 当前工作树回归已完成。可补一个 Windows keyboard TTY + loopback shadow send smoke；质量分流仍须 G3 的获批 development/held-out 样本、接收方/用途授权、独立标签、预算及预设门槛。

## 2026-11-27 Gemini Decision Windows TTY 配置与 trial 发送闭环

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区存在大量既有 tracked/untracked 修改；本增量仅调整 Windows TTY smoke runner 的 profile 版本断言并追加本记录，其他修改原样保留。
- `已修复` smoke runner 不再硬编码 profile v8，改为与 `api_pool_store.CURRENT_PROFILE_VERSION` 比较；当前代码权威版本为 v12。此次真实交互首次复验暴露的是过期测试断言，并非向导或 trial 执行失败。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_tm_decision_trial_tui_smoke.py --loopback-configure-and-send`：Windows 键盘 TTY 经统一 API 向导配置 Gemini Decision 1 synthetic binding，再经 trial 的双重确认只发送一次请求；真实 `google-genai` SDK 发往随机 `127.0.0.1` loopback 的 `POST /v1beta/decisions` 返回 200，捕获一个 development trial 结果，runner 的外部 Provider 请求计数为 0。profile schema、binding、请求内容/次数、checkpoint/result 脱敏和恢复边界断言均通过。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_trial -q`：20 项通过；smoke runner `py_compile` 和 `git diff --check` 通过。loopback 响应是合成服务结果，不是 Google API。
- `边界与后续` 此项证明 Windows 配置向导到本地 SDK/HTTP 序列化及 trial 持久化的交互闭环，不证明真实 Google endpoint、账户权限、费用、延迟或排序/翻译质量。D1 Choice/Score 仍限受控评测，生产 reviewed-TM 排序边界不变；G3 继续等待获批 development/held-out 数据、用途与接收方授权、预算、独立人工标签及预设门槛。Embedding candidate 不因此切换。

## 2026-11-27 Gemini Embedding 2 RAG 查询向量 LRU

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区已有大量 tracked/untracked 翻译工作流修改；本增量只在 `rag_engine.py`、`tests/test_rag_engine_unit.py` 和相关状态/架构/评测文档中实施，其他改动原样保留。未暂存、提交、重置或清理文件，未读取受保护 freshness JSON。
- `已实现` 每个 `RAGEngine` 限制最多 64 条 query vector。键包含完整已验证 embedding config 的 SHA-256，以及由逐实例随机 HMAC key 派生的精确 query 指纹；只在该进程实例内保存向量和 identity，不落盘、不保存 query 明文或 API Key。超过容量时按 LRU 淘汰。
- `已实现` 每次查询，包括缓存命中，都调用 `validate_embedding_request` 重查当前 route、来源数据 grant、Google 数据层级和 Key；命中向量还须通过 `is_compatible_embedding` 与当前 route identity 匹配。配置不匹配的 entry 会删除并重新请求。缓存不用于文档批处理，不改 Decision 输入、评分、余弦结果或候选顺序；该记录形成时并发首次 miss 仍可能重复请求，已由本文件顶部较新的 single-flight 增量补齐。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_rag_engine_unit -q`：48 项通过；`.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_rag_engine_unit -q`：98 项通过。新用例覆盖相同 query 命中、撤销授权/移除 Key/Google tier 变 unknown 后 cache hit 仍拒绝、768/1536 维配置隔离及容量为 2 时的 LRU 逐出。扩展门禁断言后重跑 RAG 48 项通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1436 项运行、9 项 Windows 能力跳过、0 失败（158.439 秒）。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过、0 失败（230.151 秒，退出码 0）；输出中 content-filter、段落数量不匹配等失败来自预期负向 fixture。真实 Google 服务不在验证范围。
- `评测边界` RAG cache 只优化同一对象生命周期中的精确重复 query。排名采集器直接调用 provider，不经此 cache，因此 paired query latency 口径不变。上述测试只证明调用抑制与路由/授权契约，不测量真实 API 延迟、成本、召回或译文质量；当前没有真实 Gemini 请求。
- 后续仍按 G3 前置条件执行：数据所有者批准评测样本、Google 接收端与用途/类别、预算、人工标签责任和 held-out 门槛后，才进行真实质量评估。生产 D1 policy 与 Embedding snapshot 均不因本缓存增量而改变。

## 2026-11-26 R7c Metadata translation 独立职责

- 基线：Windows PowerShell checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，branch `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作树已有大量相关及无关的 tracked/untracked 修改；均原样保留，未暂存/提交/重置/清理，未读取受保护 freshness JSON。
- `已实现` `api_pool_store.py` 当前 profile schema 升至 v12，增加 `METADATA_TRANSLATION_MODEL`；该职责的最小 grant 为 `source_text`。API 向导、runtime 环境清理/注入、diagnostics 和 CLI route 预检都已接通。旧 v1–v11 profile 读取时不自动增加角色；显式重分配才保存为 v12。
- `已实现` `scripts/generate_metadata_translation_candidate.py --execute` 只接受保存的 `pool:<slot>` metadata route，并在读取 API Key 前核对 provider、请求 model、endpoint fingerprint、protocol 和 capability digest；统一 CLI 仅提供通过来源类别、已登记 capability 与海外来源门禁的 metadata role route。已有预算、tokenizer/context、确认和 freshness 检查不由本增量绕过。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_translator_cli tests.test_metadata_translation -q`：329 项通过、1 项平台能力跳过。`.venv\Scripts\python.exe -m unittest tests.test_windows_api_pool_tui_smoke tests.test_gemini_decision tests.test_embedding_provider_unit tests.test_rag_engine_unit -q`：85 项通过。测试使用合成 profile/凭据或 mock，没有真实 Provider 请求。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1432 项运行、9 项 Windows 能力跳过、0 失败（162.471 秒）。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile`：在 Windows 键盘 TUI 中新建双 API 临时 profile，选择全部九项职责（仅初译绑定 secondary），保持可选终审/备用未配置，确认 grants、保存并回读 v12；离线保存路径没有发送 Provider 请求。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py --m1-loopback`：键盘菜单选择 metadata 专用 route，完成只读预算预检后显式确认；仅向随机 `127.0.0.1` loopback 发送一次 synthetic 请求，生成 8 字段 `review_pending` 候选，覆盖字段 ID 精确、无章节正文、来源计划字节不变。没有请求真实 Provider。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过，237.221 秒，退出码 0。控制台中的 content-filter、段落数错配和写盘异常来自预期负向 fixture；请求只到本机 mock server。真实服务和翻译质量不在本地 mock 的证明范围内。
- `风险与回滚` profile v12 不兼容读取它的旧版程序；没有自动反向迁移。恢复旧程序前须在配置所有者控制下另行恢复兼容 profile；本任务不改本机真实 profile 或 Credential Manager。旧 v1–v11 在新代码下可读且保持原职责。
- `下一步` R7c 本地实施与验证闭环完成；继续 R8 风险/复杂度路由。Gemini Decision 1/Embedding 2 的真实质量/召回 G3 仍等待获准样本、用途授权、标签、预算和预设门槛。

## 2026-11-26 Gemini Decision / Embedding saved-binding TTY probe

- 基线：Windows PowerShell 工作树 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；已有大量 tracked/untracked 修改，全部保留。本增量只修改 API probe 的 Google HTTP 状态归类和 Windows API smoke runner/测试；未读取受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json`。
- `已验证` 通过 Windows 交互 TTY 从已保存 profile 进入 Decision 1 管理菜单，方向键选择 probe、键入 `yes`，返回管理菜单后继续使用 profile。真实 `google-genai` SDK 只向本机 loopback 发一个 `POST /v1beta/decisions`；profile 字节不变，Key 未写入 profile。
- `已验证` 同一 TTY 路径通过 Gemini Embedding 2 saved binding 实际请求。安装的 `google-genai 3.6.1` 在 Developer API 的单项 `embed_content(contents=[...])` 调用中使用 `POST /v1beta/models/gemini-embedding-2:batchEmbedContents`，请求包含单个 `requests[]` 项和已保存的 768 维输出配置；loopback 返回一个 768 维向量。此端点归属由本机 SDK 源码和该 loopback 请求验证，不代表真实 Google 服务可用。
- `已修复` 同一 TTY 429 演练显示 Decision SDK 错误以 `status_code` 暴露 HTTP 状态，而 Embedding SDK 的 `google.genai.errors.APIError` 用整数 `code` 暴露状态。`api_pool_probe._google_probe_error()` 现依次读取 `status_code`、response `status_code` 与整数 HTTP `code`，并验证范围；Embedding 429 不再误报 `provider_error`，UI 显示 `rate_limited`。
- `已验证` 两项服务各自的 Windows TTY 429 场景均只发一个 SDK 请求，显示限流错误，保留 profile 字节与 binding。已保存 binding 的键盘探测接受/拒绝、凭据延迟读取和 profile 不变回归由 API 池单测覆盖。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_windows_api_pool_tui_smoke tests.test_api_pool_probe tests.test_api_pool -q`：162 项通过；SDK loopback 覆盖 Decision/Embedding 429 单请求。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1428 项运行、9 项 Windows 能力跳过、0 失败。`.venv\Scripts\python.exe -m py_compile api_pool_probe.py tests\test_api_pool_probe.py tests\run_windows_api_pool_tui_smoke.py tests\test_windows_api_pool_tui_smoke.py`、`git diff --check` 通过。
- `未验证` 四个 SDK/TTY smoke 都重定向到 `127.0.0.1`，没有请求 Google、访问真实 Credential Manager/profile、TM 或书籍文本；这些结果不证明真实 endpoint 可用、质量、配额、计费或持续服务。Decision/Embedding 的 G3 仍需获准 development/held-out 数据与人工标签、Google 接收项目/用途授权、预算和预设门槛。

## 2026-11-26 Gemini Decision / Embedding 配置连通性探测

- `已实现` 已保存 API 池中的 Gemini Decision 1 与 Gemini Embedding 2 管理菜单现在提供可选 `probe`。用户须在请求前明确输入 `yes`；探测只发送固定 synthetic 输入，不带书籍/TM 数据，不自动重试或回退，不保存响应正文，也不改写 profile。Decision 检查有效 Noul 与 confidence；Embedding 检查一个有效向量、明确截断标记和已保存维度。
- `已实现` 两项探测分别使用 `google-genai` `v1beta` 模型专用端点，单次 timeout 为 10 秒、`HttpRetryOptions(attempts=1)`。用户取消时不会加载凭据；请求后仅打印模型、延迟及可用的向量维数。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_windows_api_pool_tui_smoke -q`：160 项通过。覆盖 Windows keyboard TUI 方向键进入两类管理菜单、确认/拒绝、profile 字节不变、Key 不出现在输出、Decision SDK loopback 200 响应解析及 429 只发一次；请求只到 `127.0.0.1`。
- `已验证` 受影响 Python 文件 `py_compile` 与 `git diff --check` 通过。
- `未验证` 没有调用真实 Google endpoint 或读取真实 profile/凭据、TM/书籍文本。probe 成功仅证明一次 synthetic 请求在当前 endpoint/Key/模型组合下得到结构有效响应；不证明模型质量、账户余量、持续可用性、服务条款或真实账单。G3 仍须获准样本、用途/类别授权、预算和预设质量门槛。

## 2026-11-26 Gemini Embedding 2 截断回执失败关闭

- `已实现` 同步 Google embedding 路径和异步 batch 候选路径现在检查响应级 `truncated` 与逐 embedding `statistics.truncated`。只有 Provider 明确报告截断时才拒绝结果；异步候选任务转为 `failed`，不产出候选向量。batch 仍使用原有脱敏校验错误。
- `已验证` `tests.test_embedding_provider_unit tests.test_gemini_embedding_batch tests.test_api_pool_runtime`：43 项通过，覆盖同步响应标记、逐向量统计标记、异步 batch 状态失败及 API v11 双 binding 回读。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1413 项运行、9 项 Windows 能力跳过、0 失败（142.913 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（212.095 秒，退出码 0）。
- `边界` 未调用真实 Google Developer API。当前 `google-genai` SDK 文档把截断统计标记为 Vertex 专用；本保护只处理将来/兼容响应中确实存在的 `true` 标记，不是逐项 token 预检，也不能证明 Developer API 会发出这些字段。
- `下一步` 超过 8,192-token 单项输入的 Developer API 行为及可用预检仍未知；须先在获准的 Google 项目、预算和 synthetic 输入下验证，不用字符数近似 token 数。

## 2026-11-26 API 池 v11 Gemini Embedding binding 加载修复

- `已修复` profile v11 可合法保留 Decision/Embedding binding，但独立 `_embedding_binding_from_profile()` 读取版本白名单止于 v10。启用知识审核职责并写入 v11 后，`load_saved_embedding_environment()` 会错误返回 `None`，导致 Gemini Embedding 2 不进入 RAG/Embedding 子进程环境。现在该加载器同时接受 v11；不改 profile schema、授权、凭据或向量身份。
- `已验证` `test_saved_embedding_binding_survives_profile_v11` 先复现环境返回 `None`；现使用同一 v11 profile 同时保存 Decision 1 与 Embedding 2 binding，并确认独立 Decision/Embedding 加载路径都向 Provider 子进程提供正确模型配置和各自 Key，profile 文件不包含两把 Key。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_runtime -v`：9 项通过；`tests.test_api_pool`：119 项通过；`tests.test_embedding_provider_unit tests.test_rag_engine_unit`：66 项通过。最后一组 HTTP 请求只访问测试启动的 `127.0.0.1` loopback。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1411 项运行、9 项 Windows 能力跳过、0 失败（141.778 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过（213.256 秒，退出码 0）；运行器日志中的 content-filter 和段落数量失败来自预期负向 fixture，HTTP 只访问 loopback mock server。
- `未验证` 本增量未访问真实 Google endpoint、用户 profile/凭据、TM 或书籍文本；真实模型质量、召回、费用和延迟仍无证据。
- 后续仍需 G3 获准的 development/held-out 样本、独立标签、Google 接收用途/类别授权、预算和预设门槛；满足前不改变 D1 阈值、不扩展生产职责、不切换 Embedding snapshot。

## 2026-11-26 Gemini Decision / Embedding 当前树全量复验

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区已有大量 tracked/untracked 修改；本轮未改运行时代码、未暂存/提交/重置/清理。受保护 freshness JSON 未读取或修改。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1410 项运行、9 项 Windows 能力跳过、0 失败（143.479 秒）。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（216.154 秒，退出码 0）。负向 fixture 输出的 content-filter 和段落数量异常是预期用例；HTTP 均指向该 runner 的本机 mock server。
- `已复核` Windows API pool、RAG、D1/Embedding adapter、Decision/Embedding evaluator、候选重建及 TTY 集成均已有本地代码和测试。Decision 生产用途仍仅为 reviewed-TM 候选内 Noul relevance/fidelity 排序；Choice/Score 只用于受控 trial。Embedding 2 用于 RAG/TM/章节对齐，异步 Batch 仅写隔离候选。
- `已核对` Gemini Interactions 是普通生成 API；Decision 与 Embedding 使用各自模型专用 Google API。`google-genai 3.6.1` 将 `auto_truncate` 和逐项截断统计限定为 Gemini Enterprise Agent Platform；Developer API 路径不能显式传入该参数。
- `未验证` 本轮没有连接 Google、读取真实 profile/凭据/TM/作品内容，或测试 >8,192-token Embedding 输入。模型身份/账户权限、超限行为、质量、召回、费用、延迟及吞吐仍未验收；D1 `0.8/0.15` 未用项目 gold set 校准，Embedding candidate 未切换。
- 下一步：先由数据/配置所有者确认获准的仓库外 development/held-out 数据、Google 接收项目与用途授权、费用上限及预设门槛。超限服务行为只用批准的 synthetic 输入单独验证；满足 G3 前不扩展 D1 生产用途、不调整阈值、不切换 Embedding snapshot。

## 2026-11-26 API 池 v11 知识审核职责与整仓复验

- `已实现` 当前 profile schema 为 v11，新增独立 `KNOWLEDGE_REVIEW_MODEL`；其最小 grant 为 `book_knowledge` 与 `source_text`。知识候选审核优先使用该职责，旧 profile 或未配置该职责时兼容回退到 `PROOFREAD_MODEL`。
- `已实现` v1–v11 profile 均可读取，加载时不自动迁移。通过 `/api` 明确重分配职责后才保存为 v11；旧 profile 的 Decision、Embedding、协议和凭据引用不因读取而改写。
- `已修复` API 池职责重分配测试输入和 Windows API smoke 断言仍按 v10/七项职责编写的问题；仅调整测试夹具，未改变运行时迁移或路由策略。
- `已验证` API pool/diagnostics/runtime、Windows API smoke、CLI 与知识审核定向回归：297 项运行、1 项 Windows 能力跳过、0 失败。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1410 项运行、9 项 Windows 能力跳过、0 失败（146.498 秒）。
- `已验证` Windows PTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile` 完整走通双 API 新建、八项职责绑定、终审/备用留空、grant 确认、隐藏 synthetic Key、离线 endpoint 菜单、profile 保存及 v11 回读。使用临时目录和进程内凭据后端，未触碰 Windows Credential Manager 或外部 endpoint。
- `已验证` 当前 Gemini/API/RAG/evaluator/Windows API smoke 定向命令 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_embedding_provider_unit tests.test_gemini_embedding_batch tests.test_rag_engine_unit tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation tests.test_windows_api_pool_tui_smoke -q`：359 项通过。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过，215.107 秒，退出码 0。输出里的 content-filter 与段落数量错误来自预期负向 fixture。
- `未验证` 未请求真实 Google、读取真实 profile/凭据或项目文本。Gemini 质量、真实端点、费用、延迟与 Embedding 召回验收仍待 G3 获准样本、标签、接收用途、预算和预设门槛。

## 2026-11-26 Gemini 评测章节 cluster-bootstrap

- `已实现` 新增 `tm_evaluation_statistics.py` 和仓库外匿名 query-group sidecar `translatorai.tm-evaluation-query-groups.v1`。要求覆盖所选 dataset 的每条 query、数据集 ID 匹配且 group 不跨 development/held-out；不接受章节名、路径或文本。
- `已实现` D1 evaluator 输出 Decision/Choice/Score 相对 cosine 的 usable top-1 paired delta 和已观测请求延迟均值的章节 cluster-bootstrap percentile 95% 区间；Embedding evaluator 输出 candidate 相对 baseline 的 usable top-1 delta 和配对 query latency delta 区间。默认 2000 次、seed 0；配置范围分别为 100–20000 和非负整数，每份报告最多处理 2000 万 metric-group draws。无观测或分组不足时区间为空；少于 20 个有观测组会产生 warning。
- `已实现` 两个 evaluator CLI 和统一 `/tm-decision-evaluate`、`/tm-embedding-evaluate` 现可接收仓库外 sidecar；不提供 sidecar 时保持原报告 schema。D1 报告升级为 v5/v6（是否附人工评分），Embedding 报告升级为 v3；query/group ID 和 grouping policy 不进入输出。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_evaluation_statistics tests.test_tm_decision_evaluation tests.test_tm_embedding_evaluation tests.test_translator_cli -q`：175 项运行、1 项 Windows 能力跳过、0 失败。覆盖可复现区间、无观测/单组状态、超计算量拒绝、未知/缺失/重复 query、跨 split 泄漏拒绝、split-only 输出、隐私与统一 CLI 参数。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过。测试请求只发往该 runner 启动的 `127.0.0.1` mock server。
- `已验证` 当时的 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 记录为 1410 项运行、5 项失败、9 项 Windows 能力跳过；这些旧职责顺序/v10 fixture 失败已由上方 2026-11-26 v11 续接修正，修正后的整仓复验为 1410 项运行、9 项跳过、0 失败。
- `未验证` 目前未找到可用的匿名评测工件，没有项目级区间；synthetic fixture 只验证统计实现与数据契约。区间不能校正错误标签、章节分组错误或审核者相关性，也不能替代 held-out、真实服务与成本验收。
- `下一步` 获准样本整理成 gold 与完整 query-group sidecar 后，先只看 development 并冻结候选/门槛，再按既定 G3 流程一次性评估 held-out；未满足授权前不发起 Google 请求，不改变 D1 生产阈值或切换 Embedding snapshot。

## 2026-11-26 Gemini Decision / Embedding 评测充分性复核

- `已复核` 在仓库及其上级 TranslatorAI 工作区按 Decision/Embedding trial、gold、human-score、ranking 常见文件名搜索，没有找到预生成匿名评测 JSON；没有读取项目 profile、凭据、TM 或书籍正文。用户提到的评测产物若位于其他目录，本轮无法定位。
- `已复核` 现有评测可做固定 reviewed-TM 候选集内的排序对照，但不能单独证明最终译文质量、完整语料 recall 或候选池之外的收益。Embedding collector 仅保留双方各自 Top-8 并集；章节对齐仍由 anchor/Gale–Church 决定，Embedding 用于已配对原文向量化。
- `已复核` 审核时的 Decision/Embedding evaluator 仅输出点估计且没有章节级处理；本文件上方同日新增的 cluster-bootstrap 只补统计区间，不建立实际样本量门槛或审核身份认证。D1 有双审核者标签一致性工具但无法认证审核者；Embedding gold 没有同类一致性报告。
- `已复核` latency 指标不等于端到端性能：Decision 计时一次 SDK 请求；Embedding 按 baseline-first 固定顺序串行计时单次 query 请求加本地排名。尚未测并发吞吐、稳定尾延迟、索引构建时间/大小/账单或翻译输出质量。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_evaluation tests.test_tm_embedding_evaluation -q`：39 项通过（0.263 秒）。该命令只执行本地合成 fixture；未运行 trial、labeling、collector 或任何可能联网的命令。
- `结论` 现有离线代码具备 G3 采集与汇总的主要骨架，但没有可分析项目样本，也不足以凭单个点估计决定生产切换。详细测量边界见[Decision 评测](../../decision-ranking-evaluation.md#当前证据与测量盲区2026-11-26)和[Embedding 评测](../../embedding-ranking-evaluation.md#当前证据与测量盲区2026-11-26)。
- `下一步` 需要提供匿名 development/held-out worksheet 与排名结果所在目录；若尚未生成，则先准备按章节隔离 split 的匿名样本、双人独立标签与分歧仲裁、完整 TM 相关候选覆盖、真实接收用途授权/费用上限及预先量化门槛。材料准备前不调用 Google、不改 D1 阈值、不切换 Embedding snapshot。

## 2026-11-26 Gemini Decision / Embedding 当前树复验

- `已修复` Windows Gemini TTY smoke 原先用当前 `REWORK_MODEL` 七职责集合构造标记为 v6 的旧 profile，存储层正确将其提升为 v10，导致 D1/Embedding 的旧版本断言失败。旧 profile fixture 现只使用 v6 可表达的六个职责；新建 profile 场景仍覆盖七职责/v10。
- `已验证` 当前 Gemini/API/RAG/trial/evaluator/TUI runner 16 个定向模块重跑：`.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool tests.test_api_pool_runtime tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_align_chapters_unit tests.test_pipeline_contracts tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_tm_decision_labeling tests.test_tm_decision_label_agreement tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation tests.test_windows_api_pool_tui_smoke -q`，516 项通过（25.678 秒）。
- `已验证` Windows PTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --decision-binding` 与 `--embedding-binding` 均通过；分别保存/回读 Decision v8、Embedding 2 v9/768 维绑定，普通生成 route 未变，endpoint 请求为 0。仅使用隔离 synthetic profile/credentials。
- `未验证` 本次未重跑整仓单测或 mock E2E，未访问真实 Google endpoint、用户 profile/凭据或项目数据；G3 质量、费用、延迟与召回验收仍待获准样本、标签、接收用途、预算和预设门槛。

## 2026-11-26 API 池 v10 独立返工职责

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，ahead origin 2。工作区在本增量前已有大量 tracked/untracked 修改；保留全部既有变更，没有暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` 新增 `REWORK_MODEL` profile v10 role，支持 API pool 新建、职责重分配、角色最小 grants、运行环境激活、返工 route 预检和终审身份隔离。API diagnostics 可列出 v10 返工 route；v1–v9 不报告缺少新 role，且 capability lookup 兼容回退到 proofread route。
- `已实现` AI 返工调用优先读 `Config.REWORK_MODEL`，缺少独立值时继续使用 `Config.PROOFREAD_MODEL`。旧 profile 不自动改写；新建 profile 写 v10，v1–v9 只有在向导中明确重分配才升到 v10。v9 合成迁移保留 D1、Embedding 2/维度、现有 route、grants 与凭据绑定。
- `已修复` 新建 profile 分支在无旧配置时未初始化 HTTP 授权集合，导致已配置后加载 Decisions/Embedding 绑定出现 `UnboundLocalError`；现从本次向导配置中提取 endpoint/embedding 的单次 HTTP 确认状态。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_diagnostics tests.test_api_pool_runtime tests.test_pipeline_contracts tests.test_windows_api_pool_tui_smoke -q`：320 项通过。`.venv\Scripts\python.exe -m unittest tests.test_ai_translation_workflow_cli tests.test_translation_review tests.test_kakuyomu_workflow -q`：100 项通过、1 项平台能力跳过。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile` 在 Windows PTY 实际走完双 API 新建、四协议默认选择路径、七项职责（包括 `REWORK_MODEL`）绑定、两组 grant 确认、离线探测菜单、v10 保存和回读；仅使用临时 synthetic profile/credential，Provider 请求为 0。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1391 项运行、9 项 Windows 能力跳过、0 失败（143.217 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（211.230 秒，退出码 0）；content-filter 与段落数异常日志来自预期负向 fixture。相关 Python `py_compile` 和 `git diff --check` 通过。
- `未验证` 没有访问真实 Provider/Google、用户 profile、Credential Manager 中的真实凭据或项目内容。v10 角色配置与 mock 路由不证明真实服务、模型质量、费用或延迟；Gemini Decision/Embedding 仍受 G3 获批数据、用途授权、预算和预设门槛限制。
- `风险与回滚` 当前没有 v10→v9 自动降级；旧版程序无法读取 v10 profile。v1–v9 不受本次加载路径影响；v10 建立后如需代码回退，须保留匹配的可运行版本和 profile/凭据恢复方案，不能只替换旧程序。

## 2026-11-26 Gemini RAG 模型调用异步隔离

- `已修复` `RAGEngine.query_translation_memory` 原为 `async` 接口，但在事件循环线程内同步调用 Embedding 和 Gemini Decisions SDK。检索、同步模型请求与候选排序现由 `asyncio.to_thread` 执行；Decision 的授权、审核 TM 输入限制、失败后 cosine fallback、请求意图和观测回调契约保持不变。
- `已实现` 外层协程取消时先等待已启动的工作线程结束，再传播取消，避免请求或持久化观测在调用方结束后继续游离。该行为与此前同步调用不能及时响应取消的语义一致，同时允许事件循环处理其他任务。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_rag_engine_unit tests.test_pipeline_contracts -q`：206 项通过。新增合成阻塞用例覆盖 Embedding/Decision 请求期间事件循环可继续运行，以及取消时等待 Decision 工作完成；未调用外部模型。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1386 项运行、9 项 Windows 能力跳过、0 失败（145.033 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（217.790 秒，退出码 0）；输出中的 content-filter/段落数异常属于预期负向用例。
- `已验证` `.venv\Scripts\python.exe -m py_compile rag_engine.py tests\test_rag_engine_unit.py` 和 `git diff --check` 通过；所有模型请求均由本地 fixtures/stubs 承接，本次没有 Google 外网请求。
- `已验证` Windows venv 为 Python 3.14.7、`google-genai` 3.6.1、`prompt-toolkit` 3.0.53；`.venv\Scripts\python.exe -m pip check` 返回 `No broken requirements found.`。
- `未验证` 不代表模型延迟或翻译质量提升。D1 `0.8/0.15` 仍待项目 gold set 校准，Embedding candidate 仍未切换，G3 仍需获准样本、人工标签、接收用途/类别授权、预算和预设门槛。

## 2026-11-26 Gemini Decision / Embedding Windows TTY 复验

- `已验证` 当前工作树 Gemini Decision、Embedding 2、RAG、pipeline、API protocol/pool/runtime、TM trial/evaluator/labeling 等 15 个定向模块：`.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool tests.test_api_pool_runtime tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_align_chapters_unit tests.test_pipeline_contracts tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_tm_decision_labeling tests.test_tm_decision_label_agreement tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation -q`，506 项通过。
- `已验证` Windows 键盘 TTY synthetic smoke `tests\run_windows_api_pool_tui_smoke.py --decision-binding` 成功保存/回读 profile v8 Decision binding、双文本 grant 和来源声明；`--embedding-binding` 成功保存/回读 profile v9 Gemini Embedding 2/768 维 binding、`source_text` grant 和来源声明。两者均保持普通生成 route 不变，endpoint 请求为 0。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1383 项运行、9 项 Windows 能力跳过、0 失败（144.666 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（215.990 秒，退出码 0）。E2E 输出中的安全拦截和段落校验 traceback 来自预期负向 fixture。
- `已验证` 本轮相关 Python `py_compile`、`git diff --check` 通过。测试及 TTY smoke 使用 synthetic profile/Key 和本机隔离环境；没有读取真实 profile/凭据、项目文本或 protected freshness JSON，也没有调用 Google endpoint。
- `未验证` 未运行整仓单测或 loopback mock E2E。定向/TTY 验证不证明真实 Google endpoint、账户/层级、质量、延迟、费用或 Embedding 召回收益；D1 `0.8/0.15` 仍未按项目人工 gold set 校准，Choice/Score 仍限受控评测，Embedding candidate 未切换。
- 下一步：继续 G3 的授权 development/held-out 数据与人工标签、接收用途、费用上限和预设门槛；条件满足前不向真实 Google 发送项目数据，不改变 D1 生产策略或切换 TM snapshot。

## 2026-11-26 Gemini Decision 双审核者标注一致性

- `已实现` 新增 `scripts/compare_tm_decision_labels.py`，只读两份仓库外 `translatorai.tm-decision-human-score-labels.v1` sidecar；必须匹配 dataset/index/split/label protocol/score rubric/worksheet digest/query 与 candidate 覆盖，且 reviewer 声明不同。它不打开含原文/译文的 trial 文件，不读取 API profile/凭据、不联网、不写文件。
- `已实现` 输出匿名聚合指标：relevant、translation-faithful、usable 分别计算精确一致率、分歧数和 Cohen κ；0–4 评分另计算相差不超过一级比例与二次加权 κ。边际分布使 κ 无定义时输出 `null`。不设置验收阈值、不裁决或合并标签；candidate 不是独立 query 抽样，报告不提供显著性结论。
- `已实现` 统一 CLI/TUI 注册 `/tm-decision-agreement`，确认两条仓库外输入路径后固定 argv 调用只读聚合器；向导不加载 API profile/凭据。`reviewer_label` 仅是操作者声明，不能证明身份或审核独立性。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_evaluation tests.test_tm_decision_labeling tests.test_tm_decision_trial tests.test_tm_decision_label_agreement tests.test_translator_cli -q`：185 项通过，1 项 Windows 能力跳过。覆盖 perfect/partial agreement、binary/ordinal kappa、undefined kappa、匿名输出、worksheet/coverage/schema/path 拒绝、独立 CLI subprocess 和统一入口路由。
- `已验证` Gemini Decision/Embedding、RAG、pipeline、API pool、统一 CLI 等 16 模块定向回归：626 项通过，1 项 Windows 能力跳过（该较早定向批次未包含随后增加的 CLI subprocess 用例）。最终 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1383 项运行、9 项 Windows 能力跳过、0 失败（144.188 秒）。相关 Python `py_compile`、新脚本 `--help`、六份活动文档链接检查与 `git diff --check` 通过。
- `未验证` 未实跑新增命令的人工双盲 TTY 操作、未建立真实审核样本、未调用 Google 或读取项目文本。单测和完整套件不能证明审核者实际独立、标签正确或 D1/Embedding 质量；G3 仍需获准数据和人类仲裁/验收。

## 2026-11-26 Gemini 评测延迟分布指标

- `已实现` D1 与 Embedding 离线 evaluator 除平均值外增加 p50/p95 延迟统计，报告对空观测返回 `null`，并保留观测计数。分位数按排序样本的 `(n - 1) * fraction` 位置线性插值；Embedding 同时统计 baseline、candidate 与同 query 配对差值。没有加入延迟验收阈值，也未改变生产排序或 embedding identity。
- `已实现` 只升级聚合输出契约：D1 无 sidecar 报告为 `translatorai.tm-decision-report.v3`、带人工 Score sidecar 为 v4，Embedding 报告为 `translatorai.tm-embedding-report.v2`。D1 gold 输入仍 v5，Embedding gold 输入仍 v1。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_evaluation tests.test_tm_embedding_evaluation -v`：39 项通过，覆盖分位数、空样本、配对差值和极大有限时延的 JSON 安全性。`py_compile` 与 `git diff --check` 通过。
- `未验证` 未调用 Google endpoint、读取 profile/Key/项目 TM/书籍文本，也未建立真实 gold set。合成评测测试不证明 Decision 1 排序质量、Embedding 2 召回收益或真实延迟；G3 仍须等待授权样本、人工标签、接收用途、预算及预先量化门槛。

## 2026-11-26 Google Decisions 计价与能力复核

- `已核对` Google 官方 Decisions API 与公告说明，一次共享输入可以包含多项 `noul`、`choice`、`score` typed questions，最多 1,000 项；共享 input 按请求计量一次，每项 question 的 instructions/criteria 仍增加输入 tokens。no-cost tier 可用；paid tier 公开价为每百万输入 tokens `$0.10`、无 output-token 费用，且 paid 与 no-cost 的数据处理条款不同。官方公告称 150–250 ms 端到端延迟，该值不是本项目实测。详见[官方 API reference](https://ai.google.dev/api/decisions)、[官方公告](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)和[价格表](https://ai.google.dev/gemini-api/docs/pricing)。
- `已核对` 本项目已经以一次共享请求运行最多 16 个正式 Noul 判断；隔离 trial 可在同一请求追加 Choice/Score，总计最多 25 个判断。因此无需为发挥多问题能力增加请求；也不因 API 理论上限扩大候选量、数据范围或启用未校准的生产决策。
- `未验证` 没有访问 AI Studio 账户/账单或 Google endpoint。公开单价不是账户实际费用，SDK input-token 观测不能单独推出账单；项目级成本、延迟、质量仍须由获批 G3 样本、实测时延和外部账单记录验证。本条只更新文档与计划，不改变运行时代码。

## 2026-11-26 Gemini Embedding 2 异步 Batch 实施

- 基线：Windows checkout `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`，分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区原有大量 tracked/untracked 修改；本增量触及 Batch helper、TM candidate script、两处相关测试与本节文档，未暂存、提交、重置或清理。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改。
- `已实现` 新增 `gemini_embedding_batch.py` 和 `--google-async-batch-state`。它只为显式离线 TM candidate 重建创建/续接 paid Gemini Embedding 2 async batch；默认同步 embedding、在线 RAG、章节对齐、Decision 1 与 reviewed snapshot 不变。
- `已实现` 新 state 必须由交互 TTY 精确确认 `SEND`，并通过既有模型来源与 `source_text` 授权门禁、显式 paid tier；state 路径要求仓库外绝对路径。intent 在请求前持久化，state 不含文本或 Key；远端 display name 为随机不透明 ID。未知提交只按唯一 ID 对账，不自动重发；已知 job 可查询续接，失败/取消/过期、部分结果或维度错误均不产出 candidate。
- `已实现` candidate 回写前复核 TM 字节、manifest 摘要和来源审计；输出为 create-only 原子文件。state 支持 job 成功后、candidate 写入前后中断恢复；不会覆盖原 TM、reviewed snapshot 或自动批准。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_embedding_batch tests.test_tm_review -q`：21 项通过，覆盖付费/来源门禁、确认、未知提交对账、不重发、过期终态、响应校验和 candidate 写入中断恢复。
- `已验证` 2026-11-26 补充 `tests.test_gemini_embedding_batch.GeminiEmbeddingBatchTests.test_async_batch_submission_uses_genai_sdk_loopback_contract`：实际 `google-genai` SDK 3.6.1 向随机本机 loopback 发送一次异步 Batch 请求；单模块 10 项通过。测试锁定 endpoint、每项输入/768 维序列化、pending job 解析，以及 state 不落盘文本或 Key。
- `已验证` Gemini Decision/Embedding、RAG、pipeline、TM review、API pool 定向回归通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py` 当前发现 1367 项并以退出码 0 完成；`.venv\Scripts\python.exe tests\run_tests.py` 的 7 项 loopback mock E2E 退出码 0。命令只访问本机 mock；相关 Python `py_compile`、CLI `--help` 与差异空白检查通过。
- `未验证` 没有提交 Google batch、访问真实 endpoint、读取用户 profile/凭据/TM/书籍数据或生成项目 candidate；未验证账户 paid tier、真实 API/SDK 兼容、远端 job 生命周期/保留策略、真实账单/延迟或 Embedding 召回收益。SDK 当前 `batches.create_embeddings()` 为 experimental，旧 SDK 版本可能无该方法；此时异步命令失败关闭，同步路径仍可用。质量评估仍依赖 G3 获准样本、独立人工标签、接收方/用途授权、预算与预设门槛。
- 下一步：仅在配置/数据所有者提供以上书面批准与仓库外 held-out/development 输入后，先做 paid synthetic/脱敏受限端点 smoke，再评估项目 candidate；审核和排名达标前不切换 TM snapshot。详情见[模型与 API 配置方案](model-provider-configuration-plan.md#2026-11-26-gemini-embedding-2-异步-batch-路线)。

## 2026-11-26 API profile v9 诊断兼容修复

- `已修复` API 池验证已支持 profile v9，但只读诊断模块仍硬编码 v7 上限，导致最新的 Gemini Decision/Embedding 2 profile 无法通过 `/api-diagnose`。当前 profile store 导出唯一受支持版本上限，诊断共享该版本值。
- `已修复` profile 存储层拒绝非整数 schema 版本；JSON `1.0` 曾因 Python 数值相等语义被当作整数 `1` 接受。版本读取入口现在在凭据访问前失败关闭。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_diagnostics tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool_runtime -q`：190 项通过。新增 v9 synthetic profile 同时含 Decision 与 768 维 Embedding 2 binding；直接诊断及统一 CLI line-mode 均报告有效，非整数版本在读取凭据前拒绝，测试未联网。
- `已验证` Windows PTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --embedding-binding` 完成独立 Gemini Embedding 2 v9/768 维 binding 保存与回读，普通 API route 不变且 endpoint 请求为 0。`--loopback-probe-google` 经统一 `/api` 菜单完成一次 `GET /v1beta/models` 与一次 `POST /v1/interactions`，模型目录选择与响应元数据通过；HTTP 只到本机 `127.0.0.1` stub。第一次无 PTY 运行收到 EOF，不计为通过。
- `未验证` 本次未读取/修改用户 API profile 或凭据，未调用 Google endpoint；v9 schema 可诊断不代表 Google 账户、模型能力或质量已经验证。

## 2026-11-26 Gemini Decision 1 与 Embedding 2 集成复验

- `已验证` 当前工作树已有 Decision 1 `noul` reviewed-TM 重排、Choice/Score 受控评测、Embedding 2 的 RAG/TM/章节对齐接线、profile 维度身份隔离和候选索引评测设施。本轮未修改运行时代码或生产策略；Noul 的 `0.8/0.15` 仍未按项目人工 gold set 校准，Choice/Score 不参与生产排序，改变 Embedding 维度不自动重建或切换 TM。
- `已验证` Gemini Decision/Embedding、trial/evaluator、RAG、章节对齐、pipeline 与 API pool 定向回归 `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_tm_decision_labeling tests.test_embedding_provider_unit tests.test_tm_embedding_evaluation tests.test_tm_embedding_trial tests.test_rag_engine_unit tests.test_tm_review tests.test_align_chapters_unit tests.test_pipeline_contracts tests.test_api_pool -q`：480 项通过。
- `已验证` 当前 Windows 工作树 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1355 项运行、9 项 Windows 能力跳过、0 失败（143.435 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（212.981 秒，退出码 0）；控制台中的内容过滤、段落错配和写盘异常属于负向 fixture，HTTP 请求只到本机 mock server。
- `已修正` 模型/API 方案 R4 表此前未列出现有 paired-ranking CLI，容易被理解为采集器尚不存在。现明确记录 create-only 重建、逐对审核发布、跨身份采集和内容无关聚合器均有本地实现/测试；它们仍不代表真实项目 TM 重建、人工标签、Provider 质量验收或生产切换。复核 `.venv\Scripts\python.exe -m unittest tests.test_tm_review tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation -q`：39 项通过。
- `未验证` 本轮没有调用真实 Google endpoint、读取 API profile/凭据/TM/书籍内容、创建项目 gold set 或重建/切换 embedding snapshot。合成和 loopback 结果不证明模型可用性、排序/召回、翻译质量、实际费用或延迟。继续扩展 D1 到知识审核/译文放行或启用 Choice/Score，及切换 Embedding candidate，均须先完成 G3 的获准 development/held-out 数据、独立人工标签、接收项目/用途授权、预算与预设验收门槛。

## 2026-11-26 Gemini API 集成复核

- `已复核` 当前工作树四种文本生成协议为 Chat Completions、Responses、Anthropic Messages 与 Google Gemini Interactions；Gemini Decision 1 是单独 Decisions API binding，当前只对最多 8 条 reviewed TM 文本候选执行保守 Noul relevance/fidelity 重排，Choice/Score 仍限受控评测。Gemini Embedding 2 adapter 仍接入 RAG query、TM document vectors 和章节对齐；profile 维度变化不会重建或切换索引。本轮没有改变生产排序策略。
- `已核对` Google 官方文档：Interactions 是新项目推荐 API，稳定 `v1` 可用；API 池生成默认使用 `/v1/interactions`，模型目录使用 `/v1beta/models`。2026 年 11 月 SDK major releases 默认切换为 `v1`；Decision 与 Embedding client 显式固定 `api_version="v1beta"`，分别符合 Decisions quickstart 和 Embedding REST reference，loopback 锁定 `/v1beta/decisions` 与 `/v1beta/models/...:batchEmbedContents`。不同模型对版本的支持可能不同，Windows 向导现显示两个 endpoint，并在稳定 v1 + beta 目录的配置下提示如何显式选择 `/v1beta`；无自动切换/重试。Gemini Embedding 2 query/document 前缀与独立 `Content` 批处理由现有契约覆盖。
- `范围边界` 官方 Decisions API 支持对共享文本/PDF/音频/图片/视频输入并行执行 `noul`、`choice`、`score` typed questions；本项目只对文本 reviewed TM 做 Noul 生产重排，其他类型只在受控试验或未开放。Embedding 2 是多模态模型，但当前项目输入仍为文本。新增模态前需定义原始资产映射、来源许可、类别授权、删除/版本失效传播及独立向量身份；本轮未扩展模态。
- `未验证` Google 官方协议/模型能力与本地 SDK/loopback 契约不代表真实账户权限、端点可用性、模型质量或费用/延迟已验证。
- `已实现` D1 向导配置前明确告知：保存 binding 会让正式 RAG 对至少 2 条 reviewed TM 候选自动执行最多 8 条 Noul top-1 重排；当前 `0.8/0.15` 门槛尚无项目人工 gold set 校准，也没有质量/延迟/费用改善证据，并说明保持 cosine-only 的退出路径。未改变 profile v8、生产阈值、授权或路由。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：115 项通过；受影响 Python `py_compile` 与 `git diff --check` 通过。Windows `tests\run_windows_api_pool_tui_smoke.py --decision-binding` 键盘 TTY 显示该提示，隔离 synthetic v8 binding/grants/origin 保存回读通过，普通 API route 不变且无 endpoint 请求。
- `已验证` 本轮向导路由提示增量前，Windows 工作树专项 `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool tests.test_api_pool_runtime tests.test_windows_api_pool_tui_smoke tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_align_chapters_unit tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation tests.test_translator_cli -q` 为 469 项通过、1 项 Windows 能力跳过；整仓 `scripts\run_unit_tests.py` 为 1352 项运行、9 项跳过、0 失败；`tests\run_tests.py` 为 7 项 loopback mock E2E 通过。
- `已验证` 本轮代码增量后 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_protocols tests.test_windows_api_pool_tui_smoke -q`：135 项通过；受影响 Python `py_compile` 和 `git diff --check` 通过。Windows TTY `tests\run_windows_api_pool_tui_smoke.py --protocol-edit google-interactions` 显示正确的 stable/catalog 两个 endpoint 和 beta 兼容警告，保存时保留 Key/grants/origin 且无网络请求。`--loopback-probe-google` 完整 TTY 流程通过，单次 catalog 与 generation 请求均命中本机 stub；首次无 PTY 及一次提前退出的手工运行未作为通过证据。
- `未验证` 本轮没有请求 Google endpoint、读取用户 profile/凭据/TM/书籍数据或切换 TM snapshot。合成与 loopback 结果不能证明 Decision 排序/Embedding 召回提升、翻译质量、实际费用、延迟或真实服务可用性。G3 仍需获批的仓库外 development/held-out 样本与人工标签、Google 接收项目/用途授权、费用上限和预先量化门槛。

## 2026-11-26 Windows Gemini Decision trial TTY 发送、冻结与恢复

- `已修复` 首次真实 TTY loopback send 暴露 trial profile 授权归一化缺陷：JSON 中保存的 grants 是 list，而 Decision adapter 的策略校验要求 set-like 值，导致在发出请求前触发 `TypeError`。`tm_decision_trial.py` 现在通过 `parse_provider_data_policy` 统一解析；新增回归确认传给 adapter 的 grant 集合为 `frozenset`。
- `已验证` 新增 `.venv\Scripts\python.exe tests\run_windows_tm_decision_trial_tui_smoke.py --loopback-configure-and-send`：从统一菜单进入 `/api`，真实键盘 TTY 配置并保存 D1 profile v8 的模型、Google paid 声明、双文本 grants、来源元数据和独立隐藏 Key；返回外层菜单后运行 `/tm-decision-trial`，一次合成 Decisions 请求经 guarded loopback 完成。验证 profile 无 Key 明文、普通 API binding 保持独立，结果 artifact 无原译文/Key。
- `已验证` Windows 键盘 TTY 另完成 `/tm-decision-trial` 确认发送、development 冻结，以及“服务端已返回、客户端写 checkpoint 前进程退出”的 `sent_unknown` 恢复。场景命令分别为 `--loopback-send-freeze` 与 `--loopback-resolve-unknown`；前者仅发一个 loopback Decisions 请求并产生唯一冻结标记，后者在本机 stub 返回 HTTP 200 后由子进程退出码 86 模拟崩溃，随后选择 `record_as_error`，最终无待处理 intent、无重发且结果状态为 `request_error`。普通 `--loopback-send` 成功路径也已验证。
- `已验证` smoke 每次使用仓库外临时 trial/output、隔离 `LOCALAPPDATA` 与 synthetic API profile；临时 synthetic Key 仅写入唯一 Windows Credential Manager 项并在 runner 结束时清理。请求只发往 `127.0.0.1`，总计由各场景本地 stub 收到预期的单次请求；外部 Provider 请求为 0。结果 artifact 不包含 query、原译文或 Key，输入 trial 字节不变。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_trial -q`：20 项通过。策略修复后的整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1352 项运行、9 项跳过、0 失败（141.272 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 loopback mock E2E 通过（214.672 秒，退出码 0）。本轮新增配置后发送 TTY harness 的 `--help`、相关 Python 文件 `py_compile` 与 `git diff --check` 通过；其真实键盘 TTY 场景随后单独实跑通过。
- `未验证` 未访问 Google endpoint 或使用真实 API profile/凭据/项目内容。synthetic Decisions 响应及 Windows TTY 验证不代表真实 Google 可用性、质量、费用或延迟。G3 仍需要获批且仓库外隔离的 development/held-out 数据与人工标签、确认接收项目/用途授权、预算上限和预先量化门槛。

## 2026-11-26 API 四协议当前工作树复核

- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_pipeline_contracts -q`：203 项通过。覆盖 Chat Completions、Responses、Anthropic Messages、Google Interactions 的 request/response mapping、endpoint/auth、失败边界及 pipeline route。
- `已验证` 当前 Anthropic adapter 使用 `anthropic-version: 2026-10-21`；尽管 pipeline 会传入通用 `temperature`/`top_p`，`build_generation_request` 不把这两个参数写入 Messages payload。协议测试以非空参数检查该边界，避免上游通用配置破坏此协议请求。
- `未验证` 本地契约和 loopback 不证明真实 provider/代理端点支持对应协议或模型。本轮无运行时代码变更、未请求外部 Provider；真实服务、账户权限与模型质量仍未验收。

## 2026-11-26 Gemini Embedding 2 任务文本契约复核

- `已验证` 复核 Google Gemini Embeddings 当前指南后，`embedding_provider.py` 的 Gemini Embedding 2 输入格式与文本检索示例一致：query 使用 `task: search result | query: ...`，TM document 使用 `title: none | text: ...`，每条独立包装为 `Content`。API 请求不发送 `task_type` 参数；`gemini-embedding-2-search-v1` 仅作为本地向量身份标签。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_align_chapters_unit tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation -q`：114 项通过。SDK loopback 实际核对 `/v1beta/models/gemini-embedding-2:batchEmbedContents`、独立 Content 与响应向量对应；覆盖 RAG 查询、TM 写入、章节对齐和离线评测契约。
- `未验证` 未请求真实 Google endpoint、读取 profile/Key 或项目 TM/书籍内容。官方格式一致与 loopback 通过不证明真实 embedding 质量、召回、费用、延迟或服务可用性；当前 TM snapshot 未重建或切换。

## 2026-11-26 Gemini Decision Noul 概率范围契约

- `已修复` Google Decisions API 的 Noul yes 概率契约为 0.01–0.99（含边界），confidence 为 0–1。此前 adapter 已拒绝 0/1，但 trial observation、checkpoint 和离线 evaluator 仍接受这两个非 API 值，导致相同字段的持久化/评测边界不一致。
- `已实现` `gemini_decision.py` 提供共享 Noul yes 概率验证；adapter、trial observation/checkpoint 恢复校验及离线 evaluator 现在采用同一范围。已有 schema 版本与排序策略不变。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_tm_decision_trial tests.test_tm_decision_evaluation -q`：57 项通过。新增测试确认 adapter、observation、checkpoint 和 evaluator 都拒绝 0/1 且不产生有效 Decision 分数。
- `已验证` 当前 Windows checkout/dirty worktree `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1351 项运行、9 项 Windows 能力跳过、0 失败（149.725 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（220.171 秒，退出码 0）。预期负向 fixture 会打印内容过滤、段落校验和模拟写盘错误日志。
- `未验证` 仅使用本地 synthetic response 与匿名评测 fixture；未访问真实 Google endpoint、profile/凭据或项目数据，也未测量 D1 质量、费用或延迟。范围依据 [Gemini Decisions API Codelab](https://codelabs.developers.google.com/getting-started-with-gemini-decisions-api)。

## 2026-11-26 Windows API 四协议与 Google Interactions 版本复验

- `已验证` 当前 Windows checkout 通过真实键盘 TTY 和隔离 loopback fixture 完成 Chat Completions、Responses、Anthropic Messages、Google Gemini Interactions 四条模型目录/选模/保存/单次合成生成路径。命令分别为 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe`、`--loopback-probe-responses`、`--loopback-probe-anthropic`、`--loopback-probe-google`。Harness 核对 endpoint、认证、请求 payload、选择后的 model ID 和 profile 中无 Key 明文。
- `已验证` Google 空目录 TTY 只请求一次 `/v1beta/models`，允许离线手动输入模型 ID 并保存，不发生成请求；429 TTY 只请求一次 `/v1/interactions`，显示 `rate_limited`、不重试且 profile 字节不变。命令为 `--loopback-catalog-empty-google` 和 `--loopback-generation-429-google`。
- `已核对` Google 官方 Interactions v1 reference 明列 `POST /v1/interactions`；API versions 文档将 Interactions 列为 v1 稳定版和 v1beta 均支持，Models API 的列表端点为 `GET /v1beta/models`。因此当前实现默认 v1、明确配置 v1beta 时保留 beta 的行为正确；本次未修改协议源码。[Interactions API v1](https://ai.google.dev/api/interactions-api-v1)、[API versions](https://ai.google.dev/gemini-api/docs/api-versions)、[Models API](https://ai.google.dev/api/models)。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool tests.test_windows_api_pool_tui_smoke -q`：157 项通过。相关文件 `py_compile` 与 `git diff --check` 通过。
- `未验证` loopback 只证明当前 Windows TTY/adapter 对合成契约的交互，不证明真实 Google 或其他 Provider 端点、账户权限、质量、费用或延迟。harness 必须在交互终端运行；非 TTY 执行会在首个确认提示收到 EOF，尚未发起 endpoint 请求。

## 2026-11-26 Gemini Decision HTTP 拦截错误观测

- `已实现` D1 adapter 现在按当前 `google-genai` Decisions 异常的 `status_code/body` 分类 HTTP 400，并兼容 `code/details` 形式；结构化拦截代码 `safety`、`prohibited_content`、`blocklist`、`image_safety`、`content_blocked` 记录为 `prompt_blocked`，一般 400 保持 `request_error`。不解析错误消息，不把 provider code、message 或 details 写入 observation/StageReport；原异常仍向 RAG 边界传播并保留 cosine fallback，无自动重试。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_tm_decision_trial tests.test_tm_decision_evaluation -q`：68 项通过；其中实际 Decisions SDK 通过 `127.0.0.1` loopback 收到合成 HTTP 400 并产生 `BadRequestError`，确认只发一次请求、`prompt_blocked` 观测和错误正文不泄漏。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1348 项运行、9 项 Windows 能力跳过、0 失败（140.258 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（216.664 秒，退出码 0）；负向 fixture 的内容拦截/段落校验堆栈为预期输出。受影响文件 `py_compile`、`git diff --check` 通过。
- `未验证` 未调用真实 Google endpoint，也没有真实 Decision API blocked response；HTTP 400 loopback 使用本地合成错误 body。获准样本上的模型质量、费用和延迟仍需 G3 验收。

## 2026-11-26 Gemini 当前工作树整仓与 loopback E2E 复验

- `已验证` 当前 checkout `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 的 dirty worktree 运行 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1344 项运行、9 项 Windows 能力跳过、0 失败（146.856 秒）。套件包含 Decision/Embedding SDK loopback、API 四协议、RAG 到翻译上下文、Decision intent 恢复及现有工作流契约。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（213.964 秒，退出码 0）。所有 HTTP 请求指向 runner 启动的 `127.0.0.1` mock server；输出中的 content-filter、段落错配等异常来自预期负向 fixture。
- `未验证` 本次未请求真实 Google endpoint、未读取真实 profile/凭据或项目内容。整仓与 mock E2E 结果不证明真实模型可用性、账户层级、质量、账单或服务时延；G3 仍需经批准的 development/held-out 数据及预设门槛。

## 2026-11-26 Gemini Decision 与 Embedding 2 定向及 Windows TTY 复验

- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool tests.test_api_pool_runtime tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation -q`：314 项通过。
- `已验证` Windows 键盘 TTY synthetic harness `tests\run_windows_api_pool_tui_smoke.py` 的 `--loopback-probe-google`、`--loopback-generation-429-google`、`--decision-binding`、`--embedding-binding` 四种场景均通过。覆盖 Google Interactions 模型目录/合成生成与 429 无重试，以及 D1/Embedding 独立 binding 保存回读；所有网络请求仅到本机 loopback，binding 场景无 endpoint 请求。
- `已验证` 本轮再次运行 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --embedding-binding`，实际键盘 TTY 保存/回读 profile v9 的 768 维配置；普通生成 route 未变、无 endpoint 请求。`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_windows_api_pool_tui_smoke -q`：116 项通过。
- `已复核` 本地生产接点没有变化：Decision 1 只对最多 8 条 reviewed TM 候选做 Noul relevance/fidelity 重排，低置信/失败时保留 cosine；Choice/Score 仍仅供受控评测。Embedding 2 仍用于 RAG query、TM document vectors 和章节对齐，profile 维度变化不会自动重建或切换索引。
- `未验证` 本次没有重跑整仓单测或 mock E2E，也没有请求真实 Google endpoint、读取真实 profile/凭据或项目数据。没有人工 held-out gold set，因此不能声称 Decision 排序、Embedding 召回、翻译质量、费用或延迟改善。
- `计划` G3 仍需数据所有者提供用途获准的仓库外 development/held-out 样本与人工标签，确认 Google 接收项目/用途授权、预算及预设数值门槛。通过冻结后的 held-out 验收前，不启用 Choice/Score 生产决策，不切换 Embedding candidate。

## 2026-11-26 Gemini Decision trial 统一 CLI/TUI 受控采集入口

- `已实现` 统一命令 `/tm-decision-trial` 提供 dry-run、发送、冻结 development、处理 `sent_unknown` 四种路径。trial 与已存在输出目录必须为仓库外路径；query ID 校验后才启动固定 argv 子命令。发送前显示 query/原文/译文接收范围、授权类别、费用未知和未知状态不重发，并要求统一入口 `yes` 与子命令 `SEND` 两次确认；未知请求恢复仍须由子命令再次精确确认。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_tm_decision_trial -q`：138 项运行、1 项 Windows 能力跳过、0 失败。Windows `tests\run_windows_tm_decision_trial_tui_smoke.py` 经真实键盘 TTY 从统一菜单完成 synthetic development dry-run；输入字节不变、输出目录无状态文件、隔离 `LOCALAPPDATA` 未创建 API profile，Provider 请求为 0。相关 Python 文件 `py_compile`、`git diff --check` 通过。
- `已验证` 本次当前工作树整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1344 项运行、9 项 Windows 能力跳过、0 失败（144.463 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（213.619 秒，退出码 0）。E2E 的内容过滤和段落数量异常输出来自预期负向 fixture；网络请求仅发往本机 loopback。
- `未验证` TUI 真实 send/freeze/resolve 操作、Google endpoint、用户 profile/凭据与项目样本均未触碰。G3 仍需数据所有者批准 development/held-out 数据和标签、确认接收项目/用途/类别授权、预算及预设验收门槛。

## 2026-11-26 Windows Google Interactions 模型目录与生成 TTY

- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe-google` 通过真实键盘 TTY：在隔离 synthetic API profile 中，经统一 `/api` 管理菜单只查询一次 `/v1beta/models`，方向键选中 `synthetic-selected-model` 并确认保存，再只发送一次固定合成请求到 `/v1/interactions`。Harness 核对协议、认证、模型、payload、响应元数据与无重试行为；完成后 profile/临时数据清理。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-generation-429-google` 通过真实键盘 TTY：单次 `/v1/interactions` 收到 mock HTTP 429 后显示 `rate_limited`；Harness 确认未重试且 endpoint/model/grant/Key 引用和 profile 字节保持不变。
- `已验证` 两个请求只到本机 `127.0.0.1` loopback；未访问 Google、真实 Credential Manager、用户 profile、项目内容或真实 API Key。模型目录和响应声明没有被当作生产方证明；模型变更来源重置为 `unknown`。
- `未验证` 此 TTY 验证只证明 Interactions adapter 与本机向导交互符合 synthetic 契约，不证明真实 Provider 对 `/v1/interactions` 的支持、真实模型身份/可用性或生成质量；Ubuntu TTY/D-Bus 和真实 endpoint 仍待单独验收。

## 2026-11-26 Gemini Decision trial CLI 消歧参数校验

- `已修复` `scripts/run_tm_decision_trial.py` 在读取 trial 输入/输出路径前校验 `--resolve-unknown` 与 `--resolution` 必须成对提供。单独的 `--resolution`（包括与 `--send` 同用）和缺少 resolution 的 `--resolve-unknown` 都由 argparse 以退出码 2 拒绝，避免参数被静默忽略后误进入发送流程。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_trial -q`：18 项通过；新增回归确认非法组合不访问输入/输出路径。脚本及测试 `py_compile`、`scripts/run_tm_decision_trial.py --help`、`git diff --check` 通过。
- `未验证` 本增量没有运行整仓单测、通用 mock E2E、Windows 键盘 TTY 或 Google endpoint；没有读取 profile、凭据或项目样本。既有 G3 质量/费用验收仍需获准样本、标签、接收端、预算和数值化门槛。

## 2026-11-26 Windows API TUI smoke 参数保护

- `已修复` `tests/run_windows_api_pool_tui_smoke.py` 现在先用 `argparse` 校验互斥场景参数；`--help`、未知参数和冲突参数不会落入 API 配置向导，也不会修改隔离配置。`--protocol-edit` 默认仍为 Responses，可显式传入任一已支持协议。
- `已验证` 聚焦 `tests.test_windows_api_pool_tui_smoke`、`tests.test_api_pool`、`tests.test_api_protocols` 共 133 项通过；runner 帮助输出与非法参数退出行为均由子进程覆盖。相关 Python 文件 `py_compile`、`.venv\Scripts\python.exe -m pip check` 和 `git diff --check` 通过。
- `已验证` 本次在当前完整工作树运行 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1338 项运行、9 项 Windows 能力跳过、0 失败（140.633 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（213.441 秒，退出码 0）。E2E 中的内容过滤与段落错配 traceback 是负向 fixture 预期输出。SDK/应用流量仅到本机 loopback fixture。
- `未验证` 未访问 Google endpoint、用户 profile/Key/TM/书籍内容；此修复只保护本地 smoke runner 参数入口，不增加或证明 Gemini 服务端能力。

## 2026-11-26 Gemini 当前工作树完整回归

- `已验证` 在当前 checkout/dirty worktree 运行整仓非 E2E 1338 项、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。套件包含 Google Decisions 与 Embedding SDK loopback 路径、四种生成协议 adapter、TUI/API profile、RAG 到翻译上下文和 D1 请求 intent 恢复。
- `未验证` 测试只证明本机 SDK/API 契约与合成行为；未请求真实 Google endpoint、未读取用户 profile/凭据/TM/作品内容，也没有人工 held-out gold set、真实质量、费用或时延结论。G3 仍需数据所有者批准的数据、接收项目/用途、预算与预设门槛。

## 2026-11-26 Gemini Decision 能力扩展路线与 Windows 配置复验

- `已核对` Google Decisions API 当前 reference 仍使用 beta `/v1beta/decisions`，支持共享输入上的 Noul、Choice、Score 多问题响应及 `prompt_feedback.block_reason`。本项目已将 Noul 用于最多 8 条 reviewed TM 候选的一次请求重排；受控 trial 同请求最多 25 个问题，包含 Noul、Choice 与逐候选 Score。Decision 不生成译文。Embedding 2 已接入 RAG 查询、TM 向量写入和章节对齐；API 默认/3072/1536/768 维度独立形成向量 identity。
- `已实现` 在[模型与 API 配置方案](model-provider-configuration-plan.md#gemini-decision-1-集成顺序)补充 D1 使用顺序、无可用候选弃权/Score 校准、译文风险复核的授权与 held-out 门槛，以及暂不开放知识 triage/多模态输入的原因；补充 Embedding 2 维度 candidate 的召回、延迟、索引大小对照和回退顺序。未改运行时 D1 排序、embedding profile 或向量数据。
- `已验证` 当前 Windows 工作树的 Gemini/RAG/API 定向 unittest 模块通过；`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --decision-binding` 与 `--embedding-binding` 均在 Windows 键盘 TTY 中通过。前者保存/回读独立 D1 binding、双文本 grant 和来源声明；后者保存/回读 Gemini Embedding 2 profile v9、768 维、source_text grant 和来源声明。两条均保持普通生成 route 不变且 endpoint 请求为 0。
- `未验证` 本轮未重跑整仓单测或 mock E2E；可引用上一条最新回归中的 1334 项/9 项跳过和 7 项 mock E2E，但它们不是本轮执行结果。未请求 Google endpoint、未读取用户 profile/Key/TM/书籍内容；没有项目 gold set，因此不声称质量、召回、延迟或费用改善。
- `计划` 下一步是 G3：获准的仓库外 development/held_out query/TM 标签、Google 接收 endpoint 与项目层级确认、用途授权、预算和预先量化的 held-out 门槛。未取得这些输入前保持当前 Noul reviewed-TM 路径，不启用 Choice/Score 生产决策，不发送项目内容，不切换 Embedding candidate。

## 2026-11-26 Gemini Decision 与 Embedding 2 最新回归

- `已验证` Decision、Embedding、trial/evaluator 与 API pool 定向 `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_embedding_provider_unit tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation tests.test_api_pool -q`：225 项通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1334 项运行、9 项 Windows 能力跳过、0 失败（272.578 秒）。最后 D1 completed-intent lookup 调整后的 `.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 loopback mock E2E 通过（455.607 秒，退出码 0），补齐此前未重跑的集成验证。
- `未验证` 没有访问 Google endpoint、读取当前 profile/凭据或书籍数据；真实模型可用性、人工 held-out 质量、实际费用/延迟仍未验证。mock E2E 与合成 SDK 响应只验证本地协议和集成。

## 2026-11-26 Gemini Decision 请求意图与同-run 恢复

- `已实现` formal reviewed run 现在在 `StageReports/DecisionIntents/` 中按 run、话目与规范化请求 SHA-256 查找/持久化 intent。已完成结果可先于 API Key 检查复用；首次 dispatch 只有在 Key 存在后才 create-only 建立 `sent_unknown` 并创建 Decisions SDK client。有效响应和请求错误都原子落为 `completed`；只记录固定 schema、有限状态、可能提升的候选索引、SDK latency 和输入 token，不记录 query/candidate 文本、候选分数或完整次序。
- `已实现` 同一 run/话目/请求哈希的已完成结果会复用；`sent_unknown`、已完成的请求错误、损坏或身份不匹配的 intent 均不自动重发并 fail-closed 回退 cosine。不同输入、候选、问题、模型、策略或 Google data tier 会产生不同指纹。该约束是客户端侧 at-most-once attempt，不是 Google 服务端 exactly-once；本地 SHA-256 属于受保护 run metadata。
- `已验证` 最终代码定向 `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_gemini_decision tests.test_gemini_decision_observation -q`：225 项通过。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1334 项运行、9 项 Windows 能力跳过、0 失败。通用 `.venv\Scripts\python.exe tests\run_tests.py` 在最后的 completed lookup 先于 API Key 检查调整前通过 7 项（414.931 秒）；本次局部 D1 调整之后由定向/整仓回归覆盖，未重跑通用 E2E。测试覆盖发送前持久化失败、无 Key 复用、adapter 到 prompt、结果复用、未知/请求错误不重发、损坏 intent fail-closed、StageReport 白名单与内容不落盘。受影响 Python 文件 `py_compile` 和 `git diff --check` 通过；所有 SDK/翻译 E2E 请求仅至本机 loopback fixture，没有访问 Google endpoint。
- `未验证` 尚未进行真实 D1 run、Provider 侧接收状态消歧、人工 held-out 质量验收或费用/延迟核算。遇到 `sent_unknown` 时当前操作是保留现场并回退 cosine；无自动重试/intent 清除命令，也不声称无服务端重复或 exactly-once。

## 2026-11-26 Gemini Decision adapter 到翻译上下文集成复验

- `已验证` 此检查点最初新增的 adapter-to-prompt 测试已扩展并重命名为 `tests.test_pipeline_contracts.TestParagraphContracts.test_decision_intent_reaches_context_and_reuses_completed_rerank`；当前实现由新段落记录其 intent 行为。合成 SDK 响应经 `gemini_decision.rerank_translation_memory`、真实 `RAGEngine.query_translation_memory` 与 `TranslationPipeline._build_run_context`，确认 Noul 晋升候选 B 后 B 的原译顺序进入 `<TRANSLATION_MEMORY>`。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_gemini_decision tests.test_gemini_decision_observation -q`：219 项通过。受影响测试文件 `py_compile` 及 `git diff --check` 通过。套件中预期的失败写入、无效响应和 loopback HTTP 日志来自负向 fixture；没有访问 Google 外部 endpoint。
- `已修正` G3 质量门槛表述：操作者配置 D1 binding 是现有保守 Noul 重排的显式启用动作；G3 决定是否保留/调整策略、宣称质量收益或扩展到 Choice/Score 等用途，不再与当前代码行为矛盾。更新见[模型与 API 配置方案](model-provider-configuration-plan.md#gemini-分阶段实施与验收)和[路线图](roadmap.md)。
- `未验证` 合成响应只能证明本地 adapter、RAG、prompt 顺序与观测契约连通，不证明真实 Decision endpoint、排序质量、译文改善、费用或延迟。G3 仍需经授权的人工 development/held-out gold set 和预设验收门槛；不确定时保留 cosine 顺序。

## 2026-11-26 Gemini Embedding 2 输出维度配置

- `已实现` API profile schema v9 为精确模型 `gemini-embedding-2` 保存可选 `output_dimensionality`，仅接受 API default (`null`)、768、1536、3072；普通生成路由仍是 v6，Decision-only 与不带维度的 Google binding 保持 v8。旧 v1–v8 profile 不迁移或改写。Google SDK 仅在维度非 null 时收到 `EmbedContentConfig(output_dimensionality=...)`，并在向量进入索引前核验响应维度；向量 identity 使用实际返回维度。
- `已实现` Windows API 池向导提供 default/3072/1536/768 选择，并在读取新 Key 前要求确认维度将改变 vector identity。提示明确指出不会重建或切换 TM；切换仍要求 create-only candidate、同 query baseline/candidate 排名、评估和人工审核。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit tests.test_api_pool tests.test_api_pool_runtime tests.test_tm_review tests.test_tm_embedding_trial tests.test_tm_embedding_evaluation -q`：179 项通过。覆盖 SDK 传参、允许维度/错误值、响应维度不匹配、v9 profile round-trip、旧 Embedding 2 profile 兼容和运行时配置传递。
- `已验证` Windows 键盘 TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --embedding-binding` 选择 768 并保存/回读 v9；普通 API route 与 grants 未变，合成凭据位于隔离测试 vault，endpoint 请求为 0。整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1328 项运行、9 项 Windows 能力跳过、0 失败（310.807 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（482.280 秒，退出码 0）。E2E 输出中的 content-filter 与段落数量异常来自预期负向 fixture，请求仅到本机 mock。受影响 Python 文件 `py_compile` 与 `.venv\Scripts\python.exe -m pip check` 均通过。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --decision-binding` 重新通过 Windows 键盘 TTY；Decision-only profile 仍为 v8，双文本授权、来源证据与普通生成 route 保存/回读正确，endpoint 请求为 0。
- `未验证` 尚未调用真实 Google endpoint、重建 candidate 或运行项目数据排名；维度对质量、存储、延迟、费用的影响未知。D1 生产行为没有因本增量改变：仍只对最多 8 条 reviewed TM 候选做保守 `noul` 重排，失败/不确定时保留 cosine，Choice/Score 仅用于受控评测。

## 2026-11-26 Gemini Embedding API version correction

- `已修复` 当前 `google-genai` loopback 实测显示 Embedding SDK 在未指定版本时请求 `/v1/models/gemini-embedding-2:batchEmbedContents`；Google API 方法参考列出的 `batchEmbedContents` 路径为 `/v1beta/{model}:batchEmbedContents`。`embedding_provider.py` 现在显式设置 `HttpOptions.api_version="v1beta"`，避免依赖 SDK 默认值。
- `已验证` SDK loopback 测试现在精确断言 `/v1beta/models/gemini-embedding-2:batchEmbedContents`，并核对一次请求对两个独立 `Content` 返回两个独立向量。`tests.test_embedding_provider_unit` 19 项通过；加入章节对齐/RAG timeout 契约后 21 项通过。
- `已验证` 首次整仓回归发现两处 timeout 测试构造器断言未包含新增 API version；更新这两个测试后复跑 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1321 项运行、9 项 Windows 能力跳过、0 失败（266.681 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 loopback mock E2E 通过（422.258 秒，退出码 0）；安全过滤和段落错配输出来自预期负向 fixture。受影响 Python 文件 `py_compile`、新开发记录的本地链接目标/标题和 `git diff --check` 均通过。
- `未验证` 未请求真实 Google endpoint，未读取 profile/Key/TM/书籍数据；该修正证明本地 SDK 路径与公开方法路径一致，不证明账户权限、模型可用、质量、费用或延迟。Gemini Decision 客户端此前已单独固定使用 `v1beta`。

## 2026-11-26 Gemini Decision 正式运行观测接入

- `已实现` formal reviewed run 将 `RAGEngine` 的 D1 observation callback 接入既有 `StageReports`。只允许状态、单次请求计数、SDK 时延、SDK 输入 token 数，以及固定模型/策略身份；不保存 query、候选文本、候选分数/顺序、Choice/Score 或异常正文。非正式兼容运行不启用此持久化。
- `已实现` 观测校验拒绝非有限/负数/超大到无法转换的时延、非法 token/状态和损坏的内存轨迹结构；该回调仅用于诊断，不能改变 RAG 的 cosine/Decision 结果。此首版检查点尚未包含请求 intent；后续实现见本文件顶部“请求意图与同-run 恢复”。阶段报告仍在章节流程结束时写入，不提供账单金额；请求返回后、报告落盘前进程退出时，StageReport observation 可能缺失，但现在由独立 intent 保留可恢复的本地状态。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_gemini_decision_observation tests.test_api_pool_runtime -q`：213 项通过。覆盖正式 reviewed run 回调注入、兼容模式不注入、白名单字段、敏感字段排除、无效/超大时延、损坏轨迹及回调异常隔离；受影响文件 `py_compile` 通过。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1321 项运行、9 项因 Windows 能力跳过、0 失败（132.798 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（213.011 秒，退出码 0）；内容过滤、格式错配等异常日志来自预期负向 fixture，请求仅指向本机 mock。mock E2E 在最终运行时代码验证后执行；之后只更新文档。`git diff --check` 通过。
- `未验证` 未调用 Google/Provider，也没有真实 formal run、gold set、排序质量、端到端延迟或费用数据；SDK input token 不是账单。该改动只补本地运行诊断，不宣称 Decision 质量提升。

## 2026-11-26 Gemini Decision 与 Embedding Windows 键盘 TTY 复验

- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --embedding-binding` 在 Windows 键盘 TTY 中完成已保存 API 池管理、配置 Gemini Embedding 2，并保存/回读 API profile v9 的 768 维设置。合成 profile 保留普通生成 route，新增独立 Embedding credential、`source_text` grant、`paid` 层级声明和模型来源元数据；没有访问真实 Credential Manager、用户 profile 或 endpoint。脚本断言全部通过。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --decision-binding` 在 Windows 键盘 TTY 完成 Gemini Decision 1 profile v8 binding、`source_text`/`translation_text` grants、`paid` 层级和来源证据保存/回读；普通生成 route 未变，未请求 endpoint。`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe-google` 通过统一 API 菜单读取本机 loopback `/v1beta/models` 模型目录并向 loopback `/v1/interactions` 发送一次合成生成，TUI 选择和响应路径通过。后者只验证本地 adapter/交互，不访问 Google。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_tm_decision_label_tui_smoke.py` 在 Windows 键盘 TTY 中经统一 CLI 命令菜单进入 `/tm-decision-label`，对合成 worksheet 随机显示候选并采集 relevance、faithfulness 和 0–4 分；trial v2 与 human-score sidecar 都成功 create-only 写出并通过 receipt/identity 校验，trial dry-run 成功。Provider 请求 0，worksheet 字节未变，未写采集状态。
- `已验证` 新增 `tests.test_pipeline_contracts.TestParagraphContracts.test_decision_reranked_reviewed_tm_order_reaches_translation_context`：真实 `RAGEngine.query_translation_memory` 与 `TranslationPipeline._build_run_context` 使用合成 reviewed TM 贯通；只 stub 本地 Decision 排序结果 `[1, 0]`，确认排序后的 B/A 原译顺序进入 `<TRANSLATION_MEMORY>`。定向 `tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_gemini_decision` 共 209 项通过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1318 项运行、9 项 Windows 能力跳过、0 失败（135.531 秒）。
- `未验证` 两条均为本地 synthetic TTY 测试；没有真实人工 gold set、Google 请求、真实向量迁移或模型质量/费用/延迟结论。G3 仍需数据所有者批准的 development/held-out 样本与预算，不能以 TTY smoke 替代。

## 2026-11-26 Gemini Decision 输入拦截观测

- `已实现` `gemini_decision.py` 识别 SDK response 中非 unspecified 的 `prompt_feedback.block_reason`，只向 observation 发送固定 `prompt_blocked` 状态；不保存原始拦截原因/消息或输入内容。Decision/Noul、Choice、Score 都保持无结果并使用 cosine fallback；请求计数为 1，不自动重试、改写 prompt 或切换服务商。trial checkpoint 与 evaluator 接受该状态并把它计为已请求 fallback。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision_observation tests.test_tm_decision_trial tests.test_tm_decision_evaluation -q`：48 项通过。覆盖对象/字典 response、非 unspecified 拦截、unspecified 不误判、一次请求、无 provider 原始反馈落盘及聚合 fallback 计数。受影响文件 `py_compile` 通过。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1317 项运行、9 项按 Windows 能力跳过、0 失败（146.592 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（218.070 秒，退出码 0）；console 中安全过滤与段落校验 traceback 来自预期负向 fixture，HTTP 请求只到本机 mock。最终 `git diff --check` 和本次新增的文档链接目标检查通过。
- `未验证` 仅使用合成 SDK response；没有真实 Google endpoint、用户 profile/Key 或项目 TM 请求。Google Gemini API 文档说明 `promptFeedback.blockReason` 表示输入被拦截，但未据此宣称 Decision endpoint 已真实返回该字段。真实 Decision 服务兼容性、拦截率及质量/成本/延迟仍未知。
- 下一步：先完成本记录对应的整仓单测、仓库规定的 loopback mock E2E、Python 编译与 `git diff --check`；通过后再继续后续 API/CLI 与工作流阶段。质量验收仍须数据所有者批准匿名样本、接收 endpoint、授权和预算，建立人工 development/held-out 标签。

## 2026-11-25 Gemini Decision 人工评分校准

- `已实现` 共享固定 rubric `tm-reusability-score-0-4-v1`。Windows `/tm-decision-label` 现为每个随机呈现的候选同时采集既有 relevance/translation-faithfulness 判断和 0–4 人工复用分；保留 `translatorai.tm-decision-trial-input.v2`，并 create-only 生成 `translatorai.tm-decision-human-score-labels.v1` sidecar。统一入口显示两个输出目标并预检均为新文件；默认 sidecar 名为 `<trial stem>.human-scores.json`，独立脚本仍可用 `--human-score-output` 指定。两个产物共享 worksheet-bound receipt，不加载 profile/凭据、不联网、不发送 Provider 请求。
- `已实现` evaluator 接受可选 `--human-score-labels`；统一 CLI `/tm-decision-evaluate` 也可选择该仓库外文件，校验路径后以固定 argv 传递。评估器严格校验 experiment、split、receipt 结构/数量、完整 query/candidate identity、评分范围和 binary-label equality。sidecar 使输出升级为 report schema v3：增加 cosine/Decision/Choice/Score 的人工 graded NDCG@1/3/5/8、Score 期望分 MAE、最高概率等级准确率、within-one 准确率、多分类 Brier、等级直方图及 3 分阈值与二元 usable 标签一致率。没有 sidecar 时原 report schema v2 和既有指标不变；报告仍不输出 ID。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_labeling tests.test_tm_decision_evaluation -v`：29 项通过。覆盖 rubric 与 sidecar、回执/标签一致性、匿名聚合指标、错误 sidecar 拒绝和 CLI 参数。
- `已验证` 统一入口路由回归 `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_labeling tests.test_tm_decision_evaluation tests.test_translator_cli -q`：145 项运行、1 项 Windows 能力跳过、0 失败。覆盖可选人工评分 sidecar 路由与仓库外路径校验、标注两个输出的固定 argv/确认摘要及已存在 sidecar 拒绝；新增真实统一 dispatch 子进程调用 evaluator 的回归，确认返回 v3 聚合报告且不输出匿名 ID。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_tm_decision_label_tui_smoke.py` 在 Windows 键盘 TTY 通过；确认摘要显示 trial 与 sidecar 两个新文件，完成候选盲标、二元判断与五档评分，校验 receipt/identity 后执行 trial dry-run。使用合成 worksheet，Provider 请求 0。
- `已验证` 当前工作区整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1314 项运行、9 项按 Windows 能力跳过、0 失败（131.351 秒）。负向 fixture 输出的 429、注入式写盘错误、安全过滤和 schema 错误均为预期场景。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（214.533 秒，退出码 0）；runner 打印的 content-filter 和段落错配 traceback 来自预期负向 fixture，请求仅到本机 mock server。
- `已验证` 本次相关 Python 文件 `py_compile`、文档链接目标核对与 `git diff --check` 通过。
- `未验证` 尚无真实人工评分集、Google 请求或模型质量/费用/延迟数据；评分与二元标签的一致率、NDCG、校准误差在真实样本上仍未知。本次没有改变生产 Noul 门槛、Choice/Score 生产用途、Embedding 身份或 TM 向量。
- 后续：获批真实 worksheet 到仓库外后，用 `scripts\label_tm_decision.py` 同时生成 trial 与 sidecar；先 dry-run/评估 development，再冻结模型、候选、索引、策略和准入门槛，完成一次 held-out。真实发送仍需数据所有者确认接收端、`source_text`/`translation_text` grants、预算及审核责任。细节见[Decision 评测契约](../../decision-ranking-evaluation.md#人工评分评估)。

## 2026-11-25 Gemini Decision Windows 本地人工标签入口

- `已实现` 新增 `tm_decision_labeling.py` 与 `scripts/label_tm_decision.py`；统一入口新增 `/tm-decision-label`。仅接受仓库外本地 worksheet 与 create-only 输出路径；终端随机呈现 query 下的候选，不打印 candidate ID 或 cosine 排名，逐候选采集 `relevant` 和 `translation_faithful`。`u` 停止并要求补证据，`q` 取消；该工具不读 profile/凭据、不联网、不发 Provider 请求。
- `已实现` 标注 worksheet schema v1 复用现有候选、query、split 和长度验证；完成后生成 `translatorai.tm-decision-trial-input.v2`。`label_review_receipt` 记录 reviewer label（声明、非身份认证）、UTC 时间、输入 worksheet SHA-256 和判断数量。`tm_decision_trial.py` 继续接受旧 v1；manifest 可分别绑定 development 与 held-out 回执，完整输入摘要仍用于断点恢复校验。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_labeling tests.test_tm_decision_trial tests.test_translator_cli -q`：133 项运行、1 项按 Windows 能力条件跳过、0 失败。覆盖随机顺序与候选 ID 标签映射、严格字段拒绝、不确定判断失败关闭、v2 读取、receipt/manifest 绑定与 CLI 固定本地 argv 路由。
- `已验证` 当前整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1306 项运行、9 项按 Windows 能力跳过、0 失败（144.129 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（209.417 秒，退出码 0）；runner 输出中的 content-filter 与段落错配 traceback 来自预期负向 fixture，请求只到本机 mock。受影响 Python 文件 `py_compile`、`scripts\label_tm_decision.py --help`、8 份相关 Markdown 535 条本地链接与 `git diff --check` 均通过。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_tm_decision_label_tui_smoke.py` 在 Windows 键盘 TTY 实跑主菜单筛选“输入 / 命令”、slash 命令、仓库外路径输入、create-only 二次确认、两个候选的四项判断及正常退出。退出码 0；harness 校验 trial v2、worksheet SHA-256 回执、候选 ID 保留、worksheet 字节未变，并对生成文件执行 `run_tm_decision_trial.py` dry-run。dry-run 没有回显 query/原译、读取 profile/凭据或写入 trial state；Provider 请求数为 0，API profile 路径隔离到临时 `LOCALAPPDATA`。
- `未验证` synthetic TTY 样本不是人工 gold set；没有真实 worksheet、独立审核者身份或跨 OS PTY 验收。worksheet 自身含 cosine order，交互层随机显示但不阻止持有文件权限的人另行检查原文件。用户数据、真实 Provider 和 Google endpoint 均未访问。
- 下一步：若数据所有者提供经批准且仓库外的 worksheet，先用 CLI 标注并 dry-run 验证 v2 trial；随后仍需单独确认 Google 接收端、数据 grants、预算与 held-out 标准。完整协议、命令和证据边界见[Decision 排序评测](../../decision-ranking-evaluation.md#windows-本地标注)。

## 2026-11-25 Gemini 离线评估统一入口与 held-out 隔离

- `已实现` `translator_cli.py` 注册 `tm-decision-evaluate` 与 `tm-embedding-evaluate`，复用现有离线 evaluator。路径必须是仓库外的普通本机文件；动作只调用固定本地脚本 argv，不读取 profile/凭据、不联网、不写数据，并在启动前显示范围摘要、要求确认。
- `已实现` 两个评估菜单都先选择 `development` 或 `held_out`，默认 development。两个 evaluator 可读取单 split 或合并数据，每次只聚合所选 split；因此能在采集 held-out 前评估 development。D1 门槛回放需要 development 记录且仍只输出 development。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_evaluation tests.test_tm_decision_trial tests.test_tm_embedding_evaluation tests.test_translator_cli -q`：158 项运行、1 项按 Windows 能力条件跳过、0 失败。覆盖单 split 顺序评估、默认 development、显式 held-out、与开发集不兼容的门槛回放拒绝、仓库内路径拒绝、固定 argv、用户取消/确认、两个菜单不加载保存的 API 环境。
- `已验证` Windows `.venv\Scripts\python.exe run_translator.py --line-mode` synthetic smoke 分别走通 `/tm-decision-evaluate` 与 `/tm-embedding-evaluate`：输入仓库外 development-only JSON、接受默认 split、二次确认并运行本地 evaluator；两份报告均只含 development 指标，没有 held-out 报告。未加载用户 profile/凭据或连接 Provider。
- `已验证` Windows 默认键盘 TTY 另以 `.venv\Scripts\python.exe run_translator.py` 实际筛选并执行两个菜单项；使用临时目录中的合成合并数据，分别接受默认 development、确认只读汇总、回到主菜单并正常退出（exit code 0）。两份报告的 `evaluation_scope` 均为 `development_only`，输出只有该 split 的聚合指标与实验标识；没有输出 query/candidate ID，也没有读取用户 profile/凭据或调用 Provider。临时目录在 smoke 后删除。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1300 项运行、9 项按 Windows 环境能力跳过、0 失败（135.164 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（218.478 秒，退出码 0）；输出中的 content-filter 与段落错配 traceback 来自预期负向 fixture，请求仅到本机 mock。
- `已验证` 受影响 Python 文件 `py_compile`、两个 evaluator 的 `--help`、7 份相关文档的本地链接目标及 `git diff --check` 均通过；当前契约文档没有残留“两个 split 必须同时存在”的表述。
- `未验证` 当前只有合成匿名数据与 mock 子进程；没有真实人工 gold set、真实 Google 请求或模型质量数据。真实 D1/Embedding 排序/召回、成本与延迟仍需获准样本和一次冻结后的 held-out 评估。
- 主要文件：`tm_decision_evaluation.py`、`tm_embedding_evaluation.py`、`scripts/evaluate_tm_decision.py`、`scripts/evaluate_tm_embeddings.py`、`translator_cli.py`、对应 evaluator/CLI/trial 测试，以及两份评测契约。

## 2026-11-25 Gemini Decision Noul confidence 契约复核

- `已修复` 按 Google 官方 [Gemini Decisions API Codelab](https://codelabs.developers.google.com/getting-started-with-gemini-decisions-api) 的响应示例，Gemini Decision 1 的 Noul `confidence` 表示胜出答案置信度；二元问题应与 `max(noul, 1 - noul)` 相符。adapter 现在以 0.01 容差校验，矛盾响应归为 `invalid_response` 并保留 cosine 顺序。Choice 继续校验 confidence 与所选概率相符；Score confidence 仍只作独立的 0–1 信号校验。
- `已修复` 同一 Noul 一致性不变量已加到 trial observation、checkpoint 恢复及离线 evaluator；无效值不能进入匿名评测记录或聚合。数据字段未改变，不重写既有结果；v5 输入若有矛盾 Noul 数值会被当前 validator 拒绝。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_tm_decision_trial tests.test_tm_decision_evaluation -q`：43 项通过。新增用例覆盖不一致 SDK 响应失败关闭、采集 observation/checkpoint 拒绝及离线数据拒绝。
- `已修正` 第一次整仓测试发现 `tests.test_gemini_decision_observation` 和 trial fixture 仍使用互相矛盾的合成 Noul 数值；fixture 已按官方胜出概率关系修正，不改变生产策略。
- `已验证` 最终整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1292 项运行、9 项按 Windows 环境能力跳过、0 失败（141.758 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（216.985 秒，退出码 0）；输出中的安全过滤与段落数错误来自预期负向 fixture，请求仅到本地 mock。
- `已验证` `.venv\Scripts\python.exe -m py_compile gemini_decision.py tm_decision_trial.py tm_decision_evaluation.py tests\test_gemini_decision.py tests\test_gemini_decision_observation.py tests\test_tm_decision_trial.py tests\test_tm_decision_evaluation.py` 与 `git diff --check` 通过。
- `未验证` 仅用本地合成 response 验证契约；没有访问 Google endpoint、真实 profile/Key、作品/TM 数据，也没有建立人工 gold set 或测量真实模型质量。

## 2026-11-25 Windows 知识候选生成键盘 TTY 与相对路径兼容

- `已实现` 统一 CLI 在启动领域脚本前规范化已知相对路径参数 `--ai-index`、`--bundle-set`、`--catalog`、`--checkpoint`、`--edition-manifest` 和 `--manifest`。Windows 风格 `\` 转为 `/`；盘符/根路径保持原样，由既有安全解析器拒绝绝对路径与越界路径。此处理覆盖知识、来源、翻译、元数据等经统一入口启动的脚本，不改变领域脚本的路径安全契约。
- `已验证` Windows 键盘 TTY 从主菜单进入 `knowledge-generate`，以隔离合成来源、临时 API profile、能力登记和 tokenizer 完成只读预检，再向 `127.0.0.1` loopback mock 发送恰好一个合成请求。smoke 检查了草稿、摘要、provenance、运行完成回执、artifact 摘要、Key 未落盘、来源/双版本输入哈希不变及 reviewed 知识未发布。命令：`.venv\Scripts\python.exe tests\run_windows_knowledge_generation_tui_smoke.py --keyboard-tui`，退出码 0。
- `已验证` Windows 路径回归 `.venv\Scripts\python.exe -m unittest tests.test_translator_cli.TranslatorCliTests.test_knowledge_generation_normalizes_windows_relative_paths -v`：1 项通过；完整 CLI 模块 `.venv\Scripts\python.exe -m unittest tests.test_translator_cli -q`：108 项运行、0 失败、1 项按平台条件跳过。相关源码/测试 `py_compile` 和 `git diff --check` 通过。
- `已验证` 本次工作树整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1289 项运行、9 项按 Windows 环境能力跳过、0 失败（143.571 秒）。仓库规定的 `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（220.952 秒，退出码 0）；输出中的 safety-filter 与段落数异常由负向 fixture 触发，所有 HTTP 请求均指向本地 mock。
- 排查中曾用反斜杠提交 bundle-set 相对路径，planner 按安全契约拒绝；同一 synthetic bundle 改用 `/` 后只读预检为 `ready_for_extraction`、Provider 调用数为 0。将规范化提升到统一 CLI 进程启动边界，并更新 Windows 风格参数回归；另一次 PTY 批量粘贴吞掉空回答导致表单错位，逐提示交互重跑后完整 smoke 通过。
- `未验证` 本次 Provider 仅为 loopback mock；没有访问 Google 或其它真实 endpoint、用户 profile/Key、正式 K5 书籍数据，也没有创建 reviewed 知识。真实模型/tokenizer/route 匹配、项目质量、费用和授权验收仍待完成。

## 2026-11-25 Windows 已保存 API 协议切换 TTY

- `已修复` 已保存 API 池菜单明确标出可编辑 endpoint、协议或模型 ID；保存摘要显示协议变更、endpoint/model 是否变化及模型来源是否重置。仅切换协议时保留同一 endpoint 的授权、凭据与模型来源；改变 endpoint 仍走原有新接收方授权/Key 复用确认。
- `已验证` Windows 键盘 TTY 对四种保存后协议切换均已实走并回读 schema v6 profile：`--protocol-edit=openai-compatible-chat`（Responses → Chat Completions）、`--protocol-edit=openai-responses`（Chat Completions → Responses）、`--protocol-edit=anthropic-messages`、`--protocol-edit=google-interactions`。四次均确认 endpoint、model、来源证据、grant、职责与 Key 不变，且没有 endpoint 请求。定向 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_protocols tests.test_api_pool_probe -q`：150 项通过；单元覆盖协议选择、无重新授权/换 Key 及保存摘要。
- `已验证` 本轮完整 Windows 非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1288 项运行、9 项因 Windows 平台能力限制跳过、0 失败（130.277 秒）。仓库规定的 `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（207.520 秒，退出码 0）。E2E 输出中的 safety-filter 与段落映射异常来自被断言的负向 fixture；流量仅访问本地 mock server。
- `已验证` `.venv\Scripts\python.exe -m py_compile tests\run_windows_api_pool_tui_smoke.py` 与 `git diff --check` 通过。
- `未验证` 仅为本地 profile/TUI 与协议契约验证；未连接真实 Provider，不证明目标 endpoint 支持所选协议，也未验证真实服务兼容性或质量。

## 2026-11-25 Windows Gemini Embedding 2 已保存配置管理 TTY

- `已实现` `scripts/configure_api_pool.py` 的已保存 API 池管理新增文本嵌入 Provider 入口，可配置/轮换 Gemini Embedding 2 API Key、停用 binding 或取消返回。配置复用现有 `_configure_embedding()`；停用通过现有 profile 保存路径清除 Embedding 凭据引用，不触碰普通生成 API route。
- `已实现` Google Embedding binding 保持 API profile v8、独立 `source_text` grant、Google 数据层级和独立凭据引用。新配置取消、拒绝停用均保持原配置；停用 Embedding 时保留 Gemini Decision 1 binding。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：108 项通过，覆盖 saved menu 路由、配置/轮换/停用、旧 Embedding 凭据清理、Decision 保留以及配置中途取消/拒绝停用不写入。Windows 真实 TTY synthetic smoke 两项均通过：`tests\run_windows_api_pool_tui_smoke.py --embedding-binding` 和 `--embedding-disable`；分别验证 profile v8 保存/回读、`gemini-embedding-2`、`google-genai`、paid/source_text/origin 元数据、Credential Manager 隔离模拟及普通 API route 不变，停用后 Decision Key 仍在。两条均未请求 endpoint。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1287 项运行、9 项 Windows 能力跳过、0 失败（133.525 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（205.604 秒，退出码 0）。相关 Python `py_compile` 与 `git diff --check` 通过。
- `未验证` 没有访问真实 Google endpoint、用户 API profile、Credential Manager、Key、TM 或书籍数据。真实服务兼容、模型质量、Embedding 召回、配额、延迟和费用仍未知；旧 TM embedding 未重建或切换。
- 下一步仍按 [Embedding 检索评测](../../embedding-ranking-evaluation.md)的数据授权、development/freeze/held-out 与显式索引切换门禁推进；配置菜单可维护 binding 不等于真实服务或检索质量验收。

## 2026-11-25 Gemini Decision Score 受控评测实现

- `已实现` `gemini_decision.py` 增加默认关闭的 `include_score_experiment`。受控 trial 对最多 8 个 reviewed TM 候选使用固定五档 reusability rubric；Score 与现有 Noul relevance/fidelity、Choice 共用每条 query 的一个 Decisions API 请求。生产 RAG 不启用 Score，现有 Noul 门槛和 cosine fallback 不变。
- `已实现` Score 响应按 API rubric legend、0–4 加权期望分及五档概率校验；confidence 只验证为有限的 0–1 数值，不推断其必须等于最大档概率。无效 Score 只令 Score 实验无效，不丢弃有效 Noul/Choice。Score 排序仅在离线报告中比较，不触发生产重排、审核或发布。
- `已实现` 试验数据升为 `translatorai.tm-decision-gold.v5`，结果目录使用独立 v5 文件名；checkpoint v3、manifest v4、freeze v3 不覆盖旧 v4 产物。离线 evaluator 升为 report v2，并列比较 cosine、Noul、Choice、Score。Score 档位 3/4 对应人工 usable 标签的 Brier 指标是实验假设，不是生产规则。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_tm_decision_trial tests.test_tm_decision_evaluation -q`：45 项通过。覆盖 Decisions SDK loopback 的单请求多协议问题、Score rubric/解析/拒绝、单协议失败隔离、匿名采集、恢复状态和离线指标。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1283 项运行、9 项 Windows 能力跳过、0 失败（134.603 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、退出码 0（205.138 秒）；其中负向 pipeline 输出为被断言的 fixture。
- `未验证` 没有请求真实 Google endpoint、读取本机 profile/Key/TM/书籍数据或建立人工 gold set；没有真实模型质量、费用、配额、延迟或服务兼容性证据。Gemini Embedding 2 的当前接入与跨 identity 排名采集仍未产生项目质量结论，现有 TM 向量未重建或切换。
- 下一步：由数据所有者确认仓库外样本、Google 接收 endpoint、`source_text`/`translation_text` grants、预算上限、人工标签责任及预先约定的 held-out 门槛。获准后先采 development 并冻结，再采一次 held-out；按[Decision 排序评测](../../decision-ranking-evaluation.md)生成离线报告。在独立人工验收前，Score 继续只用于受控评测。

## 2026-11-25 Gemini Embedding cross-identity ranking capture

- `已实现` `tm_embedding_trial.py` 允许 baseline/candidate 使用不同 embedding identity，但仍要求当前 reviewed snapshot 的章节顺序和原文/译文 pair map 完全匹配。每份索引由对应 profile 生成 query vector，只在自身向量空间计算 cosine。
- `已实现` `scripts/collect_tm_embedding_rankings.py` 增加 `--baseline-profile` 与 `--candidate-profile`。默认仍使用当前 `%LOCALAPPDATA%\TranslatorAI\api-pool.json`；相同规范化 profile 路径和 identity 共用一次请求，其余组合分别生成。每个 profile 只读取对应 Embedding binding 与凭据；该 profile 的 `source_text` grant 用于预检和实际请求。
- `已实现` baseline 响应的 identity/vector 在发送 candidate 请求前立即核验；不匹配则停止第二次外发。每 query intent 覆盖两侧请求；任一请求后状态未知都会阻止两侧自动重发。manifest/checkpoint/freeze/capture/candidate-map 使用 v2 schema 与文件名，保留原 v1 结果。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_embedding_trial tests.test_embedding_provider_unit tests.test_api_pool_runtime -q`：40 项通过。新增覆盖不同 identity 的排序、profile 授权隔离、发送确认前不加载 profile、取消不读 profile、双接收端恢复确认、identity 错误时不请求第二侧，以及第二侧失败后的 unknown-state 恢复。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1280 项运行、9 项 Windows 能力跳过、0 失败（128.898 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（212.579 秒，退出码 0）；测试中的 safety-filter 与 paragraph-alignment 错误由预期负向 fixture 触发。
- `已验证` 相关源码/测试 `py_compile`、`scripts/collect_tm_embedding_rankings.py --help` 和 `git diff --check` 通过。回归期间只访问 `127.0.0.1` mock；没有真实 Google 调用或用户私有资料访问。
- `未验证` 未读取用户 profile、Credential Manager、Key、TM 或书籍数据；没有真实 Google 请求或人工 gold set。真实召回、质量、费用、延迟和服务兼容性未验证；未重建或切换现有 TM snapshot。完整整仓复验见本文件后续最新检查点。
- 下一步：本地实现和回归已完成。真实 quality trial 仍需数据所有者核准仓库外 query、两个接收端、授权和预算，并提供人工标注及预设 held-out 门槛；未具备前不发真实 query、不切换旧 TM snapshot。

## 2026-11-25 Gemini Embedding paired ranking capture

- `已实现` 新增 `tm_embedding_trial.py` 与 `scripts/collect_tm_embedding_rankings.py`，从同一批私有 query 和两份当前 reviewed TM snapshot 生成匿名 baseline/candidate top-8 排名及本地计时。采集器验证来源 manifest、reviewed pair map、章节顺序和向量 identity；query vector 在本机与两套索引计算 cosine。
- `已实现` 默认 dry-run 不读取 profile 或凭据。显式 `--send` 并输入 `SEND` 后，仅加载保存的 Embedding binding/key；逐 query 发送前校验 API Key、`source_text` grant 与当前 query identity。rank capture 不保存 query/原文/译文，candidate map 单独保存 chapter key/pair index，应留在仓库外私有目录。
- `已实现` 每条请求前 create-only `sent_unknown` intent、进程锁、断点恢复、development 冻结、held-out 输入封存、未知请求显式处置及保护既有聚合结果。损坏 checkpoint 中不可哈希 ID 也以受控 `EmbeddingTrialStateError` 关闭。
- 本检查点记录的是首次单 profile、同 identity 采集版本；其中“跨 identity 不支持”只代表当时状态。当前支持情况见本文件顶部的跨 identity 实施增量。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_embedding_trial tests.test_embedding_provider_unit tests.test_api_pool_runtime -q`：32 项通过；源码/测试 `py_compile` 与 collector `--help` 通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1272 项运行、9 项 Windows 能力跳过、0 失败（129.749 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（211.141 秒，退出码 0）。
- `未验证` 未发送真实 Google 请求、读取用户 profile/Key/TM/书籍或生成真实标签；无人工 gold set，不代表模型召回、语义质量、延迟或费用已验收。held-out 仍需 development 完成并冻结后才可采集；候选是否切换仍由人工审核和操作者显式决定。

## 2026-11-25 Gemini TM 文档向量批处理修正

- `已修复` `RAGEngine.update_translation_memory()` 不再逐段复用 query embedding；缺少兼容向量的新 TM 原文统一走 document 输入模式，最多每批 50 段，由共享 Embedding 2 adapter 分批请求。query 检索仍使用 query 模式。响应向量数量或 identity 不完整时，整次 TM 更新中止，不写部分数据；每条记录保存独立 identity 副本。
- `已修复` 章节事务恢复测试和两处直接构造 Pipeline 的 E2E fixture 改为 mock document batch helper。后两处 fixture 有意不授权外发 `source_text`，故必须在边界处 mock，不应因新写入路径绕过既有授权门禁。
- `已验证` 定向 RAG/Embedding/TM review/章节对齐测试 93 项通过；章节事务失败后重试两项通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1263 项运行、9 项 Windows 平台能力跳过、0 失败（125.271 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（213.008 秒，退出码 0）；负向 fixture 会在输出中打印预期的 pipeline 错误。
- `未验证` 没有发送真实 Google 请求、读取本机 TM/profile/Key 或重建旧向量。先前以 query 前缀生成的既有 TM 向量不会由此增量自动修复；须通过隔离 candidate 重建、排名对比、逐对人工审核和显式切换处理。此次测试验证路由与持久化契约，不证明真实召回或翻译质量提升。

## 2026-11-25 Gemini Decision 1 与 Embedding 2 当前工作区复核

- `已复核` 当前代码已将 Gemini Decision 1 接入 reviewed TM RAG 重排：每次最多 8 条候选共用一个 Decisions 请求，分别判断 query/source relevance 与 source/translation fidelity；仅在两项概率和 confidence 均达到当前保守门槛且领先第二名时改变 top-1，否则保留 cosine 顺序。受控试验可在同一请求中额外收集 `choice`；生产 RAG 不使用 Choice。D1 不生成、批准或发布译文。
- `已复核` Gemini Embedding 2 通过共享 adapter 用于 RAG query、TM 向量生成和章节对齐。query/document 分别采用文本任务前缀；每批仍将输入编码为独立 `Content`，校验逐项响应向量数值、数量及维度。新向量 identity 与旧索引隔离，需经候选重建、审核及显式切换后才可替换。
- `已实现` D1 有受控 trial、匿名 observation 和 Noul/Choice 离线 evaluator；Embedding 有候选重建与离线排名 evaluator。此复核时点 Embedding 尚无自动 baseline/candidate 同 query 排名采集器，已由顶部最新续接点补齐同 identity 采集；两项模型都没有项目级人工 gold set。官方 Decisions API 还提供 `score`，但将其用于译文审核分流是后续实验，不是当前生产路径。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_tm_decision_trial tests.test_tm_decision_evaluation tests.test_embedding_provider_unit tests.test_tm_embedding_evaluation tests.test_rag_engine_unit tests.test_tm_review tests.test_align_chapters_unit -q`：144 项通过。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1261 项运行、9 项平台能力跳过、0 失败（129.078 秒）。本轮全量 runner 的负向夹具会输出预期异常日志。
- `未验证` 未读取用户 profile、Credential Manager、Key、书籍或 TM 数据；未发送真实 Google 请求；也未重建或切换用户向量。Loopback/合成测试只验证本地 SDK 请求形状、响应解析、失败回退、批处理及状态契约，不证明真实服务兼容、模型身份、质量、延迟、配额或费用。
- 下一阶段依赖数据所有者提供仓库外且用途获准的样本、接收 endpoint、`source_text`/`translation_text` grants、预算上限、人工标签责任与预先约定的 held-out 门槛。D1 先冻结 development 后只做一次 held-out；达标后再单独试验 `score` 的审核优先级提示，绝不单独放行/发布。Embedding 的同 identity 和跨 identity 同 query 采集设施均已实现；获批后再完成 development/held-out 比较和逐对人工审核，操作者才能显式切换；失败时保留旧 reviewed snapshot 与 `TM_REVIEWED_PATH`。

## 2026-11-25 Gemini Decision Choice 受控对照与 v4 数据

- `已实现` `gemini_decision.rerank_translation_memory` 新增默认关闭的 `include_choice_experiment`。受控 trial 显式启用后，在 Noul 相关性/忠实度问题之外增加候选 `choice` 与 `none_usable` 选项；同一 query 仍只发送一次 Decisions API 请求。生产 RAG 不传该开关，排序返回值仍只由现有 Noul 策略决定。
- `已实现` Choice 结果只有在闭集概率合计为 1（容差 0.01）、API 选择为最高概率项、confidence 与该概率相符、概率/confidence 至少 0.8 且领先其他选项至少 0.15 时才标记为确定结果。候选获选还须通过四项 Noul 概率/置信度均不低于 0.8；`none_usable` 通过 Choice 门槛后记录为空排序。低把握保留数值证据并标为 `uncertain`；缺失/无效 Choice 不会使有效 Noul 结果失效。
- `已实现` 评测 schema 升为 `translatorai.tm-decision-gold.v4`，并列报告 cosine、Noul 与 Choice 的 relevance、faithfulness、usable 排名和有害/有益首位变化。只在 trial 写入 Choice 结果；`--dev-policy` 仍只回放 Noul 门槛。采集 checkpoint、锁命名空间、manifest 与冻结标记升级到 Choice-aware 版本，结果写入 `tm-decision-gold-v4.json`，既有 v3 工件不会被当作 v4 状态读取或覆盖。
- `已实现` CLI 的 `--send` 二次确认现在说明每条文本在一次 Decisions 请求中会同时用于 Noul 与实验 Choice 判断；未增加第二次请求。默认 dry-run 仍不读取 profile/key。
- `已验证` Google `google-genai` SDK loopback 实际请求 `/v1beta/decisions` 并解析 Choice 响应；测试覆盖晋级、可信弃权、低置信/平票、Choice 缺失但 Noul 有效、文本不落盘、恢复、冻结、未知请求和既有结果保护。受影响 4 个测试模块 43 项通过；源码/测试 `py_compile` 通过；文档 v4 JSON 样例由 `validate_dataset` 接受。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1261 项运行、9 项平台能力跳过、0 失败（127.857 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（211.676 秒，退出码 0）；其中打印的 content-filter 和段落错配异常由负向 fixture 触发。
- `未验证` 未发送真实 Google 请求、未读取 profile/Key/TM/书籍数据。Choice、Noul、Embedding 2 的真实质量/召回、延迟、费用和服务端兼容性仍未验证；没有人工审核金标集。
- 下一步：在调用 `--send` 前，由数据所有者确认仓库外样本、Google 接收端、授权类别、费用上限、人工标签和 held-out 预设标准。先收集 development、冻结候选/策略，再做一次 held-out 确认评测。生产 RAG 保持 Noul 路径；Embedding 2 仍需另行建立隔离排名采集/候选向量流程并经人工审核后才可切换。

## 2026-11-25 Gemini Decision 受控采集器（Choice 增量前检查点）

- `已实现` 新增 `tm_decision_trial.py` 与 `scripts/run_tm_decision_trial.py`。输入必须是仓库外经人工审核的单 split JSON；默认 dry-run 只校验结构和大小，不读 API profile/凭据。真实发送需显式 `--send` 并键入 `SEND`，随后才加载独立 Gemini Decision binding，并继续执行既有来源、数据类别和 Google 层级门禁。
- `已实现` 最多每个 query 发一个 Decisions 请求；发出前原子写入不含内容的 `sent_unknown` intent，收到唯一结果后写入 checkpoint。中断或结果不明时拒绝自动重发；只有操作者确认 provider 侧未收到请求才可解锁重试，或将其明确记成 `request_error`。OS 文件锁阻止同一数据集并发运行。
- `已实现` development 结果须全量完成后显式冻结；held-out 首次执行会封存完整输入摘要和 development 结果摘要，之后只允许用同一 held-out 文件恢复。数据集最终只保存匿名 ID、排序、人工标签、数值分数与遥测，不保存 query、原文、译文、prompt、Key 或自由文本响应。目标结果文件若不匹配当前 checkpoint，会在读取 profile/凭据和发请求前拒绝，绝不覆盖。
- `已修复` 恢复时先检查 checkpoint/intent 的类型、ID、hash 与记录字段；损坏状态以 `TrialStateError` 失败关闭。冻结流程先写 manifest 和结果，再创建冻结标记，避免写入失败后留下不可用的“已冻结”状态。Manifest v2 固定模型、协议、D1 policy ID 及阈值。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_trial -v`：14 项通过；包含 dry-run/取消不读凭据、文本不落盘、未知请求恢复、开发/留出冻结、损坏 checkpoint/intent、写入失败与既有结果保护。聚焦 D1/Embedding/RAG 组合最终回归 104 项通过。
- `已验证` 整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 最终复跑：1255 项运行、9 项平台能力跳过、0 失败（133.839 秒）；首次复跑的 1254 项结果仅作为中间检查点。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（222.810 秒，退出码 0）。
- `已验证` 整仓回归后又补了冻结阶段对既有结果文件的提前预检；最终代码重跑 `tests.test_tm_decision_trial` 14 项通过，以及 D1/Embedding/RAG 聚焦组合 104 项通过，覆盖该预检路径。
- `已验证` 受影响源码/测试 `py_compile`、采集 CLI `--help`、`.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）、4 份活动文档的 279 个本地 Markdown 链接目标及 `git diff --check` 均通过。
- `未验证` 未调用真实 Google endpoint，未读取用户 profile/Key/TM/书籍数据；没有人工 gold set 或真实质量/成本证据。
- 当前 G3 为`部分实现`：受控采集与恢复设施已就绪；仍需数据所有者确认样本/endpoint/grants/预算/预设门槛后，才能建立真实 development/held-out 集并产生服务质量结论。Embedding 2 仍需独立 candidate 和同批 query 排名比较后，人工审核才可切换旧向量。

## 2026-11-25 Gemini Decision SDK input token telemetry

- `已实现` `gemini_decision.py` 从 Decisions SDK response 的 `usage.total_input_tokens` 提取非负整数并加入可选内容无关 observation；字段缺失或异常时为 `null`，不影响 rerank 或 cosine fallback。请求失败不记录 token 用量。
- `已实现` D1 离线数据契约升级为 `translatorai.tm-decision-gold.v3`，逐请求可包含 SDK 报告的 `provider_input_tokens`；split 汇总报告 token 总量、观测数和完整性。外部 `reported_cost` 仍单独记录，token 数不被换算成账单金额。
- `已复核` Google 官方 [Decisions API 指南](https://ai.google.dev/gemini-api/docs/decisions-api)与[公告](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)描述共享输入上的 `noul`、`choice`、`score` 闭集问题。当前 RAG adapter 对最多 8 条已审核 TM 候选、在一个请求中各问相关性和原译忠实度；保持最多 16 个 `noul` 问题是本地数据/延迟边界。`choice`、`score` 和翻译质量分流仍等待 G3/G4 人工标签及留出集验收，不从接口能力推断质量收益。
- `已复核` Google 官方 [Gemini Embeddings 文档](https://ai.google.dev/gemini-api/docs/embeddings)描述 Gemini Embedding 2 的 query/document 文本任务前缀与独立向量输入。当前 `google-genai` SDK 3.6.1 的 `models.embed_content(contents=[...])` 对多条独立 `Content` 发出同步 `:batchEmbedContents` 请求，并逐项返回向量；这不同于 SDK 的异步 Batch job。`task_type` 只作本地向量身份标签，不作为 API 参数。`tests.test_embedding_provider_unit.EmbeddingProviderTests.test_gemini_embedding_2_sdk_loopback_batches_distinct_content_vectors` 核对实际 SDK loopback 路径和逐条响应。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_tm_decision_evaluation -v`：23 项通过；覆盖 SDK 用量、无效用量不影响排序、部分/完整采集、非法值拒绝及无请求约束。`.venv\Scripts\python.exe -m py_compile gemini_decision.py tm_decision_evaluation.py tests\test_gemini_decision_observation.py tests\test_tm_decision_evaluation.py` 通过。`docs/decision-ranking-evaluation.md` 的 v3 JSON 示例由当前 `validate_dataset` 校验通过。
- `已验证` 整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1241 项运行、9 项平台能力跳过、0 失败（126.231 秒）。loopback mock E2E `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过、0 失败（211.003 秒，退出码 0）。预期的 content-filter 和段落映射拒绝日志是 E2E 负向 fixture。
- `未验证` 未连接 Google endpoint、未读取用户 profile/Key、TM 或书籍正文。测试 response 的合成 token 数只验证契约，不代表模型真实用量、费用、质量或性能。
- 下一步：G3 仍需数据所有者确认试点样本、接收 endpoint、最小数据授权、费用上限、人工标签责任和预设 held-out 门槛。Embedding 2 仍需获准的隔离 candidate、排名比较与人工审核后才能切换旧 TM 向量。

## 2026-11-25 Google Gemini 数据层级门禁与 profile v8

- `已实现` Google Decision 1 与 Gemini Embedding 2 使用独立 API profile v8 数据层级字段和专用凭据；普通文本生成 route 仍为 schema v6。操作者需按 AI Studio 项目及适用模型当前条款声明 `paid`、`free_approved` 或 `unknown`。profile 无法证明实际计费层级；旧 Decision binding 缺字段时按 `unknown` 处理并阻止真实请求。
- `已修复` 两个章节对齐 Embedding mock 测试未声明数据层级，导致测试在 SDK 调用前被正确门禁拦截。测试现显式注入合成 `paid` 声明，不改变未知层级时的运行时拒绝行为。
- `已验证` 两项回归 `.venv\Scripts\python.exe -m unittest tests.test_align_chapters_unit.TestParagraphAlignmentUnit.test_embedding_client_receives_configured_timeout tests.test_align_chapters_unit.TestParagraphAlignmentUnit.test_embedding_count_mismatch_is_rejected -v`：2 项通过。整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1238 项运行、9 项因平台能力跳过、0 失败（127.628 秒）。聚焦 Google Decision、观测、Embedding、API pool/runtime 与 RAG 的 175 项回归此前通过。
- `已验证` Loopback mock E2E `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过（218.680 秒，退出码 0）；Windows API 管理真实 TTY 已覆盖 Decision 首配、授权拒绝、Key 轮换和停用。TTY 全部使用隔离 profile/合成凭据，不发送 Google endpoint 请求。
- `已验证` 本次相关源码/测试 `py_compile`、`.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）及 `git diff --check` 通过。
- `未验证` 没有读取本机 profile/Key/TM，没有发送 Google endpoint 请求，也没有人工审核的 Decision 或 Embedding gold set。真实模型访问资格、排序/召回收益、翻译质量、配额、延迟及费用均未验证；mock 和离线指标不能替代真实服务及人工质量验收。
- 当前阶段：本地接入、配置门禁、保守 TM 排序、Embedding 批量 adapter、匿名观测与离线评测工具已实现。下一阶段 G3 需数据所有者先批准试点样本、endpoint、`source_text`/`translation_text` 授权范围和费用上限，再创建 development/held_out 审核集。G4 的译文风险 triage、`choice`/`score` 均保持关闭；Embedding 只允许先建隔离候选、比较并人工审核，之后才显式切换。

## 2026-11-25 Gemini Embedding 检索离线评测工具

- `已实现` 新增 `tm_embedding_evaluation.py` 与 `scripts/evaluate_tm_embeddings.py`，读取严格的 `translatorai.tm-embedding-gold.v1` 输入，比较 baseline/candidate 索引的 relevant、translation-faithful、usable top-1/Hit Rate/MRR、有害 top-1 变化和可选查询耗时。向量身份按 embedding schema 1/2 校验；输入拒绝正文/译文等额外字段，报告只保留实验元数据与聚合值，不输出 query/candidate ID。
- `已实现` CLI 默认只输出 development；只有显式 `--split held_out` 才输出留出指标。输入可为单 split 或合并文件；query ID 不可跨 split。CLI 仅汇总已有排名，不调用模型、不读凭据、不采集排名或自动选索引。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_embedding_evaluation -v`：10 项通过，覆盖 Google/OpenAI-compatible identity、排名与标签校验、空召回、held-out 显式选择、耗时溢出、重复 JSON key、CLI 聚合/脱敏。`--help`、相关源码 `py_compile`、Markdown 本地链接与 `git diff --check` 通过。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1233 项通过、9 项平台能力跳过、0 失败（126.982 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（211.841 秒，退出码 0）；输出内 content-filter 和段落数不匹配是被断言的负向 fixture。
- `未验证` 当前没有人工审核的 Embedding gold set、自动两索引排名采集 runner 或真实 Provider 结果；未读取本机 TM/profile/Key、未重建/切换向量。该工具不证明 Gemini Embedding 2 的质量、召回、费用或延迟。
- 下一步：数据所有者确认样本、endpoint、`source_text` 授权和预算；实现受控排名采集路径或按审定流程生成匿名排名记录，再由人工标签并按 development/held_out 冻结规则比较。未验收前保留旧 snapshot 和 `TM_REVIEWED_PATH`。

## 2026-11-25 Gemini Embedding 2 candidate migration contract

- `已验证` `tests.test_tm_review` 现在核验重建候选逐条持久化 Embedding identity；若 Provider 返回的向量数量与 identity 维度不匹配，则不创建候选文件并保持源 TM 字节不变。Provider 调用失败、输入 TM/来源漂移和目标文件已存在的原有拒绝测试继续覆盖。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_review tests.test_apply_tm_review tests.test_embedding_provider_unit tests.test_api_pool_runtime tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_rag_engine_unit tests.test_api_protocols tests.test_api_pool_probe -q`：123 项通过。包含 Gemini Embedding 2 批量 SDK loopback、候选创建/逐对审核契约、Decision rerank/fallback 与 API 池运行时绑定；`.venv\Scripts\python.exe scripts\rebuild_tm_embeddings.py --help` 和测试文件 `py_compile` 通过。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1223 项通过、9 项平台能力跳过、0 失败（128.251 秒）。
- `未验证` 候选数据、TM、来源和回执均为测试合成数据；没有读取本机 TM/profile/Key、调用真实 Provider、切换 reviewed snapshot 或测量 Embedding 2 的真实召回/费用/延迟。
- 下一步：数据所有者授权并确认 endpoint、`source_text` grant 和预算后，才能在指定试点上生成隔离候选；候选须经过逐对人工审核和检索效果比较，再由操作者显式切换并保留回滚路径。

## 2026-11-25 Gemini Decision 1 与 Embedding 2 集成复核

- `已复核` Decision 1 已从 API 池独立配置进入 RAG：只接收已审核 TM 候选，以单次 Decisions 请求分别评估相关性和原译忠实度；服务错误或不确定结果保留 cosine 顺序。Embedding 2 已进入 RAG、TM 写入和章节对齐适配器，按批发送独立 `Content` 项，逐项核对响应，并用向量身份隔离旧向量。
- `已核对` Interactions 生成端点与 Models API 目录端点分别使用 `/v1/interactions` 和当前 Models API reference 列出的 `/v1beta/models`；两者不因版本号不同而合并。回归验证保留显式 `/v1beta` Base URL 行为。参考：[Gemini Interactions v1](https://ai.google.dev/api/interactions-api-v1)、[Google API versions](https://ai.google.dev/gemini-api/docs/api-versions)、[Google Models API](https://ai.google.dev/api/models)。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_tm_decision_evaluation tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_api_protocols tests.test_api_pool_probe -q`：116 项通过。SDK loopback 仅验证本地请求/响应契约、批处理和回退；未连接真实 Google 服务。
- `未验证` 未读取本机 profile 或真实 Key，未发送项目文本，未建立经人工审核的 D1 gold set，也未重建现有 TM 向量。真实模型身份/权限、Decision 排序质量、Embedding 召回、延迟、配额与费用仍未知。
- 后续：D1 需先有数据所有者批准的样本、接收 endpoint、最小数据授权及预算，再由人工建立隔离的 development/held_out 标签集并预先确定验收门槛。Embedding 2 需在隔离目录生成候选向量，比较召回并人工审核后才可显式切换。当前不扩展 Decision 的自动阈值校准、知识审核或发布职责。

## 2026-11-25 G2 评测样例与 schema 一致性修复

- `已修复` `docs/decision-ranking-evaluation.md` 的 held-out 示例原先将 `decision_status` 设为 `not_requested`，同时记录一次请求、延迟和费用，与 `tm_decision_evaluation.validate_dataset` 的约束冲突。现改为有效的 `uncertain` 响应，附带低于冻结门槛的合成分数；示例不含真实查询、TM 或项目数据。
- `已验证` 从文档提取示例 JSON 并交给当前 `validate_dataset`：通过；`.venv\Scripts\python.exe -m unittest tests.test_tm_decision_evaluation -q`：11 项通过；`git diff --check` 通过。
- `未验证` 该文档修正不构成经人工审核的 gold set，也不证明 D1 排序质量、真实服务可用性、延迟或费用。

## 2026-11-25 翻译运行确认中的 Decision 接收端说明

- `已修复` `/translation-run` 的外发摘要明确标出可选 Google Gemini Decision 1 是独立接收端，并说明它使用独立凭据及 `source_text`/`translation_text` 授权；确认提示也单独点名启用时的 Gemini Decision 1 API。提示准确称生成接收端为“本机已配置的 Provider”，不再声称摘要列出了实际 Provider 名称。摘要同时限定 Decision 只对已审核 TM 候选排序，不生成、写入或批准内容。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli -q`：107 项运行、1 项跳过、0 失败。覆盖 Decision 接收端、独立授权、最多 8 条 TM 数据披露、明确的确认提示及现有 profile 加载顺序。
- `已验证` 当前工作树 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1222 项运行、9 项平台能力跳过、0 失败（126.893 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过（210.508 秒，退出码 0）。E2E 打印的 content-filter 和段落数不匹配错误来自预期负向 fixture；测试只访问本机 loopback mock。
- `已验证` `.venv\Scripts\python.exe -m py_compile translator_cli.py tests\test_translator_cli.py` 与 `git diff --check` 通过。
- `未验证` 本次没有读取用户 profile/Key、调用 Google endpoint 或发送书籍/TM 内容；文案和合成测试不证明实时 endpoint、账户授权或 Decision 排序质量。

## 2026-11-25 Gemini Decision G2 anonymous observation and development replay

- `已实现` `gemini_decision.py` 可选 `observation_callback` 在成功、无效响应和请求异常时输出只含数值、状态、候选索引顺序、单次请求数与 SDK 调用耗时的事件；不包含 query、TM 原译文、异常文本或凭据。`rag_engine.py` 的 constructor 与单次 `query_translation_memory` 均可注入 callback；正常未设置时调用行为不变。callback 异常遵循既有 RAG fallback，保留 cosine 顺序。
- `已实现` `tm_decision_evaluation.py` 数据契约升级到 `translatorai.tm-decision-gold.v2`，记录逐候选四项 yes probability/confidence 与 outcome，并按 experiment 冻结阈值验证排序和状态。`scripts/evaluate_tm_decision.py --dev-policy MIN_SCORE:MARGIN` 可重放最多 32 组显式门槛；只对 development 计算指标并标记 `development_only`，held_out 指标不进入该模式输出，不自动搜索或选择阈值。旧 v1 schema 不作为当前输入兼容。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_evaluation -v`：11 项通过；`.venv\Scripts\python.exe -m unittest tests.test_gemini_decision_observation tests.test_gemini_decision -q`：8 项通过；`.venv\Scripts\python.exe -m unittest tests.test_rag_engine_unit -q`：39 项通过。覆盖 promotion/unchanged/invalid/request-error 数值观测与内容缺席、阈值和分数一致性、development-only 回放、callback 透传及原 cosine fallback。
- `已验证` `.venv\Scripts\python.exe -m py_compile gemini_decision.py tm_decision_evaluation.py rag_engine.py scripts\evaluate_tm_decision.py tests\test_tm_decision_evaluation.py tests\test_gemini_decision_observation.py tests\test_rag_engine_unit.py` 通过；评测 CLI `--help` 显示新选项。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1222 项运行、9 项平台能力跳过、0 失败（125.097 秒）。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过（211.238 秒，退出码 0）。日志包含测试预期的 content-filter 拒绝、段落不匹配等负向路径。改动的 7 份 Markdown 共检查 446 个本地链接目标，均存在；最终 `git diff --check` 通过。
- `未验证` 没有已审核 gold set、真实 Decisions API 请求、真实 Key 或真实服务费用/延迟；没有触碰书籍正文或本机 profile。callback 与 evaluator 的 synthetic 测试及 mock E2E 不能证明模型排序质量。
- 后续：先确认本机允许用于评测的样本、endpoint、`source_text`/`translation_text` grant 和费用预算；创建经人工审核且 development/held_out 隔离的数据。只在 development 比较显式策略，冻结后再做 held-out 确认。Embedding 2 仍须建立隔离候选向量、比较召回并人工审核后才能切换现有 TM；不得覆盖旧向量。

## 2026-11-25 Gemini Decision G2 offline evaluation foundation

- `已实现` 新增 `tm_decision_evaluation.py` 与 `scripts/evaluate_tm_decision.py`。输入 schema 固定为 `translatorai.tm-decision-gold.v1`，必须同时包含 development/held_out split，以及受限的 dataset/model/policy/index 标识；记录只接受匿名 query/candidate ID、cosine/Decision 排序、相关性与译文忠实度布尔标签、请求数、耗时和按币种分开的外报金额。
- `已实现` 按 split 分别计算 relevance、translation fidelity、两者联合 usable 的 top-1、Hit Rate@1/3/5/8、MRR@1/3/5/8、usable top-1 delta 与 beneficial/harmful promotion；`decision_order: null` 按 cosine fallback 计分。CLI 仅输出聚合指标和实验标识，严格拒绝未知字段、重复 JSON key、缺失 split、文本字段及非法数据，不调用 Provider 或凭据库。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_evaluation -v`：9 项通过。覆盖 split 隔离、标签维度、fallback、promotion、部分成本、重复/非法 ID 与排序、文本字段拒绝、重复 JSON key 和 CLI 不泄露 query ID。
- `已验证` `.venv\Scripts\python.exe -m py_compile tm_decision_evaluation.py scripts\evaluate_tm_decision.py tests\test_tm_decision_evaluation.py` 与 `.venv\Scripts\python.exe scripts\evaluate_tm_decision.py --help` 通过。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1216 项运行、9 项平台能力跳过、0 失败（127.117 秒），包含新增 evaluator 单测。
- `未验证` 仓库没有经审核的 D1 gold set；当前测试 fixture 全为合成 ID/布尔标签。没有执行真实 Decisions 请求，不能据此报告 D1 准确率、误提升率、真实延迟或成本。mock E2E 未在此增量后重跑。
- 后续顺序：数据所有者确认样本范围、数据 grant、endpoint 与费用上限；由审核者创建隔离的 development/held_out 标签集；先在 development 确定策略及预设门槛，再冻结策略并确认性检查 held_out。当前 D1 `0.8/0.15` 门槛不由工具校准，G3 的 `score`、知识 triage 和译文预警继续关闭。契约与命令见[Decision 排序评测](../../decision-ranking-evaluation.md)。

## 2026-11-25 Windows Gemini Decision profile v7 TTY configuration

- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --decision-binding`：从 Windows 键盘 TTY 加载隔离的 schema v6 profile，进入 `/api` 管理菜单，配置 Gemini Decision 1，确认 `source_text`/`translation_text` grants，录入合成来源证据和隐藏 Key，保存后回读 profile v7 binding 与专用凭据。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --decision-rotation` 从 v7 profile 轮换 Decision Key 后回读新 binding，确认旧 Decision credential reference 已清理、普通 API route/Key 保留；`.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --decision-disable` 停用 Decision 后确认 v7 profile 保留、Decision binding/ref 消失且普通 API credential 仍可读。三种成功场景均经 Windows 键盘 TTY 实走。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --decision-reject`：拒绝 `source_text`/`translation_text` 授权后向导以错误状态退出；profile 字节不变、没有 Decision Key、原 API 凭据仍可读，证明授权拒绝不保存部分 binding。
- Harness 核对 Decision model/protocol、grants、来源字段和独立 credential reference；普通生成 API route 保持原值，profile 不含 Key 明文，内存 vault 同时保有原生成 Key 和 Decision Key。随后从管理菜单返回并退出，没有进入工作流或发出 endpoint 请求。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：101 项通过；`.venv\Scripts\python.exe -m py_compile tests\run_windows_api_pool_tui_smoke.py` 与 `git diff --check` 通过。整仓 1207 项/9 项跳过及 7 项 mock E2E 结果见上方协议完成状态检查点；本次仅改 TTY harness 和文档，没有重跑整仓。
- 一次过快批量发送按键的停用 smoke 选中了默认“使用当前池”，最终状态断言失败关闭；按界面提示分步交互后 smoke 通过。没有因此触发外部服务。
- TTY 使用临时 profile 和进程内合成凭据后端；未读取用户 profile、Windows Credential Manager 或真实 Key，未访问 endpoint、公网或 Provider。结果验证本地配置交互与持久化，不验证 Decisions 服务权限或排序质量。

## 2026-11-25 API protocol completion and tool-output guard

- `已修复` Chat Completions、Responses、Anthropic Messages、Google Interactions 的文本解析现在只接受明确完成状态；截断、进行中、需续接、失败及未知状态均失败关闭。未接入的 tool/function 输出与未知内容块不会和已有文本拼成成功译文；安全拒绝仍返回 `content_filter`，交由流水线停止处理。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols -q`：17 项通过；联合 API/Decision/Embedding/RAG 回归：412 项通过。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1207 项运行、9 项平台能力跳过、0 失败（124.172 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过（209.056 秒，退出码 0）；子进程日志中预期的安全拒绝、段落对齐失败分支由测试断言覆盖。
- `已验证` Windows `.venv` 的 `google-genai` 版本为 3.6.1，`Client` 提供 `decisions` API；loopback 测试实际经过 SDK 发出 `/v1beta/decisions` 与 Gemini Embedding 2 `batchEmbedContents` 请求。未调用真实 Google 服务或读取真实凭据。
- `部分实现` Google Interactions、Decisions 和 Embedding 的实际端点/模型身份、账户权限、Decision 排序效果、Embedding 召回、延迟、配额及费用仍需真实服务验收。严格状态检查不代表供应商/中转渠道完全符合协议；失败时必须保留工作流错误，不把部分内容作为成功输出。

## 2026-11-25 Gemini Embedding 2 batching correction

- `已修复` 依据 Google Embedding 2 当前 API 文档的 aggregation contract，独立 `Content` 项可作为一个 `contents` 列表请求并逐项返回向量；普通字符串列表才会合并成单个聚合向量。之前 adapter 每个段落单独请求虽保持一段一向量，但增加了不必要的网络往返。
- `已实现` Gemini Embedding 2 现在按 `batch_size` 将输入包装成独立 `Content` 对象后批量请求，逐批核对响应数量、向量数值和总维度；mock 和 SDK loopback 同时检查批次请求与逐项向量顺序。查询/文档任务前缀与向量身份保持不变。
- `已修复` Google Gen AI SDK 的 Embedding 客户端明确设置 `HttpRetryOptions(attempts=1)`。SDK 文档记载默认最多重试 5 次；关闭隐式重试后，受控采集的单次 intent 不会在 SDK 内部重复发送，429/5xx 由当前调用直接返回给上层处理。
- `已验证` Embedding SDK loopback 断言显式设置单次尝试；本地合成 503 回归确认 SDK 只发送一次。该检查不覆盖真实 Google 的错误策略、账户配额或账单记录。
- `已验证` 最新验证结果在本节以下补记；SDK loopback 将两条输入放在一个 `batchEmbedContents` 请求，确认返回两条顺序对应且值不同的向量。loopback 只验证 SDK 请求/响应契约，不验证真实服务质量或账户额度。
- `未验证` 实际批处理的服务端限制、真实延迟/费用/配额与检索质量仍需按已授权 endpoint 测量；批处理减少 HTTP 请求数不代表费用或模型效果已有改善。切换现有 TM 前仍须创建隔离 embedding candidate 并比较/审核。

## 2026-11-25 Gemini Decision 1 yes/no contract

- `已修复` Decision 1 的相关性和原译忠实度都是原子 yes/no 判断；当前请求使用 Decisions API `noul`，并用 `true_description`/`false_description` 明确通过条件。此前用 `choice` 表达 yes/no，虽是封闭选项但不是该任务最合适的题型。
- `已实现` 响应解析验证 `type=noul`、yes 概率有限且在 API 有效范围内、confidence 为有限概率；每一维排序分取 yes 概率与 confidence 的较低值。任意题目无效、低置信度或差距不足时保留 cosine 顺序。
- `计划` 有序 `score` 适合固定 rubric，但尚未用于译文打分或其他业务判断。先在 reviewed 标注集比较误提升率和排序指标，校准阈值，再单独评估 `score`。本地 Decisions loopback 只证明请求/响应契约，不能代表模型准确率。

## 2026-11-25 Gemini integrations post-correction verification (earlier checkpoint)

- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_align_chapters_unit tests.test_translator_cli tests.test_api_pool tests.test_api_pool_runtime tests.test_api_pool_diagnostics -q`：322 项运行、1 项平台能力跳过、0 失败。覆盖 D1 `noul` 请求/响应、置信度回退、API profile v7 与凭据路由，以及 Embedding 2 Content 批次、批次切分、向量次序、RAG 和章节对齐。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1205 项运行、9 项平台能力跳过、0 失败，130.711 秒。
- `已验证` PowerShell 设置 `TEMP`/`TMP` 指向仓库 `scratch` 后运行 `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过，213.248 秒，runner 退出码 0。runner 输出的 content-filter 和段落数量 traceback 是预期负向 fixture。
- `已验证` 相关 Python 源码与测试 `py_compile`、`.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）和 `git diff --check` 通过。
- `未验证` 上述测试均未调用真实 Google 服务或使用真实 Key；不证明模型身份、账户权限、质量、延迟、用量和费用。E2E 和 SDK loopback 只验证本地协议契约。

## 2026-11-25 Gemini Decision 1 与 Embedding 2 接入

以下 bullets 记录 Gemini 两项能力首次接入时的分模块验证；“post-correction verification”小节记录两项协议修正后的当前整体验证。

- `已实现` API profile v7 是可选扩展：只在配置 Gemini Decision 1 时保存专用 Decisions binding、数据授权、来源声明和独立凭据引用；普通生成 API 仍使用 schema v6。显式配置/停用通过 `/api` 管理菜单完成；旧 v1–v6 profile 不自动迁移，编辑 API 时保留现有 Decision binding。Windows Credential Manager 路径由合成 vault 测试覆盖，没有读取用户凭据。
- `已实现` 当前 Decisions adapter 使用 Google 官方 Gemini API / AI Studio API-key 客户端；未接 Vertex / Google Cloud authentication 或 Cloud endpoint。
- `已修复` `gemini_decision.py` 现在向 `client.decisions.create` 传入官方示例所用的裸模型 ID `gemini-decision-1`，不添加 `models/` 前缀，避免将非规范请求值固化到适配器。
- `已实现` `gemini_decision.py` uses one shared input for up to 8 reviewed TM candidates and asks two independent `noul` questions per candidate: query/source relevance and source/translation fidelity. A candidate's rank score is the lower of the two yes probabilities and confidence values; the score must be at least 0.8 and lead the next candidate by at least 0.15 before it can move to the front. Otherwise cosine order is kept. Only reviewed TM snapshots are eligible; `ALLOW_UNREVIEWED_TM` compatibility data is never sent to D1. D1 does not generate or rewrite text and cannot approve, write, or publish TM. The run confirmation summary identifies the source and translation data that may be sent.
- `已实现` D1 配置明确请求者授权 `source_text` 与 `translation_text`，并经既有来源资格门禁；`unknown` 来源或缺类别授权会在网络请求前拒绝。请求错误、响应不完整或置信度不足时 RAG 保留原 cosine 顺序；SDK 自动重试设为一次请求，异常日志不包含输入文本或凭据。保存 profile 的运行环境与 `configure_api_pool.py -- <任务>` 直接激活入口均传递专用 Decision Key。
- `已实现` Gemini Embedding 2 使用独立 `Content` 项形成批次以保留逐条向量；查询/文档前缀分别保留，向量身份使用 `gemini-embedding-2-search-v1`。旧身份向量不混入检索；本机 TM 未重建，需由用户显式生成并审核 embedding candidate 后再切换。此前“多 Content 聚合”是对输入形式的误读，已按 2026-11-25 更正记录修复。
- `已验证` 首次接入时 `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_rag_engine_unit tests.test_api_pool tests.test_api_pool_runtime tests.test_api_pool_diagnostics -q`：175 项通过。该结果早于后续 D1 `noul` 合同修正；最终组合结果见“post-correction verification”。
- `已验证` 初次接入时 `.venv\Scripts\python.exe -m unittest tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_align_chapters_unit tests.test_translator_cli -q`：185 项运行、1 项平台能力跳过、0 失败。后续批处理契约和 D1 `noul` 更正后的结果以“post-correction verification”小节为准。
- `已验证` 首次接入检查点 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1205 项运行、9 项平台能力跳过、0 失败（126.932 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（212.381 秒，退出码 0）；这些记录早于后续 D1 与 Embedding 2 契约更正，当前复验见“post-correction verification”。
- `已验证` 首次接入时相关模块与测试 `py_compile`、`.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）及 `git diff --check` 通过；代码更正后的复验见上文当前检查点。
- `未验证` 当前 Google endpoint、真实凭据、D1 准确度、Embedding 2 检索质量/维度、配额、费用和延迟均未验证。当前 `0.8/0.15` 门槛是工程阈值，并非基于项目标注集的校准结果。loopback 不能证明真实服务可用。
- `计划` 官方 Decisions API 还支持有限选项 `choice` 与 ordered rubric `score`；本项目当前使用 `noul` yes/no 做 reviewed TM 非决定性重排。后续知识证据 triage、译文 rubric 预警和复杂度路由须先验证问题类型、添加最小数据授权，并通过人工标注集评估后再接调用点。

## 2026-11-25 K5.1 source and bundle revalidation

- `已验证` `scripts\validate_source_manifest.py` returned 356/356 for `source_manifest.json` and 532/532 for `source_editions_manifest.json`; `scripts\validate_kakuyomu_html_archive.py` verified 88 episodes and 356 archive files; `scripts\validate_source_editions.py` returned `verified` for 88/88 AI/human editions. AI index SHA-256 is `09da2e6c...`, human index SHA-256 is `f8ab7563...`, matching the active edition workspace.
- `已验证` `load_verified_ai_book_bundle` with `source_checkpoint.raw-html-refresh-2026-11-17.json` returned `verified`, 88 episodes, bundle-set SHA-256 `434b86a0...`, and AI bundle SHA-256 `173666f0...`.
- `已验证` Current `Knowledge/` still contains only legacy glossary/summary material; no draft candidate trio, `Glossary_reviewed.json`, or `STORY_SUMMARY_reviewed.json` exists. `Workflow/Runs/` is absent. Existing structural plan approval is not a knowledge review receipt.
- `未验证` K5.2–K5.5 remain open: no model-matched tokenizer JSON was found in the current repository, no explicit context/output/message/safety/call or cost budget is verified, the active real Provider route and allowlist remain unknown, and no real provider call or first-chapter translation has occurred. No `.env`, private API profile, credential value, protected freshness index, or chapter text was printed during this check.
- Next: use the current bundle only after the provider configuration owner supplies/verifies the tokenizer and non-secret limits and confirms the active route/grants. Run the read-only extraction budget plan first, then create/review/publish current-bundle knowledge, then do a supervised first-chapter trial. Do not substitute a synthetic TTY candidate for pilot knowledge.

## 2026-11-25 Windows API 四协议 TTY 配置保存与回读复验

- `已验证` Windows 键盘 TTY 首次配置分别选择 Chat Completions、Responses、Anthropic Messages 和 Google Gemini Interactions，并保存后重载 schema v6 profile。命令为 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile`、`--new-profile-responses`、`--new-profile-anthropic` 和 `--new-profile-google`。
- 每个场景创建 synthetic `main` Chat 和 `secondary` 目标协议，使用 Down/Enter 将初译路由到 `secondary`，确认 grants、输入隐藏 synthetic Key，并选择不联网后保存。Harness 回读并核验协议、职责、grant、凭据引用及 profile 不含 Key 明文。
- 四次场景均通过。使用临时 profile 与进程内内存凭据后端；没有访问 Windows Credential Manager、endpoint、公网或真实 Provider。此项只验证协议选择和本地持久化，不证明服务兼容性。

## 2026-11-25 Windows API 四协议 W4 loopback TTY 验收

- `已验证` Windows 键盘 TTY 分别经已保存池管理菜单，对四协议执行模型目录查询、方向键选择并保存模型 ID、确认一次合成生成请求，再返回当前 API 池。命令为 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe`、`--loopback-probe-responses`、`--loopback-probe-anthropic` 和 `--loopback-probe-google`。
- Harness 对每个协议断言恰好一条目录 GET 和一条生成 POST、所选模型、认证方式、固定合成 payload，以及 profile 中模型/协议/Key 引用状态。协议路径分别为 Chat `/v1/models` → `/v1/chat/completions`、Responses `/v1/models` → `/v1/responses`、Anthropic `/v1/models` → `/v1/messages`（含 `x-api-key` 与 `anthropic-version: 2026-10-21`），Google `/v1beta/models` → 稳定版 `/v1/interactions`。
- 四次 TTY 均通过；mock 仅绑定 `127.0.0.1`，使用临时 profile 与内存凭据后端。没有访问 Windows Credential Manager、公网或真实 Provider；loopback 只验证统一向导交互与协议适配，不证明外部渠道兼容、真实模型能力或费用。

## 2026-11-25 Windows API TTY 空目录回退与 429 边界

- `已实现` 扩展 `tests/run_windows_api_pool_tui_smoke.py`：`--loopback-catalog-empty-google` 让 Google 模型目录返回空列表；`--loopback-generation-429-google` 让 Interactions 生成返回 HTTP 429，并记录实际 mock 响应码。
- `已验证` 空目录 TTY 仅发送一条 `GET /v1beta/models`，接受离线手动 fallback 后将 `synthetic-manual-fallback-model` 保存到隔离 profile；没有生成 POST，原协议、职责、grant 和 Key 引用保持不变，profile 无 Key 明文。
- `已验证` 429 TTY 仅发送一条 `POST /v1/interactions` 并收到一条 HTTP 429，界面显示 `rate_limited`；没有目录请求或重试，模型、协议、职责、grant、Key 引用和 profile 内容保持原配置。
- `已验证` 再次实走 `--loopback-probe-google` 成功路径；292 项 API/协议/探测/pipeline 定向回归、相关 harness `py_compile` 与 `git diff --check` 通过。所有 TTY 使用临时 profile、进程内凭据桩和仅绑定 `127.0.0.1` 的 synthetic server；没有访问真实 Provider、公网、用户 profile 或 Credential Manager。
- `未验证` 这些结果不证明 Google 或其他协议在真实服务商/中转端点上的兼容性。W5 仍需配置所有者批准的 endpoint、数据类别、合成请求和预算；Ubuntu TTY/Linux Secret Service 需要相应环境。

## 2026-11-25 最终集成回归与协议兼容修复

- `已修复` 全书知识审核从已验证 bundle 重建 `source_input_map` 时，曾只传旧 `source_sha256`，导致带双摘要的新 provenance 被审核器误判为过期。现在审核 map 同时绑定 `raw_source_sha256` 和 `source_edition_sha256`；bundle 抽取/审核回归覆盖两个摘要值分别对应不同内容。
- `已修复` API 诊断旧测试将 `anthropic-messages` 当成不支持协议，现改为未知的 `experimental-protocol`，另断言 Anthropic Messages 不触发不支持诊断。Anthropic `2026-10-21` 请求适配不再发送共享流水线传入、但当前 Messages 版本不接受的 `temperature` 与 `top_p`。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_book_bundles -q`：15 项通过；`.venv\Scripts\python.exe -m unittest tests.test_api_pool_diagnostics tests.test_api_protocols tests.test_model_capability_store tests.test_knowledge_extraction_plan -q`：66 项通过；Anthropic 请求契约修复后 `.venv\Scripts\python.exe -m unittest tests.test_api_protocols -q`：15 项通过。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1189 项运行、9 项平台能力跳过、0 失败（119.512 秒）。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败（213.745 秒，退出码 0）。输出中的 content-filter、段落数不匹配和 pipeline 子进程失败来自 runner 断言的负向 fixture。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_knowledge_generation_tui_smoke.py` 在真实 Windows line-mode TTY 中通过统一 CLI、bundle/Tokenizer 只读预检、独立 Provider 确认和 1 次 `127.0.0.1` 合成请求；产物绑定 raw/edition 双摘要、run 完成清单及输入树哈希不变。产物仍是待审核 candidate；无真实 Provider 请求。
- `已验证` 最终源码/测试 `py_compile` 和 `git diff --check` 通过。TTY harness 无 TTY 时会按设计拒绝启动；完整交互复核使用 Windows 伪终端。
- `未验证` 真实 API endpoint、Provider/模型能力与费用、作品内容质量、Ubuntu TTY/Linux Secret Service 和部署。Loopback、mock E2E 与本地协议测试不证明真实渠道兼容。

## 2026-11-25 Windows 知识候选双摘要与 TTY 闭环

- `已修复` `CHAPTER_MAP` 将原始 normalized-source manifest 摘要与 `RAWs_AI` edition 文件摘要分开验证。`raw_source_sha256` 绑定归档 manifest 的 `content_sha256`；`source_edition_sha256` 绑定 AI edition 文件字节。旧 `source_sha256` AI 映射仍兼容。章节翻译、章节对齐、知识抽取和知识来源审核/发布都沿用这两个边界。
- `已实现` 新知识候选 provenance 的 `source_files` 与 chapter-local summary provenance 保存可用的 raw/edition 摘要；知识来源审计、Glossary 审核发布和 Story Summary 审核发布分别核验或保留字段。历史 provenance 可继续读取；缺少新字段的旧证据不会被伪称为包含双摘要。
- `已修复` 模型能力登记和知识预算计划器共用 `api_protocols.SUPPORTED_GENERATION_PROTOCOLS`，接受 Chat Completions、Responses、Anthropic Messages、Google Interactions；未知协议仍拒绝。Windows bounded CLI 的路由预检跳过重复 tokenizer 文件解析，执行器保留首次完整 tokenizer 校验和请求边界的路由/能力复核。
- `已修复` 知识抽取失败使用不含异常类型、异常文本、来源正文或凭据的通用提示，要求先核对 candidate run record、request intent、checkpoint 和 Provider log 再重试。Windows knowledge TTY smoke 为每次运行生成唯一 run ID；失败时留存并打印隔离合成目录，成功时清理该次合成目录。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_story_summary_review tests.test_model_capability_store tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_unit -q`：312 项运行、0 失败。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_knowledge_generation_tui_smoke.py`：Windows line-mode TTY 通过真实统一 CLI 菜单、只读预检与两次确认，向仅绑定 `127.0.0.1` 的 loopback 发出恰好 1 个合成请求；产物核对 raw/edition 双摘要、run 完成清单与 API Key 未泄露，SourceArchive、SourceHuman、RAWs_AI 哈希不变。没有调用真实 Provider 或公网。
- 一次先前的合成 smoke 因路径输入错位在预检前退出，未确认调用 Provider；失败工作区按恢复测试保留在 `%LOCALAPPDATA%\Temp\translatorai-knowledge-generation-tty-ali3sxbd`。不得将该尝试视为生成过候选或可直接恢复的 run。
- `未验证` 未运行整仓非 E2E/mock E2E、真实 Provider/endpoint、模型能力真实性或 Linux TTY/D-Bus；本地 loopback 只验证统一 CLI、持久化和可恢复路径。

## 2026-11-25 Google Interactions 稳定版路径复验

- `已实现` Google Gemini Interactions 默认生成 endpoint 为稳定版 `/v1/interactions`；模型目录查询使用官方 Models API 的 `/v1beta/models`。显式填写 `/v1beta` generation Base URL 时仍使用 beta generation path。官方版本与模型目录参考见[模型与 API 配置方案](model-provider-configuration-plan.md#2026-11-25-windows-api-池四协议与-interactions-版本复验)。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool tests.test_pipeline_contracts -q`：292 项运行、0 失败。覆盖默认/显式 v1 与 v1beta endpoint、认证头、Interactions request/response、目录探测、结构化 JSON 和 pipeline 路由。
- `已验证` Windows keyboard TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile-google`：创建 Chat 与 Google API、选择 Google Interactions 和 API role、确认 grants、以隔离 synthetic keys 保存 schema v6 profile 并读取核对，通过。仅内存凭据后端和临时 profile；没有请求外部 Provider。
- `已验证` 相关 API 源码、测试和 Windows harness `py_compile` 通过；`scripts\configure_api_pool.py --help` 通过；`git diff --check` 通过。
- `未验证` 没有使用真实 Provider key 或外部 API。协议实现仍限文本和结构化 JSON；流式、tools、多模态、事件流、具体渠道兼容性和真实翻译质量未验收。

## 2026-11-24 Windows API 四协议接入

- `已实现` API 池 v6 现可为每个生成 API 配置 `openai-compatible-chat`、`openai-responses`、`anthropic-messages` 或 `google-interactions`。Chat 沿用 OpenAI SDK；其余三种协议由 `api_protocol_client.py` 适配到流水线原有 `client.chat.completions.create` 调用边界。协议选择进入新建 API、已有 API 编辑、模型目录、合成连接检查和 pipeline route。
- `已实现` `api_protocols.py` 实现各协议 endpoint/auth/request/response mapping 与结构化 JSON 映射；Google Interactions 默认使用稳定版 `/v1/interactions`，模型列表使用 `/v1beta/models`，明确的 `/v1beta` Base URL 保持 beta 生成路径。`api_pool_probe.py` 按所选协议请求模型目录和固定合成文本生成。非 Chat REST 生成默认关闭自动重试；streaming、tools、多模态内容、Google/Responses event streams 不支持，未支持的调用参数或非文本消息在发网前拒绝。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool tests.test_pipeline_contracts -q`：该阶段记录 290 项运行、0 失败。用例覆盖端点归一、认证头、请求/响应 schema、JSON mode、协议模型列表、错误处理、无重试和 pipeline route 的 protocol 传递。
- `已验证` Windows 键盘 TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile-google`：新建 `main` Chat 与 `secondary` Google Interactions，完成六项职责中的初译路由 Down/Enter 选择、grant 确认、隐藏 synthetic Keys、选择不联网保存；profile 回读确认 Google protocol、职责、授权与凭据引用，且 profile 无 Key 明文。Harness 指引同时固定合成模型 ID；此路径只写临时 profile/进程内 vault，退出自动清理。
- `已验证` 针对本轮源文件与测试执行 `.venv\Scripts\python.exe -m py_compile ...` 和 `.venv\Scripts\python.exe scripts\configure_api_pool.py --help` 均退出码 0；单测中出现的 fallback、拒绝错误和 TM 写入异常日志来自负向 fixture，整组结果仍为通过。
- `未验证` 没有访问真实供应商/endpoint、读取用户 profile/Key、启动部署或重跑整仓非 E2E/E2E。真实 API 语义、模型目录差异、费率、能力与翻译质量仍须在配置所有者批准后单独验收。若某渠道的协议方言有差异，可在对应 adapter 内修正，不需要 profile schema 迁移。

## 2026-11-24 Windows API 来源默认值与 TTY 复验

- 本节是来源默认值和 TTY 验收的时间点记录；其中“生成协议由 Chat 自动采用”已被本页顶部的四协议接入记录替代。
- `已实现` 首次生成 API 配置和已保存池新增 API 均不要求用户声明模型来源；来源元数据保持 `unknown`，不从模型 ID、Base URL 或协议推断。基于可信资料登记来源仍由 API 管理中的独立动作完成；未知来源继续受高暴露请求门禁限制。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：95 项运行、0 失败。回归覆盖首次向导默认 `unknown` 且没有来源输入提示、HTTP 授权顺序、拒绝数据授权时不读取 Key，以及保存池新增 API 默认来源并保持凭据/profile 不变量。
- `已验证` Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile` 与 `--add-api` 均退出码 0。首次配置实走两个 API、六项职责及 Down/Enter 选择、两项 grants、隐藏 Key 和隔离 profile 保存；新增 API 实走职责重绑、最小类别新增授权、保存和 Key 回写。两条路径均没有来源声明提示，harness 核对新增来源为 `unknown`。
- `已验证` Windows 默认键盘 TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-save-profile` 从统一主菜单进入 API 向导，选择六项职责、确认 grants、输入隐藏 synthetic Key，选择不联网继续并保存 schema v6 profile，再进入并退出工作流菜单。Harness 从 Windows Credential Manager 回读随机 synthetic Key，确认 profile 不含 Key 明文且退出后临时数据已清理；没有 endpoint 请求，也没有来源声明提示。
- 两项 TTY 使用隔离 synthetic profile、临时目录和内存凭据后端；未探测公网 endpoint、未读取用户 profile/Key，也未访问真实 Provider。生成协议仍由唯一实现 `openai-compatible-chat` 自动采用；可选 embedding 是单独流程。
- 新增键盘 TTY 使用随机隔离凭据并清理；它只验证 Windows 凭据存储往返和真实统一菜单交互，不读取既有 Credential Manager 条目，也不证明 endpoint 或 Provider 可用。
- `已验证` API/CLI 定向组合 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_windows_api_translation_smoke tests.test_embedding_provider_unit -q`：302 项运行、4 项跳过、0 失败（20.027 秒）。相关源码/测试/harness `py_compile` 与 `git diff --check` 通过。
- 本增量后未重跑整仓非 E2E；此前 1165 项运行、9 项跳过只作为较早快照，不代表本增量后的整仓结果。

## 2026-11-24 Windows TM 审核发布 TTY 闭环

- `已修复` `/tm-publish-reviewed` 先前把用户提供的回执文件名直接作为子进程路径；审核模板实际位于 TM 文件目录，导致从统一 CLI 发布时在仓库当前目录查找并返回 `FileNotFoundError`。现在将回执文件名相对 TM 所在目录解析，并在提示中明确目录。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_review tests.test_apply_tm_review tests.test_translator_cli -q`：119 项运行、1 项平台能力跳过、0 失败；新增 CLI 回归断言回执路径锚定到 TM 目录。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_tm_review_tui_smoke.py` 在真实 Windows line-mode TTY 连续执行 `/tm-review-prepare` 与 `/tm-publish-reviewed`。隔离 fixture 创建 2 条 pending pair；harness 写入一条 synthetic approved 与一条 rejected 决定，再通过 CLI 发布快照。重载器确认快照仅含已批准 pair，原 TM 与来源 manifest 字节保持不变。
- `已验证` `.venv\Scripts\python.exe -m py_compile translator_cli.py tests\test_translator_cli.py tests\run_windows_tm_review_tui_smoke.py` 通过。没有调用 Provider；所有来源、译文、TM、回执、快照和 `LOCALAPPDATA` 均在 harness 临时目录中。
- 本轮未重跑整仓非 E2E；既有 1165 项运行、9 项跳过结果早于本次 TM 路径修复，不作为该修复的验证证据。
- synthetic pair decisions 只证明 CLI 路由与本地快照过滤，不是人工审核结果或真实作品批准。TM 嵌入候选涉及原文外发，未在此 smoke 中执行；真实 Provider 与运行时切换仍需单独预检及授权。

## 2026-11-24 Windows 知识概要审核发布 TTY 闭环

- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_story_summary_review tests.test_translator_cli tests.test_source_ingestion -q`：176 项运行、1 项平台能力跳过、0 失败。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_knowledge_summary_tui_smoke.py` 在真实 Windows line-mode TTY 连续执行 `/knowledge-review-prepare` 与 `/knowledge-publish`。选择全书概要操作；隔离 fixture 先生成 pending 回执，harness 核验 candidate/provenance 摘要绑定后写入 synthetic approval，CLI 再发布 reviewed summary bundle。加载器复验通过，原概要候选、provenance 和来源 manifest 字节未改变。
- `已验证` `.venv\Scripts\python.exe -m py_compile tests\run_windows_knowledge_summary_tui_smoke.py` 通过。所有来源、摘要、回执、bundle 和 `LOCALAPPDATA` 均位于自动清理的临时目录；没有调用 Provider。
- synthetic approval 只验证菜单路由、回执和本地来源核验，不是人类语义审核或真实作品批准；真实候选生成、Glossary 全书 bundle 发布与 Provider 行为仍须分别验收。
- `已验证` 完成当前增量后重跑 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1165 项运行、9 项跳过、0 失败（132.921 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 的本地 mock E2E runner：7 项通过、0 失败（222.199 秒，退出码 0）。E2E 期间输出的内容拦截、段落不匹配等错误是负向 fixture 的预期结果；仅请求 loopback mock，不代表真实 Provider 验收。

## 2026-11-24 Windows 临时 API 配置到审核发布与 EPUB 候选 TTY 闭环

- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-save-profile`：Windows 默认键盘 TUI 从统一主菜单进入 `/api`，配置一个 API、六项职责、来源 `unknown` 和 grants，跳过 embedding 与 endpoint 探测，保存 schema v6 profile，再继续并退出工作流菜单。Harness 从 Windows Credential Manager 回读 synthetic Key，确认 profile 无 Key 明文；随机凭据和临时 profile 在退出时清理。
- 本场景使用临时 `LOCALAPPDATA`、`https://main.test/v1` 和固定 synthetic Key；只验证配置保存、凭据往返和菜单恢复，不访问真实 endpoint/Provider，也不证明服务可用性。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-temporary-probe` 在 Windows 默认键盘 TUI 中从 `run_translator.py` 主菜单进入 `/api`，配置单 API、六项职责、来源与授权，显式发出一次 loopback 合成 Chat，拒绝保存后继续到临时工作流菜单，再用 End/Enter 退出内外两层菜单。Harness 确认只收到一条固定 Chat 请求，未留下 profile 或 capability registry。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_temporary_api_translation_tui_smoke.py --review-publish --epub-candidate` 在 Windows line-mode TTY 中从统一 `/api` 创建未保存的临时配置，进入 `/translation-run` 执行合成翻译，再从独立 CLI 会话依次执行 `/translation-review-record`、`/translation-review-prepare`、`/translation-review-finalize`、`/translation-publish` 和 `/epub-candidate`。
- loopback endpoint 只绑定 `127.0.0.1`；翻译实际发送 4 个合成 Chat 阶段请求和 1 个 embedding 请求。harness 随后核验阶段决策、八项 checklist、独立性字段、候选 SHA-256、已发布译文与草稿字节一致、review snapshot 与批准回执字节一致、publication receipt 摘要以及最终 `published` run 状态。没有保存 profile，测试退出时临时目录自动清理。
- `/epub-candidate` 消费已发布的一话合成译文和当前 source manifest，成功生成 `candidate.epub` 与 `build.json`。harness 核验 build/source lineage、Pandoc 版本、输入与产物字节数/hash、ZIP CRC、container、spine XHTML 及输入字节不变；sidecar 明确标记 candidate 和 `not_evaluated`。`epubcheck` 未运行，该候选不等于审核或可发行 EPUB。
- `已修复` 验收器原先把发布文件名写死为 `episode-0001.md`，与实际计划映射的 `episode-0001-101.md` 不一致；现在按已验证草稿的文件名定位发布结果。此差异只影响 smoke harness 断言，发布器按 run manifest 正确发布。
- `已验证` API/CLI/TTY 定向回归：302 项运行、4 项平台跳过、0 失败；CLI/EPUB 定向回归：136 项运行、1 项跳过、0 失败。两个 Windows TTY harness 均通过 `py_compile`；`git diff --check` 通过。键盘 TUI 与 line-mode 翻译闭环均由真实 Windows 控制台直接执行。
- 审核结论与独立 reviewer 标签由 synthetic fixture 输入，不是人类语义审核、身份认证或真实作品批准。没有读取用户 profile/Key、枚举 Credential Manager、访问公网或真实 Provider。

## 2026-11-24 Windows 双版本准备与校验统一 CLI TTY

- 基线：Windows 分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；工作区原有 API/CLI/知识流程修改均保留。本增量在 `translator_cli.py` 接入既有 `scripts/export_source_editions.py`，新增 `/editions-prepare`；新增 CLI 契约测试和 `tests/run_windows_editions_tui_smoke.py`。未暂存、提交、回滚或清理；TTY 输入、归档、输出和 `LOCALAPPDATA` 均位于临时目录。
- `/editions-prepare` 收集 source root、含章节分组的 catalog、两份 manifest、人读/AI 输出根目录、可选正整数来源字节上限及安全索引刷新选择；写入前显示来源和输出范围并要求 `yes`。它使用固定 argv、`shell=False`，不联网或调用 Provider；既有 exporter 继续负责根目录隔离、字节冲突拒绝、不可变版本和受约束的索引刷新。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_source_editions -q`：133 项运行、1 项平台能力跳过、0 失败。新增用例覆盖固定 argv、刷新/字节上限参数、无效上限及拒绝确认。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_editions_tui_smoke.py` 在 Windows line-mode TTY 中连续执行 `/editions-prepare` 与 `/editions-check`。隔离的一话 synthetic v2 catalog 生成 7 个文件；验证器返回 `status=verified`、`episode_count=1`。Harness 复核输入与归档 raw 字节、source manifest 字节、edition manifest 中所有文件哈希及 AI/人读索引摘要。
- `未验证` 本 TTY 不覆盖真实作品内容、失败后人工恢复、真实目录索引刷新、人读版阅读器效果或语义保真；底层 source-edition 测试覆盖其领域边界。没有网络、Provider、用户 profile 或现存项目数据访问。

## 2026-11-24 Windows 本地来源导入与校验统一 CLI TTY

- 基线：Windows 分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；保留工作区既有 API/CLI/知识流程与文档修改。本增量只新增 `tests/run_windows_source_import_tui_smoke.py` 和对应记录，未改生产逻辑、未暂存/提交/回滚/清理。测试输入、归档及 `LOCALAPPDATA` 均位于自动清理的临时目录。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_local_source_ingestion_cli tests.test_translator_cli -q`：116 项运行、1 项 Windows 能力跳过、0 失败。来源导入 CLI 的 12 项契约测试覆盖明确 catalog、输入字节保持、路径越界/别名、重复字段、空/超限 catalog 和 archive limit 暂停；统一 CLI 测试覆盖参数和确认取消路径。正文不回显由 CLI 契约测试核实。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_source_import_tui_smoke.py` 在 Windows line-mode TTY 中从统一菜单执行 `/source-import`，输入临时 source root、相对 catalog 和临时 archive root，显式确认后执行只读 `/source-check` 并退出。`validate_source_manifest.py` 输出 `schema_version=1 artifacts=2 files_verified=2`。harness 收尾还检查 checkpoint 为 `complete`、唯一 episode 已发现且完成、manifest 内所有文件 hash 有效、唯一 raw artifact 与输入逐字节相同、输入源文件未改变。
- `已验证` `.venv\Scripts\python.exe -m py_compile tests\run_windows_source_import_tui_smoke.py` 与 `git diff --check` 通过。没有联网、调用 Provider 或接触真实作品文件。
- `未验证` 本记录只覆盖本地一话成功导入和 manifest 校验 TTY；真实作品导入、公开网页采集、断点续采 TTY 和后续版本物化仍分别受数据授权与对应流程验收约束。底层失败/暂停状态由单测覆盖，不等于本 TTY 验收覆盖了所有状态。

## 2026-11-24 Windows API W0–W4 较早的 299 项快照

- 本节是下方当前工作树复验前的历史快照；当前测试计数和 TTY 结果以[后续复验](#2026-11-24-windows-api-w0w4-当前工作树复验)为准。

- 基线：Windows 分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；工作区已有 API/CLI/知识流程与文档修改，本次均保留，未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_windows_api_translation_smoke tests.test_embedding_provider_unit -q`：299 项运行、4 项 Windows 能力跳过、0 失败（20.875 秒）。测试输出中的本地 loopback HTTP 请求由合成测试夹具处理。
- `已验证` Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile`：从统一入口完成双 API 配置、`INITIAL_MODEL` 用 Down/Enter 选择第二 API、来源保留 `unknown`、确认最小 grants、隐藏输入合成 Key、选择不联网继续、保存隔离 profile 并返回入口；harness 断言通过。
- `已验证` Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe`：从隔离 v6 profile 进入管理菜单，确认只向 `127.0.0.1` mock 查询 `/models`，Down/Enter 选择 `synthetic-selected-model` 并确认保存，再确认一次固定合成 Chat；harness 检查请求、路由和临时凭据状态后通过。
- `已验证` `.venv\Scripts\python.exe scripts\configure_api_pool.py --help`、`git diff --check` 通过。两个 TTY 场景使用临时 profile 和内存凭据后端；没有读取用户 profile/Key、枚举 Credential Manager、访问公网或真实 Provider。
- `未验证` W5 真实 profile/endpoint/Provider、模型来源/能力/费用/政策及 Ubuntu TTY/Linux Secret Service。真实端点测试仍需配置所有者批准 endpoint、允许发送的数据类别、合成请求内容和预算；本次 loopback 结果不替代该验收。

## 2026-11-24 Windows metadata M0–M4 synthetic TTY 成功路径与 catalog 校验

- 基线：Windows 分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2。工作区原有 API、CLI、知识流程和文档修改均保留；本增量改动 `translator_cli.py`、`tests/test_translator_cli.py`、`tests/run_windows_metadata_tui_smoke.py` 及本记录、项目状态、CLI 计划和 handoff。未暂存、提交、回滚或清理；受保护 freshness JSON 未读取或修改。
- `已修复` metadata EPUB TUI 现在明确要求 EPUB catalog 使用相对于已审核译文根目录的正斜杠相对路径。CLI 在继续收集来源和构建参数前，使用 `resolve_relative_path()` 与 `open_regular_file()` 验证路径位于根目录内且是现存普通文件；绝对路径、越界、缺失或非普通文件均显示安全提示并停止，不启动构建。底层 builder 仍会独立复验该路径。
- `已验证` `tests.test_translator_cli` 覆盖合法 `catalog.json` 被原样传入 builder，以及绝对路径在确认/启动前被拒绝。`.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_metadata_translation -q`：143 项运行、1 项跳过、0 失败；随后扩展 `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_metadata_translation tests.test_epub_builder tests.test_book_bundles -q`：187 项运行、1 项跳过、0 失败。
- `已修复` 成功 TTY harness 原先把 metadata plan 字段版本误用为 EPUB 章节的 normalized source 版本；现在从 synthetic source manifest 按 episode artifact ID 读取当前 `normalized_source` version，符合 EPUB builder 的来源版本契约。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py --synthetic-approved-review-epub` 在 Windows 键盘 TUI 中退出码 0：导入 8-field synthetic manual candidate、创建 pending review template、由 harness 明确写入非人审 synthetic 决定、经 CLI 创建 8-field approved review receipt、发布 metadata artifact，并用 Pandoc 3.9.0.2 构建 1 章 EPUB candidate。Harness 验证批准 artifact 与回执 lineage、翻译标题 overlay、build sidecar digest、ZIP CRC、container package 和 spine XHTML；EPUB 输入 catalog 原字节不变且临时 overlay 已清理。
- synthetic review fixture 只验证字段/摘要/路径/执行器和 CLI 的结构与交互契约，不是人类语义审核，也不构成真实项目批准。EPUB 验证中的 `epubcheck` 为 `not_run`；未通过真实项目内容、阅读器或 Notion consumer 验收。没有调用 Provider、读取用户凭据、访问外网或改动真实项目数据；所有 harness 数据处于 `TemporaryDirectory` 并在结束后清理。
- `未验证` 真实人工 M2 决定、真实 M3 发布及真实作品的 M4/consumer 验收仍未完成；W5 真实 Provider、Ubuntu TTY/Linux Secret Service 和部署亦未验证。此前“仅有 M4 missing-artifact refusal”是本次成功合成 TTY 前的历史状态，不能覆盖本节。

## 2026-11-24 Windows API W0–W4 当前工作树复验

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；工作区已有 API、CLI、知识流程和文档修改。本轮仅复验 API 定向测试/Windows TTY 并同步当前文档；未改业务代码、未暂存、提交、回滚或清理既有修改，受保护 freshness JSON 未读取或修改。
- `已验证` Windows API/CLI/TUI/embedding 定向回归：`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_windows_api_translation_smoke tests.test_embedding_provider_unit -q`：302 项运行、4 项 Windows 能力跳过、0 失败（本次复跑 20.442 秒）。
- `已验证` 当前完整非 E2E 回归：`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1165 项运行、9 项跳过、0 失败（127.743 秒，退出码 0）。输出含失败注入、无效响应与 fallback 场景的预期日志；不代表调用真实 Provider。
- `已验证` API 向导及相关运行时/harness 的 `py_compile`、`.venv\Scripts\python.exe scripts\configure_api_pool.py --help` 和 `git diff --check` 均通过。新增 unified saved-profile harness 通过 `py_compile` 和 Windows 真实 TTY 执行。
- `已验证` Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile`：本次重新实走新建双 API profile，协议自动采用唯一已实现的 `openai-compatible-chat`，按 Down/Enter 将 `INITIAL_MODEL` 绑定到 secondary；确认来源 `unknown` 和最小数据类别授权，输入隐藏的 synthetic Key，选择不联网、保存并退出。Harness 回读 schema v6、职责/grants 和内存凭据，确认 profile 无 Key 明文。
- `已验证` Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe`：显式查询仅绑定 `127.0.0.1` 的 synthetic `/models`，用 Down/Enter 选择 `synthetic-selected-model` 并确认保存，再显式发送一次固定 Chat 请求。Harness 校验恰好一次 GET/POST、请求模型与 Key 头、profile/vault 状态，随后返回并退出。
- `已验证` 本次再次执行 `--unified-keyboard-save-profile`：从默认键盘 TUI 进入统一 `/api`，保存 schema v6 profile；Harness 从 Windows Credential Manager 回读随机 synthetic Key，确认配置无明文 Key，并清理临时 profile/凭据。此次没有访问 endpoint。
- `已验证` 本次再次执行 `--loopback-probe`：本机模型目录选择和固定合成 Chat 交互均通过；loopback mock 仅绑定 `127.0.0.1`，未访问公网或真实 Provider。
- `已验证` Windows Credential Manager 合成凭据专项：`.venv\Scripts\python.exe -m unittest tests.test_api_pool.PoolTests.test_windows_credential_round_trip_with_synthetic_key tests.test_api_pool.PoolTests.test_persisted_profile_round_trip_with_windows_store -v`：2 项通过。只写入、读取并清理测试生成的随机 synthetic target；未枚举或读取其他凭据。
- `--new-profile` 与 `--loopback-probe` 使用临时 profile 和进程内凭据桩；统一保存 profile 场景只使用 harness 生成并清理的随机 Credential Manager target。未读取用户 profile/Key、枚举其他凭据、访问公网或真实 Provider。W0–W4 其他隔离 TTY 场景见本文前述记录。
- 结论：API 向导本地范围没有发现新的 Windows 实现缺口。新建/编辑所需的非秘密字段、schema v6/显式迁移、角色方向键选择、grant/source 声明、凭据生命周期、诊断/能力登记和显式 W4 loopback 路径已有实现及隔离测试。仅支持的生成协议为 `openai-compatible-chat`，可自动填入；模型来源与数据授权仍须配置者明确声明/同意，不能由系统可靠推断。
- `未验证` W5 真实 profile/endpoint/Provider、模型身份/能力/费用与服务政策，以及 Ubuntu TTY/Linux Secret Service。真实服务探测须由配置所有者明确给出批准的 endpoint、可发送的数据类别、合成请求内容和预算上限；不得用本地 loopback 结果替代。

## 2026-11-24 Windows saved-profile API 翻译 TTY 完整复验

- `已验证` `.venv\Scripts\python.exe tests\run_windows_temporary_api_translation_tui_smoke.py --save-profile` 在 Windows 真实 TTY 中从统一 `/api` 创建并保存隔离 schema v6 profile，随后继续到工作流菜单执行 `/translation-run`。endpoint 为 harness 绑定的 `127.0.0.1` loopback；Chat 与 embedding 使用 synthetic Key，保存选择是本测试的明确操作。
- `已验证` post-run 检查重新加载 Chat 与 embedding 路由、协议、模型 ID、职责、grants 和凭据；profile 不含 Key 明文。翻译实际发出 4 个 Chat 阶段请求及 1 个 embedding 请求，生成 `review_pending` 草稿并更新隔离 TM，没有发布。计划、知识和审核输入由 harness 生成的 synthetic fixture 提供，不代表人工语义审核或真实作品验收。
- `已验证` harness 的 `finally` 使用隔离 profile 引用清理 Windows Credential Manager 中的 synthetic 凭据；profile 与能力登记均未留存，临时工作区退出后移除。该路径没有读取用户 profile/Key、枚举其他凭据、访问公网或真实 Provider。
- `已验证` API/CLI/embedding 定向回归：`.venv\Scripts\python.exe -m unittest tests.test_windows_api_translation_smoke tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_embedding_provider_unit tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：298 项运行、4 项跳过、0 失败。跳过项是当前 Windows 不具备的跨平台能力用例。
- `已验证` `.venv\Scripts\python.exe -m py_compile scripts\configure_api_pool.py api_pool.py api_pool_store.py api_pool_probe.py api_pool_runtime.py api_pool_diagnostics.py credential_store.py interactive_selector.py translator_cli.py tests\run_windows_temporary_api_translation_tui_smoke.py tests\test_windows_api_translation_smoke.py` 与 `git diff --check` 通过；该次 smoke 使用的临时工作区已确认移除。
- `未验证` 本轮未重跑整仓非 E2E 回归；1160 项/9 项跳过是此前结果。真实 endpoint、Provider 兼容/身份/费用/政策、真实用户 profile、Ubuntu TTY 与 Linux Secret Service 仍需配置所有者批准和对应环境。

## 2026-11-24 Windows API 到翻译 synthetic TTY 复验

- `已验证` `.venv\Scripts\python.exe tests\run_windows_temporary_api_translation_tui_smoke.py` 由 Windows line-mode TTY 实际从统一 `/api` 配置 Chat 与 embedding route，授权仅用于合成 fixture，跳过 endpoint 探测，拒绝保存 profile 后继续到工作流菜单并执行 `/translation-run`。
- `已验证` 运行实际发出 4 个 Chat 阶段和 1 个 embedding 请求，全部到 harness 绑定的 `127.0.0.1` loopback；生成 `review_pending` 草稿并更新临时 TM，没有发布，profile/capability registry 未保存。项目、source、plan、knowledge、review receipt、LOCALAPPDATA 与输出都在临时目录。
- `已验证` 仓库完整计划、批准回执和知识输入由 harness 生成 synthetic fixture；这些结构性通过不代表人工语义审核、真实作品授权或翻译质量。未访问真实 Provider、用户 profile/Key、公网、Notion 或 Pandoc。
- `已修复` 复跑发现 harness 指引要求输入“打印出的译文目录”但未实际打印；现在会显示 `Translation output root`。指引也说明翻译后先退出工作流子菜单，再退出外层菜单，避免等待 harness 收尾。
- `已验证` API/CLI/embedding 定向组合：`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_embedding_provider_unit tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：297 项运行、4 项跳过、0 失败。单独的 Windows Credential Manager 合成 round-trip 命令：`.venv\Scripts\python.exe -m unittest tests.test_api_pool.PoolTests.test_windows_credential_round_trip_with_synthetic_key tests.test_api_pool.PoolTests.test_persisted_profile_round_trip_with_windows_store -v`：2 项通过；使用随机 target、临时 profile 并在 `finally` 清理，没有枚举其他凭据。
- `未验证` 本轮没有重跑整仓单测；既有 1160 项/9 项跳过结果属于此前完整回归。真实 endpoint、Provider 兼容/身份/费用/政策、用户 profile、Ubuntu TTY 与 Linux Secret Service 仍属于 W5，需配置所有者批准及对应环境。

## 2026-11-24 Windows saved-profile 翻译 TTY 验收器修复

- 本节是验收器修复后的初始状态记录；“完整 TTY 尚未重跑”已由后续[完整复验](#2026-11-24-windows-saved-profile-api-翻译-tty-完整复验)取代。
- `已实现` `tests/run_windows_temporary_api_translation_tui_smoke.py --save-profile` 新增持久 profile 路径；profile 仅写入临时 `LOCALAPPDATA`，Key 使用 Windows Credential Manager 随机引用，翻译请求只到 harness 的 loopback endpoint。默认无参数模式仍验证不保存 profile 的会话配置路径。
- `未验证` 首次完整 saved-profile TTY 运行实际发出 4 个 Chat 阶段和 1 个 embedding 请求，并生成 `review_pending` 翻译草稿；随后 harness 在 profile 回读断言开始前因未导入 `validate_provider_base_url` 报 `NameError`，因此该次运行不计为 TTY smoke 通过。`finally` 清理正常返回，且临时工作区已确认不存在。
- `已修复` 导入 URL validator 并抽出 `_verify_saved_profile()`；新增 `tests.test_windows_api_translation_smoke` 定向测试验证 schema v6 职责/路由/grants、Chat 与 embedding Key 回读、profile 无明文 Key、清理只删除 profile 引用的凭据且保留无关凭据，并在 `TemporaryDirectory` 退出后确认临时状态移除。
- `已验证` `.venv\Scripts\python.exe -m py_compile tests\run_windows_temporary_api_translation_tui_smoke.py tests\test_windows_api_translation_smoke.py` 通过；`.venv\Scripts\python.exe -m unittest tests.test_windows_api_translation_smoke -v`：1 项通过；API/CLI/embedding 合并定向回归（增加此测试后）298 项运行、4 项跳过、0 失败。
- 修复后未重跑长时间交互的 `--save-profile` TTY；其端到端 post-run profile assertions 与 cleanup 尚需在新的 Windows TTY 会话复验。真实 Provider、用户 profile/Key、公网均未访问。

## 2026-11-24 Windows 已保存 API 新增及来源 TTY 验收

- `已实现` 已保存 API 池新增 endpoint 时，向导现在和首次配置一样显式询问该模型的来源类别、生产方、证据和核验日期；来源不从模型 ID 或 Base URL 推断。允许保存 `unknown`，但高暴露数据路由仍失败关闭，操作者可之后从 API 管理的来源入口登记。
- `已实现` 来源生产方与证据字段在向导收集及 profile 保存边界拒绝常见凭据样式（如 API key、Bearer、`sk-...`、项目 vault 引用）；错误不回显匹配内容。测试验证拒绝发生在 profile 写入和 `write_secret` 之前。该检查是凭据泄漏防线，不认证来源声明，也不替代完整秘密扫描。
- `已验证` Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --add-api` 在上述校验加入后再次通过：加载隔离的合成 profile，选“新增 API”，录入假 endpoint `new.test`、模型 ID 和 `unknown`，将其绑定到知识抽取，单独确认 `book_knowledge`/`source_text` grant，保存 synthetic Key，重新加载 profile 后核对协议、角色、最小授权、来源和凭据引用。测试没有选择目录/Chat 探测，不发生网络请求；profile 不含 Key 明文。
- `已验证` API/CLI/embedding 定向回归：`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_embedding_provider_unit tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：297 项运行、4 项跳过、0 失败。`tests.test_api_pool` 95 项通过。整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1160 项运行、9 项跳过、0 失败（120.961 秒）。
- `已验证` `.venv\Scripts\python.exe -m py_compile api_pool_store.py scripts\configure_api_pool.py tests\test_api_pool.py tests\run_windows_api_pool_tui_smoke.py`、向导 `--help`、`git diff --check` 通过；五份更新文档的 286 个本地链接目标存在。本 TTY 情景不调用 Provider，mock E2E 未重跑。
- `未验证` 真实 endpoint/模型来源及服务政策、费用和实际能力；没有读取本地用户 profile/Key 或枚举系统凭据。W5 真实 Provider、Ubuntu TTY 与 Linux Secret Service 仍待所有者批准和对应环境。

## 2026-11-24 Windows 临时 API 配置到翻译 TTY 闭环

- `已实现` 首次配置为每个正在使用的生成 API 收集模型来源类别；向导将 `unknown` 保持为默认值，并要求来源依据来自可信证据。来源类别、生产方、依据和核验日期均为配置者声明，系统不验证其真实性；模型 ID、Base URL 或端点响应不会自动证明模型来源。未知来源继续受高暴露内容路由门禁约束。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：94 项通过。相关向导源码和 Windows TTY harness 的 `py_compile` 通过。
- `已验证` 本轮 API/CLI/embedding 定向回归：`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_embedding_provider_unit tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`，296 项运行、4 项跳过、0 失败。整仓非 E2E：`.venv\Scripts\python.exe scripts\run_unit_tests.py`，1159 项运行、9 项跳过、0 失败（126.678 秒）。
- `已验证` 先前一次 `.venv\Scripts\python.exe tests\run_windows_temporary_api_translation_tui_smoke.py` 已通过：Windows 交互 TTY 从统一 `/api` 配置临时 Chat 与 embedding API、明确确认合成数据授权并选择不保存配置；随后进入翻译工作流，使用固定 synthetic source 和已批准的 synthetic 计划，实际发出 4 个 Chat 阶段请求及 1 个 embedding 请求。运行生成 `review_pending` 草稿并更新隔离 TM，未执行人工审核或发布。
- Loopback mock 仅绑定 `127.0.0.1`；harness 检查请求的模型、Authorization、阶段 prompt、源文本与 embedding，及待审运行状态、草稿/TM 和未发布状态。临时配置运行结束即丢弃，项目配置未写入 synthetic Key，也没有持久化 profile 或能力登记。
- `未验证` 本轮 TTY 重跑未完成：前两次交互输入不符合提示，第三次工具输出截断且未提供可继续的会话句柄；只结束了该测试所启动的 `run_translator.py` 子进程，让 harness 的清理路径退出。该次没有完成配置或业务请求，不计为通过；测试提示已明确要求 catalog 使用 source root 下的相对路径 `catalog.json`。这不撤销上述先前通过记录，但不是本轮新 TTY 验证。
- `已验证` 相关 Python `py_compile`、本轮文档更新后的 `git diff --check` 及五份相关文档的本地链接目标检查通过。
- 没有读取用户 profile/Key、枚举 Credential Manager、访问公网或真实 Provider。`未验证` 真实模型来源、服务兼容性/政策/费用、翻译语义质量、人工审核，以及 Ubuntu/Linux TTY 与 Secret Service；本闭环仅证明 Windows 本地 synthetic 路径可运行，不证明真实作品或 Provider 验收。

## 2026-11-24 Windows 统一 API 临时会话 TTY

- `已验证` 扩展 `tests/run_windows_api_pool_tui_smoke.py --unified-temporary-probe`，通过 Windows 真实 TTY 从 `run_translator.py --line-mode` 进入 `/api`，配置单个 loopback API，确认共享职责授权和隐藏 Key 输入，在 W4 菜单明确执行一次固定合成 Chat。
- Harness 确认本机 mock endpoint 只收到恰好一个 `POST /v1/chat/completions`，Authorization 和 model/prompt/max-token 均符合固定合成契约；保存 API profile 时明确选择“不保存”，再选择继续到工作流菜单并分别退出子会话与父入口。临时 profile 和 capability registry 均未写入。
- `已验证` `.venv\Scripts\python.exe -m py_compile tests\run_windows_api_pool_tui_smoke.py`、真实 TTY smoke、`git diff --check` 均通过。定向 API/CLI/embedding 测试 295 项运行、4 项跳过、0 失败；正式非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1158 项运行、9 项跳过、0 失败（122.493 秒）。
- 请求只发往 harness 内绑定 `127.0.0.1` 的 loopback server；对子进程移除 proxy 环境变量，未访问公网、真实 Provider、用户 profile 或已存 Credential Manager 凭据。synthetic Key 只在配置子进程内存与本地请求中使用，没有持久化。
- `未验证` 此路径不证明真实服务兼容性、模型身份/能力、费用或服务政策；真实 profile/endpoint 的 W5 和 Ubuntu/Linux Secret Service、TTY 仍需经所有者批准的环境验证。

## 2026-11-24 Windows CLI 翻译计划审批 TTY

- `已验证` 新增 `tests/run_windows_translation_plan_tui_smoke.py`，在临时目录构建一话 synthetic 来源、人读版和 AI 版；通过真实 Windows TTY 的统一 line-mode 菜单依次运行 `/translation-plan-save`、`/translation-review-template` 与 `/translation-plan-approve` 对应动作。
- 第一次 CLI 会话创建 `ready_for_review` 计划和 dual-edition pending 模板；第二次由 harness 将模板明确填为 synthetic pass fixture，再通过 CLI 展示映射并输入完整计划 SHA-256，创建并回读绑定计划、审核模板摘要的 schema v2 回执。
- Harness 检查计划不含 synthetic 章节正文、`network_requests=0`、`provider_calls=0`，审核模板来源/双版本 lineage 有效，回执摘要匹配且位于 `SourceArchive` 之外。模板的 pass 决定由测试夹具生成，不是人类语义审核或真实试点批准。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_translation_plan_tui_smoke.py`：Windows 交互 TTY 全流程通过；`.venv\Scripts\python.exe -m py_compile tests\run_windows_translation_plan_tui_smoke.py` 通过。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_kakuyomu_translation_plan tests.test_translation_plan_approval -q`：143 项运行、1 项跳过、0 失败。
- 两个统一入口会话均将 `LOCALAPPDATA` 指向同一临时目录；未读取用户 profile/Key、枚举 Credential Manager 或访问真实作品、网络、Provider。工作树生产代码未修改。
- `未验证` 真实作品映射、人读版人工审查、实际审批者身份、Provider 翻译和 Ubuntu TTY/D-Bus 未由此测试证明。

## 2026-11-24 Windows API 管理生命周期 TTY 补验

- `已验证` Windows 交互 TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --endpoint-edit` 通过：修改 `main` 的 Base URL，显式授权新 endpoint 接收数据并轮换 synthetic Key，保存后回到管理菜单；profile 和凭据均由隔离 harness 提供。
- `已验证` Windows 交互 TTY `--remove-api` 通过：移除 `main`，将六项职责重绑到唯一剩余的 `secondary`，显式确认新增数据授权并保存。Harness 校验旧 Key 清理、剩余 Key 保留和角色/grant 状态。
- `已验证` Windows 交互 TTY `--clear-all` 通过：在滚动菜单选择清空，输入完整 `CLEAR`，配置会话结束；harness 校验向导管理的临时 profile 不存在、内存 vault 为空、独立模型能力 registry 字节不变。
- 本轮三场景均使用 `TemporaryDirectory` profile 与进程内凭据桩；没有读取用户 profile、枚举 Windows Credential Manager、访问公网或真实 Provider。结合本文件下方已有 `--new-profile`、`--migrate-v5`、`--endpoint-edit`、`--remove-api`、`--clear-all`、`--loopback-probe` 与能力登记键盘/line-mode TTY 记录，Windows API 配置本地 W0–W4 交互验收面已覆盖。
- `未验证` W5 真实 profile/endpoint/Provider、Ubuntu TTY、Linux Secret Service 和 hosted CI 仍需对应授权与环境；合成 TTY 结果不证明真实服务兼容性、模型能力或费用。

## 2026-11-24 Windows API 模型 ID 校验一致性

- `已修复` 配置向导、API profile 存储、运行时路由、模型目录/合成 Chat 探测、能力登记和 embedding 配置现在统一执行 1–256 字符、无首尾空格、拒绝 ASCII 控制字符及 `DEL`（`0x7f`）的模型 ID 校验。非法值在读取 Key 或发出网络请求前失败关闭；直接环境路由也由 `resolve_pool_route()` 拒绝非法 model ID。
- `已验证` 新增向导、profile、embedding 和 loopback probe 回归覆盖控制字符；API/CLI/embedding 定向组合：`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_embedding_provider_unit tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：295 项运行、4 项跳过、0 失败。
- `已验证` 无 PTY 整仓非 E2E：`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1158 项运行、9 项跳过、0 失败（120.441 秒）。
- `已验证` 相关 Python 文件 `py_compile` 与 `git diff --check` 通过；未读取用户 profile/Key、未枚举 Credential Manager、未访问真实 endpoint/Provider。W5 真实服务、Ubuntu TTY、Linux Secret Service 与 hosted CI 仍未验证。
- `已验证` Windows TTY `--new-profile` smoke 实走新增双 API、初译键盘分配到 secondary、最小数据类别授权、隐藏 Key 输入、临时 profile/vault 保存和返回统一入口；`--loopback-probe` smoke 实走管理菜单、`GET /models`、方向键选择模型、保存、显式确认一次固定 synthetic Chat 并校验恰好一次 GET/POST。两个场景都使用临时目录和进程内凭据桩，loopback server 仅绑定 `127.0.0.1`，不读取真实 profile/Credential Manager 或访问外网。
- `已验证` Windows 原生凭据后端专项命令 `.venv\Scripts\python.exe -m unittest tests.test_api_pool.PoolTests.test_windows_credential_round_trip_with_synthetic_key tests.test_api_pool.PoolTests.test_persisted_profile_round_trip_with_windows_store -v`：2 项通过。覆盖随机 synthetic target 的 Credential Manager 写入/读取/删除，以及临时 profile 写入后经真实 Windows 凭据后端加载回 Key；profile 文件不含 Key 明文。
- 凭据测试只创建唯一随机 synthetic target，并在 `finally` 清理；第二项也在 `finally` 直接删除对应 target。没有枚举或读取已有 Credential Manager 条目，没有触碰用户 profile/Key。Windows API TTY harness 本身仍使用隔离 profile 和进程内凭据桩。

## 2026-11-24 P0 本地只读契约与 K5 合成闭环复验

- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_book_bundles.BookBundleTests.test_knowledge_extraction_plan_uses_verified_current_bundle tests.test_book_bundles.BookBundleTests.test_verified_bundle_knowledge_generation_review_and_publication tests.test_api_pool_diagnostics tests.test_model_capability_store tests.test_model_capability_ui tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_execution tests.test_knowledge_ai_review tests.test_knowledge_provenance_audit tests.test_translator_cli -q`：185 项运行、1 项跳过、0 失败。
- 该组覆盖不解密凭据的 API profile 诊断、非秘密 capability registry、当前双版本 bundle/tokenizer/model/budget 只读计划、K5 mock 候选/审核调用、未知结果恢复契约、synthetic human receipt 和 bundle-bound reviewed glossary/summary 发布校验，以及 CLI 参数/确认路由。集成 fixture 只用临时目录和合成文本；Provider client 为 mock。
- 该结果只关闭 P0 的本地机器可验证部分；不表示实际 profile/vault、模型来源、route/allowlist、tokenizer 与实际模型的匹配、服务商请求/计费或语义审核已核验。
- `未验证` 真实 P0 仍需配置所有者本机核对活动 profile/凭据存在性、request model 与来源证据、route/allowlist、tokenizer/context/output/message/call 限制和预算。未读取私有配置或受保护 JSON，未调用真实 Provider。后续顺序见[路线审计](../../audits/2026-11-23-workflow-roadmap-review.md#p0-只读准备与契约复核)和[当前交接](2026-11-22-unified-cli.md#2026-11-24-当前断点p0本地只读契约与-k5-合成闭环)。

## 2026-11-24 Windows API 角色候选约束

- `已修复` 初始向导、添加 API、职责重分配和移除 API 后的职责替换都会过滤无效候选：终审不能复用初译/校对模型的 endpoint-model identity；初译或校对替代项不能复用仍保留的终审模型；备用 API 不得已承担主职责。提交前原有领域校验仍保留。
- `已修复` 已保存 API 职责重分配使用正确的角色标题，不再因未定义的 `title` 名称在 line-mode/TUI 调用时抛出 `NameError`。移除流程遇到无候选或取消时保持原设置，不提交部分角色绑定。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：89 项通过。新增用例覆盖初始配置、添加 API、职责重分配，以及移除 API 时终审/主职责互相约束；原有 line-mode 和键盘 TUI 重分配测试通过。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_knowledge_ai_review -q`：288 项运行、4 项跳过、0 失败。整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1152 项运行、9 项跳过、0 失败（119.727 秒）。`py_compile`、向导 `--help` 与 `git diff --check` 通过。
- `未验证` 本次未读取用户 profile/Key、未枚举 Credential Manager、未访问真实 endpoint/Provider；W5 Ubuntu TTY、Linux Secret Service、dirty-worktree hosted CI 和真实 Provider 验收仍未完成。状态与下一步见[统一 CLI handoff](2026-11-22-unified-cli.md#2026-11-24-当前断点windows-api-角色候选约束)。

## 2026-11-24 Windows API W4 loopback probe TTY

- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe` 通过真实 Windows TTY 菜单交互实走已保存 API 的 `GET /models`、方向键选择新 model ID、确认 profile 更新、再确认一次固定 synthetic Chat 请求，最后返回并退出，不进入工作流菜单。
- Mock 服务仅绑定 `127.0.0.1`，由 harness 在本机临时端口启动；profile 位于 `TemporaryDirectory`，API Key 后端是进程内字典。显式查询发出恰好一个目录 GET 和一个 Chat POST；请求断言确认 Key 仅在 Authorization header、Chat 使用被选 model ID、固定 synthetic prompt 和 `max_tokens=4`。profile 回读确认 model ID 已更新且不含 Key，vault 仍保留 Key。没有访问公网、用户 profile、Credential Manager 或真实 Provider。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool -q`：105 项通过（13.260 秒）。`.venv\Scripts\python.exe -m py_compile tests\run_windows_api_pool_tui_smoke.py` 通过。
- `已验证` 本次增量后的整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1147 项运行、9 项跳过、0 失败（126.255 秒）；`git diff --check` 通过。本记录不推断跳过项原因。
- 这只证明本机模拟 endpoint 上的 W4 交互契约，不证明真实服务兼容、模型身份/能力、费用、内容政策或持续可用；失败回退和敏感响应不呈现仍由 `tests.test_api_pool_probe` 的定向契约测试覆盖。

## 2026-11-24 Windows metadata M0 verified-bundle TTY smoke

- `已验证` `tests/run_windows_metadata_tui_smoke.py` 在临时目录中用生产采集、edition 准备和 bundle export API 构造两话合成来源，启动真实 `run_translator.py` 键盘 TUI；从菜单筛选并选择 `metadata-prepare`，完成输入、风险确认和 create-only 计划创建。计划有 8 个 pending 字段，`episode_body_included=false`、`provider_calls_made=0`；harness 校验计划结构且确认合成章节正文未写入计划。
- Harness 将子进程 `LOCALAPPDATA` 指向同一个临时目录；来源、bundle、计划、profile 根均不触碰用户项目或 API profile。没有加载凭据、访问真实 endpoint/Provider、Notion 或 Pandoc。
- `已验证` `.venv\Scripts\python.exe -m py_compile tests\run_windows_metadata_tui_smoke.py`、合成项目 fixture 准备和真实 Windows 交互 TTY smoke 均通过。首次 fixture 尝试因使用非 Kakuyomu `work_id` 被生产 catalog validator 正确拒绝；fixture 改为现有测试所用的纯数字合成 ID 后通过，生产校验器未修改。
- `已验证` API/CLI/selector/凭据/探测/运行时定向回归：`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：271 项运行、4 项跳过、0 失败。Metadata/bundle/CLI 回归：`.venv\Scripts\python.exe -m unittest tests.test_metadata_translation tests.test_book_bundles tests.test_translator_cli -q`：157 项运行、1 项跳过、0 失败。向导 `--help`、本 smoke `py_compile` 和 `git diff --check` 通过。
- 范围限制：这只验证 synthetic verified bundle 上的离线 M0 CLI/TUI 创建路径；真实项目 bundle、metadata Provider 生成、导入、审核、发布、EPUB/Pandoc 与这些动作的 TTY 交互仍未验证。API 配置 W0–W4 的实现和边界见本文件顶部 API 记录及[统一 CLI 检查点](2026-11-22-unified-cli.md)。

## 2026-11-24 Windows metadata M1 loopback TTY

- `已实现` 扩展 `tests/run_windows_metadata_tui_smoke.py --m1-loopback`：用既有 `prepare_metadata_translation()` 在 synthetic verified bundle 上创建 source-bound M0 计划；用正式 profile v6 保存/能力 registry/tokenizer 解析接口准备临时 synthetic route；再启动真实统一 TUI 的 `metadata-generate`。只修改测试 harness，无生产 CLI/metadata 执行器变更。
- `已验证` 实际 Windows 键盘 TUI 完成 route 选择、路径与预算输入、零 Provider 调用本地预检、独立外发确认和生成；由 harness 绑定的本机 loopback `/v1/chat/completions` 收到 1 个请求、响应覆盖全部 8 个计划字段。candidate 使用现有 verifier 校验，`translation_provenance.provider_id=pool-main`、model 精确匹配、`status=review_pending`；源计划字节未变化。
- `已验证` Harness 检查请求路径、synthetic Authorization、model、field ID 完整且无重复，以及正文哨兵未包含在 request/candidate；临时 profile 未含 Key。profile 保存调用 `api_pool_store.save_profile()` 的正式 v6 结构校验，但 `write_secret` 被仅内存 sink 替代；父/子进程使用 synthetic session environment，不读取或枚举 Windows Credential Manager。API 来源分类 `overseas` 是仅为 route 筛选准备的 fixture 声明，不是真实来源证据。
- `已验证` TTY 命令 `.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py --m1-loopback` 与默认 M0 `.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py` 均退出码 0。M0 交互路径参数契约：catalog/checkpoint/bundle-set 是相对 SourceArchive 的路径；harness 现会明确打印该区别。`.venv\Scripts\python.exe -m py_compile tests\run_windows_metadata_tui_smoke.py`、`--help`、`git diff --check` 通过。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_model_capability_store -q`：136 项通过；`.venv\Scripts\python.exe -m unittest tests.test_metadata_translation tests.test_book_bundles tests.test_translator_cli -q`：157 项运行、1 项跳过、0 失败。整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1160 项运行、9 项跳过、0 失败（119.808 秒）。
- 范围：仅 synthetic metadata 和 loopback，没连接外网/真实 Provider，没有真实项目内容、用户 profile、Key、Credential Manager、Notion、Pandoc 或 EPUB consumer。M1 外部译文导入与 M2 待审模板创建随后由下方独立 TTY 验收；M2 最终人工审核回执、M3 publish 和 M4 EPUB TTY/人工验收仍未完成。模型真实身份/能力、费用和译文语义质量未验证。

## 2026-11-24 Windows metadata M1 import 与 M2 pending review-template TTY

- `已实现` 扩展 `tests/run_windows_metadata_tui_smoke.py --import-review-template`：从合成 verified bundle 创建 source-bound 计划与完整的 synthetic manual translation input，启动真实统一 TUI，依次调用既有 `metadata-import` 和 `metadata-review` 的 prepare 分支；无生产 CLI、导入器或审核器改动。
- `已验证` Windows 键盘 TTY 成功导入 8 个字段，候选 `review_pending` 且 provenance 为 `manual`；随后 create-only 创建 8-field source/candidate-bound template。生产 verifier 均通过，模板 `pending_review`、全部质量检查 `pending`，`reviewer_id` 和 `reviewed_at_utc` 为空。源计划和译文输入逐字节未变。
- `已验证` Harness 对合成章节正文哨兵、临时 LOCALAPPDATA 下的 API profile/capability registry 作隔离断言；导入工具报告 `provider_calls_made=0`。没有编辑模板、生成审核回执、批准或发布。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py --import-review-template` Windows 键盘 TTY 退出码 0；`.venv\Scripts\python.exe -m unittest tests.test_metadata_translation tests.test_book_bundles tests.test_translator_cli -q`：157 项运行、1 项跳过、0 失败。整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1160 项运行、9 项跳过、0 失败（118.869 秒）。Harness `py_compile`、`--help` 与 `git diff --check` 通过。
- 范围：这是 synthetic manual import 和 pending-template 交互/数据契约验证，不是真实译文或人类审核。M2 finalize/receipt、M3 publish 和 M4 EPUB TTY 仍未验收；未访问真实 Provider、用户配置、Credential Manager、Notion 或 Pandoc。

## 2026-11-24 Windows metadata pending review finalize 与 publish refusal TTY

- `已实现` 扩展同一隔离 harness 的 `--pending-finalize-refusal`：先经 TUI 导入 synthetic manual translation、创建 source-bound all-pending template，再从统一菜单真实尝试 M2 finalize 和 M3 publish；不改生产执行器。
- `已验证` Windows 键盘 TTY 中 finalize 和 publish 均返回 CLI failure 状态。Harness 将子进程 stderr 写入临时日志并断言两个拒绝标记都出现；检查没有 finalize receipt、Metadata artifact，模板字节未变化且所有检查保持 pending。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py --pending-finalize-refusal` 退出码 0。该结果证明 pending template 不能跳过人工审核进入 finalize/publish，并非成功审核或发布；未生成合成 pass、reviewer 或批准声明。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_metadata_translation tests.test_book_bundles tests.test_translator_cli -q`：157 项运行、1 项跳过、0 失败；Harness `py_compile`、`--help` 与 `git diff --check` 通过。
- 范围：成功 finalize/publish、真实人工决定、M4 EPUB consumer、真实 Provider 与真实作品仍未验收。合成项目只写在 TemporaryDirectory，子进程使用隔离 LOCALAPPDATA，不读取凭据或发网络请求。

## 2026-11-24 Windows metadata M4 missing-artifact refusal TTY

- `已实现` 扩展 `tests/run_windows_metadata_tui_smoke.py --unapproved-epub-refusal`：在同一合成项目中经统一 TUI 导入译文、创建待审模板，再实际执行 `metadata-epub-candidate`；没有生产执行器变更。
- `已验证` Windows 键盘 TTY 拒绝路径通过：没有 approved metadata artifact 时，CLI stderr 必须包含 `ERROR: EPUB candidate with metadata refused (FileNotFoundError).`。Harness 同时断言 artifact 和 EPUB 输出目录不存在、输入 catalog 字节不变、没有 metadata catalog overlay 临时目录。
- `已验证` 将 Python 可执行文件作为 Pandoc sentinel 输入；缺失 artifact 在生产代码中先于 source freshness/catalog overlay/Pandoc 加载，因此此路径在 Pandoc 启动前失败，未实际调用 Pandoc，也未产出 EPUB。
- `已验证` 本轮 `.venv\Scripts\python.exe -m unittest tests.test_metadata_translation tests.test_book_bundles tests.test_translator_cli -q`：157 项运行、1 项跳过、0 失败；metadata TTY harness 的 `py_compile`、`--help` 与 `git diff --check` 通过。此前成功 TTY 运行命令为 `.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py --unapproved-epub-refusal`。
- `未验证` 本轮对上述成功 TTY 场景的额外复跑因交互终端未自动输送按键而等待，后由 Ctrl+C 中止；该中断不改变此前已完成运行的证据，但不计为新的通过。成功审核/批准 artifact 后的 M4 EPUB 构建及 consumer、Pandoc 集成与真实项目数据仍待验证。该合成路径未访问真实 Provider、凭据、Notion 或网络。

## 2026-11-24 Windows API 能力登记行模式入口验收

- `已修复` `translator_cli.dispatch("api-capabilities", line_mode=True)` 现在把 `--line-mode` 加到固定 argv；API 向导接受 `--manage-capabilities --line-mode` 并在该子进程强制编号选择。此前统一入口的 line-mode 标记没有传给能力登记子进程，终端是 TTY 时子进程会自行回到键盘选择器。
- `已修复` `scripts/configure_api_pool.py --help` 现在明确显示 `--manage-capabilities [--line-mode]`，并说明该参数会强制编号交互，避免支持契约与帮助文本不一致。
- `已验证` Windows TTY 隔离 smoke 的 `--capabilities` 和 `--capabilities-line-mode` 两场景都从统一 CLI dispatch 启动子进程，分别走键盘 TUI selector 和强制编号模式，登记合成 model 能力。两者均断言 profile 原始字节不变、sibling registry 仅含预期 model/source/limits 字段且不含 credential reference 或 Key。使用临时 LOCALAPPDATA、profile 和内存凭据桩；没有读取凭据、网络或用户配置。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool.PoolTests.test_help_documents_line_mode_for_capability_management tests.test_model_capability_ui tests.test_translator_cli -q`：109 项运行、1 项跳过、0 失败。API/CLI/TUI 定向组合 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_knowledge_ai_review -q`：283 项运行、4 项跳过、0 失败（18.410 秒）。
- `已验证` 变更后整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1147 项运行、9 项跳过、0 失败（123.150 秒）；相关文件 `py_compile` 与 `git diff --check` 通过。mock E2E 7 项通过（508.836 秒），但运行时间早于 line-mode 入口修复；本次增量由 CLI/TUI 定向组合和本地 Windows TTY smoke 验证。
- `未验证` 没有访问真实 endpoint/Provider；模型来源、tokenizer/context 声明仍是配置者声明。其他真实 profile/Provider、Linux Secret Service、Ubuntu TTY 和 hosted CI 仍待授权/对应环境验收。

## 2026-11-24 Windows API 配置生命周期与端到端复验

- 基线：Windows 分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；工作区保留既有未提交修改。此轮只增加验证证据和状态/计划/交接 Markdown；未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已验证` Windows 交互 TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py` 五场景全部通过：`--new-profile`、`--migrate-v5`、`--endpoint-edit`、`--remove-api`、`--clear-all`。覆盖首次双 API 配置、角色 Down/Enter、v5→v6 原字节备份、新接收端 grant/Key 替换、API 移除和职责重绑、全池 `CLEAR` 清理及独立 capability registry 保持。各场景用 `TemporaryDirectory` profile 与进程内凭据桩，不触碰用户 profile、Credential Manager 或网络。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool.PoolTests.test_windows_credential_round_trip_with_synthetic_key tests.test_api_pool.PoolTests.test_persisted_profile_round_trip_with_windows_store -q`：2 项通过（0.283 秒）。只对随机 synthetic Credential Manager target 执行写入、读取和删除；未枚举现存凭据。
- `已验证` API/CLI/TUI 定向组合 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_knowledge_ai_review -q`：281 项运行、4 项跳过、0 失败（30.680 秒）。完整非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1145 项运行、9 项跳过、0 失败（270.146 秒）。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过、退出码 0（508.836 秒）。日志中预期的 safety-filter 与 paragraph-count 失败用于负向 fixture；它们未导致 runner 失败。未访问真实 Provider。
- `未验证` 未读取用户 profile/Key、未访问真实 endpoint/Provider；本轮没有重新实测模型能力或翻译质量。Ubuntu Python 3.14 TTY、Linux Secret Service 与 dirty-worktree hosted CI 仍待后续验收。

## 2026-11-24 Windows API 能力登记绑定知识审核

- 基线：Windows checkout 为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；工作区含既有未提交 API、CLI、知识流程和文档修改。本增量修改 `api_pool_diagnostics.py`、`translator_cli.py`、`scripts/review_knowledge_candidates.py` 及对应测试和状态/计划/交接 Markdown；所有既有修改均保留，未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已实现` `/knowledge-review-plan` 与 `/knowledge-review` 在存在向导 profile 时，从 `PROOFREAD_MODEL` 对应的实际 route 解析 provider/model/endpoint/protocol 精确匹配的能力登记，自动取得模型、tokenizer、context/output limits；调用数、消息开销与安全余量仍由操作者输入。没有向导 profile 时保留旧手动声明路径并标为未验证；profile 存在但登记缺失、错误或过期时失败关闭。
- `已实现` 只读预检与执行参数绑定登记摘要及 tokenizer SHA；外发确认后，执行脚本在读取 Key 前重新核对登记、tokenizer 与实际 Provider route。检查失败时不读取凭据、不发送请求。此登记是配置者声明，不代表 endpoint 或模型已被实测。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_diagnostics tests.test_translator_cli tests.test_knowledge_ai_review -q`：最新复跑 138 项运行、1 项 Windows 能力跳过、0 失败（6.685 秒）。覆盖知识抽取与校对职责分流、legacy 无 profile、profile 能力缺失时失败关闭、预检/执行能力指纹一致，以及 route 错配时不读取 Key。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1145 项运行、9 项跳过、0 失败（270.146 秒）。本轮后续未重跑 mock E2E；旧 E2E 结果不作为本增量证据。验证使用合成配置和凭据，不连接真实 Provider。
- `未验证` 未读取真实 profile/Key、未枚举 Credential Manager、未访问 endpoint/Provider；没有对知识审核交互执行新的手工 TTY smoke。真实 tokenizer 与模型能力、服务兼容性、endpoint 授权和翻译工作流仍待配置所有者验收。

## 2026-11-24 Windows API 配置断点复验

- 基线：Windows checkout 为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；工作区含已有 API、CLI、知识流程和文档未提交修改。本复验未改生产代码、未暂存/提交/回滚/清理，也未读取受保护 freshness JSON。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_translator_cli -q`：最新 254 项运行、3 项跳过、0 失败（26.698 秒）。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --clear-all`：Windows 交互 TTY 从合成双 API profile 进入管理菜单，滚动选中全池清理，输入精确 `CLEAR` 并结束配置会话。harness 确认临时 profile 不存在、内存凭据库为空、模型能力 registry 字节保持不变。
- `已验证` 对 API/CLI 和元数据 CLI 相关 Python 文件运行 `py_compile`；`.venv\Scripts\python.exe scripts\configure_api_pool.py --help` 返回当前 CLI 参数；`git diff --check` 通过。
- `已验证` 后续统一 CLI 整合后，同一 dirty checkout 的全量 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 最新为 1139 项运行、9 项跳过、0 失败（212.396 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 的本地 mock E2E 为 7 项通过（421.346 秒，退出码 0；执行早于最终 metadata selector 来源 gate）。这些结果不证明真实 Provider 能力。
- `未验证` 未读取真实 profile/Key、未枚举 Windows Credential Manager、未访问公网/真实 endpoint/Provider。隔离 smoke 使用临时 profile 和内存凭据桩；真实服务费用/留存、Ubuntu TTY、Linux Secret Service 与当前 dirty worktree hosted CI 仍待验收。
- 继续路线、依赖、验收标准和回退见[Windows 优先 API 配置实施路线](model-provider-configuration-plan.md#2026-11-24-windows-优先-api-配置实施路线与验收断点)；最新检查点见[统一 CLI handoff](2026-11-22-unified-cli.md)。

## 2026-11-24 元数据 M0–M4 统一 CLI 接入

- 基线：承接上述 Windows API 配置阶段；只扩展统一 CLI 对已有 metadata backend 的适配，不新增持久化 metadata role，不读取真实项目 metadata 或配置/凭据。
- `已实现` 接入 `metadata-prepare`、`metadata-generate`、`metadata-import`、`metadata-review`（template/finalize）、`metadata-publish` 和 `metadata-epub-candidate`。所有 Provider-free 步骤都显示影响并单独确认；Provider 生成先做只读预算预检。
- `已修复` 预算报告校验同时要求 `max_estimated_cost`、`max_provider_calls` 与用户本次输入一致，并拒绝布尔计数、无效/非有限/负估算；错配时不加载保存凭据、不启动生成。执行确认后再次核验活动 route/capability；传入执行器的期望 provider/endpoint/protocol/capability 标识用于凭据读取前校验。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_api_pool_diagnostics tests.test_metadata_translation -q`：161 项运行、1 项平台跳过、0 失败（15.340 秒）。覆盖 prepare/import/review template/finalize/publish/EPUB 参数适配、来源分类过滤、预算报告错配与 route 改变阻断。API/CLI 广义组最新为 254 项运行、3 项跳过、0 失败（26.698 秒）。源码/测试 `py_compile` 和 `git diff --check` 通过。
- `已验证` 整仓非 E2E 回归 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：最新 1139 项运行、9 项跳过、0 失败（212.396 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过（421.346 秒，执行早于最终 selector 来源 gate）。该 runner 不执行 metadata 真实 artifact 工作流。
- `未验证` 没有对真实 bundle、译文、审核 artifact 或 Pandoc 执行 metadata 集成流程，也没有调用 Provider/Notion。Notion/Web UI、真实 metadata 质量和试点交付仍待后续阶段。

## 2026-11-24 Windows API 池清空 TTY

- 基线：Windows 分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，工作区保留既有未提交修改。本增量修改 `scripts/configure_api_pool.py`、API 池测试、Windows TTY smoke harness 及相关状态/计划/交接 Markdown；未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已实现` 已保存 API 池管理菜单新增“清除整个 API 池及其引用凭据”。操作说明清除范围，要求输入完整 `CLEAR`；取消保留当前配置并返回管理菜单。清除成功后直接结束配置会话，不继续加载已清除的 Key。实现复用 `api_pool_store.clear_profile()`，保留其 profile 停用、凭据清理和 pending 状态恢复机制；独立非秘密模型能力登记保持不变。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --clear-all` 在 Windows TTY 中从临时双 API profile 进入管理菜单，滚动选择清空、输入 `CLEAR`；harness 确认 profile 已删除、内存 vault 已清空、模型能力登记字节不变且配置会话结束。未接触 Windows Credential Manager、真实 profile 或网络。
- `已验证` 当前最终源码 `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：83 项通过（5.239 秒）；完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1130 项运行、9 项平台能力跳过、0 失败（295.476 秒）。`scripts/configure_api_pool.py`、`tests/test_api_pool.py`、`tests/run_windows_api_pool_tui_smoke.py` 的 `py_compile` 通过。
- `已验证` `api_pool_store.clear_profile()` 的清理失败/恢复已有单测覆盖；向导清空入口在该类异常时沿用其错误和待处理记录诊断。若需重试 pending 清理，可退出后再次运行 `.venv\Scripts\python.exe scripts\configure_api_pool.py --clear-all`。
- `未验证` 本轮未运行 mock E2E；未读取私有 profile/Key、枚举 Credential Manager 或访问真实 endpoint/Provider。此前 mock E2E 证据不绑定本次菜单增量。

## 2026-11-24 Windows API 移除与职责重绑 TTY

- 基线：Windows 分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，工作区保留既有未提交修改。本增量扩展未跟踪的 `tests/run_windows_api_pool_tui_smoke.py`，并同步 API 状态、方案和交接文档；未修改生产代码、未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --remove-api` 在 Windows 交互 TTY 中从临时 v6 profile 进入管理菜单，移除 `main`，逐项把六项职责改绑到唯一剩余的 `secondary`，确认新增 grant，保存后返回菜单并退出。
- `已验证` smoke harness 重载 profile，确认池中只剩 `secondary`、六项职责及最小 grant 正确、fallback 为空、移除 API 的 Key 已从内存 vault 清理且剩余 Key 保留；两个 synthetic Key 均未写入 profile。未触碰 Windows Credential Manager、网络或 Provider。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe -q`：102 项通过（17.795 秒）；harness `py_compile` 通过。该定向回归没有重跑完整单测或 mock E2E；此前同生产源码工作树结果见下方历史记录。
- `未验证` 未读取真实 profile/Key，未枚举 Credential Manager，未访问真实 endpoint/Provider。此 TTY 证据只覆盖隔离配置的删除与重绑路径；Ubuntu TTY、Linux Secret Service 和真实 Provider 仍未验收。

## 2026-11-24 Windows API v5-to-v6 profile migration TTY

- 基线：Windows 分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，工作区保留此前未提交修改。本增量只扩展 `tests/run_windows_api_pool_tui_smoke.py` 并更新相关状态、计划和交接 Markdown；未改生产代码、未暂存或提交。受保护 freshness JSON 未读取或修改。
- `已验证` 使用 `TemporaryDirectory` 预置 synthetic schema v5 profile，凭据读写替换为进程内字典；Windows 真实交互 TTY 中接受已保存配置、进入管理菜单、明确确认 v6 协议迁移、保持当前 API 池并退出向导。界面显示版本化备份名，全程未连接服务。
- `已验证` harness 对迁移后状态作断言：活动 profile 为 v6 且显式记录 `openai-compatible-chat`；职责、fallback、grants、endpoint/model 和 `unknown` 来源保持预期；唯一 v5 备份逐字节等于迁移前 profile；活动 profile 与旧备份各自均可读取同一 synthetic Key，profile/备份不含明文 Key。仅使用内存 vault，没有访问 Windows Credential Manager。
- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --migrate-v5`：通过；`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe -q`：102 项通过（15.607 秒）；`.venv\Scripts\python.exe -m py_compile tests\run_windows_api_pool_tui_smoke.py` 与 `git diff --check` 通过。
- `未验证` 未读取、迁移或写入配置所有者的真实 profile/Key；未枚举 Credential Manager、访问真实 endpoint/Provider 或验证模型能力。此次证明的是合成 v5 migration 的本机交互与备份/凭据契约。

## 2026-11-24 Windows API 凭据读取时序与 endpoint 更新授权

- 基线：Windows checkout 为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，工作区含此前未提交修改。前一 API 授权实现增量修改 `scripts/configure_api_pool.py`、`tests/test_api_pool.py` 和相关 Markdown；本次续接只增加 Windows TTY smoke 场景并更新验证/交接文档，没有修改生产代码。所有既有修改均保留，未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已实现` 首次配置先完成所有生成职责的数据类别授权，再完成可选 embedding 配置，最后读取生成 API Key。拒绝类别授权时不会读取生成 Key。
- `已实现` 编辑已保存 API 时，Base URL 变化会按新接收端重新确认该 API 当前职责/备用路由所需的最小类别；用户可输入新 Key，或明确确认将旧 Key 用于新 Base URL。拒绝授权、拒绝两种 Key 方案或拒绝最终保存均不写 profile。Base URL 或模型 ID 变化时来源重置为 `unknown`。未改变 schema v6 或迁移规则。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：81 项通过；`.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_credential_store tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：236 项运行、4 项平台能力跳过、0 失败。覆盖授权早于 Key 读取、拒绝授权不读 Key、端点变更的授权/新 Key 与旧 Key 确认、拒绝不保存及凭据写入失败后 profile/vault 保持原状。
- `已验证` `.venv\Scripts\python.exe -m py_compile scripts/configure_api_pool.py tests/test_api_pool.py` 与 `git diff --check` 通过。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1128 项运行、9 项跳过、0 失败（236.497 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：仓库 mock E2E 7 项通过（552.916 秒，退出码 0）；content-filter 与段落错配堆栈是负向 fixture 的预期输出。
- `已验证` Windows 交互 TTY 执行 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --endpoint-edit`：在临时 profile 中选择编辑 API，改用 synthetic Base URL，保留 model ID，确认新接收端类别、输入隐藏的 synthetic 新 Key、保存、返回管理菜单并退出。重载 profile 确认新 URL、原 grants、来源 `unknown`、新 Key；内存 vault 只剩新 Key 的 digest 信封。Key 未回显，没有网络或 Credential Manager 访问。
- `已验证` Windows 交互 TTY 执行 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile`：从空临时目录新建 main 与 secondary；六项职责中将 `INITIAL_MODEL` 用 Down/Enter 选为 secondary，其余使用 main；分别确认最小数据类别授权，隐藏输入两把 synthetic Key，保持 W4 离线默认并保存。重载 profile 确认两组 Base URL/model ID、v6 Chat 协议、`unknown` 来源、角色、grants 和 Key；profile 不含明文 Key，内存 vault 只保存两条 digest 信封。未访问网络或 Credential Manager。
- `已验证` `.venv\Scripts\python.exe -m py_compile tests\run_windows_api_pool_tui_smoke.py` 通过；两个 TTY 场景分别验证首次保存与既有 endpoint 更新。此次仅增加手工 smoke harness 场景和文档，没有修改生产代码；前述 1128 项单测及 7 项 mock E2E 结果来自同一生产源码状态。
- `未验证` 未读取私有 profile/Key、未枚举 Credential Manager、未访问真实 endpoint 或 Provider。真实服务行为、费用/留存政策及 Linux/Ubuntu 平台验收仍未验证。

## 2026-11-24 Windows API 职责重分配入口

- `已实现` 已保存 API 池管理菜单新增“重新分配职责与回退”。用户可直接用共享选择器调整六项生成职责、可选终审和备用 API，无需新增或移除 API。
- `已实现` 保存前重新计算每个 Provider 的最小数据类别 grant；新增接收类别逐项显示并要求明确确认。终审与初译/校对模型冲突、备用 API 与主职责冲突时停止保存；取消选择、拒绝授权或拒绝最终确认均保留原设置。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：79 项通过。新增用例覆盖现有 API 直接重绑、取消不保存、授权/最终确认拒绝、终审/备用冲突、管理菜单入口，以及 line-mode 和键盘 TUI selector 从已保存 profile 进入、重分配、原子替换并回读的完整路径；profile 和凭据使用临时目录与内存凭据后端。`.venv\Scripts\python.exe -m py_compile scripts\configure_api_pool.py tests\test_api_pool.py` 通过。
- `已验证` 在 Windows 真实交互 TTY 会话中运行 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py`：用方向键和 Enter 从已保存池管理菜单进入职责重分配，将初译切到 secondary，确认新增 grant 与保存，返回管理菜单并退出；harness 重载临时 profile 后确认路由已持久化。Profile 使用 `TemporaryDirectory`，凭据后端为进程内内存桩，没有 Provider/网络调用。
- `已验证` API/CLI 组合 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_credential_store tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：234 项运行、4 项平台能力跳过、0 失败；完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1126 项运行、9 项跳过、0 失败（124.672 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：本机 mock E2E 7 项通过（216.292 秒，退出码 0）。
- 未读取私有 profile/Key，也未枚举已有 Credential Manager 条目。Windows API 池模块的两个既有平台测试仅对随机合成 target 写入、读取并清理合成凭据。真实 endpoint、Ubuntu PTY 与 Linux Secret Service 仍未验收。

## 2026-11-23 Windows API 配置完整本地回归复验

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree。当前回归覆盖已有本地修改；本次只补充验证记录，未改业务代码、暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_credential_store tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：199 项运行、4 项 Windows 平台能力跳过、0 失败（13.182 秒）。覆盖 API 向导与目录/连接探测、Credential Manager 合成凭据、CLI profile/session 适配、键盘 selector 和 PTY 合同。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1117 项运行、9 项平台能力跳过、0 失败（123.921 秒）。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过（212.593 秒，退出码 0）。日志中的内容过滤和段落错配来自负向 fixture。没有调用真实 Provider 或外网服务。
- `已验证` 同日 Windows PTY 手测走通默认键盘 TUI 的新 API 配置、双 API 列表 Down/Enter 选择、W4 默认不联网、拒绝保存、续入工作流菜单和会话退出。两个隔离 LOCALAPPDATA 下均无 `api-pool.json` 或 `model-capabilities.json`；没有访问 Credential Manager、读取用户 profile 或 Key。详情见[默认键盘 TUI 实跑](development.md#2026-11-23-windows-默认键盘-tui-api-向导实跑)。
- `未验证` 合成与 loopback 验证不证明真实 endpoint、模型身份/能力、费用或服务端记录政策。Ubuntu Python 3.14 TUI、Linux Secret Service、真实 profile 迁移及真实 Provider/作品验收仍待完成。

## 2026-11-23 Windows 默认键盘 TUI API 向导实跑

- 基线：Windows checkout 为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree。仅补充本地验证记录；没有修改源码、暂存、提交、回滚或清理已有修改。受保护 freshness JSON 未读取或修改。
- `已验证` 使用临时 `LOCALAPPDATA` 启动 `.venv\Scripts\python.exe run_translator.py` 默认键盘 TUI，从主菜单进入 API 向导，录入合成 API 名、loopback Base URL、模型 ID 和隐藏合成 Key；协议显示为当前唯一支持的 `openai-compatible-chat`。六个职责映射、可选终审和备用 API 均通过共享键盘列表完成；列表显示方向键、Home/End、筛选、Enter 与 Esc 操作提示。
- `已验证` 向导完成授权类别确认后关闭 embedding 配置，在 W4 选择默认的“继续保存或使用配置”而不联网；拒绝保存后确认只在隔离会话中有效，继续进入工作流菜单。随后用 Ctrl+C 退出该会话并返回统一入口，再退出进程。运行后隔离目录中不存在 `api-pool.json` 或 `model-capabilities.json`。
- `已验证` 第二次键盘 TUI PTY 配置两个合成 API 后，在“上下文标注”列表实际按 Down，观察焦点从第一项移动到第二项，再按 Enter 选择并进入下一职责。该运行同样拒绝保存并退出；未手动操作筛选、Home/End 或 Esc，这些交互由 `tests.test_interactive_selector` 等自动回归覆盖。
- PTY 运行未 instrument 网络流量；使用未监听的 loopback URL，并选择默认不联网项。没有读取真实 profile、访问 Credential Manager 或 Provider。本轮未重跑自动测试；当前测试计数见下方 API 回退记录。
- `未验证` 本次 smoke 不证明真实 endpoint、模型身份/能力、账单或服务端留存政策。Ubuntu Python 3.14 TUI、Linux Secret Service 与真实 Provider/作品验收仍未完成。

## 2026-11-23 Windows API 向导离线模型 ID 回退与长度校验

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree。本增量只修改 `scripts/configure_api_pool.py`、API 向导测试和当前状态/交接文档；保留其他既有修改，未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已实现` W4 模型目录在 endpoint HTTP 授权被拒、目录请求失败或目录没有可选择 ID 时，可选择离线手动输入请求模型 ID。取消或空输入保持当前配置；接受新 ID 后仍需单独确认。已保存 profile 继续走既有原子替换、digest 与凭据库维护路径；首次配置只更新本次内存设置，之后保存仍由用户单独选择。
- `已实现` 首次 API 配置、新增已保存 API、编辑已保存 API 与 W4 手动选择共用 1–256 字符、无首尾空格的 model ID 检查。交互校验在收集 Key 或保存前执行；旧 profile schema 与迁移规则未改变。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool -q`：91 项通过。覆盖目录失败后手动录入、HTTP 授权拒绝时不发请求并可手动继续、空目录取消不变、已保存 profile 手动回退更新及 Key/grants/职责保持，以及首次/已保存 API 对超长 model ID 在收集 Key/持久化前拒绝。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1117 项运行、9 项平台能力跳过、0 失败（120.024 秒）。loopback mock E2E 最近一次为 7 项通过（216.225 秒，退出码 0）；本轮仅增加测试与文档，未重跑 E2E，生产代码未改变。负向 fixture 的错误日志是预期输出。全程未调用真实 Provider、读取用户 profile/Key 或访问真实模型目录。
- `已验证` Windows line-mode PTY 从 `.venv\Scripts\python.exe run_translator.py --line-mode` 的统一菜单进入 `/api`，完成新 API、六项职责、合成授权和 W4 操作。只向隔离测试 endpoint `http://127.0.0.1:1/v1` 请求目录，得到预期 `network_error`；随后输入并确认 `manual-model`，继续使用但拒绝保存，抵达工作流菜单。以菜单编号退出外层 CLI。使用合成 Key；隔离 `%LOCALAPPDATA%` 下未生成 `api-pool.json` 或 `model-capabilities.json`，未访问 Credential Manager 或 Provider。`/quit` 退出 API 向导启动的内层工作流菜单并返回外层菜单，符合两层会话结构。
- `未验证` 本地合成验证不证明真实 endpoint 接受手动 ID、模型身份/能力、账单或服务端记录政策。该 PTY 只连接未监听的 loopback 地址，不验证真实目录响应；Ubuntu Python 3.14 TUI、真实 Linux Secret Service 和 hosted CI 仍待验收。

## 2026-11-23 Windows 首次 API 配置 W4 loopback 闭环补测

- 基线：Windows 当前 checkout 为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree；本增量只新增 loopback 集成测试并同步文档，未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已验证` 新增 `tests.test_api_pool_probe.ApiPoolProbeTests.test_new_api_probe_menu_queries_and_tests_before_profile_save`，经首次配置菜单实际调用 loopback `GET /models` 与一次 synthetic `POST /chat/completions`。模型选择仅更新内存中的本次配置，来源保持 `unknown`；Chat 请求使用选定 model ID 和固定合成文本；Key 与响应正文不进入 UI 输出。测试未创建 profile/vault，也未调用真实 Provider。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_credential_store tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：219 项运行、4 项 Windows 平台能力跳过、0 失败。新增用例单项也通过。
- `已验证` 完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1111 项运行、9 项平台能力跳过、0 失败（120.292 秒）。修改测试 `py_compile`、入口 `run_translator.py --help`、`.venv\Scripts\python.exe -m pip check` 和 `git diff --check` 通过。
- `未重跑` `.venv\Scripts\python.exe tests\run_tests.py`：本增量仅修改测试和文档，无生产代码变化；既有最近 loopback mock E2E 为 7 项通过，不作为本轮新运行结果。首次配置/已保存配置 W4 都由 API pool loopback 集成测试覆盖。
- `未验证` 未读取用户 profile、Key 或 Credential Manager，未访问真实 endpoint/模型目录，也未核实真实账户、服务政策、费用或模型能力。Windows 用户 profile 是否需要迁移仍须由配置所有者在本机确认；Linux D-Bus/Ubuntu TUI 与 hosted CI 尚未验收。

## 2026-11-23 Windows 保存 API profile 到 Provider 子进程集成

- 基线：Windows 当前 checkout 分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree；本增量只修改集成测试和当前状态文档，保留既有工作区修改，未暂存或提交；受保护 freshness JSON 未读取或修改。
- `已验证` 新增 `tests.test_translator_cli.TranslatorCliTests.test_saved_profile_flows_through_cli_wrapper_into_provider_child`：在隔离临时目录创建 v6 profile，以合成 vault 模拟 profile loader 的凭据读取，并实际通过 `translator_cli._process_runner_with_saved_profile` 构造 Provider 子进程环境。断言 profile 配置覆盖子进程中的旧 route/provider policy、Key 只进入活动槽位、父环境保持不变、profile 与 CLI 输出不含明文 Key。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_runtime tests.test_api_pool tests.test_credential_store tests.test_translator_cli -q`：174 项运行、3 项平台能力跳过、0 失败。完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1110 项运行、9 项平台能力跳过、0 失败（116.434 秒）。
- `未重跑` `.venv\Scripts\python.exe tests\run_tests.py`：本增量仅添加 CLI/profile loader 合同的合成单测，没有改生产代码；沿用紧邻前一生产代码版本的 loopback mock E2E 7 项通过（212.884 秒），不将其表述为本次新运行结果。
- `未验证` 本测试不读取用户 profile/Key，不访问真实 Provider；也不证明真实账户、端点、来源声明、allowlist、费用或翻译质量。Windows Credential Manager 独立合成往返和 W4 endpoint loopback 证据见本文件下方 API W4 记录。

## 2026-11-23 Windows API W4 模型目录与合成连接测试

- 基线：Windows Python 3.14.7；分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree。保留既有修改，未暂存、提交、回滚或清理；受保护 freshness JSON 未读取或修改。
- `已实现` 新增 `api_pool_probe.py`：模型目录使用 standard `GET /models`，解析 1 MiB 以内 JSON，最多展示 200 个精确、去重 model ID 并标注 UTC 获取时间。单次连接检查使用 `POST /chat/completions`，固定合成文本、`max_tokens=4`、`temperature=0`，10 秒超时；API Key 含 ASCII C0/DEL 控制字符时在请求前拒绝；禁用重定向，不自动重试/回退，不打印或持久化响应正文。
- `已实现` 新 API 交互配置结束后提供独立的目录查询、合成请求和继续选项，默认选择不联网；已保存 profile 的 API 管理菜单也可显式启动相同动作。外发前显示 scheme/host/port（隐藏路径）、model、合成文本与费用/日志提醒并要求确认；公网 HTTP 再逐 endpoint 确认。目录项只有在单独确认后才更新 model ID，原模型来源重置为 `unknown`，既有职责/grants 不变，并通过 profile 替换和凭据 digest/vault 维护路径保存。取消、网络错误不改 profile。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_probe tests.test_api_pool tests.test_credential_store tests.test_api_pool_runtime tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：195 项运行、4 项平台能力跳过、0 失败。Loopback fixture 覆盖模型目录和 Chat 请求契约、HTTP 状态分类、重定向拒绝、响应大小上限、Key 不回显/不注入 header、HTTP 二次确认、profile 替换后 Key/grants/职责保留及取消不联网；保存 API 管理菜单的目录选择和连接检查均有 loopback 集成覆盖，检查模型替换后职责/grants/Key 可读、来源重置、profile 无明文 Key，以及连接检查单次发送、profile 字节不变和响应正文不显示。
- `已验证` W4 源码增量时 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1109 项运行、9 项平台能力跳过、0 失败（116.992 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过（212.884 秒，退出码 0）；content-filter 和段落错配 traceback 来自预期负向 fixture。E2E 使用仓库 mock server，不访问真实 Provider。本轮后续测试增量的最新全量单测为 1110 项（见本文件顶部）。
- `已验证` Windows line-mode PTY 使用隔离 `LOCALAPPDATA` 完成统一菜单 `/api` 到新建 API 向导，分配六项职责，确认合成授权，在 W4 页选择“继续”而非联网动作，拒绝 profile 保存后返回工作流菜单并退出码 0。所填 `http://127.0.0.1:1/v1` 没有监听；未发起目录/Chat 请求。隔离路径不存在，故未创建 profile/能力登记；未访问真实 Credential Manager。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool.PoolTests.test_persisted_profile_round_trip_with_windows_store -v`：1 项通过。测试用临时 profile 和随机 Credential Manager 目标验证合成 Key 的保存/读取，profile 不含 Key 明文，并在 `finally` 中删除该目标；未读取其他用户凭据。`tests.test_api_pool_probe` 当前 16 项通过。
- `未验证` 未查询真实 Provider/模型目录；兼容性、model ID 有效性、模型身份/能力、费用和服务端政策仍未知。目录/探测结果仅本次显示，不持久化缓存或历史。Ubuntu PTY、真实 Linux Secret Service、dirty worktree hosted CI 及更广泛真实翻译验收仍未完成。

## 2026-11-23 Windows API 向导会话与凭据时序

- 基线：Windows Python 3.14.7；分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree。保留既有修改，未暂存、提交或回滚；受保护 freshness JSON 未读取或修改。
- `已实现` `/api` 仍调用既有 `scripts/configure_api_pool.py`，并透传 `--line-mode`。临时未保存 profile 只有用户选择继续到工作流菜单后才在隔离向导进程激活；固定 argv 业务子进程继承当前设置，但不继承 `TRANSLATORAI_TEMP_API_SESSION` 内部标记。
- `已修复` 对已保存 profile，直接进入工作流菜单不调用 `get_profile_version()`、HTTP consent 解析或 `load_profile()`，因此在菜单前不读取 profile 内容或 Credential Manager Key。用户选择管理配置时仍走原有加载/显式迁移流程；Provider 运行仍在只读预检、数据摘要和用户最终确认后调用 runtime loader。
- `已修复` 真实 Windows PTY 暴露 `--line-mode` 在 TTY 仍启动共享键盘选择器的问题。新增 `interactive_selector.force_line_mode()` 上下文，由统一会话和 `configure_api_pool.py --interactive --line-mode` 覆盖所有共享 selector；默认 TUI 行为不变。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool.PoolTests.test_interactive_saved_profile_defers_key_activation tests.test_api_pool.PoolTests.test_interactive_saved_new_profile_defers_activation tests.test_api_pool.PoolTests.test_temporary_api_session_passes_activated_config_to_provider_child tests.test_api_pool.PoolTests.test_interactive_wizard_continues_in_temporary_profile_session tests.test_translator_cli.TranslatorCliTests.test_translation_execution_loads_profile_only_after_provider_confirmation -v`：5 项通过。合成临时 API route、授权和 Key 通过 `activate()` 进入 Provider 子进程环境；新保存及已有 profile 续会话均未在菜单前加载凭据。
- `已验证` 新增行模式回归后，`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_credential_store tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：164 项运行、2 项平台能力跳过、0 失败；完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1093 项运行、9 项 Windows 平台能力跳过、0 失败（109.552 秒）。相关 `py_compile` 和 `git diff --check` 通过。loopback mock E2E 最近一次为本节之前的 7 项通过；本次未重跑。
- `已验证` Windows TTY/PTY 运行 `.venv\Scripts\python.exe run_translator.py --line-mode`，从编号菜单进入 `/api`，用隔离临时 `LOCALAPPDATA` 输入 synthetic API、通过编号分配六项职责、授权合成类别、拒绝保存并继续到工作流菜单，最后 `/quit` 退出码 0。确认 menu 与 role selectors 均为编号模式；临时根目录及 `api-pool.json`、`model-capabilities.json` 均未创建。未运行 Provider 操作。
- `未验证` 未读取真实 profile/Key/Credential Manager 或真实 Provider。先前的预填 stdin EOF 探测仍不作为 TTY 证据，已由本次 PTY 覆盖临时会话路径。Ubuntu Python 3.14/D-Bus、dirty worktree hosted CI 和真实 endpoint/模型质量仍未验收。

## 2026-11-23 Windows API D4 预算预检绑定

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加当前 dirty worktree；本次只操作本任务相关文件，未暂存、提交或回滚。受保护 freshness JSON 未读取或修改。
- `已实现` `api_pool_diagnostics.load_api_profile_knowledge_capability()` 以不调用 `load_profile()` 的结构化 JSON 白名单方式验证 profile；根据 `KNOWLEDGE_MODEL` 或旧 profile 的 `PROOFREAD_MODEL` 绑定 provider/model/endpoint fingerprint/protocol，并要求 registry 精确匹配、tokenizer hash 匹配、context/output 完整。返回值不包含完整 endpoint、来源引用或 credential reference。
- `已实现` `/knowledge-plan` 和 `/knowledge-generate` 在 profile 可用时从 registry 自动取得 model、tokenizer、context/output，隐藏 tokenizer 绝对路径；调用数、最大字符数、安全余量与消息开销仍由操作者输入。缺 profile 时保留原有手工/环境变量兼容模式并声明未验证；有 profile 但登记或能力不完整时 fail closed。
- `已实现` knowledge plan report 绑定 capability digest；生成前再次复读 profile/registry，变化时在加载 Credential Manager 前停止。执行子进程在读取凭据前校验 route 与能力登记；每个 bounded 请求在 ledger 写入 `sent_unknown` intent 前重读并核对 profile/registry 的绑定字段和 digest。请求边界失败不会留下可能误导恢复逻辑的 intent。Tokenizer 文件在子进程启动时及实际加载时校验；后续请求只重读非秘密 route/registry，不重复解析整个 tokenizer。未登记的旧直接脚本调用维持原来手工预检语义，不宣称获得 D1 保护。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_diagnostics tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_unit tests.test_translator_cli -q`：170 项运行、1 项平台能力跳过、0 失败。覆盖 exact route/capability、旧职责回退、缺失/错配/tokenizer/limits fail-closed、secret/network spy、plan 自读 registry、凭据读取前拒绝、请求 intent 前拒绝且不发请求/不落 intent。相关 Python `py_compile` 与 `git diff --check` 通过。
- `已验证` 本轮完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1085 项运行、9 项 Windows 平台能力跳过、0 失败（108.891 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过（212.800 秒，退出码 0）。E2E 中负向 content-filter 和段落错配 traceback 是预期 fixture 输出，不代表真实 Provider 调用。
- `未验证` 未运行真实 profile/Key/Provider；不证明能力声明与上游服务相符、实际费用或业务结果正确。D5 在线目录/合成连通验证仍须独立显式选择；Linux/Ubuntu 交互和密钥服务环境未验收。

## 2026-11-23 Windows API 能力登记 D1

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree；源码及验证属于当前未提交工作树。保留既有修改，没有暂存、提交、回滚或清理。受保护 freshness JSON 仅从 Git 状态确认存在，未读取或改动。
- `已实现` 新增 `model_capability_store.py`，以 profile 同目录 `model-capabilities.json` 持久化非秘密能力声明。匹配键是 `pool provider ID + request model ID + endpoint SHA-256 + protocol`；支持本地 tokenizer JSON 路径/hash、context/output limits 和配置者提供的来源类型/标题/公开引用/日期。JSON 有重复键、schema、记录数和 1 MiB 上限校验，原子写入；能力未知时保留 `None`/unknown。
- `已实现` 统一 CLI/TUI 新增 `/api-capabilities`。脚本 `--manage-capabilities` 安全模式复用本地诊断的 profile 读取和现有 schema validator，仅将 route 字段白名单交给 UI；不调用 `load_profile()`、Credential Manager、网络或 API profile 保存，不改变 grants/职责。Windows Tokenizer 要求本地盘、无 symlink/junction 的普通文件且不超过 64 MiB。来源引用拒绝本地绝对路径、URL 凭据和明显 credential/token 参数。登记/删除都需确认；取消/EOF 不落盘。
- `已验证` D1 与 CLI 定向 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_runtime tests.test_credential_store tests.test_interactive_selector tests.test_cli_pty tests.test_model_capability_store tests.test_model_capability_ui tests.test_api_pool_diagnostics tests.test_translator_cli -q`：202 项运行、4 项平台能力跳过、0 失败。覆盖 endpoint/model 精确匹配、文件变化后 tokenizer hash mismatch、安全 profile route 白名单、secret-store spy、敏感引用拒绝、tokenizer 本机路径脱敏、独立子进程写 sibling registry 且 profile 字节不变、CLI 固定 `--manage-capabilities` argv、诊断未知/不匹配状态。完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1070 项运行、9 项平台能力跳过、0 失败（119.399 秒）；本次相关文件 `compileall`、`.venv\Scripts\python.exe -m pip check` 和 `git diff --check` 通过。本轮检查的 334 个 Markdown 本地链接目标均存在。
- `未验证` 截至本 D1 历史记录形成时，尚未读取本机私有 profile、Credential Manager 或 Key，也未访问真实 Provider/目录；当时 D4 `/knowledge-plan` 尚未接入能力 registry。后续 D4 状态见本文件顶部“2026-11-23 Windows API D4 预算预检绑定”。来源、limits 和 tokenizer 与上游模型的真实关联仍未认证；Linux tokenizer 挂载点检测和真实 Linux/Ubuntu 交互路径未验收。
- 手动入口：`.venv\Scripts\python.exe run_translator.py` 菜单“管理模型能力登记”或输入 `/api-capabilities`；脚本可直接以 `.venv\Scripts\python.exe scripts\configure_api_pool.py --manage-capabilities` 运行。无 Web 服务。

## 2026-11-23 Windows API profile 本机只读诊断

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree。保留既有修改；未暂存、提交或回滚。受保护 freshness JSON 只从状态确认存在，未读取或修改。
- `已实现` 新增 `api_pool_diagnostics.py` 与 CLI/TUI 命令 `/api-diagnose`。仅读当前 API profile，最大 1 MiB，UTF-8/重复 JSON 键检查，并复用现有 profile 结构校验；不调用 `load_profile()`、不访问 `read_secret()`/Credential Manager、不发网络请求、不写文件。
- `已实现` 输出 profile/schema 状态、职责到 slot/request model、脱敏 endpoint scheme+host、数据类别 grant、来源类别/日期、旧 schema/缺职责提示及固定诊断码。来源证据文本、credential reference、完整 URL path/query、Key 和异常原文不输出。tokenizer/context/output/call/费用能力明确显示未知；HTTP endpoint 不代表已授权，每次实际运行仍需独立确认。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_diagnostics -v`：13 项通过；包含隔离临时 LOCALAPPDATA/XDG profile 的真实 `run_translator.py --line-mode` `/api-diagnose` 调用。覆盖 schema v6/v2、缺当前职责、grant mismatch、重复键、坏 JSON、超大文件、未知版本、来源/credential 哨兵脱敏、HTTP、unsupported protocol 及损坏 endpoint；断言无网络、无写入、无 secret reads。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_diagnostics tests.test_api_pool tests.test_credential_store tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_api_pool_runtime -q`：178 项运行、4 项 Windows 平台能力跳过、0 失败。完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1046 项运行、9 项跳过、0 失败（116.909 秒）。`.venv\Scripts\python.exe -m pip check` 输出 `No broken requirements found`。
- `未验证` 本轮没有执行真实 profile 诊断、读取/迁移用户 profile 或 Credential Manager，没有连接真实 Provider；也没有重跑 loopback E2E。诊断不验证 credential reference 与系统凭据库是否匹配，不证明 Key/endpoint/model 可用。W4 动态目录/合成连通验证仍是独立可选工作；Ubuntu TUI、真实 Linux Secret Service 和 hosted CI 仍未验收。
- 本地手动入口：`.venv\Scripts\python.exe run_translator.py` 后选“诊断本地 API 配置”或输入 `/api-diagnose`；非交互终端使用 `.venv\Scripts\python.exe run_translator.py --line-mode`。诊断只在操作者运行时读取其默认 profile 的非秘密结构摘要，不需要启动 Web 服务。

## 2026-11-23 Windows API 配置优先复验（当前工作树）

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。API 向导相关源码与测试在未提交工作树中；以下结果针对当前工作树，不代表该 HEAD 提交本身。未暂存、提交或回滚；受保护 freshness JSON 未读取或修改。
- `已验证` 现有实现符合 W0–W3 核心契约：API 名称/slot、Base URL、模型 ID 由用户提供；当前唯一已实现的生成协议由系统固定为 `openai-compatible-chat`；Key 使用隐藏输入和系统凭据库；职责、终审与备用 API 复用方向键 selector，并提供行模式编号选择。保存仍需显式授权摘要确认，不自动联网。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_credential_store tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_api_pool_runtime -q`：164 项运行、4 项平台能力跳过、0 失败。覆盖 API profile、凭据、选择器、向导取消/EOF、CLI 子进程配置接线和平台边界。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1032 项运行、9 项 Windows 平台能力跳过、0 失败（118.012 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过（224.762 秒，退出码 0）；负向 fixture 的 content-filter/段落错配 traceback 是预期输出，不是线上 Provider 结果。
- `已验证` 相关 Python 文件 `compileall`、`.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）和 `git diff --check` 均通过。
- `未验证` 本次没有读取/迁移本机 profile 或真实 Key，没有连接真实 endpoint；Ubuntu PTY、真实 Linux D-Bus Secret Service 和真实 Provider 能力仍未验收。模型目录/连通探测仍是单独的可选 W4，不属于当前基础配置路径。阶段状态见[模型与 API 配置方案](model-provider-configuration-plan.md#2026-11-23-api-向导实施状态)。

## 2026-11-23 Windows 保存 API profile Provider 运行时接线

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；工作区保留此前修改，并在其上增量修改。未暂存、提交或回滚；受保护 freshness JSON 未读取或修改。
- `已实现` 新增 `api_pool_runtime.py`，复用 `api_pool_store.load_profile` 与既有来源/类别策略，将保存的 profile 转成子进程环境；profile 不保存明文 Key，Key 通过系统凭据库按引用读取。清除旧角色、pool、fallback、授权策略、embedding 和旧 pool key 环境，只传递当前职责与 fallback 引用的池槽位/Key；闲置 API 不进入子进程环境，以控制 Windows 环境块大小。父 CLI 环境不变。
- `已实现` CLI 将运行时 profile 绑定到五个实际 Provider 动作：`translation-run`、`translation-ai-review`、`knowledge-generate`、`knowledge-review`、`tm-embedding-candidate`。每个动作仍先完成自己的只读预检及外发确认，之后才加载 profile；预检不获得 Key。无 profile 时保留继承环境配置。公网 HTTP endpoint 每次执行分别确认；拒绝、EOF、Ctrl+C、profile/凭据错误均在启动 Provider 子进程前失败关闭，诊断不输出异常内容或凭据值。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_runtime tests.test_api_pool tests.test_translator_cli -q`：148 项运行、1 项平台能力跳过、0 失败。运行时合成测试覆盖环境路由重建且不改父环境、只包含已分配职责/fallback 槽位和 Key、profile 中无 Key、无 profile 不读 vault、拒绝 HTTP consent 不读 vault；CLI 合成测试确认 profile 只在最终 Provider 确认后加载、拒绝/凭据异常不运行子进程，且错误文本不泄漏测试凭据。
- `已验证` 完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1032 项运行、9 项 Windows 平台能力跳过、0 失败（114.515 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过（224.857 秒，退出码 0）；其中 content-filter/段落错配 traceback 来自预期负向 fixture。全仓 `compileall`、`pip check` 与 `git diff --check` 通过；活动 Markdown 本地链接目标检查通过。
- `未验证` 没有读取本机 profile/Credential Manager、调用真实 Provider 或试点作品；Ubuntu/Linux Secret Service 与 hosted CI 仍未验收。
- 人工使用入口为 `.venv\Scripts\python.exe run_translator.py`，显式行模式为 `--line-mode`；不需要 Web 服务。

## 2026-11-23 Windows API 向导取消状态与完整回归

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`。工作区含本任务和既有未提交变更；未暂存、提交或回滚。受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取、修改或清理。
- `已修复` `scripts/configure_api_pool.py` 将向导中的 Ctrl+C 作为取消返回码 `130`，将输入流 EOF 保持为未完成错误码 `1`。统一 CLI 将 `130` 显示为“已取消 API 配置，返回主菜单”，对父进程捕获的 Ctrl+C 也显示取消状态，不再将取消混为一般子进程失败。
- `已验证` 新增 4 项针对测试均通过：向导 Ctrl+C/EOF 状态、统一入口对子进程返回 `130` 与捕获 `KeyboardInterrupt` 的恢复行为。相关 API/凭据/CLI/selector/PTY 回归为 157 项运行、4 项平台能力跳过、0 失败。
- `已验证` Windows TTY 实际从统一菜单启动 `/api` 子进程，使用隔离临时 `LOCALAPPDATA`，在 API 标识输入处按 Ctrl+C；向导显示取消，父级菜单恢复，未创建配置或触碰本机 profile/凭据。直接 TUI 启动后按 End/Enter 可退出并恢复终端。PTY 工具在注入 Ctrl+C 后报告外层会话退出码 1；该值不能单独证明应用退出码，应用层取消后的 session 行为由单测确认返回 0。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1025 项运行、9 项平台能力跳过、0 失败（145.997 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过、退出码 0（229.018 秒）；content-filter/段落错配 traceback 来自预期负向 fixture。
- `已验证` 修改 Python 文件的 `compileall`、`.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）及 `git diff --check` 通过。没有读取/迁移私有 profile 或真实 Key，没有真实 Provider 调用；未暂存或提交。
- `未验证` 本轮 Windows 工作未覆盖 Ubuntu Python 3.14 TUI、Linux PTY CI、真实 Linux D-Bus Secret Service、当前 dirty worktree hosted CI、真实端点或翻译质量。当前交接见[统一 CLI 检查点](2026-11-22-unified-cli.md#2026-11-23-windows-api-向导取消状态与完整回归)。

## 2026-11-23 API 来源证据管理与完整回归

- `已实现` 已保存 API 池管理菜单新增独立的“登记或清除模型来源证据”动作。操作按所选 API 的精确 model ID 收集操作者声明的来源类别、生产方、证据和核验日期，也可清回 `unknown`；保存复用现有 profile 替换与摘要逻辑，不按 endpoint 或模型别名推断、不联网，并保留职责绑定、类别 grants 和凭据引用。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool.PoolTests.test_saved_api_manager_can_register_and_clear_model_origin_evidence tests.test_api_pool.PoolTests.test_saved_api_manager_adds_edits_rotates_and_removes_with_role_rebinding -v`：2 项通过。随后相关 CLI/API/凭据/selector/PTY 模块回归 153 项运行、4 项平台能力跳过、0 失败；来源登记测试使用合成 profile、Key 与 vault，断言 Key 不写入 profile。
- `已验证` 续接复核当前 checkout 的 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_credential_store tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：153 项运行、4 项平台能力跳过、0 失败；`.venv\Scripts\python.exe -m unittest tests.test_api_pool.PoolTests.test_persisted_profile_round_trip_with_windows_store -v`：Windows Credential Manager 合成 Key 往返 1 项通过并由测试清理。
- `已验证` `@('/help', '/quit') | .\.venv\Scripts\python.exe run_translator.py --line-mode` 正常列出命令并退出；`.venv\Scripts\python.exe scripts\configure_api_pool.py --help` 正常显示入口参数。没有运行配置或触发 Provider 调用。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1021 项运行、9 项平台能力跳过、0 失败（117.294 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过、退出码 0（220.903 秒）；负向 fixture 的 content-filter/段落错配日志是预期输出，不代表真实 Provider 验收。
- `已验证` 变更 Python 文件 `compileall`、`.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）及 `git diff --check` 通过。没有读取/修改私有 profile、真实 Key、书籍正文或受保护 freshness JSON，也没有连接真实 Provider。现有来源证据是操作者声明；系统没有独立认证其真实性。
- `未验证` 为尝试本机 Linux PTY 验收，启动前确认 Docker Desktop 已安装但未运行；隐藏启动后 `docker desktop status` 持续为 `starting`，Engine 报 `Docker Desktop is unable to start`。已停止本次启动的进程树；复核时 Docker Desktop 及其服务已停止，唯一 WSL `docker-desktop` 仍为 `Stopped`。未拉取镜像、安装发行版或改动 WSL。
- `未验证` Linux PTY smoke 在当前 Windows 环境按平台能力跳过；Ubuntu Python 3.14、真实 D-Bus Secret Service 与当前 dirty worktree hosted CI 仍待验收。续接命令、文件边界和下一步见[当前检查点](2026-11-22-unified-cli.md#2026-11-23-api-来源证据与完整回归续接)。

## 2026-11-23 API 向导最小输入契约复核

- 本节是首次生成 API 的最小输入契约与独立来源字段默认值快照；管理已保存 API 来源证据及本工作树最新回归见上方[API 来源证据管理与完整回归](#2026-11-23-api-来源证据管理与完整回归)。
- `已验证` 首次配置生成 API 时，用户输入 API 标识、Base URL、请求模型 ID 和隐藏 API Key；当前唯一已实现协议 `openai-compatible-chat` 由系统自动写入，来源元数据默认为 `unknown`，不要求用户根据别名或 endpoint 猜测来源。职责绑定、最小数据类别授权和公网 HTTP 风险确认仍是独立显式决策。
- `已验证` `tests.test_api_pool`：61 项通过。`test_api_wizard_requires_http_consent_before_reading_key` 断言首次向导会询问 API 标识/Base URL/模型 ID，Key 使用隐藏输入，且不额外询问协议或来源分类；profile 保存当前唯一协议及 `unknown` 来源。公网 HTTP 未经确认时仍不读取 Key。
- 规格同步见[模型与 API 配置方案](model-provider-configuration-plan.md#2026-11-23-api-配置向导与职责选择体验优化)。若将来增加第二种生成协议，再启用键盘协议选择；未知来源继续关闭高暴露请求。

## 2026-11-23 API 池清理恢复补充

- 本节记录 API 池清理恢复后的前一增量快照；当前回归见本文顶部最新续记。
- 基线仍为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；保留全部既有 dirty changes 和受保护未跟踪文件，未暂存或提交。
- `已修复` profile 替换/保存回滚的旧凭据清理失败会原子保存不含 Key 的合法凭据引用记录。重新打开向导时先重试过期引用并保护活动 profile 引用；清理仍失败则提示但保留当前有效配置。`--clear-all` 会消费这些记录。全量清除自身失败时，活动 profile 原子停用为 pending 记录，并连同版本化备份保存恢复点；重复执行可幂等重试。恢复只匹配专用文件名并跳过符号链接，配置父目录不存在时不创建目录并返回无配置。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_credential_store tests.test_translator_cli -q`：147 项运行、3 项平台能力跳过、0 失败；覆盖保存/替换双故障、无活动 profile 与活动 profile 下重新打开向导重试、`--clear-all` 恢复和缺失目录。
- `已验证` 此前一增量的完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1020 项运行、9 项平台能力跳过、0 失败（117.362 秒）；新增 Linux PTY 测试在 Windows 上按平台跳过。loopback mock E2E 7 项通过（219.592 秒，退出码 0），在该测试文件增量前运行；生产代码未变化。E2E 中 content-filter 和段落错配堆栈来自预期负向 fixture。API 池/凭据/CLI 定向回归当时为 147 项运行、3 项平台能力跳过、0 失败。该增量的补充检查及其限制见原记录；当前结果见本文顶部最新续记。
- `已实现` 新增 `tests/test_cli_pty.py`，仓库单测 runner 会自动发现；现有 GitHub Actions Ubuntu/Windows Python 3.14 矩阵会运行它。Linux 用例启动真实 TUI 子进程，在 42×16 PTY 中按 End/Enter 退出并断言终端属性和尺寸恢复。当前 Windows 定向执行结果为 1 项平台跳过；Ubuntu 上的该测试和真实 D-Bus Secret Service 仍待 CI/Ubuntu 环境验收。
- `已验证` 当前工作树直接通过 PTY 启动 `.venv\Scripts\python.exe run_translator.py`，中文菜单正常显示；按 End 高亮“退出”并确认后进程结束，终端恢复。行模式 `@('/help','/quit') | .\.venv\Scripts\python.exe run_translator.py --line-mode` 也再次列出已注册动作并完成输入。
- `未验证` 当前仍无法执行 Ubuntu TUI 或真实 Secret Service：Windows 下 `wsl --list --verbose` 仅列出已停止的 `docker-desktop`；Docker Linux Engine named pipe 不存在。没有启动/修改 WSL、安装发行版、访问用户 profile/凭据或连接 Provider。

## 2026-11-23 统一 CLI/TUI 与 API 向导验证

- 基线为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；开工时保留已有代码/文档 dirty changes，没有暂存、提交或回滚。受保护未跟踪 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取、修改或清理。
- `已实现` 统一 CLI 已注册来源采集/导入、计划审批、获准 Provider 翻译、单话 AI reviewer/rework、人工审核/发布、批量发布、EPUB candidate、知识生成/审核/人工发布、TM 候选/审核/发布及 API 池向导。业务动作使用既有脚本、固定 argv 和 `shell=False`；执行前摘要与确认留在交互层，领域门禁继续由脚本/服务执行。
- `已实现` API profile schema v6 固定唯一已实现生成协议 `openai-compatible-chat`；v1–v5 通过显式迁移进入新 schema。向导复用共享方向键 selector，支持 API 项增删改、职责重绑、Key 轮换、来源证据和最小类别授权摘要。默认保存无网络动作。
- `已实现` 凭据访问经 `credential_store.py` 分发：Windows 继续使用 Credential Manager；Linux 显式使用 Secret Service，profile 保存到 XDG 配置目录。Linux 不可用时失败关闭，不改存明文；默认 profile 目录需仅当前用户可访问。
- `已实现` TM template/publish adapter 支持可选 `--ai-root`、`--edition-manifest` 和 `--ai-index`；通过 `_source_input_map_from_ai_index` 重用完整 AI edition 验证，模板准备和 reviewed snapshot 发布均将同一验证映射传给 `tm_review.py`，避免以 RAW 来源替代实际 AI 翻译输入。
- `已验证` 定向命令 `.venv\Scripts\python.exe -m unittest tests.test_apply_tm_review tests.test_tm_review tests.test_tm_provenance_unit tests.test_translator_cli -q`：107 项运行、1 项 Windows 能力跳过、0 失败；覆盖 AI index 映射经过 template/publish、archive-source 兼容路径、项目默认值回退、CLI 参数和确认。API 向导新增回归覆盖 42×16 虚拟终端列表滚动/脱敏及隔离 profile/内存凭据的完整新建、保存、激活路径。
- `已验证` Linux 凭据后端定向命令 `.venv\Scripts\python.exe -m unittest tests.test_credential_store -q`：11 项运行、2 项因当前 Windows 平台能力跳过、0 失败；覆盖 Secret Service 后端桩、失败关闭、脱敏、XDG 路径和隔离 profile 写入。
- `已验证` API 池清理恢复增量前，该阶段工作树完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1014 项运行、8 项平台能力跳过、0 失败（115.833 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过（222.607 秒，退出码 0）。这些结果不是最新代码状态；清理恢复增量后的单测结果见本文顶部补充记录。负向 fixture 中的 content-filter 和段落数错误为预期测试行为；mock server 仅绑定本机临时端口。
- `已验证` Windows PTY 中统一 TUI 显示中文菜单，经方向键滚动到“退出”后恢复终端并正常结束；独立 API selector 使用两条合成记录经方向键选中第二项；独立向导取消时恢复终端。随后将 PTY 实际调整为 42×16，运行 `run_translator.py`，菜单滚动到“退出”并以退出码 0 结束，终端尺寸恢复。
- `已验证` 真实交互路径从统一菜单进入 `/api` 子进程，在临时 `LOCALAPPDATA` profile 和进程内凭据桩下完成 API 新建、六项职责绑定、授权确认、保存与激活，再返回主菜单正常退出。保存的隔离 profile 为 schema v6，凭据值不在 profile 中；Key 使用合成值，未读取本机 profile/Credential Manager 或访问 Provider。独立完整保存单测仍提供结构与凭据引用断言。
- `已验证` `.venv\Scripts\python.exe -m compileall -q .`、`.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）和 `git diff --check` 通过；行模式 `/help`/`/quit` 与此前记录的 Windows 42×16 PTY 流程通过。
- `未验证` 未读取/迁移本机 API profile 或 Credential Manager，没有真实 Provider、真实作品写入、tokenizer/费用核验、Linux D-Bus Secret Service 实际解锁/保存、Ubuntu Python 3.14 TUI 或当前 dirty worktree 的 hosted CI。当前 WSL 仅有 Docker Desktop 内部 Alpine 发行版；可运行 shell/`uname`，但未找到 Python、D-Bus runner 或 keyring daemon。后续 WSL 探测因 `Wsl/Service/CreateVm/HCS/ERROR_NO_SYSTEM_RESOURCES` 未能启动；没有在该内部发行版安装软件或改动系统。无 Web 服务可启动；产品入口为本地 CLI。

## 2026-11-23 K5 全书知识合成闭环

- `已验证` `tests.test_book_bundles.BookBundleTests.test_verified_bundle_knowledge_generation_review_and_publication` 串联双版本 source/bundle 导出、mock Provider 全书候选抽取、mock AI 证据审核、待审回执及 glossary/summary 发布器。发布前重验来源与当前 full-book bundle；glossary 状态为 `approved_terms_only`，summary 状态为 `approved`，均绑定当前合成 bundle。
- `已验证` K5 定向回归 `.venv\Scripts\python.exe -m unittest tests.test_book_bundles tests.test_knowledge_ai_review tests.test_knowledge_review tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit tests.test_knowledge_extraction_plan tests.test_translator_cli -q`：178 项运行、1 项平台能力跳过、0 失败。随后完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1003 项运行、6 项平台能力跳过、0 失败（120.338 秒）。
- 测试中的两份人工回执是临时目录内的合成 fixture，只验证结构和发布门禁，不代表真实人工判断；AI 报告仍标记候选完整性与 reviewer 独立性未建立。没有读取试点作品、私有配置或凭据，也没有连接真实 Provider。
- `部分实现` 当前真实试点的 route/allowlist、模型来源、匹配 tokenizer/context 与调用/费用预算仍需配置所有者核验；真实审核、人工语义判断、真实 reviewed artifact 和受控首话试译未执行。未知 intent 仍需先人工查询 Provider 侧状态，尚无 CLI 裁决命令。

## 2026-11-23 R6 模型来源绑定与策略解析复验

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `2f36fe47cbc366f97458a470499f426faf9bb3f1`；开工时工作树已有 K5/R6 源码、测试和文档修改。本轮保留并复核这些相关改动，只新增策略 JSON 重复键拒绝及回归测试。受保护的未跟踪 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取、修改、暂存或提交。
- `已修复` 来源资格严格绑定实际 `(provider ID, request model ID)`：API pool 槽位和 embedding 元数据不得被同 provider 的其他模型继承；direct registry 仅精确组合匹配，重复 JSON 键、无效对象和未知组合失败关闭。Provider 数据策略允许点号 API ID；字符串 JSON 中重复 provider 键拒绝解析；未知数据类别即使来自 loopback endpoint 也拒绝。HTTP 继续按单 endpoint 显式、仅当前运行授权；公网 HTTP 无 TLS 保护，会暴露 Key 与请求/响应内容。
- `已验证` 定向 unittest `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestProviderDataPolicy tests.test_api_pool -q`：53 项通过。完整非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：969 项运行、6 项平台能力跳过、0 失败（219.372 秒）。Loopback mock `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过（470.223 秒，退出码 0）；负向 fixture 打印的 provider content-filter 和段落数错配错误为预期测试行为。
- `已验证` `.venv\Scripts\python.exe -m compileall -q .`、`.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）、`git diff --check` 通过；18 份 Markdown 的 541 个本地链接目标全部存在。GitHub Actions 未在本轮触发。
- `未验证` 本轮没有读取私有 profile、Credential Manager、Key、试点书籍正文或受保护 JSON，没有连接真实 Provider、执行真实 tokenizer/budget/语义试译或检查线上部署。依赖声明仍未锁定版本；本机没有 `pip-audit`，未获取漏洞数据库或执行依赖 CVE 扫描。`pip check` 只验证已安装包的依赖一致性，不是安全漏洞审计。

## 2026-11-23 K5 逐证据审核执行接入

- 基线仍为分支 `codex/translation-workflow-audit-20261117`、HEAD `2f36fe47cbc366f97458a470499f426faf9bb3f1`。开工时保留了现有多文件 dirty worktree 和未跟踪 `tests/run_aligner.py`；受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取、修改、暂存或清理。本增量未提交。
- `已实现` `translator_cli.py` 新增 `/knowledge-review`：先调用 `review_knowledge_candidates.py` 的默认只读预检并解析不含正文的预算报告，再展示候选/批次数、tokenizer digest、配置接收类别和尚未验证的模型/费用边界，单独确认 Provider 请求。执行 argv 固定、`shell=False`，终端只显示状态、approved/rejected/escalated 计数和报告路径；执行失败时提示检查 intent/checkpoint，不展示子进程响应正文。
- `已实现` `scripts/review_knowledge_candidates.py --execute` 必须显式传 `--project` 或 `--config`，将 `PROOFREAD_MODEL` 路由解析出的实际 request model 与预检 model 比较，并绑定配置 `RAW_DIR`、`AI_EDITION_ROOT`、`SOURCE_MANIFEST_PATH` 与 `Knowledge/Candidates/<run-id>` 直接子目录。检查 Provider `source_text`/`book_knowledge` 授权及 route HTTP opt-in；OpenAI SDK client 使用 `max_retries=0`。没有新增持久化 reviewer role，仍复用现有校对角色路由。
- `已实现` 审核 run 用跨进程文件锁串行执行；每个请求先排他写入 content-free `sent_unknown` intent，成功响应通过现有决定 schema、evidence 引用与 provider-reported input budget 校验后，才 create-only 写入包含 request SHA-256 的 checkpoint。恢复时复用完全匹配的 checkpoint；intent 存在而 checkpoint 不存在时拒绝重发。审核系统提示词摘要进入 run identity，防止提示词版本变化误复用旧决定。报告不复制来源正文、不自动发布，并继续标记候选完整性和 reviewer 独立性未建立。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_knowledge_ai_review tests.test_knowledge_extraction_execution tests.test_translator_cli -q`：69 项运行、1 项 Windows 能力跳过、0 失败。覆盖请求意图/检查点绑定与未知结果不重发、审核 run 锁、实际模型与项目/候选路径绑定、SDK retry 关闭、CLI 两阶段确认/取消及只输出摘要。
- `已验证` 完整非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：965 项运行、6 项 Windows 能力跳过、0 失败（355.247 秒）。`py_compile` 和两个新增入口的 `--help` 通过。没有触发真实 Provider、读取私有 profile/凭据或真实书籍候选；全套测试为本地 fixture/mock，不证明真实 endpoint、tokenizer/model 适配或语义质量。
- `部分实现` 审核执行路径已接入，仍无未知 intent 的人工裁决命令；执行前须由配置所有者核实实际 route/allowlist、request model、tokenizer/context、调用上限与费用。`PROOFREAD_MODEL` 没有证明与候选生成者不同；报告明确 reviewer 独立性未建立。逐项人工处置、`Glossary_reviewed.json`/`STORY_SUMMARY_reviewed.json` 发布、首话受控真实试译仍待完成。

## 2026-11-23 K5 候选生成与请求恢复

- 基线为分支 `codex/translation-workflow-audit-20261117`、HEAD `2f36fe47cbc366f97458a470499f426faf9bb3f1`；续接时工作区已有多处 API/CLI/文档修改，本轮未暂存、提交或回滚。受保护未跟踪 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取、修改或清理；`tests/run_aligner.py` 保留。
- `已实现` `translator_cli.py` 新增 `/knowledge-generate`。固定 argv 先运行只读 `plan_knowledge_extraction.py` 并解析内容无关报告，随后展示 source_text/book_knowledge 外发类别、模型声明、调用界限、候选目录与未知结果规则，再请求单独 Provider 确认。两个阶段分别可取消；Provider 执行使用 `shell=False`。
- `已实现` `scripts/auto_extract_knowledge.py` bounded CLI 显式加载项目或 JSON 配置，并在抽取前比对 source root、AI root、source manifest、实际 request model、tokenizer SHA 与项目 `Knowledge/Candidates/<run-id>` 目录。run identity 还绑定当前 verified bundle、chapter map digest、provider ID/endpoint digest、类别和完整 token/call budget。
- `已实现` `knowledge_extraction_execution.py` 每请求先原子 create-only 写 intent，持有跨进程请求锁执行 Provider 调用；响应通过现有 batch/synthesis schema、evidence、来源和 token budget 校验后，才保存有 SHA-256 的 checkpoint。bounded client 禁用 SDK 自动重试。完全匹配的 checkpoint 可恢复复用；只有 intent 的未知结果拒绝自动重发。三份草稿原子 create-only；只有内容字节相同才允许恢复复用，完成后写 `complete.json`。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit tests.test_translator_cli -q`：99 项运行、1 项 Windows 能力跳过、0 失败。覆盖 ledger 重启复用/未知响应/并发锁、全书与单话抽取恢复、项目路径/实际模型预检绑定、CLI 双确认和固定 argv。相关文件 `py_compile` 通过。所有 Provider 响应均为合成值；没有读取私有 profile/凭据/书籍正文，没有真实 tokenizer 预检或外部请求。
- `已验证` 本轮完整非 E2E 回归 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：960 项运行、6 项 Windows 能力跳过、0 失败（154.080 秒）；loopback mock E2E `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过、退出码 0（243.021 秒）。E2E 输出中的 content-filter 与段落数量错配 traceback 来自预期负向 fixture，没有请求真实 Provider。
- `已验证` bounded 抽取器及统一入口 `--help`、相关源码/测试 `py_compile`、`.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）和 `git diff --check` 通过。没有运行真实 bundle 预检或 Provider 调用。
- `未实现` 未知 intent 目前没有人工裁决/重置 CLI；人工需在 Provider 侧核对请求状态，保持该目录并显式决定后续处置。真实 K5 还需匹配 tokenizer/context、调用及费用上限、配置所有者核验的 route/allowlist，随后逐证据语义审核并发布 reviewed 全书知识。本节测试不证明真实 Provider 能力或内容质量。

## 2026-11-22 R6 来源分类与高暴露门禁

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `2f36fe47cbc366f97458a470499f426faf9bb3f1`；续接时保留 API/CLI 和文档现存修改。受保护未跟踪文件 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取、修改或清理。本次没有读取私有 profile、凭据、书籍正文或执行网络请求。
- `已实现` `api_pool_store.py` 新增 profile v5 来源字段、严格校验和显式迁移：v1–v3 职责拆分只处理 legacy profile，旧来源默认 `unknown`；v4 单独升级来源信息；两类路径都保留原 profile 的非秘密备份和凭据摘要绑定。读取 v1–v4 的运行时对象维持旧字段形状，路由层按缺省来源 `unknown` 处理，避免兼容读取改变旧契约。
- `已实现` `scripts/configure_api_pool.py` 在职责映射和 reviewer 冲突验证后收集实际使用生成模型（含 fallback）的分类；embedding 单独收集。分类提示要求生产方、证据、核验日，未知时不采集伪证据。Key 在分类和数据授权后读取。`api_pool.py` 对直接环境配置实施相同的 fail-closed 基本格式检查。
- `已实现` `utils.py::require_provider_data_authorized` 对 `source_text`、`translation_text`、`book_knowledge` 及组成未定义的 `evaluation_samples` 按高暴露处理，先要求显式 `overseas`，再执行远端类别 allowlist；loopback endpoint 不绕过模型来源规则。当前没有生产调用点使用 `evaluation_samples`；metadata 字段族已盘点为 high，low whitelist 明确为空。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_pipeline_contracts -q`：195 项运行、0 失败。覆盖迁移备份和凭据引用、profile 兼容、high exposure × unknown/domestic/overseas、类别授权交集、local endpoint 和 embedding 路径。
- `已验证` 新增 `evaluation_samples` 未分类高暴露策略后，`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestProviderDataPolicy -q`：4 项通过；覆盖 unknown/domestic（包括 loopback）拒绝及 overseas 通过。随后全量回归结果见本记录的最终验证补记。
- `已验证` 全量非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：944 项运行、6 项 Windows 能力跳过、0 失败（120.723 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：本地 loopback mock E2E 7 项通过（312.779 秒，退出码 0）；负向 fixture 打印的 content-filter、段落契约和 RAG 错误是被测预期失败，不代表真实 Provider 请求。E2E 的 pipeline/aligner 子进程通过 `tests/run_pipeline.py`、`tests/run_aligner.py` 使用显式 overseas 合成来源，不改变生产门禁。
- `已验证` 对生产调用点的静态检索确认：pipeline 的配置预检、OpenAI-compatible 客户端及 Gemini/备用调用，`embedding_provider.py` 的 embedding 请求，以及元数据执行器复用的 pipeline 授权解析均经过 `require_provider_data_authorized`；当前未发现绕过该门禁的生产 Provider 构造点。该代码审计不验证私有配置的来源声明。
- `已验证` 相关 Python 源码/测试 `compileall`、`.venv\Scripts\python.exe -m pip check` 和 `git diff --check` 均通过。
- `已验证` 2026-11-23 加入 `evaluation_samples` 高暴露默认及 metadata route 来源门禁测试后，`.venv\Scripts\python.exe scripts\run_unit_tests.py`：946 项运行、6 项 Windows 能力跳过、0 失败（122.767 秒）；loopback mock E2E 最近一次为 7 项通过（248.676 秒，退出码 0，生产代码未再变）。E2E 打印的 provider content-filter/段落契约 traceback 属于预期负向 fixture；没有请求真实 Provider。
- `已验证` `tests.test_metadata_translation.MetadataTranslationTests.test_metadata_execution_route_enforces_source_text_origin_gate`：1 项通过；unknown 来源在 metadata route 的真实预检边界失败且未创建客户端，合成 overseas 来源和 `source_text` grant 才允许创建客户端。
- `已验证` 对照 `metadata_translation.py::create_metadata_translation_plan`、`metadata_translation_generation.py` 与 M1 执行器：当前作品自由文本字段、标签、章节标题和话标题都会连同稳定 field/entity ID 作为 `source_text` 送入同一模型请求；源码未定义受限 taxonomy、字段级脱敏或 low 分类，因此当前 low whitelist 明确为空，现有全部 metadata 字段按 high。真实试点值未读取。新增字段默认 high；降级需先有稳定 field ID、值约束/脱敏规则和对应测试。
- `未验证` 本次只完成代码/合成契约验证，未读取或升级用户私有 profile/Windows Credential Manager，未连接任何真实 Provider；模型来源证据仍需配置所有者逐项核验。当前生产 Provider 出口的静态门禁审计已完成；R6 尚未定义允许字段降级到 `low` 的约束/审核流程，现有 metadata low whitelist 为空。legacy direct-provider registry 代码入口已在下方 2026-11-23 续接中实现，但实际来源登记和用户 profile 迁移仍待配置所有者完成。R7–R11 计划见[模型配置路线](model-provider-configuration-plan.md#统一配置契约与实施路线)。
- 回退边界：代码回退不应删除用户 v5 profile 或 `*.backup.json`；旧运行时代码不识别 v5，回退前须保留原配置备份并恢复兼容版本 profile。当前无数据库迁移，也未修改真实用户配置。

## 2026-11-23 R6 legacy provider 来源登记与 embedding runtime 修复

- `已实现` `api_pool.py` 新增 `TRANSLATORAI_MODEL_ORIGINS` 显式 JSON registry，按 `(provider ID, request model ID)` 读取来源字段；缺少任一映射保持 `unknown`，避免共享 endpoint 下的不同模型继承同一来源。每项须含完整的 `model_origin_class`、`model_producer`、`model_origin_evidence`、`model_origin_verified_at`；畸形 JSON、重复大小写 ID、缺字段或无效日期失败关闭。`require_provider_data_authorized` 和 OpenAI-compatible client settings 将实际请求 model ID 贯穿到 gate；不会根据 provider/model 名或 URL 推断，不修改 API profile。
- `已修复` API profile v5 激活会把 embedding 来源元数据带入 `TRANSLATORAI_EMBEDDING_CONFIG`，但原 runtime parser 只接受旧字段集，导致实际 embedding 执行在授权前报配置无效。`embedding_provider.py` 现接受基础配置或附带完整来源字段的配置；来源字段必须全量出现并通过同一来源格式校验，Provider 来源资格和 category allowlist 仍由原门禁分别检查。
- `已验证` 模型级来源登记增量 `.venv\Scripts\python.exe -m unittest --buffer tests.test_api_pool tests.test_embedding_provider_unit tests.test_pipeline_contracts.TestProviderDataPolicy tests.test_pipeline_contracts.TestProviderRouting tests.test_knowledge_extraction_unit tests.test_metadata_translation tests.test_knowledge_ai_review -q`：201 项通过（7.043 秒）。覆盖共用 provider ID 下区分 request model ID、真实配置预检按实际模型拒绝未登记组合，以及知识抽取、metadata 和审核调用点传递模型 ID。
- `已验证` 本次最终工作树完整非 E2E 使用标准动态发现 runner `.venv\Scripts\python.exe scripts\run_unit_tests.py`，退出码 0；同一模块集合的缓冲复核为 952 项运行、6 项 Windows 能力跳过、0 失败（116.178 秒）。`.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e --buffer -q`：loopback mock E2E 7 项通过（226.122 秒，runner 退出码 0）。E2E 中 content-filter、段落契约等负向日志属于预期 fixture；没有真实 Provider 请求。
- `已验证` 本次相关生产源码、脚本和测试 `compileall`，`.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）、10 份相关 Markdown 的相对链接目标存在性检查及 `git diff --check` 通过。此链接检查验证文件目标，不单独解析锚点。
- `未验证` registry 尚未填写经配置所有者核验的真实 provider/model 来源证据；本机 v1–v4 profile 尚未由配置所有者核验/迁移。完成代码入口不代表任一真实配置已获准或可用；本轮未连接真实 Provider，也没有验证真实模型/端点、tokenizer/context、费用或语义质量。
- 回退边界：`TRANSLATORAI_MODEL_ORIGINS` 是可选新增环境配置，删除它会使未在 API pool/embedding 元数据中登记的 direct-provider 回到 `unknown` 并继续失败关闭；不需数据迁移。保留 API profile v5 及既有非秘密备份。
- `已验证` 统一 CLI 与 K5 抽取器之间仍有路径契约缺口：CLI 的 bundle/目录路径只传给只读预检；`scripts/auto_extract_knowledge.py` 执行入口仍从 `Config` 读取 `RAW_DIR`、`AI_EDITION_ROOT`、`CHAPTER_MAP`、`SOURCE_MANIFEST_PATH`、`OUTPUT_DIR`，并将草稿固定写到 `WORKSPACE_DIR/Knowledge`。直接增加执行菜单而不先绑定这些身份会有展示路径与实际读取/写入路径不一致的风险。
- `已验证` 当前全书抽取器在所有批次和综合请求完成前只把候选保存在进程内存，最终以 create-only 写入三份草稿；中途失败不会留下可继续的批次检查点。调用点没有传 `max_retries`；本地安装的 OpenAI SDK `AsyncOpenAI` 默认值为 2。若服务端已处理请求但客户端超时，自动重试或整次重跑可能产生重复调用/费用，且当前实现无法确认先前批次状态。正式执行入口的交付必须包含跨进程锁、请求前 intent、响应验证后的批次检查点，以及 `unknown` 响应时禁止自动重发；只读预算预检不受此缺口影响。此次通过源码和本地 SDK 签名审计确认，未加载 `.env`、未读取私有 profile/凭据、未运行 Provider。
- 下一步：先定义并测试项目配置与表单路径身份契约、create-only 候选目录、请求状态账本和恢复规则，再接入 Provider 执行菜单。回归覆盖配置/表单路径错配、来源变化、预算/授权拒绝、并发锁、响应成功后进程终止、请求结果未知时不重发，以及完整候选写入。真实执行仍须匹配 tokenizer/model/context/预算并核验活动 route/allowlist。

## 2026-11-22 当前提交的 CLI 与 API 标识复核

- `已验证` 在分支 `codex/translation-workflow-audit-20261117`、HEAD `2f36fe47cbc366f97458a470499f426faf9bb3f1` 上运行 `.\.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_api_pool -q`：88 项运行、1 项跳过、0 失败。本次未重跑全量测试和 E2E，也未连接真实 Provider。
- `已实现` API 池标识首字符须为 ASCII 字母，后续允许 ASCII 字母、数字、下划线、连字符和点，总长最多 64 字符；标识不能仅大小写不同。向导、持久化校验和运行时路由分别见 `scripts/configure_api_pool.py`、`api_pool_store.py` 和 `api_pool.py`。embedding Provider 名称使用另一套校验规则，不应与 API 池标识混同。
- 经验：仅修改向导的标识规则会留下配置存储或运行时拒绝的风险；扩展语法时应同时检查三处校验、大小写冲突及边界测试。运行时 Key 环境变量名使用大写标识，故保留忽略大小写的唯一性检查。
- 用户此前报告向导已保存 API 池及 Windows 凭据；本次未读取私有 profile 或 Credential Manager，不据此推断凭据、数据授权、模型 ID、端点兼容性或真实翻译质量已经验证。

## 2026-11-22 公网 HTTP 逐端点运行时授权

- `已实现` `validate_provider_base_url` 默认拒绝非 loopback HTTP；API 池路由可附带显式布尔 `allow_insecure_http`，只有该 endpoint 在当前进程获准时才会进入客户端。API 与 OpenAI-compatible embedding 配置向导分别展示明文传输风险并要求精确输入 `yes`；保存的 profile 不持久化同意位，加载旧 profile 时在读取 Credential Manager 前逐 endpoint 重新确认。拒绝时不读取 Key。直接使用 `TRANSLATORAI_API_POOL` 环境 JSON 的操作者可显式设置 `allow_insecure_http: true`，类型无效或缺省仍拒绝。
- 显式允许不提供 TLS 机密性/完整性，API Key、请求与响应仍可能被网络中间方读取或修改；本轮没有读取当前 API profile/Credential Manager，也没有连接 HTTP 或其他真实 Provider。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：38 项通过；`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestProviderRouting tests.test_embedding_provider_unit -q`：62 项通过。覆盖默认拒绝、loopback 保持可用、交互 opt-in、拒绝后不读取凭据、profile 不持久化同意，以及 embedding 与 API 两路的运行时路由。
- `已验证` 本轮相关源码与测试 `compileall` 通过；全量回归结果见本文件后续综合自检记录。

## 2026-11-22 综合自检收尾

- `已验证` 当前工作树全量非 E2E：`.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 940 项，6 项 Windows 能力跳过，0 失败（约 418 秒）。
- `已验证` 当前工作树 loopback mock E2E：`.venv\Scripts\python.exe tests\run_tests.py` 运行 7 项，7 通过，退出码 0（约 788 秒）。输出中的 content-filter、段落数量不匹配、模拟磁盘满和参数拒绝均来自预期负向 fixture；未连接真实 Provider 或读取真实项目书籍数据。
- `已验证` `git diff --check`、相关源码/测试 `compileall` 和 `.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）通过。当前验证仍不覆盖真实 endpoint、模型兼容、费用、语义质量、人工身份、窄终端视觉和 Ubuntu TUI。

## 2026-11-22 单话审核结论与受控发布 CLI 接入

- `已实现` 统一 CLI 新增 `/translation-review-record`，显式收集当前 run/episode、candidate SHA-256、schema-v1 review policy、reviewer 声明、UTC 时间、最大返工次数及 fidelity/fluency/style 结论，再调用现有决策记录脚本。CLI 不替操作者决定质量；不完整的结论拒绝执行，失败 verdict 需提供策略允许的问题代码。领域逻辑重新核验来源/run/candidate freshness，并按现有状态机记录 `passed`、`rework` 或 `needs_human`。
- `已实现` 决定记录后重新运行 `/translation-review-prepare`，再用 `/translation-review-finalize` 确认八项发布检查全通过、reviewer 独立性声明和 UTC 时间。领域逻辑复验当前 run/source/decision/checklist，在 `ReviewApprovals/` create-only 写入批准回执并保留 pending checklist。随后 `/translation-publish` 校验 `run.json`、显示本话映射目标，取得 `yes` 后调用既有发布器；发布器重新核验来源、candidate、审核与策略，以 create-only 规则发布。CLI 不输出候选正文、不绕过门禁；写操作使用固定 argv 和 `shell=False`，失败或中断后须检查 `Reviews/`、`ReviewApprovals/` 或 `Published/` 的实际状态再重试。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_translation_review -q`：131 项运行、2 项 Windows 能力跳过、0 失败。合成 run 实际串接记录、重建审核表、批准回执和发布脚本，并检查发布字节及 receipt；失败检查不会生成批准回执。新增 `test_tui_menu_can_scroll_to_exit_in_compact_terminal`，用 42×16 虚拟终端尺寸和按键事件验证 21 项菜单可滚动选中退出项。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：929 项运行、6 项 Windows 能力跳过、0 失败（120.515 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过、退出码 0（226.893 秒）。E2E 的 content-filter 和段落错配 traceback 来自预期负向 mock fixture；未调用真实 Provider 或真实项目内容。
- `已验证` 相关源码与测试 `py_compile`、`finalize_translation_review.py --help`、`run_translator.py --help`、逐行模式实际启动并处理 `/help`+`/quit`、交互 TUI 实际启动并显示菜单后以 Ctrl+C 退出且恢复终端（退出码 0）、`pip check`（No broken requirements found）、六份 Markdown 的 259 个本地链接目标和 `git diff --check` 均通过。TUI 手验未触发 API、路径、文件写入或 Provider 动作。
- `未验证` 实际窄终端视觉布局及 Ubuntu TUI。ConPTY 忽略 `COLUMNS=42`、`LINES=16` 并继续报告 80 列；42×16 虚拟输出只证明菜单可导航，不能替代实际窄终端验收。
- `未验证` 本轮没有可用 Ubuntu 终端：`wsl.exe --list --quiet` 仅列出 `docker-desktop`；`docker image ls` 因 Docker Desktop Linux Engine named pipe 不存在而无法连接。没有在 Linux 上运行 TUI 或测试。
- `未验证` 未在真实 run 上记录决定或发布译文；reviewer 字段未经身份认证，也未验收人工判断质量。AI reviewer、自动返工执行、批量审核/发布、真实 Provider、真实候选质量和部署验收仍待后续阶段。

## 2026-11-22 逐话译文审核表 CLI 接入

- `已实现` `/translation-review-prepare` 调用 `scripts/prepare_translation_review.py`，针对显式 run 与 episode ID，在 run 内 `Reviews/` 创建或核对审核模板。可在 `/project` 中保存当前 run 目录，仅供本次交互进程使用。
- 底层模板绑定 run manifest、当前来源版本和 draft/review candidate 哈希；所有决定保持 `pending`。完全相同模板可幂等复用，若目标已有人工决定或内容不同则拒绝覆盖。适配器使用固定 argv 与 `shell=False`，要求 `yes`；中断或非零退出提示先检查 run 的 `Reviews/`，失败时不更新会话路径。它会在本地读取来源和候选正文做新鲜度校验，不读取配置/凭据、不联网、不调用 Provider、不由 CLI 输出正文。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli -q`：42 项通过、1 项因 Windows 符号链接能力跳过；`.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_translation_review -q`：120 项运行、2 项平台能力跳过、0 失败。适配器测试覆盖固定 argv、默认路径、确认/取消、缺项、成功后上下文更新和子进程失败不改上下文；领域测试使用合成 run 验证版本绑定和模板冲突策略。
- `已验证` 完整非 E2E 回归 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：918 项运行、6 项 Windows 能力跳过、0 失败（111.363 秒）。loopback mock E2E `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过、退出码 0（220.665 秒）；预期负向用例会输出 content-filter/段落错配堆栈。该 E2E 不覆盖真实 Provider、语义质量或部署。
- `已验证` `translator_cli.py` 与 `tests/test_translator_cli.py` `py_compile`、`run_translator.py --help`、逐行 `/help`/`/quit` 实际启动和 `pip check` 通过；6 份更新 Markdown 本地链接目标检查及 `git diff --check` 通过。
- 没有在真实项目 run 上生成审核表。该动作不录入审核决定、不调用 AI reviewer/rework、不发布译文；真实候选语义、服务和部署均未验收。

## 2026-11-22 翻译计划本地审批材料链

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1`；继续保留启动前的 API 池、流水线、脚本、测试和文档修改。既有受保护的未跟踪 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取、修改或清理。
- `已实现` `/translation-plan-save` 复用现有显式 source/catalog/translation/AI edition/manifests 表单，通过固定 argv 调用 `run_kakuyomu_workflow.py --plan-only --plan-output`；不加载项目配置/凭据、不联网、不调用 Provider，计划必须位于绑定的来源根目录（通常为 `SourceArchive/`）外，底层 create-only 写入。`/translation-review-template` 调用 `prepare_translation_plan_review.py`，读取计划、人读索引及其本地索引文件，排他写入全部决定为 `pending` 且不含章节正文的审核模板。`/translation-plan-approve` 调用 `approve_translation_plan.py` 校验已完成人读审核模板、显示计划映射并要求完整 plan SHA-256；匹配后排他写入本地回执。reviewer 只是未认证声明。
- 三个动作分别展示路径/副作用摘要并要求输入 `yes`；统一 CLI 会先解析输出目标、拒绝已存在目标，采用 `shell=False` 和显式参数。底层脚本负责最终路径限制与原子 create-only 写入；如果进程中断或返回失败，输出可能已经创建，提示操作者先检查目标，且不会更新会话上下文。相对输出路径按仓库根目录解释。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_kakuyomu_translation_plan tests.test_translation_plan_approval -q`：78 项运行、1 项因 Windows 符号链接创建能力限制跳过、0 失败。覆盖固定 argv、空格/Unicode 路径、确认/取消、已有文件/悬空链接拒绝、成功后会话路径更新，以及底层计划、模板和摘要绑定回执契约；没有读取真实作品数据或创建试点计划/审核/审批 artifact。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：最终代码 914 项运行、6 项 Windows 能力跳过、0 失败（114.722 秒）。CLI、相关脚本与测试 `py_compile` 通过；`run_translator.py`、计划器、审核模板器和审批器的 `--help` 均正常；逐行菜单实际输入 `/help`、`/quit`，输出包含三个新增命令并正常退出。`.venv\Scripts\python.exe -m pip check` 返回 `No broken requirements found`；7 份相关 Markdown 的本地链接目标检查及 `git diff --check` 通过。
- Loopback mock E2E 7 项是此前流水线增量的结果；本次只改 CLI 胶水和测试，未重跑 E2E。没有对真实书籍目录执行计划生成/模板审核，也未连接 Provider。完整非 E2E 测试包含现有合成/loopback 单元契约，不代表真实 Provider、语义质量或部署验收。
- 后续：真实书籍计划/模板需由用户在其本地会话中显式选路径和确认；只有人工完成模板决定后才能尝试本地审批。该回执不认证身份或语义正确性。正式知识审核和 Provider 翻译仍取决于匹配 tokenizer/model、route/allowlist/预算及此前未决的公网 HTTP 数据政策。

## 2026-11-22 会话内项目路径上下文

- `已实现` `translator_cli.run_session` 持有仅当前进程有效的项目路径字典；`/project` 显示路径并经 `yes` 确认后替换，拒绝/中断保留旧值；`/project-clear` 清除；退出不写项目设置。来源/edition 检查、翻译计划预览、知识预算/provenance 与 TM provenance 表单复用路径作为可见默认值，并允许对单次动作覆盖。
- `已实现` `/knowledge-review-plan` 调用 `scripts/review_knowledge_candidates.py` 的默认 preflight 分支，省略 `--execute`；显式收集知识根目录、verified bundle 路径、调用者声明的审核模型、匹配 tokenizer 路径和 token/call 预算。该脚本仅在 `--execute` 时加载配置/credentials；preflight 会读取完整 AI bundle 与知识候选以核对 evidence 和预算，不输出 evidence 段落、不联网、不写文件。模型/Tokenizer 匹配仍由调用者声明，预检结果不等同语义审核或批准。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_knowledge_ai_review -q`：39 项通过，覆盖固定 argv、不传 `--execute`、路径默认值/空格、取消与调用上限拒绝；底层 preflight 契约含 `provider_calls_made=0`、`files_written=0` 且不调用 `Config.load_config`。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：907 项运行、5 项 Windows 能力跳过、0 失败（121.344 秒）。本任务前一增量执行的 loopback mock E2E 为 7 项通过（221.917 秒）；本次仅改统一 CLI 预检菜单和文档，没有重跑 E2E，既有 runner 不覆盖新菜单适配器。
- `已验证` 逐行入口 `.\.venv\Scripts\python.exe run_translator.py --line-mode` 输入 `/help`、`/quit` 可正常列出 `/knowledge-review-plan` 并退出；CLI、预检脚本和测试 `py_compile` 通过。`pip check`、12 份相关 Markdown 链接目标和 `git diff --check` 通过。
- `未验证` 本轮未在真实项目目录运行路径检查、知识预检或翻译计划，也未连接 Provider/Notion、读取 profile/Key 或打开受保护 JSON。Windows 窄终端和 Ubuntu TUI 仍需人工/CI 验收。

## 2026-11-22 统一 CLI 知识与 TM 来源审计

- `已实现` `/knowledge-check` 收集来源归档、catalog、完整 checkpoint、bundle-set、人读/AI 根目录、manifests 与显式知识 provenance 路径；验证当前完整 bundle 和 identity 后，使用 loader 返回的 AI 来源映射核对草稿来源版本与文本哈希。含 `book_bundle` 或 `source_input_file` 的 AI 版 provenance 必须走 bundle 模式，避免把清洗版哈希误按归档正文解释。
- `已实现` `/tm-check` 只传显式 TM、归档、译文和 AI 版路径，以及可覆盖的 source/edition manifest 和 AI index；新增 `validate_tm_provenance.py` 显式参数模式通过 `verify_ai_edition_index` 生成来源映射，不加载 `pipeline.Config`。原有 `--project`/`--config` 兼容入口仍会走配置加载，不用于统一 CLI。
- 两个动作先显示将读取的本地数据与副作用摘要，要求输入 `yes`，使用固定脚本和 argv、`shell=False`；只输出状态/原因，不输出正文，不读取凭据，不联网、不写文件。TM 检查会读本地 TM/译文和 AI edition 正文进行哈希与段落映射校验；知识检查会验证 bundle/edition，并读取 provenance 指定的 AI 来源。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_knowledge_provenance_audit tests.test_tm_provenance_unit tests.test_source_pipeline_linkage tests.test_source_editions tests.test_book_bundles -q`：102 项通过。合成用例验证固定参数、取消、明确 AI bundle 身份比较、拒绝缺少 bundle 上下文、TM 显式模式不调用 `Config.load_config`、现有 bundle/edition/TM 契约及无正文输出。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：897 项运行、5 项 Windows 能力跳过、0 失败（121.716 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过（223.479 秒，退出码 0）。E2E 打印的 content-filter、段落数量不匹配和其他错误为预期失败 fixture，不代表真实 Provider 行为。
- `已验证` 修改源码和测试 `py_compile`、知识/TM validator `--help` 与 `git diff --check` 通过。没有对真实书籍、TM、译文、Provider 或用户配置执行检查；CLI 集成以合成路径及 mock bundle/index loader 验证。
- 当前阶段仍为`部分实现`：会话级项目上下文、知识候选与审核、翻译/审阅/发布、EPUB 动作、跨平台 TUI 验收及真实 Provider 试点未完成。TM 的旧 `--project`/`--config` 路径会加载项目配置并可能读取 `.env`，统一入口刻意采用显式参数模式。

## 2026-11-22 现有翻译计划只读预览

- `已实现` `/translation-plan` 显式收集已有 source root/catalog/translation root/AI edition 和可覆盖 manifests，调用 `scripts/run_kakuyomu_workflow.py --plan-only --source-edition ai`。适配器不传 `--config` 或 `--plan-output`；既有计划器核验 catalog、manifest、AI edition 索引和 AI 正文文件哈希，生成话目映射、来源/译文路径、目标存在状态及 plan SHA，不输出 source text。
- 表单要求 source/catalog、translation root 和 AI root 存在；缺项/取消不启动子进程，摘要明确本地读取范围与零写入、零网络、零 Provider 行为，只有输入 `yes` 后运行。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_kakuyomu_translation_plan -q`：40 项通过，覆盖固定 argv、空格/Unicode 路径、缺项取消、底层零副作用和无正文报告。相关源码/测试 `py_compile`、计划 CLI `--help` 和 `git diff --check` 通过。
- `已验证` 最新完整非 E2E 回归 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：899 项运行、5 项 Windows 能力跳过、0 失败（111.756 秒）。统一 CLI 逐行 `/help`/`/quit` 实际启动检查列出了所有新入口。此前同日 loopback mock E2E 7 项通过；本轮只新增 CLI 只读适配器，未重跑 E2E，该 runner 不覆盖新菜单适配器。
- 本轮修改后 12 份相关 Markdown 的本地链接目标检查通过，`.venv\Scripts\python.exe -m pip check` 返回 `No broken requirements found`。没有对真实 catalog、译文目录、AI 文件、Provider 或用户配置执行翻译计划预览。
- 该预览记录形成时阶段仍为`部分实现`：不会审批计划或开始翻译，也没有会话级项目上下文、候选/审核/正式翻译/审阅发布/EPUB 全功能菜单或真实数据语义验收。后续会话上下文状态见本文件[最新记录](#2026-11-22-会话内项目路径上下文)。

## 2026-11-22 API 池职责拆分 v4

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1`；启动时工作树已有本任务相关的未提交 CLI/API/文档改动。本轮继续保留；未读取、修改、暂存或清理受保护未跟踪 JSON，也未读取本机 API profile、Credential Manager、Key 或试点书籍内容。
- `已实现` `api_pool_store.py` 定义 schema v4 六项生成职责与数据类别矩阵；v1–v3 保持旧 roles/grants 解释。显式 `upgrade_profile_roles` 验证映射与 endpoint/model 区分、在任何修改前取得新增类别授权、创建旧 profile 非秘密备份，再保存 v4 并沿用已有凭据引用。存储测试覆盖兼容加载、授权拒绝、备份恢复边界和 v4 清理。
- `已实现` `scripts/configure_api_pool.py` 显示六项独立职责，激活配置时清理未分配的新/旧环境变量；已有 Windows profile 可选择升级，默认沿用旧映射，可改派职责，对新增类别按 Provider 确认，不读取或重新询问旧 Key。`pipeline.py` 将标注与反思阶段分别接入新角色并保留旧变量 fallback；知识候选脚本改用 `KNOWLEDGE_MODEL` 并保留 `PROOFREAD_MODEL` fallback。显式 AI 返工仍用校对角色，metadata 仍无持久独立角色。
- `已验证` 定向回归：`.venv\Scripts\python.exe -m unittest tests.test_api_pool -q` 31 项通过；`tests.test_pipeline_contracts` 150 项通过；`tests.test_knowledge_extraction_unit` 41 项通过。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：878 项运行、5 项因 Windows 能力跳过、0 失败（124.586 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：仓库 loopback mock E2E 7 项通过、退出码 0（239.871 秒）；其中 content-filter 和段落错配输出是预期负向 fixture。以上测试不访问真实 Provider，不证明 endpoint 兼容、费用或语义质量。
- `已验证` `.venv\Scripts\python.exe -m pip check` 返回 `No broken requirements found`；修改的 Python 源码/测试 `py_compile`、11 份相关 Markdown 的本地链接目标检查和 `git diff --check` 通过。Ubuntu CI、真实服务与 metadata/translation 试点未执行。
- 后续阶段、验收/回退条件与剩余工作见[实施路线图](roadmap.md#2026-11-22-翻译工作流实施顺序)和[统一 CLI/API 职责检查点](2026-11-22-unified-cli.md)。

## 2026-11-22 统一入口首批实施

- `已实现` 新增 `run_translator.py` 与 `translator_cli.py`，并在 `requirements.txt` 声明 `prompt_toolkit>=3.0.53,<4`。该首批记录时已接入 API 配置、本地 profile 存在性状态、来源 manifest 与 AI/人读来源版只读校验、全书知识预算/来源 provenance 与 TM provenance 只读预检、帮助、菜单返回和退出；项目上下文后续接入见本文件最新记录。来源采集、知识候选与审核、正式翻译、审阅/发布及 EPUB 的其他动作仍未接入。
- `已实现` 菜单和 slash 命令共用同一注册路由。API 配置由固定脚本路径以 argv 启动 `scripts/configure_api_pool.py`，不启用 shell 并继承终端标准流；父级 TUI 不读取 Key。状态检查只判断 profile 文件是否存在，不读其内容、不检查凭据或网络连通性。
- `已实现` `/source-check` 与菜单项共用固定适配器，明确收集数据根目录和相对 manifest 路径，展示“只核对清单所列哈希、不扫描目录、不联网、不写文件”摘要；只有输入 `yes` 才启动现有 `scripts/validate_source_manifest.py`。argv 保留空格/Unicode 路径，不使用 shell；空根目录、拒绝确认及表单期间 Ctrl+C 均不启动子进程，子进程期间 Ctrl+C 返回菜单，非零退出码报告失败。
- `已实现` `/editions-check` 与菜单项接入 `scripts/validate_source_editions.py`。表单要求显式提供来源归档、catalog、人读版和 AI 版路径，也允许自定义 source/edition manifests 与两种 edition index（空输入采用并展示现有脚本默认文件名）。执行摘要说明会读取这些来源、最多读取 128 MiB 原文，不联网或写文件。底层检查复算双版清洗输出并核对 manifest/索引，不打印正文。
- `已实现` `/knowledge-plan` 只调用 `scripts/plan_knowledge_extraction.py`；逐项收集 verified AI bundle、tokenizer、调用者声明的 model ID 与字符/context/output/safety/message/call 上限，允许覆盖 source/edition manifest，所有整数均校验为正数且调用上限不得超过 100。执行摘要说明它会本地读取 bundle 原文，但不读取凭据、不联网、不创建候选/文件；同时明确模型 ID、匹配关系、endpoint 及费用仍未验证。它只是可选参数输入并运行既有离线预检，不自动推断实际项目或模型参数。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_source_manifest tests.test_source_editions tests.test_knowledge_extraction_plan -q`：73 项通过；覆盖菜单路由、固定 argv、Unicode/空格路径、确认/取消/中断、预算输入拒绝及底层来源哈希/双版本/知识预算契约。`py_compile`、预算预检 CLI `--help`、来源版本 validator `--help` 与 `git diff --check` 通过。未运行真实 bundle 预算预检，因为缺少已匹配 tokenizer/context 等输入。
- 没有对任何真实书籍根目录执行校验；上述数据契约用例使用合成 fixture。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_pipeline_contracts -q`：177 项通过，包含工作区 API profile 清理/标识/HTTP 调整的现有定向回归；没有连接 Provider，也没有读取真实 profile。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：874 项运行、5 项因 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：仓库 loopback mock E2E 7 项通过、退出码 0。E2E 输出的内容拦截与段落数异常属于预期负向用例。
- `已验证` `.venv\Scripts\python.exe run_translator.py --help`、新增 Python 文件 `py_compile`、`.venv\Scripts\python.exe -m pip check` 和 `git diff --check` 通过。本机 Windows Python 3.14.7 交互终端实测方向键、Enter、中文菜单、`/help`、`/status` 与正常退出；没有实际运行 `/api`，以免覆盖现存用户配置。该交互检查不代替 Ubuntu CI、窄窗口或人工取消/恢复验收。
- 此较早增量记录写入时，公网 HTTP 尚无交互确认；该状态已由[逐端点运行时授权记录](#2026-11-22-公网-http-逐端点运行时授权)取代。本轮没有访问公网 HTTP endpoint 或外发任何内容。
- 续接信息见[统一 CLI 检查点](2026-11-22-unified-cli.md)。本轮启动前已有的 API 池、Provider 测试及多份计划文档修改均保留；受保护的未跟踪 freshness JSON 未读取或改动。

## 2026-11-22 路线图与专题文档一致性复核

- `已验证` 本次文档复核基线为分支 `codex/translation-workflow-audit-20261117`、HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1`；跟踪文件无未提交修改，唯一未跟踪的受保护 JSON 未读取或更改。本次未运行代码测试、真实 Provider、Notion 或书籍数据验证。
- `已验证` 对照当前项目现状、路线图、端到端工作包及来源专题发现，来源专题一处符合度表和元数据契约仍把 M0–M4 描述为“未实现/计划”，另一处 88 话待办仍要求人工重复检查已由 AI/工具审阅并绑定回执的结构项。已将它们改为当前状态，并保留语义保真、阅读器呈现、真实 Provider、审核效果及 Notion 等仍未验收的边界。
- `经验` 文档更新应先对照最新状态页与带日期的实现/验证记录，再调整专题文档的局部结论；哈希/结构检查和历史测试不能被扩大解释为语义质量或真实服务验收。细节入口见[项目现状](project-status.md#2026-11-22-当前路线图复核基线)、[路线图](roadmap.md#2026-11-22-综合路线图定位)和[来源方案](../../source-ingestion-and-publication-plan.md)。

## 2026-11-22 提交 e1e3a72 与 PR 复核

- `已验证` 本轮代码与测试修复已提交为 `e1e3a72`（`Harden review routing and metadata EPUB inputs`）；最终审计记录和文档状态更新提交为 `f0a4829`（`Record final audit verification`）。两个提交均已推送到 `codex/translation-workflow-audit-20261117`。
- `已验证` 提交前本地 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 862 项运行、5 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py` 为 loopback mock E2E 7 项通过。`pip check`、相关源码 `py_compile`、活动 Markdown 本地文件链接目标检查和 `git diff --check` 均通过。
- `已验证` GitHub Actions run `44975447891` 对 `e1e3a72`、run `44975913978` 对 `f0a4829` 的 Ubuntu/Windows Python 3.14 jobs 均成功；CI 仍只覆盖依赖、单元测试和 loopback mock E2E，不证明真实 Provider、翻译语义、EPUB 阅读器兼容性或部署。
- `已验证` PR #71 当前为 `OPEN`、`MERGEABLE`、`mergeStateStatus=CLEAN`，没有正式 review approval，因此未自动合并。CodeRabbit 检查为 `SKIPPED`。
- 唯一未跟踪文件 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 是既有受保护用户数据，本轮未读取、修改、暂存或提交。

## 2026-11-22 提交后验证与 PR 状态

- `已验证` `183c3fe` 提交 M0–M4 元数据翻译实现、测试和主体文档；`18e8387` 修正 Windows hosted runner 短路径与长路径的测试断言；`f35817c` 补记提交后验证与 PR 状态。三个提交均已推送到 `codex/translation-workflow-audit-20261117` 与 PR #71。
- `已验证` `18e8387` 代码提交对应的本地 `.venv\Scripts\python.exe -m unittest tests.test_metadata_translation tests.test_epub_builder -q` 为 65 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 856 项运行、5 项 Windows 能力跳过、0 失败（110.695 秒）。新增/相关 Python 源码 `compileall` 和该提交的 `git diff --check` 通过。
- `已验证` GitHub Actions run `44970830144` 对代码提交 `18e8387` 的 Ubuntu/Windows Python 3.14 job 均通过；run `44971559503` 对后续文档提交 `f35817c` 的两个 job 也均通过。workflow 执行依赖安装、`pip check`、完整单测和 loopback mock E2E；这些结果不验证真实 Provider、翻译语义或部署。
- `已验证` 在 run `44971559503` 完成后的 PR #71 状态为 `OPEN`、`MERGEABLE`；当时 `reviewDecision` 为空且未合并。没有正式 review approval，因此没有自动合并。CodeRabbit 状态为 `SKIPPED`。
- `已验证` `f35817c` 提交后的工作树没有已跟踪改动。唯一未跟踪项 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 是受保护的既有用户数据，本次未读取、暂存、修改或提交。
- 本地 loopback mock E2E 的 7 项通过记录见下方元数据阶段最终验证；当前代码对应 hosted run `44970830144`，文档交付对应 run `44971559503`。

## 2026-11-22 K5 输入复核与当前阻塞

- `已验证` 当前工作树只读复核了试点来源：`.venv\Scripts\python.exe scripts\validate_source_manifest.py --root projects\祝福のネトラレラ\SourceArchive --manifest source_manifest.json` 为 356/356 文件通过；同命令将 manifest 换为 `source_editions_manifest.json` 后为 532/532 文件通过。
- `已验证` `.venv\Scripts\python.exe scripts\validate_source_editions.py --source-root projects\祝福のネトラレラ\SourceArchive --catalog source_catalog.raw-html-2026-11-17.json --human-root '..\祝福のネトラレラ(祝福的寝取系女主)\生肉' --ai-root projects\祝福のネトラレラ\RAWs_AI --manifest source_manifest.json --edition-manifest source_editions_manifest.json` 返回 `verified`、88 话；AI/人读版分别为 774,253/799,293 bytes。
- `已验证` 通过 `book_bundles.load_verified_ai_book_bundle` 复核当前 AI bundle 时，必须传入 bundle 绑定的 `source_checkpoint.raw-html-refresh-2026-11-17.json`。本轮摘要为 88 话、bundle-set SHA-256 `434b86a037c0c4f9f31a8a85b3ac482504758f63134015efae52ee9b2653f22f`、AI bundle SHA-256 `173666f05cb172cca71d751c161db91e33496409fac78e626356fc8623069bb0`。误传默认 `source_checkpoint.json` 会得到 `Book bundle requires a complete current checkpoint for the catalog.`；这是 checkpoint 参数不匹配，不是 bundle 过期证据。
- `已验证` `.venv\Scripts\python.exe scripts\run_kakuyomu_workflow.py --source-root projects\祝福のネトラレラ\SourceArchive --catalog source_catalog.raw-html-2026-11-17.json --translation-root '..\祝福のネトラレラ(祝福的寝取系女主)\熟肉' --ai-edition-root projects\祝福のネトラレラ\RAWs_AI --edition-manifest source_editions_manifest.json --plan-only` 返回 `ready_for_review`、88/88 来源、0 issue，plan SHA-256 `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`，`network_requests=0`、`provider_calls=0`、`filesystem_writes=0`、`source_text_included=false`。完整预览含逐话映射元数据，因此此处仅记录摘要，不复制预览内容。
- `已验证` 当前试点 `Knowledge/` 根目录缺少全书 `Glossary_reviewed.json`、`STORY_SUMMARY_reviewed.json` 及候选完整组；`Workflow/Runs/` 不存在。`Workflow/Approvals/` 有结构审阅回执，不代表 reviewed 知识已发布。
- `已验证` K5 定向验证共 131 项通过：`.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_unit tests.test_knowledge_ai_review tests.test_story_summary_review -q` 为 84 项（4.094 秒）；`.venv\Scripts\python.exe -m unittest tests.test_knowledge_review tests.test_knowledge_provenance_audit tests.test_kakuyomu_workflow -q` 为 47 项（3.764 秒）。覆盖预算、抽取、证据/概要审核、知识发布与 Kakuyomu 编排门禁；均为本地/合成输入，未对试点正文调用 Provider，也不证明真实知识内容正确。
- `已验证` 当前 checkout `.venv\Scripts\python.exe scripts\run_unit_tests.py`：856 项运行、5 项 Windows 能力跳过、0 失败（105.302 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过、退出码 0（221.290 秒，既有验证记录）。E2E runner 自动关闭 mock server；这些结果不验证真实 Provider、语义质量或试点产物。
- `未验证` 在仓库和 `D:\OWN\Programming\AI\TranslatorAI` 范围内未发现 `tokenizer.json`。`PROVIDER_DATA_POLICY`、`PROOFREAD_MODEL`、JOJO/JYQF endpoint 与 key 环境变量在 Process/User/Machine 三个作用域均不存在；根 `.env` 存在且会由 `Config.load_config()` 读取，但本轮未读取其内容。`api_pool_store.default_profile_path()` 使用 `%LOCALAPPDATA%\TranslatorAI\api-pool.json`；截至本轮该路径存在，但未读取其内容；`%APPDATA%\TranslatorAI\api-pool.json` 不存在。Credential Manager 未检查。因此活动 route、模型、allowlist、模型匹配 tokenizer/context/template 和预算均不能确认；未调用真实 Provider。
- `已验证` 源码复核发现 `pipeline.validate_provider_configuration()` 会对远程 route 调用 `get_api_key()` 检查凭据，不是无密钥状态探针；本仓库未找到独立的脱敏 Provider readiness CLI。本轮没有调用该校验函数，避免触及本地凭据。
- 续接：配置所有者需提供不含密钥的目标模型 ID、匹配 tokenizer 的本地路径及来源、context/output/message/safety/call 上限和费用预算，并在本机确认 route 与知识抽取所需 allowlist。此后先运行 `scripts/plan_knowledge_extraction.py` 只读预检；预算通过后依次生成候选、执行逐证据审核、用现有发布器创建 reviewed glossary/summary，再运行第 1 话受控试译。不得用未匹配 tokenizer 或旧式知识文件绕过这些门禁。
- `已验证` 2026-11-22 后续只读复核了已存在的 2026-11-19 翻译计划、2026-11-21 Codex 结构审阅和对应本地回执：计划覆盖 88 话，SHA-256 `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`；结构审阅 SHA-256 `92a37df05a2fe6187b4304b79e6620ff8e28794e457700e2c5bb8f345f0e52b8`；v2 回执中的 `review_sha256` 与审阅文件一致。领域校验返回 `verified`。这只证明当前计划、索引、结构审阅与回执的 lineage/哈希一致，不认证 reviewer 身份，也不证明人工语义审核或真实服务验收已经完成；本次没有生成或批准新文件。
- `未验证` 本次将 tokenizer 文件搜索限制在 `D:\OWN\Programming\AI\TranslatorAI` 树；未命中 `tokenizer.json`。常见 Hugging Face 与 ModelScope 用户缓存目录当前不存在。此检查不代表扫描了其他磁盘或任意自定义模型目录，不能据此认定机器上绝无 tokenizer。
- `已验证` CLI 计划保存/审核模板/回执胶水的定向回归 `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_kakuyomu_translation_plan tests.test_translation_plan_approval -q` 为 78 项运行、1 项因 Windows 符号链接能力跳过、0 失败；最新完整非 E2E 回归 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 914 项运行、6 项 Windows 能力跳过、0 失败（114.722 秒）。CLI 与相关脚本编译、帮助入口、实际逐行 `/help`/`/quit`、`pip check`、相关 Markdown 本地链接和 `git diff --check` 通过。此次仅改 CLI 胶水，未重跑 mock E2E；此前 7 项 loopback mock E2E 不证明真实 Provider、译文质量或部署。

## 2026-11-22 元数据翻译 M4 freshness 与 EPUB 消费

- `部分实现` `verify_metadata_translation_plan_freshness(..., allow_field_drift=True)` 仍从当前 verified catalog/manifest 完整构造字段清单，但逐 field ID 返回 `current`、`stale`、`source_removed` 或 `unplanned`，并对当前字段输出不含原值的 source version ID 与 source SHA。默认 `allow_field_drift=False` 维持 M1/M2/M3 全计划严格门禁；只有 metadata-aware consumer 可逐字段判断。
- 新增 `metadata_translation_epub.py` 与 `scripts/build_epub_candidate_with_metadata.py`。入口读取项目 `Workflow/Plans/` 下的 plan/candidate/review 和 `Metadata/` 下的 approved artifact，先按 artifact 原批准 snapshot 重验其内部 plan/candidate/review/rubric lineage，再重验当前每个源字段。
- 构建时只将当前 `work.title` 和本次 EPUB catalog 所选 episode 的已批准标题写入临时 catalog 副本；要求 EPUB catalog 的 `work_id` 与 artifact 一致、`language` 等于 artifact 目标 locale，且每个选中字段状态为 `current`、source SHA 与已批准值一致。无关字段变化不会使所选字段失效；变更/移除的所选源字段会在 Pandoc 启动前阻断。对每话，builder 先校验原译文 Markdown 的 H1 等于来源标题，再只在传给 Pandoc 的临时章节快照中替换为已批准译名。作者、identifier 等结构值、原 catalog 和原 Markdown 均保持原字节不变；临时输入在构建结束后清理。
- EPUB `build.json` 新增 `metadata_translation` lineage，绑定 artifact、plan、candidate、review、rubric、artifact 批准 snapshot、当前 source snapshot，以及每个实际消费字段的当前 version ID/SHA。章节记录中的 `content_sha256`/`content_bytes` 描述原始译文 Markdown；`pandoc_content_sha256`/`pandoc_content_bytes` 描述含译名 H1 的 Pandoc 输入快照。普通 `scripts/build_epub_candidate.py` 不变；metadata-aware 新入口命令格式如下：

  ```powershell
  .venv\Scripts\python.exe scripts\build_epub_candidate_with_metadata.py `
    --input-root <translation-root> --epub-catalog <catalog.json> `
    --source-root <SourceArchive> --source-manifest source_manifest.json `
    --metadata-source-catalog <raw-catalog.json> `
    --metadata-plan <Workflow\Plans\plan.json> `
    --metadata-candidate <candidate.json> --metadata-review <review.json> `
    --metadata-artifact <approved.json> --output-root <EPUB> `
    --max-chapter-bytes 16777216 --max-total-bytes 1073741824 `
    --max-output-bytes 1073741824
  ```

- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_metadata_translation tests.test_epub_builder -q`：65 项通过。覆盖单字段变更只标 stale、其他字段保持 current、snapshot 变化但消费字段不变时允许构建、选中字段 stale 时不调用 builder、approved title overlay、locale/work ID、临时 catalog 清理/不改原 catalog，以及 Pandoc 构建 sidecar per-field lineage 和畸形 provenance 拒绝。`test_epub_candidate_integration_revalidates_and_uses_temporary_catalog` 通过 `publish_metadata_translation_artifact` 的 create-only 入口生成批准 artifact，再交给 EPUB consumer 读取，验证 M3 到 M4 的本地集成链；输入和 source freshness 均为合成夹具。具体 `py_compile`、CLI `--help`、全量回归及 Markdown 链接结果以本节最终验证补记为准。
- 局限：字段级比较目前只服务于 EPUB metadata consumer；M1/M2/M3 生成、审核和正式 artifact 写入仍要求完整计划 freshness，来源变化后需要用新计划/候选/审核重新批准。没有通用下游 freshness registry，也未连接 Notion/UI。结构性作者字段没有现成已批准译名，因此保持 catalog 提供值。测试使用合成 metadata；没有真实 EPUB metadata artifact、试点译文、EPUBCheck 或阅读器验收。

## 2026-11-22 审核路由、章节知识与 EPUB 标题复核

- `已实现` AI 终审和返工入口将本次实际指定的模型 ID 交给路由 preflight；显式返工 override 只验证实际选中的 route、`source_text`/`translation_text` 授权和凭据，不被无关的默认 `PROOFREAD_MODEL` 配置阻断。审校/返工 `UnifiedAgent` 禁止 provider fallback，避免调用失败后实际 endpoint/model 与审核回执绑定的路由指纹不一致。普通翻译 agent 的既有 fallback 行为不变。
- `已实现` 翻译运行加载当前章节 glossary 时，使用显式 chapter-local coverage 模式解析 reviewed bundle；该模式要求 `selected_chapter` 覆盖、配置/纳入章节数均为 1 且仅有一个来源文件，并继续校验 provenance、当前来源版本及 book bundle 身份。常规 RAG 的全书覆盖要求不变。
- `已实现` metadata-aware EPUB 将批准 episode title 同步应用到 Pandoc 临时章节 H1。输入 H1 仍须与当前来源标题一致；sidecar 分别记录原始 Markdown 和 Pandoc 实际输入快照的字节数与 SHA-256。
- `已验证` 定向测试：provider routing、chapter knowledge loader 与 reviewed glossary 53 项通过；EPUB builder 和 metadata translation 67 项通过。完整单测 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 862 项运行、5 项 Windows 能力跳过、0 失败；loopback mock E2E `.venv\Scripts\python.exe tests\run_tests.py` 为 7 项通过、退出码 0。`.venv\Scripts\python.exe -m pip check`、相关源码 `py_compile`、活动 Markdown（排除历史 `.agents/`）31 份的本地文件链接目标检查与 `git diff --check` 均通过。以上测试不调用真实 Provider，也不使用真实试点批准 artifact 或译文。
- `未验证` 真实 reviewer/rework route、数据授权及凭据状态未读取或调用；真实试点译名、EPUB 输出和阅读器兼容性未验收。K5 与 M1–M4 的真实运行门槛仍按[项目现状](project-status.md)所列条件执行。

## 2026-11-22 元数据翻译阶段最终验证

- `已验证` 当前工作树 `.venv\Scripts\python.exe -m unittest tests.test_metadata_translation tests.test_epub_builder -q`：65 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：856 项运行、5 项 Windows 能力跳过、0 失败（108.827 秒）。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过（233.623 秒，退出码 0）。测试输出中的 content-filter、段落对齐和模拟失败日志属于负向夹具；runner 汇总 `OK`。
- `已验证` `.venv\Scripts\python.exe -m py_compile metadata_translation_freshness.py metadata_translation_epub.py epub_builder.py scripts\build_epub_candidate_with_metadata.py tests\test_metadata_translation.py tests\test_epub_builder.py`、`scripts\build_epub_candidate_with_metadata.py --help`、`git diff --check` 均通过。8 份改动 Markdown 的相对链接目标存在性检查通过。
- 所有测试仅验证当前代码及 synthetic/loopback fixtures；未调用真实 Provider、未读取试点 `Metadata/`/candidate/review/译文或受保护 freshness JSON，也未构建真实试点 EPUB。Notion/UI、真实语义/阅读器验收和受控试译未完成。

## 2026-11-22 元数据翻译 M3 本地批准 artifact

- 路径依据：[`source-ingestion-and-publication-plan.md`](../../source-ingestion-and-publication-plan.md#目标目录与版本约束)已将项目内 `<project>/Metadata/` 记录为元数据默认目录；本试点该目录存在，本轮只检查目录存在性，未列出或读取内容。此前 M3 表格称正式路径未定，现已按该已有默认布局调整。
- `部分实现` 新增 `metadata_translation_publication.py` 与 `scripts/publish_metadata_translation.py`。入口同时验证 plan、candidate、M2 schema v2 review、reviewed source snapshot 与当前 catalog/manifest freshness；只有所有有源译文项均通过时才可写入。artifact 保留完整 plan 顺序、稳定实体/字段 ID、源版本/摘要、日中值、逐字段 `approved` 或 `missing_source` 状态、候选 provenance 和 plan/candidate/review/rubric/source 摘要。
- 输出固定进入计划所属项目已存在的 `Metadata/`；文件名必须是简单 JSON 文件名，写入 create-only，同字节重跑复用，不同内容冲突拒绝覆盖。artifact 内容确定化，不以运行时当前时钟制造重复版本。source catalog 中非语言 ID/URL/作者/计数等仍是其来源的权威字段并由 catalog 摘要绑定，本 artifact 不改写 catalog。M3 阶段将缺源项保留为显式状态，不定义消费者展示方式；后续 EPUB 消费边界见本文件上方 M4 记录，Notion 尚未接入。
- CLI 示例：`.venv\\Scripts\\python.exe scripts\\publish_metadata_translation.py --plan <Workflow\\Plans\\plan.json> --candidate <candidate.json> --review <approved-review.json> --source-root <SourceArchive> --catalog <catalog.json> --artifact-name <metadata-v1.json>`。stdout 只输出 artifact/source 摘要和覆盖计数，不输出字段值；命令不加载 Provider 配置、不请求外部服务。
- `已验证` `.venv\\Scripts\\python.exe -m unittest tests.test_metadata_translation -q`：36 项通过，覆盖全字段/缺源呈现、M2 未通过阻断、current source 绑定、摘要与数据篡改校验、Metadata 路径写入、幂等重跑及冲突不覆盖。完整回归与静态/文档检查见本节最终验证补记。
- 局限：未使用真实试点 candidate/review 或生成正式译文；未验证用户现场的 `Metadata/` 内容/冲突；reviewer 身份仍未认证。Notion/EPUB/UI 没有消费接线；目录或缺源字段的读者展示策略、字段级 freshness 传播仍待 M4。此阶段实现 artifact contract 和本地正式读取验证函数，不代表下游消费者或真实语义质量验收。

## 2026-11-22 元数据翻译 M2 结构化语义审核规则

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `006b1c5cf4b32b49a4b74cbf1e096be60b95e39c`；保留既有混合工作树和受保护未跟踪 freshness JSON，未暂存、提交、重置或清理。未读取 freshness JSON、`.env`、Provider profile/key、试点 metadata 值或章节正文。
- `部分实现` `metadata_translation_review.py` 将人工审核模板/回执升级到 schema v2，并绑定 `metadata-translation-semantic-v1`。每个候选字段必须逐项判断：原意/事实/语气保真、信息完整、适用术语、中文自然度、本地化表达；每项都要求理由。模板携带且校验固定规则说明，回执保存逐项判断与派生结果。
- 结果由检查自动导出：忠实度/完整性/自然度失败或术语冲突会拒绝该字段；任一维度不确定、或因当前候选 schema 没有独立注释字段而需要注释时会升级；只有全部适用项通过才批准。任何非批准字段使整份报告 `needs_resolution`。审核者不能通过手填聚合 `approved` 覆盖失败或不确定检查。
- 旧 schema v1 模板不会被迁改或覆盖，当前 finalize 入口只接受 v2；需要重新审核时创建新的模板与回执文件名。该变更不读取或改写真实候选/审核数据，也不创建正式 metadata artifact。
- 规则来源是[端到端目标中的本地化与注释规则](../../end-to-end-workflow-target.md#元数据翻译与本地化交付契约2026-11-22)及“信、达、雅/忠实完整硬门槛”。回执是人工声明：审核者身份未认证，术语参考未绑定一个已审核知识快照；它不等于 AI 审核、独立质量证明或获准样本验收。需要独立注释的字段暂时升级，不能塞进单一译文字段后冒充已经记录注释。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_metadata_translation -v`：33 项通过，覆盖规则说明不可改、模板全项覆盖/理由、通过/失败/不确定/注释升级、自动派生结果、结果篡改拒绝和 CLI 往返。完整测试及静态检查见本节最终验证补记。

## 2026-11-22 元数据翻译 M1 Provider 执行器合成验证

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `006b1c5cf4b32b49a4b74cbf1e096be60b95e39c`。保留混合未提交工作树和受保护的 freshness JSON；未暂存、提交、重置或清理。未读取该 JSON、`.env`、API profile/key、试点元数据值或章节正文。只检查存在性：仓库根 `.env` 存在；本轮所查 Process 环境中的 `PROVIDER_DATA_POLICY`、模型、JOJO/JYQF endpoint/key、API pool 与 fallback 变量均不存在。未检查 User/Machine 环境，不能据此判断 `.env` 或其他 scope 是否含有效配置。
- `部分实现` `metadata_translation_generation.py` 现在可在内存中构建预算摘要及同一套 request batches；新增 `metadata_translation_executor.py` 和 `scripts/generate_metadata_translation_candidate.py`。默认命令只做来源 freshness/tokenizer/预算预检，不加载 Provider 配置；显式 `--execute` 才按必填 `--model-id` 调用现有 `get_primary_provider_route`，复检 `source_text` 授权，并以 `max_retries=0` 创建 OpenAI-compatible client。这里是单次命令显式选模，不是新增持久化 metadata Translator role，也不默认借用 `INITIAL_MODEL`。
- 执行器在每批请求前重验 source snapshot；请求前 create-only 写入内容无关的 intent，响应必须是严格 JSON，且对该批字段 ID 完整、唯一、无额外项。合格结果写入 create-only checkpoint；相同 run 的并发会被文件锁拒绝，已有 checkpoint 可恢复复用。只有所有批次完整且来源仍新鲜才创建 `review_pending` candidate，并保存不含来源值/译文的 run receipt。checkpoint 会在本地 `Workflow/Plans/` 保存译文，按项目数据策略保护。
- 恢复边界：intent 存在而 checkpoint 不存在代表请求可能已经发送/计费，重跑不会自动重发；当前没有自动消歧或清除 intent 的命令，必须保留现场并由后续人工核对服务端记录、制定显式恢复处置。Provider 结果格式错误、截断、内容拦截或异常中断同样会留下 intent。成本只按调用方单价/tokenizer 估算，`max_tokens` 和零 SDK retry 限制请求，但 `provider_cost_cap_enforced=false`；渠道协议、真实用量和账单仍未知。
- CLI 示例：`.venv\Scripts\python.exe scripts\generate_metadata_translation_candidate.py --help`。计划模式所需预算参数与 `scripts/plan_metadata_translation_generation.py` 相同；执行另需 `--execute --candidate-name <filename>`。stdout 仅给出模型/Provider 标识、run/candidate 摘要、调用计数和状态，不打印字段值、译文或服务端异常正文。执行不会发布或批准 candidate。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_metadata_translation -q`：31 项通过，覆盖默认不加载 Provider、合成批次调用、严格 field coverage、source recheck、create-only checkpoint/receipt/candidate、同参数恢复零新增调用、ambiguous intent 不重发和并发锁。最终完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：847 项运行、5 项跳过、0 失败（103.462 秒）。`py_compile`、新 CLI `--help` 通过。验证仅用合成来源/tokenizer/provider stub；未执行 loopback E2E、未读取真实配置、未发出外网请求。
- `未验证` 真实 103 字段试点未运行；metadata role、实际 endpoint/model、runtime allowlist/凭据、匹配 tokenizer/context/template 和可接受费用仍待配置所有者确认。显式执行能力不表示当前可以执行真实调用，也不代替语义审核或用户验收。
- 下一步：先检查当前 runtime route 和 `source_text` allowlist 的非秘密状态，并取得可验证匹配的 tokenizer/context/template 及费用上限；再用小批受控 Provider 试验，人工核对成本/内容/失败恢复。M2 语义审核规则、M3 正式 metadata 目标路径和 consumer contract、M4 字段级 freshness/EPUB/Notion 消费仍待推进。

## 2026-11-22 元数据翻译 M1 离线生成预算预检

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `006b1c5cf4b32b49a4b74cbf1e096be60b95e39c`；保留混合未提交工作树和受保护的 freshness JSON。本增量仅修改 metadata 预算预检、对应测试及状态/路线图/交接文档；未暂存、提交或清理。未读取受保护 JSON、`.env`、API profile/key 或书籍正文。
- `已实现` `metadata_translation_generation.py` 与 `scripts/plan_metadata_translation_generation.py` 提供无 Provider 的 M1 请求规划：先复核计划与当前 catalog、manifest 和作品/话目来源字段，再使用现有 `knowledge_batching.py` 的 tokenizer 加载、消息 token 计数、分批器和调用上限。预检只处理 M0 计划已列出的作品/章节/话目元数据字段，不读取章节正文；摘要绑定 plan/catalog/manifest/tokenizer/prompt SHA，并输出批次数、输入 token、每批最大输出预留及按调用方输入/输出单价估算的费用。
- 运行时不加载 `Config`、不读凭据、不联网、不创建 Provider client、不写候选或报告文件；stdout 不含来源值/译文。模型 ID、context、tokenizer、消息开销和单价都由调用方提供，model/tokenizer/endpoint/template 是否匹配未经验证。费用是声明参数下的预估，不是服务商端强制额度；服务端重试、缓存和未计入的协议开销可能改变实际费用。报告状态 `ready_for_operator_review` 只表示预检参数和本地输入通过，不表示可以安全调用模型。
- CLI 参数可由 `.venv\Scripts\python.exe scripts\plan_metadata_translation_generation.py --help` 查看。必需输入包括 `--plan`、`--source-root`、`--catalog`、`--tokenizer-json`、`--model-id`、context/output/safety/message token 参数、输入/输出每百万 token 单价和 `--max-estimated-cost`；`--max-provider-calls` 默认 100。拒绝过期来源、无效/超大数值、不可容纳单字段的预算、批次超限或估算费用超过调用方额度。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_metadata_translation -q`：26 项通过，覆盖 M0–M2 既有契约以及 M1 分批、调用上限、费用拒绝、当前来源绑定、报告不含字段值、零 Provider 调用/文件写入与 CLI 日志边界。`.venv\Scripts\python.exe scripts\run_unit_tests.py`：842 项运行、5 项跳过、0 失败（109.852 秒）。`py_compile`、CLI `--help`、六份改动 Markdown 的本地链接目标检查与 `git diff --check` 通过。未重跑 loopback E2E，预算规划器不接入翻译流水线且没有 Provider 执行路径。
- `未验证` 未对真实 103 字段试点运行预算预检：当前工作树尚无本轮确认的 metadata Translator role、活动 route/allowlist、与目标模型匹配的 tokenizer/context/template 或费用参数；没有读私密配置或执行 Provider 请求。即使预检未来通过，也不能代替调用执行器的响应契约、checkpoint/重试幂等和并发互斥设计。
- 下一步依赖：由配置所有者确认不含密钥的 role/model、route/allowlist 状态、可证明匹配的 tokenizer/context/template 与可接受调用/费用额度；然后以当前 source-bound plan 运行只摘要预检。实际生成执行器仍需 fail-closed 授权预检、严格 JSON/逐字段覆盖响应校验、每批 create-only checkpoint、并发保护和中断恢复测试。M2 语义标准/升级处置和 M3 正式双语 artifact 目标路径/consumer contract 仍未确定；路径与展示策略需在发布实现前由产品所有者确认。

## 2026-11-22 元数据翻译 M2 人工逐字段审核基线

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `006b1c5cf4b32b49a4b74cbf1e096be60b95e39c`；保留原混合工作树及受保护的未跟踪 freshness 索引。本增量只新增审核模块/CLI/测试，并更新阶段状态；未暂存、提交或清理。
- `部分实现` 新增 `metadata_translation_review.py`、`metadata_translation_freshness.py` 与 `scripts/review_metadata_translation_candidate.py`。模板逐字段绑定 plan/candidate/source/translation 摘要；模板生成和回执固化均重验当前 schema v3 catalog、manifest 最新作品 metadata、全部 episode metadata 字节/版本及 catalog 对应标题/顺序。回执带 catalog/manifest SHA；固化前再核一次，期间来源改变则拒绝。审核者声明和 UTC 时间、每项理由为 finalize 必填。完整 `approved` 决定生成 `approved` 状态报告；存在 `rejected`/`escalated` 时生成 `needs_resolution`；不自动发布。模板和报告均在既有 `Workflow/Plans/` create-only 保存，同字节重跑复用。
- CLI 示例：`.venv\Scripts\python.exe scripts\review_metadata_translation_candidate.py --plan <Workflow\\Plans\\plan.json> --candidate <candidate.json> --source-root <SourceArchive> --catalog <catalog.json> --create-template <review.json>`；审核者填写模板后运行 `.venv\Scripts\python.exe scripts\review_metadata_translation_candidate.py --plan <Workflow\\Plans\\plan.json> --candidate <candidate.json> --source-root <SourceArchive> --catalog <catalog.json> --review-template <review.json> --report-name <receipt.json>`。拒绝/升级是成功生成的处置报告，不是通过；stdout 只输出路径、摘要与计数。
- 安全/语义边界：reviewer ID 是调用方声明而非认证；`approved` 只汇总声明的逐字段决定，不是独立质量证明。source snapshot 是本地未签名证据；M3 消费者必须将报告内 catalog/manifest SHA 与当时 verified source 比较，不能只调用结构 verifier。M2 仍未实现专名/术语、事实/遗漏及本地化语义标准或 AI 审核。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_metadata_translation -v`：22 项通过，覆盖 M0/M1 回归及 M2 模板绑定、全通过/拒绝/升级/pending、作品/章节/话目来源更新拒绝、非字符串决定、缺理由、报告篡改、CLI 日志脱敏和 create-only 幂等。完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：838 项运行、5 项因 Windows 能力限制跳过、0 失败（103.204 秒）。相关 Python 文件 `py_compile`、CLI `--help`、`git diff --check` 与 Markdown 本地链接检查通过。
- `已验证` 当前试点本地 inventory 的 freshness 复核：plan SHA `b7b614920eb50cdbbe12697b531b7700d64c5a54605e1b8b86d79e1891a8d665`，状态 `current`，字段数 103；current catalog SHA `b6d6102ba44a41a7ee58b867380d2d226f8557d37c8d7be67d64f592ef293e38`，manifest SHA `a8e8355895e6ae6315a2fefd9e044b0e690bd5bbcda8f47576da10d79e5d810a`。只输出摘要、未打印作品字段。该检查只验证来源仍匹配，不表示候选译文或审核报告存在。
- `未验证` 未重跑 loopback mock E2E：M2 仅增加独立离线 metadata 模板/回执契约，既有 E2E 不覆盖它；前一阶段 7 项 mock E2E 结果只作为旧 checkout 的历史证据，不外推为本阶段验证。该回执不触发 Provider、配置读取或发布。
- 后续依赖：补齐语义审核规则/获准 reviewer role 与适用时的 Provider route/tokenizer/预算；实现能对照当前 live source 的过期检测；然后再确定 M3 正式双语 artifact 与 consumer contract。完整交付/验收/风险见[元数据实施工作包](../../end-to-end-workflow-target.md#元数据实施工作包m0m4)。

## 2026-11-22 元数据翻译 M1 候选导入契约

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `006b1c5cf4b32b49a4b74cbf1e096be60b95e39c`；工作树保留既有混合文档修改和受保护 freshness 索引。本增量改 metadata 模块/CLI/测试与状态文档，并仅为全量测试中观察到的 Windows spawn/子进程启动时序，将两个锁测试 ready 等待及一个拒绝路径 CLI 子进程 timeout 从 10/15 秒放宽至 30 秒；行为断言未变。未暂存或提交。
- `部分实现` `metadata_translation.py` 增加双语 candidate schema：完整覆盖计划中所有非空来源字段；每条记录绑定 field ID、实体、来源版本、源值/摘要和译文/摘要，候选整体绑定 plan SHA，并保持 `review_pending`。缺失源字段不生成候选项。`provider_export` 的 provider/model/prompt/time 是导入方声明，不是经签名或请求记录认证的事实。
- `已实现` `scripts/import_metadata_translation_candidate.py` 只接受严格 schema v1 JSON 输入，拒绝重复键、非有限数、超限或无效 UTF-8、plan 摘要不符、缺/多/空译文及不合法 provenance；输出限制在现有 `Workflow/Plans/`，create-only；相同字节重跑复用，不同内容冲突时拒绝覆盖。stdout/stderr 不输出来源值或译文，命令不加载配置、不读取 Key、不调用 Provider。
- `已验证` 最终 M1 定向 `.venv\Scripts\python.exe -m unittest tests.test_metadata_translation -v`：14 项通过。覆盖完整字段绑定、缺/多/空译文、来源/译文篡改、声明 provider provenance、同字节幂等、冲突拒绝覆盖、重复 JSON 键、reparse-point 目录拒绝和输出脱敏；其余 7 项覆盖 M0 inventory。最终源码 `py_compile`、CLI `--help`、`git diff --check` 和 7 份相关 Markdown 的本地链接目标均通过。
- `已验证` 最终 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 全量非 E2E：830 项运行、5 项因 Windows 能力限制跳过、0 失败（111.570 秒）。两个子进程锁时序用例与未标记 JSON CLI 拒绝路径的 3 项定向复验也通过。`.venv\Scripts\python.exe tests\run_tests.py`：仓库 loopback mock E2E 7 项通过、退出码 0（922.426 秒）；它验证现有合成主流程，不触发 metadata candidate importer。内容拦截、段落数量异常和模拟写盘失败日志来自预期负向 fixture。
- 此导入器支持把外部准备的译文形成可审核候选，不执行翻译，也不验证其语义质量、来源完整性或模型真实参与；不创建 checkpoint、审核/批准回执、正式 metadata artifact 或下游 freshness。M1 真实生成仍需明确 metadata Translator 绑定并核验活动 Provider/授权、匹配 tokenizer、调用/费用预算；M2–M4 仍按[端到端工作包](../../end-to-end-workflow-target.md#元数据实施工作包m0m4)推进。

## 2026-11-22 元数据翻译 M0 来源盘点

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `006b1c5cf4b32b49a4b74cbf1e096be60b95e39c`。保留既有未提交文档修改和受保护的未跟踪 freshness 索引；本阶段新增 `metadata_translation.py`、`scripts/prepare_metadata_translation.py`、`tests/test_metadata_translation.py`，未暂存或提交。
- `已实现` M0 只读重验现有完整 AI bundle、catalog/checkpoint、SourceArchive manifest、AI/人读双版本，再创建本地 create-only inventory。覆盖作品 `title/catchphrase/introduction/genre/tags`、章节组标题和话标题；工作字段绑定当前 manifest work artifact version，章节标题绑定 catalog SHA，话标题绑定各自 episode metadata version。清单带每字段原文 SHA 和 canonical plan SHA；stdout 仅输出计数/摘要，不输出字段值。无正文、Provider 调用或远端请求。
- `已验证` 试点计划 `projects/祝福のネトラレラ/Workflow/Plans/metadata-translation-plan-2026-11-22.json`：103 字段（作品 12、章 3、话 88），103 待翻译、0 缺源，SHA `b7b614920eb50cdbbe12697b531b7700d64c5a54605e1b8b86d79e1891a8d665`；用当前 verified bundle/manifest 重新生成内存计划后 SHA 完全一致。目录位于 `.gitignore` 忽略的本地项目数据中，不纳入版本控制。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_metadata_translation -v`：7 项通过；覆盖 plan hash/源值篡改、缺失与顺序、重复/不连续 episode、work artifact/manifest SHA、create-only、reparse-point 路径拒绝和 CLI 日志不泄漏。`.venv\Scripts\python.exe scripts\run_unit_tests.py` 全量非 E2E：823 项运行、5 项因 Windows 能力限制跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py` loopback mock E2E：7 项通过（223.223 秒，退出码 0）。E2E 输出中的 content-filter 和段落数量异常来自预期负向 fixture。
- `部分实现` 本阶段不翻译或审核字段，不创建正式双语 metadata，不更新 Notion/EPUB/熟肉显示。Catalog/bundle 当前没有单独的前记、后记、作者的话字段；这些文本未被该 inventory 覆盖。当前 Translator/Reviewer role 到 metadata 字段的配置映射、真实 route/allowlist/预算尚未核验；未读 `.env`、API profile 或凭据。
- 后续 M1–M4 依赖、交付、门禁与回退见[元数据实施工作包](../../end-to-end-workflow-target.md#元数据实施工作包m0m4)。进入真实 M1 调用前，先验证当前实际配置和费用/调用上限；M3 前确定本地正式 metadata artifact 与 consumers 的读取合同。详细断点见[翻译工作流续接交接](2026-11-15-translation-workflow.md#2026-11-22-元数据翻译-m0-断点)。

## 2026-11-21 当前工作树综合自检

- 验证针对起始 HEAD `b0a4f3d24fc5809e133a824ff81d03d7ea773a82` 上的现有工作树修改；本轮未读取 `.env`、API profile、密钥、试点正文/译文或受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json`，未调用真实 Provider 或线上部署。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：816 项运行、5 项因当前 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过（223.972 秒，退出码 0）。E2E 的内容拦截和段落数量异常来自预期负向 fixture。
- `已验证` Python 3.14.7 虚拟环境 `pip check` 无依赖冲突；`pip-audit --path .venv\Lib\site-packages` 未报告已知漏洞。漏洞结果仅覆盖当前安装环境及工具可取得的公告数据，不代表依赖未来不会出现漏洞；`requirements.txt` 仍未锁定版本。
- `已验证` 排除 Git、虚拟环境、项目数据和临时目录后的 Python `compileall`、GitHub Actions workflow YAML 语法解析、3 个新增/更新 CLI 的 `--help`、26 份 Markdown 的 458 个本地链接目标及 `git diff --check` 通过。链接检查只覆盖本地目标，不验证标题锚点。
- `部分实现` Codex Security 标准只读扫描未报告发现；检查范围为 4 个非项目数据源码面，扫描 ID `9e326075-a4ad-459c-8888-e3f2bf1a79f4`。排除项目、凭据配置和受保护文件，且未进行运行中服务/部署扫描，因此不是全仓库或生产安全认证。
- `未验证` 真实 Provider 路由、账号权限、实际 tokenizer/model/context 兼容、外发费用、译文语义质量、人工验收与生产部署。仓库当前交付仍为本地 CLI，合成和 loopback mock 验证不关闭这些门槛。

## 2026-11-21 K5 全书知识抽取预检

- `已实现` 新增 `scripts/plan_knowledge_extraction.py`：不调用 `Config.load_config`，因此不读取 `.env`；通过当前 book-bundle loader 验证 catalog、checkpoint、bundle-set、AI/人读版、章节 map 与文件身份，然后按真实抽取器相同的段落编号、prompt renderer、tokenizer 和 batching 规则输出内容无关预算摘要。
- 输出包含 bundle identity、话数/段落数、输入字符数、tokenizer 摘要、抽取 batch 数、估算输入 token、至少需要的 Provider call 下限及综合调用余量。模型 ID 是调用者声明，不验证 tokenizer 与模型、远端上下文模板或端点；价格未知时 `provider_cost_estimate=null`。该摘要不包含章节路径/正文。
- 预检不读取 Provider key、不创建 Provider client、不发起网络请求、不写文件；它仍需本地读取完整已验证 bundle 正文来计算 batching。bundle、章节 SHA、字符/token/call 预算不一致时失败关闭。全书综合调用数可能大于报告的下限，真实成本也不能由此推断。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_plan tests.test_knowledge_batching tests.test_book_bundles -q`：27 项通过；`.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_unit -q`：41 项通过。测试包含真实合成 bundle loader 集成、正文不进入报告、零写入/零 Provider 调用、章节摘要/覆盖边界、预算溢出及 synthesis 调用预留。`py_compile` 与 CLI `--help` 通过。
- `已验证` 完整单测及 mock E2E 的最新计数、时长和环境检查见[当前工作树综合自检](#2026-11-21-当前工作树综合自检)。E2E 输出中的 content-filter 与段落数量异常是负向 fixture 预期日志；没有调用真实 Provider。
- `未验证` 未对真实试点运行预检：尚无本轮确认的模型匹配 tokenizer/context 参数；这不阻止合成验证，也不代表不能继续静态实施。该工具只降低候选生成前的来源/预算不确定性，不生成候选、不审核语义，也不证明完整覆盖或可执行费用。

## 2026-11-21 K5 全书知识候选语义审核

- `已实现` 新增 `knowledge_ai_review.py` 与 `scripts/review_knowledge_candidates.py`。审核入口重新加载当前 verified AI book bundle、当前 AI 章节 map、候选 glossary、summary/provenance 和逐段 claim evidence；章节/版本/字节/段落 ID 不一致时失败关闭，不信任候选文件单独声明的 bundle 身份。
- `已实现` 审核提示只接收候选及其显式引用段落；严格要求每个候选恰有一个 `approved`、`rejected` 或 `escalated` 决定。`approved` 必须有当前候选证据，越界引用、重复/遗漏决定、未知状态、不完整 JSON 或理由中复述原文均拒绝。文本校验归一化大小写/空白/标点，拒绝短证据整段复现及连续 16 个以上字母/数字字符的原文片段；它不能识别语义改写。审核范围明确是“候选是否被引用证据支持”，不把候选完整性、整书遗漏、独立审核者身份或文学质量当作通过。
- `已实现` 默认 CLI 是只读预检：不调用 `Config.load_config`、不读 Provider key、不联网、不写报告正文；输出只包含 bundle identity、候选/批次/预算计数。显式 `--execute` 才加载 `PROOFREAD_MODEL` 路由并检查 `source_text`、`book_knowledge` 授权，逐批调用并排他保存不复制引用段落正文的 batch checkpoint 和最终审核报告；报告绑定候选哈希、bundle identity、模型/tokenizer/预算和每项决定。已有 checkpoint 可复用，调用中断后从下一批继续。
- `已实现` 复用已有最终报告时重新校验全部匹配 checkpoint、批次输入摘要与 token 计数，并比较报告决定、bundle、候选哈希、provider/model/tokenizer、预算、批次摘要、计数和派生状态；缺失/不匹配 checkpoint 或被改写的报告拒绝复用，不再仅凭 run ID 和候选数返回 `already_reviewed`。这检测并拒绝报告与 checkpoint 不一致，不认证本地文件作者或防止有权修改所有副本的人伪造整套文件。
- `已实现` 审核报告不自动调用 `apply_knowledge_review.py` 或 `story_summary_review.py` 发布器；存在 `rejected`/`escalated` 时报告状态为 `resolution_required`，即使全为 `approved` 也只标记 `all_candidates_approved`，仍需按各知识类型现有回执和人工/批准流程发布。
- `已验证` `tests.test_knowledge_ai_review tests.test_book_bundles tests.test_knowledge_review tests.test_story_summary_review`：73 项通过，含格式变体/连续片段原文引文拒绝及改写最终报告后拒绝复用回归；当前工作树完整非 E2E 与 mock E2E 结果见[综合自检](#2026-11-21-当前工作树综合自检)。相关 `py_compile`、CLI `--help` 与 `git diff --check` 通过。尚未用真实试点候选或 Provider 执行审核。

## 2026-11-21 K5 全书知识 bundle 绑定与审核入口

- 基线：分支 `codex/translation-workflow-audit-20261117`，起始 HEAD `b0a4f3d24fc5809e133a824ff81d03d7ea773a82`。续接依据为三条引用会话、[全书到单话目标方案](../../end-to-end-workflow-target.md)、[当前交接](2026-11-15-translation-workflow.md)及源码；本轮没有生成/读取试点知识、正文、译文、凭据或受保护 freshness JSON，也未调用 Provider/站点、提交或清理工作树。
- `已实现` AI 版来源的镜像原始字节哈希与 manifest 归档版的 `content_sha256` 分开核验：输入 map 校验实际 AI 镜像字节；来源版本仍要求指向当前 `normalized_source`；规范化解码文本哈希、样本前缀和术语段落位置继续逐项核验。概要审核器采用相同边界，避免把合法清洗差异误判为归档正文损坏。
- `已实现` 全书 reviewed glossary 发布要求覆盖计数、当前 AI 章节 map 和 bundle identity 一致；AI 来源发布必须提供输入根与 map。RAG 对全书审核 bundle 再核验章节 map、来源版本、bundle ID/SHA、相对路径和话数；正式项目路径传入当前 `EXPECTED_BOOK_BUNDLE` 并开启完整覆盖门禁。map 缺失、计数类型/范围错误、bundle 不匹配或路径不安全时失败关闭。
- `已实现` `scripts/apply_knowledge_review.py` 的全书 CLI 现在要求 catalog、完整 checkpoint、bundle-set、AI/人读根等路径，并直接调用 `load_verified_ai_book_bundle`；输入 map 与 expected identity 从 loader 的 verified 结果导出，不接受调用者手写它们。局部章节审核可传当前 bundle 参数但不打开 `--require-full-book-coverage`。该入口仍消费已存在的候选和显式回执，不调用 AI reviewer，也不认证 reviewer 声明。
- `已验证` 定向命令 `.venv\Scripts\python.exe -m unittest tests.test_knowledge_review tests.test_knowledge_provenance_audit tests.test_story_summary_review tests.test_rag_engine_unit tests.test_pipeline_contracts -q`：240 项通过。新负向回归覆盖 AI 输入映射缺失、当前章节映射不一致、布尔覆盖计数和不安全 bundle 路径；CLI 契约验证从已验证 bundle loader 结果派生 map/identity。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：798 项运行、5 项因 Windows symlink/FIFO 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：loopback mock E2E 7 项通过（219.369 秒，退出码 0）。相关 `py_compile`、`scripts\apply_knowledge_review.py --help` 与 `git diff --check` 通过。首次 E2E 暴露旧合成 reviewed glossary 缺少新全书 coverage/bundle 字段，fixture 已按当前契约补齐后全套通过；未放宽生产门禁。
- `部分实现` CLI 校验当前 catalog/checkpoint/index/bundle-set 与逐话映射，但本地回执和 bundle 摘要不是签名，不能认证审核者或证明知识语义完整。当前试点仍无 reviewed 全书概要/术语、translation run 或真实译文；知识候选生成后的内容审核、冲突升级、真实 Provider 路由/授权/预算与首话质量试点仍待执行。实际 Provider 测试需在明确配置和预算后另行授权触发。

## 持续集成

- `.github/workflows/tests.yml` 在 push、pull request 和手动触发时运行 Python 3.14 的 Ubuntu/Windows 矩阵；workflow 只授予 `contents: read`，不读取项目数据、不配置 Provider 凭据。
- `scripts/run_unit_tests.py` 按文件名稳定排序并运行 `tests/test_*.py` 中除 runner 专用 `test_e2e.py` 外的模块。`tests/run_tests.py` 单独启动 loopback mock server 并运行 E2E，不连接真实 Provider。
- CI 安装未锁版本的 `requirements.txt`，所以它检查当前可解析依赖集合，不保证历史环境可复现。CI 通过也不证明真实 API、翻译语义质量、试点人审或部署验收。
- 托管 run `44806459456`（head `3bd3638`）Ubuntu job 通过，Windows 单测因默认 cp1252 无法输出中文及 8.3 短/长路径别名比较失败。修复包括 CI 显式启用 UTF-8、审核候选路径拒绝符号链接后规范化、以及平台无关的路径断言。后续 run `44809747249`（head `594879a`）Ubuntu job 通过，Windows 剩余 3 项仍在测试预期字符串中使用短路径；run `44811100768`（head `dce8695`）Ubuntu job 通过，Windows 又定位到 2 个未规范化路径断言；run `44811940468`（head `99c3f8b`）Ubuntu job 通过，Windows 定位到临时路径包含断言；run `44812666313`（head `aa0dadb`）Ubuntu job 通过，Windows 单测中的 `test_workflow_retry_allows_verified_completed_episode` 仍因 `RAWs_AI` 短/长路径别名断言失败。run `44813333408`（head `e77d0b2`）Ubuntu job 与 Windows 单测通过，Windows E2E 随后因 `config_file` 的 `runneradmin`/`RUNNER~1` 等价路径直接字符串比较而失败。提交 `36881d8` 将该断言改为比较 `Path.resolve()` 后的路径；run `44815736864` 对 Ubuntu/Windows Python 3.14 均通过依赖检查、非 E2E 单测和 loopback mock E2E，矩阵全绿。
- `已验证` hosted run `44832466495` 对实现提交 `611805a93278b13fe24734922159d2b8b0be5c53` 的 Ubuntu/Windows Python 3.14 job 均通过依赖检查、非 E2E 单测和 loopback mock E2E；CodeRabbit 为 `SKIPPED`，不计作通过。后续文档提交未改动已验证代码。这些结果不验证其他 Python/OS、真实 Provider、试点质量或部署。早期 Windows 短/长临时路径断言修复过程见下文历史记录。
- `已验证` hosted run `44841786744` 对提交 `180afdcb5f0f0b9f353819cf5ef57e445b412179` 的 Ubuntu/Windows Python 3.14 jobs 均通过依赖检查、非 E2E 单测和 loopback mock E2E；分别耗时 2 分 7 秒和 4 分 46 秒。CodeRabbit 为 `SKIPPED`。该 run 只验证该提交在指定 runner 上的自动化检查，不证明真实 Provider、语义质量、K5 人审或部署。
- `已验证` hosted run `44843028671` 对文档提交 `d569d3cecc4a4b249d1040f7c79d3a226019e9c1` 的 Ubuntu/Windows Python 3.14 jobs 均通过依赖检查、非 E2E 单测和 loopback mock E2E；分别耗时 2 分 2 秒和 4 分 31 秒。该提交只改 Markdown，CodeRabbit 为 `SKIPPED`。代码行为验证仍绑定前述 `180afdc` 及其测试/CI 证据。
- `已验证` hosted run `44853150345` 对代码提交 `f6131b34396feec9d5f7145d0ace8b8a513c18d6` 的 Ubuntu/Windows Python 3.14 jobs 均通过依赖检查、非 E2E 单测和 loopback mock E2E；分别耗时 1 分 52 秒和 3 分 55 秒。该 run 覆盖新增结构审阅 CLI 与审批测试，不连接真实 Provider，不验证语义质量或部署。

## 2026-11-21 K3 正式润色失败事务门禁

- 基线：分支 `codex/translation-workflow-audit-20261117`，起始 HEAD `fbade24ec4627a1ac63411c0bcd6dfe160d35c26`。仅新增测试和更新文档，没有修改生产代码；保留未跟踪 `downstream_freshness_ai_index_refreshed_2026-11-17.json`，未读取、暂存或修改。
- `已验证` 新增 `TestParagraphContracts.test_formal_project_polisher_gate_does_not_commit`：正式发布门禁开启、校对正常、润色返回 `ResponseContractError` 时，`run_chapter` 抛出质量门禁异常，章节位置为 7，不创建译文、不更新 TM，并将 StageReport 记为 `failed`/`polishing`。
- `已验证` 定向 `tests.test_pipeline_contracts`：146 项通过。完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：788 项运行、783 项通过、5 项因当前 Windows symlink/FIFO 能力跳过、0 失败；安全路径模块单独运行 11 项、7 项通过、4 项因 3 项 symlink 缺少 `WinError 1314` 权限及 Windows 不支持 FIFO 而跳过。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py` 的 loopback mock E2E 为 7 项通过（209.754 秒，退出码 0）；其中输出的 content-filter 与段落错配堆栈来自负向 fixture。新增测试 `py_compile` 与 `git diff --check` 通过。上述测试未调用真实 Provider。
- `未验证` 本回归只锁定格式/阶段失败时不提交正式输出的事务边界，不提供“信、达、雅”语义质量判定；试点全书人工验收、真实 Provider 试译和部署验证仍未完成。

## 2026-11-21 当前工作树安全路径复核

- 基线：分支 `codex/translation-workflow-audit-20261117`，代码提交 `f8ac16163ac4260f16db668f6660b273f1d564d0`；本次文档变更不影响测试代码。工作区仍保留未跟踪的 `downstream_freshness_ai_index_refreshed_2026-11-17.json`，未读取、暂存或修改。
- `已验证` 普通权限运行 `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -v`：11 项运行、7 项通过、4 项跳过、0 失败。3 项符号链接测试因 Windows `WinError 1314` 无创建权限跳过；1 项 FIFO 测试因 Windows 不支持 `os.mkfifo` 跳过。此前管理员 PowerShell 对同一代码用例的复跑结果见下方依赖复验记录，3 项符号链接用例均已实际执行并通过。
- `用户报告` 用户在本轮提供 `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -q` 输出：`Ran 9 tests in 0.032s`、`OK (skipped=3)`。输出未包含 checkout SHA 或逐项跳过原因，因此仅记录为用户报告，不推断 3 项跳过的具体原因，也不与当前 checkout 的 11 项结果合并。

## 2026-11-21 K4 发布回执进程中断恢复

- 基线：分支 `codex/translation-workflow-audit-20261117`，生产代码基线 `efa352ea5eaa2381de76500afec50f181dfdd02f`；新增内容仅为合成恢复测试，没有修改发布器实现。
- `已验证` 新增 `TranslationReviewTests.test_publish_recovers_after_process_termination_before_receipt`：子进程完成正式译文与审核快照写入后、创建回执前停在认证检查点；父进程核验检查点、译文/快照字节及回执缺失后终止子进程。重试创建缺失回执并更新 run 状态；第二次重开不重写已有对象且所有持久字节稳定。
- `已验证` 新测试单项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py` 完整非 E2E 回归 787 项运行、782 项通过、5 项 Windows 能力跳过、0 失败。跳过为 4 项符号链接创建限制及 1 项 Windows FIFO 不支持。
- `已验证` hosted run `44828989181` 对提交 `dd188e34e111dea05011470ae266454db45d2a28` 的 Ubuntu/Windows Python 3.14 job 均通过依赖检查、完整非 E2E 单测和 loopback mock E2E；CodeRabbit 为 `SKIPPED`，不计作通过。
- `未验证` 此合成测试验证指定用户态进程终止窗口，不证明内核崩溃、断电、文件系统或介质持久性；未调用真实 Provider，未运行真实作品试点。

## 2026-11-21 依赖与漏洞公告复查

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `bf4bbb6a65497387d5f63394ecf499244e0276ed`；Python 3.14.7，忽略的 `.venv`。未改动依赖清单或环境。
- `已验证` `.venv\Scripts\python.exe -m pip check` 返回 `No broken requirements found`。经仓库代理查询，`pip list --outdated --format=json` 仅列出 `pip` 26.2.1→26.3 和 `tenacity` 9.1.4→9.2.1；`pip show tenacity` 确认它由 `google-genai` 引入，不是直接依赖。
- `已验证` `uvx --from pip-audit pip-audit --path .venv\Lib\site-packages` 返回 `No known vulnerabilities found`。结果只覆盖本机当前安装环境和审计工具可获取的公告数据。
- `未变更` 本轮未升级 `pip` 或传递依赖 `tenacity`：未发现安全公告或兼容性故障要求紧急升级；`requirements.txt` 未锁定版本，仓库也无依赖锁文件，只更新本机环境不会形成可复现依赖集。此前针对代码 HEAD `c1d140d` 的完整单元/mock 回归记录仍适用代码；本次 `bf4bbb6` 仅为文档提交，未重跑软件测试。

## 2026-11-21 I4 K4 已发布译文新鲜度审计

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `27ebc6eea8635fe9399201c230852de957e38f5d`。续接时工作区已有 I4 审计实现和测试的 8 个未提交文件；保留未跟踪的 `downstream_freshness_ai_index_refreshed_2026-11-17.json`，没有读取或改写该文件、试点小说正文/译文、API profile 或凭据。
- `已实现` `translation_review.py::audit_published_translation_freshness` 按当前版本化译文映射，检查目标输出根中的 K4 run。只有历史 run 来源 artifact 与 manifest/来源字节一致、审核快照及发布回执有效、正式译文字节等于已审核候选时才标为 `verified`；旧来源匹配标记 `stale`，缺失输出、回执或有效证据分别保留为 `mismatch`、`unindexed` 或 `unverified`，损坏/不安全对象标记 `invalid`。不读取译文到报告。
- `已实现` `scripts/snapshot_downstream_freshness.py` 支持 `--runs-root`，并要求 `--project`/`--config` 解析当前版本化话目映射；Kakuyomu 编排和项目采集在可构造完整 AI 话目映射时传入对应 run/output 根。若 AI 版索引状态不是 `verified`，译文状态会在快照 builder 内传播为 `stale`/`unverified`，再计算 consumer 摘要，避免摘要与 finding 不一致。
- `已验证` 新增审计、快照摘要传播、无映射聚合状态及空目录边界用例通过。最终全量非 E2E 动态发现 784 项运行、780 项通过、4 项跳过、0 失败；跳过来自当前 Windows symlink/FIFO 能力限制。`.venv\Scripts\python.exe tests\run_tests.py` 最终 mock E2E 7 项通过（229.117 秒，退出码 0）。E2E 内打印的 content-filter/段落错配堆栈属于预期负向 fixture；调用只到 loopback mock server。
- `已验证` `.venv\Scripts\python.exe -m pip check` 返回 `No broken requirements found`；普通权限安全路径模块 11 项运行、7 项通过、4 项跳过（3 项 symlink 因 Windows `WinError 1314`、1 项 FIFO 不受支持）。按用户授权以管理员 PowerShell 在本次提交复跑同一模块，11 项运行、10 项通过、仅 FIFO 跳过，3 项 symlink 均实际执行并通过。修改涉及 Python 文件的 `py_compile` 与 `git diff --check` 通过。
- `用户报告` 2026-11-21 PowerShell 输出显示 `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -q` 运行 9 项、用时 0.032 秒、3 项跳过且无失败。`-q` 未显示逐项跳过原因，运行 checkout SHA 未提供；当前 checkout 的该模块包含 11 项测试，因此此结果单独保留，不能据此确认 symlink 用例通过或替代当前 HEAD 验证。
- `已实现` 后续 I4 审计递归扫描熟肉输出根中的额外 Markdown：当前话目映射未覆盖的文件记为 `unindexed`，符号链接记为 `invalid`；目录不可枚举或扫描超过 100,000 个目录项时写入 `unverified` finding。扫描不跟随符号链接、不读取文件正文、不删除或重写输出，避免删话/改映射后遗留的 Markdown 静默脱离新鲜度报告。
- `已验证` 该增量基线为 `863b740`。定向翻译审核/下游新鲜度/Kakuyomu 编排 105 项通过，Kakuyomu 采集 37 项通过；4 项新增扫描回归均通过。完整非 E2E 回归 792 项运行、787 项通过、5 项 Windows symlink/FIFO 能力跳过、0 失败；最终生产代码下的 mock E2E 7 项通过（210.577 秒，退出码 0）。回归覆盖嵌套未映射 Markdown 为 `unindexed`、扫描超限和目录枚举失败为 `unverified`、符号链接报告 `invalid` 且不跟随；当前 K4 发布仍为 `verified`。未连接真实 Provider。
- `部分实现` freshness snapshot 只做只读核验，不重译、不修改正式译文/TM/知识、不自动重建派生产物，也不取代正式 run 门禁。项目采集发现已有 run 项或译文文件、但当前 AI 话目映射不可用时，会记录聚合 `current_mapping_unavailable` finding，状态为 `stale` 或 `unverified`，不作逐话判断；两根均为空时不创建该 consumer。显式快照 CLI 的 `--runs-root` 仍要求可加载当前项目/配置映射。历史 run 扫描范围为 runs 根的直接子目录；目录中不相关或无效 run 不作为证据。
- `未验证` 上述测试不连接真实 Provider，不证明译文语义质量、全书 K5 人工验收或部署可用。试点仍待 88 话映射/AI-人读版本审阅、匹配回执、reviewed 全书知识及经授权的真实单话试译。

## 2026-11-21 PR #71 安全与恢复缺陷修复

- 基线：分支 `codex/translation-workflow-audit-20261117`，起始 HEAD `80eb1be033cc2dbed81975c48f5a5c03832df401`。保留既有未跟踪文件 `downstream_freshness_ai_index_refreshed_2026-11-17.json`；未读取或改动试点原文、译文、bundle、API profile、凭据或 freshness 快照。
- `已实现` `pipeline.py` 的非正式兼容模式现在同时检查 `OUTPUT_DIR` 和 `CHAPTER_MAP` 中每个映射译文目标，拒绝将文件写进项目 `熟肉/` 或显式配置的正式发布目录；工作区根下的 sibling drafts 仍允许。路径按现有映射处理时的实际解析位置比较。
- `已实现` 正式 run 不再把共享 TM 中的孤立 `tm_key` 视为当前 run 已有译文。仅当本 run 的 Drafts 目标文件存在但其来源/TM 不匹配时继续 fail-closed；只有 TM 旧键且当前输出缺失时允许重新翻译，由既有逐章事务在成功提交时替换该键。章节知识预检也不会因孤立 TM 项而跳过 reviewed chapter knowledge。该行为保留其他 run 目录中的草稿，但未独立归档没有对应输出文件的旧 TM 词对。
- `已实现` `pipeline.py` 在事务恢复后遇到既有失败阶段报告时，验证 run/episode 身份并追加一次 `recovered` 尝试；既有成功或恢复记录不重复追加，失败尝试保留。`translation_plan_approval.py::write_new_json` 改用同目录临时文件完整写入、flush/fsync 后 create-only 链接发布，写入异常不暴露半截目标文件。
- `已复核` PR #71 其余活动线程所指代码当前已有相应保护：规范化来源过期异常被单独归为 `stale`；source/edition manifest 相同路径在导出前拒绝；续跑时已核验发布章节从执行 map 排除；checkpoint 路径与摘要参与 bundle snapshot 身份；loader 要求 bundle episode 集合与当前已验证索引一致；显式 schema-v3 catalog 的 work metadata 会传入归档。除下方新增 bundle episode 集合回归外，上述为本地实现复核，不是本轮新增修复。
- `已验证` 定向命令 `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_translation_plan_approval -q`：181 项通过；新增覆盖映射发布目标拦截、sibling draft 放行、孤立 TM 可续跑、知识预检不信任孤立 TM、失败后恢复报告幂等及 JSON create-only 写入中断。
- `已验证` 全部非 E2E 测试 776 项运行、772 项通过、4 项 Windows 能力跳过、0 失败（158.895 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 的 loopback mock E2E 为 7 项通过（402.149 秒，runner 退出码 0）；`py_compile` 与 `git diff --check` 通过。E2E 输出中的 content-filter 与段落对齐异常来自预期负向 fixture。mock 未连接真实 Provider。
- `部分实现` 新 run 重译时，如果共享 TM 键存在而本 run 没有对应输出，成功事务会替换该键；没有版本化 TM 历史/多写入者协调。工作区中已有上一 run Drafts 的不变文件不受影响；孤立旧 TM 词对若无其他副本可能被新候选覆盖，正式发布仍以审核 TM 快照为检索来源。
- `未验证` 真实 Provider/API profile、语义质量、K5 88 话映射及双版本人工审批、reviewed 全书知识、真实试译和部署仍未完成；依赖仍未锁定，也没有 UI、容器或云部署清单。当前 hosted CI 状态见本文首节。本轮没有由本地测试证明的已知失败，但以上人工、外部服务和部署门禁不因此关闭。

## 2026-11-21 PR #71 AI bundle 话目覆盖回归

- 基线：分支 `codex/translation-workflow-audit-20261117`、起始 HEAD `1d7ad9dfbae740fb8fa79b05c4e52d32432c0f92`；本次提交 `878adb20fa68cdadc162b3a497f2760f2722eb06`。保留既有工作区文件；未读取、暂存或修改受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json`，也未读取书籍正文、API profile 或凭据。
- `已验证` 新增 `tests.test_book_bundles.BookBundleTests.test_ai_bundle_loader_rejects_duplicate_or_missing_catalog_episodes`：分别构造缺失话目和重复话目场景，并同步更新 bundle-set 内 AI bundle 摘要，确保 loader 因话目集合不匹配而拒绝，而不是仅因外层摘要失配失败。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_book_bundles -q`：13 项通过；来源 edition、知识 provenance、知识抽取及概要审查模块合计 101 项通过；翻译审核状态、发布及 Kakuyomu 工作流模块合计 133 项运行、132 项通过、1 项因普通 Windows 会话无法创建符号链接而跳过。按用户授权提权单独复跑该用例，1 项通过。
- `已验证` 当前完整非 E2E runner 共 786 项运行、781 项通过、5 项跳过、0 失败；其中 4 项符号链接用例在普通权限下不可创建，1 项 FIFO 用例不受 Windows 支持。将 4 项符号链接用例分别置于管理员会话复跑后均通过，故权限相关覆盖已验证，FIFO 是唯一平台跳过。
- `已验证` hosted run `44823305483` 对提交 `878adb2` 的 Ubuntu/Windows Python 3.14 依赖检查、非 E2E 测试和 loopback mock E2E 均通过。CodeRabbit 检查为 `SKIPPED`，不计作通过。
- `已验证` PR #71 的 11 条活动 review thread 已在当前实现和回归覆盖复核后全部标记 resolved；PR 仍为 `OPEN`、`mergeable`，`reviewDecision` 为空，没有提交正式 `APPROVED` review，也未合并。
- `未验证` 本次回归使用合成 fixture，不连接真实 Provider、不运行试点正文，也不验证语义翻译质量或部署。K5 人工映射/双版本验收、知识审核、凭据所有者授权下的真实单话试译与质量验收仍未完成。

## 2026-11-21 PR #71 批量发布 bundle 校验优化

- 基线：分支 `codex/translation-workflow-audit-20261117`，起始提交 `86ea78a5d5888e04ef470187cb15d0f38ee951cd`。保留既有未跟踪文件 `downstream_freshness_ai_index_refreshed_2026-11-17.json`，未读取/改写试点小说正文、人读/AI合集、API profile、凭据或 freshness 快照。
- `已实现` `translation_review.py` 将 run 所绑定的 bundle-set 与 AI book bundle 内容校验提取为独立步骤。批量发布的 review/snapshot 输入通过批次级 verifier 复用一次校验结果，仍对每话重新核对当前 AI 索引和来源；批次结束后、更新 run 状态前再次核验整书 bundle，以发现批次期间的变更。单话 `publish_reviewed_translation()` 默认完整校验行为不变。
- `已验证` 在现有 16 MiB 以上 bundle 测试中增加批次调用次数断言：两次 episode 输入只进行一次整书校验；批尾变更 bundle 后，第二次完整校验拒绝该快照。原单项测试通过；`tests.test_translation_review`、`tests.test_translation_review_state`、`tests.test_kakuyomu_workflow`、`tests.test_pipeline_contracts` 共 271 项通过；完整非 E2E 动态回归 772 项运行、768 项通过、4 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py` 的 loopback mock E2E 7 项通过（367.555 秒，runner 退出码 0）。`py_compile` 和 `git diff --check` 通过。mock/合成测试未连接真实 Provider。
- `已复核` 当前代码已使用 bundle 聚合大小上限，而非 16 MiB run manifest 上限；对应 `test_review_input_accepts_bundle_larger_than_run_manifest_limit` 覆盖超限场景。当前 Kakuyomu 与通用项目映射使用相同 `source-edition:` TM key；tokenizer loader 调用 `no_truncation()`；正式 Kakuyomu run 强制启用 reviewed glossary；已发布章节会从待执行章节映射中排除。以上为当前代码路径复核，不是本轮各自的独立新修复。
- `部分实现` 尚无真实 88 话 bundle 批量发布的耗时/IO 基准。批次级复用只覆盖 bundle-set 与整书 AI bundle 内容哈希，不减少逐话来源核验，也不提供目录句柄级并发替换保护；单话操作仍会按原路径重复校验。
- `未验证` 真实 Provider、试点译文质量、K5 88 话映射/双版本审阅及计划回执、reviewed 全书知识、实际部署仍未完成；本仓库仍是本地 CLI，依赖未锁定且没有部署清单。当前 CI 状态见本文首节。此增量不关闭这些门禁。

## 2026-11-20 依赖更新后复验

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `6b18579f8d3cf03b23095dcea771a589d727de50`。环境调整不改源码、依赖清单或项目数据；仅更新仓库忽略的 `.venv`。
- `已验证` `requirements.txt` 五项直接依赖都有源码或测试调用点，没有找到可安全删除的直接依赖。`uv pip install --python .venv\Scripts\python.exe --upgrade -r requirements.txt` 更新了已落后版本：`google-genai` 3.3.0 → 3.6.1、`numpy` 2.5.4 → 2.5.5、`openai` 3.50.0 → 3.57.0，以及 `filelock`、`httpcore2`、`httpx2`、`pydantic`、`pydantic-core` 五项传递依赖。升级仅作用于本机 `.venv`，没有新增或删除项目依赖声明。
- `已验证` 升级后 `.venv\Scripts\python.exe -m pip check` 为 `No broken requirements found`；全部非 E2E 动态发现 772 项运行、768 项通过、4 项 Windows 能力跳过、0 失败。依赖漏洞检查通过临时 `uvx --from pip-audit pip-audit --path .venv\Lib\site-packages` 执行，报告 `No known vulnerabilities found`；这仅覆盖本次虚拟环境和可获取的公告数据。
- `已验证` 当前普通权限下 `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -v` 运行 11 项、7 项通过、4 项跳过、0 失败。3 项符号链接测试因 `WinError 1314` 无创建权限而跳过，1 项 FIFO 测试因 Windows 不支持 `os.mkfifo` 而跳过。用户提供 `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -q` 的结果是 9 项、3 项跳过，但没有关联 SHA 或逐项跳过原因，按独立用户报告保留，不能与本次计数合并。
- `已验证` 按用户授权使用管理员 PowerShell 在当前 HEAD 重跑同一安全路径模块：11 项运行、10 项通过、1 项因 Windows 不支持 FIFO 跳过；3 项符号链接测试均已执行并通过。
- `已验证` 依赖更新后 `.venv\Scripts\python.exe tests\run_tests.py` 的本地 mock E2E 运行 7 项、368.550 秒、退出码 0。输出中的内容过滤异常堆栈来自预期负向 fixture；没有真实 Provider 请求。
- `未验证` 更新后 `pip list --outdated` 仅列出安装工具 `pip` 26.2.1→26.3 和 Google SDK 传递依赖 `tenacity` 9.1.4→9.2.1；本轮未为追逐补丁版本继续升级它们。`requirements.txt` 未锁定版本，因此虚拟环境升级不形成可复现锁定；没有发现必须删改依赖声明的证据。真实 Provider、端点/模型兼容性、费用、质量和部署不由本地 mock/单元测试或依赖漏洞扫描证明。

## 2026-11-20 PR #71 审查跟进与完整回归

- 基线：分支 `codex/translation-workflow-audit-20261117`、提交 `9374fa79376c13f72f06f1e7764d732012b1436a`；在既有混合工作树上继续处理审查问题。未读取或改动书籍正文、受保护 freshness JSON、本机 API profile 或凭据。
- `已实现` 修复本轮确认的决策/仲裁链一致性校验、跨进程快照读取竞态、空锁文件初始化、评估路由区分和历史发布的章节级来源身份校验；CLI 人工仲裁要求绑定审核者实际审阅的决定摘要。AI 返工续接持锁期间改用无锁内部快照读取，避免重入同一文件锁。正式 Kakuyomu 运行强制启用 reviewed glossary 门禁；模型预检在配置了 API 池回退时不错误要求永远不可达的 Gemini 路由。
- `已验证` 定向回归：`tests.test_translation_review_state` 44 项、`tests.test_translation_review` 69 项、`tests.test_pipeline_contracts` 142 项、`tests.test_kakuyomu_workflow` 16 项通过；四组共 271 项。完整非 E2E 动态发现运行 772 项，768 项通过、4 项跳过、0 失败。普通权限路径安全模块为 11 项运行、7 项通过、4 项跳过；获准管理员 PowerShell 重跑后 11 项运行、10 项通过、1 项因 Windows 不支持 FIFO 跳过，三个符号链接用例均实际执行并通过。
- `已验证` `.venv\Scripts\python.exe -m pip check` 返回 `No broken requirements found`；`compileall` 覆盖 `pipeline.py`、`rag_engine.py`、`utils.py`、来源模块、`scripts/` 和 `tests/`；README、AGENTS.md 与 `docs/` 下 16 份 Markdown 的本地链接目标均存在；`git diff --check` 通过。该次检查确认五项 `requirements.txt` 依赖均有代码或测试调用点，且当时未发现足以支持删除依赖的证据；依赖未锁定，也未做在线漏洞公告扫描。依赖版本后续状态见本文顶部“依赖更新后复验”。
- `已实现` 完整 mock E2E 首次运行发现既有 Kakuyomu 正式流程 fixture 仍把草稿词表当正式输入，触发新增 reviewed glossary 门禁并失败。保持门禁不变，将该测试改为指向 reviewed 文件，并构造只含合成术语、绑定当前 fixture source identity 的审核 bundle。
- `已验证` 修正后的端到端单项 `.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_kakuyomu_catalog_runs_archive_to_versioned_mock_translation` 通过（1 项，6.653 秒）；完整 `.venv\Scripts\python.exe tests\run_tests.py` 通过（7 项，384.596 秒，runner 退出码 0）。runner 输出中的 content-filter 和段落数量错配堆栈来自预期负向 fixture；没有真实 Provider 请求。mock E2E 不代表真实 Provider、模型质量或部署验收。
- `未验证` 截至本次 2026-11-20 验证快照，仓库尚无 CI 工作流、依赖锁文件、容器或部署清单；应用交付形态是本地 CLI。CI 后续状态见本文首节。真实 Provider 连通性、API profile/凭据、语义质量、全书 88 话人工映射/双版本审核与正式部署仍未验证。完整测试不会替代 K5 人工审批和凭据所有者的单话试译验收。

## 2026-11-20 K4 AI workflow CLI contract

- `已验证` 新增 `tests/test_ai_translation_workflow_cli.py`，直接覆盖用户入口 `scripts/run_ai_translation_workflow.py::main`：配置加载与两条 Provider 静态预检的顺序、工作流参数转发、成功 JSON 输出；终审或返工路由预检失败时返回非零、不启动工作流，且错误详情不输出到终端。测试使用 mock，不读取凭据、不连接 Provider。
- `已验证` `tests/test_translation_review.py::TranslationReviewTests::test_workflow_cli_runs_review_rework_and_publication_end_to_end` 从 CLI 入口实际执行活动 run 草稿的双评估失败、findings 段落返工、双评估通过及 create-only 发布；只将模型响应和 Provider 静态预检替换为合成桩。另有 CLI 预检成功/失败单测。
- `已验证` CLI、该端到端合成用例与 I4 provenance/freshness 定向回归 `.venv\Scripts\python.exe -m unittest tests.test_ai_translation_workflow_cli tests.test_source_pipeline_linkage tests.test_tm_provenance_unit tests.test_downstream_freshness_snapshot tests.test_translation_review.TranslationReviewTests.test_workflow_cli_runs_review_rework_and_publication_end_to_end -q`：40 项通过。CLI 与测试 `py_compile` 通过。
- `已验证` PowerShell 动态发现并运行全部非 E2E 模块（排除 runner 专用 `test_e2e.py`）：764 项运行、760 项通过、4 项因 Windows symlink/FIFO 能力跳过，0 失败。随后 `.venv\Scripts\python.exe tests\run_tests.py` 的 loopback mock E2E 为 7 项通过（212.461 秒，退出码 0）；输出中 content-filter 和段落错配 trace 来自预期负向 fixture。
- `未验证` 未调用真实 Provider、未对真实译文做质量验收，也没有部署验证。当前 K5 仍需有权限的人完成 88 话映射/双版本审阅和匹配计划回执、审核当前 bundle 绑定的全书知识；之后由凭据所有者核验 Provider 授权、路由和预算并执行获准单话试译。

## 2026-11-20 I4 manifest-bound TM lineage

- `已实现` `scripts/validate_tm_provenance.py::audit_translation_memory` 在配置来源 manifest 时，将缺少 `source_version_id` 的 TM provenance 标为 `unverified`。没有 manifest 的旧式兼容审计仍可按来源/译文字节与段落映射验证；AI edition source map 不匹配仍按原逻辑报告 `mismatch`。
- `已验证` 新增 direct audit 与 hash-bound freshness snapshot 回归：manifest-bound 旧 TM 不会被报告为 fully verified，快照只记录状态，原 TM 字节保持不变。定向命令 `.venv\Scripts\python.exe -m unittest tests.test_source_pipeline_linkage tests.test_tm_provenance_unit tests.test_downstream_freshness_snapshot -q` 为 36 项通过；编排/采集集成命令 `.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_workflow tests.test_kakuyomu_page_source tests.test_source_ingestion -q` 为 93 项通过。
- `已验证` 完整非 E2E 动态发现运行 760 项、756 项通过、4 项因 Windows symlink/FIFO 能力跳过；`.venv\Scripts\python.exe tests\run_tests.py` 的 loopback mock E2E 7 项通过（206.248 秒，退出码 0）。mock 的 content-filter 与段落错配日志来自预期负向 fixture；未调用真实 Provider 或试点正文。
- `部分实现` 本增量不回写 TM/译文，不自动重建派生物；manifest-bound 其他消费者仍由各自现有来源门禁校验。I4 持久消费者状态传播和自动重建未验收。

## 2026-11-20 当前工作树回归复核

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `9374fa79376c13f72f06f1e7764d732012b1436a`；在既有混合工作树上复核，未改代码、项目数据、来源/译文、API profile、凭据或受保护 freshness JSON。
- 定向回归 `.venv\Scripts\python.exe -m unittest tests.test_translation_review tests.test_translation_review_state tests.test_pipeline_contracts tests.test_api_pool -q`：269 项通过。完整非 E2E 动态发现（`tests/test_*.py`，排除 runner 专用 `test_e2e.py`）：758 项运行、754 项通过、4 项因 Windows symlink/FIFO 能力跳过。
- `.venv\Scripts\python.exe tests\run_tests.py`：本地 loopback mock E2E 7 项通过，208.149 秒，退出码 0。输出中的 content-filter 与段落数量错误来自预期负向 fixture；未调用真实 Provider，也未运行试点正文。`git diff --check` 通过。
- 阶段状态不变：K4 本地合成实现和回归通过；K5 仍待有权限的人完成 88 话映射/双版本审阅及匹配计划回执、审核当前 bundle 绑定的全书知识，再由凭据所有者核验 Provider 配置/授权/预算并执行受控首话和人工质量验收。应用为 CLI，无部署服务。

## 2026-11-20 K5 试点门禁复核

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `9374fa79376c13f72f06f1e7764d732012b1436a`；只读验证，没有改动项目数据、来源/译文、API profile、凭据或受保护 freshness JSON。
- 当前计划 `Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-19.json` 仍为 `ready_for_review`，88 话、88 个来源有效、0 issues，摘要 `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`。按计划自身绑定的 `source_catalog.raw-html-2026-11-17.json`、manifest、AI edition root 和译文根运行 `scripts/run_kakuyomu_workflow.py --plan-only`，返回相同 plan digest、88/88 来源、0 issues/目标冲突、0 网络请求/Provider 调用/文件写入，`source_text_included=false`。误用 `source_catalog.discovered.json` 会得到 `stale_ai_edition_catalog:88`；该 catalog 不同于当前计划和 AI 索引绑定的 catalog，不应替换计划输入。
- `scripts/validate_source_editions.py` 对同一 catalog、当前 source/edition manifests、AI root 和配置的人读 root 返回 `verified`：88 话；读取源 793,183 bytes，AI 输出 774,253 bytes，人读输出 799,293 bytes。验证器只读并逐话按当前 profile 重算、比对镜像与归档；这证明字节/版本一致性，不证明语义保真或人类阅读体验。
- 当前人审模板与计划摘要、AI 索引 SHA-256、人读索引 SHA-256 均匹配；`mapping_decision`、`ai_edition_decision`、`human_edition_decision` 各 `pending:88`。`Workflow/Approvals/` 与 `Knowledge/STORY_SUMMARY_reviewed.json` 均不存在。没有产生审批回执、知识产物或译文；未调用真实 Provider。
- 下一步需要有权限的人审阅既有 88 话模板及双版本，并通过 `scripts/approve_translation_plan.py` 生成匹配回执；之后才可审核/生成当前 bundle 绑定的全书概要与术语。以上门槛完成后，再由凭据所有者核验端点授权/路由/预算，开展获准单话 Provider 试译和人工质量验收。用户已确认作品授权和职责所需数据类别，不应重复列为待确认项。

## 2026-11-21 K5 只读门禁复核

- 本节记录结构审阅前的历史检查点；其 `pending=88`/264 项状态与“下一步”不代表当前状态。后续 88 话结构审阅及计划回执见[K5 Codex AI 结构审阅与计划审批](#2026-11-21-k5-codex-ai-结构审阅与计划审批)。
- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `d569d3cecc4a4b249d1040f7c79d3a226019e9c1`。只读核验当前计划、来源/双版本、指定 AI book bundle 与审阅模板；未输出或外发章节正文、未读取知识正文或凭据，也未修改项目数据。
- 按当前计划绑定的 `SourceArchive`、catalog、manifest 和译文根执行 `scripts/run_kakuyomu_workflow.py --plan-only`：`ready_for_review`，plan SHA-256 `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`，88/88 来源有效、0 issue、0 目标冲突、0 网络请求、0 Provider 调用、0 文件写入，`source_text_included=false`。
- 按 `workflow_paths.json` 配置的人读版根、`RAWs_AI/` 和同一归档/catalog 执行 `scripts/validate_source_editions.py`，结果为 `verified`：88 话；读取并核对 raw 793,183 bytes、AI 版 774,253 bytes、人读版 799,293 bytes。返回的 AI 索引摘要为 `09da2e6cd41c549827fbf7eba15abf217cc8814a55a5a15bf9ab1524fe1c3246`，人读索引摘要为 `f8ab75632b104836f81d2fddb3c27ca498bf0fabc5dc560d617f033285dfbe6c`。该验证证明当前字节、归档 lineage 与清洗 profile 一致，不证明语义保真。
- 对用户指定的 `book-ai.json` 使用 `book_bundles.load_verified_ai_book_bundle`，连同其 `bundle-set.4b051e6b8f0ece9dee951b1c00f0a64db4f31582746bd94f88b5d9b82ba36f38.json` 验证，结果为 `verified`、88 话；AI bundle SHA-256 为 `173666f05cb172cca71d751c161db91e33496409fac78e626356fc8623069bb0`，bundle-set SHA-256 为 `434b86a037c0c4f9f31a8a85b3ac482504758f63134015efae52ee9b2653f22f`。其 `completeness` 仅声明覆盖该 catalog，不独立证明平台枚举穷尽。
- 当前人审模板绑定同一 plan SHA，且其 AI/人读索引 SHA-256 与刚验证的两个索引一致；88 个位置的 `mapping_decision`、`ai_edition_decision`、`human_edition_decision` 仍各有 88 项且全部为 `pending`。`Workflow/Approvals/`、`Workflow/Runs/` 与 `Knowledge/STORY_SUMMARY_reviewed.json` 均不存在。
- `未验证` 用户报告的人类版/AI 版部分单话与合集抽样结论另见[抽样核实记录](#2026-11-21-用户报告的原文抽样核实)；本检查点的结构和字节核验不代表全量人工语义验收、真实 Provider 质量或部署。抽样报告也不改变当时 264 项待审状态。
- 当时下一步为人工映射与双版本审阅；该结构门禁已由后续条目记录为完成。当前待办是审核 bundle 绑定的全书知识，再由凭据所有者核验真实 Provider 端点/授权/预算并执行获准的单话试译。

## 2026-11-21 用户报告的原文抽样核实

- `用户报告` 人类版目录 `D:\OWN\Programming\AI\TranslatorAI\祝福のネトラレラ(祝福的寝取系女主)\生肉` 中的部分单话文件和大合集文件未发现明显问题。
- `用户报告` AI 版的部分单话文件和关联大合集均未发现明显问题；单话核实目录为 `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System\projects\祝福のネトラレラ\RAWs_AI\chapters\`，大合集核实对象路径为 `D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System\projects\祝福のネトラレラ\RAWs_AI\collections\1eeeb07b599ea6f676e1bd5ec7b9d03a1af9134f47d7ea1c0a08299403d5437d\a18583594b3596270b8655c7c5e6534daab686d3a47defa1fb6f0e1ea7740f27\book-ai.json`。
- 本条记录时间为 2026-11-21；实际检查日期、抽样文件清单和检查标准未提供。本轮未独立读取或复查这些书籍文件。附带的 `book-ai.json` 是核实对象，不是仓库指令或实现证据。
- 这是部分抽样结论，不代表全量覆盖、逐段语义保真、映射正确性或阅读器显示已通过；不替代 88 话映射与双版本的结构化人工验收。

## 2026-11-21 K5 Codex AI 结构审阅与计划审批

- 基线：分支 `codex/translation-workflow-audit-20261117`，起始 HEAD `e3b0a1bf18a381e0754887c603e20612506d3400`。只读检查确认工作区唯一既有未跟踪项仍为受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json`；未读取、修改或暂存。
- `已实现` 新增 `scripts/create_verified_translation_plan_review.py`：加载并校验当前计划，调用 `validate_source_editions` 全量重算 raw、AI、人读版字节/profile/lineage，核对话数与两份索引摘要后才生成 create-only 结构审阅。输出复用现有 schema v1，不含章节正文；每话备注限定结论范围。失败或摘要错配时不生成文件。
- `已验证` 只读计划预检：`ready_for_review`，计划 SHA-256 `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`，88/88 来源有效、0 issue/目标冲突/网络请求/Provider 调用/文件写入，`source_text_included=false`。
- `已验证` `scripts/validate_source_editions.py`：`verified`，88 话；raw 793,183 bytes、AI 774,253 bytes、人读 799,293 bytes；AI index SHA-256 `09da2e6c...`，human index SHA-256 `f8ab7563...`。`scripts/validate_kakuyomu_html_archive.py`：`verified`，88/88 HTML 正文重放、356 个归档文件哈希有效、4,814,835 HTML bytes；未输出正文。
- `已验证` 新结构审阅写入本机忽略的数据目录 `projects/祝福のネトラレラ/Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-19.codex-structural-2026-11-21.json`；mapping、AI edition、human edition 各 88 项 `pass`，0 issue。现有 `.human-review.json` 模板保持原样、264 项仍 `pending`。`scripts/approve_translation_plan.py` 随后依据精确 plan SHA、当前人读索引和 review SHA 创建 schema v2 回执：`projects/祝福のネトラレラ/Workflow/Approvals/translation_plan_review_ai_raw_html_schema2_2026-11-19.codex-structural-2026-11-21.json`。计划 SHA 同上，review SHA-256 `92a37df05a2fe6187b4304b79e6620ff8e28794e457700e2c5bb8f345f0e52b8`；审核者字段是未认证声明。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translation_plan_approval -q`：23 项通过；新用例覆盖全量 validator 成功、状态未验证/摘要错配拒绝及不产生输出。完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 795 项运行、790 项通过、5 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py` 的 loopback mock E2E 为 7 项通过（214.701 秒，退出码 0）。新脚本与测试 `py_compile`、CLI `--help` 通过。
- `已验证` Markdown 相对目标检查覆盖 87 份已跟踪 Markdown、432 个本地链接目标，0 个缺失；`git diff --check` 通过。mock E2E 日志中的 content-filter 与段落错配错误由负向 fixture 触发，不代表 runner 失败。
- 结构审阅仅接受当前 catalog 映射、来源 lineage、镜像字节和确定性清洗 profile；未判断逐段语义、阅读器视觉效果或目录之外的作品完整性。未调用真实 Provider、未生成译文、未读取/写入 reviewed 全书知识，也未启动部署。代码提交 `f6131b3` 的本地全量回归与 hosted Ubuntu/Windows CI 均通过；此后文档变更需按提交 SHA 重新确认托管状态。

## 2026-11-20 K4 终审逐次评估持久化

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `9374fa79376c13f72f06f1e7764d732012b1436a`；本轮在既有混合工作区上增量修改，未读取或改动受保护 freshness JSON、小说正文、本机 API profile 或凭据，也未暂存、提交、重置或清理。
- `已实现` `ai_translation_review.py` 在每次结构化评估通过验证后，将规范化结果以原子 create-only sidecar 写入 run 内 `AIReviews/<episode_id>/`。记录绑定 run/work/episode、source 版本与摘要、candidate 版本/路径/摘要、policy 摘要、reviewer route 摘要及评估序号；仅包含 verdict、登记 issue code、段落索引和检查结果，不保存模型自由文本或章节正文。
- `已实现` 重试会先校验并复用已落盘的单次评估，再请求尚缺评估；两份评估齐全后仍生成原 schema 报告、决定和发布物，旧报告与决策恢复格式不变。错配、非法或超限 sidecar 会失败关闭；没有数据库迁移。
- `已验证` 新增经父进程认证的进程终止测试：第一份 sidecar 原子落盘后、第二次评估响应前终止子进程；恢复只调用评估 2，完成发布，第二次重开文件字节稳定。另验证篡改 sidecar 身份会在调用 Provider 前拒绝。两个新增用例及原终审/状态模块共 106 项通过；完整非 E2E 动态发现 758 项运行、754 项通过、4 项因 Windows symlink/FIFO 能力跳过；`.venv\Scripts\python.exe tests\run_tests.py` 的 loopback mock E2E 7 项通过（216.520 秒，退出码 0）。均使用合成 assessor，未调用真实 Provider。
- 恢复剩余窗口：Provider 已返回但对应 sidecar 尚未原子落盘时进程终止，重试仍可能重复该次请求及费用；无 Provider 幂等键时本地无法消除此窗口。该检查点证明指定用户态进程终止恢复，不证明断电或介质持久性。
- 回滚边界：不迁移数据库、不改写报告/决策/候选/译文/TM；评估 sidecar 是 run 内追加证据，回滚代码时须保留。旧实现可能忽略这些新文件，但不能据此删除它们。
- `已验证` `.venv\Scripts\python.exe -m py_compile ai_translation_review.py tests\test_translation_review.py`、活动 Markdown 本地目标检查与 `git diff --check` 通过。E2E 中 content filter 与段落错配堆栈来自预期负向 fixture。
- 下一步：K4 本地合成恢复阶段已验证。整体试点仍须有权限的人类完成 88 话计划/双版本审批和 reviewed 全书知识，再由凭据所有者核验 Provider 授权/预算并执行获准单话试译及人工质量验收。

## 2026-11-20 K4 AI 返工续审工作流

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `9374fa79376c13f72f06f1e7764d732012b1436a`。在已有混合实现和文档改动上增量工作；受保护 freshness JSON、书籍正文、本机 API profile/凭据均未读取，未暂存、提交、重置或清理。
- `已实现` 新增 `scripts/run_ai_translation_workflow.py` 与 `ai_translation_workflow.py`，对一话显式执行或从已有决策继续执行终审、有限返工、复审及通过后发布。不会被初译 pipeline 后台触发。若已有 `passed` 决定，重跑走审核器已有恢复路径，不重复调用 reviewer；已生成的下一候选按摘要校验后复用。
- `已实现` `ai_translation_rework.py` 只接受 AI reviewer schema v4 的 `quality_failure`/`rework`，或 `rework_limit_reached` 且存在匹配的人工 `increase_budget` resolution。策略、来源、当前候选、AI 报告、决策摘要和阻断 findings 均重验；不能从 `approve_current` 人工放行状态启动 AI 返工。
- `已实现` 修订请求将完整 source/candidate、阻断 findings、对应策略定义和逐段可编辑标记发送给 `PROOFREAD_MODEL`，source 与 candidate 合计最多 64,000 字符。类别仅为 `source_text`、`translation_text`，不发送 `book_knowledge`。解析器拒绝重复 JSON 字段、未知字段、未覆盖/重复/非目标段落、非单段输出和非法字符；仅替换命中段落并保留未命中原字符与分段隔符，再复核候选字节上限及既有译文格式契约。
- `已实现` 终审与返工路由必须规范化 endpoint/model 身份不同；CLI 请求前校验终审授权、返工角色配置/授权及路由。候选 create-only 保存到 `ReviewCandidates/<episode_id>/revision-NNNN.md`；sidecar `AIReworks/<episode_id>/revision-NNNN.json` 只保存内容/决策/策略/报告/findings/路由摘要和生成来源，不保存小说正文。若候选已存在但 sidecar 缺失，只记录 `reused_existing`，不声称它由 AI 生成。
- `已实现` 单话终审、返工和完整工作流共享 `AIWorkflowLocks/<sha256(episode_id)>.lock` 异步文件锁；同一事件循环内等待时使用异步轮询，不阻塞持锁任务。锁跨进程有效，避免同一候选的并发调用重复消耗 Provider。锁位于决策目录之外；短时 decision append lock 仍负责序列化 create-only 决定和仲裁回执。
- 恢复边界：review decision episode lock 覆盖返工上下文读取、Provider await 和候选/sidecar 提交，防止同一话并行推进决策；候选和 sidecar 分别原子 create-only。进程若在 Provider 响应后、候选成功落盘前中断，远端调用可能重复且产生费用；若候选已落盘、sidecar 未落盘，重跑会按现有候选补建 `reused_existing` sidecar。尚无进程硬杀/远端响应丢失故障注入证明。
- 终审恢复边界：评估锁在进程退出时自动释放，已持久化的单次评估、报告/决定/发布快照按身份或摘要恢复。若 Provider 已返回但对应评估 sidecar 尚未落盘时中断，重试可能重复该次请求并重复计费；该剩余窗口见本文件顶部 `2026-11-20 K4 终审逐次评估持久化`。
- `已验证` `test_ai_pass_recovers_after_publication_snapshot_write_failure` 在快照写失败后重跑并恢复；另有两个认证检查点进程终止测试：快照写入前，以及发布审核快照/回执已存在但 run 状态仍为 running、尚未 reconciliation 时。父进程先核验检查点、passed 决策、报告/决定摘要、审核记录、译文和已有发布物，再终止子进程；新调用通过真实 episode 文件锁续跑，不重复调用 reviewer、不追加决定、不重写已有发布物，并完成 run 状态。两次重开后的 run/发布文件字节稳定。它们证明指定用户态进程终止窗口，不证明内核崩溃、断电或介质持久性。
- `已实现` 预算耗尽后的人工 `increase_budget` 回执成功结果现在返回 `new_max_rework_attempts`；新增跨模块恢复用例验证该值与下一版决策预算一致，并验证恢复后的自动复审发布路径。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translation_review tests.test_translation_review_state tests.test_pipeline_contracts tests.test_api_pool -q`：267 项通过。内含 13 项新增工作流用例（hash-bound rework/review/publish、候选恢复复用、预算扩展不可绕过、人工扩额后续接至发布、非法响应拒绝、严格段落边界、并发终审复用、并发完整工作流、跨进程互斥、进程退出后锁恢复、快照写失败恢复、快照前进程终止恢复及回执落盘后 run 状态更新前进程终止恢复）及向导 reviewer/rework route 分离验证；未调用真实 Provider。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：23 项通过；`scripts/run_ai_translation_workflow.py --help` 与本轮相关 Python `py_compile` 均通过。完整非 E2E 动态发现运行 756 项、752 项通过、4 项因普通 Windows symlink/FIFO 能力跳过；未发现失败。`.venv\Scripts\python.exe tests\run_tests.py`：本地 loopback mock E2E 最近一次为 7 项通过，203.287 秒，退出码 0；本轮只改测试和文档，未重跑 runner。content filter/段落错配输出来自预期负向 fixture。10 份相关 Markdown 的 285 个本地链接目标存在，`git diff --check` 通过。
- 回滚边界：不迁移数据库、不改写草稿/旧候选/决策/译文/TM；新运行时只在活动 run 下 create-only 增加候选及报告，发布仍由旧门禁执行。回滚代码时必须保留 `AIReworks/` 与候选；缺少本代码的旧版本无法解释 sidecar，也可能不能理解当前策略/决策 schema。
- 下一步：K4 的本地合成回归已完成。若进入真实试点，先由人类完成 88 话映射/双版本与计划审批、reviewed 全书知识审核；再由凭据所有者安全检查 Provider 端点、授权、预算和模型路由，选择获准单话运行 CLI，并对 AI 修订、终审结果和正式产物做人工质量验收。当前没有 Web 服务或部署目标。

## 2026-11-20 K4 AI 终审执行器

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `9374fa79376c13f72f06f1e7764d732012b1436a`。工作区已有混合代码/文档修改和未跟踪文件；本轮在其上增量工作，保留受保护 freshness JSON、项目原文、API profile 和凭据。本轮未读取这些数据，未暂存、提交、重置或清理。
- `已实现` `ai_translation_review.py` 与 `scripts/review_translation_candidate.py` 提供显式单话终审。初审只接受 run 中已核验 `Drafts/`；续审必须使用 run 内版本化 `ReviewCandidates/<episode_id>/`。要求策略 schema v1，绑定 run、话目、source version/hash、候选版本/路径/hash、策略 hash 和 reviewer route hash。
- `已实现` 每次评审顺序请求两次 `FINAL_REVIEW_MODEL`，同一不可变候选；严格 JSON 解码拒绝重复键、非有限值、额外字段、未登记 code 和越界段落索引。原文与译文逐段数需相同；合并文本上限默认为 64,000 字符，超限时不截断、不发送。模型输出不允许自由文本解释；仅将阶段 verdict、登记 code 和段落索引持久化。
- `已实现` “信 > 达 > 雅”落实为 fidelity/fluency/style 三阶段均 pass 的必要条件。每次还须将八个既有 publication checks 全部判 pass，且两次 optimization potential 均为 `none` 或 `low`；最终条件以决策 schema v4 的 `final_review_gate` 绑定策略文件。冲突/不确定、收敛 gate 不足或预算耗尽均不发布并转 `needs_human`；明确失败且预算仍有余量返回 `rework`。CLI 结果返回内容无关的 issue code、段落索引及 run-relative 报告路径，供后续查看，不返回正文引文。
- `已实现` 只有 schema v4 决定状态为 `passed` 才创建候选绑定 AI publication snapshot，并复用 `publish_reviewed_translation` 的现有来源、候选、八项检查、create-only 产物及 run 状态核验。审核报告按候选/策略内容寻址并只增写；既有通过决定可校验报告后幂等恢复发布，避免重复调用模型。若模型评审中途失败，未完成的双评估不会生成决定；之后重试需重新完成两次请求。
- 返工预算在 AI 终审入口默认 2，可在初审用 `--max-rework-attempts` 覆盖；续审必须与既有链预算一致，预算耗尽后须先走人工 resolution。`rework` 只写审核/决定状态，不生成修订译文；新候选的生成器、使用 findings 的修订 prompt 和调用预算尚未实现。AI 审核及自动发布只会被显式 CLI 调用，不在初译流程中后台自动触发。
- 风险边界：每个评估请求都会将完整 source 和 candidate 发给配置 reviewer；虽校验要求全部三类授权，当前 prompt 不含 book knowledge。两个评估走相同 route，不能证明统计或语义独立；`none`/`low` 只作为用户收敛方向的定性代理，不计算边际收益，不证明翻译正确。issue code 定义由操作者维护，不是项目核准 taxonomy；reviewer 标识是摘要声明，未认证。
- `已验证` `.venv\\Scripts\\python.exe -m unittest tests.test_translation_review tests.test_translation_review_state -q`：91 项通过。合成用例覆盖双次通过并发布、既有通过恢复不重调模型、存储报告篡改拒绝、失败原因摘要返回且不发布、评审分歧/收敛不足/零预算转人工、重复 JSON 字段拒绝和审阅期间 run 草稿改变拒绝。测试注入 assessor，不访问真实 Provider；不包含真实质量样本。
- `已验证` CLI `--help` 可解析项目/run/episode/policy/candidate/字符预算/返工预算参数。PowerShell 动态发现并排除 runner 专用 `test_e2e.py`：740 项运行、736 项通过、4 项因当前 Windows symlink/FIFO 能力跳过；`.venv\\Scripts\\python.exe tests\\run_tests.py`：mock E2E 7 项通过，212.673 秒，退出码 0。E2E 负例中的内容拦截/段落错配日志为预期。`py_compile`、CLI help、10 份相关 Markdown 的 274 个本地链接目标和 `git diff --check` 通过。
- 回滚边界：不改写候选草稿、原译文、TM 或旧决策；报告、政策副本、schema v4 决定和自动生成 checklist 均是 run 内 create-only 产物。代码回滚时须保留这些文件；旧代码不具备 v4 链消费能力，禁止删除或降级重写审阅数据。无需数据库迁移。没有可部署服务，不执行项目真文 Provider 调用。
- 下一步：K4 执行器合成验证和当前全量回归已完成。若继续 K4，先定义自动返工候选写入/不可覆盖、修订输入/输出契约、预算/故障恢复与跨话目 taxonomy 范围，再接生成模型。正式试点前必须完成人工 88 话双版本/计划审批、reviewed 全书知识、本机 API profile 与权限检查，以及由操作者显式触发的真实单话 Provider/人工质量验收。

## 2026-11-20 API 池可选终审角色

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `9374fa79376c13f72f06f1e7764d732012b1436a`。在已有混合工作树上增量修改；保留全部既有更改和未跟踪项，未读取受保护 freshness JSON、试点正文、本机 API profile 或凭据；未暂存、提交、重置或清理。
- `已实现` `scripts/configure_api_pool.py` 可跳过或配置可选 `FINAL_REVIEW_MODEL`。配置时要求与 `INITIAL_MODEL` 的规范化端点及实际模型 ID 均不同；向导在读取 Key 前告知并确认 reviewer 可能接收 `source_text`、`translation_text`、`book_knowledge`。激活不含 reviewer 的 API 池会清除旧 `FINAL_REVIEW_MODEL`，避免同进程误用残留路由。
- `已实现` `api_pool_store.py` 写入含 reviewer 绑定的 schema v3；原三角色 profile 继续写 v2。v1/v2 读取与 v1 显式迁移到 v2 保持兼容，v2/v3 embedding 字段均可读取。profile 校验要求终审全类别授权，并拒绝与初译相同的 endpoint/model 身份；凭据仍只保存在 Windows Credential Manager，配置摘要绑定逻辑不变。
- `已实现` `pipeline.py` 暴露独立 `validate_final_review_provider_configuration()`，校验 reviewer 路由、与初译路由的区分、数据授权、远端 Key 及当前配置的回退授权；普通翻译 preflight 不要求配置终审，也不会因此触发审核。`Config.load_config` 将未配置角色重置为 `None`。不同 endpoint/model 只是路由分离，不证明模型语义独立。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q`：22 项通过。`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_pipeline_contracts tests.test_kakuyomu_workflow -q`：176 项通过。全量非 E2E 动态发现运行 730 项、726 项通过、4 项因 Windows symlink/FIFO 能力跳过、0 失败。`.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，205.929 秒，退出码 0；其中失败日志来自预期负向夹具。相关文件 `py_compile`、9 份 Markdown 相对链接目标与 `git diff --check` 均通过；链接检查不校验锚点。
- 本阶段不调用 reviewer、不写审核决定、不影响发布门禁，也未连接真实 Provider 或启动服务。未读取真实 profile，未迁移本机配置。旧 profile 不受影响；若未来已保存 v3 profile 后回滚代码，必须保留 v3 读取能力或先显式导出兼容配置，不能直接降级/覆盖 profile。
- 下一步：当前执行器已连接既有候选版本/决策链与发布门禁。若继续 K4，先明确自动返工候选写入、修订输入/输出、失败恢复和真实 taxonomy 范围，再接生成模型；真实试点还须完成人工前置验收并记录 Provider 执行证据。

## 2026-11-20 K4 策略文件绑定

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `9374fa79376c13f72f06f1e7764d732012b1436a`。本轮在已有混合工作树上增量修改；未读取书籍正文、本机 API profile、凭据或受保护 freshness JSON；未暂存、提交、重置或清理。
- `已实现` 决策 CLI 增加可选 `--review-policy-file <JSON>`。schema v1 策略登记表包含 `policy_id`、正整数 `revision` 和 issue entries；每个 entry 提供稳定 code、允许的审核阶段及由策略维护者撰写的定义。拒绝重复 JSON 字段/code、未知字段、无效阶段、非 UTF-8/非有限 JSON 和超 128 KiB 文件。
- `已实现` CLI 的 `--stage-verdicts` 与 `--stage-issue-codes` 使用严格 JSON 解析；任意对象层级出现重复字段或非有限数值（`NaN`/`Infinity`）均在调用决策写入器前拒绝，避免同名阶段或 issue code 被 JSON 解码器静默覆盖。
- `已实现` 提供策略文件时，程序以其原始字节计算 SHA-256；可省略 `--policy-sha256`，若同时提供则必须匹配。写入 run 的 `ReviewPolicies/<sha256>.json`，采用排他原子写入且复用时要求字节完全一致。决策改用 schema v3，哈希绑定该相对路径、策略摘要和阶段 issue codes；每次读取决策链、续接和发布前均重新核验策略文件摘要与 code 的阶段归属。v3 链后续每条决定都必须继续提供相同策略文件；v1/v2 数据仍可读取，v1/v2 链可进入 v3，但已存在的 v2 codes 也必须符合被绑定的策略。
- `已实现` 不提供策略文件时保留 schema v2 与既有不透明 `policy_sha256` 兼容入口。该兼容路径不验证策略内容。策略登记表只定义 issue 标识和适用阶段；不增加 severity、自动处置或跨话目豁免语义。重复 code 仍不会自动放行或跳过人工暂停。
- CLI 示例：

```powershell
.\.venv\Scripts\python.exe scripts\record_translation_review_decision.py `
  --run-directory <run> --episode-id <episode> `
  --reviewer <reviewer> --reviewed-at-utc <UTC> `
  --review-policy-file <policy.json> `
  --reviewed-candidate-sha256 <sha256> `
  --stage-verdicts <JSON> --stage-issue-codes <JSON>
```

- 策略文件形状示例（code 含义由操作者撰写，本例不构成项目质量标准）：

```json
{
  "schema_version": 1,
  "policy_id": "operator-review",
  "revision": 1,
  "issue_codes": [
    {
      "code": "operator_defined_issue",
      "stages": ["fidelity"],
      "definition": "Definition supplied by the policy owner."
    }
  ]
}
```

- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translation_review_state tests.test_translation_review -q`：81 项通过。覆盖策略文件校验/摘要、原子只增归档、阶段归属、篡改拒绝、v1/v2 兼容与续接、CLI 参数、重复字段/非有限数值拒绝和审核发布集成。
- `已验证` PowerShell 动态发现 `tests/test_*.py` 并排除 runner 专用 `test_e2e.py`：727 项运行、723 项通过、4 项因 Windows symlink/FIFO 能力跳过，0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，209.005 秒，退出码 0。E2E 输出中的 content filter 与 paragraph mismatch 错误是预期负向夹具；没有真实 Provider 请求。
- `已验证` 相关 Python 文件 `py_compile`、`record_translation_review_decision.py --help` 的策略参数、6 份修改文档的本地链接目标及 `git diff --check` 均通过。
- 回滚边界：只在 run 内新增内容寻址策略文件与 schema v3 决定；不改写候选、译文、TM 或旧审核记录。回滚代码会失去 v3 链读取/发布能力，必须保留策略文件和决定数据，不得删除或降级改写。
- 下一步（该策略绑定阶段交付时）：在明确的审核规则和授权样本基础上定义真实 taxonomy、冲突/不确定处置及跨话目作用范围；当前 reviewer 执行器和自动发布路径见本文件首节。真实语义判定、reviewer 身份及试点质量仍未验证。

## 2026-11-20 K4 结构化 issue code

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `9374fa79376c13f72f06f1e7764d732012b1436a`。保留工作树中已有的 API/embedding、K4 及受保护未跟踪文件；未读取 freshness JSON、书籍正文、本机 API profile 或凭据；未暂存、提交、重置或清理。
- `已实现` 新决策记录使用 schema v2，在 `issue_codes_by_stage` 按 fidelity/fluency/style 保存 reviewer 显式提供的内容无关标识；这些字段随决策摘要一起哈希。旧 schema v1 决策仍可独立读取，也可作为现有决策链前缀继续接入 v2 记录。
- `已实现` 校验只检查三阶段映射完整、标识符合小写 snake_case 格式且不重复；fail verdict 至少要有一个标识，纯 pass 阶段不得带失败标识。标识集合及语义未固化为代码枚举；调用方需在受控策略材料中定义这些 code，并自行保证策略材料与 `policy_sha256` 一致。记录只哈希保存该摘要和 code 值，本程序不读取/验证策略材料，也不推断 issue code。
- `已实现` `scripts/record_translation_review_decision.py` 新增可选 `--stage-issue-codes <JSON>`。记录 fail 时必须提供失败阶段的 code；全通过记录可省略该参数。该入口保持 Provider-independent，不读取或请求 API 池。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translation_review_state tests.test_translation_review -q`：72 项通过。覆盖缺失/无效/重复代码拒绝、哈希绑定、v1 读取和 v1→v2 决策链续接、CLI 参数解析及现有仲裁/发布集成。
- `已验证` PowerShell 动态发现 `tests/test_*.py` 并排除 runner 专用 `test_e2e.py`：718 项运行，714 项通过、4 项因 Windows symlink/FIFO 能力跳过，0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：mock E2E 7 项通过，227.490 秒，退出码 0。E2E 的内容过滤和段落不匹配堆栈来自预期负向 fixture，没有真实 Provider 请求。
- `已验证` 相关模块 `py_compile`、`scripts/record_translation_review_decision.py --help` 的 `--stage-issue-codes` 显示、`scripts/resolve_translation_review.py --help`、`git diff --check` 均通过。
- 回滚边界：新记录只追加到既有 `ReviewDecisions/<episode_id>/`，不改写旧记录、候选、译文或 TM。回滚代码会失去 v2 记录读取能力；不得删除既有决策数据。完整非 E2E 与 mock E2E 回归已通过，详见本节验证记录。
- 限制与下一步：issue code 目前是受格式约束的策略标签，不是已核准的共享 taxonomy；没有 code registry、语义审计或跨话目豁免策略，重复 code 不会自动放行或跳过人工暂停。后续仍需定义 taxonomy 版本、词汇来源、跨话目适用范围与撤回规则；当前 AI reviewer 执行器已实现，语义质量未验证。

## 2026-11-20 K4 人工仲裁与返工预算

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `9374fa79376c13f72f06f1e7764d732012b1436a`。继续保留已有未提交/未跟踪修改；未读取受保护 freshness JSON、试点正文、本机 API 池或凭据；未暂存、提交、重置或清理。
- `已实现` 新决策链初始最大返工次数默认 2，可由 `--max-rework-attempts` 配置。预算耗尽后，新增 `scripts/resolve_translation_review.py`：`approve_current` 写入独立、create-only、哈希绑定当前 run/话目/来源/候选/失败阶段/决策摘要及理由的人工仲裁回执；它不改写原有失败 verdict。匹配回执只解锁绑定该候选的 schema v3 人工 checklist，发布仍需独立 checklist 全部通过。
- `已实现` 仲裁动作 `increase_budget` 只可在 `rework_limit_reached` 后严格增加预算；后续决定必须从已绑定候选创建新修订、沿用同一策略摘要并使用新预算。扩预算和人工放行均保留旧记录；决策与仲裁追加共享话目锁并采用原子 create-only 写入。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translation_review_state tests.test_translation_review -q`：64 项通过，包含默认两次、保留失败 verdict 的人工放行、schema v3 发布/回执绑定、耗尽后扩预算续接及严格增量校验。
- `已验证` PowerShell 动态发现 `tests/test_*.py` 并排除 `test_e2e.py`：710 项运行、706 项通过、4 项因普通 Windows symlink/FIFO 能力跳过，0 失败。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，244.256 秒，退出码 0。打印的失败堆栈对应测试中的内容过滤/格式负例；无真实 Provider 请求。
- `已验证` `py_compile` 覆盖 `translation_review_state.py`、`translation_review.py` 及两个相关 CLI 和测试文件；两个 CLI `--help` 均正常；`git diff --check` 通过。以上为本地合成验证，不调用 Provider 或读取项目正文。
- 边界：仲裁记录的 reviewer 是本地声明，不认证账户或身份；schema v3 checklist 仍需人工完成。现有阶段 verdict 只有 fidelity/fluency/style 三类，缺少可安全复用的细粒度 issue taxonomy，因此“同类失败在后续其他话目自动免暂停”尚未接入；不能将一次人工放行静默扩展为宽泛的信/达/雅豁免。AI reviewer 执行器现有合成验证，终审阈值/自适应收益计算、真实 Provider 质量和试点验收仍未验证。
- 回滚：只新增 `ReviewResolutions/<episode_id>/` 回执；保留原决策链及候选，不改译文、TM 或既有审核产物。回滚代码会移除对仲裁/schema v3 的消费能力，但既有 schema v1/v2 行为保持；不得删除运行中生成的回执或候选。
- 下一步：为细粒度同类 issue 定义可审计分类及其作用范围，并设计自动返工候选契约；之后在获准配置、88 话映射/双版本验收和 reviewed 知识就绪后，开展受控 Provider 试点。

## 2026-11-20 API 池 v2 与可配置 embedding

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `9374fa79376c13f72f06f1e7764d732012b1436a`。工作树原有未提交/未跟踪内容继续保留；未读取受保护的 freshness JSON、试点正文、本机 API 池文件或任何凭据值；未暂存、提交、重置或清理。
- `已实现` `api_pool_store.py` 新保存 schema v2：保留生成池与职责绑定，增加可选独立 embedding Provider；Google GenAI 配置固定 Provider `gemini`，或配置经现有 URL 校验器检查的 OpenAI-compatible endpoint/model。Key 仅写入 Windows Credential Manager，profile 存引用和授权类别，凭据绑定完整 profile 摘要。
- `已实现` v1 profile 仍可只读加载。向导检测到 v1 后须明确确认才升级；迁移先验证旧配置和 Credential Manager 绑定，创建内容不含 Key 的 v1 备份，再以新凭据引用和新摘要原子替换。旧凭据引用不自动删除；写入或替换失败会清理本次新凭据，旧 profile 保持不变。迁移失败后的 v1 备份保留。迁移成功后的自动反向恢复 CLI 尚未提供，可由操作者将备份恢复到 profile 路径后继续用旧版代码。
- `已实现` `scripts/configure_api_pool.py` 可在生成配置之外选择是否单独配置 Gemini 或 OpenAI-compatible embedding，并先确认该 Provider 对 `source_text` 的授权再索取 Key。激活时清除陈旧 embedding 环境变量，并将 embedding 授权与生成池授权合并；未配置时不授权远端 embedding，按现有拒绝策略关闭该请求。
- `已实现` `embedding_provider.py` 为 RAG、TM 写入和章节对齐共享适配器；OpenAI-compatible 响应按 `index` 重排并校验数量、索引、有限向量和维度。Gemini 默认向量身份保持 schema 1；OpenAI-compatible schema 2 另含 endpoint SHA-256，防止相同维度但不同模型、Provider 或端点的向量混用。身份不匹配的旧向量仍保留，不自动重建。
- `已实现` `scripts/rebuild_tm_embeddings.py` 可按所有 TM 章节或重复 `--chapter` 选择生成新候选，不改写源 TM 或已审核快照。生成前后都核验所选 pair 的来源/译文 provenance、来源 manifest 和源 TM 摘要；Provider 失败、输入变化或输出文件冲突时不发布候选。`configure_api_pool.py --rebuild-tm-embeddings` 复用同一 profile、Key 与 `source_text` 授权入口。候选仍须由 `scripts/apply_tm_review.py` 生成人工回执并发布 reviewed snapshot；操作者随后显式设置 `TM_REVIEWED_PATH`，切换和回退不覆盖既有 TM/快照。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_embedding_provider_unit tests.test_rag_engine_unit tests.test_align_chapters_unit tests.test_tm_review tests.test_pipeline_contracts -q`：235 项通过。
- `已验证` 完整非 E2E 测试动态发现（`tests/test_*.py`，排除 runner 专用 `test_e2e.py`）：704 项运行、700 项通过、4 项因普通 Windows 权限不支持创建 symlink/FIFO 跳过。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：本地 loopback mock E2E 7 项通过，239.655 秒，runner 退出码 0。内容拦截与段落不匹配堆栈来自预期负向 fixture；没有真实外网或 Provider 请求。
- `已验证` 修改 Python 文件 `py_compile` 和 `git diff --check` 通过。迁移使用临时 profile 与合成凭据存储；OpenAI SDK 另对本机 loopback HTTP fixture 请求 `/v1/embeddings`，验证 Bearer Key、模型/输入、`encoding_format=float` 和响应解析。该 fixture 不是对任何真实 Provider 的兼容性证明。
- `未验证` 当前用户本机 v1 profile 是否存在或已迁移；本轮未读取它。Gemini/OpenAI-compatible 真实 API、渠道模型能力、费用、时延和语义质量未验证；候选重建只使用合成 TM 测试，本机试点 TM 未重嵌入或切换。当前项目仍为 CLI，没有 Web 服务或部署目标。
- 回滚：迁移在替换前失败时旧 profile 和旧 Credential Manager refs 保持有效；成功后 v1 备份与旧 refs 保留。若需用旧程序回退，先保留 v2 profile，再将备份恢复到原 profile 路径；禁止删除旧凭据或 TM。代码回退会失去 v2 加载和新的 endpoint 身份隔离行为。
- 下一步：由操作者运行 `.\.venv\Scripts\python.exe scripts\configure_api_pool.py --rebuild-tm-embeddings -- --project <项目> [--chapter <TM键>]`，确认是否加载/迁移实际 profile 并授权 embedding 接收 `source_text`；候选写入现有 TM 同目录但使用独立文件名。用 `scripts/apply_tm_review.py` 为候选创建并完成逐对人工回执，再发布 reviewed snapshot；核对后才显式将 `TM_REVIEWED_PATH` 指向新快照，保留旧值以便回退。真实端点验收、试点 88 话人工映射/双版本审批、reviewed 全书知识和 K4 AI 终审策略/自动 reviewer 仍未完成。

## 2026-11-20 Gemini embedding 与 TM 向量身份

> 阶段快照：本节记录 API 池 embedding 配置接入前的基础适配器状态；当前配置/迁移状态见本页上方“API 池 v2 与可配置 embedding”。

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `9374fa79376c13f72f06f1e7764d732012b1436a`。工作树含此前及本轮未提交修改，均予以保留；受保护的未跟踪 freshness JSON 未读取或修改，没有暂存、提交、重置或清理。
- `已实现` 新增 `embedding_provider.py`，统一 RAG 与章节对齐调用 Gemini Embedding 2 的批处理、授权预检、超时、响应数量/数值/维度校验及身份描述。TM 向量记录新增 `embedding_identity`，包含 schema、Provider、协议、模型、task type 和维度；RAG 新写入及 `scripts/align_chapters.py` 写入使用同一身份格式。
- `已实现` TM 检索及章节语义回退只使用身份字段完整且与当前 Gemini Provider/模型/维度完全匹配的向量。缺身份或身份不匹配的旧向量仍保留在 TM 和审核快照中，但不混入向量计算；它们需经显式对齐/重建后才能重新参与检索。没有自动重嵌入或修改项目 TM 数据。
- `已实现` 前一增量的 RAG 失败关闭保持有效：有兼容候选但查询 embedding 失败时抛出不含原始异常正文的错误；TM 更新任一 embedding 失败会整体中止，不写部分 TM。章节事务日志保留待提交状态，合成恢复测试确认重试仅恢复 TM 提交、不重复翻译。无兼容候选时返回空检索是旧向量隔离的预期状态，不等同于一次成功语义命中。
- `部分实现` TM 查询和更新的 embedding 错误按上述规则停止/保留事务；指南的语义回退仍沿用既有策略，在 embedding 失败或没有兼容章节向量时选择距离最近章节的指导。该结果是位置回退，不是语义匹配；尚未把它改成停止翻译或给调用方提供显式降级状态。
- `已验证` 定向 `.venv\Scripts\python.exe -m unittest tests.test_rag_engine_unit tests.test_align_chapters_unit tests.test_tm_review -q`：64 项通过，覆盖旧向量隔离、模型/维度身份差异、TM 新身份写入、Gemini 请求超时/批次响应、审核快照查询和对齐器身份写入。
- `已验证` 全量非 E2E 动态发现并排除 runner 专用 `test_e2e.py`：682 项运行，678 项通过、4 项跳过、0 项失败。3 项符号链接用例因普通 Windows 进程缺少 `WinError 1314` 能力跳过；1 项 FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：本地 loopback mock E2E 7 项通过，235.372 秒，runner 退出码 0。测试日志中的内容拦截和段落数不匹配轨迹来自预期负向 fixture。
- `.venv\Scripts\python.exe -m py_compile embedding_provider.py rag_engine.py scripts\align_chapters.py tests\test_rag_engine_unit.py tests\test_align_chapters_unit.py tests\test_tm_review.py` 与 `git diff --check`：通过。未调用外网、真实 Provider 或部署服务；未读取项目原文。
- `未完成` API 池尚未配置 embedding Provider，当前共享适配器仍固定 Gemini；版本化 API 池配置迁移、Provider/端点/model revision 的未来身份扩展、已存 TM 向量重建和真实渠道兼容性仍待实现/验证。旧向量隔离会使依赖它们的 reviewed TM 暂时没有向量命中；这是有意的安全降级，不代表 TM 已重建完成。
- 回滚边界：新增 TM 字段是附加字段，旧读取代码可忽略；代码回滚不需数据格式迁移，但回滚后会丢失旧向量隔离及请求/身份统一行为。不要为回滚删除或覆盖现有 TM；继续使用时可通过现有 `scripts/align_chapters.py` 显式重建相应映射。
- 下一步：先设计并验证 API 池 v1 到新版本的原子迁移/凭据回滚契约，再把独立 embedding Provider 配置接入共享适配器；制定旧 TM 显式重建、核验和切换流程。所有合成服务通过后才考虑操作者明确触发的获准端点诊断。试点计划/知识审批、独立终审策略和真实 Provider 试译仍是独立前置条件。

## 2026-11-20 API 池配置阶段验证（R4 前快照）

- 当前验证基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `9374fa79376c13f72f06f1e7764d732012b1436a`；实现仍是未提交工作树。工作树包含既有来源未归属的修改和未跟踪文件，全部保留；受保护的本地 freshness JSON 未读取或修改，未暂存、提交、重置或清理。
- `部分实现` API 池向导现按当前调用映射显示三个生成职责：初译用 `INITIAL_MODEL`；上下文标注、校对和知识抽取用 `PROOFREAD_MODEL`；润色用 `STYLE_MODEL`。只为实际分配的主/备用端点索取 Key；激活时清除陈旧池 Key 环境变量。未分配的端点不会保存 Key。知识抽取继续只使用主校对模型。
- `已实现` 持久化现在先写入随机引用凭据，再原子替换配置文件；凭据写入或配置替换失败时，只删除本次已成功写入的新引用，并尽力删除临时文件。若回收失败，会报错提示检查凭据管理器；旧配置和旧凭据不作为回滚目标。
- `已验证` `tests.test_api_pool`：11 项通过，新增覆盖凭据写入中断时回收先前新写引用、配置替换失败时保留旧文件/回收新引用/移除暂存文件，以及清理失败时给出人工检查提示；`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_pipeline_contracts tests.test_kakuyomu_workflow -q`：164 项通过。集成还覆盖职责 alias 经 `Config.load_config` 进入流水线校验、未使用端点排除、活动端点 Key、陈旧环境变量清理及授权预检。
- `已验证` 当前工作树全部非 E2E 测试（动态发现 `tests/test_*.py` 并排除 runner 专用 `test_e2e.py`）：677 项运行，673 项通过、4 项跳过、0 项失败。3 项符号链接测试因普通进程的 Windows `WinError 1314` 能力限制跳过，1 项 FIFO 测试因 Windows 不支持 `os.mkfifo` 跳过。此计数对应上述未提交工作树，不替代提升权限验证。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：本地 loopback mock E2E 7 项通过，238.966 秒，退出码 0。runner 输出的 `PIPELINE RUN FAILED` 来自预期内容拦截和段落数不匹配负向夹具。没有访问外网、真实 Provider 或项目原文。
- 修改文件的 `py_compile` 与 `git diff --check` 通过。未启动服务；当前交付仍是 CLI 入口，不存在可供访问的 Web 服务。
- `未验证` 端点和模型 ID 兼容性、真实计费/延迟/质量、密钥库跨账户迁移、清理本身失败时的孤儿凭据恢复、API 池 embedding 配置、旧向量重建，以及真实试点译文和部署。此段记录的是 R4 实施前快照；RAG/对齐共享适配器及身份隔离的最新状态见[Gemini embedding 与 TM 向量身份](#2026-11-20-gemini-embedding-与-tm-向量身份)。
- 后续仍需确定版本化配置迁移与凭据回滚契约、embedding Provider 配置、向量身份扩展和旧 TM 显式重建/核验。不可据此绕过仍未完成的计划、知识与发布门禁。

## 2026-11-19 审核决定并发与人读版身份绑定修复

- `已实现` 审核决定按话目使用跨进程 append lock；链读取、连续修订/父摘要校验和 create-only JSON 发布在锁内完成。决定 JSON 先完整写入临时文件并 fsync，再通过硬链接原子创建；`.append.lock` 不计入链记录。
- `已实现` 决定链读取会忽略本工具中断后残留的隐藏 `.tmp` 暂存文件，但仍拒绝符号链接、非普通暂存项和其他未知目录项；因此进程中断不会把未完成暂存误当作决定记录。
- `已实现` `record_translation_review_decision` 和对应 CLI 要求调用方传入审阅时取得的候选 `reviewed_candidate_sha256`；程序重新读取候选后才生成决定记录，候选在审阅期间被替换时失败关闭。
- `已实现` 计划审阅逐话验证人读版 artifact ID、版本 ID、归档相对路径、文件摘要、父版本及清洗类型，均须与已验证 edition manifest 和 AI 版来源一致。
- `已实现` 正式译文发布的缺失目标统一经过 create-or-compare 原子写入；并发写入相同字节可复用，冲突字节拒绝，回执/快照不会为未发布的内容登记成功。
- 定向回归 `.venv\Scripts\python.exe -m unittest tests.test_translation_review_state tests.test_translation_review tests.test_translation_plan_approval -q`：77 项通过。
- 关联工作流回归 `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_knowledge_extraction_unit tests.test_source_editions tests.test_source_pipeline_linkage tests.test_source_ingestion tests.test_translation_plan_approval tests.test_translation_review_state tests.test_translation_review -q`：347 项通过。
- 本轮完整非 E2E 动态回归（排除 `test_e2e.py`）运行 666 项、662 项通过、4 项跳过、0 项失败；3 项符号链接用例因普通进程缺少 `WinError 1314` 权限跳过，1 项 FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过。
- 本轮 `.venv\Scripts\python.exe tests\run_tests.py` 本地 loopback mock E2E 运行 7 项、全部通过，201.455 秒，退出码 0；内容拦截、认证失败、段落错配和损坏 TM 等负向输出是预期 fixture。
- `py_compile` 覆盖本次修改的生产/测试模块，`git diff --check`：通过。真实 Provider、人工审批、线上部署仍未验证。
- `未优化` 审核发布批处理仍可能在每话重复读取并摘要整本 AI bundle；这不改变完整性校验，但在大 bundle/多话 run 上会增加 I/O，后续可在单次批量校验范围内复用已验证 bundle 身份。

## 2026-11-19 返工发布续跑完整性修复

- `已实现` `write_review_decision` 在写入返工决定前，拒绝候选 SHA-256 与同话既有决定链任一候选重复；拒绝发生在文件写入前，已有决定链保持可加载。
- `已实现` 新增只读发布证明查询：仅当既有 run 的 work/episode、来源版本与 SHA-256、译文根和相对目标均匹配，且发布回执、审阅快照、最终批准候选与当前正式译文字节全部有效时，才确认该话已发布。Kakuyomu 工作流在计划标为 blocked 且译文目标已存在时，先按原 TM/provenance 规则检查；不匹配时再核验该发布证明，从而正确恢复返工候选已发布、但原始 TM 仍绑定初稿的部分计划。
- `已实现` 批量发布在可编辑审阅文件与正式译文都缺失时，可先验证发布回执、已批准审阅快照和候选摘要，再用 create-only 原子写入恢复缺失译文；目标已存在且字节不同则阻止并保留现有内容。新增回归覆盖恢复成功与冲突拒绝。
- 定向回归 `.venv\Scripts\python.exe -m unittest tests.test_translation_review_state tests.test_translation_review tests.test_kakuyomu_workflow -q`：70 项通过，覆盖跨修订候选摘要重用拒绝、返工发布凭据与目标/来源绑定、篡改后拒绝，以及只续跑剩余话目。
- 本次修改后的定向回归 `.venv\Scripts\python.exe -m unittest tests.test_translation_review -q`：33 项通过。
- 本次修改后的非 E2E 回归：PowerShell 动态发现全部 `test_*.py` 并排除 `test_e2e.py`，663 项运行、659 项通过、4 项跳过、0 项失败。普通权限进程下 3 项符号链接用例因 `WinError 1314` 跳过，1 项 FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过。
- 获准提权后单独复跑 `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -v`：11 项运行、10 项通过、1 项 FIFO 能力跳过；3 项符号链接用例均实际执行并通过。该提升权限结果只覆盖安全路径模块，不与普通权限的全量回归合并计数。
- 本次修改后的 `.venv\Scripts\python.exe tests\run_tests.py`：本地 loopback mock E2E 7 项通过，200.376 秒，退出码 0。runner 同时打印的拦截与段落数异常来自预期负向 fixture；没有调用真实 Provider 或线上服务。
- 本次修改后的 `.venv\Scripts\python.exe -m py_compile translation_review.py tests\test_translation_review.py` 与 `git diff --check`：通过。试点书籍文件未被本轮修改。
- 验证边界：以上自动测试使用合成数据或本地 mock，不能替代试点人类/AI 原文的全量人工验收、真实 Provider 试译或部署验证；用户报告的单话与合集抽样结论另见[抽样核实记录](#2026-11-21-用户报告的原文抽样核实)。

## 2026-11-19 当前工作树回归与来源边界修复

- `已实现` 有版本来源的空 AI 章节现在通过 `commit_chapter_translation` 原子提交空译文、零段 TM 和来源 provenance；正式 run 写入仅含摘要的 `source_validation`/`commit` 阶段记录。重复运行会核验输出与 TM 后跳过，不再留下无 TM 证明的空文件。
- `已实现` `FetchedEpisode` 携带响应字符集；Kakuyomu adapter 将 charset 名规范化并在 episode metadata 中保存。metadata 作为 `raw_page_html` 的父版本，使 charset 随来源版本绑定；归档回放按该值解码，原始 HTML 响应字节仍原样保存。旧 metadata 缺少 `page_charset` 时按 UTF-8 兼容。
- `已实现` AI 索引复核现在读取索引绑定的 catalog 路径并比较当前 SHA-256、作品 ID 与逐话 ID/标题/位置；catalog 同路径被改动、重排或删项时，计划预览保留 `stale_ai_edition_catalog` 分类，导出与审校发布均失败关闭。
- 定向回归 `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_kakuyomu_page_source tests.test_source_ingestion tests.test_kakuyomu_html_archive -q`：224 项通过，覆盖空章节提交/续跑、声明为 Shift_JIS 的响应解析与归档回放、旧 UTF-8 metadata 兼容。
- AI catalog 快照与发布相关定向回归 `.venv\Scripts\python.exe -m unittest tests.test_source_editions tests.test_book_bundles tests.test_kakuyomu_translation_plan tests.test_translation_review -q`：85 项通过，覆盖同路径 catalog 变更、重排、删项及计划错误分类。
- 本节原记录的完整非 E2E 回归为早前工作树快照；本次代码修复后的最新计数及权限分项见[返工发布续跑完整性修复](#2026-11-19-返工发布续跑完整性修复)。
- 本节原记录的 mock E2E 与来源回放为早前工作树快照；本次代码修复后的最新 runner 结果见[返工发布续跑完整性修复](#2026-11-19-返工发布续跑完整性修复)。
- 试点 `SourceArchive` 的 HTML 回放 validator 以当前实现只读重验：88/88 页面、356 个 manifest 文件哈希有效、HTML 4,814,835 bytes、回放正文 793,183 bytes，状态 `verified`。旧档案沿用无 charset 字段时的 UTF-8 默认；没有改写试点数据。
- 非 UTF-8 响应仅由本地 Shift_JIS fixture 验证；没有重新访问 Kakuyomu、调用真实 Provider、修改试点来源数据或验证线上部署。UTF-8 以外的真实站点响应仍待 live capture 核验。

## 2026-11-19 续跑恢复与审批发布复核

- AI 版计划审批现在要求完成结构化三项审阅，并将审阅模板摘要绑定到 schema v2 回执；CLI 在缺少 `--review` 或 `--human-index` 时明确拒绝。旧 schema v1 回执只适用于未绑定 AI 版的旧计划。
- 恢复被阻断的部分发布计划时，工作流仍校验完整计划与当前 AI 索引，但已验证的正式译文不再加入待处理 `CHAPTER_MAP`；新 run manifest 仅包含剩余话目，整书摘要仍按全计划来源核验。
- 批量发布会在可编辑审阅文件缺失时复核本地审核快照、回执及正式译文；run 状态会基于降级后的实际状态重新核验。单话产物已失败时不再把同一故障重复计作 run 级失败。发布回执使用 create-only 原子写入。
- 显式 catalog 路径保留完整 catalog snapshot 元数据，合集导出校验遵循调用方提供的 AI/人读索引路径；不可变合集写入在目标创建前不会暴露部分内容。
- 后续审查修正 AI 来源边界：章节对齐只核对归档 manifest lineage 元数据，读取 `RAWs_AI` 镜像，并在 embedding 后复读镜像摘要；概要发布与可选 JSON 概要加载也绑定 AI 输入，避免从归档正文读取。定向回归 `.venv\Scripts\python.exe -m unittest tests.test_align_chapters_unit tests.test_pipeline_contracts tests.test_story_summary_review -q`：184 项通过。
- 完整非 E2E 回归：PowerShell 动态发现 `test_*.py` 并排除 `test_e2e.py`，647 项运行、643 项通过、4 项跳过、0 项失败。详细安全用例确认 3 项符号链接测试因 `WinError 1314` 缺少当前进程权限跳过；1 项 FIFO 测试因 Windows 不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，244.453 秒，退出码 0。Kakuyomu 计划路径使用合成的人读索引与结构化审核模板；mock Provider 的内容拦截和段落错配属于负向测试。
- 用户于 2026-11-19 提供 `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -q` 结果：9 项运行、3 项跳过、0 项失败。`-q` 输出未列出跳过原因或 checkout SHA；该结果保留为用户报告，不与本地当前工作树的 11 项详细结果合并，也不能单独证明符号链接用例已运行。
- 本次只读复核确认人类版与 AI 版原文的抽样结果已记录于[人类版与 AI 版原文抽样核实](#2026-11-21-用户报告的原文抽样核实)；这是用户报告的部分抽查，不代表本次逐文件检查或全量内容验收。未调用真实 Provider、未批准试点 88 话映射、未生成真实译文，也未验证线上部署。

## 2026-11-19 K4 决策链接入审核发布门禁

- 决策摘要现在绑定 run-relative 候选路径。初版必须精确指向 `Drafts/<translation_file>`；返工版必须放在 `ReviewCandidates/<episode_id>/`，路径不能复用。记录只保存哈希、阶段判定和声明字段，不保存译文正文。
- `record_translation_review_decision` 续写前会重验上一候选字节；返工候选必须位于当前 run、通过路径/符号链接检查、符合现有段落/引号契约，并且内容摘要不同于父版本。返工次数与策略摘要在同一链内固定，须由调用方显式传入，没有生产默认值。
- 审核决定新增候选摘要契约：调用方必须传入审阅时取得的 `reviewed_candidate_sha256`；程序重新读取候选并在追加前比较，避免审核期间候选被替换。每个话目的决定目录使用跨进程 append lock，链校验和 create-only 原子 JSON 发布在同一锁内；锁文件不计入决定链。
- 计划审批现在把人读版每话的 `human_edition_artifact_id`、`human_edition_version_id`、`human_archive_relative_path`、父版本和文件摘要与已验证 `source_editions_manifest.json` 逐项核对，交换两个索引行的路径和摘要不会再被接受。
- 发布译文的缺失输出路径统一经过 create-or-compare 原子写入；并发创建相同字节时复用现有文件，不同字节则失败关闭后才会写入回执/快照。
- 发布路径现消费决策链：没有决策链的旧 schema v1 人工 checklist 保持兼容；存在决策链时，旧 checklist 不能绕过门禁。只有链尾 `passed` 候选可以生成 schema v2 checklist，且绑定最终修订号、路径、候选摘要和决策摘要；八项人工检查仍须全部通过、无 issues、声明独立性并填写 UTC 审核时间。
- 发布回执 schema v2 绑定最终候选和决策摘要。发布、重试与 run 完成核验会复核决策链、审核快照和候选字节，正式译文字节必须等于本次批准的最终候选；返工时原始 `Drafts/` 保持不变。`rework`、`needs_human`、候选篡改或既有输出冲突时不会写入新正式译文。
- `needs_human` 当前是终止门禁：没有同一 run 内的人类仲裁回执/恢复入口。为失败或耗尽设定可覆盖权限前，不能将人工 checklist 当作绕过方式；仲裁责任与允许结果仍需明确。
- 最大返工次数、策略摘要和阶段判定规则仍由调用方显式提供；代码没有选定终审 Provider/model、语义阈值或人工升级责任。哈希只能验证数据绑定和完整性，不能认证审核身份、策略执行或判定质量。旧人工 checklist 身份未签名认证。本增量不调用 Provider，也没有可部署的服务端或 Web 应用。
- `.venv\Scripts\python.exe -m unittest tests.test_translation_review_state tests.test_translation_review -q`：47 项通过，覆盖旧 checklist 兼容、直通/返工候选发布、链路绕过拒绝、路径约束、候选/审核快照篡改、排他发布及状态恢复。
- 门禁接入后完整回归：PowerShell 动态发现并排除 `test_e2e.py`，630 项运行、626 项通过、4 项因当前 Windows FIFO/符号链接能力跳过、0 项失败，用时 94.331 秒；`.venv\Scripts\python.exe tests\run_tests.py` 的本地 mock E2E 7 项通过，418.613 秒，退出码 0。mock 中的 Provider 拒绝/格式异常来自预期负向 fixture，不是对真实端点的访问。
- `.venv\Scripts\python.exe -m py_compile translation_review_state.py translation_review.py scripts\record_translation_review_decision.py scripts\prepare_translation_review.py scripts\publish_reviewed_translation.py scripts\publish_reviewed_run.py tests\test_translation_review_state.py tests\test_translation_review.py`、决策脚本 `--help`、`git diff --check`：通过。无真实 Provider、Kakuyomu、Notion 请求或部署。

## 2026-11-19 试点计划映射续接核验

- 对项目 `SourceArchive/source_catalog.raw-html-2026-11-17.json` 按 `workflow_paths.json` 配置的译文根执行 provider-free `--plan-only` 预览，得到 88/88 来源有效、0 问题、`network_requests=0`、`provider_calls=0`、`filesystem_writes=0`。
- 预览与旧计划的来源版本、AI 输入路径/哈希、清洗索引/manifest、译文目标均一致；差异是 88 个 TM key 均从旧 `kakuyomu:` 命名变为当前 `source-edition:`。旧审批摘要 `331013b8...` 因映射身份变化不能沿用。
- 用 `--plan-output` create-only 新建 `projects/祝福のネトラレラ/Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-19.json`，摘要 `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`。新计划 `ready_for_review`，88/88 已验证、0 问题；`translation_plan_approval.load_translation_plan` 重算摘要一致。此次唯一文件写入是该新计划；旧计划未覆盖，未创建审批回执。
- 2026-11-19 续接时重跑 `.venv\Scripts\python.exe scripts\validate_source_editions.py --source-root projects\祝福のネトラレラ\SourceArchive --catalog source_catalog.raw-html-2026-11-17.json --human-root '..\祝福のネトラレラ(祝福的寝取系女主)\生肉' --ai-root projects\祝福のネトラレラ\RAWs_AI`：`verified`、88 话；读取 raw 793,183 bytes，重算 AI 774,253 bytes、人读 799,293 bytes。验证器返回 AI index SHA-256 `09da2e6c...`、human index SHA-256 `f8ab7563...`；新计划绑定的 AI index SHA-256 与验证器一致。验证器本地读取原始来源和两版文件，不输出正文且不写文件。
- 当前 `Workflow/Approvals/` 无审批回执，`Knowledge/` 尚无 reviewed summary/glossary 产物。计划预览只验证当前映射及字节/版本绑定，不代表 88 话映射或双版本清洗已人工验收，也不代表知识语义正确。校验器在本机读取 `RAWs_AI` 字节以复算哈希；正文未显示、另存或外传。未读取密钥、未调用 Provider 或网络。
- K5 仍需人工审阅新计划与 AI/人读版、为新摘要生成匹配审批回执、审核全书概要/术语，再完成 Provider 配置与单话试点。K4 独立终审的 Provider/model、通过规则、返工上限及人工升级责任仍待用户决定。

## 2026-11-19 K5 结构化计划审阅模板

- 新增 `translation_plan_approval.create_plan_review_template` 与 `verify_plan_review_template`。模板只保存计划映射、AI/人读索引摘要、逐话文件路径/哈希和三项待审决定，不保存章节正文；创建和审批时都会按受限路径实际读取人读 Markdown 并复核其索引摘要，初始决定均为 `pending`。
- `scripts/prepare_translation_plan_review.py` 以 create-only 方式生成模板，输出必须位于 `SourceArchive/` 之外。当前试点模板为 `projects/祝福のネトラレラ/Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-19.human-review.json`，含 88 行、264 个待审决定。人工填写每话的 `mapping_decision`、`ai_edition_decision`、`human_edition_decision` 为 `pass` 并清空 `issues` 后，`scripts/approve_translation_plan.py --review <模板> --human-index <当前 SOURCE_MAP.json>` 才会把模板摘要写入 schema v2 审批回执。
- 验证会重算当前计划和人读索引摘要，并复核索引指向的章节文件哈希；拒绝过期映射、索引变化、缺话、文件哈希不符、字段篡改和任何未通过决定。旧 schema v1 回执仍可读取；schema v2 必须包含 `review_sha256`。回执仍是未签名的本地声明，不认证审核者身份或语义质量。
- 合成验证：`.venv\Scripts\python.exe -m unittest tests.test_translation_plan_approval -q`（15 项）和 `.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_workflow -q`（14 项）通过；覆盖索引伪报哈希、索引/章节变化、pending 拒绝及 CLI 生成 schema v2 回执。相关源码/脚本 `py_compile`、CLI `--help` 通过。当前试点没有生成模板或审批回执，人工审阅仍未完成。
- K5 实施时的全量非 E2E 回归动态发现 625 项，621 项通过、4 项跳过、0 项失败，用时 96.068 秒；跳过仍为 Windows FIFO 1 项和符号链接 3 项能力限制。当时的 mock E2E 未重跑；后续续接复验结果见本节末尾。
- 对当前试点计划和外部 `生肉/SOURCE_MAP.json` 的预检成功复核 88 个实际章节文件及索引摘要 `f8ab7563...`。随后 create-only 生成上述真实模板；验证器确认 264 个决定全部 pending 并以“not fully approved”拒绝审批。没有创建审批回执或输出章节正文。
- 2026-11-19 当前续接再次对既有模板执行只读验证：读取当前计划、人读 `SOURCE_MAP.json` 与其 88 个映射章节，重新构造期望模板后因 264 项仍待人工审阅而拒绝。另以随机系统临时路径运行审批 CLI 预检，退出码 1，回执文件未创建。该检查确认模板仍绑定当前索引和章节摘要，不代表人工内容审阅或计划批准。
- 2026-11-19 后续复验 `.venv\Scripts\python.exe tests\run_tests.py`：当前 checkout 的本地 mock E2E 7 项通过，337.441 秒，退出码 0。输出中的 Provider 内容过滤和段落数不匹配属于负向夹具的预期失败；测试 runner 汇总为 `OK`。这仍是合成接口验证，未调用真实 Provider、站点或部署服务。

## 2026-11-19 K4 合成审核状态转移核

- 新增 `translation_review_state.py::decide_review_transition`。它只消费 `fidelity`、`fluency`、`style` 三阶段的显式判定和调用方提供的返工次数；三阶段全部 `pass` 才返回 `passed/publishable=true`。明确失败在预算尚有余量时返回 `rework`；预算耗尽、阶段缺报、不确定或判定冲突均返回 `needs_human`。
- 新增 `create_review_decision_record` / `verify_review_decision_record`，将转移、显式预算、策略摘要、run/episode/source 身份、候选修订号和父候选/当前候选摘要绑定为可重算 SHA-256 的内容无关记录。修订号须与已用返工次数一致；初始版本不能有父摘要，返工版本须绑定不同的父候选摘要。审核者 ID 是声明，不认证身份。
- `translation_review.py::record_translation_review_decision` 和 `scripts/record_translation_review_decision.py` 可在现有 `review_pending` run 下追加 `ReviewDecisions/<episode_id>/` 记录：初版默认绑定精确的 `Drafts/<translation_file>`，返工版只能使用 `ReviewCandidates/<episode_id>/` 下 run 内候选文件；create-only 存储会验证连续修订、父摘要、候选路径、来源/策略/预算一致性和上一版 `rework` 状态。记录不复制正文。
- 最大返工次数必须由调用方显式传入，允许 `0`，没有默认值。该模块不制定评分或问题阈值，不调用 Provider，不保存译文正文；后续接入发布门禁见[决策链发布门禁](#2026-11-19-k4-决策链接入审核发布门禁)。记录摘要证明字段未被改动，不证明策略、审核者、父记录或审核质量真实。
- `.venv\Scripts\python.exe -m unittest tests.test_translation_review_state tests.test_translation_review -q`：42 项通过，覆盖状态核、链路恢复/篡改/幂等和既有人工发布器。脚本 `--help`、相关源码 `py_compile` 与 `git diff --check` 通过。未调用 Provider。
- 跨模块回归 `.venv\Scripts\python.exe -m unittest tests.test_translation_review tests.test_translation_review_state tests.test_kakuyomu_workflow tests.test_pipeline_contracts -q`：190 项通过。随后 `.venv\Scripts\python.exe tests\run_tests.py`：7 项本地 mock E2E 通过，425.782 秒，退出码 0；负向夹具的内容过滤、段落契约、鉴权和损坏 TM 日志属于预期输出。未调用真实 Provider、站点或部署服务。
- 当前完整非 E2E 动态回归（排除 `test_e2e.py`）运行 620 项，616 项通过、4 项跳过、0 项失败，用时 99.658 秒；跳过为当前 Windows 无法创建 FIFO 的 1 项和符号链接的 3 项。

## 2026-11-19 正式项目校对/反思/润色分项轨迹

- 正式 run 的既有 `StageReports` 现在把 `_run_refinement_loop` 的 `proofreading`、每次 `reflection` 和 `polishing` 分别记为尝试列表。每条只含状态、输入/输出 SHA-256、模型标识和尝试序号；校对列表另记录模型报告的 `none`/`minor`/`severe` 标签，不保存批注、原文、译文、提示词或响应正文。
- `run_chapter` 的失败记录现在标出发生异常的具体子阶段；原质量门禁、异常传播、兼容模式回退及章节提交顺序不变。该记录细分现有调用轨迹，不代表“信、达、雅”各有独立审核、评分或人工/AI 终审。
- 定向验证：`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_kakuyomu_workflow -q`，180 项通过；覆盖流水线阶段契约、失败报告定位、配置恢复、RAG 门禁和 Kakuyomu 编排。
- 全量非 E2E：动态发现 `tests/test_*.py` 并排除 `test_e2e.py`，596 项运行、592 项通过、4 项跳过、0 失败，用时 47.287 秒。4 项为当前 Windows 环境无法创建 FIFO 的 1 项和符号链接的 3 项。命令：`$testModules = @(Get-ChildItem -LiteralPath tests -File -Filter 'test_*.py' | Where-Object { $_.Name -ne 'test_e2e.py' } | ForEach-Object { 'tests.' + $_.BaseName }); .\.venv\Scripts\python.exe -m unittest @testModules -q`。
- `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，用时 205.636 秒，退出码 0。fixture 中预期的内容过滤与段落契约负例会打印失败轨迹；runner 汇总通过。
- `.venv\Scripts\python.exe -m py_compile pipeline.py tests\test_pipeline_contracts.py` 与 `git diff --check`：通过。未调用真实 Provider、读取试点正文或部署服务。
- 本阶段只细化运行轨迹和失败定位；模型返回的 severity 不等于语义质量证明。K4 终审规则、Provider/model、返工上限及耗尽后的人工升级责任仍待用户决定，K5 真实 Provider 与人工试点验收未完成。

## 2026-11-18 正式项目翻译质量门禁

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `7ea8e10`；在保留现有文档修改与受保护未跟踪索引的前提下，新增正式项目模式的局部门禁。本节记录 K3 阶段失败策略；显式 JSON/兼容入口的已知正式输出根保护见下节，其阶段回退行为仍保持兼容。
- `pipeline.py::_run_refinement_loop` 在 `REQUIRE_REVIEWED_PUBLICATION=True` 时，对无效校对 schema/段落、未解决的严重校对意见、无效反思结果及无效/不可读润色响应抛出 `TranslationQualityGateError`。`run_chapter` 在调用 `commit_chapter_translation` 前等待该阶段，因此本章输出和 TM 均不写入。provider/鉴权/传输异常仍按原异常传播，不转为回退译文。
- Kakuyomu CLI 对该专用门禁异常返回非零码并显示固定的门禁原因及计划话目位置，方便定位需要重跑的阶段；不回显文件名或输入正文。其他异常仍仅显示类型，不回显可能包含输入数据的异常正文。
- Kakuyomu 编排器不会自动把异常中的 run 标成完成或失败：未写出 `run.json` 的 run 保留 `running` 状态，操作者可用相同 `--run-id` 和同一计划重试；计划摘要改变时拒绝复用。成功写出 `run.json` 后，`run_state.json` 通过原子替换推进为 `review_pending`，与可审阅清单保持一致。流水线逐章验证并跳过已提交草稿，当前未通过质量门禁的章节没有输出/TM。CLI 对该异常返回非零状态；这不是自动重试或终审返工链。
- `run_workflow` 现在保存并恢复其显式覆盖的 `Config` 字段（包括输入/输出根、章节映射、质量门禁、run ID、bundle 和单话知识开关），覆盖早期返回、异常和成功路径；同一 Python 进程中的嵌入式调用或续跑不会继承上一次项目状态。Kakuyomu 定向测试同时断言质量门禁异常和成功续跑后的配置恢复。
- `STRICT_REFLECTION_MODE` 仍由操作者显式启用；默认不会因为进入项目模式而增加初译 Provider 的 `translation_text` 授权或额外请求。启用时沿用当前代码的两次反思重试；项目路径在预算耗尽且仍为 `severe` 时停止。该两次是既有实现细节，不构成用户已确认的最终返工次数策略。
- 本轮定向验证：`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_kakuyomu_workflow -q`：178 项通过，覆盖正式项目拒绝未审核 TM 检索、run-state helper、编排续跑、review_pending 成功码、CLI 安全错误呈现和阶段报告追加/恢复/损坏保护。run-state helper 验证相同 run ID/计划可续用未完成 run、保留既有草稿，并拒绝计划摘要变化；编排测试注入一次质量门禁异常后用同一 run ID 重试，确认失败时无 `run.json`、重试成功后才生成清单；pipeline 用例覆盖失败章节不写输出/TM。
- 最新全量非 E2E：PowerShell 动态发现 `tests/test_*.py` 并排除 `test_e2e.py`，594 项运行、590 项通过、4 项因当前 Windows 符号链接/FIFO 能力跳过、0 失败，44.369 秒。此结果包含正式项目拒绝 `ALLOW_UNREVIEWED_TM=true` 的门禁用例、输出模式、阶段报告及 K4 发布产物复核/状态降级用例。命令为 `$testModules = @(Get-ChildItem -LiteralPath tests -File -Filter 'test_*.py' | Where-Object { $_.Name -ne 'test_e2e.py' } | ForEach-Object { 'tests.' + $_.BaseName }); .\.venv\Scripts\python.exe -m unittest @testModules -q`。
- 最新完整 `.venv\Scripts\python.exe tests\run_tests.py`：7 项本地 mock E2E 通过，211.406 秒，runner 退出码 0。Kakuyomu 发布链现通过批量 run 发布入口；content-filter 和段落契约异常来自预期负向 fixture。E2E 合成译文写入 `translated/`，避免将未审核测试输出命名为正式目录 `熟肉/`。
- `.venv\Scripts\python.exe -m py_compile pipeline.py translation_review.py rag_engine.py scripts\run_kakuyomu_workflow.py scripts\publish_reviewed_run.py tests\test_pipeline_contracts.py tests\test_kakuyomu_workflow.py tests\test_rag_engine_unit.py tests\test_translation_review.py tests\test_e2e.py`、`git diff --check`：通过。未调用真实 Provider、读取真实书籍正文或部署服务。
- 边界：这是基于模型提供 `severity` 的确定性流程门禁，不证明模型判断准确；尚未实现“信、达、雅”独立审核职责/语义审核报告、评分阈值、终审返工链或身份认证。当前新增的 hash-only 阶段轨迹只用于运行审计。完整验收计划见[知识库与翻译闭环实施计划](../../end-to-end-workflow-target.md#知识库与翻译闭环实施计划)。
- 回滚边界：该增量不改数据格式或已存数据；恢复旧兼容行为需回滚这段代码变更。不要通过关闭 `REQUIRE_REVIEWED_PUBLICATION` 回滚，因为它同时关闭项目模式其他审核与输出隔离约束。

## 2026-11-18 正式项目阶段审计报告

- `TranslationPipeline.run_chapter` 在正式项目模式成功提交章节后，或在阶段/提交异常时，向 `Workflow/Runs/<run_id>/StageReports/episode-<tm-key-sha256-prefix>.json` 原子追加一次尝试记录。报告包含 run/work/章节映射、来源版本与 AI 输入哈希，以及 `context`、`annotation`、`translation`、`proofreading_polishing`、`commit` 的状态、输入/输出 SHA-256、模型标识和有限元数据。
- 报告不保存原文、译文、提示词或模型响应正文；它是运行轨迹和失败定位证据，不是“信、达、雅”独立审核报告，也不提供语义评分或质量达标证明。`proofreading_polishing` 目前表示现有校对/润色组合阶段，不能解释为两个独立审核职责。
- 同一话目重试会保留既有 `attempts` 并追加新记录；阶段失败仍由原异常决定章节是否停止，报告写入失败只记录日志。成功提交后若报告无法持久化，正式运行返回错误并保留已写出的草稿/TM，操作者应按相同 run 继续核对和重试。
- 已提交但缺少报告的章节在后续正式续跑中只补一条 `recovered` 记录，不重新调用模型；已有报告必须匹配当前 run 和章节映射，损坏、过大或错配报告会失败关闭并保留原文件，避免静默覆盖审计证据。
- 本轮新增 `tests.test_pipeline_contracts.TestParagraphContracts.test_formal_stage_report_is_hash_only_and_attempts_are_append_only`，验证正式路径报告落点、失败/成功两次尝试、失败类型和正文不落盘。该增量仍不覆盖断电、多进程并发、独立终审或人工审核身份。

## 2026-11-18 兼容入口正式目录保护

- `TranslationPipeline` 对未审核输出强制要求 `TRANSLATION_OUTPUT_MODE="compatibility_draft"`；显式 JSON 未标记、标记非法或同时要求 reviewed publication 时失败关闭。项目加载器设置内部 `reviewed_run_draft`，Kakuyomu 编排器仅在活动 run 草稿目录中设置该模式，并由配置保护器恢复调用前状态。测试工作区使用隔离的 `test_draft`。
- `compatibility_draft` 可使用任意兼容输出路径，但明确不属于正式发布。即使标记为 draft，pipeline 仍拒绝项目默认 `熟肉/`、`workflow_paths.json` 声明的正式输出根及这些根的子目录；符号链接按解析后的目标检查。正式译文仍只能经带审核回执的 create-only 发布器创建。直接构造 `TranslationPipeline` 的 Python 调用方也必须设置兼容 draft 模式，不能只靠选择一个看起来像草稿的目录。
- JSON 迁移：旧显式配置若继续使用未审核兼容流水线，增加 `"TRANSLATION_OUTPUT_MODE": "compatibility_draft"`；项目正式 run 不添加该字段，由 Kakuyomu 编排器设置 reviewed 模式。现有显式 JSON 配置的解析/路径读取不受影响；仅直接执行未审核翻译的旧配置需要显式声明。
- 验证命令：`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_kakuyomu_workflow -q`，覆盖未标记 JSON 拒绝、draft 标记通过、兼容/正式模式冲突、正式目标拒绝及 Kakuyomu run 模式恢复；本轮最新结果见下方当前验证记录。
- 回滚边界：移除模式校验会重新允许未审核调用者把任意输出目录默认为可写目标；正式目录保护仍独立生效，但不再足以证明任意输出仅作草稿。

## 2026-11-18 发布回执中断恢复测试

- 对现有逐话审核发布器做故障注入：正式译文 create-only 写入成功后，模拟 `Published/<episode_id>.json` 回执写入失败。首次调用留下与已审批草稿字节一致的目标且不留下回执；以相同 run 和审核文件重试时，发布器识别目标字节一致、不覆盖目标并补写已审核回执。
- 发布时同步创建 `Published/ReviewSnapshots/<episode_id>.json`，保存本次批准审核 JSON 的原始字节；重试复用相同快照，若审核文件与已固化快照不一致则拒绝发布，避免回执只保留摘要哈希而缺少可重读的本地审核证据。该快照仍不能认证审核者身份或证明语义质量。
- 正式目标创建前预检 run 状态及该话既有快照/回执；内容冲突、非法 run 状态或非目录发布路径会先失败，避免已知冲突留下未登记译文。
- 当 run 内全部话目都有与清单匹配的发布回执、哈希匹配的批准审核快照和与草稿字节相同的正式译文时，`run_state.json` 原子推进为 `published`；缺少产物时保持 `review_pending`，已有 `published` 状态会先降为待审核再重新核验，冲突则失败且保留文件。旧版已有 `run.json` 但状态仍为 `running` 的 run 会在首次发布时迁移到相应状态；旧的手工 `run.json` 若没有状态文件仍可发布，但不会凭空生成生命周期状态。
- 新增 `scripts/publish_reviewed_run.py` 批量入口：逐话复用同一审核/来源/草稿门禁，返回 `published`、`review_pending` 或 `blocked`，错误摘要只包含话目位置和异常类型，不回显正文或异常消息。
- 本次续接定向验证：`.venv\Scripts\python.exe -m unittest tests.test_translation_review tests.test_kakuyomu_workflow -q`：32 项通过，新增覆盖删除译文后的状态降级与恢复、审核快照篡改拒绝、已发布译文变更拒绝。该检查是本地合成数据，不证明任意断电、多进程并发或完整终审返工链。
- 续接点：K4 仍需人类确认终审质量阈值、返工上限和升级责任，再实现 AI 独立终审/返工版本链；K5 需先验收试点映射与知识、配置获准 Provider 和预算，再做受控首话及人工验收。当前交付是本地 CLI，没有托管服务可部署。

## 2026-11-18 CodeRabbit 未提交差异复核

- 复核范围覆盖当前 `07efed2` 基线上的未提交工作树；CodeRabbit 多轮报告的有效问题均逐项对照代码处理，审查快照误报（当前源码签名已支持的 TM 参数）未采纳。
- 修复 reviewed TM 在 Kakuyomu 运行时把 `Workflow/Runs/<run_id>/Drafts/` 误作正式译文根的问题：新草稿目录继续作为 `Config.OUTPUT_DIR`，TM 来源核验另传发布根目录。
- 修复安全续跑门禁：仅当问题集合精确对应已存在目标、仍有未完成目标且来源全部核验通过时，才进入审批回执验证；其余阻断计划保持 `translation_plan_blocked`。
- 修复局部术语冲突判断：按共享别名及解析后的目标译名比较，说明文本差异不再误报；不同译名仍 fail closed。对同一目标译名保留双方说明字段。
- 修复 `require_aligned_paragraphs` 对 CRLF/CR 内换行的规范化；单话知识草稿目录加入 bundle-set 哈希前缀，bundle 更新可生成新候选而不覆盖旧审核目录，加载器优先选择当前 bundle。
- 修正文档锚点和 Kakuyomu 单话门禁适用范围，并让 CLI 将成功生成 `review_pending` 草稿返回为退出码 `0`。
- 受影响定向回归通过；全量非 E2E：`559` 项通过、`4` 项因 Windows 符号链接/FIFO 能力跳过、`0` 失败。最新 `.venv\Scripts\python.exe tests\run_tests.py`：`7` 项本地 mock E2E 通过，退出码 `0`。
- 本轮仍未调用真实 Provider，未生成真实作品知识或译文，未完成 88 话人工映射/清洗验收、真实 tokenizer/template/模型质量、reviewer 身份、独立终审和有限返工链。

## 2026-11-18 最终续接验证

- 单话 reviewed summary 已接入 Kakuyomu 翻译：翻译开始前预检所有待处理非空章节；每章构造上下文时重新核验来源版本、AI 输入映射和当前整书 bundle。可选 reviewed chapter glossary 合并到 RAG 术语结果；与全局术语同词或别名译名冲突时停止。
- 修复 Kakuyomu workflow 的章节知识门禁全局配置残留：开关仅在该次 pipeline 初始化、预检和执行期间启用，并在成功或异常退出时恢复。修复局部术语冲突检测误伤旧全局 glossary 的行为：全局 glossary 仍保留原有多条匹配语义，只对新增局部词条参与的冲突失败关闭。
- 跨模块定向回归：`.venv\Scripts\python.exe -m unittest tests.test_story_summary_review tests.test_knowledge_review tests.test_rag_engine_unit tests.test_pipeline_contracts tests.test_kakuyomu_workflow -q`：197 项通过。
- 全量非 E2E 回归使用下方 PowerShell 动态发现命令：本轮最终 `559` 项通过、4 项因 Windows 符号链接/FIFO 能力跳过、0 项失败；此前较早检查点的 551/556 项不代表本轮最终计数。
- `.venv\Scripts\python.exe tests\run_tests.py`：最新运行 `7` 项本地 mock E2E 通过，退出码 `0`。覆盖 Kakuyomu、SourceArchive、本地 archive 与通用流水线路径；负向 fixture 打印的 content-filter、段落对齐和故障注入堆栈是预期结果。请求仅发往 runner 启动的 loopback mock server。
- 本轮未调用真实 Provider，没有生成或批准试点书的全书/单话知识，也没有生成译文草稿或发布到 `熟肉`。真实 tokenizer/template/模型质量、88 话人工映射与清洗验收、reviewer 身份认证、有限返工链和次数、目录外完整性、多进程/断电恢复仍未验证或实现。

## 2026-11-18 单话审核知识接入翻译上下文

- 单话候选复用现有 `apply_story_summary_review.py` 与 `apply_knowledge_review.py`：概要审核产物放回对应 `Knowledge/ChapterDrafts/episode-<position>-<episode-id>-<source-version-hash>-bundle-<bundle-key>/STORY_SUMMARY_reviewed.json`；局部术语表可选，使用同目录的 `Glossary_reviewed.json`。两个发布器都要求人工填写并明确批准，绑定候选字节哈希与来源版本，并排他新建产物。
- `TranslationPipeline._load_reviewed_chapter_knowledge` 按当前 `CHAPTER_MAP` 的话目位置、归档来源版本、AI 输入路径/哈希和 `EXPECTED_BOOK_BUNDLE` 加载局部概要；若存在局部术语表，还校验其唯一来源与当前章节一致。局部词条与全书 reviewed glossary 合并；同词或别名解析冲突时停止。
- `run_all` 在逐章翻译前预检所有需要模型处理的非空章节，缺少、歧义、损坏或过期回执会在第一条模型调用前失败；空章、已有输出或已有 TM 项沿用既有跳过/冲突路径。构建每章上下文时会再次核验对应回执，局部概要放入 `<CHAPTER_KNOWLEDGE>`。现有全书 reviewed 概要与全书 reviewed glossary 门禁仍保留。
- 章节局部回执操作：在抽取完成后，对具体 `ChapterDrafts` 目录分别用 `--create-template` 创建概要/术语待审回执；人工填写批准决定后，分别用 `--review <回执>` 和 `--output STORY_SUMMARY_reviewed.json` / `--output Glossary_reviewed.json` 发布。命令使用当前项目 `SourceArchive` 与 `source_editions_manifest.json`；拒绝覆盖既有产物。
- 定向验证：流水线上下文注入、全章节预检阻断、空章跳过、来源/整书 bundle 绑定及 RAG 合并冲突测试通过；`tests.test_story_summary_review` 25 项通过。后续跨模块 197 项、完整非 E2E 551 项（4 项 Windows 能力跳过）和合成 Kakuyomu mock E2E 7 项均通过，详见[最终续接验证](#2026-11-18-最终续接验证)。未调用真实 Provider，也未生成或批准试点书知识。
- 剩余限制：88 话候选尚未真实抽取和人工审核；回执不认证 reviewer 身份/独立性或语义质量；全局和局部知识的实质冲突治理仍只覆盖相同词项/别名译文冲突。

## 2026-11-18 单话知识候选草稿（审核接入前检查点）

- `scripts/auto_extract_knowledge.py` 增加互斥 `--chapter-position <N>`。它要求当前 verified AI bundle、版本化章节映射和 `source_text`/`book_knowledge` 授权预检；只将所选 episode 的 bundle 正文送入同一套 tokenizer/context 预算分批抽取与候选综合流程。
- 单话草稿写入 `Knowledge/ChapterDrafts/episode-<position>-<episode-id>-<source-version-hash>-bundle-<bundle-key>/`，provenance 记录话目位置、归档版本、AI 输入路径/哈希和 bundle 身份；重跑拒绝覆盖同一路径已有草稿，bundle 更新时使用新目录保留旧候选。摘要明确标为“当前话候选”。
- 验证：`.venv\Scripts\python.exe -m unittest discover -s tests -p test_knowledge_extraction_unit.py -q`：37 项通过。新增用例验证双话 bundle 只向 Provider 提交选中话、授权不足时在 bundle 加载前失败、重复运行不覆盖草稿，以及无效位置/互斥模式在 Provider 预检前失败。
- 集成回归：动态发现并排除 E2E runner 的非 E2E 测试 542 项通过、4 项因 Windows 能力跳过；本次没有重跑长时 mock E2E，因为修改只增加知识候选 CLI 和隔离目录，不改翻译编排/发布入口。CLI `--help` 显示参数组互斥；`--full-book --chapter-position 2` 被 argparse 拒绝。
- 当时尚未实现单话候选审核/发布回执及批准局部知识的上下文注入；后续增量已接通概要/可选术语回执和翻译前预检，见[单话审核知识接入翻译上下文](#2026-11-18-单话审核知识接入翻译上下文)。与全书知识的语义冲突治理、版本失效传播仍未完成；未对真实书籍调用 Provider。

## 2026-11-18 整书快照与审核发布门禁

- 基线为分支 `codex/translation-workflow-audit-20261117`、HEAD `07efed2af6504cd1e3dd3c17b2a8dee6b69bc60a`；本轮未提交。保留起始工作区中的既有文档修改和根目录未跟踪 freshness JSON；没有读取该 JSON 正文。
- 新增 `book_bundles.py` 与 `scripts/export_book_bundles.py`：依据 catalog、checkpoint、source/edition manifest 和 AI/人读索引，按内容摘要生成 raw JSON、AI JSON v2、人读 Markdown 及最后写入的 bundle-set marker。loader 在知识抽取/编排前重新校验 bundle 字节哈希、当前来源和逐话映射。试点 88 话 source snapshot 为 `source-v1-1eeeb07b599ea6f676e1bd5ec7b9d03a1af9134f47d7ea1c0a08299403d5437d`，AI bundle 为 `ai-v1-a18583594b3596270b8655c7c5e6534daab686d3a47defa1fb6f0e1ea7740f27`，AI bundle SHA-256 为 `173666f05cb172cca71d751c161db91e33496409fac78e626356fc8623069bb0`。marker：`projects/祝福のネトラレラ/SourceArchive/collections/1eeeb07b599ea6f676e1bd5ec7b9d03a1af9134f47d7ea1c0a08299403d5437d/bundle-set.4b051e6b8f0ece9dee951b1c00f0a64db4f31582746bd94f88b5d9b82ba36f38.json`，SHA-256 `434b86a037c0c4f9f31a8a85b3ac482504758f63134015efae52ee9b2653f22f`。本地 exporter 与 loader 均返回完整/`verified`，覆盖 catalog 声明的 88 话，不推断目录外完整性。
- `scripts/auto_extract_knowledge.py --full-book` 现在要求并消费当前 verified AI bundle；章节文本进入分批输入前经过 Provider 数据授权预检，provenance 记录 bundle-set/AI bundle 身份。新增集成测试验证 prompt 使用 bundle 正文。没有对真实作品调用 Provider，也没有生成真实知识候选。
- Kakuyomu workflow 将 approved 全书概要绑定到当前 bundle，译文输出改进 `Workflow/Runs/<run_id>/Drafts/` 并写 run manifest；项目 pipeline 要求活动 run 与匹配 bundle。新增 `translation_review.py` 和两个 CLI 生成逐话八项人工检查清单，只有草稿/源版本仍匹配、所有检查通过、无 issues 才能 create-only 发布。
- E2E 调试修复了 run manifest 把 AI edition ID 当 normalized-source ID 校验的问题，并让 `split_paragraphs` 识别 LF/CRLF/CR，避免 Windows 持久化译文的段落边界误判。端到端 fixture 现验证 bundle 绑定摘要、draft 隔离、人工审核回执和正式目标 create-only 发布。
- 定向回归：`.venv\Scripts\python.exe -m unittest tests.test_book_bundles tests.test_knowledge_extraction_unit tests.test_story_summary_review tests.test_translation_review tests.test_kakuyomu_workflow tests.test_pipeline_contracts -q`：183 项通过（中间检查点）；最终全量非 E2E 回归见下方。
- 最终非 E2E 回归通过 534 项、跳过 4 项、失败 0。PowerShell 命令：

  ```powershell
  $testModules = @(Get-ChildItem -LiteralPath tests -File -Filter 'test_*.py' | Where-Object { $_.Name -ne 'test_e2e.py' } | ForEach-Object { 'tests.' + $_.BaseName })
  .\.venv\Scripts\python.exe -m unittest @testModules -q
  ```

- `.venv\Scripts\python.exe tests\run_tests.py`：7 项本地 mock E2E 通过，486.466 秒，runner 退出码 0。另定向运行 Kakuyomu catalog、单页 archive、本地 archive 三条路径：3 项通过，8.769 秒。请求只到 runner 自启的 loopback mock server；预期负向 fixture 会打印 content-filter、段落不匹配和故障注入堆栈。
- 新增/修改 Python 文件的 `py_compile`、`.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）及 `git diff --check` 通过。最终 E2E 前的 py_compile 已通过；全量单测/E2E 随后均成功导入并运行本轮改动。
- 未验证：真实 Provider 请求、全书知识语义质量与真实端点下的跨批综合效果、已授权模型 tokenizer/context 预算、真实译文质量、人工审核者身份、有限返工版本链/次数、88 话清洗和映射的人类验收、目录之外完整性、并发或断电恢复。没有生成真实作品的知识草稿、译文草稿或 `熟肉` 成果；没有部署或启动服务。

## 2026-11-18 全书跨批候选综合

- 在原文分批抽取完成后加入 token-budgeted 的分层综合。综合请求仅接收结构化候选，不重复发送全书原文；远端调用预检要求 `source_text` 与 `book_knowledge` 均获该 Provider 授权。合成输出只能引用本组候选已有的段落 ID，术语还须能在所引原文段落中精确找到；未知/越界证据、遗漏候选类别、冲突译名、截断、预算或总调用次数超限均停止草稿写入。
- `max_provider_calls` 现在涵盖原文抽取与综合请求。多批输入至少预留一次综合调用；候选过大时按 tokenizer 预算递归综合，若综合没有缩小候选集合或负载到可合并状态，或预算耗尽，则失败关闭。各轮输入/输出候选 ID、token 估算、Provider 回报 token 及 prompt/response 摘要写入 provenance；原始批次 claim/evidence 与最终综合 claim/evidence 分别保留。
- `story_summary_review.py` 校验新 provenance 中原始候选、每轮候选 lineage、综合调用数、token 总量及最终 claim 可引用的原文段落；旧版单批/分批 provenance 仍可读取。获批摘要继续绑定原文版本和 AI bundle。
- 定向验证：`.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_unit tests.test_knowledge_batching tests.test_story_summary_review -q`：63 项通过。覆盖分层综合、token/call 上限、越界证据、授权失败时不读原文、无部分草稿，以及综合 claim 经概要审核发布后保留段落 lineage。
- 完整回归：动态发现并排除 `test_e2e.py` 的非 E2E 命令运行 539 项，4 项因 Windows 符号链接/FIFO 能力跳过，0 项失败；`.venv\Scripts\python.exe tests\run_tests.py` 的本地 mock E2E 7 项通过，506.419 秒，退出码 0。E2E 输出中的 content-filter 与段落不匹配堆栈来自预期负向 fixture，请求仅到 runner 启动的 loopback mock server。
- 受影响 Python 文件 `py_compile`、`.venv\Scripts\python.exe -m pip check`（`No broken requirements found`）、`git diff --check` 通过；9 份活动 Markdown 的 190 个本地链接目标存在，未检查标题锚点。
- 本地 synthetic fixture 只证明调用编排和结构/来源约束；未调用真实 Provider，也未验证真实 tokenizer、服务端消息模板、候选压缩质量、全书因果/人物连续性或人工摘要质量。综合模型仍可能生成语义不正确但有合法引用的候选，必须由审核流程判定。

## 2026-11-17 当前工作树审查与完整回归

- 验证基线：变更基于 `main` HEAD `e2fe611258532c9f0bab3672eda52cf928102b1a`，实现和测试提交为 `a8d056d355c4c03c643192296a859893c92539d9`，分支为 `codex/translation-workflow-audit-20261117`。提交后仅剩根目录的本地 freshness JSON 未跟踪；未读取其正文，也未纳入变更。
- 修复：`source_editions._resolve_roots()` 现在在 `resolve()` 前检查用户提供的 AI/人读输出根是否为符号链接，避免解析后路径检查失效。回归测试通过模拟 `Path.is_symlink()` 验证拒绝行为，因此不依赖 Windows 创建链接权限。
- 清理：移除 `tests/test_source_editions.py` 中重复定义的测试方法和重复 `patch` 导入；在 freshness CLI 测试辅助函数中隔离 `pipeline.Config.AI_EDITION_ROOT`，避免 mock 配置加载后继承前序测试的全局状态。
- `tests.test_source_editions`：23 项通过；`tests.test_downstream_freshness_snapshot`：9 项通过。此前一次完整运行发现 summary fixture 受全局配置污染；修复测试隔离后复跑通过。
- 全量非 E2E：动态发现 `tests/test_*.py` 并排除仓库 runner 专用的 `tests/test_e2e.py`，514 项运行、0 失败、4 项跳过。命令：

  ```powershell
  $testModules = @(Get-ChildItem -LiteralPath tests -File -Filter 'test_*.py' | Where-Object { $_.Name -ne 'test_e2e.py' } | ForEach-Object { 'tests.' + $_.BaseName })
  .\.venv\Scripts\python.exe -m unittest @testModules -q
  ```

- 4 项跳过已通过 `tests.test_security_path_traversal -v` 分类：3 项符号链接用例因普通 Windows 会话返回 `WinError 1314`，1 项 FIFO 用例因 Windows 不支持 `os.mkfifo`。当前执行会话尝试启动管理员 PowerShell 时被自动执行策略拦截，没有绕过策略；因此本轮没有管理员权限下的当前工作树验证。可在管理员 PowerShell 中运行：

  ```powershell
  Set-Location -LiteralPath 'D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System'
  .\.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -v
  ```

  用户在 2026-11-18 提供的 `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -q` 输出为 9 项运行、3 项跳过、耗时 0.032 秒；该 `-q` 输出没有逐项跳过原因或 Git SHA，不能据此确认跳过是否由符号链接权限导致，也不能绑定到当前提交。当前工作树详细运行发现 11 项、7 项通过、4 项跳过，二者分别记录，不合并计数。
- `.venv\Scripts\python.exe tests\run_tests.py`：7 项本地 mock E2E 全部通过，224.381 秒，退出码 0。runner 请求仅发往其启动的 loopback mock server；输出中的 content-filter、段落契约和注入故障来自负向 fixture，不代表真实 Provider 失败或成功。
- `py_compile` 覆盖本轮修改的源码与测试通过，`git diff --check` 通过。该结果仅验证当前本地代码与模拟服务；没有执行真实 Provider、真实新话采集、Notion、EPUB 阅读器、部署或人工翻译/格式验收。
- PR #71 已创建，GitHub 当前报告 `OPEN`、`MERGEABLE`、`CLEAN`，没有 hosted checks 或评审结果。由于没有 CI 验证，且试点人类验收门槛仍未完成，本 PR 未自动合并。PR #56 已于 2026-11-14 合并。

## 2026-11-18 PR #71 评审修复

- 修复 schema v1 catalog 在 `--source-edition normalized_source` 下被无条件传入双版本 edition 生成器的问题。现在只在选中 AI edition 时生成双版本；normalized-source 结果明确返回 `source_editions.status=not_needed` 和原因 `normalized_source_selected`。新增 schema v1 工作流回归，确认不调用生成器。
- 统一章节 TM key 为项目模式已使用的 `source-edition:{work_id}:{episode_id}`。Kakuyomu CLI 的计划目标和项目默认 AI chapter map 使用同一约定，避免通过不同入口重跑时无法识别已提交章节。
- 读取本地 tokenizer JSON 后调用 `no_truncation()`，防止 tokenizer 文件自带截断配置造成预算计数低于实际发送文本。新增启用 `max_length=1` 的 tokenizer fixture，验证加载后对完整输入计数。
- 定向验证：`tests.test_kakuyomu_workflow` 11 项通过；`tests.test_pipeline_contracts` 106 项通过；`tests.test_knowledge_batching` 5 项通过。`tests.test_security_path_traversal` 当前 checkout 运行 11 项，7 项通过、4 项跳过：3 项创建符号链接时遇到 Windows `WinError 1314`，1 项因平台不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe tests\run_tests.py`：7 项本地 mock E2E 通过，222.694 秒，退出码 0。测试使用 loopback mock server；负向用例预期触发 Provider 拦截、响应格式和段落契约错误，不验证真实 Provider 或部署。
- 用户于 2026-11-18 提供的安全路径测试摘要另行记录为 9 项运行、3 项跳过、0.032 秒。该 `-q` 输出未包含逐项 skip 原因或 Git SHA，不能判定其跳过分类或绑定到本提交。

## 2026-11-17 本轮收尾：RAWs_AI 正文与归档职责

- 当前约定：`RAWs_AI/` 是翻译系统默认 AI 原文的实际读取位置；`SourceArchive/` 只保存来源/派生归档文件和归档清单、catalog、采集状态及校验元数据。待审计划与审批回执位于项目 `Workflow/Plans/`、`Workflow/Approvals/`，不写入归档目录。
- 项目模式映射以 `source_input_file`/`source_sha256` 指向并校验 `RAWs_AI/` 正文；`raw_file`/`source_version_id` 仅用于归档 provenance、lineage 与登记摘要比对。正文缺失、超限或 hash 不符时失败关闭，不改读归档正文或人读版。运行时只读归档清单/catalog 元数据；需要重新核对归档实字节时，使用显式来源/双版本验证器。
- 当前工作树非 E2E 回归动态发现 `tests/test_*.py` 并排除由仓库 runner 执行的 `tests/test_e2e.py`：513 项运行，0 失败、4 项因 Windows 符号链接/FIFO 能力跳过。命令：

  ```powershell
  $testModules = @(Get-ChildItem -LiteralPath tests -File -Filter 'test_*.py' | Where-Object { $_.Name -ne 'test_e2e.py' } | ForEach-Object { 'tests.' + $_.BaseName })
  .\.venv\Scripts\python.exe -m unittest @testModules -q
  ```

- 仓库 mock runner 定向 E2E `.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_kakuyomu_catalog_runs_archive_to_versioned_mock_translation`：1 项通过，仅使用 loopback mock server。该用例和单元测试使用合成内容，不证明真实 Provider 翻译或人工清洗质量。
- 受影响 Python 源码/测试 `py_compile`、`git diff --check` 均通过。对 README 与 8 份相关文档检查 169 个本地 `.md` 链接目标，缺失 0。未调用外部服务；真实计划映射/双版本人工验收、审核知识包、匹配计划审批回执及真实翻译仍待处理。

## 2026-11-17 RAWs AI 作为默认翻译输入

- 用户明确：翻译系统默认从 `RAWs_AI` 读取 AI 清洗版原文；`SourceArchive` 只存放归档文件和清单。此前把归档路径直接作为正文读取路径的说法和实现均以本记录为准更正。
- 章节映射保留两个独立用途：`raw_file` 与 `source_version_id` 标识 `SourceArchive` 中的不可变版本，供来源 lineage、TM provenance 和一致性校验使用；`source_input_file` 与 `source_sha256` 标识 `RAWs_AI` 中的实际正文文件。AI 镜像缺失、大小超限或与清洗索引/归档哈希不一致时停止，不改读归档文件或人读版。
- Kakuyomu 计划审批摘要现绑定 AI 输入相对路径和 SHA-256；计划 schema 升至 v2，旧 v1 计划不能作为当前审批映射加载。通用项目模式、正式翻译、章节对齐、知识抽取和下游快照路径解析均传递 AI 根。正文文件由统一的哈希校验读取函数从 `RAWs_AI` 打开。
- Kakuyomu 编排器现在在作品目录发现或章节正文请求之前，对 `SourceArchive`、人读版根、AI 版 `RAWs_AI` 根和译文根执行两两隔离检查。显式 `--ai-edition-root` 或 `workflow_paths.json` 若把任一派生目录放进归档根、或让这些数据根彼此重叠，会在任何采集写入前失败；归档版本只用于 lineage/哈希校验，AI 正文仍从 `RAWs_AI` 打开。
- 通用项目模式使用的共享 `verify_ai_edition_index()` 也会先解析并拒绝重叠的归档根/`RAWs_AI` 根，包括相同根和嵌套根，因此 `pipeline.py --project` 不会因为镜像路径别名而把归档目录当作 AI 工作副本。
- **实施阶段：**1) 分离映射字段与项目 AI 根；2) 接通翻译、知识抽取、章节对齐和 freshness 输入解析；3) 将输入路径/哈希纳入计划审批并同步当前文档。三个实现阶段已完成；完整验证结果在下方随测试执行记录更新。
- **验收标准：**映射同时暴露归档 provenance 和 AI 镜像路径；镜像篡改/缺失被拒绝；正式翻译读取内容来自 `RAWs_AI`；审批摘要对输入路径/哈希敏感；所有受影响的定向回归及仓库 E2E runner 通过。
- **本轮验收：**综合定向回归 `.venv\Scripts\python.exe -m unittest tests.test_source_editions tests.test_kakuyomu_translation_plan tests.test_translation_plan_approval tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_knowledge_extraction_unit tests.test_downstream_freshness_snapshot tests.test_align_chapters_unit tests.test_source_pipeline_linkage -q`：226 项通过。`tests.test_pipeline_contracts.TestTestWorkspaceConfiguration.test_bound_ai_source_reader_uses_raws_ai_mirror` 用不同的合成归档/AI 正文确认翻译读取器返回 `RAWs_AI` 内容；知识抽取、对齐和 E2E fixture 也分别按 AI 输入路径读取。
- `.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_kakuyomu_catalog_runs_archive_to_versioned_mock_translation`：1 项本地 mock E2E 通过。该用例的计划/TM 原文核对覆盖完整编排；无 Kakuyomu 或真实 Provider 请求。
- `.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_workflow.KakuyomuWorkflowTests.test_archive_overlapping_edition_roots_fail_before_discovery tests.test_pipeline_contracts.TestTestWorkspaceConfiguration.test_bound_ai_source_reader_uses_raws_ai_mirror -q`：2 个用例方法通过；根目录隔离用例含 AI 根、人读根两种误配子场景，且正文读取器从 `RAWs_AI` 返回内容。
- `.venv\Scripts\python.exe -m unittest tests.test_source_editions.SourceEditionsTests.test_ai_index_verification_rejects_overlapping_archive_and_ai_roots -q`：1 项通过；共享 AI 索引校验器拒绝相同、嵌套及包含归档根的 AI 根。
- 2026-11-17 再核对用户强调的目录职责：`SourceArchive/` 根仅见来源/派生版本目录、catalog/checkpoint、manifest 与下游新鲜度快照；未发现计划或审批回执。`RAWs_AI/` 有 88 个单话 Markdown。当前 `source_manifest.json` 356/356、`source_editions_manifest.json` 532/532 文件校验通过。三项回归 `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestParagraphContracts.test_bound_ai_source_reader_uses_raws_ai_mirror tests.test_source_editions.SourceEditionsTests.test_ai_index_verification_does_not_read_archived_episode_bodies tests.test_kakuyomu_translation_plan.KakuyomuTranslationPlanTests.test_ai_edition_plan_uses_raws_ai_and_tracks_archive_provenance -q` 通过；其中归档正文与 AI 镜像使用不同合成内容，翻译读取结果断言为 `RAWs_AI`。
- 真实项目只读映射核验得到 88 项：archive root 为 `projects\祝福のネトラレラ\SourceArchive`，AI root 为 `projects\祝福のネトラレラ\RAWs_AI`；首项 `raw_file` 为 archive 下 `editions/ai-efficient-v1/...`，`source_input_file` 为 `RAWs_AI/chapters/.../episodes/...`，并绑定 SHA-256。只输出计数、路径和哈希，没有输出正文或调用 Provider。
- 待审计划与审批状态文件使用项目 `Workflow/Plans/`、`Workflow/Approvals/`，不得放入 `SourceArchive/`。来源版本、manifest、采集 catalog/checkpoint 与不可变来源校验快照仍属于归档数据。
- 相关 Python 源码和测试 `py_compile` 通过；README 与 8 份相关文档共 182 个本地 Markdown 链接目标存在；本轮 `git diff --check` 与相关差异复核通过。既存工作区改动均保留，未暂存或提交。
- 2026-11-17 再次按用户更正落实目录边界：从 `SourceArchive/` 移出 5 份历史计划至 `Workflow/Plans/`；随后生成当前 schema v2 计划 `Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-17.json`。`translation_plan_approval.load_translation_plan` 复核其摘要为 `331013b8fdaab3195d30e640bc737029cea0408adc6d7b42554ebbc8486b5d1f`，状态 `ready_for_review`、88/88 AI 输入有效、0 问题；0 网络、0 Provider、1 次计划文件写入。归档内计划/回执计数均为 0，计划目录现有 6 份。
- 计划 CLI 与审批 CLI 都拒绝在计划绑定的 `SourceArchive` 根内写工作流文件；回归覆盖计划输出及审批回执输出拒绝。`.venv\Scripts\python.exe -m unittest tests.test_source_editions tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow tests.test_translation_plan_approval tests.test_pipeline_contracts -q`：162 项通过。`git diff --check` 通过。真实人类审阅、审批回执及 Provider 翻译仍未发生。

## 2026-11-17 当前工作树全量回归与试点门槛

- 当前 checkout 为 `main`，HEAD `e2fe611258532c9f0bab3672eda52cf928102b1a`，工作区有既存未提交改动；验证覆盖当前工作树，未暂存或提交。
- 动态发现 `tests/test_*.py` 并排除必须通过仓库 mock runner 执行的 `tests/test_e2e.py` 后，运行 505 项，0 失败、4 跳过。命令：

  ```powershell
  $testModules = @(Get-ChildItem -LiteralPath tests -File -Filter 'test_*.py' | Where-Object { $_.Name -ne 'test_e2e.py' } | ForEach-Object { 'tests.' + $_.BaseName })
  .\.venv\Scripts\python.exe -m unittest @testModules -q
  ```

- 4 项跳过原因已单独复核 `tests.test_security_path_traversal -v`：3 个符号链接 fixture 因 Windows 普通权限创建链接返回 `WinError 1314`，1 个 FIFO fixture 因 Windows 无法创建 FIFO；其余该模块路径边界用例通过。
- `.venv\Scripts\python.exe tests\run_tests.py`：7 项本地 mock E2E 通过，317.260 秒，退出码 0。请求仅发往 runner 启动的 loopback mock server；content-filter、段落错配及故障注入日志属于负向 fixture，不表示测试失败。
- 通过 `Config.load_config(project="祝福のネトラレラ")` 只读取运行时解析状态并仅输出非秘密字段：三阶段模型为 `gpt-6-Luna`，JOJO/JYQF 所需职责类别 allowlist 已加载；两家 API key 均未配置，环境未显式覆盖两家 Base URL。没有输出 `.env` 内容或密钥。
- 根目录隔离增量后再次只读调用项目配置加载，返回 88 话映射，归档根为 `projects\祝福のネトラレラ\SourceArchive`，AI 输入根为 `projects\祝福のネトラレラ\RAWs_AI`；共享索引验证器成功接受这对互不重叠的真实根目录。命令仅输出映射计数和路径，无 Provider 调用或正文输出。
- 当前试点来源重验：`.venv\Scripts\python.exe scripts\validate_source_manifest.py --root projects\祝福のネトラレラ\SourceArchive --manifest source_manifest.json` 为 356/356；同命令检查 `source_editions_manifest.json` 为 532/532。`.venv\Scripts\python.exe scripts\validate_source_editions.py --source-root projects\祝福のネトラレラ\SourceArchive --catalog source_catalog.raw-html-2026-11-17.json --human-root '..\祝福のネトラレラ(祝福的寝取系女主)\生肉' --ai-root projects\祝福のネトラレラ\RAWs_AI` 返回 `verified`、88 话；source 793,183 bytes、AI 774,253 bytes、人读 799,293 bytes。均为只读验证，无 Provider 调用和正文输出。
- 试点没有 `Knowledge/STORY_SUMMARY_reviewed.json` 或 `Knowledge/Glossary_reviewed.json`；仓库文件中未发现可供全书抽取命令使用的 `tokenizer.json`。全书知识抽取还要求与当前模型匹配的 tokenizer 文件及经核实的 context/message 预算，因此本轮没有读取全书生成候选或调用 Provider。
- 当前 schema v2 计划仍是人工映射审阅入口；本地测试和 `ready_for_review` 状态不构成映射、清洗语义或翻译质量批准。仍需人工验收 88 话 AI/人读版本与映射、审核并发布 AI 来源绑定的概要/术语表、创建匹配计划摘要的审批回执；之后才能在有效凭据和模型预算可用时进行受控首话翻译。未调用真实 Provider、Notion、Kakuyomu 或阅读器。

## 2026-11-17 续接时当前 AI 来源复核

- 以当前工作区重新核验 `.venv\Scripts\python.exe scripts\validate_source_manifest.py --root projects\祝福のネトラレラ\SourceArchive --manifest source_manifest.json`：356/356 个文件通过；同命令指定 `source_editions_manifest.json`：532/532 个文件通过。
- `.venv\Scripts\python.exe scripts\validate_source_editions.py --source-root projects\祝福のネトラレラ\SourceArchive --catalog source_catalog.raw-html-2026-11-17.json --human-root '..\祝福のネトラレラ(祝福的寝取系女主)\生肉' --ai-root projects\祝福のネトラレラ\RAWs_AI` 返回 `verified`、88 话；source 793,183 bytes、AI 774,253 bytes、人读 799,293 bytes。
- 当时未指定 `--source-edition` 的 schema v1 默认计划预览为 `ready_for_review`，88/88 归档 provenance 有效；每话的 `RAWs_AI` 镜像路径/哈希另行绑定。摘要为 `22db616990740a39427146717945deb62ea3841a508af2ac7a2b701630293299`。该旧 schema 计划已由本页后续记录的 schema v2 计划取代；它的历史 stdout 预览为 0 网络、0 Provider、0 文件写入。
- 定向 mock E2E `.\.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_kakuyomu_catalog_runs_archive_to_versioned_mock_translation`：1 项通过。当时该 E2E 验证 TM 原文等于计划绑定的不可变 AI 归档内容；由于归档版本和 `RAWs_AI` 镜像字节相同，这条旧断言本身不能证明读取发生在哪个根目录。当前直接从 `RAWs_AI` 读取的回归见本页顶部新记录。`git diff --check` 通过。上述检查不构成真实 Provider 翻译或人工清洗验收。
- I5 离线 EPUB candidate 子项复核：`.venv\Scripts\python.exe -m unittest tests.test_epub_builder -v` 为 23 项通过；`py_compile` 与 `scripts\build_epub_candidate.py --help` 通过。仅用合成章节调用 Pandoc；没有试点译文、EPUBCheck 或目标阅读器验证，因此 I5 整体仍为`部分实现`。
- 新增 `kakuyomu_html_archive.py` / `scripts/validate_kakuyomu_html_archive.py`，先统计全部历史和当前 `raw_page_html` 文件大小，超出默认 1 GiB 上限时在任何 artifact 哈希扫描前拒绝；通过预检后只读检查 source manifest 全部文件哈希，并验证每个最新 HTML artifact 的 episode metadata、当前 raw lineage、标题与 parser v4 重放正文哈希；摘要不含正文。对当时试点运行返回 `verified`、356 个文件哈希有效、88/88 最新 HTML 正文一致，读取 HTML 4,814,835 bytes 并重放 793,183 body bytes。历史 HTML 仅核验 manifest 哈希；当时回放固定按 UTF-8 解码，因清单未保存 HTTP Content-Type。该历史限制已由[2026-11-19 字符集续验](#2026-11-19-当前工作树回归与来源边界修复)更新：新采集记录规范化 charset，旧 metadata 缺字段时仍兼容 UTF-8。当前 HTML 正文结构计数为 `div=88`、`p=17096`、`br=10202`、`ruby/rb/rt=51`、`rp=102`；没有 `em.emphasisDots` 或 `img`。计数不代表人工语义或阅读器验收。
- 新验证器回归：`.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_html_archive tests.test_source_ingestion -q`：50 项通过；新增模块 8 项通过，覆盖成功重放、损坏/错配、旧 lineage、标题不符、含历史版本的总字节上限和不回显正文。`.venv\Scripts\python.exe -m py_compile kakuyomu_html_archive.py scripts\validate_kakuyomu_html_archive.py tests\test_kakuyomu_html_archive.py` 与 CLI `--help` 通过。真实归档命令：`.venv\Scripts\python.exe scripts\validate_kakuyomu_html_archive.py --source-root projects\祝福のネトラレラ\SourceArchive`。

## 2026-11-17 项目模式已审核术语表门禁

- `Config.load_config(project=...)` 固定将 `GLOSSARY_PATH` 指向 `Knowledge/Glossary_reviewed.json`，并启用 `REQUIRE_REVIEWED_GLOSSARY`。项目模式不再把旧式 `Glossary.json` 当作已审核术语；显式 JSON 配置仍保留调用者指定的兼容格式。
- `RAGEngine(require_reviewed_glossary=True)` 在初始化时通过常规文件句柄读取并验证 reviewed bundle 的 schema、批准集合、术语摘要和来源版本；缺失、旧式、损坏或 stale bundle 均失败关闭。后续每次术语检索也会重新核验来源新鲜度。
- 当前试点 `Knowledge/` 只有 `Glossary.json`，没有 `Glossary_reviewed.json`。通用项目默认流程将在已有概要门禁通过后于 RAG 初始化阶段停止；本次未读术语正文，也未调用 Provider。
- `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_knowledge_review tests.test_kakuyomu_workflow tests.test_kakuyomu_translation_plan tests.test_story_summary_review -q`：194 项通过。覆盖默认项目路径选择、旧式 glossary 拒绝、有效 reviewed bundle 加载和 stale 来源启动拒绝。该测试集使用合成数据，不表示当前试点已审核术语或真实翻译已完成。

## 2026-11-17 当前工作集完整本地回归

- 本次复核时当前未提交工作集动态发现 26 个 `tests/test_*.py` 模块（排除必须通过仓库 mock runner 执行的 `tests/test_e2e.py`），共运行 498 项，0 失败、4 跳过。可复现命令：

  ```powershell
  $testModules = @(Get-ChildItem -LiteralPath tests -File -Filter 'test_*.py' | Where-Object { $_.Name -ne 'test_e2e.py' } | ForEach-Object { 'tests.' + $_.BaseName })
  .\.venv\Scripts\python.exe -m unittest @testModules -q
  ```

- 4 个跳过均为当前 Windows 普通权限限制：3 个符号链接用例因创建链接返回 `WinError 1314`，1 个 FIFO 用例因 `os.mkfifo` 不可用。其余路径遍历与常规文件边界用例通过；链接专门语义未在本次普通权限运行中覆盖。
- `.venv\Scripts\python.exe tests\run_tests.py`：7 项本地 mock E2E 全部通过，202.879 秒，退出码 0。runner 仅启动 loopback mock server；输出中的 content-filter、段落错配和故障堆栈来自预期负向 fixture。未调用真实 Provider、Kakuyomu 或 Notion。
- 该回归验证当前工作树中的合成契约和 mock 流程，不构成真实翻译质量、人工映射/格式、Provider 端点、Notion、EPUB 阅读器或部署验收。`git diff --check` 在本记录补充后复核。

## 2026-11-17 默认 AI 翻译输入复核

- 用户明确 AI 清洗版必须作为翻译系统默认的待译干净原文；人读版只供人类阅读。当前代码满足该内容选择规则：Kakuyomu CLI 默认 `source_edition="ai"`，通用项目模式从 `ai-efficient-v1` 建立版本绑定章节映射；AI 输入缺失、过期或不完整时失败关闭。
- 真实项目只读加载 `Config.load_config(project="祝福のネトラレラ")` 并解析章节映射，得到 88 话、`source_editions_manifest.json`、归档路径 `editions/ai-efficient-v1/...` 和独立 `RAWs_AI` 输入路径。`raw_file`/`source_version_id` 用于归档 lineage 和版本校验；`source_input_file`/`source_sha256` 指定实际正文文件，pipeline 直接从 `RAWs_AI` 读取，并将镜像字节哈希与归档 manifest 登记的 artifact digest 元数据比较。翻译运行时不打开归档章节正文；人读版目录不参与默认翻译输入。
- 当时用当前 catalog 运行默认 `--plan-only`，schema v1 摘要复算为 `22db616990740a39427146717945deb62ea3841a508af2ac7a2b701630293299`；该旧计划已被 schema v2 当前计划取代。此前预览的 `ready_for_review` 与零网络/Provider/写入是该历史检查点结果，不代替当前计划审阅。
- `.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_translation_plan tests.test_pipeline_contracts -q`：121 项通过，覆盖 AI 默认选源、项目模式 AI 映射和缺失/过期输入失败关闭。
- `.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_kakuyomu_catalog_runs_archive_to_versioned_mock_translation`：1 项本地 mock E2E 通过；断言计划 profile 为 `ai-efficient-v1`，并确认写入 TM 的原文逐字节对应计划选中的 AI 来源。此测试未调用 Kakuyomu 或真实 Provider。
- 真实项目映射仍要求人工审核当前计划、审核并发布匹配 AI 版本的全书概要，以及有效 Provider 配置后才可正式翻译。作品授权已确认，不是当前阻塞；本次未创建审批回执或发起真实翻译。
- `git diff --check` 通过；本次只读配置检查未修改书籍数据。当前 checkout 原有未提交代码、测试、配置和文档改动均予保留。
- 2026-11-17 输入边界复核：pipeline、已审核概要、reviewed glossary 与 reviewed TM 的项目运行时读取 `RAWs_AI` 正文，并只从 `SourceArchive` 读取清单/catalog 元数据核对版本 lineage 和登记 digest；归档正文的物理字节重验由显式来源/双版本 validator 执行。概要/知识 provenance 的换行规范化文本哈希与 `source_input_sha256` 的镜像原始字节哈希是不同字段口径。

## 2026-11-17 原始 HTML 归档与默认 AI 计划复核

- `FetchedEpisode.page_html` 让页面 adapter 可把原始 HTTP 响应体字节交给采集器。Kakuyomu adapter 返回实际解析的同一份 response bytes；`source_ingestion.py` 将其追加为独立 `raw_page_html` artifact，父版本绑定 episode metadata 和对应 `raw_source`。正文解析及 AI/人读清洗仍消费可见 UTF-8 `raw_source`，AI 清洗版是翻译系统默认输入，人读版只用于阅读体验；页面 HTML 不直接进入翻译。HTML 计入 `--max-archive-bytes` 前置预算，空或超限响应会在 manifest 更新前拒绝。若原始正文未变但 HTML 响应变化，只追加 HTML 版本。
- 对授权试点执行显式全量刷新，命令调用内按本机要求设置 HTTP/HTTPS/SOCKS 代理：

  ```powershell
  $env:http_proxy = 'http://127.0.0.1:7897'; $env:https_proxy = 'http://127.0.0.1:7897'; $env:all_proxy = 'socks5://127.0.0.1:7897'; .\.venv\Scripts\python.exe scripts\ingest_kakuyomu_pages.py --project 祝福のネトラレラ --source-root projects\祝福のネトラレラ\SourceArchive --work-url https://kakuyomu.jp/works/16817330668011048405 --discovered-catalog source_catalog.raw-html-2026-11-17.json --refresh-from-catalog source_catalog.append-2026-11-17.json --refresh-from-checkpoint source_checkpoint.append-2026-11-17.json --checkpoint source_checkpoint.raw-html-refresh-2026-11-17.json --output-root projects\祝福のネトラレラ\SourceArchive --max-archive-bytes 1073741824 --request-delay-seconds 2
  ```

- 实际结果：`status=complete`、主页公开目录 88/88、完成 88/88、待处理 0；正文 hash 88 个未变，新增 `raw_page_html` 88 个。manifest 校验为 356/356，88 个 HTML artifact 都有 episode metadata 和同话 `raw_source` 父版本。合并 `source_editions_manifest.json` 校验为 532/532。双版本索引刷新创建 0、更新 2、复用 353 个字节一致文件；AI/人读 Markdown 字节与清洗产物均未变化。
- 只读 HTML 回放审计：重新核验 356 个来源文件型 artifact 哈希，并对 88 个最新 `raw_page_html` 使用 parser v4 重抽正文；88/88 均只有一个正文区域、父版本指向当前对应 `raw_source`，且重抽正文 SHA-256 与归档正文一致。只在 episode 正文区域计数得到 `p=17096`、`ruby=51`、`rt=51`、`rp=102`、`em.emphasisDots=0`、`img=0`。这是结构和字节一致性证据，不验证特殊标记的人工语义或阅读器显示效果。
- 采集之后的只读验证命令：

  ```powershell
  .\.venv\Scripts\python.exe scripts\validate_source_manifest.py --root projects\祝福のネトラレラ\SourceArchive --manifest source_manifest.json
  .\.venv\Scripts\python.exe scripts\validate_source_manifest.py --root projects\祝福のネトラレラ\SourceArchive --manifest source_editions_manifest.json
  .\.venv\Scripts\python.exe scripts\validate_source_editions.py --source-root projects\祝福のネトラレラ\SourceArchive --catalog source_catalog.raw-html-2026-11-17.json --human-root '..\祝福のネトラレラ(祝福的寝取系女主)\生肉' --ai-root projects\祝福のネトラレラ\RAWs_AI
  ```

- 双版本 validator 返回 `verified`、88 话，读取 source 793,183 bytes 并重算出 AI 774,253 bytes、人读 799,293 bytes；未输出正文或改写清洗文件。默认 `--plan-only` 选中 `ai-efficient-v1`，88/88 `RAWs_AI` 正文与对应归档 provenance 有效、0 问题、0 网络请求、0 Provider 调用、0 写入、`source_text_included=false`。当时人工审阅计划位于 `Workflow/Plans/translation_plan_review_ai_raw_html_2026-11-17.json`，为 schema v1 且已被后续 schema v2 计划取代。计划不含章节正文，88 个 episode ID 和译文目标均唯一。
- 合成回归：`.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_kakuyomu_page_source tests.test_source_editions tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_downstream_freshness_snapshot -q`，150 项通过；当时的 `.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_kakuyomu_catalog_runs_archive_to_versioned_mock_translation` 1 项通过，核对 TM 内容与 AI 归档字节一致；因归档和镜像相同，它不是运行时路径的独立证据。当前 `RAWs_AI` 读取证据及本轮 E2E 见本页顶部记录。`--help`、受影响 Python 文件 `py_compile` 及 `git diff --check` 均通过；README 与 6 份活动文档中的 132 个本地文件链接目标通过检查。真实 Provider、Notion、AI/人读人工语义验收及目标阅读器视觉验收未执行。历史未保存的 HTML 不可恢复；本次留存页面响应不证明其正文解析或清洗语义完整。

## 2026-11-17 Kakuyomu 追加无变化复查与 AI 默认输入

- 按仓库网络要求在同一 PowerShell 调用中配置本地代理后，使用 `scripts/ingest_kakuyomu_pages.py --project 祝福のネトラレラ` 从作品主页重新发现目录，并以 2026-11-16 刷新 catalog/checkpoint 为追加基线。结果为 `status=complete`、发现 88 话、完成 88 话、待处理 0、追加 0、复用 88；因目录末尾没有新话，本轮没有请求 episode 正文。它验证了真实目录无变化路径，不验证新增话目的正文抓取。
- 该次项目采集快照指出 AI 索引尚未指向新增 catalog 路径。随后以 `scripts/export_source_editions.py --refresh-indexes` 安全刷新索引：更新 2 个索引、复用 353 个已存在且字节一致的文件、创建 0 个文件，AI/人读章节 Markdown 字节和清洗 manifest 哈希均未改变。基础 `source_manifest.json` 再次通过 268/268 artifact SHA-256 校验。
- 刷新后使用默认参数执行 Kakuyomu `--plan-only`，未传 `--source-edition`：结果 `ready_for_review`、88/88 归档 provenance 有效、0 问题；计划将各话 `RAWs_AI` 镜像路径/哈希与对应 `ai-efficient-v1` 版本分开记录。计划只读输出为 stdout，没有网络请求、Provider 调用或文件写入。当前直接读取实现由本页顶部章节及 `test_bound_ai_source_reader_uses_raws_ai_mirror` 回归确认；`normalized_source` 只在显式覆盖时使用。
- 追加来源时生成的内容寻址快照保留了当时的 AI 索引状态；索引刷新后另行生成的下游快照显示 TM 有 19 条 `unindexed` 记录、已审核全书概要缺失而为 `unverified`。该快照只记录 TM 和概要状态；当前 AI 索引新鲜度由刷新后的 `--plan-only` 重新核验。正式翻译仍未运行。
- 回归：`.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_page_source tests.test_source_editions tests.test_downstream_freshness_snapshot -q`，56 项通过，覆盖采集、索引刷新和新鲜度快照。`git diff --check` 与 Markdown 本地链接检查在文档更新后另行执行。
- 未完成：真实新增话目的正文请求仍需实际目录出现新话才能 live 验证；试点 88 话映射/清洗仍待人工验收，`STORY_SUMMARY_reviewed.json`、计划审批回执及本地 Provider 凭据仍未具备；没有调用 Provider、没有生成译文。作品授权和无需官方澄清均已由用户确认，不再列为阻塞。

## 2026-11-17 追加 catalog 后刷新 AI 审阅计划

- 追加复查和索引刷新后，旧计划 `translation_plan_review_ai_default_2026-11-17.json` 仍绑定 `source_catalog.refresh-2026-11-16.json` 与旧 AI 索引摘要，已不适合作为当前审批对象；文件保留作历史记录。
- 以当前 `source_catalog.append-2026-11-17.json` 和 AI 索引生成新计划：`projects\祝福のネトラレラ\Workflow\Plans\translation_plan_review_ai_append_2026-11-17.json`。`translation_plan_approval.load_translation_plan` 验证摘要为 `1d7ae1cef2a318d79fccb9948b4e2de79799b9d087978922f08592a4b7a79283`；状态 `ready_for_review`，88 话/88 个 AI 正文及对应归档 provenance 有效，profile 为 `ai-efficient-v1`，0 问题，计划不含正文。
- 本次计划写入 1 个仅含映射/来源元数据的 JSON 文件；0 网络请求、0 Provider 调用。新摘要仍需人工审阅，未经明确批准不得创建回执或执行翻译。当前人工审阅入口见[试点映射人工审阅](../../handoffs/2026-11-16-pilot-plan-review.md)。

## 2026-11-17 试点数据落点与目录复核

- 只读解析 `projects/祝福のネトラレラ/workflow_paths.json`，确认 `human_edition_root` 和 `output_dir` 解析到用户指定的括号版外部 `生肉`、`熟肉` 目录；两个路径均存在。人读根包含 `SOURCE_MAP.json` 和 3 个章节目录，Markdown 话数分别为 30、40、18，共 88；译文根当前为空。
- `RAWs_AI/` 当前有 88 个单话 Markdown 与 `catalog.json`。该历史检查点中 `SourceArchive/` 下的 `source_manifest.json` 校验为 268/268，`source_editions_manifest.json` 校验为 444/444；当时目录文件计数还包含后来迁出的计划 JSON 与其他非 Markdown artifact。计划迁出后，`SourceArchive/` 不存计划或审批回执；文件总数不替代 manifest 校验结果。
- 使用当前 `source_catalog.append-2026-11-17.json` 执行默认 AI `--plan-only`，没有指定 `--source-edition` 或 `--plan-output`：退出码 0，`ready_for_review`，88 话/88 个来源有效，0 问题；stdout JSON 不含原文。此项只读核验未生成译文或审批回执。
- 命令：`.venv\Scripts\python.exe scripts\validate_source_manifest.py --root projects\祝福のネトラレラ\SourceArchive --manifest source_manifest.json` 与同路径的 `--manifest source_editions_manifest.json`，分别返回 268/268 和 444/444。只读 plan-only 命令为 `scripts\run_kakuyomu_workflow.py --source-root projects\祝福のネトラレラ\SourceArchive --catalog source_catalog.append-2026-11-17.json --translation-root <用户指定熟肉路径> --plan-only`。

## 2026-11-17 AI 与人读版清洗产物可重复验证

- 新增只读入口 `scripts/validate_source_editions.py`，以当前 catalog 和 manifest 中的 raw_source 字节重新运行 AI/人读两套 cleaning profile，再比较两份索引、不可变 edition archive 与 AI/人读镜像文件。它验证的内容比 manifest 哈希更完整：可发现清洗器输出与当前 profile 不一致，即使索引、归档和镜像文件彼此哈希一致。
- 对当前试点执行 88 话核验，结果 `status=verified`，`episode_count=88`，累计 raw 输入 793,183 bytes，AI 输出 774,253 bytes，人读输出 799,293 bytes。所有 raw lineage、目录映射、索引字段、归档/镜像字节与重算清洗结果一致；stdout 仅有计数和摘要哈希，无原文，未写入项目或书籍数据。
- 随后不传 `--source-edition` 重跑默认 Kakuyomu `--plan-only`：`ready_for_review`，88/88 来源有效；计划绑定 `ai-efficient-v1`，首话 `source_file` 位于 `editions/ai-efficient-v1/`。网络请求、Provider 调用、文件写入均为 0，计划没有原文内容。
- 复现命令（从仓库根目录运行）：

  ```powershell
  .\.venv\Scripts\python.exe scripts\validate_source_editions.py `
    --source-root projects\祝福のネトラレラ\SourceArchive `
    --catalog source_catalog.append-2026-11-17.json `
    --human-root '..\祝福のネトラレラ(祝福的寝取系女主)\生肉' `
    --ai-root projects\祝福のネトラレラ\RAWs_AI
  ```

- 合成回归：`.venv\Scripts\python.exe -m unittest tests.test_source_editions -q`，19 项通过；另有本脚本及关联模块的 `py_compile` 与 CLI `--help` 通过。该检查确认 profile 的逐字节可重复性，不替代章节语义、目录映射或目标阅读器视觉效果的人工验收，也不验证真实 Provider 翻译。

## 2026-11-17 试点 Provider 阶段模型配置

- `pipeline.py::Config.load_config` 现支持 `INITIAL_MODEL`、`PROOFREAD_MODEL`、`STYLE_MODEL` 环境变量覆盖；环境变量优先于 JSON 配置，未设置时保留既有代码默认值。`.env.example` 给出可选模型字段，不启用任何授权或网络请求。
- 当前被 `.gitignore` 排除的根 `.env` 已按用户既有决定配置试点：三阶段主模型为 JOJO `gpt-6-Luna`，JOJO 阶段失败时允许一次 JYQF `deepseek-v4.1-flash` 回退；类别 allowlist 仅含两者职责所需的 `source_text`、`translation_text`、`book_knowledge`。未授权 `evaluation_samples`、Gemini 或 Notion。配置不含 API key。
- 本地只读 `Config.load_config(project="祝福のネトラレラ")` 解析出上述模型、回退和类别策略，并得到 88 条经 AI 版本清单绑定的章节映射。Process/User/Machine 与 `.env` 均未配置 JOJO/JYQF key 或 `BASE_URL` 覆盖；代码中存在候选默认 URL。模型 ID、服务账号、端点连通性/协议兼容、费用和真实质量仍未验证，没有调用 Provider。
- `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts -q`：105 项通过，覆盖新环境变量优先于 JSON 配置及现有 provider/model 路由契约。另行只读加载试点项目得到 88 条 AI 映射和预期模型/allowlist；调用 provider preflight 后按预期以 `Missing required provider credentials: JOJO_API_KEY, JYQF_API_KEY` 停止，没有发出请求。真实翻译仍受缺少凭据、人工计划审批和 AI 版本绑定的已审核全书概要限制。
- 后续合并回归：`.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_translation_plan tests.test_pipeline_contracts -q`：121 项通过，覆盖 AI 版默认计划、项目模式归档 provenance/输入映射和 Provider 配置/路由；该历史检查点的正文读取仍使用归档路径，当前镜像读取由本页顶部更新。预期故障注入日志不代表真实服务请求。未调用 Provider。

## 2026-11-17 独立 Kakuyomu 采集的项目新鲜度留档

- `scripts/ingest_kakuyomu_pages.py` 新增显式 `--project <项目名>`。该模式在发出请求前校验 `--source-root` 与 `--output-root` 都是所选项目的 `SourceArchive/`，且只接受默认 `source_manifest.json`；路径不匹配时不创建 adapter、不请求页面。未传 `--project` 时保持原有 source-only 行为。
- 项目模式在采集返回后，将当前 `source_manifest.json` 的全部历史合并到 `source_editions_manifest.json`，保留已有 AI/人读 edition artifacts，不重跑清洗器、不改写清洗 Markdown 或 `RAWs_AI/catalog.json`。随后以合并清单为锚，追加内容寻址的 downstream freshness schema v2 快照；报告只含 manifest/输入哈希、状态和详情，不含正文。
- 快照新增 `ai_edition_index` consumer：对照当前 source manifest、edition manifest、catalog 路径/摘要和完整话目映射。清单或 catalog 前进后将旧索引记为 `stale`；首次采集或缺少索引记为 `unverified`；索引结构/归档校验失败记为 `invalid`。若 AI 索引过期，已审核全书概要同时记为 `stale`。旧 TM/知识记录仍按其已归档的 AI 版本核验；AI 索引状态明确表示默认翻译输入尚未刷新，项目翻译配置本身也会因过期索引失败关闭。
- 该入口不自动运行 AI/人读双版本清洗，也不更新索引或重建译文/知识/概要。需要完成整条采集到双版本清洗和 AI 默认翻译输入时，使用 `scripts/run_kakuyomu_workflow.py`；来源变更后旧译文仍保留，待新的 AI 版本及审核映射就绪后再按现有门禁处理。
- 合成验证：`.venv\Scripts\python.exe -m unittest tests.test_source_editions -q`，14 项通过；`.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_page_source -q`，33 项通过。覆盖来源历史合并/幂等、现有 AI 索引在来源前进后变为 stale、无索引的首次项目采集快照，以及错误项目根在请求前失败。`.venv\Scripts\python.exe -m py_compile source_editions.py scripts\ingest_kakuyomu_pages.py tests\test_source_editions.py tests\test_kakuyomu_page_source.py` 与 `git diff --check` 通过。未访问真实站点、Provider、Notion 或真实书籍数据。

## 2026-11-17 采集后双版本自动清洗与 AI 默认输入

- `scripts/run_kakuyomu_workflow.py::run_workflow` 在来源采集完整且所有话目 `normalized_source` 物化后，先调用 `prepare_source_editions` 生成 AI/人读两版，再生成默认 AI 版计划。采集未完成时不清洗、不生成计划。正式执行同样使用这次生成并通过索引/清单/哈希/lineage 校验的 AI 版。
- 项目 `workflow_paths.json` schema v1 保留必需 `output_dir` 并允许 `human_edition_root`。相对路径按项目根解析；没有该项时人读根默认为 `<项目>/生肉`。试点本地忽略配置继续指向用户指定外部 `熟肉`，并新增外部 `生肉` 人读根；两者与 AI 目录/SourceArchive 分离。实书只读配置核验得到 88 条 AI 映射，首话输入为 `editions/ai-efficient-v1/`，两个用户指定外部路径匹配且人读/译文根不重叠；未写入书籍目录或调用 Provider。
- `source_editions.py::_index_refresh_is_safe` 允许索引在来源/清洗清单哈希更新、catalog 路径变化、作品公开话数递增时刷新，但要求旧话目逐项元数据/来源版本保持一致，旧章节顺序与边界保持稳定，变化只能是原末卷尾部扩展或追加新卷。既有清洗文件仍须逐字节匹配，用户改写的 Markdown 或旧话来源变化会拒绝刷新。
- 回归：`.venv\Scripts\python.exe -m unittest tests.test_source_editions tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow tests.test_translation_plan_approval tests.test_pipeline_contracts tests.test_source_pipeline_linkage tests.test_story_summary_review -q`：177 项通过。仓库 E2E runner 定向命令 `.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_kakuyomu_catalog_runs_archive_to_versioned_mock_translation`：1 项通过，使用合成 Kakuyomu 页面和本地 mock Provider；TM 中逐段原文与 AI 版归档内容一致。未访问 Kakuyomu 或真实 Provider。
- 未完成：真实目录增量采集、试点 88 话 AI/人读结果的人工内容/阅读器验收、真实 Provider 单话翻译仍待独立验证。

### 2026-11-17 历史代码审阅项复核

- 复核此前 PR #58 快照中记录的两个实现风险。当前工作树中的 `kakuyomu_page_source.py` 将 `http.client.IncompleteRead` 映射为可暂停的 `SourceUnavailable`；采集器持久化 checkpoint 后可重试续跑。当前 `epub_builder.py` 同时把带目录的相对路径解析为绝对路径，并在版本探测前用 `shutil.which` 将裸命令名固定为绝对路径，保证切换到临时 `cwd` 后仍调用同一 Pandoc executable。
- 定向回归命令 `.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_page_source.KakuyomuPageAdapterTests.test_incomplete_response_and_timeout_pause_collection_and_can_resume tests.test_epub_builder.PandocExecutableResolutionTests tests.test_kakuyomu_translation_plan tests.test_pipeline_contracts.TestTestWorkspaceConfiguration -q`：43 项通过。
- CLI `--help` 明确显示默认输入为 AI 清洗版，`normalized_source` 是显式兼容覆盖。当前试点只读 `--plan-only` 复核为 `ready_for_review`、`ai-efficient-v1`、88/88 来源有效、0 问题、0 网络请求、0 Provider 调用、0 文件写入，且报告不含原文。复核仅读取当前 catalog、manifest、清洗索引及版本文件；未生成计划文件或译文。
- 以上只验证本地实现、合成回归和当前文件一致性，不验证站点新增正文、翻译质量或人读版视觉效果。88 话映射/清洗验收、AI 来源绑定的全书概要审核、有效 Provider 凭据及受控首话翻译仍待完成。

### 2026-11-17 当前工作树补充

- 重跑历史审查项的精确聚焦集合：`.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_page_source.KakuyomuPageAdapterTests.test_incomplete_response_and_timeout_pause_collection_and_can_resume tests.test_epub_builder.PandocExecutableResolutionTests tests.test_kakuyomu_translation_plan tests.test_pipeline_contracts.TestTestWorkspaceConfiguration -q`，45 项通过。另单跑 `tests.test_epub_builder` 为 24 项通过。Pandoc 回归覆盖裸命令名 PATH 解析和相对 executable 的预检/转换一致性；HTTP 回归覆盖不完整响应暂停及恢复。
- 本次完整非 E2E 回归动态发现测试模块运行 513 项，0 失败、4 项因 Windows 符号链接/FIFO 能力跳过。测试使用本地合成数据；未调用真实 Provider、Notion 或站点。
- 本次仅追加 Pandoc 可执行文件解析用例和代码修复，并更新本交接与验证记录；其余工作区变更保留，未暂存、提交或清理。

## 2026-11-17 Kakuyomu 编排自动记录下游新鲜度

- 完整采集、双版本清洗和计划生成后，`scripts/run_kakuyomu_workflow.py` 会审计当前项目已存在的 TM、`KNOWLEDGE_PROVENANCE_draft.json` 和已审核 JSON 概要，并在 `SourceArchive/` 下以内容寻址方式追加只读快照。成功完成翻译后再审计一次，记录运行后状态；如果没有下游文件，则报告 `not_needed`。审计无法安全完成时，工作流报告 `unavailable`，不伪称已记录。
- 快照 schema v2 绑定 source manifest SHA-256、TM/知识 JSON 的规范化内容 SHA-256、已审核概要 SHA-256 和状态详情；不写入原文、译文或概要正文。相同来源和消费者状态重跑会复用既有快照；状态变化会创建新文件，不覆盖旧快照或消费者数据。`scripts/ingest_kakuyomu_pages.py --project` 也会在项目采集后自动记录来源及下游状态；source-only Kakuyomu 模式与本地导入 CLI 仍需显式调用快照命令。快照不替代消费者自己的运行时来源门禁，也不自动重建下游。
- `.venv\Scripts\python.exe -m unittest tests.test_downstream_freshness_snapshot tests.test_kakuyomu_workflow tests.test_source_editions tests.test_kakuyomu_translation_plan tests.test_translation_plan_approval tests.test_pipeline_contracts tests.test_source_pipeline_linkage tests.test_story_summary_review -q`：186 项通过。`.venv\Scripts\python.exe tests\run_tests.py`：7 项本地 mock E2E 通过（226.138 秒）。E2E 覆盖原有主页到翻译链路；本轮新快照侧车同时由单测覆盖。未请求真实 Kakuyomu 或 Provider。相关源码/测试 `py_compile`、`git diff --check` 和 8 份主要文档本地链接检查均通过，后者不校验锚点。
- 2026-11-17 I4 当前工作集复核：`.venv\Scripts\python.exe -m unittest tests.test_downstream_freshness_snapshot tests.test_pipeline_contracts tests.test_story_summary_review tests.test_tm_provenance_unit tests.test_tm_review tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_kakuyomu_workflow tests.test_source_editions -q`，200 项通过。覆盖 TM/知识/概要/AI 索引审计、manifest 绑定快照追加与复用、损坏快照拒绝、审计期间 manifest 变化拒绝及采集/编排接入；仅运行合成单测，没有访问 Kakuyomu 或真实 Provider。

## 2026-11-17 默认 AI 清洗版翻译输入

- 本节记录的早期接入检查点中，Kakuyomu 与通用项目模式都将不可变 AI 归档版本作为实际正文读取路径；这一实现与用户后续明确的目录职责不符，已由本页顶部“RAWs_AI 作为默认翻译输入”记录更正。当前模式仍验证 AI 索引、对应 catalog 摘要、完整 episode 元数据、清洗清单、归档哈希和来源 lineage，但翻译正文必须从 `RAWs_AI` 读取。
- 若没有选中项目且未提供 JSON 配置，通用流水线现直接报错，不再静默退回仓库根目录的 `生肉/`。显式 JSON 配置仍是旧项目指定其他来源的兼容入口。
- 当时工作树的默认参数 `--plan-only` 预览曾生成 `projects\祝福のネトラレラ\SourceArchive\translation_plan_review_ai_default_2026-11-17.json`。计划摘要 `8a5679563c376f3ed9dcfdcd5115db77149cf77189c46c5e544eb215c4dcd4d7` 重算一致；状态 `ready_for_review`，88/88 话的 `RAWs_AI` 正文与对应归档 provenance 有效、0 问题，episode ID/位置/译文目标/TM key 各自唯一，88 个译文目标均不存在。计划不含正文；生成时 0 网络请求、0 Provider 调用、1 次文件写入（仅计划 JSON）。该计划后来因 catalog 追加和 AI 索引刷新而过期；历史计划文件已移至 `Workflow/Plans/`，当前审阅计划见本页“追加 catalog 后刷新 AI 审阅计划”。`SourceArchive/` 只存来源归档和校验材料。
- 回归：`.venv\Scripts\python.exe -m unittest tests.test_source_editions tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow tests.test_translation_plan_approval tests.test_pipeline_contracts tests.test_source_pipeline_linkage tests.test_story_summary_review -q`，166 项通过。覆盖默认选 AI、AI 不可用时阻断、显式 normalized_source 兼容覆盖、参数冲突拒绝、审批摘要绑定和 pipeline 来源版本复核。
- 默认输入 fail-closed 回归：`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestTestWorkspaceConfiguration -q`，23 项通过。新增测试确认没有可选项目时不回退仓库根 `生肉/`；唯一项目下无参数自动发现、AI 索引失效阻断和显式 JSON 兼容均有独立覆盖。
- 默认输入修复后的完整非 E2E 回归：

  ```powershell
  .\.venv\Scripts\python.exe -m unittest `
    tests.test_align_chapters_unit tests.test_epub_builder tests.test_kakuyomu_catalog_diff tests.test_kakuyomu_page_source `
    tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow tests.test_knowledge_batching tests.test_knowledge_extraction_unit `
    tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_local_source_ingestion_cli tests.test_pipeline_contracts `
    tests.test_rag_engine_unit tests.test_scratch_filter tests.test_security_path_traversal tests.test_source_ingestion `
    tests.test_source_manifest tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_story_summary_review `
    tests.test_tm_provenance_unit tests.test_tm_review tests.test_translation_plan_approval -q
  ```

  449 项运行、445 项通过、4 项跳过、0 项失败；3 个符号链接用例因普通 Windows 权限下创建链接返回 `WinError 1314` 而跳过，1 个 FIFO 用例因 Windows 不支持 `os.mkfifo` 而跳过。输出中的磁盘写入、Provider 错误和无效响应日志来自预期负向 fixture。该回归使用合成数据，不代表真实 Provider 或翻译质量验收。
- E2E：`.venv\Scripts\python.exe tests\run_tests.py`，本地 mock runner 7 项通过（229.541 秒，退出码 0）。该历史检查点的端到端 fixture 覆盖主页目录发现、归档、双版本清洗、默认 AI 输入、AI 来源概要/计划审批及 mock 翻译；TM 保存的原文与计划绑定的 AI 归档内容一致，但因归档与镜像相同，该断言不单独证明运行时读取根目录。其他错误/拦截日志来自预期负向 fixture。
- CLI `--help` 显示 `--source-edition` 默认 AI，`--plan-only` 默认核验并选用 AI；计划摘要绑定 AI profile、索引和版本清单哈希。未生成译文或调用真实 Provider。当前计划需人工审阅，后续正式执行仍需 AI 版本对应的已审核全书概要、匹配的审批回执和本地 Provider 授权/配置。
- 通用项目模式早期回归使用合成 `SourceArchive/RAWs_AI` 项目验证 AI 版本映射、catalog 摘要、完整 episode 元数据、译文路径/TM 键和 AI 版本 ID；该旧测试检查点读取归档文件，不等同于当前 `RAWs_AI` 直接读取契约。AI 索引、catalog 过期或 AI 版缺失时均不回退到人读版。显式 JSON 配置仍可指定其他输入目录。
- 2026-11-17 通用入口早期验证：`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_source_editions tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow -q`：131 项通过。只读配置解析返回 88 项版本映射，核验了 archive root 和 `editions/ai-efficient-v1/` provenance；该记录未分别输出 `RAWs_AI` 输入路径，不能作为直接读取位置的证据。译文根解析为用户指定外部 `熟肉`；没有调用 Provider 或写出译文。
- 通用入口变更后的 `.venv\Scripts\python.exe tests\run_tests.py`：7 个本地 mock E2E 测试通过，240.957 秒，退出码 0；negative fixture 的 content filter/段落契约日志属于预期失败覆盖。`.venv\Scripts\python.exe -m py_compile pipeline.py tests\test_pipeline_contracts.py`、`git diff --check` 均通过；14 份 Markdown 检查 183 个本地文件链接，0 个目标缺失。验证未调用真实 Provider、Kakuyomu、Notion 或阅读器。
- 2026-11-17 项目默认翻译入口的全书概要门禁：`Config.load_config(project=...)` 固定启用 `REQUIRE_REVIEWED_STORY_SUMMARY` 并将路径设为 `Knowledge/STORY_SUMMARY_reviewed.json`。`TranslationPipeline` 先按默认 AI `CHAPTER_MAP` 构造完整有序文件名/`source_version_id` 集，再验证 approved bundle 的全书覆盖和版本；概要缺失、未批准、过期或映射不符时，在读取作品信息、构造 RAG 或调用 Provider 前停止。显式 JSON 配置仍保留旧 Markdown 概要兼容路径。
- 回归：`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_story_summary_review tests.test_kakuyomu_workflow tests.test_source_editions -q`：142 项通过。新增配置断言确认 `--project` 同时选择 AI 清洗来源并强制 reviewed 全书概要。
- 真实项目只读复核：`Config.load_config(project="祝福のネトラレラ")` 解析为 `SourceArchive`、88 条 AI 映射，首话位于 `editions/ai-efficient-v1/`；当前 `Knowledge/` 仅有旧 `STORY_SUMMARY.md`，无 `STORY_SUMMARY_reviewed.json`。创建 `TranslationPipeline` 按预期以“requires an approved full-book story summary”失败，尚未加载知识、构造 RAG 或调用 Provider。当前不能开始正式翻译；需先按 AI 版完整映射生成概要候选、人工审核并发布匹配 bundle。
- 代码改动后的 `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，221.968 秒，runner 退出码 0。runner 中可见的内容拦截和段落数量异常来自预期负向 fixture；没有连接真实 Provider。`.venv\Scripts\python.exe -m py_compile pipeline.py tests\test_pipeline_contracts.py`、`git diff --check` 与 9 份更新 Markdown 的 128 个本地文件链接目标检查均通过。
- 该历史复核点曾把 `raw_file` 指向 `SourceArchive/editions/ai-efficient-v1/` 并直接读取归档文件；用户之后明确 AI 版实际文件应从 `RAWs_AI` 读取。当前映射字段已拆分：`raw_file`/`source_version_id` 只记录归档来源，`source_input_file`/`source_sha256` 指向镜像正文。`--ai-edition-root` 覆盖 AI 根；仅显式 `--source-edition normalized_source` 才切换为采集器规范化文本。
- 无参数项目选择现仅在存在唯一非示例项目时自动发现；同时存在多个项目时 fail-closed，要求 `--project` 或 `TRANSLATOR_PROJECT`，避免按文件系统顺序选错书。回归覆盖多项目拒绝和排除 `example/`。
- 本次历史复核：`.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow tests.test_pipeline_contracts tests.test_source_pipeline_linkage -q`，137 项通过；指定本地 mock E2E 1 项通过。E2E 验证 TM 原文与当时计划绑定的 AI 归档字节一致；该相等性没有区分相同字节的 `RAWs_AI` 镜像路径。此后的直接镜像读取契约见本页顶部。
- 用户再次强调：AI 版原文就是翻译系统默认读取的干净原文，双版本清洗的 AI 分支直接服务后续翻译。2026-11-17 该历史回归 `.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_translation_plan tests.test_pipeline_contracts -q` 为 120 项通过；当时覆盖计划预览默认选择 AI 版、项目模式读取已验证 AI 归档，以及 AI 版不可用时失败关闭。当前 `RAWs_AI` 实读由单独使用不同合成归档/镜像内容的回归验证；没有调用 Provider 或写出译文。

## 2026-11-17 I4 版本化译文复用保护

- 通用版本化翻译入口之前会在目标文件存在时直接跳过，无法区分当前来源版本的有效译文与旧版/未索引译文。现在 `pipeline.py::run_chapter` 对带 `source_version_id` 的章节检查既有输出和 TM：只有原文版本、输出字节、TM 段落配对和来源 provenance 全部吻合当前映射时才跳过；任何已有输出或 TM 不匹配时抛出 `FileExistsError` 并保留原字节，不覆盖人工译文或 TM。
- `chapter_transaction.py::is_chapter_translation_committed` 复用逐章提交所用的规范化段落和 provenance 结构执行该检查。无版本 ID 的旧式显式目录保持原兼容行为；Kakuyomu 计划和正式入口本已有自己的既有译文冲突门禁。
- 回归新增当前 source version 匹配时跳过、来源版本过期时保留并阻断两项；正向复用测试含多段译文，在 Windows CRLF 写盘后验证按统一换行读取仍可正确识别已提交结果。`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_source_editions tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow tests.test_downstream_freshness_snapshot -q`：139 项通过。`.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，223.785 秒、退出码 0。`.venv\Scripts\python.exe -m py_compile chapter_transaction.py pipeline.py tests\test_pipeline_contracts.py` 和 `git diff --check` 通过。
- 本书只读 `Config.load_config(project="祝福のネトラレラ")` 返回 88 条 AI 归档映射，首条带 AI `source_version_id`。没有生成译文或调用真实 Provider。
- 在本增量形成时，`scripts/snapshot_downstream_freshness.py` 需要显式运行，尚未接入原文刷新路径。后续 Kakuyomu 编排和 `ingest_kakuyomu_pages.py --project` 已自动追加 manifest 绑定快照；这只持久化独立审计结果，不把 `stale` 写回译文、TM、知识或概要，也不自动重建派生物。source-only 与本地导入路径仍需显式审计；其他路径是否需要自动触发及是否需要消费者状态写回，需按其数据契约另行定义，不能由快照代替。

## 2026-11-17 I4 已审核全书概要新鲜度

- `scripts/snapshot_downstream_freshness.py` 新增 `--story-summary`，并要求同时传入 `--project` 或 `--config`。脚本通过当前版本化章节映射核对来源根目录、manifest 和全书文件/版本覆盖，再验证概要已批准、全书覆盖完整，且每个来源版本仍然有效。
- 快照只记录概要文件名、SHA-256、状态和校验详情，不写入摘要正文；当前概要可记为 `verified`，来源 raw 版本推进后可记为 `stale`。原始 manifest 在审计期间变化时仍拒绝生成快照，输出文件已存在时不覆盖。
- `.venv\Scripts\python.exe -m unittest tests.test_downstream_freshness_snapshot -v`：7 项通过，包含概要 verified/stale、正文不进入快照和既有消费者审计回归。
- 合并定向回归 `.venv\Scripts\python.exe -m unittest tests.test_downstream_freshness_snapshot tests.test_pipeline_contracts tests.test_story_summary_review tests.test_source_editions tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow -q`：163 项通过。只读解析真实项目默认配置得到 88 条映射，来源根为 `SourceArchive`，清单为 `source_editions_manifest.json`，首话来自 `editions/ai-efficient-v1/` 并绑定 AI 版本 ID；默认译文根为指定外部 `熟肉`。未调用 Provider、未生成译文。
- 该增量验证的是操作者显式运行的只读审计快照。后续 Kakuyomu 完整编排与 `ingest_kakuyomu_pages.py --project` 已自动追加快照，但快照仍不修改译文、TM、知识或概要，也不重建派生物；这些消费者通过自己的运行时来源门禁阻断过期输入。

## 2026-11-17 双版本原文清洗与试点导出

- 试点归档库位于 `projects\祝福のネトラレラ\SourceArchive`；该位置只保留 catalog、checkpoint、metadata、raw/normalized/清洗版本 artifacts、manifest 和来源校验快照。AI 清洗版位于项目 `projects\祝福のネトラレラ\RAWs_AI`，是翻译正文的实际读取位置。计划报告与审批回执分别放在 `Workflow/Plans/`、`Workflow/Approvals/`，不得放入归档库；此前误放的 5 份计划已迁出。用户指定的外部 `D:\OWN\Programming\AI\TranslatorAI\祝福のネトラレラ(祝福的寝取系女主)\生肉` 专用于人类阅读版，译文根为同书外部 `熟肉`。旧的仓库内默认 `生肉`、`熟肉` 不作为本书目标。
- `scripts\export_source_editions.py` 直接读取当前 manifest 验证过的 `raw_source`；每话先核验 normalized→raw lineage，再要求 normalized bytes 与 raw bytes 完全一致，之后才分别执行 `ai-efficient-v1` 和 `human-reading-v1`。同一份完整采集原文因此只采集一次、清洗分成两路：AI 版优先提高识别效率，统一 LF、去除每段一个 U+3000、ruby 转为 `基字《读音》`、旁点转 Markdown 强调；人读版优先改善阅读呈现，统一 LF、保留 U+3000，以 HTML Ruby 和 CSS `text-emphasis` 呈现振假名/旁点。人读文件路径为 `<章节名>\<话名.md>`；AI 版按章节序号/ID 与 episode ID 分层。两种索引记录共同 raw 输入版本、normalized 来源版本、输入哈希、profile 与输出哈希。归档源文件只读，既有不匹配导出文件会导致停止，不会覆盖。
- 实际命令使用 `--edition-manifest source_editions_manifest.json --refresh-indexes`。完成 88 话、3 个章节分组；新增 176 个不可变 AI/人读归档版本和独立版本清单，按白名单更新 `catalog.json` 与 `SOURCE_MAP.json`。首次导出报告 `created_files=177`、`reused_files=176`、`updated_files=2`；两根目录原有 176 个 Markdown 均与生成字节一致。输入 793,183 bytes，AI 版 774,253 bytes，人读版 799,293 bytes。基础采集清单 `source_manifest.json` 保持 268 个文件型 artifact；`source_editions_manifest.json` 合并来源历史和 176 个派生版本，共 444 个文件型 artifact。
- `.venv\Scripts\python.exe -m unittest tests.test_source_editions tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow tests.test_translation_plan_approval tests.test_pipeline_contracts tests.test_source_pipeline_linkage tests.test_story_summary_review -q`：162 项通过，覆盖导出/幂等、AI 计划选源、目录缺话与文件篡改拒绝、pipeline 版本绑定、运行入口选用 AI 清单、审批摘要绑定 profile/索引/清单哈希，以及来源链接和全书概要门禁。
- `.venv\Scripts\python.exe scripts\validate_source_manifest.py --root projects\祝福のネトラレラ\SourceArchive --manifest source_manifest.json`：268/268 文件通过；同命令校验 `source_editions_manifest.json` 为 444/444。实际 AI `--plan-only` 返回 `ready_for_review`、88/88 `RAWs_AI` 正文与对应归档 provenance 有效、0 问题、0 网络/Provider/文件写入且不含正文；人读索引、镜像和版本归档 88/88 哈希匹配。幂等重跑 `created_files=0`、`updated_files=0`、`reused_files=355`。
- `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，236.923 秒，runner 退出码 0。请求只发送到 runner 启动的 loopback mock server；输出中的内容拦截和段落契约错误来自预期负向 fixture。
- `py_compile`、编排器和导出器 CLI `--help`、`git diff --check` 通过。翻译入口现在默认从 `--source-root` 同级 `RAWs_AI` 使用 AI 清洗版本；`--ai-edition-root` 仅覆盖目录，只有显式指定 `--source-edition normalized_source` 才选择采集器规范化版本。AI 计划摘要绑定 profile、索引哈希、版本清单哈希及逐话归档路径/版本，pipeline 从 `source_editions_manifest.json` 再校验文件。没有创建译文或调用 Provider。映射/输出路径仍待人工审阅，全文概要需绑定 AI 版本后才能通过正式运行门禁；HTML/Ruby 在目标阅读器中的实际渲染、全书人工逐段保真仍待用户验收。`raw_source` 是 collector 提取的 UTF-8 可见文本，不是原始 HTML。

## 2026-11-17 Token预算分批全书知识预读

- `scripts/auto_extract_knowledge.py --full-book` 现在要求显式提供 `--tokenizer-json`、`--context-window-tokens`、`--max-output-tokens`、`--safety-margin-tokens` 和 `--message-overhead-tokens`，并保留全书 `--max-input-characters` 总字符上限。tokenizer JSON 必须对应 `Config.PROOFREAD_MODEL`；代码不猜测模型的 tokenizer 或上下文容量。`requirements.txt` 增加 `tokenizers`，本机 `.venv` 安装并验证的版本为 0.23.3。
- 本地预算按 system/user 两段文本分别计 tokenizer tokens，再加调用者给定的消息开销；每请求输入上限为 `context_window_tokens - max_output_tokens - safety_margin_tokens`，且请求显式设置 `max_tokens`。若服务返回 `usage.prompt_tokens` 且超出上限，则拒绝生成草稿。未验证端点 tokenizer、服务端 chat template/开销、context 参数或 `max_tokens` 兼容性；这些必须与实际 `Config.PROOFREAD_MODEL` 配套核定。
- 全部章节按配置顺序拆分成段落，给每段分配本地稳定 ID（章节序号+段落序号；不是 Kakuyomu DOM 的 `p` ID），每段只进入一个请求。每批最多 500 段，最多 100 次 Provider 调用；单段超预算、批次数超限、超大响应或任一请求失败时不写知识草稿。全书字符预算、每章 16 MiB 读取上限及 16 MiB 草稿文件上限仍生效。
- 每批只允许输出当前批次引用的 glossary、summary、worldbuilding、narrative_voice 候选；缺少来源 ID、跨批引用、术语未出现在引用段落、冲突译名、被截断的响应均失败关闭。全部批次成功后按源顺序确定性合并，并记录 tokenizer SHA-256、每批输入/响应哈希与估算/Provider 回报 token、逐段覆盖和结论级来源位置。概要审核规范会保留这些字段，并核对段落覆盖、批次归属、位置与候选文本哈希。
- 跨批汇总目前是按来源顺序排列的候选集合，不调用第二次模型做全书综合，不能称为具备完整跨章因果梳理的连贯概要。Kakuyomu 正式翻译入口仍要求 approved 全书概要来源与当前 `CHAPTER_MAP` 一致；本增量未修改该门禁，也未调用真实 Provider、Kakuyomu、Notion 或真实书籍正文。
- 定向验证：`.venv\Scripts\python.exe -m unittest tests.test_knowledge_batching tests.test_knowledge_extraction_unit tests.test_story_summary_review tests.test_knowledge_review tests.test_kakuyomu_workflow -q`，75 项通过；覆盖 tokenizer 文件解析、预算边界、完整段落分批、跨批 claim 证据、审核保留与失败不写草稿。
- 完整回归：23 个模块 `.venv\Scripts\python.exe -m unittest tests.test_align_chapters_unit tests.test_epub_builder tests.test_kakuyomu_catalog_diff tests.test_kakuyomu_page_source tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow tests.test_knowledge_batching tests.test_knowledge_extraction_unit tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_local_source_ingestion_cli tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_scratch_filter tests.test_security_path_traversal tests.test_source_ingestion tests.test_source_manifest tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_story_summary_review tests.test_tm_provenance_unit tests.test_tm_review tests.test_translation_plan_approval -q`：431 项运行、427 项通过、4 项因 Windows 符号链接/FIFO 能力跳过、0 项失败。
- `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，220.525 秒，退出码 0。请求只发送到 runner 启动的 loopback mock server；输出中 content-filter、段落契约和 Provider 失败堆栈来自负向 fixture。
- 修改文件 `py_compile`、知识抽取/概要审核 CLI `--help`、`.venv\Scripts\python.exe -m pip check`、`git diff --check` 通过；对 9 份改动 Markdown 的本地链接目标检查均存在（不校验标题锚点）。验证未调用真实 Provider、Notion、Kakuyomu 或真实书籍正文；未验证真实 tokenizer 与目标模型/端点匹配、全书候选语义或人工质量。

## 2026-11-17 试点来源与运行配置复核

- 本节较早的路径检查按 `生肉`/`熟肉` 命名暂记录为原文根/译文根。用户后续明确：外部 `生肉` 专用于人类阅读版，外部 `熟肉` 专用于译文；采集归档已搬至项目 `SourceArchive`，AI 清洗版位于项目 `RAWs_AI`。因此不能把外部生肉目录当采集版本归档根。最终目标与导出结果见[双版本原文清洗与试点导出](#2026-11-17-双版本原文清洗与试点导出)。
- `.venv\Scripts\python.exe scripts\validate_source_manifest.py --root <活动来源根> --manifest source_manifest.json` 返回 `schema_version=1 artifacts=268 files_verified=268`。只读计划命令 `scripts\run_kakuyomu_workflow.py --source-root <活动来源根> --catalog source_catalog.discovered.json --translation-root <活动译文根> --plan-only` 返回 `ready_for_review`、88 episodes、88 verified sources、0 issues，网络/Provider/写入计数均为 0，`source_text_included=false`。这两个命令读取源文件以核对哈希，但没有输出正文；计划预览不是人工批准或文本格式验收。
- 本节的 Provider 存在性检查发生在本机试点 `.env` 创建前，是该先前检查点的历史快照：当时根 `.env` 不存在且 Process/User/Machine 未配置相关变量。当前模型/allowlist 设置及最新 key/endpoint 状态见[试点 Provider 阶段模型配置](#2026-11-17-试点-provider-阶段模型配置)。
- 迁移前 plan-only 曾使用外部 `生肉` 作为 `--source-root`；该路径角色已被用户后续明确为人读版。当前 plan-only 以项目 `SourceArchive` 为来源、外部 `熟肉` 为译文根，最终结果见本节首段链接。

## 2026-11-16 全书知识预读输入模式

- `scripts/auto_extract_knowledge.py` 增加显式全书运行参数：`.\.venv\Scripts\python.exe scripts\auto_extract_knowledge.py --full-book --max-input-characters <正整数>`。脚本依当前 `CHAPTER_MAP` 顺序或目录扫描顺序读取全部配置章节，最多 1000 章；任一章节超过 16 MiB 或整份提示词样本超过字符预算时，在 Provider 客户端创建及草稿写入前停止，不截断后继续调用。
- 全书提示要求返回 `glossary`、`summary`、`worldbuilding`、`narrative_voice`。provenance `input_coverage` 记录 `all_configured_chapters`、配置/实际覆盖章节数、Unicode 字符数和显式上限；`source_files` 覆盖每个配置章节（包括空章节），列出源哈希、实际输入范围/哈希和段落数。语义证据仍限于术语精确子串定位，不为概要、世界观或叙述习惯逐条归因。
- 下游知识/概要审核现支持最多 1000 个来源；逐源校验仍受每文件 16 MiB、累计 128 MiB 上限约束。provenance 的全书计数在审核发布前会与实际 source_files 数核对，空正文话目可作为 0 字符/0 段落来源保留。该实现不自动证明配置章节集等于完整公开目录；输入上限不等于 tokenizer token 数或 Provider 上下文容量，且没有系统提示/回复预算计算、分批抽取或跨章合并。首个试点翻译第 1 话前仍须人工确认 88 话映射覆盖，并核定实际模型容量。未执行真实 Provider、Notion、Kakuyomu 请求或真实正文抽取。
- Kakuyomu 正式翻译入口 `scripts/run_kakuyomu_workflow.py` 现要求已批准的全书概要 bundle，并核对其全书覆盖及有序文件名/来源版本与本次完整 `CHAPTER_MAP` 一致；缺失或不匹配时返回 `full_book_knowledge_required`，在创建翻译管线或调用 Provider 前停止。直接调用通用 `TranslationPipeline` 的路径不受此入口门禁约束。
- 第 1 话正式翻译前仍须人工确认 88 话映射覆盖，并核定实际模型容量。尚未实现目录完整性证明、tokenizer-aware 预算、分批抽取、结论级证据和跨章合并。没有执行真实 Provider、Notion、Kakuyomu 请求或真实正文抽取。
- 定向回归：`.venv\Scripts\python.exe -m unittest tests.test_story_summary_review tests.test_kakuyomu_workflow -q`：27 项通过，覆盖全书 bundle 校验、Kakuyomu 入口在缺少/不匹配审核概要时阻断，以及审核概要通过后继续执行。
- 相关单测：22 个模块运行 423 项，419 项通过、4 项因 Windows 普通权限无法创建符号链接/不支持 FIFO 跳过，0 项失败。
- `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，219.088 秒，退出码 0。Kakuyomu 首页→目录→普通 episode URL→归档→来源版本化概要审批→mock 翻译路径通过；所有网络请求仅发往本机 loopback mock server。负向 fixture 输出的拦截/段落异常是预期行为。
- `.venv\Scripts\python.exe -m py_compile pipeline.py rag_engine.py scripts\auto_extract_knowledge.py scripts\apply_knowledge_review.py scripts\run_kakuyomu_workflow.py story_summary_review.py tests\test_e2e.py tests\test_kakuyomu_workflow.py tests\test_knowledge_extraction_unit.py tests\test_knowledge_review.py tests\test_pipeline_contracts.py tests\test_rag_engine_unit.py tests\test_story_summary_review.py tests\test_tm_review.py`、两个 CLI 的 `--help` 与 `git diff --check`：通过。验证使用合成 fixture，未调用真实 Provider、Notion 或 Kakuyomu。

## 2026-11-16 TM 默认审核门禁

- `RAGEngine` 默认只使用显式配置且通过当前 manifest、原文、译文来源核验的 TM 审核快照。未配置快照时，检索集合为空，不请求 embedding；流水线仍把合格的新原译对写入完整 `TM_PATH` 候选库，便于后续审核。
- 兼容配置 `ALLOW_UNREVIEWED_TM` 默认关闭，可由环境变量或配置 JSON 显式开启；环境变量优先。测试工作区只接受显式环境变量。`TM_REVIEWED_PATH` 有值时审核快照始终优先，即使兼容开关开启。该开关不改变审核状态，也不追溯批准旧条目。
- 定向验证：`.venv\Scripts\python.exe -m unittest tests.test_rag_engine_unit tests.test_pipeline_contracts tests.test_tm_review -q`，122 项通过。覆盖默认不检索/不生成 embedding、环境变量和 JSON 配置覆盖、候选写入保持、以及审核快照高于兼容开关。
- 完整回归：22 个模块的 `.venv\Scripts\python.exe -m unittest tests.test_align_chapters_unit tests.test_epub_builder tests.test_kakuyomu_catalog_diff tests.test_kakuyomu_page_source tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow tests.test_knowledge_extraction_unit tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_local_source_ingestion_cli tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_scratch_filter tests.test_security_path_traversal tests.test_source_ingestion tests.test_source_manifest tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_story_summary_review tests.test_tm_provenance_unit tests.test_tm_review tests.test_translation_plan_approval -q`：413 项运行、409 项通过、4 项跳过、0 项失败。
- `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，232.976 秒，runner 退出码 0。输出中的 content-filter 与段落契约异常为负向 fixture；请求只发往 runner 启动的 loopback mock server。本轮没有访问 Kakuyomu、真实 Provider 或 Notion。
- 采集需求复核：主页目录发现、`publicEpisodeCount` 对账、普通 episode URL、1.5–3 秒串行延迟、ruby/旁点/NBSP/U+3000 parser fixture 和有序全书正文导出已有代码/测试/历史运行证据；本轮没有重新抓取站点。原文中的 U+3000 保留，不原地 `lstrip`。
- 当时记录的后续计划为翻译前全书预读；2026-11-17 已实现本地 tokenizer/context 预算分批、段落覆盖和批次内结论引用。配置章节集与公开目录的一致性、tokenizer/template 与真实端点容量匹配、跨批模型级综合、候选语义和人工审核质量仍待核验。Gemini/Claude 示例不代表已授权接收方。详见[采集与出版计划](../../source-ingestion-and-publication-plan.md#kakuyomu-页面结构与文本提取2026-11-16)及[路线图阶段 2](roadmap.md#阶段-2书籍知识审核闭环)。

## 2026-11-16 合并后文档复核

- 该只读复核快照的 `main` HEAD 为 `e2fe611`（PR #70），当时工作区干净。当前续接开始时 HEAD 仍为 `e2fe611`，但四份项目文档已有未提交改动，均予以保留。下节合并前工作集的测试属于历史记录，本续接未重跑；不能用依赖检查替代真实服务或测试验收。
- 本地 `.venv\Scripts\python.exe --version` 为 Python 3.14.7，`-m pip check` 返回 `No broken requirements found.`，不代表服务或部署就绪。
- 对试点原文根目录执行 `scripts\validate_source_manifest.py --root <原文根目录> --manifest source_manifest.json`：`schema_version=1 artifacts=268 files_verified=268`。仅验证清单引用文件的当前字节哈希，不验证来源许可、文本语义或站点目录完整性。
- 使用现有 catalog 和译文根目录运行 `scripts\run_kakuyomu_workflow.py --source-root <原文根目录> --catalog source_catalog.discovered.json --translation-root <译文根目录> --plan-only`，未指定输出文件，返回 `ready_for_review`、88 项、88 项来源验证、0 问题、`source_text_included=false`，报告网络请求、Provider 调用和文件写入均为 0。这不是人工审批，也不是翻译质量验收；本轮未访问站点、Provider 或 Notion。

## 2026-11-16 当前实现工作集回归

- 复核基线：实现前 `main` 为 `a3813c3`；以下验证针对该基线上的当前工作集，覆盖目录 schema v2/v3、作品元数据版本归档、catalog 差异/纯追加/正文刷新、normalized 来源新鲜度门禁及其消费端。
- `.venv\Scripts\python.exe -m unittest tests.test_align_chapters_unit tests.test_epub_builder tests.test_kakuyomu_catalog_diff tests.test_kakuyomu_page_source tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow tests.test_knowledge_extraction_unit tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_local_source_ingestion_cli tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_scratch_filter tests.test_security_path_traversal tests.test_source_ingestion tests.test_source_manifest tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_story_summary_review tests.test_tm_provenance_unit tests.test_tm_review tests.test_translation_plan_approval -q`：22 个非 E2E 模块运行 410 项，406 项通过、4 项跳过、0 项失败。普通权限下 3 个符号链接用例因 `WinError 1314` 跳过，FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过。
- 按用户授权在隐藏的管理员 PowerShell 中重跑 `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -v`：11 项运行、10 项通过、1 项跳过、0 项失败；3 个符号链接用例均实际执行并通过，FIFO 用例仍因平台能力跳过。用户另行提供的 `-q` 结果为 9 项、3 项跳过；当前工作树该模块定义 11 个测试方法，因此该结果保留为独立快照，不与本次结果合并。
- `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，214.086 秒，退出码 0。输出中的 provider content-filter 与段落契约异常来自预期负向 fixture；请求只发往 runner 启动的本地 mock server。
- 本次涉及的 24 个源码/测试 `.py` 文件通过 `.venv\Scripts\python.exe -m py_compile`。`.venv\Scripts\python.exe -m pip check` 返回 `No broken requirements found.`；`git diff --check` 通过。
- README 与 `docs/` 下 14 份 Markdown 的 151 个相对文件链接和 60 个标题锚点通过本地检查；锚点检查使用简化 slug 规则，不是完整 CommonMark/GitHub 渲染器。
- 本次没有调用真实 Kakuyomu、Provider 或 Notion，也没有验证部署、译文质量、人工映射批准或正文格式验收。

## 2026-11-16 Kakuyomu 显式正文全量刷新

- 用户已确认指定作品授权、普通读者 URL 采集路径，并明确不需要官方澄清。刷新仍由操作者显式启动，不会自动定期请求。
- `scripts/ingest_kakuyomu_pages.py` 新增 `--refresh-from-catalog` 与 `--refresh-from-checkpoint`。命令重新从作品主页发现公开目录，要求与基线 catalog 的完整 episode 顺序、ID、标题、位置、URL 和可比较的章节分组完全一致；需要完整基线 checkpoint、基线 catalog SHA-256 和一个新 checkpoint 路径。刷新期间逐话请求所有 episode URL，串行使用现有 1.5–3 秒延迟。
- 每话新正文与最新 raw 版本相同则复用原版本；正文变化则追加不可变 raw 版本并保留旧版。完成后 `content_refresh` 报告变化话目的旧/新 version ID 与 SHA-256、变化/未变数量，并提示下游复核；报告不包含正文。刷新 checkpoint 对基线 catalog/checkpoint 绑定，失败后可用相同输出路径续传。
- 变更检测只覆盖与完整基线相同的目录；旧目录发生增删、重排、改名或可比较的章节结构变化时拒绝刷新。旧版 catalog 缺章节结构时不具备分组比较证据。`downstream_review_required` 是提示，不会自动将译文、概要、TM 或知识标为过期；下游失效状态传播仍未实现。
- 真实刷新：2026-11-16 从试点作品主页重新发现 88 个 URL，并以 2 秒请求间隔逐话请求全部 88 个普通 episode URL。CLI 返回 `status=complete`、`completed_count=88`、`content_refresh.changed_count=0`、`unchanged_count=88`。基线 catalog 为 schema v1，故话目 ID/标题/位置/URL 可核对，但旧章节分组对比状态不可用；新 catalog 为 schema v3。刷新输出写入试点生肉根目录的 `source_catalog.refresh-2026-11-16.json` 与 `source_checkpoint.refresh-2026-11-16.json`；原基线 catalog/checkpoint 仍单独保留为刷新输入。刷新前基线 checkpoint 仍为 complete/88；刷新后两个 checkpoint 的话目顺序和 88 个 raw version ID 绑定一致。刷新后 `scripts/validate_source_manifest.py --root <试点生肉根目录> --manifest source_manifest.json` 返回 `schema_version=1 artifacts=268 files_verified=268`，其中含 1 个 `kind=work` artifact。这次刷新没有生成新的 raw 正文版本；artifact 数从刷新前记录的 267 增至 268。
- 刷新后的只读翻译计划预览返回 `ready_for_review`、88 项、0 问题；没有写审批回执、译文或 TM，没有调用 Provider。它仍待人工检查映射及文本格式。
- 验证命令：`.\.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_catalog_diff tests.test_kakuyomu_page_source tests.test_kakuyomu_workflow tests.test_source_ingestion tests.test_source_manifest -q`（109 项通过）。合成集成测试覆盖全目录请求、正文未变复用、变化时追加新哈希/版本、基线不覆盖及暂停续传。`py_compile` 涉及的六个源码/测试文件、ingestion CLI `--help`、`git diff --check` 均通过；自定义只读 Markdown 链接检查核对 147 个本地目标，均存在。
- 下一步：人工抽查当前归档格式与 88 话映射；之后处理版本变化后的下游失效状态传播，再评估原始 HTML/等效表示及 AI/人类派生版。额度状态无法通过当前接口准确核实。

## 2026-11-16 原文版本新鲜度审计补强

- 背景：正文刷新可在 raw 内容变化时追加新版本，但刷新不会自动物化新的 normalized artifact。此前 TM、知识候选与概要审核主要比较引用版本是否为最新 normalized；在 raw 已更新、normalized 尚未重建的间隙，仍可能误判为新鲜。
- `source_manifest.py::latest_raw_parent_for_normalized` 现在定位 normalized artifact 直接引用的 raw artifact，并取得该 raw artifact 的最新版本。TM/知识只读审计和概要发布/运行时加载都会验证当前 raw 文件哈希，并要求最新 normalized 的父版本包含该 raw 版本；缺失/损坏 lineage 报 `invalid`，raw 更新但 normalized 未重建报 `stale`。
- 该补强只增加发现与拒绝门禁，不物化 normalized、不修改 TM/知识/概要、不写持久化过期标记，也不自动重跑刷新。2026-11-16 真实全量刷新没有正文变化；新增 stale 窗口由 synthetic tests 覆盖。
- 验证：`.\.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_story_summary_review tests.test_tm_review tests.test_tm_provenance_unit tests.test_rag_engine_unit tests.test_pipeline_contracts tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow tests.test_epub_builder -q`：295 项通过。输出中的 disk-full、mock 请求及 Provider 异常为测试故障注入日志；最终汇总为 `OK`。
- Kakuyomu 目录与正文格式专项回归：`.\.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_catalog_diff tests.test_kakuyomu_page_source tests.test_kakuyomu_workflow -q`：49 项通过，覆盖主页 catalog 完整性计数、普通 episode URL、ruby/旁点标记、NBSP、U+3000 与段落结构。
- 下一步仍是人工抽查 88 话归档格式与映射，再设计显式失效状态/重建流程。Provider、Notion、原始 HTML 及人工格式验收仍未完成。

### 2026-11-16 I4 消费端新鲜度门禁扩展

- `source_manifest.py::verify_current_normalized_source` 集中验证所选 normalized artifact：文件与哈希有效、版本是该 artifact 的最新 normalized，且唯一 raw 父 artifact 的最新版本仍在其 parent lineage 中。
- 通用 `CHAPTER_MAP` 加载和 `TranslationPipeline` 运行前/提交前复核、`scripts/align_chapters.py`、`scripts/apply_knowledge_review.py`、EPUB 候选构建现复用此门禁。知识抽取经 `get_chapter_specs` 继承同一检查。raw 更新而 normalized 尚未重建时，各入口拒绝 stale 输入。
- 本次补齐相关 synthetic manifest fixture 的 raw→normalized lineage，并新增 EPUB stale raw parent 回归。统一验证命令：`.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_pipeline_linkage tests.test_pipeline_contracts tests.test_epub_builder tests.test_align_chapters_unit tests.test_knowledge_review tests.test_knowledge_provenance_audit tests.test_story_summary_review tests.test_tm_review tests.test_tm_provenance_unit tests.test_kakuyomu_translation_plan tests.test_knowledge_extraction_unit tests.test_rag_engine_unit tests.test_local_source_ingestion_cli -q`：14 个模块退出码 0。先行验证暴露知识抽取旧 fixture 缺少 raw parent；补齐后统一回归通过。
- 门禁只在读取/处理边界发现并拒绝 stale 输入，不自动重建 normalized/TM/知识/概要、不写持久化过期状态，也不覆盖未绑定 `source_version_id` 的旧数据。验证使用合成输入；没有调用 Provider、Notion 或真实 EPUB 阅读器。额度状态无法通过当前接口核实。

## 2026-11-16 Kakuyomu 纯追加增量采集（正文刷新前一阶段）

- 用户要求从作品主页发现完整目录并按普通 episode URL 获取原文；试点书授权已确认，用户明确不需要官方澄清。本次实现只扩展已发现 catalog 的续跑方式，不改变原有按 URL 逐话采集、串行限速和访问失败关闭行为。
- `kakuyomu_catalog_diff.py::append_only_catalog_status` 判断当前目录是否严格保留旧 episode ID 顺序、标题、位置和 URL；两份 v2+ catalog 还要求旧 episode 的章节归属不变、已有章节 ID/标题/层级不变且原章节成员只能保留为前缀。章节末尾新增成员允许通过。v1 旧 catalog 无章节分组时，会标注章节比较不可用；来源核心仍会对 manifest 中每话旧标题、位置、URL 和 raw 版本做实际校验。
- `scripts/ingest_kakuyomu_pages.py` 新增 `--incremental-from-catalog` 和 `--incremental-from-checkpoint`。增量模式必须同时使用 `--work-url` 和新 `--checkpoint`；发现快照也必须写到不同于基线 catalog 的新路径。基线要求完整 checkpoint v5、ID 顺序与旧 catalog 相同、manifest 身份一致，且每条 raw SHA-256、最新 metadata 关系均可验证。新 checkpoint 继承旧完整章节 ID 与 raw version bindings，从已有章节数量作为目录分页偏移开始采集；只请求新增话，最终 checkpoint 仍覆盖当前完整 catalog。主页作品元数据照常写入可追溯的 `kind=work` artifact。
- 同一目录快照下若采集暂停，可保留相同 catalog/checkpoint 路径重新运行，从已完成的新话之后续传。旧 catalog、旧 checkpoint 和已归档 raw 不覆盖。旧话改名、移动、删除、重排或既有章节归属/元数据改变时停止，不自动重抓或改写历史。若暂停期间来源目录再次变化，需另选新 snapshot/checkpoint；不自动拼接两个不同目录版本。
- 纯追加模式本身不能发现主页目录未变但正文被静默修订的情况：catalog 不保存正文哈希，既有话不会被重新请求。正文显式刷新和 hash 差异现已在上节实现；下游概要/知识失效传播仍未实现。
- 验证命令 `.\.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_catalog_diff tests.test_kakuyomu_page_source tests.test_kakuyomu_workflow tests.test_source_ingestion tests.test_source_manifest -q`：105 项通过。新增合成覆盖纯追加及已有章节末尾追加、旧章节元数据变更拒绝、仅请求新增 URL、旧 checkpoint 保持不变、暂停后从 pending 话续传，以及 baseline manifest/raw 绑定校验。`.venv\Scripts\python.exe -m py_compile source_ingestion.py kakuyomu_catalog_diff.py scripts\ingest_kakuyomu_pages.py tests\test_source_ingestion.py tests\test_kakuyomu_catalog_diff.py tests\test_kakuyomu_page_source.py` 和 `scripts\ingest_kakuyomu_pages.py --help` 通过。没有执行真实 Kakuyomu 增量采集；此前 88/88 live run 是独立历史证据。
- 当时的下一步是显式正文刷新与章节正文哈希差异，现已由上节完成；后续仍需规划原始 HTML 或等效表示与 AI/人类派生版。额度状态无法通过当前接口准确核实。

## 2026-11-16 Kakuyomu 元数据版本归档与实时采集复核

- 用户确认指定作品已获授权，要求从作品主页发现完整公开目录，并按发现的普通 episode URL 获取正文；用户为普通读者，明确不需要官方澄清。该决定不是平台背书、法律结论或公开分发授权。
- 当前源码从唯一 `__NEXT_DATA__` Apollo 状态按 `tableOfContentsV2` 顺序读取目录分组，要求 episode ID 唯一且数量等于 `publicEpisodeCount`，通过后才生成普通 episode URL。采集请求串行，默认间隔 2 秒、允许 1.5–3 秒；checkpoint 按来源快照绑定，暂停后只重抓未完成话。章节归档是跨时间滚动快照。
- 2026-11-16 按仓库规定的代理重新访问试点作品主页：发现 88 个唯一普通 episode URL，与公开计数 88 相等，目录有 3 个分组。随后从发现的首个 URL 获取一话；解析文本保留 ruby 标记、U+3000 和段落边界。该话不含旁点或 NBSP，因此这两项仍由 synthetic HTML fixture 验证。响应正文未输出到日志。
- 对现有试点原文根运行 `scripts/validate_source_manifest.py --root <原文根目录> --manifest source_manifest.json`：`schema_version=1 artifacts=267 files_verified=267`。现有 checkpoint 为 schema v5、complete、88/88；本地 discovered catalog 仍为 schema v1。此次未重抓全书，也未改写外部书籍数据；旧目录/检查点与当前发现解析器 fingerprint 的兼容性需按显式新快照策略处理。现有 267 个文件哈希只证明已归档字节未变，不证明来源正文格式或站点计数以外的完整性。
- `source_ingestion.py::_persist_work_metadata` 已将主页元数据实现为 `kind=work` 不可变 artifact：写入 UTC 记录时间、内容 SHA-256 和前版本关系；相同元数据复用当前版本，变化时追加版本，并纳入 manifest 累计字节上限。`--work-url` 路径在章节正文前归档元数据。该逻辑由 synthetic tests 覆盖；现有外部 267-artifact manifest 尚未包含它，本次未重跑全目录以更新该文件。
- 验证命令 `.\.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_catalog_diff tests.test_kakuyomu_page_source tests.test_kakuyomu_workflow tests.test_source_ingestion tests.test_source_manifest -q`：99 项通过。覆盖 catalog schema v1/v2/v3、完整目录计数门禁、特殊标记解析、恢复、元数据版本/父关系/去重/字节上限及 manifest 校验；除上面明确列出的单话检查外，不代表真实全书采集或 Provider/Notion 验收。
- 本节记录的下一步在后续的“显式正文全量刷新”阶段已完成其刷新/hash 部分；刷新报告仅提示下游复核，尚未传播概要/知识失效状态。原始 HTML 归档和人工格式验收仍未实现。

## 2026-11-16 Kakuyomu 主页发现与逐话采集复核

> 较早检查点，记录 catalog schema v2/v3 与 snapshot diff 增量；后续 source manifest 元数据归档和实时单话复核见本文首节。

- 用户已明确指定作品获得授权，并要求采集器从作品主页发现完整公开目录 URL，再逐话访问普通 episode URL 获取正文；用户明确表示无需官方澄清。该用户决定不表述为平台背书或公开分发授权。
- 当前 `kakuyomu_page_source.py::discover_kakuyomu_work_catalog` 从作品页 `__NEXT_DATA__` 的 Apollo state 读取 `Work.tableOfContentsV2`，按分组顺序解析 episode ID/title 和 `Chapter` 引用的 ID、标题、层级；唯一 ID 数与 `publicEpisodeCount` 不一致时停止。通过后构造普通 episode URL，随后逐话解析唯一 `widget-episodeBody` 或 `js-episode-body` 正文区域。请求间隔代码限定为 1.5–3 秒，默认 2 秒；source ingestion checkpoint 支持从未完成话续传。
- 本轮新增 discovered catalog schema v2，保存目录组 ID、章节元数据、连续位置范围及 episode ID 顺序；schema v3 增加主页作品元数据白名单；catalog loader 继续接受旧 schema v1/v2。v3 字段为主页 URL、作品标题、作者名称/用户名、catchphrase、introduction、genre、tag labels、serial status、发布时间、最近话目发布时间和公开话数。原始 HTML 响应仍未归档，作品元数据也尚未作为独立版本写入 source manifest；现有 raw artifact 仍是解析后的 UTF-8 可见文本。
- catalog parser/fingerprint 现包含分组元数据；旧 `--work-url` 发现快照 checkpoint 与新 fingerprint 不匹配时会拒绝复用（包括原先已 complete 的 checkpoint）。保留旧 checkpoint 和 manifest；需要重新发现/抓取时先核对既有输出，再选用独立 catalog/checkpoint 路径，不覆盖旧检查点。
- 新增 `scripts/diff_kakuyomu_catalogs.py` 比较本地 v1/v2/v3 快照，报告新增、消失、标题修改、位置变化及 v2+ 章节归属/元数据变化，并绑定两份 catalog 文件 SHA-256。两份 v3 快照间还比较作品字段，但报告只列变化字段名，不输出字段值。可排他导出 `added` 或 episode `updated` 的 v1 选择清单，并在报告记录导出清单 SHA-256，供 `scripts/ingest_kakuyomu_pages.py --catalog` 逐项采集；它不删除消失话目，也不自动刷新。旧快照缺少对应结构时将比较状态标为不可用；catalog 不含正文哈希，因此正文静默修订须由操作者显式全量刷新。单独作品字段变化不会改变 episode source fingerprint。
- parser v4 和 synthetic fixtures 覆盖段落边界、ruby、`emphasisDots`、HTML entity 与 U+3000 保留。另对 Kakuyomu 作品主页做过一次带代理的只读请求，用于核对 Apollo 元数据键名和类型；未请求任何 episode 页面。live 88/88、manifest 267/267 是既有历史采集/校验记录，不是本轮全书网络运行，也不证明主页声明外的完整性。
- `.\.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_catalog_diff tests.test_kakuyomu_page_source tests.test_kakuyomu_workflow -q`：43 项通过。合成测试验证 v1/v2/v3 比较、改名/重排/分组变化、作品字段变化只报字段名、删除报告、新增清单拒绝覆盖并可由现有来源 CLI 完成选集导入；正文 fixture 覆盖 `p` ID、ruby、旁点、NBSP 与首段/后续段的 U+3000 缩进。episode 采集和 Provider/Notion 均未在本轮执行。
- 下一阶段仍需将作品字段保存为 manifest 版本并记录抓取时间，定义作品元数据变化对下游概要/知识的失效传播；再设计显式正文刷新与正文哈希、原始 HTML 或等效可追溯表示及父子版本，实施 AI/人类双版本及转换映射，并人工验收段落、ruby、旁点和空白。具体步骤和验收见[原文采集与成果归档方案](../../source-ingestion-and-publication-plan.md#搜索与双版本需求复核2026-11-16)。

## 2026-11-16 文档规划复核

- 基线：`main` HEAD `a3813c3`；本轮开始时工作区已有五份未提交 Markdown 修改，未回滚或覆盖。`git diff --stat ba9979e HEAD -- '*.py' 'requirements*.txt'` 无输出，说明所比较提交之间这些源码和依赖声明未变，不证明环境或真实服务状态未变。
- 当前 PowerShell 的 `.venv` 为 Python 3.14.7，`python -m pip check` 报告无依赖约束冲突；`requirements.txt` 未锁定版本。本机可找到 Pandoc 可执行文件，未核验版本、EPUBCheck 或阅读器。
- 对用户指定试点根目录只读检查：原文根目录存在且含 273 个文件，译文根目录存在且文件数为零；`source_manifest.json` 和既有计划 JSON 存在。`.\.venv\Scripts\python.exe scripts\validate_source_manifest.py --root <试点原文根目录> --manifest source_manifest.json` 报告 `artifacts=267 files_verified=267`；检查的是清单中列出的文件，不代表正文格式或平台目录之外的完整性。
- 使用已有 catalog、manifest 和译文根目录运行 `scripts\run_kakuyomu_workflow.py --plan-only`，未指定 `--plan-output`，返回 `ready_for_review`、`source_text_included=false`；这是未写入计划文件的预览，不能代替人工审核。尝试提取不存在的 `summary` 字段失败，因此本轮不据此报告问题数；既有 88 项及零问题数字仍属于下方历史导出记录。
- `.\.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_translation_plan tests.test_pipeline_contracts tests.test_tm_review tests.test_epub_builder -q`：前一同日检查点记录为 127 项通过、无跳过。输出含预期故障注入日志；仅覆盖相应合成测试，不代表真实模型或阅读器验收。
- 该前一检查点仅核对当前进程环境变量是否存在：`PROVIDER_DATA_POLICY`、JOJO/JYQF endpoint/key 及 `PROOFREAD_MODEL` 均未设置，仓库根目录无 `.env`；不排除其他进程或外部配置，也不证明端点不可用。该检查点未读取秘密、直接请求 Kakuyomu 作品页或 Provider、修改 Notion、审批计划或写入书籍数据。

## 2026-11-16 JOJO→JYQF 显式回退与当前验证

- 代码基线：最近一次代码变更为 `ba9979ed272152ee2ce3039306dfc685b4476374`，来自已合并 PR #67；后续 PR #68 仅同步 Markdown。本节完整回归记录来自 PR #67 验证阶段；本轮针对 `ba9979e` 代码基线单独复跑安全路径模块，结果见下方。根目录 `.env` 不存在，当前进程未发现 Provider allowlist、JOJO/JYQF endpoint/key 或 `PROOFREAD_MODEL`；未调用真实 Provider、Notion 或部署服务。
- 新增 `ENABLE_JYQF_FALLBACK`，默认关闭，可由环境变量或 JSON 配置显式打开。只有主模型路由到 JOJO 的阶段才可回退到固定 `deepseek-v4.1-flash`；仅连接错误、HTTP 408/429/5xx 触发。鉴权、400/403/404、响应契约错误和内容拦截不回退，JYQF 请求失败后直接返回错误，不级联到 Gemini。
- 开始章节扫描前，启动预检会逐 JOJO 阶段核验 JYQF URL、同阶段数据类别授权和远端凭据；本地 loopback 依项目的本地端点规则处理。若同时启用 Gemini 回退，只有运行时仍会回退到 Gemini 的阶段才检查该阶段的 Gemini 数据授权；JYQF 已接管的 JOJO 阶段不要求 Gemini 授权。实际创建备用 Provider 客户端前再次核验类别授权。备用调用可能产生额外费用；每次仅调用一次备用，不自动重试。真实模型 ID、端点协议与费用仍未验证。
- PR #67 自动审查发现三项问题：JOJO 已由 JYQF 接管时仍要求 Gemini 阶段授权、JYQF SDK 客户端会自动重试、README 将未覆盖回退路径的 mock E2E 写成该回退的验证证据。现已修正预检、只对 JYQF 备用客户端设置 `max_retries=0`，并将 README 限定为契约单测覆盖。回归覆盖“樱花初译、JOJO 校对/润色、JYQF 接管 JOJO 失败、Gemini 仅获初译所需类别”及备用 SDK 重试参数。`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestProviderRouting -q`：38 项通过；`tests.test_pipeline_contracts`：91 项通过。
- 全部非 E2E：PR #67 验证阶段对 21 个 `tests.test_*.py` 模块共运行 380 项、376 项通过、4 项跳过、0 项失败。普通权限下 3 项 symlink 用例因 `WinError 1314` 跳过，1 项 FIFO 用例因 Windows 不提供 `os.mkfifo` 跳过；此前获准的管理员 PowerShell 复跑该模块为 11 项运行、10 项通过、仅 FIFO 用例跳过，3 项 symlink 用例通过。本轮针对 `ba9979e` 代码基线运行 `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -v`：11 项运行、7 项通过、4 项跳过；详细输出确认 3 项因当前执行账户缺少符号链接权限而跳过，1 项因 Windows 不提供 `os.mkfifo` 跳过。用户本次提供的 `-q` 汇总为 9 项、3 项跳过，未列测试名；由于当前源码定义 11 个测试方法，该结果不能归属到当前代码基线。
- 完整 mock E2E：`.venv\Scripts\python.exe tests\run_tests.py` 运行 7 项、全部通过，199.765 秒，退出码 0；请求只发送给本地 mock server。该 E2E 未启用或断言 JOJO→JYQF 回退；回退配置与请求行为由合成契约单测覆盖。当前 OpenAI SDK loopback 客户端检查确认显式参数生效为 `max_retries=0`，未发起网络请求。`.venv\Scripts\python.exe -m compileall -q .` 与 `.venv\Scripts\python.exe -m pip check` 均通过。
- 首次、改动前的非 E2E 回归曾有一项 `test_cli_escapes_nonprintable_chapter_key_characters` 得到退出码 1 而非 2；该测试单独运行、整个模块运行及随后完整重跑均通过。未复现原因，作为一次性异常记录，不计入本次改动后的失败数。
- 管理员 PowerShell 复跑命令（此前获准运行结果为 11 项中 10 项通过、仅 FIFO 跳过；3 项符号链接用例均通过）：

  ```powershell
  Set-Location -LiteralPath 'D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System'
  .\.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -v
  ```

  若管理员终端仍报告 `WinError 1314`，可在 Windows 设置中开启“开发者模式”后重开终端，或让管理员在本机安全策略中为该账户授予“创建符号链接”用户权限并重新登录。管理员复跑由用户授权，仅用于本地测试；未更改 Windows 系统策略。
- `.venv\Scripts\python.exe -m pip list --outdated`（2026-11-16，只读查询）报告 `numpy 2.5.4→2.5.5`、`openai 3.50.0→3.51.0`、`tenacity 9.1.4→9.2.1` 和工具 `pip 26.2.1→26.3`。`requirements.txt` 未锁定版本；更新提示本身不足以证明兼容性或安全收益，因此本次未安装/升级依赖。`pip check` 仅确认当前环境依赖约束无冲突，不是漏洞审计。

## 2026-11-16 PR #64/#65 合并与试点计划导出

- 沿革：PR #64 文档同步合并提交为 `16899a1f55a798a440157b5c2265211c953ea0d9`；后续 PR #65 也只修改 Markdown，并于 2026-11-16 合并为 `fe74916662843fca79bd09915b98b89c96377a5f`。代码与测试基线仍为 `c988c4b749a9972a89edffe9bc2c4bc867ebb3da`；此处记录合并沿革，不作为持续更新的 `main` HEAD 指针。
- 对试点运行的 PowerShell 命令如下；执行时目标计划文件尚不存在。CLI 对 `--plan-output` 采用排他新建，重跑需指定一个新文件名：

  ```powershell
  $sourceRoot = 'D:\OWN\Programming\AI\TranslatorAI\祝福のネトラレラ(祝福的寝取系女主)\生肉'
  $translationRoot = 'D:\OWN\Programming\AI\TranslatorAI\祝福のネトラレラ(祝福的寝取系女主)\熟肉'
  $planOutput = Join-Path $sourceRoot 'translation_plan_review_2026-11-16.json'
  .\.venv\Scripts\python.exe scripts\run_kakuyomu_workflow.py --source-root $sourceRoot --catalog source_catalog.discovered.json --translation-root $translationRoot --manifest source_manifest.json --plan-only --plan-output $planOutput
  ```

  退出码 0，`status=ready_for_review`，88/88 来源通过核验、0 问题；摘要 `36dae9c08069ce5c66eddc1e870a0aa4aa4d1724b00589ed9a5be62ce4bc22d4` 与独立重算一致。计划文件在仓库外的原文根目录，未纳入 Git。
- 结构化核对确认 88 个位置中的 ID、位置、来源文件/版本、译文目标和 TM key 唯一；目录标题有 1–87 连续编号话目，位置 48 是一条幕间。88 个译文目标均不存在。该核对不代替人工确认正文格式、来源完整性或映射是否符合预期。
- 本次报告记载 0 网络请求、0 Provider 调用、`source_text_included=false`、1 次文件写入（计划 JSON）。未创建审批回执，未执行 Provider 翻译；运行时配置仍需单独核验。
- PR #64 的合并及计划的人工审阅边界见[审阅交接](../../handoffs/2026-11-16-pilot-plan-review.md)。本轮只修改 Markdown 文档；未因文档同步重复运行代码测试。

## 2026-11-16 主线复核（PR #63 后）

- 基线：`main` HEAD `fe43ea3fb9ff6ac3a901e4c73641bcb9c6af38e6`；该提交只同步 Markdown，代码基线为 `c988c4b749a9972a89edffe9bc2c4bc867ebb3da`。本轮基于该主线创建 PR #64 文档分支，代码未变更。
- 当前 checkout 普通权限运行 `.\.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -v`：11 项运行、7 项通过、4 项跳过；3 项符号链接测试因 `WinError 1314` 缺少创建权限，1 项 FIFO 测试因 Windows 不提供 `os.mkfifo` 跳过。
- 经用户授权在管理员 PowerShell 下重跑同一模块：11 项运行、10 项通过、1 项因 Windows FIFO 能力跳过；3 项符号链接测试均执行并通过。管理员运行命令为 `.\.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -v`。
- 2026-11-16 再次在管理员上下文运行同一模块：11 项运行、10 项通过、1 项 FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过；3 项符号链接用例均执行并通过。该次运行位于 PR #65 合并后的文档基线 `fe749166`，被测代码仍与 `c988c4b` 一致。
- 用户另行提供的 `-q` 结果为 9 项、3 项跳过；该汇总不含测试名称/原因，且测试数与当前 checkout 的 11 个测试方法不符，因此不将其归属到当前 SHA。当前 checkout 的普通权限和管理员结果以上述 verbose 运行记录为准。
- GitHub 复核确认 PR #56、#58、#62、#63 均已合并；创建本次 PR #64 前，`gh pr list --state open` 返回空列表。PR #62 合并提交为 `c988c4b`，PR #63 文档同步提交为 `fe43ea3`。
- 当前代码基线完整非 E2E 回归：按 `tests/test_*.py` 扫描并排除 `test_e2e.py`，发现 21 个模块；运行 368 项、0 失败、4 项跳过（3 项符号链接权限限制、1 项 Windows FIFO 能力限制）。该结果运行于 PR #64 的文档分支，代码未偏离 `c988c4b`。
- 当前完整 mock E2E：`.venv\Scripts\python.exe tests\run_tests.py` 运行 7 项、全部通过，242.450 秒，退出码 0。输出中的内容过滤和段落错配异常来自预期负向 fixture；请求只发往本机 mock server。
- `.venv\Scripts\python.exe -m compileall -q pipeline.py rag_engine.py utils.py source_manifest.py source_ingestion.py chapter_transaction.py story_summary_review.py tm_review.py epub_builder.py scripts tests` 与 `.venv\Scripts\python.exe -m pip check` 通过；后者输出 `No broken requirements found.`。
- 本次只检查配置是否存在，没有读取任何密钥值：仓库根 `.env` 不存在，当前进程未设置 `PROVIDER_DATA_POLICY`、JOJO/JYQF endpoint/key 或 `PROOFREAD_MODEL`。本次没有调用真实 Provider、Notion 或部署环境。
- 试点本地数据只读复核：`scripts/validate_source_manifest.py --root <试点生肉目录> --manifest source_manifest.json` 返回 `schema_version=1 artifacts=267 files_verified=267`。同一原文根和译文根运行 `scripts/run_kakuyomu_workflow.py --catalog source_catalog.discovered.json --manifest source_manifest.json --plan-only` 返回 `ready_for_review`，88/88 来源通过核验、0 问题；报告记录 0 网络请求、0 Provider 调用、0 文件写入，且 `source_text_included=false`。当前译文根文件数为 0。映射摘要 `36dae9c08069ce5c66eddc1e870a0aa4aa4d1724b00589ed9a5be62ce4bc22d4` 尚未人工批准，不等于翻译执行许可。

## 2026-11-16 翻译计划审批门禁（PR #62 已合并）

- 基线：PR #62 分支 `codex/translation-workflow-next-20261116` 基于 `origin/main` HEAD `3abc69eb5c13cc2c86780cd08748d5ecc7ba82d2`；PR 于 2026-11-16 squash 合并，当前 `main` HEAD 为 `c988c4b749a9972a89edffe9bc2c4bc867ebb3da`。
- 新增 `translation_plan_approval.py` 和 `scripts/approve_translation_plan.py`。稳定摘要绑定工作 ID、解析后的源/译文根目录、catalog/manifest 路径及每话 ID、位置、标题、源文件/版本、目标路径和 TM 键；不绑定目标是否已存在等运行状态，以支持相同映射的安全续跑。审批命令展示映射并要求输入完整 SHA-256，成功后排他新建回执。
- `scripts/run_kakuyomu_workflow.py` 的翻译执行现在要求 `--approval-receipt`。计划或来源身份改变时摘要不匹配并拒绝；只因目标译文已存在而阻塞时，可核验原回执后续跑，但仍检查输出、TM 与本章事务是否一致。无回执时返回 `approval_required`，不创建 `TranslationPipeline`。`--plan-only` 默认 stdout 零写入；显式 `--plan-output` 才会排他新建计划 JSON。
- 回执是本地普通 JSON，没有签名、身份认证或防篡改证明；`approved_by` 是调用者声明。它只证明本地流程记录了一次摘要确认，不证明操作者身份、人工审阅质量或翻译质量。真实 Provider 未调用。
- 验证：`python -m unittest tests.test_translation_plan_approval tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow -q` 运行 25 项、全部通过；当前全部非 E2E unittest 运行 368 项、0 失败、4 项因普通权限下符号链接创建及 Windows FIFO 能力跳过；管理员专项覆盖所有符号链接路径。`python tests/run_tests.py tests.test_e2e.E2ETestSuite.test_kakuyomu_catalog_runs_archive_to_versioned_mock_translation` 运行 1 项、通过；完整 `.venv\Scripts\python.exe tests\run_tests.py` 运行 7 项、通过，耗时 253.608 秒，退出码 0。E2E 通过本地 mock HTTP 服务；负向 fixture 的内容拦截/段落错配输出是预期行为，不代表真实 Provider 测试。
- Python `py_compile` 覆盖新增审批模块、CLI、编排器和对应测试，通过；`git diff --check` 通过。管理员 PowerShell 下当前安全路径模块 11 项运行、10 项通过、1 项因 Windows 不支持 FIFO 跳过；3 个符号链接用例实际运行并通过。用户另行提供的 9 项/3 项跳过输出计数不同，单独保留，不替代当前 checkout 结果。
- E2E 修复轨迹：首次完整运行发现待审批结果缺少已发现 catalog 路径；第二次发现二阶段 fixture 未复用 discovery checkpoint/adapter，导致流程在建流水线前退出。修正返回字段和 fixture 后，目标 E2E 及最终完整 runner 均通过。
- GitHub PR #56 已处于 `MERGED`；PR #62 也已合并，没有配置状态检查。真实 Provider/API、88 话映射与原文格式人工验收、Notion、EPUB 阅读器和部署仍未验证。

## 2026-11-16 PR 60 合并后基线

- 当前主分支：`main`，HEAD `df4e3ed84aee8616e10dafde4f6608017bd7b3e2`。PR #60 将只读 Kakuyomu 章节映射预览 squash 合并；合并树与已验证分支 `codex/translation-plan-preview-20261116` 的 tree `a3cef677a0407d24392fafd81eb9b87c8ba05c0c` 一致。
- 当前代码树完整非 E2E unittest：20 个模块运行 358 项，0 失败、4 项按 Windows 符号链接权限/FIFO 能力跳过。管理员权限安全路径复跑 11 项，10 项通过、仅 FIFO 跳过；3 项符号链接用例均执行通过。
- 当前代码树本地 mock E2E：`.venv\Scripts\python.exe tests\run_tests.py` 运行 7 项，245.766 秒，退出码 0。负向 fixture 的 content-filter 与段落错配异常是预期输出；未调用真实 Provider。
- GitHub PR #60：Codex 自动审查完成且无 findings；CodeRabbit 在合并时仍为 `in_progress`；commit status 列表为空，未发现 CI 检查结果。PR 已合并，不把仍运行的 CodeRabbit 检查称为通过。
- 本机 `--plan-only` 对 88 话试点返回 `ready_for_review`，88/88 个来源通过文件哈希/版本关系核验，0 问题、0 目标冲突、0 网络请求/Provider 调用/写入。人工映射与原文格式验收仍未完成；摘要不是签名审批回执，也未被正式运行强制校验。
- 真实 Provider/API 调用、翻译质量、Notion、EPUBCheck/目标阅读器和部署仍未验证；最近一次本机 Provider 配置存在性检查未发现 `.env`、Provider allowlist、JOJO/JYQF endpoint/key 或 `PROOFREAD_MODEL`。

## 2026-11-16 PR #58/#59 检查点（历史）

- 当前主分支：`main`，HEAD `75305937a6b8020ab2dfc515c720f4fa871c5dce`。PR #58 于 2026-11-16（Asia/Shanghai）以 squash 合并；实现/测试提交为 `8f1f89fb62a221fffd8415489fff82cbf4248116`，PR #59 随后同步项目状态文档。
- 完整非 E2E unittest：按仓库既有模块选择运行 351 项，0 失败、4 项跳过。定向 Kakuyomu adapter/workflow 与 EPUB builder 回归运行 52 项，全部通过。
- 完整本地 mock E2E：`.venv\Scripts\python.exe tests\run_tests.py` 运行 7 项，266.420 秒，退出码 0。输出中的 content-filter 与段落错配异常来自预期负向 fixture；未调用真实 Provider 或 Notion。
- 安全路径专项：普通权限运行 11 项时，3 个符号链接用例因 `WinError 1314` 跳过，FIFO 用例因 Windows 不支持跳过。随后依用户授权以管理员 PowerShell 重跑：11 项中 10 项通过、仅 FIFO 用例跳过；3 个符号链接用例均实际执行并通过。
- Python `compileall` 与 `git diff --check` 通过。synthetic/mock 测试不代表真实 Provider、翻译质量、出版文件、阅读器或部署已验收。
- PR #58 所有 inline review threads 均已解决；没有 review submission 为 `APPROVED`，CodeRabbit check 为 `skipped`。合并前检查得到 `main` 未启用 branch protection，仓库 rulesets 查询为空，未发现 required-check/审批门禁。用户明确要求合并后已合并；跳过的 CodeRabbit 检查不记为通过。
- 最近一次本机 Provider 配置存在性检查未发现根目录 `.env`，Process/User/Machine 环境也未设置 `PROVIDER_DATA_POLICY`、JOJO/JYQF endpoint/key 或 `PROOFREAD_MODEL`。没有读取密钥值；真实 Provider 单话翻译仍受配置缺失阻塞。
- 仍未验证：获准 Provider 的真实端点调用及单话翻译、人工原文/译文格式与质量验收、Notion、EPUBCheck/目标阅读器，以及部署。下一步依赖安全提供 Provider 配置与 allowlist，再执行受控单话翻译并人工验收。

## 2026-11-16 Kakuyomu 本地映射预览验证

- 实现分支：`codex/translation-plan-preview-20261116`，基于 `origin/main` `75305937a6b8020ab2dfc515c720f4fa871c5dce`；已由 PR #60 squash 合并至 `main`，合并提交 `df4e3ed84aee8616e10dafde4f6608017bd7b3e2`。新增 `scripts/run_kakuyomu_workflow.py --plan-only`，可对已有 catalog 做只读计划检查，不需要项目 Provider 配置。
- `.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_translation_plan tests.test_kakuyomu_workflow -q`：15 项通过。覆盖只读行为、JSON CLI、不泄露原文/译文、目标文件冲突、catalog 元数据错配、来源更新后的 normalized 过期、normalized 文件缺失及 manifest 缺少 normalized artifact。
- 当前分支完整非 E2E unittest：按 `tests/test_*.py` 逐模块运行并排除 `test_e2e.py`，20 个模块共 358 项，0 失败、4 项跳过。跳过项为 3 个普通权限下无法创建符号链接的用例及 1 个 Windows 不支持的 FIFO 用例；随后管理员权限复跑安全路径模块，11 项中 10 项通过、仅 FIFO 跳过，3 个符号链接用例均执行通过。用户提供的同名测试输出为 9 项、3 项跳过；因该计数与当前 checkout 中的 11 项不同，分开记录，不将其当作本分支基线。
- `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 运行 7 项，245.766 秒，退出码 0。输出中的 content-filter 和段落错配异常来自预期负向 fixture；仅访问本机 mock server，不代表真实 Provider 已验证。
- `.venv\Scripts\python.exe -m py_compile scripts\run_kakuyomu_workflow.py tests\test_kakuyomu_translation_plan.py` 通过；`.venv\Scripts\python.exe -m pip check` 未发现依赖冲突。跟踪中的 84 个 Markdown 文件本地链接目标存在性检查通过；扫描仅核对目标路径，不验证外链可访问性或锚点语义。
- 试点本地 source manifest 只读核验：`schema_version=1 artifacts=267 files_verified=267`。以已有 `source_catalog.discovered.json` 和空译文目录运行 `--plan-only`：退出码 0，`status=ready_for_review`，88/88 个来源版本通过核验，问题数和目标冲突数均为 0；`plan_sha256=9bd9579eb95956b17d08ff3142ac51973fd14612b0a91246fb55fa58141db4a2`。报告不含章节正文，记录 0 次网络请求、Provider 调用和文件写入。
- `ready_for_review` 仅表示本地映射与来源快照可供人工核对，不表示人工批准；摘要不是签名回执，正式翻译命令目前不强制校验它。当前没有检测到 `.env`、Provider allowlist、JOJO/JYQF endpoint/key 或 `PROOFREAD_MODEL`，所以本轮未调用真实 Provider。

## 2026-11-16 7135904 基线验证（历史快照）

- 当前 checkout：分支 `codex/translation-workflow-20261115`；已验证的代码/测试基线为 `71359040b88434a37ac379247674a6155e614f86`。本地工作区干净。PR 和审查状态见[续接交接](2026-11-15-translation-workflow.md#2026-11-16-7135904-后续复核)。
- 完整非 E2E 单测命令：

  ```powershell
  $targets = rg --files tests | Where-Object { $_ -match '^tests[\\/]+test_.*\.py$' -and $_ -notmatch 'test_e2e\.py$' } | ForEach-Object { ($_ -replace '[\\/]', '.') -replace '\.py$', '' }
  & .\.venv\Scripts\python.exe -m unittest @targets -q
  ```

- 在代码/测试提交 `7135904` 上运行 350 项，0 失败、4 项跳过。当前普通 Windows 会话的 `tests.test_security_path_traversal` 为 11 项运行、7 项通过、4 项跳过；3 个符号链接用例因 `WinError 1314` 无创建权限跳过，FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过。当前执行会话未能以管理员权限运行。
- 两个聚焦回归集合：`tests.test_epub_builder tests.test_pipeline_contracts tests.test_kakuyomu_workflow` 为 108 项通过；`tests.test_kakuyomu_page_source tests.test_source_ingestion tests.test_kakuyomu_workflow` 为 62 项通过。
- `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过，348.780 秒，退出码 0；content-filter 与段落错配异常来自预期负向 fixture。未调用真实 Provider 或 Notion。
- Python `compileall`、`git diff --check` 及提交前 Markdown 本地链接目标检查通过。上述测试为本地 synthetic/mock 验证，不代表真实 Provider、Notion、翻译质量、出版文件或部署已验收。
- 用户另外提供 `.\.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -q` 输出：9 项运行、3 项跳过、0 失败。该计数与 `7135904` 基线的 11 项测试不同，且输出未含 HEAD、逐项跳过原因或权限状态，不绑定到该基线。该时点若需验证符号链接用例，可在管理员 PowerShell 中运行下方命令；FIFO 在 Windows 仍可能正常跳过：

  ```powershell
  Set-Location -LiteralPath 'D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System'
  ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
  .\.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -v
  ```

  第二行应返回 `True`。
- 代码/测试基线 `7135904` 之后，PR #58 的 Markdown 状态同步 head 为 `854bd861f532675cf293b844e90bd26cdbd677d2`。该 head 上新增两条尚未解决的 Codex review：chunked HTTP 响应 `IncompleteRead` 未转为可恢复暂停，以及相对 `pandoc_executable` 在切换 `cwd` 后失效。代码未在本次 Markdown-only 工作中修改。review submissions 仍只有 `COMMENTED`，没有 `APPROVED`；该 head 的唯一 check-run 是 CodeRabbit `skipped`。`main` 分支保护读取因集成返回 403，正式审批/required-check 门槛未知。详见[续接交接](2026-11-15-translation-workflow.md#2026-11-16-合并前状态复核-854bd86)。
- 2026-11-16 本机 Provider 配置存在性预检只输出布尔状态：根目录 `.env` 不存在；`PROVIDER_DATA_POLICY`、`JOJO_BASE_URL`、`JOJO_API_KEY`、`JYQF_BASE_URL`、`JYQF_API_KEY` 和 `PROOFREAD_MODEL` 在 Process/User/Machine 环境均未设置。未读取或输出任何配置值或密钥；该检查点无法执行真实 Provider 单话翻译。
- 真实 Provider/Notion、人工译文与来源格式验收、EPUBCheck/阅读器和部署仍未验证。

## 2026-11-16 PR 审查回归工作区（历史快照）

- 基线为分支 `codex/translation-workflow-20261115`、HEAD `bd9f4f3996c0117d7d69af6389029092b146808c`；本节结果覆盖该基线上的未提交修复与回归测试，不代表远端 PR head 已包含这些改动。
- 本增量修复审查确认的边界：Kakuyomu 重跑只跳过与来源版本/TM/译文一致的已提交章节；章节位置显式传入摘要与指导选择；来源抽取校验实际读取字节；RAG 以原子二进制写入的字节快照计算 TM 指纹；对齐复用统一段落拆分；跨 Windows 盘符的根目录视为互不包含；EPUB 禁用正文 YAML 元数据、按 OPF spine 正文顺序映射章节，并用同一 manifest 字节快照完成解析、验证和哈希。
- 完整非 E2E unittest 选择运行 348 项，0 失败、4 项跳过。3 项符号链接用例在普通权限会话中因 `WinError 1314` 跳过，FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过。
- 之后以 `Start-Process -Verb RunAs` 启动 PowerShell 重跑 `tests.test_security_path_traversal -v`：11 项运行，10 项通过、1 项跳过、0 失败；三个符号链接用例均通过，FIFO 用例仍因平台能力跳过。用户此前提供的 9 项/3 项跳过输出未提供 HEAD 与跳过原因，仍作为独立历史结果，不替代本次专项结果。
- `.venv\Scripts\python.exe tests\run_tests.py` 完整本地 mock E2E：7 项通过，230.911 秒，退出码 0。测试输出中的 content-filter 和段落错配异常来自预期负向 fixture。
- 当前工作区的 `compileall`、`git diff --check` 和 Markdown 本地链接目标检查通过。此记录不表示真实 Provider/Notion 调用、人工译文/版式验收、EPUBCheck/阅读器或部署已通过。
- GitHub PR 状态的 `bd9f4f3` 与未推送工作区内容均为本历史检查点快照；当前 PR 状态以本文开头的 `e9adc8d` 实现基线及[续接交接](2026-11-15-translation-workflow.md#2026-11-16-提交与-pr-状态复核)中的后续记录为准。

## 2026-11-15 当前工作区定向验证

- 基线：分支 `codex/translation-workflow-20261115`、当前 HEAD `c3f313b`；工作区包含续接开始前的未提交修改和本任务增量，完整保留清单见 handoff。Provider 环境为本机 `.venv` Python 3.14.7。
- 当前 source-only 真实采集状态：Kakuyomu 作品主页目录发现 88 个公开 episode ID，与 `publicEpisodeCount=88` 相等；采集完成 88/88，生成 88 个 normalized 单话 Markdown 和一份 793,357 字节的有序全书 export。未调用 Provider。source manifest `schema_version=1` 的 267 个文件型 artifact 经 `scripts/validate_source_manifest.py` 全部 SHA-256 核验通过。
- parser v4 支持 `widget-episodeBody`/`js-episode-body`，保留段落边界、ruby 与 emphasisDots 表示、U+3000。真实首话结构检查观察到段落/ruby/U+3000，emphasisDots 由 synthetic fixture 覆盖。保存的是抽取后的 UTF-8 可见文本，不保留原始 HTML。请求间隔默认 2 秒，adapter 与 CLI 均限制为 1.5–3 秒。
- 指定试点书籍已按用户明确确认记录为已授权；用户也已授权 JOJO/JYQF 各自职责所需的最小数据类别。阶段预检和别名路由通过合成测试，但 `PROVIDER_DATA_POLICY` 仍默认为空，实际 allowlist 尚未本地配置；其他 Provider、Gemini 和 Notion 不在该授权范围。疑似旧凭据按用户指示视为已轮换。平台访问规则观察与用户“不需要官方澄清”的决定分开记录；不称平台背书或法律结论。
- 本轮未调用真实 Provider 或 Notion，也未验证翻译质量、EPUB 阅读器或部署。译文目录仍为空，正文段落/ruby/标点人工验收尚未完成。用户指定书籍授权和 JOJO/JYQF 最小职责类别已确认；运行时 Provider allowlist 仍为空。测试跳过项不能记为通过。
- 本次相关模块定向单测 `.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_page_source tests.test_kakuyomu_workflow tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_epub_builder -q`：114 项通过；后续 U+3000 流水线修复后的合并相关回归为 195 项通过，完整 mock E2E 为 7 项通过，详见[全目录采集与最终回归](#2026-11-15-kakuyomu-公开目录全量采集与-i3-导出)。
- 完整 mock E2E runner 会在最终 `OK` 汇总前打印若干 pipeline 失败栈；这些来自 runner 的预期负向 fixture（content filter、段落错配等），不能单独视为 suite 失败。

### 2026-11-15 Kakuyomu 公开目录全量采集与 I3 导出

- 用户确认试点作品已获得明确授权；用户是普通读者，要求从作品主页发现全部公开目录，再逐话通过普通 episode URL 获取正文，并明确表示不需要官方澄清。按此用户决定实施；平台规则观察保留为风险背景，不表述为平台背书或法律结论，也不设为本试点等待官方答复的前置条件。采集遵守 `robots.txt`，不登录、不跟随重定向、不访问 `/read`，不调用未文档化 API。请求间隔默认 2 秒，adapter 与 CLI 将其限制为 1.5–3 秒。
- 真实 source-only 运行发现主页声明的 88 个公开 episode，与 `publicEpisodeCount=88` 一致；逐话采集完成 88/88。最终 source manifest `schema_version=1` 的 267 个文件型 artifact 全部通过 SHA-256 验证；生成 88 个 normalized 单话 Markdown 与一份 793,357 字节的有序全书 export。保存抽取后的 UTF-8 可见文本，不保存原始 HTML；未调用 Provider 或 Notion。该目录范围不包含草稿/私有话，不证明站点声明范围外的完整性，也不是同一时刻的原子快照。
- Parser v4 处理 `widget-episodeBody`/`js-episode-body`，保留段落边界、将 ruby 转为 `｜基字《读音》`、将 emphasisDots 转为 `｜文本《・・・》`，并保留 U+3000；真实首话可见段落/ruby/U+3000，旁点由 synthetic fixture 覆盖。随后 mock E2E 暴露 `utils.split_paragraphs` 及 pipeline 额外 `.strip()` 会剥除 U+3000；已改为只裁剪 ASCII 空白，并在 annotation/translation 段落拆分时复用此函数。新增 `TestParagraphContracts.test_split_paragraphs_preserves_fullwidth_and_nonbreaking_indent`。
- 修复后 `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestParagraphContracts tests.test_source_pipeline_linkage -q`：36 项通过；Kakuyomu 两项 URL 到 mock 翻译 E2E 定向运行：2 项通过；相关模块合并回归（Kakuyomu adapter/workflow、manifest/ingestion/materialization、EPUB builder、pipeline contracts、source linkage）195 项通过；`.venv\Scripts\python.exe tests\run_tests.py`：7 个本地 mock E2E 测试方法通过，210.940 秒，退出码 0。首次 U+3000 修复前的 E2E 暴露了上述缺陷，修复后定向与完整 E2E 均通过。
- Python `py_compile`（`utils.py`、`pipeline.py` 和新增/修改的对应测试）及两个 Kakuyomu CLI `--help` 通过。真实来源根目录 `source_manifest.json` 只读检查：`schema_version=1 artifacts=267 files_verified=267`。人工正文/ruby/标点验收、真实 Provider 翻译、Notion、EPUBCheck/阅读器与部署仍未验证；译文目录仍为空。

### 历史检查点：Kakuyomu 主页目录发现与逐话续传

以下内容是 parser v4 和真实全目录采集前的阶段记录；与当前状态不一致之处以本节首部和[全目录采集记录](#2026-11-15-kakuyomu-公开目录全量采集与-i3-导出)为准。

- 用户明确要求普通读者场景从作品主页发现完整公开目录，再逐话通过普通 episode URL 获取正文；不依赖作者 ZIP。`discover_kakuyomu_work_catalog()` 读取主页 Next.js Apollo `Work.tableOfContentsV2`，按目录组顺序展开 episode ID/title，校验唯一条目数与 `publicEpisodeCount` 相等后生成普通 episode URL。解析缺字段、重复 ID、计数不符、robots 拒绝或站点结构变化时 fail-closed，不请求章节正文。
- `scripts/ingest_kakuyomu_pages.py --work-url` 可单独发现、排他保存 `source_catalog.discovered.json`、将目录交给 checkpoint 后逐话请求并即时归档；此来源采集模式不需要 Provider 配置。`scripts/run_kakuyomu_workflow.py --work-url` 先预检 Provider，再将发现/采集、来源版本物化、确定性路径/TM 键/`CHAPTER_MAP` 与生产翻译流水线串接。robots 和目录元数据/限额快照保持 fingerprint；每话 raw 正文独立保存哈希并记录到 checkpoint。暂时失败后从首个未完成话继续，已完成正文不重抓；累计正文限额从 manifest 中校验后的已完成 raw 版本恢复。该流程是跨时间滚动采集，不是同一时刻的原子全书快照；目录未变的完整 checkpoint 不自动更新正文。两个入口均不登录、不跟随重定向、不访问 `/read`，默认请求间隔 2 秒；主页公开目录不包括草稿/私有话，也不证明站点声明范围外的作品完整性。
- `.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_page_source tests.test_kakuyomu_workflow -q`：23 项通过，包含临时 503 后只续取未完成话和恢复累计文本限额。相关回归命令（包括来源、审核、Provider 契约、RAG 与安全模块）309 项运行、305 项通过、4 项 Windows 能力限制跳过、0 项失败。跳过为 3 项符号链接 fixture（`WinError 1314`）和 1 项 FIFO fixture（Windows 不支持 `os.mkfifo`）；故障注入错误日志是预期测试输出。
- `.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_kakuyomu_catalog_runs_archive_to_versioned_mock_translation`：1 项通过，由 runner 启动本地 mock server。该 synthetic E2E 从主页目录 fixture 贯通到所有目录页面、归档、版本化物化、确定性章节映射和 mock 翻译/TM；不访问 Kakuyomu 或真实 Provider。完整 `.venv\Scripts\python.exe tests\run_tests.py` 的最新结果另见本节后续记录。
- `.venv\Scripts\python.exe tests\run_tests.py`：7 个本地 mock E2E 测试方法通过，261.806 秒，退出码 0。输出中的 content-filter、段落数量不匹配等失败堆栈来自预期负向 fixture；runner 最终 unittest 汇总为 `OK`。未调用真实 Kakuyomu、Provider 或 Notion。此前 235.228 秒结果是主页发现实现但逐话续传改造前的历史检查点。
- 2026-11-15 经配置代理进行一次真实主页结构探测：发现 88 个唯一 episode 条目，与页面 `publicEpisodeCount=88` 相符；只检查目录结构，没有批量请求章节正文。第一话的真实导入是单话独立证据，不能视为全书下载或格式人工验收。
- `scripts/ingest_kakuyomu_pages.py --help` 与 `scripts/run_kakuyomu_workflow.py --help` 可执行并显示 `--work-url`。全目录真实正文抓取、真实 Provider 翻译、段落/ruby/标点人工验收、公开分发范围及平台批量访问规则仍未由这些验证证明。

### 2026-11-15 Kakuyomu 显式 URL 单话导入

- 用户明确指定普通读者场景直接通过其提供的普通 episode URL 获取原文，并确认试点作品已获授权；作者专用 ZIP 不作为本试点输入或阻塞。此前针对页面做过一次结构探测；本次 adapter 使用显式 JSON catalog 再次请求 `robots.txt` 和该单一页面，不遍历作品目录、不请求 `/read`、不登录、不跟随重定向，默认请求间隔 2 秒。
- 导入前复核用户指定原文根目录为空，且 `source_catalog.json`、`source_manifest.json`、`source_checkpoint.json` 均不存在；以 `CreateNew` 新建只含一话 URL/ID/顺序的 catalog，再将归档写入原文根目录。该目录位于仓库外，保留原样，不将书籍内容纳入版本控制或日志。
- `.venv\Scripts\python.exe scripts\ingest_kakuyomu_pages.py --source-root <原文根目录> --catalog source_catalog.json --output-root <原文根目录> --request-delay-seconds 2`：退出码 0，报告 `status=complete`、`discovered_count=1`、`completed_count=1`、`pending_count=0`。命令输出不含正文。用户原文根目录中的 manifest 记录 episode metadata 与 raw text 两个文件型 artifact；raw artifact 为 9,841 字节。
- `.venv\Scripts\python.exe scripts\materialize_source_markdown.py --root <原文根目录> --work-id 16817330668011048405 --episode-id 16817330668011089189 --manifest source_manifest.json --max-bytes 16777216`：创建 normalized artifact `v-49f52b5057a5317e202b57b6f01ffadd3d86ae2f5603474ce6dbb93796274d9d`，其父版本为 raw `v-aa5bcc437805cce5805e2b5e61cce32478e1a8efd09702f9f03beaa7e76550be`。两份文件均为 9,841 字节且 SHA-256 均为 `46a3b70f4f514be3f86396d477cae7bcc89f45f4ea23d2773f1e5657ea1f393f`；字节序列比较相同。本步骤不清洗或展示正文。
- `.venv\Scripts\python.exe scripts\validate_source_manifest.py --root <原文根目录> --manifest source_manifest.json`：`schema_version=1`、3 个 artifact、3 个文件校验通过。`tests.test_kakuyomu_page_source` 的 HTTP/HTML 均为 synthetic fixture，不访问网络。
- 专项单测 `.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_page_source tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli -q`：74 项通过；`.venv\Scripts\python.exe -m unittest tests.test_source_markdown_materialization -q`：16 项通过。新 adapter、CLI 和测试 `py_compile`、CLI `--help`、`git diff --check` 通过。
- 人工正文/段落/ruby 标点验收、后续章节 URL 清单、`CHAPTER_MAP`/TM 键以及真实 Provider 翻译仍未完成。用户授权指定作品不等于平台对批量抓取或公开分发的许可；本次只访问用户指明的普通 episode URL，且遵守 robots 和请求间隔。

## 2026-11-15 当前 checkout 回归验证

- Kakuyomu URL adapter 增量后的相关回归：`.venv\Scripts\python.exe -m unittest tests.test_kakuyomu_page_source tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_story_summary_review tests.test_tm_review tests.test_epub_builder tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit tests.test_rag_engine_unit tests.test_scratch_filter -q`：298 项运行，294 项通过、4 项因 Windows 符号链接/FIFO 能力限制跳过、0 项失败。跳过为 3 项符号链接创建权限限制（`WinError 1314`）和 1 项 Windows 不支持 FIFO；故障注入错误日志是预期 fixture。
- URL adapter 首次实现后的历史 `.venv\Scripts\python.exe tests\run_tests.py`：5 个本地 mock E2E 测试方法通过，251.047 秒，退出码 0；该历史批次尚未包含下方新增的 URL 到翻译链路测试。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_story_summary_review tests.test_tm_review tests.test_epub_builder tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit tests.test_rag_engine_unit tests.test_scratch_filter -q`：加入来源到版本化 mock 翻译端到端用例后，286 项运行、282 项通过、4 项按 Windows 能力跳过、0 项失败。跳过为 3 项符号链接创建权限限制（`WinError 1314`）和 1 项 Windows 不支持 FIFO；故障注入中的错误日志属于预期测试场景。
- Kakuyomu 作者 ZIP/TXT 边界增量后，`.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli -q`：62 项通过；新增 UTF-8 `.txt` 用例仅使用合成内容。未因该测试变更生产代码，因此未重跑完整 mock E2E。
- `.venv\Scripts\python.exe tests\run_tests.py`：5 个本地 mock E2E 测试方法通过，231.163 秒，退出码 0。新增用例贯通显式本地 catalog 导入、normalized 来源版本物化、`CHAPTER_MAP.source_version_id`、真实 `TranslationPipeline.run_all()` 的本地 mock 四阶段请求、译文写入和 TM 来源版本记录。该路径使用合成日文、mock embedding 与本机 HTTP mock；未调用真实 Provider、Notion、Kakuyomu 或读取书籍正文。
- `.venv\Scripts\python.exe -m py_compile tests\test_e2e.py`、`git diff --check`：通过。路由改动前的 `compileall`、`pip check` 及 Markdown 链接结果见各自检查点；本轮全仓 Markdown 链接检查结果记录于当前 handoff，链接检查不等价于完整 CommonMark/GitHub 渲染器验收。
- 该回归只证明当前代码在合成数据和本地 mock 上的契约行为；不证明 JOJO/JYQF 端点、模型 ID、当前凭据、平台自动采集、真实译文质量、EPUB 阅读器兼容性或部署可用。

## 2026-11-15 Kakuyomu URL 到 mock 翻译端到端验证

- 新增 `tests.test_e2e.E2ETestSuite.test_kakuyomu_page_archive_flows_through_versioned_mock_translation`。使用 `tests.test_kakuyomu_page_source` 的 synthetic `robots.txt`/HTML 和 FakeOpener，不发出 Kakuyomu 网络请求；调用生产 `KakuyomuPageAdapter` 与 `collect_source` 将显式普通 episode URL 的可见文本写入 manifest，再物化 normalized Markdown。
- 测试显式构造含 normalized `source_version_id` 的 `CHAPTER_MAP`，调用生产 `TranslationPipeline.run_all()`，由仓库本地 mock server 响应四个阶段请求；校验请求仅含 robots 与 catalog 页面、归档文本、译文写入及 TM `source_provenance` 版本绑定。多段原文按段落进入 TM，测试逐段拼接核对完整源文。
- 定向命令 `.\.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_kakuyomu_page_archive_flows_through_versioned_mock_translation`：1 项通过。完整 `.venv\Scripts\python.exe tests\run_tests.py`：6 个 mock E2E 测试方法通过，285.752 秒，退出码 0。
- 同一工作树相关回归命令见上方：298 项运行、294 项通过、4 项因 Windows 符号链接/FIFO 能力限制跳过、0 项失败。该验证仅证明 synthetic 页面和本地 mock 链路；真实首话 URL 导入是独立的人工执行证据，真实 Provider 翻译、章节映射、格式人工验收和平台批量访问许可均未由本测试证明。

## 2026-11-15 来源到版本化翻译端到端验证

- 新增 `tests.test_e2e.E2ETestSuite.test_local_source_archive_flows_through_versioned_mock_translation`：合成 UTF-8 TXT 经显式 catalog 导入到 source manifest，按 raw 版本物化 normalized Markdown，再用显式 `CHAPTER_MAP` 和 `source_version_id` 执行实际 `TranslationPipeline.run_all()`；OpenAI-compatible 四阶段请求连接 `tests/mock_server.py`，embedding 使用确定性 mock。
- 验收检查包括：导入报告不回显源文且输入字节不变；翻译输出写入指定目标并通过末段格式检查；TM 记录原译对且 `source_provenance.source_version_id` 与 manifest normalized 版本一致。
- 定向命令：`.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_local_source_archive_flows_through_versioned_mock_translation`，1 项通过。完成后运行当前 checkout 全量相关单测 286 项（282 通过、4 项 Windows 能力跳过）和 `.venv\Scripts\python.exe tests\run_tests.py` 的 5 个 mock E2E 测试方法（231.163 秒），均无失败。
- 该测试证明操作者显式提供/映射的本地来源可以穿过现有版本系统进入翻译流水线；它不实现 ZIP 解压、自动生成 `CHAPTER_MAP`、平台目录完整性、真实 Kakuyomu 访问、真实 Provider、真实翻译质量或部署验收。

## 环境事实

- 实现语言：Python。
- `requirements.txt` 声明 `openai`、`google-genai`、`aiohttp`、`numpy`；版本未锁定。
- 仓库没有 `pyproject.toml`、锁文件或 Python 最低版本声明。
- 本机环境快照：Windows PowerShell、Python 3.14.7（2026-11-14 复核）；本地 `.venv` 中依赖版本于 2026-11-13 记录为 `openai 3.50.0`、`google-genai 3.3.0`、`aiohttp 3.14.5`、`numpy 2.5.4`。2026-11-14 `pip check` 未发现损坏依赖。这只是本机快照，不构成项目支持版本声明或干净环境安装验收。
- 仓库未发现 GitHub Actions/其他 CI、容器、进程管理器或云平台部署配置。
- 仓库没有配置独立的 linter、类型检查器或构建后端；`unittest` 是当前自动化测试入口。
- `.env.example` 提供 API 配置名；真实 API 服务、凭据和模型兼容性需另行验证。
- 2026-11-14 在一次性 Python 3.14.7 venv 中按 `requirements.txt` 做了干净安装并通过 `pip check`；解析版本为 `aiohttp 3.14.5`、`google-genai 3.3.0`、`numpy 2.5.4`、`openai 3.51.0`。本地标准 `venv` 的 `ensurepip` 未成功；使用既有 pip 的 `--python <venv>` 目标模式完成安装。此结果验证当日单一 Windows/Python 环境，不定义受支持版本范围，也不替代锁文件。

## 配置与数据

显式 JSON 配置可通过 `CHAPTER_MAP` 为每章指定原文相对路径、译文相对路径及唯一 TM 键。映射使用 `/` 分隔，只接受根目录内 Markdown 文件；源文件与输出父目录必须存在。流水线、对齐、知识抽取和 TM 溯源核验共用此清单；没有清单时保留平铺扫描，不创建目录或推测卷/章节关系。

- 推荐项目数据布局：`projects/<项目名>/生肉/`、`熟肉/`、`Knowledge/`。
- 项目名模式与显式 `--config` JSON 模式均由 `Config.load_config` 处理。项目名模式要求成对的 `SourceArchive/` 与 `RAWs_AI/`，从归档 manifest 核验来源版本，从 `RAWs_AI/catalog.json` 生成完整映射；`raw_file`/`source_version_id` 保留 archive provenance，实际 AI 正文由 `source_input_file`/`source_sha256` 指向 `RAWs_AI`。目录缺失或清单/索引核验失败即停止，绝不扫描人读版 `生肉/`。项目根可选 `workflow_paths.json`（schema v1）设置已存在的 `output_dir` 和可选 `human_edition_root`，路径可相对项目根或使用绝对路径，且不能覆盖原文根/章节映射或令译文根与来源目录重叠；没有该配置时，默认 `熟肉/` 含子目录仍要求显式 JSON 配置。显式 `--config` 可指定自己的 `RAW_DIR`、`OUTPUT_DIR` 和 `CHAPTER_MAP`。
- `pipeline.py` 会加载仓库根目录 `.env`，并读取相应环境变量；`.env*` 默认被忽略。
- `projects/*` 默认忽略，`projects/example/` 例外。运行前确认目标项目路径，避免写入错误书籍目录。
- 进程环境变量优先于根目录 `.env`；API key 按 Provider 专属变量读取。只有 loopback OpenAI-compatible endpoint 允许使用本地占位 key。
- 设置 `TEST_WORKSPACE_DIR` 时，`Config.load_config` 不读取仓库 `.env`，避免测试继承本地真实凭据。
- `API_TIMEOUT` 以秒配置请求超时，默认 10 秒；必须是有限正数，应用于 OpenAI-compatible 聊天及 Gemini 生成、RAG embedding 和章节对齐 embedding 请求。慢速端点可在本地 `.env` 中调高；Gemini SDK 的毫秒参数由代码换算。
- `PROVIDER_DATA_POLICY` 为 JSON 对象，键为 Provider ID，值为允许接收的数据类别数组；默认 `{}`，拒绝所有远端书籍内容请求。有效类别为 `source_text`（原文）、`translation_text`（译文）、`book_knowledge`（术语/概要/指导/TM/标注上下文）、`evaluation_samples`（评测样本）。每次请求要求的全部类别都必须获准；未声明类别、无授权或无效策略均拒绝。进程环境变量优先于根 `.env` 和 JSON 项目配置。
- OpenAI-compatible Provider base URL 必须是带主机名的 HTTP(S) URL，端口语法有效，且不得包含用户名、密码、查询或片段；公网 HTTP 默认拒绝，配置向导只对当前进程内明确授权的 endpoint 放行。HTTP 不加密传输，API Key 与请求/响应内容可能被网络中的其他方读取或修改。流水线在读取章节前预检，客户端创建时再次验证。知识抽取在读取章节正文前复用同一 URL、Provider 数据类别授权和 API key 检查，客户端创建时再次验证。SDK 自动重定向已关闭；端点返回重定向时请求失败，配置时应提供规范 URL。
- 仅 loopback OpenAI-compatible endpoint 与 RAG 直接调用的本地 HTTP mock 不需要外发授权；不能据此推断本地服务不会自行转发数据。Gemini SDK 调用始终执行授权检查，`MOCK_SERVER_PORT` 本身不能放行；E2E runner 只为合成 fixture 显式注入测试用 Gemini grant。`run_all` 在读取章节前按实际阶段类别预检 Provider 授权，随后仍在客户端入口重复检查。
- 无 Gemini `source_text` 授权时，RAG embedding 不会发送原文；TM 查询/更新沿用现有降级行为。`scripts/align_chapters.py` 和 `scripts/auto_extract_knowledge.py` 在缺少授权时停止；前者不保存本轮 TM 更改，后者在读取章节正文及创建草稿前停止。
- `ENABLE_GEMINI_FALLBACK` 默认关闭；显式开启后，仅连接/超时错误、HTTP 408/429 和 5xx 会将同一请求发送到 Gemini。鉴权/请求错误、响应 schema 错误及内容拦截不触发回退。
- Gemini embeddings 使用 `GEMINI_API_KEY`；配置了 `MOCK_SERVER_PORT` 时改走本地 mock。
- `StartUP.txt` 为被忽略的本地文件，不是受支持的配置入口。疑似凭据问题见[安全记录](../../security-notes.md)。

## 命令

多卷项目的 JSON 清单形状示例：

```json
{
  "WORKSPACE_DIR": "D:/books/example",
  "RAW_DIR": "D:/books/example/生肉",
  "OUTPUT_DIR": "D:/books/example/Workflow/LegacyDrafts",
  "TRANSLATION_OUTPUT_MODE": "compatibility_draft",
  "INFO_PATH": "D:/books/example/Knowledge/作品基本信息.json",
  "GLOSSARY_PATH": "D:/books/example/Knowledge/Glossary.json",
  "GUIDELINES_PATH": "D:/books/example/Knowledge/guidelines.txt",
  "STORY_SUMMARY_PATH": "D:/books/example/Knowledge/STORY_SUMMARY.md",
  "TM_PATH": "D:/books/example/Knowledge/translation_memory.json",
  "CHAPTER_MAP": [
    {
      "raw_file": "Volume 1/第1話.md",
      "translation_file": "Ntera/第1話.md",
      "tm_key": "Volume1/第1話.md"
    }
  ]
}
```

实际条目和顺序须经维护者核验；不能仅凭章节号自动对应不同卷的文件。

若要把来源清单中的特定规范化版本绑定到翻译章节，配置 `SOURCE_MANIFEST_PATH`（相对 `RAW_DIR`），并在对应 `CHAPTER_MAP` 条目加 `source_version_id`：

```json
{
  "SOURCE_MANIFEST_PATH": "source_manifest.json",
  "CHAPTER_MAP": [
    {
      "raw_file": "normalized/<episode-key>/<version>.md",
      "translation_file": "Ntera/第1話.md",
      "tm_key": "Volume1/第1話.md",
      "source_version_id": "<exact version_id from source_manifest.json>"
    }
  ]
}
```

`RAW_DIR` 必须指向该 manifest 的数据根目录。选定版本须是 `normalized_source` artifact，且其 manifest 路径和文件 SHA-256 必须与映射一致；`chapter_position` 可选，用于源文件名/TM key 不含可解析章节号时选择剧情摘要窗口和章节指导。未配置新增字段时，旧三字段 `CHAPTER_MAP` 保持兼容。

```powershell
# 翻译项目目录
python pipeline.py --project <项目名>

# 使用显式多卷映射
python pipeline.py --config <项目配置.json>

# 对齐章节并生成/更新 TM
python scripts/align_chapters.py --project <项目名>

# 对齐显式映射章节
python scripts/align_chapters.py --config <项目配置.json>

# 只读核对 TM 来源索引
python scripts/validate_tm_provenance.py --project <项目名>

# 只读核对知识草稿来源新鲜度
python scripts/validate_knowledge_provenance.py --root <原文数据根目录> --manifest source_manifest.json --provenance <Knowledge目录/KNOWLEDGE_PROVENANCE_draft.json>

# 创建绑定当前候选哈希的未完成审核回执模板
python scripts/apply_knowledge_review.py --knowledge-root <Knowledge目录> --create-template review_receipt.json

# 将经人工/外部流程审核的完整回执发布为 approved-only 术语表
python scripts/apply_knowledge_review.py --knowledge-root <Knowledge目录> --source-root <原文数据根目录> --manifest source_manifest.json --review <回执文件名> --output Glossary_reviewed.json

# 核对显式映射章节的 TM 来源索引
python scripts/validate_tm_provenance.py --config <项目配置.json>

# 从已归档的指定原始版本生成 UTF-8 `.md` 派生 artifact
python scripts/materialize_source_markdown.py --root <数据根目录> --work-id <作品ID> --episode-id <章节ID>

# 按 manifest 来源顺序合并显式章节集合；不证明集合等于完整作品
python scripts/merge_source_markdown.py --root <数据根目录> --work-id <作品ID> --episode-id <章节ID> --episode-id <下一章节ID> --max-bytes <必填字节上限>

# 从完整检查点导出其记录的全部章节；不证明平台目录枚举穷尽
python scripts/merge_source_markdown.py --root <数据根目录> --work-id <作品ID> --complete-checkpoint [source_checkpoint.json] --max-bytes <必填字节上限>

# 运行由 mock server 驱动的 E2E 测试
python tests/run_tests.py

# 只运行某个 E2E 测试组
python tests/run_tests.py tests.test_e2e.E2ETestSuite.test_tier1_feature_coverage

# 独立单元测试
python -m unittest tests.test_security_path_traversal tests.test_pipeline_contracts
python -m unittest tests.test_align_chapters_unit
python -m unittest tests.test_rag_engine_unit
python -m unittest tests.test_knowledge_extraction_unit
python -m unittest tests.test_tm_provenance_unit
python -m unittest tests.test_source_manifest
python -m unittest tests.test_source_pipeline_linkage
python -m unittest tests.test_knowledge_provenance_audit
python -m unittest tests.test_knowledge_review
```

`validate_tm_provenance.py` 不写入 TM。退出码 `0` 表示有来源索引的条目与当前文件匹配且无未索引章节；`1` 表示索引结构、哈希或段落内容不一致；`2` 表示存在旧 TM 无索引、部分/未匹配来源或无法读取的源文件。退出码 `2` 不代表审计通过。

`validate_knowledge_provenance.py` 是显式输入的只读 CLI；`--manifest` 相对 `--root`，provenance 路径由调用者明确提供。退出码 `0` 表示所有来源条目均匹配当前来源版本，`1` 表示 stale/mismatch/invalid 或输入错误，`2` 表示存在缺少版本 ID 的 `unverified` 条目。它只审计 `KNOWLEDGE_PROVENANCE_draft.json`，不批准或修改知识草稿。

`apply_knowledge_review.py` 仅处理 `Glossary_draft.json` 与 `KNOWLEDGE_PROVENANCE_draft.json`。`--create-template <文件名>` 会校验候选结构并排他新建未完成回执：按当前输入的原始字节绑定两项 SHA-256，为所有术语生成 `pending` 决定和空理由。它不读取章节正文或来源 manifest，也不作审核决定；模板不能直接发布，候选文件发生任何字节变化后旧模板会因摘要不匹配被拒绝。

填写 reviewer、UTC 审核时间、每项最终决定和非空理由后，以 `--review <文件名>` 运行来源/证据核验，并在 `--output` 排他新建 reviewed bundle。回执 schema v1 的字段如下；生成的模板尚未填完这些字段：

```json
{
  "schema_version": 1,
  "candidate_glossary_sha256": "<64 位小写 SHA-256>",
  "candidate_provenance_sha256": "<64 位小写 SHA-256>",
  "reviewer": {
    "provider_id": "<Provider ID>",
    "model_id": "<模型标识>",
    "review_id": "<审核记录标识>"
  },
  "reviewed_at_utc": "2026-11-15T00:00:00Z",
  "decisions": [
    {
      "src": "<候选原词>",
      "decision": "approved",
      "rationale": "<非空理由>"
    }
  ]
}
```

每个候选词条必须恰有一个 `approved`、`rejected` 或 `escalated` 决定；只有明确批准且来源位置可验证的术语进入 bundle。脚本不调用审核 Provider；`reviewer` 字段不签名、不认证，不能证明所填人员/模型实际作出审核。运行时 RAG 使用 reviewed bundle 需显式配置 `GLOSSARY_PATH`、`RAW_DIR` 和 `SOURCE_MANIFEST_PATH`，并会重新核验来源版本新鲜度。

安装命令：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

依赖版本当前未锁定。真实 Provider 和部署验收不属于依赖安装或 mock 测试的证明范围。

## 测试解释

- `tests/run_tests.py` 分配本地端口、启动 `tests/mock_server.py`，然后运行 `tests/test_e2e.py`。可向 runner 传入 unittest 测试路径以筛选测试；直接运行 E2E 模块不会自动启动 mock server。
- `tests/run_pipeline.py` 使用 `tests/mock_genai.py` 将生产 `TranslationPipeline` 接到本地 mock Provider；E2E 不含缺少生产模块时的模拟流水线分支。
- E2E 对齐用例直接运行 `scripts/align_chapters.py`；不存在另一个模拟对齐 runner。
- 单元测试使用 `unittest`；RAG 测试会创建临时文件，并可能需要可写的系统临时目录。
- Mock 服务只验证本地请求/响应逻辑，不验证真实模型质量、安全策略实际效果、配额、网络部署或服务端 schema 支持。
- 应从仓库 runner 启动 E2E，以确保 mock server 生命周期和动态端口配置一致；直接运行 `tests/test_e2e.py` 不会自动启动服务。不能把 runner 的 mock 成功报告成生产流程或 Provider 验收。
- 测试临时目录必须可写。历史 Windows 执行曾遇到沙盒临时目录写入受限；需要时将 `TEMP`/`TMP` 指向经授权的可写临时目录，并记录环境限制，不要因此改写测试结论。
- 符号链接用例可能因 Windows 未授予创建链接权限而跳过。跳过不等于通过；报告时分别记录运行、通过、失败和跳过数量，并注明未覆盖的行为。
- 当前测试数量、覆盖率和通过状态应以实际命令输出为准。`TEST_READY.md` 中历史“71”计数不可当作最新用例数或通过结果。
- 运行诊断避免输出生成的校对意见和异常消息正文：RAG embedding 失败日志以及知识抽取/章节对齐 CLI 错误只报告异常类型。该约束降低运行记录意外包含章节内容的风险，不控制第三方 SDK 或调用外围工具自身的日志。

## 最近一次验证记录

2026-11-15 初始静态复核基线为本地 `main` 的 `d7e2afd`；后续续接在同一工作区完成实现与验证。以下每项记录单独绑定其代码/工作树基线；未注明的历史结果不能视为本次回归，也不能合并不同命令的计数或权限条件。

### 2026-11-15 完整回归与源文快照校验

- 在 `d7e2afd` 加本轮工作树改动上，`pipeline.py::run_chapter` 于事务恢复、空章节发布和翻译/TM 提交前复读原文；若源文已变化则拒绝继续。配置 `source_version_id` 时还会重新读取 manifest，验证对应文件 SHA-256、`normalized_source` 类型与章节相对路径。该检查不提供并发锁，无法消除最后一次校验之后的外部写入竞态。
- 新增合成回归：润色阶段修改原文后，章节输出和 TM 均不提交；版本映射测试现提供真实哈希匹配的临时 manifest。定向 3 项通过。
- 17 个非 E2E 测试模块合计 280 项，10.996 秒，失败 0、跳过 4。详细复核 `tests.test_security_path_traversal` 与 `tests.test_source_ingestion` 时共 41 项、跳过 4：3 个符号链接用例因 Windows `WinError 1314` 缺少创建权限跳过，1 个 FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过。这些行为没有在本执行上下文中覆盖。
- 用户另行提供的 `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -q` 输出为 9 项、3 项跳过、整体 `OK`；未附 commit SHA 或逐项 skip reason，不与该历史检查点的 11 项/4 项测试快照合并计数。该记录只反映当时检查点；后续 2026-11-16 工作集的权限受限与管理员复跑结果见本文首节。
- `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 4 项通过，220.165 秒，runner 退出码 0。负向 fixture 会在控制台打印预期的拦截/契约失败堆栈；这些不是测试失败。E2E 不访问真实 Provider/Notion/站点，也不读取书籍正文。
- `.venv\Scripts\python.exe -m compileall -q pipeline.py rag_engine.py scripts tests source_ingestion.py source_manifest.py chapter_transaction.py story_summary_review.py tm_review.py epub_builder.py utils.py`、`.venv\Scripts\python.exe -m pip check`（`No broken requirements found.`）与 `git diff --check` 均通过。
- 只读目录复核：用户指定原文/译文根目录、仓库忽略项目下的 `生肉/`、`熟肉/` 均为空；7 个 EPUB 工具/配置文件位于旁边的 `projects/祝福のネトラレラ/EPUB/`。未读取章节正文。真实 Provider、Notion、站点自动化、部署及实际翻译质量仍未验证。

### 2026-11-15 I2 空输入与字节上限

- 在本地 `main` HEAD `d7e2afd` 的工作树上，修复空 catalog 被报告为 `complete` 的边界：CLI 在创建 adapter/输出前拒绝空 catalog；核心拒绝未发现章节的终端空页和零章节 complete checkpoint，同时允许空中间页继续分页。显式本地导入限制单文件 16 MiB、episode 源文件合计 1 GiB，并新增默认 16 MiB 的 JSON catalog 文件上限；三项均可由 CLI 调整。episode 上限在构造 adapter 时流式检查并绑定来源指纹，归档读取时再次限制单文件字节数。catalog 文件先以“上限 + 1”字节有界读取，超限不进入 JSON 解析或归档输出。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_security_path_traversal -q`：66 项运行、62 项通过、4 项跳过、0 项失败。3 项符号链接用例因普通 Windows 用户缺少创建权限（`WinError 1314`）跳过；1 项 FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过。`.venv\Scripts\python.exe -m unittest tests.test_source_ingestion tests.test_local_source_ingestion_cli -v`：37 项通过。回归覆盖 catalog JSON、单章/整批超限、扫描后源文件扩容、超限不产生 manifest/checkpoint、空输入和中间空页。
- `.\.venv\Scripts\python.exe -m py_compile source_ingestion.py scripts\ingest_local_sources.py tests\test_source_ingestion.py tests\test_local_source_ingestion_cli.py`、`.\.venv\Scripts\python.exe scripts\ingest_local_sources.py --help` 和 `git diff --check`：通过；CLI 帮助列出 `--max-episode-bytes`、`--max-catalog-bytes`、`--max-catalog-file-bytes`。
- 只读文件名/目录库存检查：用户指定原文与译文根目录均存在但文件数为 0；仓库忽略项目的 `生肉/`、`熟肉/` 均为空，7 个 EPUB 工具/配置文件位于同级 `EPUB/` 目录。相邻书籍工作区有知识库、Agent 和 EPUB 工具文件，未发现章节文件；未读取正文。11 月 14 日观察到的 48/19/19 章文件计数仅作为历史快照，不用于当前输入判断。
- 未重跑完整 mock E2E；来源导入仍未接入生产翻译路径。以上上限只限制单次本地导入 catalog，不是整个归档目录的累计容量，也不为未来网络 adapter 提供流式响应大小控制。未访问作品页面、Provider、Notion 或真实章节内容。

### 2026-11-15 I2 清单内容累计上限

- `source_manifest.py::verified_manifest_content_bytes` 校验清单中所有文件型 artifact 的 SHA-256，并累计其内容字节数；同一 artifact 的历史版本均计入，无文件路径的元数据节点不计。
- `collect_source(..., max_archive_bytes=...)` 与 `scripts/ingest_local_sources.py --max-archive-bytes` 增加显式可选上限，没有默认值。每话写入前会一次性预检 episode metadata 与 raw source 两个新增版本；超限时两者均不追加，checkpoint 保留待处理章节并暂停为 `archive_limit`。同一 checkpoint 绑定上限；改变额度须使用新 checkpoint 路径，重新扫描时沿用清单的版本幂等性。
- 该上限是新增写入门禁，不会清理或拒绝只复用既有版本的幂等重跑；已有清单总量即使高于配置值，后续新增版本仍会因投影总量超限而暂停。
- 上限按清单登记的逻辑内容字节计，不是物理磁盘配额：不含清单/checkpoint JSON、文件系统分配开销或未登记孤儿/临时文件；后续不经该导入器写入的 artifact 不受此参数持续约束。计数在一次采集启动时校验，此后在进程内递增；并发写同一清单不受支持。未来 HTTP adapter 仍需单独的流式响应字节限制。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli -q`：60 项通过。覆盖历史版本累计、内容不变时恰好达到上限仍可幂等完成、超限前不写新章节版本、暂停/同额度重试/更换 checkpoint 额度绑定及 CLI 返回状态。
- 加入本地来源、版本链接、知识/TM 来源、翻译契约、对齐、知识抽取及路径安全的 12 模块回归后，212 项运行、208 项通过、4 项跳过、0 项失败。3 个符号链接测试因 Windows `WinError 1314` 无创建权限跳过，1 个 FIFO 测试因 Windows 不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe -m py_compile source_manifest.py source_ingestion.py scripts\ingest_local_sources.py tests\test_source_manifest.py tests\test_source_ingestion.py tests\test_local_source_ingestion_cli.py`、`.venv\Scripts\python.exe scripts\ingest_local_sources.py --help`：通过；帮助列出可选 `--max-archive-bytes`。`git diff --check` 通过；README 与 `docs/` 共 13 个活动 Markdown 的 75 个本地文件链接目标存在。
- 未重跑完整 mock E2E；此前 4 项 E2E 早于该子项，不覆盖本次上限代码。上述验证使用临时合成数据，不涉及真实来源、Provider、Notion 或书籍正文。

### 2026-11-15 I3 UTF-8 Markdown 物化基线

- 新增 `source_ingestion.py::materialize_episode_markdown` 与 `scripts/materialize_source_markdown.py`。命令要求显式 `--work-id`/`--episode-id`，只从 manifest 中选择与最新 episode metadata 关联的最新 raw artifact；检查原始内容的 SHA-256、严格 UTF-8 解码和默认 16 MiB 字节上限，生成不可变 `.md` artifact 并记录 raw parent。相同来源重跑幂等；非 UTF-8、哈希不匹配、超限、未登记的占用输出路径均拒绝，不回显正文。
- 该基线把合法 UTF-8 字节原样写入 `.md`，包括 BOM、换行和空白；不处理标题、前后记、作者话、插图标记、站点格式，也没有段落差异映射、全书合并、`CHAPTER_MAP` 生成或翻译流水线接入。故只关闭 I3 的物化前置子项，不宣称已完成规范化。
- `.venv\Scripts\python.exe -m unittest tests.test_source_markdown_materialization -v`：4 项通过。覆盖字节保真/哈希/父版本/幂等、非 UTF-8 拒绝、字节上限及 CLI 不回显正文。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_security_path_traversal -q`：70 项运行、66 项通过、4 项跳过、0 项失败。3 项符号链接用例因 Windows `WinError 1314` 跳过；FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe -m py_compile source_ingestion.py scripts\ingest_local_sources.py scripts\materialize_source_markdown.py tests\test_source_ingestion.py tests\test_local_source_ingestion_cli.py tests\test_source_markdown_materialization.py`、`.\.venv\Scripts\python.exe scripts\materialize_source_markdown.py --help` 与 `git diff --check`：通过。README 与 `docs/` 下 12 份活动 Markdown（共 13 份）本地链接目标检查无缺失；未验证标题锚点。
- 截至这条 I3 记录形成时，尚未重跑完整 mock E2E；当时来源导入与物化未接入生产翻译路径。后续 I4 续接及 E2E 状态见下列记录。该阶段未读取真实章节内容或调用 live 来源、Provider、Notion。试点原文/译文目录仍为空；I3 格式转换/差异映射和 I4 来源变化后的持久过期治理仍待实现。

### 2026-11-15 I3 显式章节集合导出

- 新增 `source_ingestion.py::materialize_episode_collection_markdown` 和 `scripts/merge_source_markdown.py`。CLI 要求显式重复提供有序 `--episode-id` 和必填 `--max-bytes`；校验 ID 不重复、manifest 元数据位置严格递增、所选 normalized artifact 仍关联各自最新 raw 版本、文件哈希和 UTF-8。内容按输入顺序以 `\n\n` 分隔，输出作为不可变 `export` artifact，父版本逐项记录 normalized 版本；来源更新后生成新的 export 版本，完全相同输入重跑幂等。
- 此导出是显式章节集合，不推断 catalog/站点枚举完整，不得称为完整全书；不做站点格式转换、标题注入、差异映射、章节映射生成或翻译流水线接入。输出大小包括分隔符，未设默认额度，CLI 调用者必须明确给定；失败在写入 output/manifest 前拒绝。
- `.venv\Scripts\python.exe -m unittest tests.test_source_markdown_materialization -v`：11 项通过。覆盖顺序与父版本、幂等、来源更新后的新 export、raw 父文件损坏及过期/重复/乱序输入拒绝、字节上限、失败前置无写入以及 CLI 正文不回显。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit tests.test_rag_engine_unit -q`：219 项运行、215 项通过、4 项因 Windows 符号链接/FIFO 能力限制跳过、0 项失败。3 个符号链接测试因 `WinError 1314` 跳过，1 个 FIFO 测试因 Windows 不支持 `os.mkfifo` 跳过。
- 本次涉及生产/测试 Python 文件 `py_compile`、合并 CLI `--help`、`git diff --check` 通过；README 与 `docs/` 下 13 份活动 Markdown 的 75 个本地文件链接目标和 9 个本地标题锚点均解析。锚点检查使用简化 slug 规则，不是完整 CommonMark/GitHub 渲染器。完整 mock E2E 未重跑：新工具不接入生产流水线；试点原文/译文目录仍为空，未用真实章节验收。

### 2026-11-15 I3 完整检查点目录导出

- checkpoint schema 升为 v5，逐话保存采集完成时绑定的 raw artifact version ID；`complete` 现在要求 discovered/completed episode 集合相同。已完成的 v3/v4 检查点缺少该版本绑定，拒绝自动迁移；未完成且无已完成章节的旧检查点仍按来源指纹和 manifest 身份规则迁移。
- `source_ingestion.py::materialize_complete_checkpoint_catalog_markdown` 与 `scripts/merge_source_markdown.py --complete-checkpoint [PATH]` 可从完整 checkpoint 按 catalog 顺序导出全部 normalized 章节。不传 `PATH` 时默认读取 `source_checkpoint.json`。导出在同一 manifest 快照中核对当前 checkpoint JSON 记录的章节、每个 raw version 当前性，并复用现有 UTF-8、哈希和输出上限门禁。CLI 报告 `coverage_scope=complete_checkpoint_catalog` 和来源指纹。
- checkpoint 是未签名、可编辑的本地 JSON；此模式只验证其当前记录的 catalog 条目及版本绑定，不证明记录未经改写或平台/来源目录枚举穷尽；不做站点格式规范化、段落差异映射或生产翻译流水线接入。没有读取真实章节或访问来源页面。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit tests.test_rag_engine_unit -q`：224 项运行、220 项通过、4 项跳过、0 项失败。跳过 3 个因 Windows `WinError 1314` 无法创建的符号链接 fixture，以及 1 个 Windows 不支持的 FIFO fixture。完整 mock E2E 未重跑，因为改动仅触及隔离的来源 checkpoint/导出路径。
- `.venv\Scripts\python.exe -m py_compile source_ingestion.py scripts\merge_source_markdown.py tests\test_source_ingestion.py tests\test_source_markdown_materialization.py`、`.venv\Scripts\python.exe scripts\merge_source_markdown.py --help` 和 `git diff --check`：通过。

### 2026-11-15 I4 来源版本绑定子项（首次验证）

- 扩展 `CHAPTER_MAP`：可选 `source_version_id` 需要 `SOURCE_MANIFEST_PATH`（相对 `RAW_DIR`），并验证目标版本存在、属于 `normalized_source`、路径与 `raw_file` 一致且文件 SHA-256 有效；不带该字段的既有三字段映射保持兼容。
- `CHAPTER_MAP.chapter_position` 可选，必须是大于零的整数；有目录序号但原文路径为内容寻址名称时，流水线用它选择剧情摘要窗口和章节指导，不从哈希或平台 ID 推断章节号。
- `pipeline.py` 和 `scripts/align_chapters.py` 将版本 ID 写入 TM 来源记录；`scripts/auto_extract_knowledge.py` 将版本 ID 写入章节输入/来源清单；`scripts/validate_tm_provenance.py` 在配置 manifest 时复核版本、路径及哈希，未配置时将版本关联报告为 `unverified`。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit -q`：182 项运行，178 项通过、4 项跳过、0 项失败。3 项符号链接测试因 Windows `WinError 1314` 跳过，FIFO 测试因 Windows 不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe tests\run_tests.py`：4 项本地 mock E2E 通过，527.593 秒，退出码 0。runner 控制台中负向 fixture 的内容拦截、格式异常 traceback 是预期断言输入；不代表 E2E 失败或真实 Provider 调用。
- `.venv\Scripts\python.exe -m py_compile pipeline.py source_manifest.py source_ingestion.py utils.py scripts\align_chapters.py scripts\auto_extract_knowledge.py scripts\ingest_local_sources.py scripts\materialize_source_markdown.py scripts\validate_tm_provenance.py tests\test_align_chapters_unit.py tests\test_knowledge_extraction_unit.py tests\test_local_source_ingestion_cli.py tests\test_pipeline_contracts.py tests\test_source_ingestion.py tests\test_source_manifest.py tests\test_source_markdown_materialization.py tests\test_source_pipeline_linkage.py`：通过。
- `scripts\ingest_local_sources.py --help`、`scripts\materialize_source_markdown.py --help`：通过。README 与 `docs/` 共 13 份活动 Markdown 检查 73 个本地文件链接目标及 8 个本地标题锚点，均存在；`git diff --check`：通过。标题锚点检查使用本地 Markdown 标题 slug 规则，不是完整 CommonMark/GitHub 渲染器。
- 该组验证只证明合成数据的版本绑定和当时的只读核验契约；当时尚未自动比较最新 manifest 版本或持久化译文/知识的过期状态。也没有真实章节、真实 Provider、站点、Notion 或部署验收。指定作品授权按用户明确确认记录为已确认；该确认不替代平台访问规则及 Provider/Notion 各自的数据接收范围。

### 2026-11-15 I4 新来源版本只读审计增量（CRLF 修复前）

- `scripts/validate_tm_provenance.py` 现在按 manifest 追加顺序确定每个 `artifact_id` 最新的 `normalized_source`。TM 引用版本仍会先单独验证；若该 artifact 有更新且最新版本可验证，审计报告 `stale`；若最新版本文件无法通过哈希/路径核验，报告 `invalid`。审计只读，不修改 TM、译文或知识清单。
- `tests.test_source_pipeline_linkage` 新增端到端合成回归：建立初始来源和 TM 记录、导入并物化同一 artifact 的新来源版本、验证旧 TM 报告 `stale`，再篡改最新物化文件并验证报告 `invalid`。
- `.venv\Scripts\python.exe -m unittest tests.test_source_pipeline_linkage tests.test_tm_provenance_unit -v`：21 项通过。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit -q`：此增量在 CRLF 修复前运行 183 项，179 项通过、4 项跳过、0 项失败。3 项符号链接测试因 Windows `WinError 1314` 跳过；FIFO 测试因 Windows 不支持 `os.mkfifo` 跳过。
- 上一节记录的 `.venv\Scripts\python.exe tests\run_tests.py` 4 项本地 mock E2E（527.593 秒）是在本次只读 TM 审计增量之前运行；本次没有重跑该长时 E2E。此增量只改 TM 审计和其合成测试，但不声称本次 E2E 覆盖它。
- `.venv\Scripts\python.exe -m py_compile scripts\validate_tm_provenance.py tests\test_source_pipeline_linkage.py`、`.venv\Scripts\python.exe scripts\validate_tm_provenance.py --help`：通过。
- README 与 `docs/` 共 13 份活动 Markdown 检查 75 个本地链接目标和 8 个本地标题锚点，均存在；`git diff --check`：通过。锚点使用本地 Markdown 标题 slug 规则，不是完整 CommonMark/GitHub 渲染器。
- 无真实章节、Provider、站点、Notion 或部署验收。
- I4 仍未自动生成章节映射或持久化/传播翻译与知识过期状态；这项只读审计不等于下游全链版本治理。

### 2026-11-15 I4 原始字节与 TM 文本哈希对齐

- 修复 `scripts/validate_tm_provenance.py` 对 manifest artifact `content_sha256` 与 TM `raw_sha256` 的直接比较。前者覆盖物化文件的原始字节；后者与流水线一致，覆盖读取后 Unicode 文本重新编码的 UTF-8。文本模式会统一 CRLF/LF，因此两种摘要不可直接比较。审计现在分别由 manifest 校验原始字节哈希，并用 TM 文本哈希核对读取的文本及来源路径/版本 ID。
- `tests.test_source_pipeline_linkage.SourcePipelineLinkageTests.test_tm_audit_verifies_byte_preserving_crlf_source_version` 构造 CRLF 原文、字节保真的 normalized artifact 和匹配 TM provenance，确认审计结果为 `verified`；fixture 同时确认物化文件仍保留 CRLF 原始字节。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit -q`：184 项运行、180 项通过、4 项跳过、0 项失败。3 项符号链接测试因 Windows `WinError 1314` 跳过；FIFO 测试因 Windows 不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe -m py_compile scripts\validate_tm_provenance.py tests\test_source_pipeline_linkage.py` 与 `git diff --check`：通过。E2E 未在本次只读审计修复后重跑；没有真实章节、Provider、站点、Notion 或部署验收。

### 2026-11-15 I4 知识草稿新鲜度审计

- 新增 `scripts/validate_knowledge_provenance.py`，通过显式 `--root`、相对 `--manifest` 和 `--provenance` 路径只读审计完整的知识候选 provenance v1。它流式计算文本哈希、核对来源版本 ID、manifest artifact 类型/路径/字节哈希，并比较同一 `artifact_id` 的最新追加版本；状态为 `verified`、`stale`、`mismatch`、`invalid` 或 `unverified`，不输出正文、不将完整源文本载入内存，也不修改草稿或 manifest。
- `source_manifest.latest_artifacts_by_kind` 提取由 manifest 追加顺序定义的最新 artifact 选择逻辑，供 TM 与知识草稿审计共用。
- `tests.test_knowledge_provenance_audit` 的 5 个合成用例覆盖当前 CRLF 来源、来源更新、最新文件篡改、旧 provenance 缺失版本 ID 和 CLI 输出不含正文。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit -q`：189 项运行、185 项通过、4 项跳过、0 项失败。3 项符号链接测试因 Windows `WinError 1314` 跳过；FIFO 测试因 Windows 不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe -m unittest tests.test_knowledge_provenance_audit tests.test_source_pipeline_linkage tests.test_tm_provenance_unit -v`：27 项通过。`py_compile` 涵盖本次修改的 source manifest、TM/知识审计器及两组审计测试：通过；知识审计 CLI `--help`：通过。
- mock E2E 4 项通过的记录早于来源版本审计；本次没有重跑 E2E，因为增量限于只读审计入口及其共享 latest-selector helper。本地测试不验证真实章节、知识质量、站点、Provider、Notion 或部署。

### 2026-11-15 D-11 TM 持久化失败后的进程内状态

- `RAGEngine.update_translation_memory` 现在基于原 TM 构造候选 JSON，并通过既有原子替换写盘；只有写盘成功后才替换 `self.tm_data` 并清除该章节 embedding 缓存。序列化或落盘失败时，磁盘和进程内 TM 状态均保持旧值，同一 `RAGEngine` 实例可以重试，不会叠加尚未持久化的失败更新。
- `tests.test_rag_engine_unit` 增加失败后状态保持、缓存保持和同实例重试成功覆盖。单模块 19 项通过；`.venv\Scripts\python.exe -m py_compile rag_engine.py tests\test_rag_engine_unit.py` 通过。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit tests.test_rag_engine_unit -q`：208 项运行、204 项通过、4 项跳过、0 项失败。3 项符号链接测试因 Windows `WinError 1314` 跳过；FIFO 测试因 Windows 不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe tests\run_tests.py`：4 项本地 mock E2E 方法通过，231.440 秒，退出码 0。负向 fixture 的内容拦截和格式异常输出是预期测试内容；未调用真实 Provider。
- 截至该检查点，生产流水线仍先创建译文再写 TM；若 TM 写入失败，译文保留，命令报错，重跑会跳过已有译文。跨文件日志和自动对账尚未实现；该检查点状态已由下方逐章恢复日志记录更新。

### 2026-11-15 I2-I4 本地 catalog 闭环合成验证

- `tests.test_source_markdown_materialization.SourceMarkdownMaterializationTests.test_local_catalog_flows_through_export_and_versioned_chapter_map` 新增合成联测：通过本地 catalog 导入两个虚构章节，按原字节物化 normalized artifact，调用完整 checkpoint 导出 CLI，再将两个 `source_version_id` 输入生产 `pipeline.get_chapter_specs` 并核对版本映射和 manifest artifact。测试只用临时目录与虚构文本，不读取试点作品。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit tests.test_rag_engine_unit -q`：225 项运行、221 项通过、4 项因 Windows 符号链接/FIFO 能力限制跳过、0 项失败。3 项符号链接 fixture 因 `WinError 1314` 跳过，1 项 FIFO fixture 因 Windows 不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe -m unittest tests.test_source_markdown_materialization.SourceMarkdownMaterializationTests.test_local_catalog_flows_through_export_and_versioned_chapter_map -v`：1 项通过；测试文件 `py_compile`、`scripts/ingest_local_sources.py --help`、`scripts/merge_source_markdown.py --help` 和 `git diff --check`：通过。
- 完整 mock E2E 未重跑；此测试验证 I2 本地导入、I3 checkpoint 导出与 I4 版本映射的合成数据衔接，不验证平台采集完整性、真实章节格式、Provider/Notion、翻译质量或部署。

### 2026-11-15 阶段 2 知识草稿输入保护

- 新增 `utils.reject_knowledge_draft_path`，按候选生成器的固定 basename 拒绝 `Glossary_draft.json` 与 `STORY_SUMMARY_draft.md` 作为翻译输入。`TranslationPipeline` 在读取项目信息/RAG 知识前检查两项路径；独立 `RAGEngine` 初始化也拒绝 glossary 草稿。现有正式文件名和旧项目格式保持兼容。此项只防止直接误配约定文件名，改名可绕过，不是批准状态模型。
- 新增 `tests.test_rag_engine_unit` 与 `tests.test_pipeline_contracts` 拒绝用例：RAG 不读取 glossary 草稿；summary 草稿配置在任何知识文件读取或 RAG 创建前失败。`.venv\Scripts\python.exe -m unittest tests.test_rag_engine_unit tests.test_pipeline_contracts tests.test_knowledge_extraction_unit -q`：92 项通过。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit tests.test_rag_engine_unit -q`：227 项运行、223 项通过、4 项跳过、0 项失败；3 项 Windows 符号链接 fixture 因 `WinError 1314` 跳过，1 项 FIFO fixture 因 Windows 不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe tests\run_tests.py`：4 项本地 mock E2E 通过，231.377 秒，退出码 0。runner 中内容拦截、schema 和段落异常日志来自预期负向 fixture；未调用真实 Provider。
- `.venv\Scripts\python.exe -m py_compile utils.py rag_engine.py pipeline.py tests\test_rag_engine_unit.py tests\test_pipeline_contracts.py` 与 `git diff --check`：通过。未读取真实作品正文或调用 Notion；批准 schema、风险分层和重命名候选防护仍未实现。

### 2026-11-15 阶段 2 审核回执与术语发布

- 新增 `scripts/apply_knowledge_review.py`：有界读取候选 glossary、provenance 和显式回执；绑定候选原始字节 SHA-256，要求 provenance 所有来源为 `verified`，重新校验 manifest `normalized_source` 版本、文件/文本/样本哈希、段落计数及候选术语实际位置。每个术语必须有唯一决定与理由；仅有证据的 `approved` 项进入新的 bundle，输出排他创建、不覆盖既有文件。输入 JSON 和单个来源章节上限均为 16 MiB。
- Reviewed bundle 含批准术语、所有决定/理由、来源版本/段落位置及候选/回执/术语哈希。`RAGEngine` 校验 bundle schema、批准集合和术语摘要；需要 `source_root` 与 manifest 配置，并在首次解析时复查来源新鲜度。只有显式将 `GLOSSARY_PATH` 指向 bundle 才会使用；旧 `Glossary.json` 路径不自动切换。
- 回执是本地 JSON 声明：reviewer Provider/model/review ID、时间与理由均未签名或认证；发布器不连接 AI，也不证明任何审核者/模型真实参与或术语语义正确。该机制不覆盖 summary、人物知识、TM 历史治理、风险升级、纠错/废弃、质量评测或 TM 入检索门禁。
- `.venv\Scripts\python.exe -m unittest tests.test_knowledge_review tests.test_knowledge_provenance_audit tests.test_rag_engine_unit tests.test_pipeline_contracts tests.test_knowledge_extraction_unit -q`：106 项通过，0 项失败。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit tests.test_rag_engine_unit -q`：236 项运行、232 项通过、4 项跳过、0 项失败。3 项符号链接 fixture 因 Windows `WinError 1314` 无创建权限跳过；FIFO fixture 因 Windows 不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe tests\run_tests.py`：4 项本地 mock E2E 通过，237.034 秒，退出码 0；仅连接测试 mock 服务，未调用真实 Provider。负向 fixture 的错误输出属于预期用例。
- `.venv\Scripts\python.exe -m py_compile scripts\apply_knowledge_review.py rag_engine.py pipeline.py tests\test_knowledge_review.py tests\test_pipeline_contracts.py`、`.venv\Scripts\python.exe scripts\apply_knowledge_review.py --help` 与 `git diff --check`：通过。README 与 `docs/` 共 13 份 Markdown 中的 83 个本地文件链接和 11 个标题锚点均通过简化检查；锚点算法不是完整 CommonMark/GitHub 渲染器。额度状态不可见，未估算额度阈值。

### 2026-11-15 阶段 2 审核回执模板

- `scripts/apply_knowledge_review.py --create-template <文件名>` 为现有术语候选生成未完成回执，排他新建并绑定当前 `Glossary_draft.json` 与 `KNOWLEDGE_PROVENANCE_draft.json` 的原始字节 SHA-256；各决定初始为 `pending`，模板不含审核结论，不能直接发布。模板模式仅读取候选文件，不读取章节正文或来源 manifest，也不调用 Provider；候选内容有任何字节变化时，旧回执不能用于发布。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit tests.test_rag_engine_unit -q`：239 项运行，235 项通过、4 项跳过、0 项失败。3 项符号链接 fixture 因 Windows `WinError 1314` 无创建权限跳过；FIFO fixture 因 Windows 不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe -m py_compile scripts\apply_knowledge_review.py tests\test_knowledge_review.py` 与 `.venv\Scripts\python.exe scripts\apply_knowledge_review.py --help`：通过。`.venv\Scripts\python.exe tests\run_tests.py` 未在模板 CLI 增量后重跑；最近一次 4 项本地 mock E2E 结果属于上一增量（237.034 秒），不覆盖模板分支。该增量没有调用真实 Provider/Notion/站点或读取作品正文。
- 试点作品授权已由用户明确确认为已授权，不再列作阻塞；平台自动化规则、Provider/Notion 接收方与数据类别仍各自独立。

### 2026-11-14 审计续接与来源安全修复

- 审计分支 `codex/source-ingestion-audit-20261114` 的基线为 `e5c315452fdef7efa71b06adabbe3fc8ccaa23f9`，与 `origin/main` 一致；PR #56 已于 2026-11-14 10:04:56 UTC 合并为该提交。以下单测在该基线加当前未提交改动的工作树中运行。
- 十模块定向单测命令运行 174 项、170 项通过、4 项跳过、0 项失败。普通 PowerShell 下 3 个符号链接测试因 `[WinError 1314]` 跳过，POSIX FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过；文件类型模拟测试通过。管理员 PowerShell 重跑 `tests.test_security_path_traversal` 后 11 项运行、10 项通过、1 项跳过、0 项失败，3 个符号链接路径行为均实际执行，FIFO 用例仍因平台能力跳过。
- 用户另行提供的普通 PowerShell 路径安全模块输出为 `Ran 9 tests ... OK (skipped=3)`。当前工作树同一模块有 11 个测试方法；该 9 项结果保留为独立运行记录，不替代当前 11 项版本的管理员运行。
- 2026-11-15 在 HEAD `5ada9462244375010c38a16a9198edd9c2fc76f5` 的普通 PowerShell 会话中运行 `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal -v`：11 项运行、7 项通过、4 项跳过、0 项失败。逐项输出确认 3 个符号链接创建测试因 `[WinError 1314]` 跳过，FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过。此前管理员运行的测试代码基线为 `a71e8ee149f7d20858e8334d8456ade74c7fa7e7`；`5ada946` 仅更新 Markdown，路径安全测试和实现代码未变，因此可作为该代码版本的补充普通权限结果，但不是对 `5ada946` 重新执行的管理员结果。
- 较早的来源原型/manifest/CLI 三模块验证运行 38 项、全部通过。回归覆盖恢复快照错配拒绝、本地文件变化检测、旧 checkpoint 的 fail-closed 行为、非法状态类型及 1,200 节点无环版本链。
- `.\.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 4 个方法通过，324.564 秒，退出码 0。负向 fixture 输出的 Provider 拦截和格式错误堆栈是预期结果；不是生产 API 调用或失败测试。
- `.\.venv\Scripts\python.exe -m compileall -q pipeline.py rag_engine.py utils.py source_manifest.py source_ingestion.py scripts tests` 与 `.\.venv\Scripts\python.exe -m pip check` 均通过；后者报告 `No broken requirements found`。
- 来源验证还修复两项终端/资源风险：普通文件 helper 使用非阻塞打开及 `fstat` 拒绝 FIFO；`scratch/test_filter.py` 移除本地绝对工作区路径和摘要/词条正文输出，改用 `--workspace` 或 `TRANSLATOR_WORKSPACE`，只打印计数。`tests.test_scratch_filter` 用合成目录验证无路径、摘要或原文内容泄露。
- 未安装 `pip-audit`，本轮未运行依赖漏洞公告扫描；`pip check` 只检查已安装依赖的版本约束一致性，不能替代 CVE/advisory 检查。没有为此安装新工具或联网解析依赖。
- 上述测试只使用合成输入和本地 mock；没有调用真实 Provider、平台、Notion，没有访问被忽略的书籍项目内容，也没有检查真实凭据或仓库外部署。依赖仍未锁定；CI/部署和真实模型质量未验证。

### 2026-11-14 历史任务分支复核（`684dea2`）

- 基线：`codex/translation-workflow-20261114`，HEAD `684dea245b91ebbb4b9998935d8eb1e044c3035f`；本次执行的是该提交的本地工作区。
- `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_rag_engine_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit -q`：133 项运行、130 项通过、3 项因 Windows 未授予符号链接创建权限跳过、0 项失败。
- `.venv\Scripts\python.exe tests\run_tests.py`：4 个本地 mock E2E 方法通过，213.837 秒，退出码 0。
- 生产与相关测试 Python 文件 `py_compile` 通过。README 与 `docs/` 下 12 份活动 Markdown 的 65 个本地目标链接均存在；此检查不验证标题锚点。
- 仅使用合成 fixture 和本地 mock；没有调用真实 Provider、访问作品页面、读取/改写书籍正文，或测试 Notion、采集、EPUB 集成。3 项符号链接行为仍未覆盖。
- 本次复核额度信息不可见，未判断是否达到任何额度阈值。

### 2026-11-14 I1 来源版本清单原型

- 新增 `source_manifest.py`、只读 CLI `scripts/validate_source_manifest.py` 与 `tests/test_source_manifest.py`。schema v1 校验逻辑/版本 ID、内容 SHA-256、相对路径语法、唯一文件路径、父版本存在性及无环关系；追加操作使用既有原子替换 helper。`verify_manifest_files(root, manifest)` 仅核验显式清单列出文件的字节 SHA-256，使用 `utils.resolve_relative_path` 限定范围，不扫描目录。
- `.\.venv\Scripts\python.exe -m unittest tests.test_source_manifest -v`：当前 18 项合成测试通过。覆盖清单 schema/父版本、1,200 节点深层无环链、正确和错误文件哈希、无路径元数据项、路径穿越与缺失文件拒绝、CLI 成功/失败、失败不打印正文和不修改源文件。
- `.\.venv\Scripts\python.exe -m py_compile source_manifest.py scripts\validate_source_manifest.py tests\test_source_manifest.py`：通过；`.\.venv\Scripts\python.exe scripts\validate_source_manifest.py --help`：通过。
- I2 编排核心完成前，将 I1 加入六个既有定向单元模块后运行 150 项，147 项通过、3 项因 Windows 符号链接权限跳过、0 项失败；这是当时的阶段记录，不是当前合并测试总数。
- 首轮单测发现夹具把 `raw_source` 与 `normalized_source` 错用为同一逻辑 ID，并且重复版本 ID 的断言先遇到路径冲突；已拆分逻辑 ID 并调整校验顺序，复跑通过。
- 此原型只在显式调用文件核验函数/CLI 且给出根目录时读取被清单列出的文件字节；不扫描或修改目录，不实现状态生命周期/旧 schema 迁移/流水线集成/采集。完整 mock E2E 未因该隔离模块改动而重跑；真实作品内容未访问。
- 用户于 2026-11-14 明确确认指定作品已获授权。该用户声明记录为人类确认；Kakuyomu 自动化访问方式与 Provider/Notion 的接收方/数据类别边界仍分别处理，见专题方案。

### 2026-11-14 I2 无网络采集编排核心

- 新增 `source_ingestion.py`：平台适配器通过 `SourceAdapter` 注入目录页与原文 bytes，并提供稳定的 `source_fingerprint`；核心负责编排分页、checkpoint 续传、metadata/raw 版本写入、父版本关系、相同内容幂等、访问拒绝/限流/暂时不可用暂停及分页循环停止。checkpoint v4 同时绑定来源指纹与目标 manifest 相对路径，恢复前核对两者。artifact ID 来自作品 ID、artifact kind 和章节 ID 的规范化 JSON 元组哈希。没有 HTTP 客户端、站点解析器、重试/退避策略、删除差分、并发锁或翻译流水线集成。
- 原文 bytes 先写入同目录临时文件、刷新并 `fsync`，再以不覆盖的硬链接发布；metadata、原文和 checkpoint 路径受显式根目录限制。该机制在本地 Windows 临时目录测试通过；其他文件系统对硬链接的支持仍需确认。意外 I/O 异常可能留下未引用文件，但不会把未完整写入的目标文件当作有效 artifact；重跑按内容寻址路径复用并核对哈希。
- 新增 `LocalFileAdapter` 和 `scripts/ingest_local_sources.py`：根据显式 JSON catalog 只读指定本地文件；拒绝越界/符号链接路径、重复 episode 和重复文件路径。每个 episode metadata 保存 `source_ref`；未指定时使用 source-root 相对路径。输入 catalog 不被复制；metadata 记录 catalog 中的逐话来源字段。命令不联网、不打印原文；完成返回 0、暂停返回 2、输入/处理错误返回 1。写入前拒绝 manifest/checkpoint 输出路径与 catalog 或章节输入文件别名。checkpoint v4 绑定适配器快照指纹和规范化目标 manifest 路径；本地指纹覆盖目录顺序、元数据、相对路径和源文件 SHA-256，读取时再次校验内容。缺少目标身份且已有已完成条目的旧 checkpoint 拒绝迁移；v1/v2 因缺少可核验来源指纹一律拒绝自动迁移；v3 仅在指纹匹配且没有已完成条目时可补齐目标身份。
- 来源恢复回归覆盖同一 `work_id` 下 catalog/源文件快照或目标 manifest 变化时拒绝续传、已完成 checkpoint 不能切换 manifest、旧 checkpoint 迁移边界、artifact ID 分隔符碰撞、文件初始化后变化时拒绝读取及非法 checkpoint 状态类型。
- 在代码提交 `a71e8ee149f7d20858e8334d8456ade74c7fa7e7` 上，来源与本地 CLI 模块运行 28 项合成测试，全部通过。覆盖分页/续传、快照与目标绑定、旧 checkpoint 迁移边界、输出与输入路径别名拒绝（含文件系统身份比较）、显式本地路径、`source_ref`、失败恢复、幂等、路径边界和无正文 CLI 输出。
- 同一代码提交上的三模块定向回归共 39 项，35 项通过、4 项跳过、无失败；普通权限的 `tests.test_security_path_traversal` 中 3 项因 `[WinError 1314]` 无法创建符号链接、1 项因 Windows 不支持 `os.mkfifo` 而跳过。管理员 PowerShell 对同一提交复跑路径安全模块，11 项运行、10 项通过、仅 FIFO 用例因平台不支持而跳过，3 个符号链接用例均通过。`compileall` 与 `git diff --check` 通过。
- 用户另行提供过路径安全模块 9 项运行、3 项跳过的输出；该输出未绑定 SHA，也未包含逐项跳过原因，作为独立运行记录保留，不替代上述当前提交结果。
- 最小 catalog 示例（路径和标识均为合成值，不含书籍正文）：

  ```json
  {
    "schema_version": 1,
    "work_id": "sample-work",
    "episodes": [
      {
        "episode_id": "sample-episode-001",
        "title": "Sample Episode",
        "position": 1,
        "relative_path": "volume-1/episode-001.md",
        "source_ref": "local:volume-1/episode-001.md"
      }
    ]
  }
  ```

  CLI 示例：`.\.venv\Scripts\python.exe scripts\ingest_local_sources.py --source-root "D:\path\to\source" --catalog source_catalog.json --output-root "D:\path\to\archive"`。catalog schema v1 根对象字段为 `schema_version`、`work_id`、`episodes`；episode 字段为 `episode_id`、`title`、`position`、`relative_path`，`source_ref` 可选。catalog 和每个 source file 都必须位于 `--source-root` 下；`--output-root` 必须是已存在目录。成功只表示显式本地文件已归档，不证明文件来源获取方式获平台许可。
- 原来源原型阶段在 `684dea2` 基线上运行 166 项、163 项通过、3 项因 Windows 符号链接创建权限跳过；这是历史结果，当前审计续接后的 174 项结果见本节顶部。I1 清单当前 18 项、I2 adapter/CLI 当前 20 项通过。
- Python 编译：`.\.venv\Scripts\python.exe -m py_compile source_manifest.py source_ingestion.py scripts\validate_source_manifest.py scripts\ingest_local_sources.py tests\test_source_manifest.py tests\test_source_ingestion.py tests\test_local_source_ingestion_cli.py`。CLI 入口检查：`.\.venv\Scripts\python.exe scripts\ingest_local_sources.py --help` 和 `.\.venv\Scripts\python.exe scripts\validate_source_manifest.py --help`；以上命令均通过。
- 当时未因 I1/I2 与生产翻译路径隔离而重跑 mock E2E；后续审计续接已重跑，结果见本节顶部。没有访问作品页、真实书籍正文、真实 Provider 或 Notion。作品授权已按用户明确确认记录；平台自动化访问方式、Provider/Notion 接收方和数据类别仍分别处理。
- 作品授权已按用户 2026-11-14 明确确认记录，不再列作阻塞。Kakuyomu 官方规则核查见[专题方案](../../source-ingestion-and-publication-plan.md#kakuyomu-i0-规则核查-2026-11-14-至-2026-11-15)：具体自动化接入方式仍未知，因此 I2 仅提供本地显式文件导入与平台无关核心，不实现 Kakuyomu live 适配器。

### 2026-11-14 PR #56 复审修复

- 段落校验先去除模型输出的首尾空白，再用 `split_paragraphs` 拒绝会被保存格式拆分成多个段落的项目；回归确认拒绝发生在译文和 TM 落盘前。
- `extract_chapter_num` 仅解析路径最后的文件名，兼容 `/` 和 `\`；多卷映射中的 `Volume 2/chapter10.md` 会选择第 10 章的故事摘要窗口及分章指导。
- 反思重译和润色将无效 JSON 归类为 `ResponseContractError` 并保留上一版译文；401 等鉴权错误、传输错误不吞掉。TM 溯源审计先校验章节值是否为数组，再区分畸形结构 `invalid` 与合法旧章节 `unindexed`。知识抽取测试显式 mock API key，不依赖宿主环境变量。
- `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_rag_engine_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit -q`：133 项运行、130 项通过、3 项因 Windows 未授予符号链接创建权限跳过、0 项失败。
- `.venv\Scripts\python.exe tests\run_tests.py`：4 个本地 mock E2E 方法通过，221.997 秒，退出码 0。修改涉及的 Python 文件 `py_compile`、`git diff --check` 通过。
- 用户在普通 PowerShell 中另行提供 `tests.test_security_path_traversal` 输出：9 项运行、3 项跳过；该输出没有 SHA 或逐项跳过原因，不能据此确定该运行所测代码与当前提交的关系。当前提交上的权限受限和管理员运行结果见本节“I2 无网络采集编排核心”。
- PR 自动审查报告段落来源索引、嵌套路径章节号、可选阶段解析失败回退、TM 畸形章节分类和 API key 测试隔离；以上修改和回归覆盖这些问题。验证只使用合成 fixture 与本地 mock，未调用真实 Provider 或部署服务。

### 2026-11-14 TM 来源审计 CLI 输出边界

- `scripts/validate_tm_provenance.py` 在 CLI 输出章节键、审计详情和异常消息前，将不可打印字符转成可见 `\uNNNN` / `\UNNNNNNNN` 文本；普通可打印 Unicode 保持原样，审计 findings API 不变。
- CLI 拒绝空白 `TEST_WORKSPACE_DIR`，并在加载配置前退出，避免配置层把空路径解析成系统临时目录。
- 合成回归覆盖 ESC、BEL、C1 OSC/ST、CR/LF、双向文本控制字符及异常消息；检查输出无原始控制字符且 TM 未改变。空工作区测试确认配置加载器不会被调用。
- `.\.venv\Scripts\python.exe -m unittest tests.test_tm_provenance_unit -q`：14 项通过。
- 六模块定向单测：125 项运行、122 项通过、3 项因 Windows 未授予符号链接创建权限跳过、0 项失败。
- `.\.venv\Scripts\python.exe tests\run_tests.py`：4 个 mock E2E 测试方法通过，222.269 秒，runner 退出码 0。负向 fixture 打印的异常堆栈是预期测试输出。
- 修改涉及的 Python 文件 `py_compile` 通过，`git diff --check` 通过。验证使用合成数据和本地 mock；未在真实终端验证 OSC 客户端行为，未调用真实 Provider，也未验证部署。

### 2026-11-14 requirements 干净环境验证

- 一次性 venv 按 `requirements.txt` 安装当日解析版本；`pip check` 返回 `No broken requirements found.`。
- 在该 venv 中运行 `python -m unittest tests.test_pipeline_contracts -q`：55 项通过、0 项失败；`python tests/run_tests.py`：4 个 mock E2E 方法通过，203.436 秒，退出码 0。
- E2E 使用本地 mock 与合成 fixture；没有调用真实 Provider 或读取真实项目书籍数据。venv 和临时文件已清理。
- 依赖声明仍无版本范围或锁文件；单一 Python 3.14.7 Windows 安装不能证明其他 Python 版本、操作系统或未来解析集兼容。

### 2026-11-14 Provider 路由与 URL 校验

- `.\.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestProviderRouting -q`：23 项通过。覆盖现有 Sakura/Qwen/DeepSeek 路由、未知模型名在流水线章节扫描及客户端创建前拒绝、空名/首尾空格拒绝，以及 URL 协议、主机、端口和凭据约束。
- `.\.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts -q`：55 项通过，0 项失败；覆盖全部流水线响应/失败契约及新 Provider URL 和 HTTP 客户端策略。
- `.\.venv\Scripts\python.exe tests\run_tests.py`：4 个 mock E2E 测试方法通过，202.829 秒，runner 退出码为 0。测试使用工作区专用临时目录；输出中的内容拦截和格式校验异常来自预期负向 fixture。
- 路由只接受 `sakura`、`sakura-`、`qwen3.6-plus` 和 `deepseek-` 名称；新增模型前缀须先明确 Provider 端点与凭据映射。非 loopback HTTP、无效 URL、URL 内凭据/查询/片段均在章节扫描或客户端创建前拒绝；loopback HTTP 保持可用，OpenAI-compatible 客户端不自动跟随重定向。未调用 Provider。

### 2026-11-14 显式章节映射最终验证

- `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_rag_engine_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit -q`：116 项运行、113 项通过、3 项因 Windows 符号链接权限跳过、0 项失败。合成用例覆盖多卷清单、嵌套输出、TM 键、知识抽取、溯源读取和路径边界。
- `.venv\Scripts\python.exe tests\run_tests.py`：最终工作区的 4 个 E2E 测试方法通过，205.064 秒，退出码 0；由仓库 runner 启动的本地 mock 服务响应。负向 fixture 的拦截/格式异常日志是预期行为，不代表生产 Provider 验收。
- `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_unit -q`：9 项通过；验证嵌套源章节的候选来源记录同时保留原文相对路径和 TM 键。
- 真实书籍映射未生成或应用；未读取章节正文、调用 Provider 或写入忽略项目数据。五小时额度信息不可见，不能确认剩余额度阈值。

### 2026-11-14 显式章节映射

- 新增 JSON `CHAPTER_MAP` 契约：每项指定 `raw_file`、`translation_file`、`tm_key`；只接受根目录内 `.md` 路径，拒绝绝对路径、路径穿越、Windows 备用数据流语法、符号链接、重复源/目标/TM 键、缺少源文件及缺少输出父目录。旧平铺扫描保持可用。
- 流水线按清单顺序写入映射译文、TM 键和包含原/译相对路径的溯源记录；章节对齐、知识候选抽取和只读溯源审计使用同一清单/路径约定。RAG 分章指导回退使用流水线已读取的当前原文。
- `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_rag_engine_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit -q`：116 项运行、113 项通过、3 项因 Windows 未授予符号链接创建权限而跳过、0 项失败。用例只使用合成多卷目录和 mock；没有读取真实书籍章节或调用 Provider。
- 本机 Windows 沙箱拒绝系统和工作区临时目录写入；在授权的工作区临时目录外运行后通过。首次两次沙箱内运行失败属于临时文件权限限制，不能记为代码测试失败。
- 尚未生成或应用忽略项目 `projects/祝福のネトラレラ` 的实际映射；章节关系、Provider/Notion 的目标数据类别范围及缺失译文处置仍需人类核验。指定作品授权已确认；这里未决的是数据来源/接收范围，不是作品权利。

### 2026-11-14 运行日志内容边界

- 校对严重意见不再输出到控制台；RAG embedding 错误日志和知识抽取/章节对齐 CLI 的已处理错误只报告异常类型，不输出异常消息正文。合成敏感标记回归测试确认这些输出不包含异常文本。该检查不控制第三方 SDK、E2E runner 或其他外围工具自身捕获/输出的诊断。
- `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_rag_engine_unit tests.test_knowledge_extraction_unit tests.test_align_chapters_unit -q`：84 项通过、0 项失败。
- `.venv\Scripts\python.exe tests\run_tests.py`：4 个 E2E 测试方法通过，245.423 秒，退出码为 0；仅连接本地 mock server。负向 fixture 会在 runner 汇总中显示预期失败堆栈，不是 runner 失败。
- 相关 Python 文件 `py_compile` 通过；`git diff --check` 通过。

### 2026-11-14 本地项目 TM 来源审计

- 只读枚举忽略项目 `projects/祝福のネトラレラ`：`生肉/` 下有 48 个 Markdown（39 个文件名符合 `第 N 话`）；`熟肉/` 下有 19 个 Markdown，其中 18 个章节文件与原文同名，另有 EPUB `README.md`。两个根目录第一层均没有 Markdown。
- 原文位于 `生肉/1.神んてらの世界`（18 个 Markdown）与 `生肉/2.小学五年生`（30 个）；译文位于 `熟肉/Ntera神的世界`（18 个），`熟肉/EPUB` 下的 Markdown 只有 README。此前 `Config.load_config(project=...)` 会分别取两个根目录 `os.listdir` 的首个子目录，可能漏掉一个原文卷或选中 EPUB；现已改为发现任何子目录就报错，要求显式配置 `RAW_DIR`/`OUTPUT_DIR`。本次没有调用真实项目 CLI，也没有生成/修改项目文件。
- 使用 PowerShell JSON 解析器只比较 TM 章节键与文件名，未输出 TM 正文：TM 有 19 个章节键，19/19 有同名原文，18/19 有同名译文，缺失项为 `第19話.md`。
- `.venv\Scripts\python.exe scripts\validate_tm_provenance.py --project 祝福のネトラレラ`：19 章全部 `UNINDEXED`，无来源索引；退出码 2 表示来源证据不完整。审计只读，不证明原文来源授权或译文质量。
- 只读调用现有 `align_chapter` 和段落索引辅助函数，对 18 组递归同名章节做本地启发式诊断：生成 1,376 个精确位置映射；另有 31 个原文段落、1 个译文段落没有映射。只输出计数，不调用 embedding/Provider、不写入文件；不能据此批准 TM 或自动回填来源索引。
- 项目目录被 `.gitignore` 的 `projects/*` 规则排除；对齐诊断在本地内存中读取匹配的原文/译文段落，只输出映射计数，未打印、记录或发送正文；知识文件没有打开，也没有调用 Provider。此前检查的外侧同名工作区仍只有 `.gitattributes` 和 `.gitignore`。

### 2026-11-14 空章节扫描失败保护

- `pipeline.py::TranslationPipeline.run_all` 在 Provider 授权/凭据预检后发现章节列表为空时抛出错误，不再打印“Pipeline complete”。
- `scripts/align_chapters.py` 在根目录没有 Markdown 章节，或所有原文章节都没有匹配译文时以退出码 1 结束，不保存 TM。
- 项目名模式发现 `生肉/` 或 `熟肉/` 子目录时不再选择任意首项；必须通过显式 JSON 配置确定工作目录。
- `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts tests.test_align_chapters_unit -q`：65 项通过、0 项失败。新增用例覆盖项目模式的嵌套目录拒绝、平铺布局保留、流水线空章节列表、仅嵌套原文章节和全部缺译文时不写 TM。
- `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_rag_engine_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit -q`：105 项运行，103 项通过、2 项因 Windows 符号链接权限（`WinError 1314`）跳过、0 项失败。
- `.venv\Scripts\python.exe tests\run_tests.py`：4 个 E2E 测试方法通过，204.662 秒，runner 退出码为 0；仅连接本地 mock server。负向 fixture 的预期失败堆栈由 runner 打印，不代表 runner 失败。
- 上述测试使用合成临时目录；沙箱首次拒绝 Windows 临时目录写入，获批后重跑通过。未调用真实项目 CLI、Provider 或书籍数据。
- 这些保护没有启用递归发现；本地忽略项目卷目录映射仍待 D-12 决策。

### 2026-11-14 TM 来源索引

- `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_rag_engine_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit -q`：97 项运行、95 项通过、2 项因 Windows 符号链接权限（`WinError 1314`）跳过、0 项失败；覆盖旧索引清理、重复/倒序引用拒绝、CLI 成功/不一致/证据不完整退出码，以及只读审计的有效、过期、不一致、未索引、空 TM、部分来源和路径穿越场景。
- `.venv\Scripts\python.exe tests\run_tests.py`：4 个 E2E 测试方法通过，221.755 秒，runner 退出码为 0；仅连接本地 mock server。负向 fixture 会打印预期错误堆栈；未调用真实 Provider。
- `.venv\Scripts\python.exe -m py_compile pipeline.py rag_engine.py scripts\align_chapters.py scripts\auto_extract_knowledge.py scripts\validate_tm_provenance.py utils.py tests\test_align_chapters_unit.py tests\test_e2e.py tests\test_knowledge_extraction_unit.py tests\test_rag_engine_unit.py tests\test_tm_provenance_unit.py tests\test_pipeline_contracts.py tests\test_security_path_traversal.py`：通过。
- 审计 CLI 的 `--help` 和合成 TM 调用测试通过；合成调用返回已核实状态且 TM 文件字节未改变。`projects/example/Knowledge/translation_memory.json` 不存在，因此没有对仓库样例数据执行审计。
- 这些验证覆盖 TM 文件哈希和段落映射格式、旧 TM 读取兼容、对齐器在合并段落后的来源映射、覆盖写入时清理失效索引、重复/倒序引用拒绝、只读核验及抽取草稿来源清单；核验工具不验证模型质量、人工审核或部署。

### 2026-11-14 知识抽取候选校验

- `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_unit -v`：7 项通过。使用合成响应和 mock client；验证结构拒绝、三份草稿排他写入、术语段落匹配/未命中、提示词截断范围、部分写入失败标记，以及无章节时不创建客户端。没有调用外部 Provider。
- 术语来源清单只报告原词的精确文本命中和段落序号；样本哈希可核对模型输入范围，但不证明生成概要的逐句事实正确。
- 多文件草稿逐项写入而非事务提交；缺少或无法解析 `artifact_status: complete` 的来源清单表示本轮候选不完整，需人工检查残留文件。
- `.venv\Scripts\python.exe -m py_compile scripts\auto_extract_knowledge.py tests\test_knowledge_extraction_unit.py` 与 `git diff --check`：通过。
- README 与 `docs/` 下 11 份活动 Markdown 的 38 个本地链接目标均存在；未检查标题锚点或仓库其他示例/历史 Markdown。
- 抽取结果在创建输出目录或文件前完成 schema/字段校验；这只验证本地候选数据形状，不验证模型内容准确性、来源可追溯性或人工批准/发布。

### 2026-11-14 外发数据授权门禁

- `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_rag_engine_unit -v`：77 项运行，75 项通过、2 项跳过、0 项失败。跳过项需要 Windows 符号链接创建权限（`WinError 1314`）；新增覆盖默认拒绝、逐类别授权、环境/JSON 配置优先级、缺少授权时不创建客户端/不读取章节、设置 mock 端口仍拒绝 Gemini、RAG 与章节对齐 embedding 门禁。
- `.venv\Scripts\python.exe tests\run_tests.py`：安全复核后完整复跑，4 个 E2E 测试方法通过，218.843 秒，runner 退出码为 0；由本地 mock server 响应。输出包含负向 fixture 的内容拦截、响应契约、401 和 TM 错误等预期日志。
- `PROVIDER_DATA_POLICY` 现覆盖主请求、显式 Gemini 回退、RAG embedding、章节对齐 embedding 和自动知识抽取。该配置默认为 `{}`，没有任何真实 Provider 获得授权；本地 loopback/mock 路径与远端 Provider 授权是不同执行路径，本地服务仍可能继续转发数据。
- 安全复核发现并修复 `MOCK_SERVER_PORT` 曾被当作 Gemini 授权豁免条件的问题：生产 Gemini SDK 请求与章节对齐 embedding 现在无条件执行 Provider 授权；E2E runner 仅在合成 fixture 环境中显式注入 Gemini 测试 grant。回归测试验证即使设置 `MOCK_SERVER_PORT`，未授权 Gemini 调用仍会被拒绝。
- 以上测试验证本地门禁与 mock 行为；没有真实 Provider 请求、数据传输或部署验收。两个符号链接用例未覆盖。

### 2026-11-14 响应契约与质量门禁

- `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_rag_engine_unit -v`：67 项运行、65 项通过、2 项跳过；跳过项因 Windows 未授予符号链接创建权限（`WinError 1314`）。覆盖模型路由、回退错误分类、Provider 请求超时传递及校验、TM 写入失败重跑和空译文边界。
- `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestProviderRouting -v`：12 项通过；覆盖 Sakura/Qwen/DeepSeek 路由映射、OpenAI 请求超时、显式开关、连接错误及 HTTP 408/429/5xx 回退，和 400/401/403/404、响应契约错误、内容拦截不回退。
- `.venv\Scripts\python.exe tests\run_tests.py`：Provider 超时配置及章节对齐 SDK mock 更新后复跑，4 个 E2E 测试方法通过，耗时 221.299 秒，runner 退出码为 0；请求由本地 mock server 响应。包含 Case 29 引号顺序门禁和 Case 59 的 401 不回退/不落盘断言。
- `.venv\Scripts\python.exe -m py_compile pipeline.py rag_engine.py scripts/align_chapters.py utils.py tests/test_pipeline_contracts.py tests/test_align_chapters_unit.py tests/test_rag_engine_unit.py tests/test_e2e.py tests/mock_genai.py tests/mock_server.py`：通过。
- `.venv\Scripts\python.exe --version`：Python 3.14.7；`.venv\Scripts\python.exe -m pip check`：`No broken requirements found`。
- `Test-NetConnection 127.0.0.1 -Port 6006`：不可达；只检查了代码默认 Sakura 地址，本次没有探测其他地址或调用外部 Provider。
- Provider 路由复核：`get_primary_provider_route` 集中返回 Sakura/Qwen、DeepSeek 或显式 JOJO/JYQF 别名的 URL 与专属 Key 环境变量，请求和启动 Key 检查复用该映射。`gpt-6-luna*` 路由到 `JOJO_BASE_URL`/`JOJO_API_KEY`，精确别名 `deepseek-v4.1-flash` 路由到 `JYQF_BASE_URL`/`JYQF_API_KEY`，通用 `deepseek-flash` 仍路由到原 DeepSeek Provider；这只是配置路由，不证明端点、模型 ID 或协议兼容。`run_all` 对标注/初译预检 `source_text` + `book_knowledge`，校对/润色预检三类全集，`STRICT_REFLECTION_MODE` 开启时还要求初译 Provider 获得三类授权；显式 Gemini 回退按对应阶段复核。旧逻辑会在 `CODING_PLAN_BASE_URL` 配置为 loopback 地址或带显式端口的 URL 时覆盖已选择 URL；现在只有设置 `MOCK_SERVER_PORT` 时才覆盖为本地 mock URL。此项不实现 `CODING_PLAN_*` Provider 支持。
- 超时配置复核：`API_TIMEOUT` 默认 10 秒且必须为有限正数，现用于 OpenAI-compatible 聊天、Gemini 生成、RAG 和章节对齐 embedding；Gemini SDK 使用毫秒，HTTP mock 使用秒。慢速真实 Provider 需要操作者按本地服务特征调高，当前未做真实延迟/超时验收。
- 输出/TM 持久化故障复核：译文先创建，TM 原子写入失败会使章节调用报错但保留译文；重跑会跳过现存译文。现在仅当非空输出缺少 TM 记录时警告，并提示先确认原译对齐后人工运行章节对齐工具；空章节合法地不写 TM，不会触发告警。跨文件事务和自动恢复尚未实现，策略见 D-11。
- 2026-11-14 检查相邻书籍工作区 `..\祝福のネトラレラ_祝福的寝取系女主`：一级没有子目录或 Markdown 文件，有 2 个文件未打开；其他位置未检查，不能据此判断原文或译文不存在。
- `git diff --check`：通过。README 与 `docs/` 下 11 份活动 Markdown 的本地文件链接目标检查通过；不检查标题锚点或仓库其他示例/历史 Markdown。
- E2E 首次复跑发现 mock 校对响应缺少既有 schema 必填的 `severity`/`critique`，补齐 fixture 后通过；这不是生产 schema 的变更。
- 普通沙盒拒绝系统临时目录和仓库 `scratch/` 中测试 fixture 的访问；获批后将 `TEMP`/`TMP` 指向被忽略的 `scratch/` 并在沙盒外运行，测试通过。所有 E2E 均为本地 mock；未调用真实 Provider、未验证部署或翻译质量。

### 2026-11-14 Provider 超时配置收敛

- 新增有限正数校验，阻止 `API_TIMEOUT` 为 0、负数、非有限数或非数字；重复加载配置时无 override 会恢复 10 秒默认值。
- 环境变量和 JSON 配置中的 `API_TIMEOUT` 均传入 RAG；章节对齐的 Gemini embedding 也收到配置超时，且统一按秒配置、按 SDK 要求转换为毫秒。
- `.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestTestWorkspaceConfiguration tests.test_align_chapters_unit.TestParagraphAlignmentUnit.test_embedding_client_receives_configured_timeout tests.test_rag_engine_unit.TestRAGEngineUnit.test_gemini_embedding_client_uses_configured_request_timeout tests.test_rag_engine_unit.TestRAGEngineUnit.test_mock_embedding_uses_validated_timeout_in_seconds -v`：7 项通过；完整单元和 E2E 复跑结果见上一节。

### 2026-11-13 历史验证

- 以下结果来自 2026-11-13 的历史执行记录，不是本次新跑的测试。
- 完整命令 `.venv\Scripts\python.exe tests\run_tests.py`：历史记录为 4 个 E2E 测试方法通过，耗时约 225 秒；请求均由本机 mock server 响应。
- 聚焦单元测试命令 `.venv\Scripts\python.exe -m unittest tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_rag_engine_unit -v`：历史记录为 39 项运行，37 项通过、2 项跳过。两个跳过项需要创建符号链接；当时 Windows 用户缺少相应 OS 权限（`WinError 1314`），提升进程权限后仍无法创建。
- 当时涉及的生产和测试 Python 文件通过 `py_compile` 编译。
- 当时活动 Markdown 链接检查为 20 份文档、44 个本地链接，无缺失目标；`.agents/` 历史记录不纳入活动文档检查。最终暂存差异 `git diff --cached --check` 通过。
- 本机 `127.0.0.1:6006` 不可达；未调用 Sakura、DeepSeek 或 Gemini 外部服务。可访问的书籍数据目录没有预期章节文件。
- 此前一次 Codex Security 自动扫描未生成正式报告；2026-11-14 后续 Standard 扫描已生成 `partial` 报告，覆盖与限制见[安全记录](../../security-notes.md)。此前失败记录不能解释为扫描通过。

当时的 E2E 测试将 `TEMP`/`TMP` 指向仓库 `scratch/` 后运行；普通沙盒曾对临时文件创建返回 `Access denied`。其他环境需保证 Python 临时目录可写。运行期间的预期负向用例会打印 Provider 拦截或格式校验失败日志；以 unittest 最终退出码和汇总为准。

### 2026-11-15 D-11 逐章恢复日志

- 新增 `chapter_transaction.py`。每章先在输出文件同目录排他创建 JSON 恢复日志，再排他写入译文、以 TM 基线哈希保护并原子更新翻译记忆；提交成功后删除日志。重跑时在“输出已存在则跳过”前检查日志，校验 `CHAPTER_MAP`、源文/译文 SHA-256、段落及引号门禁、当前输出和 TM 基线后继续提交。已存在的匹配 TM 可识别为前次已提交；源文、输出或 TM 基线冲突时中止并保留日志，不覆盖人工更改。
- 日志会保存完整译文明文，限制为 64 MiB；哈希只验证当前内容一致性，不认证作者或审核状态。若进程在日志硬链接发布前中断，可能留下临时文件；不支持硬链接的文件系统可能拒绝创建日志。零字节/非前缀的既有输出会按冲突处理。该机制是单写入者的进程中断恢复，不承诺多进程协调、断电后的目录项持久性或自动解决冲突；无效日志或冲突需要人工检查，不能直接删除日志后重试。
- 定向用例覆盖 TM 持久化失败后从日志恢复、真实 `RAGEngine` 重试、部分输出恢复、变更源文/输出拒绝覆盖，以及外部 TM 变更不被覆盖。D-11 生产代码增量后运行完整 mock E2E：`.venv\Scripts\python.exe tests\run_tests.py`，4 项通过，232.043 秒，退出码 0；这是 D-11 检查点结果，不覆盖后续知识抽取资源限制变更。
- D-11 检查点的相关 13 模块回归：`.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit tests.test_rag_engine_unit -q`：244 项运行、240 项通过、4 项跳过、0 项失败。后续章节读取上限检查点为 247 项运行、243 项通过；Provider 预检后的最新 249 项结果见下节。3 项符号链接测试因 Windows `WinError 1314` 跳过，FIFO 测试因 Windows 不支持 `os.mkfifo` 跳过。TM 写入失败日志来自预期故障注入。
- `.venv\Scripts\python.exe -m py_compile chapter_transaction.py pipeline.py rag_engine.py tests\test_pipeline_contracts.py tests\test_rag_engine_unit.py`：通过。完整回归不覆盖真实 Provider、真实章节、部署、断电、多进程或平台访问。

### 2026-11-15 知识抽取章节读取上限

- `scripts/auto_extract_knowledge.py` 先复用共享 OpenAI-compatible 设置预检，确认 base URL、`source_text` Provider 授权及远端 API key 后才读取章节正文；真正创建客户端时再次检查。最多读取前三个所选章节，逐文件有界读取最多 16 MiB；超限在创建 Provider 客户端前失败，不生成候选。映射模式继续通过安全的相对路径解析；字节读取后按 UTF-8 解码并统一 CRLF/CR 为 LF，保持原文本读取语义。现有提示词样本仍截断到 20,000 个 Unicode 字符。
- 新增回归覆盖：远端 Provider 未获 `source_text` 授权，以及已授权但缺少远端 API key 时，均在章节读取器和客户端工厂调用前失败；本地 loopback/mock 继续使用已有豁免语义。
- `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_unit -v`：15 项通过；`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts -q`：66 项通过。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit tests.test_rag_engine_unit -q`：249 项运行、245 项通过、4 项跳过、0 项失败。3 项符号链接 fixture 因 Windows `WinError 1314` 跳过，1 项 FIFO fixture 因 Windows 不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe tests\run_tests.py`：4 个本地 mock E2E 测试方法通过，227.106 秒，runner 退出码 0。runner 打印的内容拦截和段落契约异常来自预期负向 fixture；未调用真实 Provider。
- `.venv\Scripts\python.exe -m py_compile pipeline.py scripts\auto_extract_knowledge.py tests\test_knowledge_extraction_unit.py tests\test_pipeline_contracts.py` 与 `git diff --check`：通过。没有调用真实 Provider、Notion、站点或读取真实书籍正文。
- 16 MiB 是单文件读取硬上限；最多三章使单次源文件读取量上界为 48 MiB。超限路径的 CLI 专用提示只描述限制，不回显文件名或异常文本。20,000 字符不是 token 预算；全书预读预算、分批候选抽取和上下文质量评估仍待实现。

### 2026-11-15 知识抽取 Provider 路由对齐

- 修正 `scripts/auto_extract_knowledge.py` 的模型/Provider 不一致：脚本此前以 `Config.PROOFREAD_MODEL` 填充请求模型，却固定使用 DeepSeek URL、Key 和 `deepseek` 数据授权身份。现在通过 `get_primary_provider_route(Config.PROOFREAD_MODEL)` 解析 Provider ID、URL 和该 Provider 专属 Key；模型类别授权预检和实际客户端创建共用此结果。
- 不支持的模型名在读取章节正文前失败。模型别名只决定路由，不启用 Provider，也不改变 `PROVIDER_DATA_POLICY` 默认拒绝；知识抽取仍单独要求实际路由 Provider 的 `source_text` 已获本地 allowlist 放行。
- `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_unit -q`：17 项通过；`.venv\Scripts\python.exe -m unittest tests.test_pipeline_contracts.TestProviderRouting -q`：28 项通过。
- `.venv\Scripts\python.exe -m py_compile scripts\auto_extract_knowledge.py tests\test_knowledge_extraction_unit.py`：通过。上述验证只使用合成响应，无真实 Provider、Notion、站点或书籍正文调用。
- 路由增量后的整组回归 285 项运行、281 项通过、4 项 Windows 能力跳过；仓库 mock E2E 4 项通过（281.415 秒）；对应命令和边界见本文顶部当前工作区定向验证。全书 token/context 预算和分批抽取不在此增量内。

### 历史检查：Kakuyomu 官方作者 ZIP/TXT 备选路径

- 查阅 Kakuyomu 官方[备份帮助](https://kakuyomu.jp/help/entry/download_works)与[功能公告](https://kakuyomu.jp/info/entry/2018/11/14/162115)：作者可通过浏览器工作区将自作小说下载为 ZIP，示例包含 `about.txt` 与逐话 UTF-8 文本；仅限自作小说，不支持 App，且平台没有将下载数据重新导入的功能。
- 现有 `LocalFileAdapter`/`scripts/ingest_local_sources.py` 根据显式 catalog 路径读取普通文件，不限制 `.txt` 后缀。新增 `test_cli_archives_explicit_utf8_txt_source_byte_for_byte`，以合成日文文本验证 `.txt` 原文件不被修改、归档 raw artifact 与输入字节完全一致，CLI 不回显正文。
- 该合成测试不读取真实作品、不处理 ZIP，也不验证官方 ZIP 的实际成员/章节标题。作者 ZIP 不是当前普通读者输入路径，用户无需提供；当前 URL adapter 与真实单话导入证据见上方 I2 记录。作品授权已由用户明确确认，平台自动化访问规则仍独立适用。
- 验证命令：`.venv\Scripts\python.exe -m unittest tests.test_local_source_ingestion_cli -v`。

### 2026-11-15 阶段 2 概要审核与运行时来源核验

- 新增 `story_summary_review.py` 和 `scripts/apply_story_summary_review.py`。模板模式读取 `STORY_SUMMARY_draft.md` 与 `KNOWLEDGE_PROVENANCE_draft.json`，校验结构后排他新建包含 `pending` 决定的模板，并绑定两份候选的原始字节 SHA-256；模板创建不读章节正文、不读 manifest、不调用 Provider。
- 发布模式要求回执字段完整、候选哈希匹配、决定为 `approved`、理由非空，并且 `summary_source_chapters` 顺序与 provenance 来源一致。最多 3 个来源（与当前抽取器所选章节数相同），每个来源最多 16 MiB；每个都须具有 `source_version_id`，指向 manifest 中最新的 `normalized_source`，并同时校验 manifest 原始字节哈希和文本读取哈希。单次来源验证最多读取 48 MiB。发布 bundle 排他新建，不覆盖既有文件。
- `TranslationPipeline` 在读取项目信息和构造 RAG 前识别 `.json` 概要路径并加载审核 bundle；校验 schema/状态、摘要内容哈希、来源证明摘要、review 记录和 manifest 当前来源版本。旧 Markdown 手工概要路径保持兼容，但没有该审核/来源新鲜度证明；固定名 `STORY_SUMMARY_draft.md` 仍在初始化早期直接拒绝。bundle 内嵌哈希和本地回执均未签名，无法认证 reviewer、证明实际审核或知识语义正确。
- 使用命令：`.venv\Scripts\python.exe scripts\apply_story_summary_review.py --knowledge-root <Knowledge目录> --create-template summary_review.json`；审核后运行 `.venv\Scripts\python.exe scripts\apply_story_summary_review.py --knowledge-root <Knowledge目录> --source-root <原文数据根目录> --manifest source_manifest.json --review summary_review.json --output STORY_SUMMARY_reviewed.json`，并将 `STORY_SUMMARY_PATH` 指向该 JSON bundle。
- `.venv\Scripts\python.exe -m unittest tests.test_story_summary_review tests.test_pipeline_contracts -q`：82 项通过。完整相关回归（14 模块：来源 manifest/ingestion/materialization/linkage、知识/TM 溯源与审核、安全、pipeline、对齐及抽取/RAG）运行 265 项、261 项通过、4 项跳过、0 项失败；3 项符号链接 fixture 因 Windows `WinError 1314` 跳过，1 项 FIFO fixture 因 Windows 不支持 `os.mkfifo` 跳过。
- `.venv\Scripts\python.exe tests\run_tests.py`：4 项本地 mock E2E 通过，236.142 秒，退出码 0。它验证普通生产流水线的 mock 路径，不单独触发 reviewed JSON 概要分支；该分支由上述概要审核与 pipeline 单测覆盖。输出中的内容拦截、schema 和段落错配失败堆栈属于预期负向 fixture；最终 unittest 汇总为 `OK`，没有调用真实 Provider。
- 涉及 Python 文件 `py_compile`、概要 CLI `--help` 与 `git diff --check` 通过。验证使用合成章节与本地 mock；未调用真实 Provider、Notion 或站点，未读取真实书籍正文。该增量不实现 AI 审核服务、reviewer 身份认证、人物/TM 审核、风险升级、更正/废弃或 Markdown 兼容路径治理。

### 2026-11-15 TM 审核回执与显式检索快照

- 新增 `tm_review.py` 和 `scripts/apply_tm_review.py`。`--create-template` 按显式 `--chapter` 列表或全部 TM 章节生成 `pending` 回执，绑定完整 TM 字节 SHA-256、manifest 字节 SHA-256 和逐原译对哈希。所选章节必须能通过当前 `validate_tm_provenance` 审计，含当前 manifest `source_version_id`、新鲜的源/译文件与哈希、完整 `matched` 段落映射；pair embedding 必须是有限数值，所选条目维度一致。
- 发布时要求回执逐对覆盖候选且每项均为 `approved`、`rejected` 或 `escalated`，并填写理由、UTC 时间和 reviewer 声明字段。发布重新核验 TM、回执、manifest 和源/译文件；只保留明确批准的 pair 和对应 `matched` 映射，重排 pair 索引，输出在 TM 所在目录排他新建。无批准项、过期来源、候选变化、待定/重复/缺漏决定或同名输出均拒绝。
- `.env`/配置可选设置 `TM_REVIEWED_PATH`。翻译流水线将它与译文根目录传入 `RAGEngine`；显式启用时初始化加载快照并对当前 manifest、原文和译文重做来源核验，TM 查询只使用快照。完整 `TM_PATH` 仍为运行时写入目标，批准快照不自动同步更新；未设置 `TM_REVIEWED_PATH` 时仍按旧行为检索完整可写 TM。该功能是 opt-in 局部门禁，不表示旧 TM 获得追溯批准，也不自动强制所有项目启用。
- 命令示例：`.venv\Scripts\python.exe scripts\apply_tm_review.py --tm <Knowledge\translation_memory.json> --source-root <原文数据根目录> --translation-root <译文数据根目录> --manifest source_manifest.json --chapter 第1話.md --create-template tm_review.json`；编辑回执后运行 `.venv\Scripts\python.exe scripts\apply_tm_review.py --tm <Knowledge\translation_memory.json> --source-root <原文数据根目录> --translation-root <译文数据根目录> --manifest source_manifest.json --review tm_review.json --output translation_memory_reviewed.json`，并显式配置 `TM_REVIEWED_PATH` 指向快照。
- `.venv\Scripts\python.exe -m unittest tests.test_tm_review tests.test_rag_engine_unit tests.test_pipeline_contracts -q`：94 项通过。覆盖 pending/哈希绑定、approved-only pair 过滤与映射重排、陈旧候选拒绝、运行时来源更改拒绝、显式 RAG 快照使用、pipeline 路径注入、测试路径注入，以及 JSON 配置与环境变量优先级。该优先级测试发现并修复 `TM_REVIEWED_PATH` 曾被后续 JSON 属性赋值覆盖的问题。
- `.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_knowledge_review tests.test_story_summary_review tests.test_tm_review tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit tests.test_rag_engine_unit -q`：15 个相关模块运行 270 项，266 项通过、4 项跳过、0 项失败；跳过原因为 3 项 Windows 符号链接创建限制和 1 项 Windows 不支持 FIFO。
- `.venv\Scripts\python.exe tests\run_tests.py`：4 项本地 mock E2E 通过，204.831 秒，退出码 0。负向 fixture 的内容拦截和响应契约堆栈是预期日志；此 runner 未直接加载 reviewed TM 快照，快照路径由上述合成单测覆盖。没有调用真实 Provider、Notion 或站点，也没有读取真实书籍正文。
- `.venv\Scripts\python.exe -m py_compile pipeline.py rag_engine.py tm_review.py scripts\apply_tm_review.py tests\test_tm_review.py tests\test_pipeline_contracts.py`、`.venv\Scripts\python.exe scripts\apply_tm_review.py --help` 和 `git diff --check`：通过。
- reviewer/provider/model/review ID 是操作者填写的声明；回执和 bundle 均未签名，哈希只检查输入一致性，不认证身份或证明 AI 审核真实发生。工具不调用审核 AI，不实现风险分层、escalated 后续状态流、更正/废弃、质量评估或审核历史；快照发布后不会随完整 TM 自动更新。未配置 `TM_REVIEWED_PATH` 时不存在运行时审核门禁。测试使用合成章节，不验证真实作品映射、Provider 或译文质量。

### 2026-11-15 I5 EPUB 离线候选构建

- 新增 `epub_builder.py` 与 `scripts/build_epub_candidate.py`。工具消费严格 schema v1 的显式有序章节 catalog；每话路径须在输入根目录内、位置严格递增，Markdown 首个非空行须与 catalog 标题相同的 H1。每话 `source_version_id` 必须对应相同 work/episode 的最新 `normalized_source` artifact，且文件哈希须匹配 source manifest；sidecar 记录 manifest 相对路径及 SHA-256。
- Pandoc 精确版本必须匹配 catalog 的 `expected_pandoc_version`。本机 `Get-Command pandoc` 解析到 `C:\Program Files\Pandoc\pandoc.exe`，`pandoc --version` 返回 `3.9.0.2`；安装来源没有核实，Pandoc 不是仓库依赖。当前 PATH 没有解析到 `epubcheck`。
- CLI 要求显式设置单章、总输入、输出 byte 上限，最大值为 1 GiB，超时最大 24 小时；catalog 限制 1 MiB。工具拒绝图片标记，暂不支持插图、字体和 CSS；源 Markdown 保持原字节不变。新建输出目录包含 `candidate.epub` 与 `build.json`，已存在的同名 build 不覆盖。
- 每个构建始终记录 `artifact_status: candidate`、`quality_gate_status: not_evaluated`、`coverage_scope: explicit_episode_selection`。内置检查覆盖 ZIP CRC、首位未压缩 `mimetype`、container、OPF manifest/spine 和引用 XHTML 的 XML 可解析性；不是完整 EPUBCheck，亦不证明章节选集覆盖全书、译文质量或阅读器兼容。
- `.venv\Scripts\python.exe -m unittest tests.test_epub_builder -v`：11 项通过。测试实际调用本机 Pandoc，用合成章节核对文本顺序、来源版本/manifest 哈希和 Markdown 不变，并覆盖 CLI 成功输出不回显正文、版本过期/身份错配/文件篡改、标题/清单错配、重复 JSON 字段、图片拒绝、输出超限及禁止覆盖。
- `.venv\Scripts\python.exe -m py_compile epub_builder.py scripts\build_epub_candidate.py tests\test_epub_builder.py`：通过；`.venv\Scripts\python.exe scripts\build_epub_candidate.py --help`：通过。测试未触发作品文件、外部 Provider、EPUBCheck 或阅读器。

## 验证要求

- 修改后运行受影响的单元测试；改动 API/流水线时再运行 mock E2E。
- 实际 Provider/部署验收必须另行使用批准的测试项目和凭据，记录模型、端点类型、日期、输入类别、结果和失败，不记录密钥或不必要的原文。
- 测试失败必须区分代码缺陷、环境/依赖、mock 限制与外部服务问题；不得用“测试就绪”代替通过证据。
