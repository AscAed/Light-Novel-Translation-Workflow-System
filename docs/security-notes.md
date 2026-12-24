# 本地凭据风险记录

## 记录

- 2026-12-24 当前 Windows venv 依赖复核：先确认本机 `127.0.0.1:7897` 代理监听，再通过临时 `uvx` 环境运行 `pip-audit --path .venv\Lib\site-packages`，结果为 `No known vulnerabilities found`。审计仅覆盖本机已安装 distribution 和扫描器可获取的公告，不构成跨平台、未来公告、Provider 或部署安全保证。`importlib.metadata` 盘点 50 个 distribution：28 个含 SPDX License-Expression、18 个含 License 字段、21 个含 License classifier（有重叠），无 distribution 缺失全部三类元数据；没有逐项核验许可证全文、NOTICE 或项目分发义务。工具只写临时 uvx 环境，未访问 API credentials 或 Provider。
- 日期：2026-11-13。
- 发现：被 `.gitignore` 忽略的根目录 `StartUP.txt` 含有疑似明文第三方 API 凭据及启动命令。
- 避免扩散：本记录、其他文档和提交中不包含凭据值；未编辑或删除该文件。
- Git 核验：`git check-ignore` 确认忽略；`git ls-files` 未发现跟踪；`git log --all -- <文件>` 未发现提交记录。
- 限制：上述检查只针对当前可见 Git refs/工作区，不能证明凭据未在终端记录、备份、其他仓库或外部渠道出现。

## 建议处置

1. `按用户指示处理`：不再使用疑似旧凭据；如需真实调用，通过安全方式配置当前凭据。
2. 如要清理被忽略文件中的秘密，应由凭据所有者自行处理或另行授权；不得在此过程中读取、打印或提交秘密。
3. 供应商侧审计日志、调用记录及其他副本范围未核实；若所有者需要进一步排查，可在控制台检查，不必向项目提供 Key。
4. 继续保持凭据文件被忽略；不要为验证而把秘密重新打印到终端或提交。

## 状态

- `按用户指示处理`（2026-11-15）：用户要求将疑似旧凭据视为已轮换；本项目不再把轮换状态列作待用户确认或当前阻塞，也不得使用疑似旧值。
- `未验证`：本项目未访问供应商控制台，不能独立证明旧值已失效、审计日志无异常或其他副本已清理。该限制不撤销用户的处理指示；如需更高置信度，由凭据所有者自行在服务商侧检查，勿向项目提供 Key。
- 2026-11-15 只读复核：`git check-ignore` 显示 `StartUP.txt` 被忽略，`git ls-files` 和当前可见 refs 的该文件历史均无结果。本次未读取文件内容或调用供应商接口。

## 安全审查记录（2026-11-14）

- `Codex Security Standard` 扫描 ID：`9c221b31-2fd4-4018-b7e5-cfa8887dfd23`；目标为合并基线 `e5c315452fdef7efa71b06adabbe3fc8ccaa23f9`，结果已封存，覆盖状态为 `partial`。
- 扫描审阅 121 个跟踪文件中的 31 个（全部 23 个跟踪 Python 文件及选定配置/指引/状态文档），另有 21 个跟踪文件延期、69 个路径显式排除。报告包含两项低严重性发现：TM 溯源读取对 POSIX FIFO 的阻塞风险（CWE-400），以及 scratch 诊断脚本向 stdout 输出本地章节路径、词条名和概要片段的风险（CWE-200）。未审路径及排除原因保存在扫描报告中；不得将 `partial` 解释为全仓无问题。
- 两项问题在扫描基线之后的分支提交中修复：`utils.open_regular_file` 使用可用的非阻塞/不跟随链接标志并通过 `fstat` 限定普通文件；`scratch/test_filter.py` 改为显式 workspace 输入且仅输出计数。相应的 FIFO/模拟文件类型测试和合成输出隐私测试通过。扫描未覆盖这些后续提交，Codex Security 全仓复审仍未完成。
- 路径安全模块存在多次独立运行记录。用户提供的命令输出为 9 项运行、3 项跳过、无失败；未提供该运行的 SHA 或逐项跳过原因，故作为用户报告保留，不能与其他运行合并。当前检出模块有 11 个测试方法；2026-11-20 普通权限重跑为 11 项运行、7 项通过、4 项跳过、无失败，其中 3 项符号链接因 `WinError 1314` 无创建权限而跳过，1 项 FIFO 因 Windows 不支持 `os.mkfifo` 而跳过。按用户授权在当前 HEAD 管理员 PowerShell 重跑后为 11 项运行、10 项通过、1 项仅因 Windows 不支持 FIFO 跳过，3 项符号链接均已执行并通过。
- 当前 PR #57 的自动审查发现 checkpoint 未绑定目标 manifest、artifact ID 分隔符碰撞、无指纹的已完成旧 checkpoint 漏采、输入/输出别名覆盖和 checkpoint 特殊文件读取问题。已修复 checkpoint v4 的来源/目标绑定与旧版本 fail-closed 迁移、规范化 JSON 元组 artifact ID、采集前路径别名拒绝（含 `os.path.samefile` 文件系统身份核验）和普通文件 checkpoint 读取。
- 代码提交 `a71e8ee149f7d20858e8334d8456ade74c7fa7e7` 上，来源/本地 CLI 两模块 28 项测试全部通过；连同路径安全模块共运行 39 项，35 项通过、4 项跳过、无失败。普通权限下 3 项符号链接创建因 `WinError 1314` 缺少特权，1 项 FIFO 因 Windows 无 `os.mkfifo`。管理员 PowerShell 针对同一 SHA 运行路径安全模块 11 项，10 项通过、1 项仅因 Windows 不支持 FIFO 跳过，3 项符号链接测试均通过。
- `StartUP.txt` 的疑似旧凭据按用户指示视为已轮换；其有效性、其他副本和服务商审计情况未独立核实。该文件未读取。扫描排除了本地凭据文件、`.venv/`、历史 `.agents/` 记录和可能包含正文的项目数据。
- 2026-11-20 依赖漏洞扫描：通过临时 `uvx` 环境运行 `pip-audit --path .venv\Lib\site-packages`，报告 `No known vulnerabilities found`。结果仅覆盖当时项目 `.venv` 中可识别的包及扫描工具可获取的公告数据，不证明所有依赖、运行环境或外部服务均无风险。未调用真实 Provider、Notion 或内容平台，未验证生产部署、凭据有效性或真实翻译质量。

## Provider 安全边界

- `ORIGINAL_REQUEST.md` 的历史方案要求在内容拦截后切换到 Gemini，并为多个类别设置 `BLOCK_NONE`；现行测试已要求内容拦截不得触发跨 Provider 回退。
- 自检保留“内容拦截即停止”的实现边界，删除明确放宽安全阈值的 Gemini 参数，并移除提示模型忽略敏感题材限制的全局指令。普通调用错误仍须由操作者显式开启 Gemini 回退，回退会把同一请求发送给另一 Provider。
- CLI 目前在首个失败章节抛出错误并结束运行；失败章节跳过、继续后续章节和可恢复任务状态尚未实现。相关用户体验见[决策 D-06](decisions/README.md)。

## 内容安全拒绝屏障与 API-only 路线（2026-12-09）

> 当前中转 API 范围（2026-12-12）：用户要求使用现有 API Pool 配置，仅核验本机 endpoint 配置和连接；不要求核查中转内部上游、最终转发商或历史请求账务。以下较早 route/recipient 核验要求属于当时风险记录，不作为当前 S1 前置。现有 grants、payload-bound permit、API L2 qualification 和拒绝式生产门禁仍适用。

- 可访问的历史 chat `翻译工作流开发实施（旧2）` 记录了一条要求将涉及未成年人的性内容纳入翻译和出版链的消息。该历史消息不是本项目安全策略、内容处理授权或合规依据；本记录不保存相关作品材料。
- `门禁实施前的缺口检查` 对当时的仓库 Python 源码和 Markdown 文档检索了相关术语，未找到覆盖翻译、知识抽取、评测与发布入口的明确本地语义预检规则。`pipeline.py` 的 `UnifiedAgent.call` 对 Provider 返回的 `ContentBlockedError` 直接停止；`tests/test_pipeline_contracts.py::test_content_filter_does_not_trigger_provider_failover` 与 `test_jojo_auth_contract_and_content_errors_do_not_fall_back` 验证拦截响应不会触发跨 Provider fallback。这些只覆盖 Provider 已返回拦截信号，不证明发送前分类或所有工作流入口都能识别该类内容；当前拒绝屏障状态见下文。
- `已废弃` 2026-12-09 曾批准纯本地 AI 分类及本地 AI 首审 L2 设计。负责人随后明确改用 API；该[本地 AI 设计稿](superpowers/specs/2026-12-09-local-ai-content-safety-and-l2-review-design.md)仅保留为历史决策记录，不是当前实施目标或外发授权。
- `已决定` 当前路线为 API-only，并沿用现有 API Pool grants。用户已批准类别范围，不新增类别；生产发送仍须完成 payload-bound permit、reviewer 与 route-specific API L2 资格门禁。2026-12-12 用户明确当前只核验本机配置的中转 endpoint 及连接，不把其内部上游或最终转发商身份列为前置。
- `部分实现` `outbound_content_safety.py` 提供请求内容拒绝、底层 HTTP 发送检查、本地发布检查和未合格 L2 reviewer 拒绝。登记的 Provider send call sites 和七类发布入口都有静态清单。合成放行要求仓库测试 runner 设置进程内标记；`TRANSLATORAI_TEST_ALLOW_SYNTHETIC_*` 环境值单独不能授权内容、发布或 loopback 请求。
- `部分实现` 当前拒绝屏障仍拒绝未获许可的真实 Provider 请求与发布；API-only permit core、pre-send intent、route qualification receipt v3 strict loader、prerequisite-checking issuer，以及隔离的 API L2 reviewer/adjudicator caller 已实现。生产翻译 workflow 尚无 permit issuer 调用点，且没有已 qualification 的 API L2 reviewer，不能签发 `ai_l2_pass`；因此生产内容和发布门禁继续 fail-closed。此处“尚无 production caller”不等于 permit 系统完全未实现。
- local bundle CLI 在现有 plan/review/approval/确认之后会进入 runner；Provider 传输钩子和发送前门禁在请求发出前拒绝。合成测试、静态清单和拒绝屏障不构成本地分类器、OS 隔离或真实 Provider 验收。
- 已知本地来源、来源哈希、一般外发授权和 Provider 返回后的内容拒绝，均不能替代上述事前门禁。loopback、synthetic fixture 与结构验证也不构成门禁实现或真实内容批准。
- API L2 是质量审查，不是内容安全许可、人工认证或 Provider 授权。reviewer 不得接收 `ReviewerOnly/` 与答案材料。当前 taxonomy v1、route-bound evaluation config v3、held-out request/result bindings、route report/receipt v3 与严格重验合同已实现；仍缺足量独立 qualification materials、完整 reviewer results、one-shot qualification，以及 production workflow issuer caller。未完成项不得表述为 schema/合同尚未定义，也不得据合同测试推断 route 已合格。

### 已核验的代码入口

| 环节 | 当前入口与行为 | 门禁设计影响 |
| --- | --- | --- |
| 本地导入 | [ingest_local_sources.py](../scripts/ingest_local_sources.py) 只归档 catalog 显式列出的本地文件，不请求 Provider。 | 设计需定义导入是仅建立待审来源，还是还要阻止本地归档；至少要在来源进入可执行 bundle 前验证许可。 |
| 知识抽取与审核 | [auto_extract_knowledge.py](../scripts/auto_extract_knowledge.py) 和 [review_knowledge_candidates.py](../scripts/review_knowledge_candidates.py) 各自构造 Provider 请求并发送章节或知识候选。 | 两个调用链都需校验同一来源许可；知识审核发生在抽取之后，不能替代首次发送前的检查。 |
| 翻译、AI 审核与返工 | [pipeline.py](../pipeline.py) 的 `UnifiedAgent` 经 `get_openai_client` 或协议适配器发送请求；译文审核/返工复用该 Agent。Provider 的 `ContentBlockedError` 是收到响应后才产生。 | 只在 `UnifiedAgent.call` 加检查不足以覆盖其他调用链；拒绝响应不撤回已发送内容。 |
| 元数据翻译 | [generate_metadata_translation_candidate.py](../scripts/generate_metadata_translation_candidate.py) 核验 Provider 路由并创建客户端；[metadata_translation_executor.py](../metadata_translation_executor.py) 执行独立 chat 请求。 | 这是独立请求路径，必须显式继承被批准的 bundle/许可范围，或明确排除在策略外。 |
| 嵌入、Decision 与模型辅助评测 | [embedding_provider.py](../embedding_provider.py) 使用独立 Gemini/OpenAI 客户端；[gemini_decision.py](../gemini_decision.py) 直接建立 Gemini 客户端；[tm_decision_trial.py](../tm_decision_trial.py) 将 query、原文候选及译文发送给 Decision；[gemini_embedding_batch.py](../gemini_embedding_batch.py) 可提交 Gemini 批量嵌入任务。 | 这些路径绕过 `get_openai_client`；每个发送入口和重试/恢复路径都要验证许可。离线评测模块本身不等于这些 Provider 辅助评测调用。 |
| 审核与发布 | [translation_review.py](../translation_review.py) 要求包括 `sensitive_content` 在内的全部人工审核项通过后才发布译文；[story_summary_review.py](../story_summary_review.py) 使用独立审核回执和来源摘要发布概要。 | 现有回执能阻止未完成审核的发布，但没有绑定统一的 bundle 内容许可；发布前仍须核验许可与当前来源/派生产物身份。 |

- `utils.require_provider_data_authorized` 校验 Provider、模型和声明的数据类别；函数不接收待发送正文、来源版本或 bundle SHA-256，因此本身不构成语义分类器或哈希许可校验器。
- `PROVIDER_SEND_ROUTE_MANIFEST` 与 `PUBLICATION_ROUTE_MANIFEST` 位于 `outbound_content_safety.py`，`tests/test_outbound_content_safety.py` 将清单和当前 AST 发送/发布调用点逐一比对。Google GenAI、OpenAI-compatible HTTPX2 和 `ApiProtocolClient` 均接入拒绝检查；Gemini batch create/get 受同一底层 transport hook 保护。此静态核对与拒绝测试不构成本地分类器、OS 隔离或真实 Provider 验收。
- 历史消息仅用于说明风险来源，不推导任何内容类别授权。本节不保存作品正文或译文。
