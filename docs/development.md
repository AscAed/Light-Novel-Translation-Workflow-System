# 开发与验证

开发环境、命令和可复现验证以本页为准。CI 定义见 `.github/workflows/tests.yml`；阶段或作品数据状态见[项目现状](project-status.md)和[路线图](roadmap.md)。

## 环境

- 支持矩阵：仓库 CI 当前配置 Windows/Ubuntu 与 Python 3.14。
- 当前本机验证环境：Windows、Python 3.14.7、项目 `.venv`。
- 直接依赖：`requirements.txt`。项目没有 lock 文件；其中多项依赖未设版本上限，跨时间安装不保证得到相同解析结果。
- Serena 恢复验证脚本通过 `scripts/serena_recovery_prepare_home.py` 直接使用 PyYAML；该包在 `requirements.txt` 中显式声明，不依赖其他包的传递安装。
- Windows 的 Linux 条件依赖 `keyring` 不适用；它未安装不表示 Windows 环境不完整。

新建环境：

```powershell
py -3.14 -m venv .venv
```

依赖安装访问外网时，按仓库代理约定在同一个 PowerShell 进程中设置代理后运行：

```powershell
$env:HTTP_PROXY = 'http://127.0.0.1:7897'
$env:HTTPS_PROXY = 'http://127.0.0.1:7897'
$env:ALL_PROXY = 'socks5://127.0.0.1:7897'
$env:NO_PROXY = 'localhost,127.0.0.1,::1,192.168.0.0/16,10.0.0.0/8,.gitee.com'
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

不要把用户 profile、API Key 或 `.env` 内容放进命令记录、测试输出或 Git。

## 常用命令

```powershell
# 检查依赖元数据与 CLI 入口
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe run_translator.py --help

# 全量单元测试，不含依赖 mock server 的 E2E 模块
.\.venv\Scripts\python.exe scripts\run_unit_tests.py

# 启动 loopback mock server 并运行 E2E
.\.venv\Scripts\python.exe tests\run_tests.py

# 变更复核
git diff --check
```

`tests/test_e2e.py` 需要 runner 创建本机 mock server；不要直接把该模块当作自包含测试。测试日志中的负向响应和故障注入不代表测试失败，最终以 unittest 汇总及进程退出码为准。

## 2026-12-10 项目自检

- `静态检查` 9 个受影响生产 Python 文件 `py_compile` 通过；当前 `.venv` 的 `pip check` 返回 `No broken requirements found.`；20 份 Markdown 的 262 个本地链接目标存在；`git diff --check` 通过。没有新增或运行测试。
- `实现` `api_l2_evaluation.py` 对 JSON 浮点数和非标准常量执行有限值校验；`scripts/configure_api_pool.py --probe-saved` 在发送前展示目标 origin，不显示凭据或 URL 路径。
- `环境` 本仓库仍是本地 Python CLI；CI 配置为 Windows/Ubuntu、Python 3.14。当前未发现打包或生产部署清单；requirements 无锁文件且有未限定版本的直接依赖。本轮不升级依赖或推断部署已就绪。
- `边界` 未调用 Provider、未运行本地模型、未读取作品正文/译文、API profile 或凭据；未执行发布或部署。真实 route 状态、类别授权与 API L2 资格仍未验证。

## 2026-12-07 自检验证

- `依赖` 当前 Windows 环境 `pip check` 通过。已检查版本：`aiohttp 3.14.5`、`google-genai 3.7.0`、`numpy 2.5.5`、`openai 3.50.0`、`tokenizers 0.23.3`、`prompt_toolkit 3.0.53`、`hf-xet 1.8.0`。
- `平台` `keyring` 按 `sys_platform == "linux"` 条件安装，本次 Windows 环境未安装；Linux 条件依赖未在本机核验。
- `范围` 本轮不调用真实 Provider，不读取作品正文，不运行部署或线上服务。
- `单元测试` `scripts/run_unit_tests.py`：1,811 项，11 项跳过，0 失败，退出码 0。
- `E2E` `tests/run_tests.py`：7 项 loopback mock 测试通过，退出码 0，用时 236.547 秒。负向场景会打印子进程失败输出；测试断言其非零退出、阻止部分译文落盘等预期结果。
- `PR #71 review 回归`：82 项 API 协议、metadata 翻译和知识审核定向测试通过；新增覆盖分块 HTTP 响应、无 `close` 协议适配器、关闭异常保留原始错误、超预算 glossary 证据分片及恢复。
- `定向测试` `tests.test_story_summary_review` 29 项通过；`tests.test_translation_plan_content_review` 8 项、1 项跳过；`tests.test_recover_legacy_synthesis_checkpoint` 10 项、1 项跳过。跳过项由当前 Windows 符号链接能力限制。
- `静态检查` 初始自检的 44 个变更 Python 文件编译通过；本轮 PR review 影响的源码与测试文件编译通过；`pip check`、`run_translator.py --help`、`git diff --check` 通过。
- `文档` 初始自检记录的 Markdown 本地链接检查覆盖 482 个文件、1,426 个链接。PR review 跟进另检查 Git 已跟踪的 114 个 Markdown 文件、1,425 个本地链接，0 个失效目标；未扫描项目作品数据目录。
- 发现、修复和验证边界汇总于[2026-12-07 项目自检](audits/2026-12-07-project-self-check.md)。

## 2026-12-08 本地来源适配验证

- `定向测试` `.venv\Scripts\python.exe -m unittest tests.test_source_catalog tests.test_local_source_ingestion_cli tests.test_source_editions tests.test_book_bundles -v`：最终 64 项通过。新增 local frozen-catalog 变更拒绝回归在完整单测之后单独加入并通过。
- `本地导入` `scripts\ingest_local_sources.py` 从显式 local v2 catalog 导入 4/4 话目；新归档保留原始 catalog 字节及 SHA-256。旧 catalog 和 `SourceArchive-v2` 未覆盖。
- `双版本` 使用现有 `scripts\materialize_source_markdown.py` 物化 4 个 `normalized_source`；`scripts\export_source_editions.py` 生成 2 章/4 话 AI、人读版本；`scripts\validate_source_editions.py` 返回 `verified`。
- `Bundle` `scripts\export_book_bundles.py` 返回 `complete`；直接调用 `load_verified_ai_book_bundle` 返回 `verified`、`source_type=local`、4 话。
- `来源摘要` `scripts\validate_source_manifest.py --root projects\synthetic-lantern\SourceArchive-v3 --manifest source_manifest.json`：13/13 文件摘要通过。样本及派生产物在 Git 忽略区。
- `边界` 上述只证明本地契约、文件摘要和 verified loader；未调用 Provider，未运行真实翻译、人工双语验收或发布流程。
- `完整单元测试` `scripts\run_unit_tests.py`：运行时收集 1,822 项，11 项跳过；1,809 项通过，2 项在 Windows Credential Manager 合成凭据往返测试中因写入错误码 1312 报错。该次运行早于上条新增的 1 个 local stale 回归；未读取或修改凭据配置。
- `E2E` `tests\run_tests.py`：7 项 loopback mock 测试通过，退出码 0，用时 245.860 秒。负向用例会打印被测流水线的失败堆栈；runner 最终断言通过。
- `E2E 范围` `tests.test_e2e.E2ETestSuite.test_local_source_archive_flows_through_versioned_mock_translation` 覆盖 local v1 导入、normalized 物化和手工 `CHAPTER_MAP` 的 mock 翻译；不覆盖本轮新增的 local v2 bundle-backed plan/approval 入口。
- `静态检查` 本轮变更的 Python 源码和测试 `py_compile` 通过；`git diff --check` 通过；8 个更新的 Markdown 文件中 71 个本地链接目标均存在。
- `依赖` `.venv\Scripts\python.exe -m pip check`：No broken requirements found.

## 2026-12-09 local bundle 翻译计划入口

- `实现` `local_bundle_translation_plan.py` 从 verified local bundle 派生章节映射并绑定 bundle 身份；`translator_cli.py` 暴露 `local-bundle-translation-plan` plan-only 入口。现有 review/approval 在创建或验证时复核 bundle 与 edition lineage。
- `定向测试` `.venv\Scripts\python.exe -m unittest tests.test_book_bundles tests.test_translation_plan_approval tests.test_translator_cli`：202 项通过，1 项因 Windows 无法创建符号链接而跳过。
- `local v2 负向回归` 覆盖当前 manifest 绑定的 raw source 正文改变、AI bundle 缺少 catalog episode、AI 派生 edition 文件过期；三项均确认 loader 拒绝。另有 stale plan/review 和 CLI 入口测试通过。
- `E2E` `.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_local_v2_verified_bundle_plan_approval_flows_through_mock_translation`：1 项通过，4 次 HTTP 请求均发往本机 loopback mock，退出码 0。此结果不代表真实模型或交互 `translation-run` 已验证。
- `2026-12-09 CLI 执行接线` `local-bundle-translation-run` 接收计划路径；当会话上下文指向 bundle-backed 计划时，`translation-run` 也转入该执行器。CLI 先运行 local `--plan-only` freshness 检查、验证完整 review 和审批回执、展示外发范围并要求单独输入 `yes`，之后才加载保存的 profile 和启动 Provider runner。runner 执行时再次核验 catalog、verified bundle 摘要、重建计划摘要及既有知识/run/freshness 门禁。
- `CLI 定向回归` 已批准计划预检、stale plan 拒绝、取消确认不加载 profile/不启动 Provider、菜单分发共 4 项通过。调用使用 mock process runner；未验证 Windows 完整 TTY 操作。
- `兼容与执行回归` `.venv\Scripts\python.exe -m unittest tests.test_book_bundles tests.test_translation_plan_approval tests.test_translator_cli tests.test_kakuyomu_workflow`：223 项通过、1 项因 Windows 符号链接权限跳过。覆盖 local bundle episode scope、scope-bound resume 及 Kakuyomu workflow。
- `静态与文档检查` local runner/CLI/计划模块及相关测试 `py_compile` 通过，`git diff --check` 通过；本轮更新的 6 个 Markdown 文件中本地链接目标 0 个失效。
- `初版 E2E` runner 使用合成 pipeline，直接调用 `TranslationPipeline` 的 loopback 翻译另行验证。当前回归已把两段接通，见[选话执行续验](#2026-12-09-local-bundle-选话执行续验)。
- `Windows TTY smoke` `.venv\Scripts\python.exe run_translator.py --line-mode`：交互菜单进入 local bundle 执行入口，对 4 话计划选择 `ep01,ep02`，临时 synthetic review/receipt/config 通过本地预检，摘要显示 2/4 话；输入 `no` 后 CLI 明确报告取消且 Provider 未被调用，返回菜单并退出。此项验证范围选择、提示顺序、TTY 输入和取消门禁；临时 review 的 synthetic pass 值不代表实际内容审核或有效审批。
- `当时记录的缺口` 确认后 TTY 执行和真实 Provider 待验证；当时 L2 设计尚待批准。负责人随后于 2026-12-09 批准本地 AI 首审设计，并接入拒绝屏障；分类器、合格 L2 reviewer、日中质量、ruby、旁点、标题、换行及目标阅读器呈现仍未验收，低置信或无法自动检查项按设计升级人工。
- `TTY harness 边界` 仓库现有 `tests/run_windows_temporary_api_translation_tui_smoke.py` 仍只驱动通用 `/translation-run`，不覆盖 local bundle prompts。本次以行模式交互终端手工完成了 local 专用提示路径；所用计划位于忽略区，config 为空、review/receipt 是临时 synthetic fixture，且在 Provider 确认处取消。没有新增自动化 TTY harness。
- `试点前置` 当前忽略区 `synthetic-lantern/Knowledge/` 不存在；runner 要求与完整 bundle 绑定的已审核全书 summary，并启用 reviewed chapter knowledge/glossary 门禁。缺失时返回 `full_book_knowledge_required`；mock E2E 有拒绝回归。当前 profile 只完成了本地非秘密诊断，provider/tokenizer/授权/价格仍未验证。
- `当前 bundle 校验` `.venv\Scripts\python.exe scripts\validate_source_editions.py --source-root projects\synthetic-lantern\SourceArchive-v3 --catalog catalog.json --human-root projects\synthetic-lantern\HumanEdition-v3 --ai-root projects\synthetic-lantern\RAWs_AI-v3`：`verified`，4 话；catalog、human index、AI index 摘要见[AI 辅助审阅记录](local-source-bundle-plan.md#2026-12-09-ai-辅助材料审阅)。
- `材料与配置审阅` AI 本地阅读四话原文和双版本产物，并查看 reviewer-only 指南；因审阅者接触参考答案，此项是探索性检查而非盲审。结构与格式观察及待人工核对点见[local bundle 方案](local-source-bundle-plan.md#2026-12-09-ai-辅助材料审阅)。本地 API pool diagnostics 只读非秘密 route/capability/tokenizer 元数据，无网络请求；不能验证凭据、接收方、授权效力、模型身份、连通性、配额或价格。JOJO profile 来源日期 2026-12-12 晚于本记录日期，需配置所有者核实。未调用 Provider。
- `用户决定` 金额预算上限暂不设置；此前两次 JYQF 调用对账不属于当前任务。其他按次/token、安全、来源和 review 门禁不因此改变。
- `2026-12-09 离线知识预算预检` 本地只读计划经显式 approximate tokenizer opt-in 后完成：verified bundle 4 话/169 段，输入 7,175 字符、29,895 estimated tokens、1 个 extraction batch、最低 1 次 Provider call；返回 `provider_calls_made=0`、`files_written=0`、`source_text_included=false`。未提供价格，费用估值为 null/未知。预检输入与限制见[local bundle 方案](local-source-bundle-plan.md#试点操作边界与待确认)；不代表服务端 token 计数、上下文能力、实际价格、授权或抽取质量。

## 配置与数据

- API profile、授权和 route 设置见[模型与 API 配置](model-provider-configuration-plan.md)及 `.env.example`。
- Provider 请求需要明确的数据类别授权；测试里的随机 key 仅用于本机 mock。
- 作品数据位于本地项目目录。改变来源、episode 或 review artifact 前先核对哈希与 lineage，避免用旧回执覆盖新数据。
- 历史验证记录保存在[历史文档区](history/README.md)，其依赖版本和测试数量只代表各自记录日期。

## 2026-12-09 全量回归续验

- `单元测试（首次运行）` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,834 项运行，1,821 项通过、11 项跳过、2 项 Windows Credential Manager 合成凭据写入/往返用例因错误码 1312 报错，退出码 1。
- `凭据定向复核` 经批准在沙箱外重跑上述两个合成凭据用例：2 项通过。随后在同一受控沙箱外环境完整重跑 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,834 项运行，1,823 项通过、11 项跳过、0 失败，耗时 206.298 秒，退出码 0。对比支持首轮 1312 由受限执行会话导致、不是本轮可复现的存取缺陷；未读取真实凭据，测试只写入并清理随机合成项。
- `E2E` `.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback mock 测试通过，248.932 秒，退出码 0。runner 创建本机 mock server；负向故障注入会打印被测子进程失败输出，最终 unittest 汇总为 `OK`。
- `静态检查` `.venv\Scripts\python.exe -m pip check` 返回 `No broken requirements found.`；`run_translator.py --help` 正常；local bundle 源码及对应测试文件经 `py_compile` 通过。最终差异涉及的 17 份 Markdown 共检查 209 个本地文件链接目标，0 个失效；`git diff --check` 通过。
- `边界` 本次没有调用真实 Provider，也没有验证真实 API 凭据、模型服务或译文质量。此前 local v2 专项 E2E 仍作为单独证据记录。

## 2026-12-09 local bundle 选话执行续验

- 在 `tests.test_pipeline_contracts.TestProviderRouting.test_project_pipeline_binds_reviewed_summary_to_full_map_for_selected_chapter` 中复现全书摘要复验只收到选中话目的问题。修正 `TranslationPipeline` 后重跑同一用例通过。它以完整 verified source map 核验全书摘要，并核对本次选择与对应来源的文件、版本和派生版摘要。
- `.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_local_v2_verified_bundle_plan_approval_flows_through_mock_translation` 通过。两话合成计划在缺摘要时被拒绝。提供绑定 bundle 的合成知识后，runner 调用真实流水线，四次请求均由本机 mock 响应，仅所选一话写入草稿和 TM。恢复命中同一份 run manifest，未重新调用流水线。
- `.venv\Scripts\python.exe -m pip check`、`run_translator.py --help` 及 `-m py_compile pipeline.py tests/test_pipeline_contracts.py tests/test_e2e.py` 通过。按本页前述 `validate_source_editions.py` 命令复验试点双版本为 `verified`、4 话，三份索引摘要与先前记录一致。已核实试点计划存在，`Knowledge/` 不存在。
- `scripts/run_kakuyomu_workflow.py --local-bundle-plan <当前试点计划> --plan-only` 配合计划中记录的两端根路径重建同一份计划。四话均纳入预检，状态为 `ready_for_review`，计划 SHA-256 与保存值一致。
- `.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 1,834 项，1,823 通过、11 跳过、0 失败，耗时 233.248 秒。`.venv\Scripts\python.exe tests\run_tests.py` 的 8 项 loopback E2E 全部通过，耗时 288.326 秒。两项命令均以退出码 0 结束。确认后 TTY 实测、真实 Provider 请求和独立质量验收仍待进行。

## 2026-12-09 项目自检续验

- `缺失计划回归` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli.TranslatorCliTests.test_translation_execution_refuses_missing_saved_plan_without_fallback -v`：1 项通过。会话已绑定的计划文件缺失时，CLI 明确拒绝且不调用通用 runner 或 local executor。
- `全量单测` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：复跑收集 1,835 项，1,824 项通过、11 项跳过、0 失败，211.856 秒，退出码 0。首轮整套执行遇到 Gemini Decision loopback 用例的连接重置；该用例单独复跑通过，随后全套复跑通过。首轮瞬时错误未能复现，不能据此断言根因。
- `loopback E2E` `.venv\Scripts\python.exe tests\run_tests.py`：8 项通过，241.481 秒，退出码 0。使用仓库 runner 启动的本机 mock server；未调用真实 Provider。
- `依赖` `.venv\Scripts\python.exe -m pip check` 返回 `No broken requirements found.`。通过 `uvx --from pip-audit pip-audit --path .venv\Lib\site-packages` 扫描当前环境，结果 `No known vulnerabilities found`。该工具运行于临时 `uvx` 环境，不修改项目依赖。
- `版本维护` 经 Clash 代理访问 PyPI 后，索引报告 `google-genai` 3.7.0 可更新至 3.8.0、`openai` 3.50.0 可更新至 3.66.0；当前 `requirements.txt` 未锁定全部直接依赖。未升级这些 SDK：本轮没有发现已知漏洞或兼容故障，更新后 Provider 运行仍需独立兼容验证。
- `静态与文档` `run_translator.py --help`、所有变更 Python 文件 `py_compile`、`git diff --check` 均通过；18 份变更 Markdown 检查 227 个相对目标，0 个缺失。`.ai/PLAN.md` 的任务状态词已统一为项目允许的标签。
- `边界` 本轮未读取作品正文、译文、profile 或凭据；未调用 Provider、执行发布或部署。全量测试通过不等于真实作品语义、安全门禁或生产部署通过，详见[2026-12-09 项目自检](audits/2026-12-09-project-self-check.md)。

## 2026-12-09 local bundle 来源回归复验

- `定向测试` `.venv\Scripts\python.exe -m unittest tests.test_source_catalog tests.test_local_source_ingestion_cli tests.test_source_editions tests.test_book_bundles -v`：69 项通过，40.778 秒，退出码 0。覆盖 local v2 catalog、来源正文变更、缺失 catalog episode、过期 AI 派生产物、解析后 catalog 变化、来源历史 freshness、manifest 篡改及 stale bundle review 拒绝。
- `bundle 集成用例` 知识抽取/审核/发布路径用例使用 `AsyncMock` 客户端、synthetic route 与 `provider.invalid` 地址；API key 读取和外部 client 构造均被替换，本次没有真实 Provider 请求。
- `当前双版本校验` `.venv\Scripts\python.exe scripts\validate_source_editions.py --source-root projects\synthetic-lantern\SourceArchive-v3 --catalog catalog.json --human-root projects\synthetic-lantern\HumanEdition-v3 --ai-root projects\synthetic-lantern\RAWs_AI-v3`：`verified`，4 话；catalog、human index、AI index 摘要与[本地来源方案记录](local-source-bundle-plan.md#2026-12-09-ai-辅助材料审阅)一致。
- `当前来源 manifest` `.venv\Scripts\python.exe scripts\validate_source_manifest.py --root projects\synthetic-lantern\SourceArchive-v3 --manifest source_manifest.json`：13/13 文件摘要通过。
- `边界` 这些测试和验证确认来源/派生产物身份及拒绝回归；不验证日语自然度、中文译文质量、目标阅读器呈现、内容安全许可或真实 Provider 能力。此处记录当时的 L2 状态；当日本地 AI 设计曾获批准，之后路线已切换为 API-only。当前拒绝屏障不等于 API 发送许可或 API L2 资格。

## 历史记录：2026-12-09 授权、依赖与本地 AI 评审设计续验

本节记录 API-only 决策前的状态；其中本地 AI 设计获批与待实现项不表示当前路线。

- `Decision 授权` 复核发现 `tm_decision_trial.execute_trial` 原本只在环境中没有 Decision key 时调用 `require_provider_data_authorized`；直接带 key 的 binding 会跳过该检查。生产 binding 当前以 `include_credential=False` 加载，因此未证实正常 CLI 路径存在凭据来源绕过；仍将授权检查移到取凭据分支之前，令所有凭据来源共用门禁。回归把合成 key 与缺失 grant 组合，确认在写 intent、调用 rerank 或取 profile credential 前拒绝。
- `依赖` `scripts/serena_recovery_prepare_home.py` 直接 `import yaml`，且由 Serena 恢复脚本实际调用；此前 PyYAML 仅通过传递依赖提供。现已在 `requirements.txt` 显式声明 `PyYAML>=6.0.2,<7`。以合成 Serena 配置执行该 helper，YAML 读取/写回通过；没有使用真实项目配置。
- `定向测试` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_trial -q`：26 项通过；新增缺 grant + 直接 key 的拒绝覆盖。
- `全量单测` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,835 项运行，1,824 通过、11 跳过、0 失败，207.576 秒，退出码 0。
- `静态检查` `.venv\Scripts\python.exe -m pip check`、变更 Python 文件 `py_compile` 与 `git diff --check` 通过。PyYAML 本机版本为 6.0.4。
- `设计审查` 独立只读 builder check 提出阈值、最终 payload 摘要、操作系统隔离、人工状态转换和 L2 模型资格五项关键问题；设计稿已补充这些前置条件及对应拒绝测试。安全/质量设计仍待负责人批准。
- `范围` 本续验没有重跑 loopback E2E；前序基线 8 项 E2E 不宣称覆盖本次 Decision 授权改动。没有读取作品正文、译文、ReviewerOnly、API profile 或凭据；没有调用真实 Provider、发布或部署。

## 历史记录：2026-12-09 内容安全拒绝屏障续验

以下验证记录对应当时获批的本地 AI 设计。负责人随后改为 API-only；测试结果仍证明所述代码和拒绝行为在当时通过验证，不代表当前路线已经接入 API gate。

- `当时设计状态` 负责人当时已批准本地 AI 分类与 AI-first 日中 L2 设计。该选择随后被 API-only 路线取代；拒绝屏障验证仍是代码历史证据，但本地分类器不再是当前待办。
- `定向回归` 安全门禁、Gemini embedding transport、RAG embedding transport 与 API pool 相关用例 35 项通过；另有 1 项确认安全拒绝不会触发 Gemini fallback。
- `全量单测` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,845 项运行，1,834 项通过、11 项跳过、0 失败，238.067 秒，退出码 0。首次全量执行发现测试用例清空环境变量会移除 synthetic 标记，并发现两个旧 SDK mock 断言未覆盖新 transport 参数；测试启动器和断言已更新后复跑通过。
- `loopback E2E` `.venv\Scripts\python.exe tests\run_tests.py`：8 项通过，248.802 秒，退出码 0。仓库 runner 创建本机 mock server；负向用例会打印预期的子进程失败堆栈，最终 unittest 汇总为 `OK`。不代表真实 Provider 可用或内容获准外发。
- `依赖与入口` `.venv\Scripts\python.exe -m pip check` 返回 `No broken requirements found.`；经临时 `uvx` 工具环境运行 `pip-audit --path .venv\Lib\site-packages`，未发现已知漏洞，未改写项目依赖。本机 `httpx2 2.18.0`、`openai 3.50.0`、`google-genai 3.7.0` 符合当前直接依赖范围；`run_translator.py --help` 正常。
- `静态与文档` 所有变更 Python 文件 `py_compile` 通过；本轮 15 份变更 Markdown 的本地相对链接目标均存在；`git diff --check` 通过。
- `范围` 未读取作品正文、译文、profile、ReviewerOnly 或凭据；未调用真实 Provider、发布或部署。本机 mock 和安全拒绝回归不构成语义分类、OS 隔离、L2 资格或真实质量验收。

## 2026-12-09 API 路线复验

- `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_pool_probe tests.test_outbound_content_safety tests.test_gemini_quality_calibration tests.test_gemini_quality_calibration_fixture tests.test_gemini_quality_calibration_export tests.test_local_safety_evaluation` 通过 71 项，耗时 26.104 秒。HTTP 记录来自 loopback mock；另见下方已完成的固定合成真实 API 探测。
- `生成探测菜单` 新增回归用真实发送门禁拦截合成外部 route，确认 UI 留在菜单、配置保持一致，并在建立 HTTP 传输前结束。修复前回归因 `ContentSafetyReviewRequired` 未捕获而失败。修复后 `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_pool_probe tests.test_outbound_content_safety tests.test_api_pool_diagnostics` 共 91 项通过，29.833 秒。
- `已有 API 实测` 在当前 PowerShell 进程设置 `127.0.0.1:7897` 代理后执行 `.venv\Scripts\python.exe scripts\configure_api_pool.py --probe-saved <API 标识>`，每次单独确认。对 `Gemini-3.6-Flash-JYQF-pg-Gemini-Free` 发起 5 次固定合成探测。16 token 上限的三次探测均报告 `invalid_response`，第三次细分为 `generation_protocol.output_limit`。128 token 上限仍截断，512 token 上限时客户端等待超时。对 `GPT-6.1-Terra-JOJOCode-GPT-Plus` 发起一次探测，已保存的 Responses 路径返回 HTTP 404。六次均退出 1。没有记录响应正文或用量，超时请求的服务端状态待核实。
- `最终定向复验` 同一条 API 探针、发送门禁和 profile 诊断命令通过 95 项，31.932 秒。固定应答不匹配返回失败，普通生成门禁继续阻断未经许可的请求。
- `最终全量单测` `.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 1,856 项，1,845 项通过、11 项跳过，202.254 秒，退出码 0。
- `local v2 复验` `.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_local_v2_verified_bundle_plan_approval_flows_through_mock_translation` 通过，12.022 秒，四次 HTTP 请求均由本机 mock 响应。
- `范围` 请求仅含固定合成提示及协议和模型字段。真实作品外发、API L2 资格、知识审核及发布验收未进行。
- `S3 夹具盘点（本次只读）` 当前 Gemini calibration fixtures 包含 development/held-out input packet、development 专用 key 和通用 `answer-key.json`；通用 key 包含仓库可见的 held-out 标签，key 的 `notice` 明示标签未经独立 reviewer 验证。`local_l2` fixtures 只有 development packet/key。不能据此计算 API reviewer 的确认性 held-out 指标或资格。

## 2026-12-09 API L2 S3a 本地评测器

- 新增 `api_l2_evaluation.py`，提供带 split tag 的 development packet case 无标签请求对象、结构化 reviewer result 校验及本地 development key 评分；新增 CLI `scripts/evaluate_api_l2_synthetic.py`。packet/key 必须各自标记为 development split。`translatorai.api-l2-reviewer-result.development.v1` 合同要求正式 reviewer 的 3 个 stage verdict、8 个 publication check verdict 和 optimization potential 字段。
- 请求构造只接收单个 source/candidate case，不接受答案键。评测器检查唯一 case ID、完整 stage/check verdict maps、optimization potential、registered dimension/severity、paragraph anchor 范围及重复 finding；评分报告分别呈现 severe/major/minor recall、positive/clean case 数、false-positive、abstention 和各 stage/check verdict 计数，不含案例正文，并固定声明 `qualification_claim_allowed: false`。verdict 计数是描述性统计，现有 key 没有 stage/check 金标，不能据此计算这些 verdict 的准确率。无某严重度金标时相应 recall 为 `null`；clean-case 假阳性率只以已完成审查的 clean case 为分母，clean case 的缺失和弃权另行计数；现有 key 只有 5 个 positive case 和 1 个 clean case，不能据此估计稳定误报率。
- CLI 要求 `--split development`；评分阶段会读取答案键，但请求构造与评分函数分离。未接 API SDK、凭据/profile、正式审核决策或发布路径；没有 API 请求。
- 当前 finding taxonomy coverage 不完整，六条 seed 标签未独立评审，stage/check verdict 没有金标，资格阈值未定义，且没有 API 输出；此实现仅是评分器开发验证，不是 API L2 qualification。项目初始严重度定义见[评测计划](translation-system-evaluation-plan.md#评分与通过门槛)，正式阈值仍须 development 校准并在 held-out 前冻结。
- Held-out 仍未隔离：Gemini calibration 通用答案键在仓库可见且未独立审核。本地 trial 的 freeze marker 可作状态机参考，但不证明答案键的独立保管或 OS 访问隔离；建议由独立保管人于仓库外留存金标，先冻结 development rubric/config，再将无标签 packet 交给评测运行，结果锁定后由单独 scorer 一次性读取 key。
- 验证：`.venv\Scripts\python.exe -m unittest tests.test_api_l2_evaluation -v`：10 项通过；覆盖完整 verdict map、无金标准确率声明及缺失 clean case 不降低假阳性率。`py_compile` 三个相关 Python 文件通过；`scripts\evaluate_api_l2_synthetic.py --help` 正常显示仅 `development` split。全量测试未运行。

## 2026-12-09 API taxonomy 决策与合成子进程回归

- 负责人选择 API L2 finding taxonomy 方案 B（独立版本化 taxonomy）。这是路线选择；taxonomy 的具体定义、severity、stage/check 映射、边界案例、development 标签独立审核及资格阈值仍待质量验收。生产 gate 未改，qualification claim 仍关闭。
- 首次跨模块 synthetic runner 回归 `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_translation_review_state tests.test_translation_review tests.test_ai_translation_workflow_cli tests.test_api_l2_evaluation` 收集 140 项：139 通过、1 跳过、1 error。唯一异常为 `test_unified_cli_records_finalizes_and_publishes_synthetic_review`：测试通过子进程运行 CLI，父进程 `builtins` synthetic marker 不会继承到子进程，CLI 因 fail-closed publication gate 未生成预期文件。
- 修正仅作用于该测试的 `run_child` helper：把 `TRANSLATORAI_TEST_ALLOW_SYNTHETIC_CONTENT=1` 传给测试子进程。隔离复跑该用例通过；随后同一四模块命令复跑 140 项，139 项通过、1 项因 Windows 环境能力跳过、0 失败，48.424 秒，退出码 0。生产 gate 未改。
- 静态验证：`py_compile` 覆盖 evaluator、CLI 和两份相关测试文件通过；`evaluate_api_l2_synthetic.py --help` 确认仅开放 development split；5 份当前活动文档检查 65 个相对 Markdown 链接目标，0 个失效；`git diff --check` 通过。未运行全量测试、未调用 API、未运行本地模型推理。
- taxonomy 草案阶段：新增 `docs/evaluation/api-l2-finding-taxonomy-v1-draft.md`，以现有评测计划 severity 定义和正式 reviewer stage/check 合同提出版本化 code、映射、版本规则及验收门槛。所有新 code/mapping 均为待核准提案；未接入现有 evaluator/schema，未扩展或重标 fixtures。API L2 定向测试 10 项通过；6 份活动文档检查 71 个相对链接目标、0 个失效；`git diff --check` 通过。
- 本轮没有 API 调用、没有本地模型推理、没有真实作品请求/发布。

## 2026-12-09 API L2 正例检出率续验

- `复现` 新增单例 `test_unrelated_finding_does_not_count_as_positive_case_detection`。旧实现对一个只有无关 finding 的正例给出 `positive_case_detection_rate=0.2`，导致测试失败。
- `修复` `api_l2_evaluation.py` 复用现有 finding 精确匹配结果。每个种子正例至少匹配一个 finding 才计为检出。缺失和弃权仍保留在正例分母中。
- `验证` `.venv\Scripts\python.exe -m unittest tests.test_api_l2_evaluation -v` 通过 11 项。`py_compile` 覆盖评测器、CLI 和对应测试。验证使用仓库合成 development 夹具，API 资格仍待路线图 S3 验收。
- `关联回归` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_evaluation tests.test_gemini_quality_calibration tests.test_gemini_quality_calibration_fixture tests.test_gemini_quality_calibration_export tests.test_api_pool_diagnostics tests.test_outbound_content_safety` 通过 79 项。

## 2026-12-09 local v2 已发布话目续跑

- `实现` `local_bundle_translation_plan.py` 校验每个目标冲突的发布证据及所选未发布话目。CLI 和 runner 共用该规则。两端按当前 bundle 重建计划，摘要匹配时用保存的获批计划复核 review，再按当前计划验证回执和既有知识门禁。
- `定向单测` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_translation_plan_approval tests.test_translator_cli tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q` 运行 212 项，211 通过，1 跳过。
- `定向 E2E` `.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_local_v2_verified_bundle_plan_approval_flows_through_mock_translation` 通过 1 项，36.804 秒。八次生成请求均发送至本机 mock。验证合成发布后续跑、原审批复用、未选话目不写草稿、旧译文保持字节一致。选中已发布话目、发布文件或凭证篡改、第二话 AI 来源变化、审批回执与 review 摘要不匹配、跨范围恢复均被拒绝。
- `全量复验` `.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 1,867 项，1,856 通过、11 跳过，211.160 秒。`.venv\Scripts\python.exe tests\run_tests.py` 通过 8 项 loopback E2E，264.000 秒。新增的审批回执、发布凭证和 AI 来源篡改断言由最终定向 E2E 验证。

## 2026-12-09 local v2 Windows 确认后续跑

- `自动化` `tests/test_e2e.py` 使用临时两话合成项目，经 `run_translator.py --line-mode`、实际子进程和本机 mock 执行第二话。测试检查 `review_pending`、`run.json` 和 `run_scope.json` 仅绑定第二话、第一话发布文件字节不变。子进程使用专用合成环境并禁用仓库 `.env` 加载。
- `复验命令` `.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_local_v2_verified_bundle_plan_approval_flows_through_mock_translation`。首次进程复验在确认后因未提供合成模型来源登记返回 `PermissionError`。补齐合成登记后，重定向输入测试通过 1 项，42.478 秒。
- `Windows 交互终端` 在 PowerShell 设置 `$env:TRANSLATORAI_LOCAL_V2_TTY_SMOKE = '1'`，运行上述定向命令，按夹具打印的答案逐行操作。终端预检显示 `1/2` 话。输入 `yes` 后观察到第二话进入 `review_pending` 和 CLI 完成提示，输入 `/quit` 正常退出。夹具产物断言通过，1 项用时 91.964 秒，退出码 0。
- `全套 E2E 与静态检查` `.venv\Scripts\python.exe tests\run_tests.py` 通过 8 项，276.872 秒，退出码 0。`.venv\Scripts\python.exe -m py_compile tests\test_e2e.py`、6 份文档的 109 个本地链接及章节锚点、`git diff --check` 均通过。
- `验收范围` 仅使用临时目录及合成回执。确认后观察到的四次生成请求均发送到 `127.0.0.1` mock。真实 Provider 试点、独立日中质量与阅读器验收仍待进行。
