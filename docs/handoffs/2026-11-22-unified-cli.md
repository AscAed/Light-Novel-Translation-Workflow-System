# 统一 CLI 检查点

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
2. 继续统一 CLI：来源/edition、翻译计划审批材料、逐话审核表准备、人工审核结论录入和现有单话 create-only 发布器、K5 预算预检、知识/TM provenance 检查及会话内 `/project` 上下文已接入。AI reviewer/rework 和 Provider 翻译仍需授权、预算与数据政策门槛；路径上下文仅保留到本进程退出，不写跨会话设置。
3. K5 需要配置所有者提供与模型匹配的 tokenizer 路径/来源、context/output/message/safety/call 上限和费用预算，并在本机确认活动 route 与 allowlist；这些非秘密输入齐备后运行 `scripts/plan_knowledge_extraction.py`。目前没有 bundle-bound reviewed 全书知识或正式翻译 run。
4. 真实 Provider 试点仍需配置所有者核验实际 endpoint 身份、账号授权、模型兼容与预算；使用公网 HTTP 时必须逐 endpoint 显式同意并接受明文传输风险。没有这些当前证据前只做本地/合成工作。
5. 对 Windows 窄终端、Esc/Ctrl+C、长任务、子进程结束和终端恢复做人验收；有 hosted runner 时再验证 Ubuntu Python 3.14。

执行入口：`.\.venv\Scripts\python.exe run_translator.py`；逐行回退：`.\.venv\Scripts\python.exe run_translator.py --line-mode`；帮助：`.\.venv\Scripts\python.exe run_translator.py --help`。
