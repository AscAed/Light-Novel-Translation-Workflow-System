# 统一交互 CLI/TUI 开发计划

## 文档状态与基线

- 状态：`部分实现`（统一入口、API 配置、来源/edition、知识与 TM 检查、进程内项目上下文、翻译计划审批材料、单话人工审核记录/清单批准、受审核发布、K5 候选生成和独立确认的证据审核执行入口已接入；真实知识审核、reviewed 知识发布、译文 AI reviewer/rework 和 Provider 翻译执行仍未验收）
- 调查日期：2026-11-23
- 当前复核基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `2f36fe47cbc366f97458a470499f426faf9bb3f1`；此前 `352d1e5` 的工作树增量已进入当前提交。当前功能和本轮验证见[项目现状](project-status.md#2026-11-23-k5-可恢复候选执行接入)。
- 原计划基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `b0a4f3d24fc5809e133a824ff81d03d7ea773a82`。2026-11-21 复核基线：同分支，HEAD `006b1c5cf4b32b49a4b74cbf1e096be60b95e39c`。
- 2026-11-22 实施基线：同分支，HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1`；本轮新增统一 CLI 文件和依赖声明，保留工作区中原有 API 池及文档修改。
- 本文记录后续实现计划和已完成增量；未标为已验证的阶段仍不代表完成。
- 2026-11-21 复核时工作区无 tracked 修改，只有既有未跟踪文件 `downstream_freshness_ai_index_refreshed_2026-11-17.json`；本轮未打开或改动该文件。后续工作必须重新检查 Git 状态，不得覆盖或清理用户现有变更。

## 2026-11-23 K5 候选生成与可恢复执行接入

- `已实现` 新增 `/knowledge-generate`。它收集同一轮预检/执行所需的来源、bundle、tokenizer、模型、预算、项目/配置和候选运行 ID；先运行 `plan_knowledge_extraction.py`，输出通过后再单独要求 Provider 外发确认。执行使用固定 argv 和 `shell=False`，声明类别 `source_text` 与 `book_knowledge`，未确认时不启动执行脚本。
- `已实现` bounded 脚本现在要求显式 `--project` 或 `--config`，并在提取前核对 `RAW_DIR`、`AI_EDITION_ROOT`、`SOURCE_MANIFEST_PATH`、实际 Provider request model、plan tokenizer SHA-256 和候选目录。候选路径必须是已选项目 `Knowledge/Candidates/<run-id>` 的直接子项；软链接/junction 和其他路径均拒绝。`CHAPTER_MAP` digest、当前 verified bundle identity、provider ID/endpoint digest、类别和完整预算写入 run identity，提示词只参与请求摘要计算、不写入 intent。
- `已实现` `knowledge_extraction_execution.py` 为每个请求在网络调用前原子新建 intent；取得并通过当前批次 schema、evidence、来源覆盖与 token budget 校验后，原子保存 response checkpoint。跨进程锁覆盖每个请求及其 Provider 调用；bounded 客户端将 `max_retries=0`。同一 run 的有效 checkpoint 可复用，intent 存在而 checkpoint 缺失时拒绝重发。三份草稿采用原子 create-only；恢复时只有字节完全相同才复用，全部完成后写 `complete.json`。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit tests.test_translator_cli -q`：99 项运行、1 项平台能力跳过、0 失败。合成覆盖有效检查点复用、未知响应不重发、并发锁、批次失败恢复边界、项目/模型路径绑定、CLI 固定 argv 和两段确认。`py_compile` 通过；没有真实 Provider 调用、真实 tokenizer 预检或真实作品文件读取。
- `部分实现` 阶段 3 的候选执行入口已接线，但阶段目标还包括逐证据审核、未决问题处置和当前 bundle-bound reviewed 知识发布，尚未完成。未知 intent 没有 CLI 重置/裁决动作；必须先人工核对 Provider 侧状态，不能自动换新 run 重发。没有经过匹配 tokenizer/model/context、活动 route/allowlist 和费用输入的真实预检或外发。

## 2026-11-23 K5 逐证据审核执行接入

- `已实现` 新增 `/knowledge-review`，复用现有审核脚本的只读预检，并在有效预算报告后单独确认 Provider 外发。命令固定收集候选目录、当前 verified bundle、AI/人读来源、tokenizer、实际 request model、预算和项目/JSON 配置；执行使用固定 argv、`shell=False`，只把状态、决定计数和报告路径写入终端。
- `已实现` `scripts/review_knowledge_candidates.py --execute` 要求显式 `--project` 或 `--config`，核对配置的 source root、AI root、manifest、实际 Provider request model 和 `Knowledge/Candidates/<run-id>` 直接子目录。执行复用现有 `PROOFREAD_MODEL` 路由，检查 `source_text` 与 `book_knowledge` 授权，保留 endpoint 的 HTTP opt-in，并将 SDK `max_retries` 设为 0。
- `已实现` 每个审核 run 有跨进程文件锁；每批发送前 create-only 保存 `sent_unknown` intent，审核决定通过结构/预算校验后写入含 request SHA-256 的 checkpoint。匹配 checkpoint 可恢复；intent 存在而 checkpoint 缺失时失败关闭、不自动重发。最终报告仍不自动发布知识，且明确 `candidate_completeness_assessed=false`、`independent_reviewer_established=false`。
- `部分实现` 审核调用代码和菜单已接入；尚无真实候选/Provider 审核结果、未知 intent 人工裁决命令或 reviewed glossary/summary 发布串接。tokenizer/model/context、实际 route/allowlist/费用和 reviewer 独立性需另行核验；不能把 AI 报告本身当作独立审核或知识批准。

## 2026-11-22 首批入口实施记录

本节记录首批入口完成时的功能快照；后续菜单增量和当前连接范围以本文较新的续接记录及“当前功能状态”表为准。本节中“尚未接入”的表述只描述该快照时点。

- **阶段 0：`部分实现`**。当前 Windows Python 3.14.7 虚拟环境安装 `prompt_toolkit 3.0.53`；本机交互终端已实测方向键移动、Enter 选择、中文菜单、命令输入和返回菜单。Ubuntu Python 3.14、窄窗口、Ctrl+C 中断和其他终端仿真器尚未验证。
- **阶段 1：`部分实现`**。新增根入口 `run_translator.py`；菜单与 slash 命令共用 `translator_cli.py` 注册路由，现有动作有 `/api`、`/status`、`/help`、`/menu`、`/quit`。无 TTY 或显式 `--line-mode` 时使用逐行菜单。
- **阶段 2：`部分实现`**。`/status` 仅检查本地 API profile 文件是否存在，不读取其内容、不读取凭据，也不验证端点。`/project` 与 `/project-clear` 设置或清除当前进程内的路径上下文；后续表单显示这些值作为默认项，允许单次动作覆盖，退出时丢弃。`/source-check` 核验显式来源根目录下 manifest 列出的文件哈希；`/editions-check` 收集归档、catalog、人读版、AI 版路径及可覆盖的 manifest/index，原文读取上限默认为 128 MiB；`/translation-plan` 只读预览 AI 话目映射；`/translation-plan-save` 通过底层 `--plan-only --plan-output` create-only 保存计划；`/translation-review-template` 读取计划和已索引人读版文件并生成全为 `pending` 的内容无关模板；`/translation-plan-approve` 验证已完成人读映射审核、展示映射并要求输入完整计划 SHA-256 后 create-only 写本地回执。三个写动作分别显示读取范围和唯一输出路径，拒绝已有目标，要求输入 `yes`，采用固定 argv 与 `shell=False`；输出目录可由底层脚本创建，失败/中断后须检查目标是否已生成。后两者及审批脚本不调用 Provider/网络，但审核模板会读取人读版索引列出的本地内容；回执 reviewer 字段是未经认证的声明。`/knowledge-plan` 显式收集 bundle、tokenizer、模型声明、可覆盖的 manifests 和调用预算；`/knowledge-review-plan` 做只读证据/预算预检；`/knowledge-generate` 和 `/knowledge-review` 在只读预检后分别要求独立 Provider 确认；`/knowledge-check` 与 `/tm-check` 核验当前来源和段落映射，不加载项目配置。K5 真实 Provider 执行、reviewed 知识发布、正式翻译、译文 AI reviewer/rework 及 EPUB 动作仍未验收。
- **阶段 3：`部分实现`**。菜单和 `/api` 调用原有 `scripts/configure_api_pool.py`，通过固定脚本路径和 argv 启动子进程，继承标准输入/输出/错误流，保持隐藏 Key 提示与现有凭据边界。为保护已保存配置，本轮只以路由测试验证调用契约，没有实际重新运行向导或发出 Provider 请求。
- **2026-11-22 API 职责/来源增量：`部分实现`**。profile v5 增加模型生产方来源证据；v1–v3 可显式拆分职责并升级到 v5，v4 可显式只升级来源字段。迁移备份不含 Key，复用凭据引用；旧 profile 未迁移时高暴露调用按 unknown 拦截。向导不连接 Provider；来源规则和定向验证见[R6 开发记录](development.md#2026-11-22-r6-来源分类与高暴露门禁)。
- 定向验证：`tests.test_translator_cli tests.test_source_manifest tests.test_source_editions tests.test_knowledge_extraction_plan` 联合运行 73 项通过；覆盖固定 argv、空格/Unicode 路径、拒绝确认、取消/中断、预算参数校验和底层来源/预算契约。`py_compile`、两个来源/知识预检 CLI 的 `--help` 和 `git diff --check` 通过。没有用真实 tokenizer 对书籍 bundle 执行预检。较早的 API 池/流水线回归及本机菜单交互证据见[开发与验证](development.md#2026-11-22-统一入口首批实施)及[检查点](handoffs/2026-11-22-unified-cli.md)。
- 全功能项目/来源/知识/翻译/审阅/发布/TM/EPUB 菜单、确认摘要、跨平台 CI、真实终端完整人工验收和真实 Provider 验收尚未完成。

## K5 执行接入前置验收（2026-11-22 快照）

本节记录候选执行接入前的状态，已由本文顶部 2026-11-23 接入记录更新。以下仍适用的预算、授权、未知 intent 与语义审核边界以最新记录为准。

- `已实现` `/knowledge-plan` 与 `/knowledge-review-plan` 只读预算预检；它们不调用 Provider，也不写候选。
- `已实现` 执行入口核对选定配置的源/AI 根、source manifest、章节 map digest、实际 request model、预检 tokenizer SHA 和候选路径；候选目录需位于 `Knowledge/Candidates/` 下，允许同一身份的 run 恢复。
- `已实现` 每个 Provider 请求使用请求级跨进程锁和 create-only intent；经过 schema/evidence/source/token-budget 校验的响应写入 checkpoint。未知响应不自动重发，完全匹配的已完成请求恢复复用；三份候选草稿完整且内容相同时可恢复补齐。
- 当时验收结果：合成测试覆盖路径/模型错配、并发拒绝、有效 checkpoint 复用、未知响应不重发和草稿恢复约束；未运行实际 tokenizer 预检、Provider route/allowlist 核验或真实候选生成。逐证据审核和 reviewed 知识发布仍是阶段 3 的后续交付。
- 回退/处置：未解决 intent 时保留整个候选运行目录，先由操作人核对 Provider 侧是否收到请求。目前没有重置未知请求的命令；不得删除 intent、改写 run identity 或换目录静默重跑。其他配置/来源变化使用新的预检，不覆盖已存在候选。

## 2026-11-22 知识与 TM provenance 只读接入

- `已实现` `/knowledge-check` 要求明确提供来源归档、catalog、完整 checkpoint、bundle-set、人读版、AI 版、manifest 和知识 provenance 路径；校验当前完整 AI bundle identity 后，依据已验证 AI edition map 审计草稿哈希与来源版本。带 `book_bundle` 或 `source_input_file` 的草稿缺少 bundle 参数时失败关闭。
- `已实现` `/tm-check` 使用明确输入的 TM 文件、来源归档、译文目录、AI 版目录和 source manifest；借助 `verify_ai_edition_index` 验证当前 AI 来源并构造 TM 审计所需映射。统一 CLI 不使用原 validator 的 `--project`/`--config` 分支，因为它通过 `Config.load_config` 加载配置。
- 两个动作都是本地只读检查；TM 及译文检查会读取源文和译文来核对正文哈希/段落映射，知识检查会验证完整本地 bundles/edition。摘要声明数据读取范围，不输出正文，不读凭据、不联网、不写文件，只有 `yes` 才启动。
- 定向验证：`.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_knowledge_provenance_audit tests.test_tm_provenance_unit tests.test_source_pipeline_linkage tests.test_source_editions tests.test_book_bundles -q` 为 102 项通过；相关 Python 文件编译、两项 validator `--help` 与 `git diff --check` 通过。调用项目路径、真实知识/TM、Provider 和配置的实际检查未执行。
- 本段为 2026-11-22 时点状态：当时知识候选生成与 Provider 审核执行尚未接入。当前菜单状态见本文顶部 2026-11-23 两个 K5 接入记录；真实知识审核、reviewed 发布、翻译和 EPUB 仍未验收，窄终端/Ubuntu TUI 也尚未人工验收。

## 2026-11-22 现有翻译计划只读预览接入

- `已实现` 新增 `/translation-plan`，只调用 `scripts/run_kakuyomu_workflow.py --plan-only`；表单显式收集既有来源归档、catalog、已存在译文根目录、AI 版、source manifest 和 edition manifest，不读取项目 JSON 配置。固定参数指定 `--source-edition ai`、显式 AI 根并省略 `--plan-output`，因此通过已有预览器核验来源/AI 索引并输出话目路径映射与目标是否存在；预览报告明确 provider_calls/filesystem_writes 为 0，source_text_included 为 false。
- 摘要说明它会读取清单/catalog/AI 索引和被索引 AI 文件以核验哈希，不读凭据、不联网/调用 Provider、不创建计划文件或输出正文；执行前需输入 `yes`。译文根目录要求已存在，因为底层只读预览会检查它。
- 当前验证：`tests.test_translator_cli` 固定 argv、路径空格/Unicode、缺项取消合成用例及 `tests.test_kakuyomu_translation_plan` 既有底层契约；结果和全回归见[开发与验证](development.md#2026-11-22-现有翻译计划只读预览)。
- 该动作不执行计划审批、知识门禁或翻译；后续接入的会话路径上下文只用于复用表单默认值，不改变计划审批或翻译门禁；阶段 2 仍为`部分实现`。

## 2026-11-22 会话内项目路径上下文

- `已实现` `/project` 收集来源归档、catalog、checkpoint、bundle-set、来源/edition manifests、人读版、AI 版、可选 Knowledge 根目录、译文根目录及可选知识 provenance/TM 路径；应用前展示路径并要求输入 `yes`。拒绝或中断保留原上下文。
- `已实现` `/source-check`、`/editions-check`、`/translation-plan`、`/knowledge-plan`、`/knowledge-review-plan`、`/knowledge-review`、`/knowledge-check` 与 `/tm-check` 会将已确认路径作为表单默认值；`knowledge_root` 在 `/project` 中可选，已保存的路径作为默认值，动作内输入其他值只覆盖单次操作。`/project-clear` 清空当前上下文，退出进程自动丢弃；不写持久配置或历史。
- `已实现` `/knowledge-review-plan` 调用 `scripts/review_knowledge_candidates.py` 且省略 `--execute`；它读取当前 verified AI bundle、全书知识候选和 tokenizer，输出审核候选/批次及 token 预算，不读取凭据、不联网、不写文件或输出来源段落。模型 ID 仅是调用者声明，不验证模型与 tokenizer 的匹配。
- `已实现` `/knowledge-review` 在只读预检后可显式进入 Provider 执行，执行脚本要求匹配配置/实际 request model，检查数据类别授权，关闭 SDK 自动重试并用 intent/checkpoint/跨进程锁保护恢复。此功能已用 mock route 验证调用契约，不等于真实语义审核或 reviewer 独立性。
- 阶段 2 仍为`部分实现`：真实知识审核、reviewed 发布、正式翻译、译文 AI reviewer/rework 和 EPUB 工作流未完成；跨平台 TUI 及完整人工恢复验收未完成。

## 2026-11-22 翻译计划本地审批材料链

- `已实现` `/translation-plan-save` 复用已有翻译计划表单，额外要求输出路径，并调用 `run_kakuyomu_workflow.py --plan-only --plan-output`。该模式不加载项目配置或凭据，不联网/调用 Provider；计划由底层脚本校验后 create-only 保存，输出目录可自动创建且必须位于当前来源根目录（通常是 `SourceArchive/`）之外。成功后仅将路径放入当前会话上下文。
- `已实现` `/translation-review-template` 调用 `prepare_translation_plan_review.py`，需提供计划、当前人读版 `SOURCE_MAP.json` 和新输出路径。生成前会读取索引列出的本地人读版内容以核对映射/lineage；新模板不含章节正文且决定全为 `pending`，必须由人完成审核后才能进入审批。
- `已实现` `/translation-plan-approve` 调用 `approve_translation_plan.py`，复核计划、已完成模板和当前人读版索引，显示话目映射/标题/路径后仍要求在子命令交互中输入完整计划 SHA-256。只有摘要完全匹配才 create-only 写回执；reviewer 标签是调用者提供的声明，不认证身份或语义正确性。
- 三项写操作在启动子进程前解析并检查唯一输出目标，目标已存在时拒绝启动；用户需先确认数据读取和输出摘要。子进程失败或中断时不更新会话上下文，并提示核查目标是否已生成。底层脚本仍是原子/排他写入的权威校验；CLI 的事前检查不能单独消除并发竞争。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_kakuyomu_translation_plan tests.test_translation_plan_approval -q`：78 项运行、1 项因 Windows 符号链接创建能力限制跳过、0 失败。覆盖固定 argv、空格/Unicode 路径、确认取消、已有文件/悬空链接拒绝、成功后更新路径及底层计划/审批契约。未对真实书籍数据执行计划生成、模板生成或审批。
- `已验证` 完整非 E2E 回归 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：914 项运行、6 项 Windows 能力跳过、0 失败（114.722 秒）；相关 `py_compile`、四个 CLI `--help`、逐行菜单 `/help`/`/quit`、`pip check`、7 份 Markdown 本地链接目标和 `git diff --check` 通过。Loopback mock E2E 7 项是此前流水线增量结果；本次仅改 CLI glue，未重跑 E2E。
- 阶段 2 仍为`部分实现`：这条链只生成本地计划、pending 审核模板及本地摘要回执，不生成知识、不调用模型或翻译，也不构成真实审核人身份认证、译文质量或发布验收。

## 2026-11-22 逐话译文审核表准备接入

- `已实现` 新增 `/translation-review-prepare`，调用 `scripts/prepare_translation_review.py --run-directory <run> --episode-id <id>`。表单要求显式指定包含 `run.json` 的目录和单话 ID；当前会话可选保存 `translation_run` 默认目录，`/project` 可设置、`/project-clear` 可清除。
- 动作会在运行前说明其本地读取来源和当前 draft/review candidate、目标为 run 内 `Reviews/`、审核字段保持 `pending`，并要求输入 `yes`。它不读配置或凭据、不联网、不调用 Provider、不输出正文。底层工具重验 run/source/candidate freshness；完全相同的已有模板可幂等复用，冲突内容失败关闭、不覆盖。
- `已验证` `tests.test_translator_cli tests.test_translation_review` 共 120 项运行、2 项 Windows 能力跳过；CLI 适配器覆盖确认、取消、缺项、固定 argv、会话路径保存及失败后保留原上下文。领域层合成测试覆盖 run/source/candidate 绑定与已有审核文件冲突处理。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 918 项运行、6 项 Windows 能力跳过、0 失败（111.363 秒）；`.venv\Scripts\python.exe tests\run_tests.py` 的 loopback mock E2E 为 7 项通过、退出码 0（220.665 秒）。更新源码/测试编译、入口帮助、逐行 `/help`/`/quit`、`pip check`、本地链接和 `git diff --check` 通过。
- `部分实现` 此入口只准备审核材料，不录入人工结论、不启动 AI reviewer/rework，也不发布译文；该工作包的真实 run、候选和语义结果未验证。

## 2026-11-22 单话审核结论与受控发布接入

- `已实现` `/translation-review-record` 收集 run、episode ID、schema-v1 review policy、candidate SHA-256、reviewer 声明、UTC 时间、最大返工次数和 fidelity/fluency/style 的明确结论；仅把用户输入交给 `scripts/record_translation_review_decision.py`。`fail` 结论要求填写 policy 允许的问题代码；缺失/格式错误的值在启动前拒绝。底层状态机验证来源/run/candidate freshness，并记录 `passed`、`rework` 或 `needs_human`。
- `已实现` 决策链完成后，必须重新调用 `/translation-review-prepare` 生成绑定当前最终候选的 schema v2/v3 checklist，再运行 `/translation-review-finalize`。finalize 要求八项 publication checks 全部 `pass`、明确确认 reviewer 未参与候选生成/返工、填写 UTC 时间；底层复验当前 run/source/decision/template 并在 `ReviewApprovals/<episode-hash>.json` 排他创建批准回执。pending 模板保留不改；失败/未决项不产出批准回执。
- `已实现` `/translation-publish` 先通过 `resolve_translation_publication_target` 读取并校验 run manifest，显示单话映射目标；取得 `yes` 后调用 `scripts/publish_reviewed_translation.py`。CLI 不读取候选译文正文或自行判定通过；发布器重新核验当前来源、candidate、review 与 policy，以 create-only 语义发布，并按既有规则处理完全相同的已存在字节与冲突输出。
- 写动作使用固定参数数组和 `shell=False`，提供显式确认。子进程错误或中断时不更新会话上下文，并提醒检查审核/发布 artifact；reviewer 字段仍是未认证声明。本轮未运行真实 run 或创建真实决定/发布产物。
- `已验证` 当前增量定向测试：`.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_translation_review -q`，131 项运行、2 项 Windows 能力跳过、0 失败。合成 run 实际调用本地记录、模板、finalize 和发布脚本，验证最终输出字节与发布回执；另覆盖失败检查不创建批准回执，并以 42×16 虚拟终端验证菜单滚动导航。完整回归与 loopback E2E 结果见[开发与验证](development.md#2026-11-22-单话审核结论与受控发布-cli-接入)。
- `部分实现` AI reviewer、自动返工执行、批量审核/发布及 Provider 翻译没有接入；阶段 2 该增量不能证明人工身份、译文语义质量、真实 run 发布或部署可用。

## 目标与非目标

### 目标

为现有翻译系统提供一个本地统一入口。用户启动一个脚本后进入持续运行的交互会话，可用方向键浏览并选择功能，也可输入简短 `/...` 命令进入同一功能流程。交互表单负责收集必要信息，避免要求用户记住每个脚本的长参数；业务操作仍由对应工作流负责。

首版应覆盖仓库中已有且可安全接入的主要功能，包括项目/来源、知识、翻译、审阅与发布、TM、EPUB candidate、API 配置和诊断。没有对应实现的功能不得显示为已可用。

### 非目标

- 不替换或删除既有 `scripts/*.py` 命令行入口。
- 不重写翻译、采集、知识治理、审阅或发布业务规则。
- 不增加 Web/桌面/云服务、多用户、并发队列、后台任务服务或远程调度。
- 不创建第二份项目配置系统、凭据存储或持久任务数据库。
- 不绕过 Provider 授权、知识审核、翻译审阅或正式发布门禁。
- 不把 mock 测试结果当作真实 Provider、语义质量或部署验收。

## 当前状态核验

### 当前功能状态

| 主题 | 状态 | 当前证据 |
| --- | --- | --- |
| 技术栈与交付 | `已实现` | 项目为 Python 本地 CLI。入口、数据流和模块职责见[架构与边界](architecture.md#当前结构)及[模块职责](architecture.md#模块职责)。 |
| 功能入口 | `已实现` | `scripts/` 中有多个独立入口，包括 `run_kakuyomu_workflow.py`、`run_ai_translation_workflow.py`、`configure_api_pool.py`、来源/清单验证、知识抽取、审阅发布、TM 和 EPUB candidate。多数脚本提供 `main()` 并自行解析参数；具体调用关系以[架构与边界](architecture.md#模块职责)为准。 |
| API 配置 | `部分实现` | `run_translator.py` 的 `/api` 与菜单动作调用 `scripts/configure_api_pool.py`；向导提供隐藏 Key 输入、schema v5 六项职责绑定与显式模型来源字段、按角色授权、可选 embedding 配置、Windows 用户凭据持久化及旧 profile 的显式升级。v1–v3 可升级职责并进入 v5，v4 可单独升级来源；来源未知时高暴露请求拒绝。向导仍可独立使用；保存配置本身不验证真实端点、模型兼容性或质量，当前用户 profile 未核验/迁移。见[模型与 API 配置方案](model-provider-configuration-plan.md)及该脚本。 |
| 常驻界面 | `部分实现` | `run_translator.py` 和 `translator_cli.py` 已提供方向键菜单、slash 命令与逐行回退；当前接入 API/会话路径、来源与版本检查、计划预览及审批材料、知识/TM provenance 检查、K5 双确认候选生成与证据审核执行、单话人工审核表/结论/批准回执和受审核发布。K5 真实 Provider 审核及 reviewed 发布、Provider 翻译、译文 AI reviewer/rework、批量发布、EPUB CLI 和跨平台完整 TUI 验收仍未完成。K5 合成证据见[候选执行记录](#2026-11-23-k5-候选生成与可恢复执行接入)和[逐证据审核记录](#2026-11-23-k5-逐证据审核执行接入)。 |
| 依赖与打包 | `部分实现` | `requirements.txt` 现有依赖上增加 `prompt_toolkit>=3.0.53,<4`；当前 `.venv` 使用 Python 3.14.7 并已安装 3.0.53。未发现 `pyproject.toml`、`setup.py` 或打包入口；Ubuntu Python 3.14 的安装和交互尚未验证。 |
| 部署与验证 | `部分实现` | 没有应用容器、云服务或独立服务部署清单。GitHub Actions 在 Ubuntu/Windows Python 3.14 执行依赖检查、`scripts/run_unit_tests.py` 和 loopback mock E2E；CI 不验证真实服务或翻译质量。见[开发与验证](development.md#持续集成)。 |
| 路线图关系 | `部分实现` | [路线图阶段 5](roadmap.md#阶段-5交互与部署条件阶段) 已包含本地统一 CLI/TUI 的局部实现；全功能、跨平台及部署验收仍未完成，不据此启动其他部署形态。 |

### 事实边界

- `docs/architecture.md` 是模块和数据流的主索引；`README.md`、`docs/project-status.md` 和 `docs/roadmap.md` 提供产品形态、状态与阶段定位。
- 脚本数量及存在不等于这些功能已经可从新界面安全自动化；每项需检查参数、前置条件、写入范围和交互行为后才能注册到菜单。
- 当前本机缺少某个 TUI 包只能证明调查环境未安装，不证明该包在目标平台不兼容。
- 本文未运行完整测试、未调用 Provider、未执行来源采集或部署操作。

## 建议架构与交互

### 分层

1. **统一启动器**：新增根目录入口 `run_translator.py`。无参数时启动交互会话，`--help` 显示简短用法；启动器只负责初始化界面和分发。
2. **交互会话**：负责主菜单、功能表单、当前会话项目选择、命令提示、确认页面和结果状态。会话内状态仅存内存，退出不写入新历史文件。
3. **命令注册表**：每个功能项描述稳定 ID、中文名称、菜单分类、`/命令` 别名、参数表单、前置检查、操作风险级别及对应适配器。菜单选择与 slash 命令必须调用同一个注册项。
4. **脚本适配器**：通过 `sys.executable`、固定脚本路径和 argv 列表启动现有入口，禁止 `shell=True` 和拼接 shell 字符串。每次只运行一个前台子进程，继承终端输入/输出；启动子进程前暂停交互绘制，完成后恢复。
5. **既有业务层**：所有来源、翻译、知识审核、Provider、TM 与发布约束仍由原脚本和业务模块执行。首版不将其复制到 UI 层。

选择子进程适配的原因：现有脚本包含 `Config` 进程全局状态、独立 argparse 入口及少量 `sys.argv` 临时替换。进程隔离可减少跨任务状态泄漏，并保留旧脚本兼容。若将来需要更细粒度服务 API，另立工作包并用测试证明必要性。

### 导航与命令

主菜单按已有能力分组：

| 分组 | 首版候选动作 | 对应实现边界 |
| --- | --- | --- |
| 项目与来源 | 选择项目、导入本地来源、Kakuyomu 采集/刷新、来源/版本检查、章节映射预览 | 仅提供现有脚本已支持且表单可明确构造的输入；不自动猜章节映射。 |
| 知识库 | 全书/单话知识候选抽取、知识审核工具、知识来源检查 | 候选与正式知识状态依旧受现有审核门禁约束。 |
| 翻译 | 选择项目与话目、预览、启动已有翻译编排 | 仅在现有配置、来源、知识和授权预检通过后运行。 |
| 审阅与发布 | 终审、有限返工/续跑、决策处理、合规发布 | 只调用现有脚本；不能由菜单选择跳过审核或强制发布。 |
| TM | 对齐、嵌入重建、审核快照、来源核验 | 显示其读写对象与前置授权；不给出自动覆盖旧数据的快捷路径。 |
| EPUB | EPUB candidate 构建及本地结构检查 | 标记为 candidate；不声称已完成发行或阅读器验收。 |
| 配置与诊断 | API 池配置、依赖/路径/映射状态、帮助 | 配置沿用现有 API 池与凭据机制，不显示 Key。 |

首版 slash 命令为 `/help`、`/menu`、`/status`、`/project`、`/api`、`/source`、`/knowledge`、`/translate`、`/review`、`/publish`、`/tm`、`/epub`、`/quit`。命令不要求用户传递冗长参数；命令进入对应菜单/表单。只注册已经接入的动作；尚未接入的子功能显示为不可用并说明原因，或不显示。禁止将任意命令行文本转交 shell。

| 命令 | 交互动作与现有后端候选 |
| --- | --- |
| `/help`、`/menu`、`/quit` | TUI 自身的帮助、导航和退出，不启动业务脚本。 |
| `/status` | TUI 组合只读诊断；按所选项目调用 `validate_source_manifest.py`、`validate_source_editions.py`、`validate_knowledge_provenance.py`、`validate_tm_provenance.py` 等适用检查。运行前确认各检查所需路径，不扫描或输出正文。 |
| `/project` | TUI 会话级项目选择器；不对应现有项目注册表，首版不持久化选择。 |
| `/api` | `configure_api_pool.py`；持久配置或“配置并立即执行”走该脚本既有流程。 |
| `/source` | 表单选择 `ingest_local_sources.py`、`ingest_kakuyomu_pages.py`、`validate_source_manifest.py`、`validate_source_editions.py` 或 `run_kakuyomu_workflow.py --plan-only` 等已有入口；采集/写入前展示来源和目标。 |
| `/knowledge` | `auto_extract_knowledge.py`、`review_knowledge_candidates.py`、`apply_knowledge_review.py`、`apply_story_summary_review.py`、`validate_knowledge_provenance.py`；抽取/审核预算预检、候选生成、Provider 审核、人工回执发布和只读核验必须作为不同动作展示。 |
| `/translate` | `run_kakuyomu_workflow.py` 的现有项目/来源编排；表单收集项目和工作范围，保留来源、知识、Provider 与发布前置门禁。 |
| `/review` | `review_translation_candidate.py`、`run_ai_translation_workflow.py` 和对应准备/决策工具；根据用户选择区分单轮审阅、返工续跑和仲裁。 |
| `/publish` | `publish_reviewed_run.py`、`publish_reviewed_translation.py`；仅显示已有审核状态与发布器允许的目标，不提供跳过门禁选项。 |
| `/tm` | `align_chapters.py`、`rebuild_tm_embeddings.py`、`apply_tm_review.py`、`validate_tm_provenance.py`；按只读检查、候选生成、审核发布区分副作用。 |
| `/epub` | `build_epub_candidate.py`；显式选择输入 catalog 和输出根，结果标为 candidate。 |

表中为规划接入映射，不表示这些动作已能由新界面触发。阶段 0 必须逐项核实实际参数、输出和副作用；脚本变更后同步更新命令表和相应用例。

### 运行状态与失败处理

交互状态限定为：`主菜单 -> 功能表单 -> 执行前摘要/确认 -> 运行中 -> 成功/失败/已取消 -> 主菜单`。

- 输入缺失或校验失败：留在表单，说明字段和修正方式，不启动子进程。
- 用户取消：返回上一级或主菜单，状态为已取消，不报告成功或失败。
- 子进程返回非零：显示脚本名称、退出码和经过脱敏的简短错误摘要；保留原脚本自身诊断，不自动重试。
- Ctrl+C：将中断交给当前子进程/工作流处理；恢复终端和菜单状态。不得声称已回滚已经完成的文件写入；可恢复性以现有业务工作流的记录为准。
- TUI 异常或不支持交互终端：提供逐行文本菜单/帮助模式；不在非 TTY 环境强行启用全屏渲染。
- 不做后台并发、跨会话续跑或通用任务状态数据库。长任务的持久状态由现有脚本管理。

## 配置、安全与可访问性

- 用户可在当前会话选择一个项目并复用于后续表单；首版不保存最近项目路径、不扫描或输出项目正文，也不新建项目注册表。
- API 需要既有已保存配置时调用 `configure_api_pool.py` 的加载路径。对临时配置，提供“配置并立即执行”路径，使配置和目标工作流在同一子进程中完成；退出后临时 Key 不在父进程 UI 中保留。
- API Key 继续交给现有隐藏输入和 Windows Credential Manager 机制；TUI 不读取、缓存、回显、记录或加入命令历史。Linux 凭据持久化能力不由 CI 覆盖，不能承诺。
- 每个会触发网络、Provider 请求、知识/译文写入或正式发布的动作，在启动前显示目标项目、输出位置、数据类别、Provider/回退范围以及费用（可计算时；否则标“未知”），明确请求确认。拒绝确认不得调用后端。
- 不改变当前授权默认值或错误处理；不以 UI 确认替代 Provider 的逐类别授权，也不把配置存在解释为端点可用。
- UI 文本和命令参数不写入原文/译文日志；不将子进程完整 transcript 保存到新文件。界面只显示脚本已提供的进度和结果。
- 菜单可全程键盘操作，方向键选择、Enter 确认、Esc 返回；颜色非必需，中文和窄终端有可读降级。提供无全屏的逐行模式，并确保 Ctrl+C 后终端输入回显恢复。

## 实施路线

### 阶段 0：入口盘点与终端依赖验证

- **目标**：确认统一界面的命令契约和平台可行性。
- **任务**：为每个候选脚本记录必需参数、风险/副作用、TTY 需求、已有错误码；验证候选终端库在 Windows/Ubuntu 与 Python 3.14 下的方向键、中文、Ctrl+C、子进程终端交接和恢复。
- **依赖**：本计划文档；不依赖真实 Provider 或项目书籍数据。
- **交付物**：命令注册表草案、支持/不支持动作清单、终端依赖验证记录。
- **验收**：所有拟进入首版的菜单项都有脚本映射、参数来源和操作风险说明；选择的 UI 库通过上述平台验证。先试 `prompt_toolkit`；未通过时再验证 Textual。两者均不通过则停止 UI 依赖接入并记录阻塞，不改用无法满足方向键需求的实现冒充完成。
- **风险与回退**：依赖兼容性或终端差异不明确时，保留现有脚本入口，不开始全功能接入。

### 阶段 1：统一启动器与导航骨架

- **目标**：建立单一启动入口和持续交互会话。
- **任务**：增加 `run_translator.py`、会话状态、主菜单、方向键导航、slash 命令解析、帮助/退出、文本回退；保证菜单项与命令别名共享处理路径。
- **依赖**：阶段 0 通过。
- **交付物**：可运行的交互骨架及命令表。
- **验收**：启动器无参数可进入并持续显示菜单；已注册命令和菜单入口行为一致；未知命令展示帮助；取消或异常可返回主菜单；`--help` 不进入 TUI；现有脚本行为未改。
- **风险与回退**：保留旧脚本独立可用；若全屏模式不可用，回退到逐行模式。

### 阶段 2：表单、项目上下文与受控本地适配器

- **目标**：让用户可通过交互表单安全选择项目并执行只读操作。
- **任务**：实现会话级项目上下文、字段校验与参数预览；接入依赖/配置诊断、来源清单/版本校验、`--plan-only` 映射预览和经单独确认的 create-only 翻译计划/审核模板/摘要审批回执；实现统一子进程启动、退出码和错误展示。
- **依赖**：阶段 1。
- **交付物**：参数表单框架、适配器接口和第一批只读动作。
- **验收**：传给子进程的是 argv 列表而非 shell 字符串；正确处理有空格/Unicode 的路径；写动作各自有目标路径、读取/副作用摘要和确认，已有输出不被覆盖，失败后不报告成功；待审模板保持 pending，审批必须绑定当前计划摘要；测试断言诊断输出不含书籍正文、密钥或完整请求头。
- **风险与回退**：脚本参数无法无歧义生成时，动作保持未接入，不能猜路径或映射。

### 阶段 3：API 配置与来源/知识/翻译动作

- **目标**：通过统一界面执行现有配置和主要工作流。
- **任务**：适配 API 池配置向导、来源采集、知识候选/审核和翻译；在表单中收集项目 URL/目录、目标范围等必需参数；执行前展示权限、授权类别、Provider 和输出影响。
- **依赖**：阶段 2；各业务操作继续依赖其原有门禁。
- **交付物**：配置与核心工作流菜单动作。
- **验收**：密钥使用现有隐藏输入，不进入父 TUI/历史/日志；拒绝授权或最终确认时零子进程启动；“配置并立即执行”能在同一子进程完成配置与目标工作流；缺失知识、配置或授权时保留后端 fail-closed 行为。
- **风险与回退**：不改业务脚本的门禁；适配问题可单项关闭，不影响其他动作。

### 阶段 4：审阅发布、TM/EPUB 与完整验收

- **目标**：覆盖剩余适用脚本并验证完整交互生命周期。
- **任务**：接入审阅/返工/发布、TM 与 EPUB candidate；补齐操作摘要、取消/失败恢复、帮助和用户指南。
- **依赖**：阶段 3。
- **交付物**：首版功能目录、统一 CLI/TUI 用户指南和验收记录。
- **验收**：Windows/Ubuntu Python 3.14 CI 覆盖命令注册/解析、菜单导航、表单、argv、安全退出码、取消和终端恢复；mock E2E 从统一启动器选择一个工作流并返回菜单；Windows 终端人工验收方向键、中文、长任务、取消、错误和再次执行。实际 Provider、语义翻译质量和部署须分开验收。
- **风险与回退**：统一入口故障时继续使用原脚本；新 UI 可以停止发布而不影响已有工作流。

## 测试与发布验收

- **单元测试**：命令别名唯一性、菜单/命令共用路由、命令解析、字段校验、状态转移、确认拒绝、错误分类和脱敏。
- **适配器测试**：`sys.executable`、固定脚本路径、argv、工作目录和环境传递正确；路径含空格/Unicode；非零退出码不丢失；不使用 shell。
- **交互集成测试**：菜单与 slash 命令进入相同动作；成功、取消、参数错误、子进程失败、Ctrl+C 后恢复；配置向导 Key 不进入父进程日志或历史。
- **跨平台测试**：沿用 `.github/workflows/tests.yml` 的 Ubuntu/Windows Python 3.14 矩阵；新增依赖必须能在干净 CI 环境安装。现有 `scripts/run_unit_tests.py` 和 `tests/run_tests.py` 继续运行。
- **人工验收**：至少在目标 Windows 终端验证方向键、中文输入/显示、终端恢复、窄窗口、TUI 暂停并运行子进程，以及重新回到常驻菜单。
- **通过边界**：mock 验证只证明本地路由和脚本边界；不证明真实 API、Provider 计费、内容审核行为、翻译质量或部署就绪。

## 风险与缓解

| 风险 | 影响 | 缓解与失败处理 |
| --- | --- | --- |
| 终端库在目标平台、Python 3.14 或终端仿真器行为不同 | 菜单无法操作或退出后终端状态损坏 | 阶段 0 先做跨平台 spike；提供逐行回退；不通过则保持旧入口并暂停依赖接入。 |
| UI 与后端规则重复实现 | 授权、审核或路径限制出现旁路 | UI 只做输入整理与展示，强制规则继续留在现有业务层；增加拒绝路径回归。 |
| 多脚本全屏/输入冲突 | 密码提示、进度或方向键失效 | 子进程运行前暂停 TUI 绘制并继承终端；API Key 继续由现有隐藏提示收集；逐项测试 Ctrl+C 与恢复。 |
| 子进程部分完成后失败 | 用户误以为操作已回滚 | 保留子进程退出码和业务 run 状态；显示“已失败/可能有部分持久结果”，引导使用对应现有恢复/审计工具，不自动重试。 |
| 误选项目或误触发外发/发布 | 错误目录写入、数据外发或费用 | 项目选择与运行前摘要；高风险动作要求二次确认；拒绝操作默认安全；不默认选择书籍或扩大授权。 |
| 功能入口过多导致首版膨胀 | 延期且难以维护 | 按阶段增量接入；每个动作必须有明确脚本、表单、风险和测试，否则标为未接入。 |

## 待确认与限制

- **未知**：除当前 Windows 环境外，其他本地部署环境及产品支持范围。CI 的 Ubuntu runner 是测试证据，不自动构成 Linux 产品承诺。
- **未验证**：候选 TUI 库在干净 Windows/Ubuntu Python 3.14 环境中的安装、终端和子进程交互表现；阶段 0 验证。
- **未知**：Linux 上是否已有可复用的持久凭据后端。首版不新增凭据存储或假设可跨平台持久化。
- **默认决定**：首版不记忆跨会话项目路径；如后续需要，再以独立决策评估隐私和配置位置。
- **默认决定**：单用户、本地、单项目上下文、前台顺序任务；不支持并发后台任务和跨会话恢复。
- 若阶段 0 发现脚本的参数/副作用与本文假设不符，应先更新命令注册表和本计划，再接入对应菜单项；不得以统一界面名义改变既有业务行为。

## 文档关系

- 当前技术结构、脚本职责与数据边界以[架构与边界](architecture.md)为准。
- 当前操作命令、环境与测试入口以[开发与验证](development.md)为准。
- 项目阶段状态和验收进度以[路线图](roadmap.md)为准。
- 本文只定义统一本地交互层的目标和实施工作包，不取代上述权威文档，也不证明任何阶段已经完成。
