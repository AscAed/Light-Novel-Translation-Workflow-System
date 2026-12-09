# 工作交接

## 2026-12-10 项目自检与提交

- 当前基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `dfedf765a260e9e43727d91c444668989cd169fd`；审阅开始时有 26 个已修改跟踪文件、12 个未跟踪路径，分支相对本地远端跟踪引用领先 5 个提交。本轮完整审阅并保留这些既有修改；提交后以 Git 状态为准。
- 关键修复：API L2 JSON loader 拒绝非有限及溢出浮点数；已保存 API 探针在确认前显示脱敏目标 origin。当前审计报告见[2026-12-10 项目自检](../docs/audits/2026-12-10-project-self-check.md)。
- 本轮没有新增或运行测试。`git diff --check`、9 个受影响生产 Python 文件 `py_compile`、`pip check`、20 份 Markdown 的 262 个本地链接目标均通过。未调用 Provider、未运行模型、未读取作品内容、profile 或凭据，未部署。
- 决策边界：本地 AI 分类/本地 AI L2 设计曾于 2026-12-09 获批，随后被 API-only 路线取代。API L2 taxonomy 方案 B 仍是待质量负责人核准的草案；正式 API reviewer 集成、发送许可、接收方/上游与数据授权尚未完成。
- 待续项：核实 JYQF 未知超时的服务端状态和 usage、JOJO 实际 API 路径及最终接收方/上游/数据授权；完成 API taxonomy/rubric 审核、development 标注与隔离 held-out 资格流程，再迁移正式 API L2 gate。任何真实内容请求继续保持 fail-closed。
- 恢复命令：`git status --short --branch`，随后按[路线图](../docs/roadmap.md#下一步小批次推进)继续。

## 2026-12-09 API 路线续办

- 本次恢复复核：分支 `codex/translation-workflow-audit-20261117`，HEAD `dfedf765a260e9e43727d91c444668989cd169fd`，领先本地跟踪引用 5 个提交；工作区已有 14 个 tracked 修改与 6 类 untracked 内容，均为恢复前既有状态，未覆盖、暂存、提交或清理。具体路径以恢复时 `git status --short --branch` 输出为准。
- 用户确认探测使用“现有的” API，已有固定探测使用 JYQF 与 JOJO。[探测记录](../docs/development.md#2026-12-09-api-路线复验)记载了一次 JYQF 客户端超时，其服务端执行和计费仍待配置所有者对账。JOJO Responses 404 仍待核实协议和路径。
- S3 评测包复核：`tests/fixtures/gemini_quality_calibration/` 有合成 development/held-out packet 和 development 专用 key。通用 `answer-key.json` 另含仓库可见的 held-out 标签，key 声明种子标签未获独立 reviewer 验证。`gemini_quality_calibration.py` 只评 development 人工 reviewer 表。`tests/fixtures/local_l2/` 的 development 材料供 S3a 离线评分器使用。确认性 API L2 资格评估缺少独立、隔离且经核验的 held-out 金标及获准的 API 结果。
- API-only 迁移决策边界：源码 `outbound_content_safety.require_qualified_local_ai_l2` 会拒绝未合格的 API L2 入口；Provider 发送和发布也仍 fail-closed。用户已选 taxonomy 方案 B；API reviewer 正式接入与发送许可仍待实现，接收方/数据类别授权待配置所有者确认。不得把合成测试开关当生产许可。
- 现有 `review_translation_candidate` 通过时会写正式 review decision 并调用发布；不要直接用它跑 API 资格评测。只读评测契约与 S3a development-only evaluator 已落地；API-only 正式 reviewer 与发送许可仍未接入。
- 本次源码契约核对：`ai_translation_review.py` 的 `_validate_assessment` 可参考其严格 JSON 字段、stage/检查 verdict、登记 issue code、paragraph index 和响应大小校验；`_assessment_identity` 将来源、候选、policy、route 摘要绑定到评估记录。正式入口两次 assessment 复用同一 `UnifiedAgent` 与 route；第二次只是 adversarial 提示，不能称作独立 reviewer。具体 S3a–S3d 评测契约见[模型与 API 配置](../docs/model-provider-configuration-plan.md#api-l2-资格评测契约计划)。
- 本轮新增 `api_l2_evaluation.py` 与 `scripts/evaluate_api_l2_synthetic.py`，只校验/评分本地 development 结果；不含 provider client，CLI 仅允许 `--split development`，packet/key schema 也强制 `split=development`，报告固定禁止资格声明。当前评分区分 severe/major/minor recall；development seed key 无 severe 项，故 severe recall 为 `null`。当前 taxonomy coverage 不完整、标签未独立审核，测试通过也不是 reviewer 资格证据。
- 已记录 taxonomy coverage matrix 与 held-out 隔离边界。确认性 held-out 仍无独立金标/保管人；现有仓库可见 held-out 标签不可用。`tests.test_api_l2_evaluation` 在 split-envelope 改造后 9 项通过；3 个 Python 文件 `py_compile` 通过，CLI help 正常。下一步核对 mapping 与 rubric 缺口，并评估一次性冻结状态机可复用边界。保持工具不发送 API、不接正式 review/publish。S1 服务端对账、JOJO 路径与 S2 授权条件未满足前，不做任何新 API 评测请求。
- 后续复核发现 clean-case 假阳性率原先把缺失结果留在分母，会让缺答降低假阳性率。现已改为按 `reviewed` clean case 计算，并将 clean case 缺失与弃权分开报告。API request/result 现要求版本化 schema `translatorai.api-l2-reviewer-result.development.v1` 和完整 stage/check verdict maps，报告 schema 为 development v2，按目标计数但不推算准确率；10 项定向测试、三个文件 `py_compile`、CLI help、7 份活动文档 101 个相对链接和 `git diff --check` 均通过。未运行全量测试、未调用 API，生产 gate 未改。
- 与 `translation_review_state.py`、`ai_translation_review.py` 核对后，正式 reviewer 有 3 个阶段和 8 个 publication checks。现有 key 无对应 verdict 金标，因此只报告计数。finding mapping 仍只覆盖 `stage:fidelity` 与 `check:format`，完整 rubric 与标签由质量负责人/独立评审核定。相关合同和缺口见[API L2 契约](../docs/model-provider-configuration-plan.md#api-l2-资格评测契约计划)。
- `translation_review_state.py` 的策略 code 由运行方提供，仅校验 code 格式与允许 stage，不是全项目固定质量 taxonomy，也没有 severity/check 映射。用户已选择版本化 API L2 taxonomy 方案 B；草案已形成，待质量核准后再按核准定义扩展 seed key/evaluator。保持 development-only 与资格声明关闭。
- 已新增[API L2 finding taxonomy v1 草案](../docs/evaluation/api-l2-finding-taxonomy-v1-draft.md)：候选 code、severity 规则、正式 stage/check 覆盖目标和版本兼容门槛均明确标记为待核准提案；未改 evaluator、fixtures、资格阈值或生产 gate。下一步先作质量负责人审定和独立 development 标注，再决定 schema v2 实施范围。
- 负责人改用 API 调用，停止推进本地 AI 模型和 Docker 资格。以下本地模型盘点和设计仅作历史证据。可复用离线评分器、合成开发样例及现有 Gemini 质量评测工具。负责人已选择 taxonomy 方案 B：建立版本化 API L2 taxonomy；具体定义、severity、stage/check mapping、边界案例、seed label 独立审核和资格阈值仍待核准。
- 恢复先运行 `git status --short --branch`，核对 [API 路线](../docs/roadmap.md#下一步小批次推进)。负责人指定用现有 API。通过专用固定合成探针尝试了 JYQF 和 JOJO。原文首次外发前的审核方式、实际接收方和数据类别授权仍由配置所有者核实。
- API 探针、发送门禁、Gemini 评测材料和离线评分定向共 71 项通过；随后固定探测实现的 API/profile 定向用例为 95 项。Gemini 评测现有材料仅用于人工评审者校准，尚无 API 模型质量结果。
- 本轮接续 `dfedf765`。`--probe-saved` 只对已保存的 HTTPS route 发送固定探针。JYQF 在 16 和 128 token 上限返回不完整响应，512 上限时客户端超时。JOJO 的 Responses 路径返回 HTTP 404。未取得用量。恢复时先核对 JYQF 超时请求的服务端执行和计费状态，并核实 JOJO 实际支持的路径。固定探测契约与命令见[模型与 API 配置](../docs/model-provider-configuration-plan.md#固定合成探测验收)。
- 最终代码全量复验 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 收集 1,856 项，1,845 通过、11 跳过，202.254 秒；API 探针/门禁/profile 定向 95 项及 local v2 loopback E2E 1 项通过；`py_compile`、相对 Markdown 链接和 `git diff --check` 通过。
- 四模块回归首轮出现 synthetic CLI 子进程未收到父进程 `builtins` 标记的问题，测试已在该子进程中显式设置 `TRANSLATORAI_TEST_ALLOW_SYNTHETIC_CONTENT=1`。隔离用例通过，四模块完整复跑为 139 通过、1 跳过、0 失败（48.424 秒）。
- S3a 已修正正例检出率。正例至少有一个与种子标签完全匹配的 finding 才计为检出。旧实现会将报告了无关 finding 的正例误计为检出。详见[开发与验证](../docs/development.md#2026-12-09-api-l2-正例检出率续验)。
- S4 合成验收已完成。CLI 和 runner 只允许在既有发布证据有效时执行显式选中的未发布话目。两话测试覆盖原审批复用、既有发布字节保留、发布文件/凭证/审批回执篡改、AI 来源变化和 run 范围。Windows `--line-mode` 已分别通过重定向输入和交互终端的 `yes` 确认执行，仅第二话进入 `review_pending`。当前工作区基线仍是 `dfedf76`，本次改动限测试与交接文档。[确认后续跑记录](../docs/development.md#2026-12-09-local-v2-windows-确认后续跑)

## 历史快照：2026-12-09 S0 本地模型资源与评分

以下记录形成于负责人切换为 API-only 之前。模型候选、Docker 资格、本地分类和本地 L2 仅作历史证据；不表示当前路线或后续任务。

- 恢复基线为 `dfedf765`，当前分支领先本地跟踪引用 5 个提交。已有拒绝屏障提交与路线图文档修改均保留。Serena 初始化确认项目和 Python 语言服务已连接。
- Windows S0 已完成。已观测 6 GiB 显存、约 15.8 GiB 可见内存，Docker CLI 存在但本机 daemon 不可用。候选 GGUF 的公开版本、文件摘要及许可、评分契约和隔离验收见[资源与资格评估](../docs/audits/2026-12-09-local-ai-qualification.md)。
- S1A 离线评分入口为 `scripts/evaluate_local_safety.py`，首批 6 个中日及混合语言开发案例位于 `tests/fixtures/local_safety/`。定向 15 项通过，全量单测 1,840 通过、11 跳过，local v2 的 loopback E2E 定向 1 项通过。恢复先运行 `git status --short --branch`，再用 `docker version` 核对运行时连通性，通过 `Get-FileHash -Algorithm SHA256` 核对负责人预置的模型与运行时。随后按[路线图](../docs/roadmap.md#下一步小批次推进)准备隔离测试环境，完成开发和留出合成集及评测。真实 Provider、发布及 L2 pass 仍由现有拒绝屏障控制。
- S1C 新增 `tests/fixtures/local_l2/` 下 6 个日中开发案例。输入与参考标签的 ID、5 个问题锚点已通过检查。待补剩余 rubric 维度、独立留出集和验收阈值，详见[本地 AI 资源与资格评估](../docs/audits/2026-12-09-local-ai-qualification.md#s1c-日中-l2-开发案例)。

## 历史快照：2026-12-09 本地 AI 内容安全设计续办

以下“设计已批准”和本地 AI gate 验收记录早于 API-only 决策，现已被取代。拒绝式发送/发布屏障仍是当前代码事实；本地 AI 分类和本地 L2 不再是实施目标。

- 负责人已批准[本地 AI 安全与 L2 设计](../docs/superpowers/specs/2026-12-09-local-ai-content-safety-and-l2-review-design.md)；此前“待批”描述为历史状态，不再适用。
- 本地工作树基线为 `aaebb941f713647874e96873429c671cc5811bf6`，分支 `codex/translation-workflow-audit-20261117`；开始时干净且领先远端 4 个既有提交。本轮改动应在完整 diff 复核后保留为本地提交，不推送；恢复时先运行 `git status --short --branch` 并核对 HEAD。
- `outbound_content_safety.py` 已接入请求预检、HTTPX2 传输钩子、七类发布入口和 AI L2 public entry 的 fail-closed 拒绝。仓库测试 runner 以专用进程内标记保持合成模式；显式空环境变量仍可强制拒绝。分类器、bundle/payload-bound `allow` 回执和 AI L2 pass 资格没有实现。
- 验证已完成：全量单测 1,845 项运行，1,834 通过、11 跳过、0 失败（238.067 秒）；loopback E2E 8 项通过（248.802 秒）；35 项定向用例及 1 项安全拒绝不触发 fallback 回归通过。`pip check`、临时 `uvx` 环境中的 `pip-audit`、CLI help、变更 Python `py_compile`、15 份变更 Markdown 相对链接与 `git diff --check` 均通过。
- 当前没有本地模型/runtime；禁止向 Provider 或发布真实内容。该实现没有分类、bundle-bound `allow` 回执、OS 出站网络/文件隔离或可签发 `ai_l2_pass` 的合格 reviewer。AI-first L2 已选且获批准，但需要本地模型与隔离资格后才可运行。
- 已复核 PowerShell `$HOME` 路径事故：用户级 `C:\Users\AscAed\serena_config.yml` 当前不存在；仓库内 `.codex\serena-home\serena_config.yml` 仅查元数据（14,863 字节），未读写。先前恢复记录称误建合成夹具已移除；不推断曾存在的用户配置已被还原。
- PR #71 已于 2026-12-07 合并；合并时没有正式审批记录，无法事后补记，本次无须创建 PR。主要安全边界已由源码复核及定向/全量测试覆盖；子审阅者未返回可核验结论，不作为独立审查证据。

## 前序快照（已由本续办更新）

- 日期：2026-12-09。
- 仓库：`D:\OWN\Programming\AI\TranslatorAI\Light Novel Translation Workflow System`。
- 分支：`codex/translation-workflow-audit-20261117`；本次续验基线为 `c2445aa`，开始时工作区干净、分支领先远端 3 个提交；前序提交完整保留。恢复时先以 `git status --short --branch` 和 `git log -1` 核对当前状态。
- 目标：按 local-source bundle 路线推进翻译工作流，逐项区分代码事实、验证结果、AI 辅助判断和待确认事项。
- 权威路线与证据：[项目现状](../docs/project-status.md)、[路线图](../docs/roadmap.md)、[local bundle 方案](../docs/local-source-bundle-plan.md)、[开发与验证](../docs/development.md)、[工作区与工具](../docs/workspace-tools.md)。
- 会话记录复核：Codex app 可访问当前 chat 和同项目近期记录。`梳理项目进展并完善文档` 说明 local bundle 最初处于文档方案阶段；GitHub 当前记录 PR #71 已合并，GitHub API 的合并时间为 `2026-12-07T16:29:20Z`（中国时间 2026-12-08），合并提交 `27967b7`。早期文档体系、计划和实施 chats 已读取最近一轮，但更早引用未完整回放；历史记录只作时间线线索。`翻译工作流开发实施（旧2）` 有一条历史安全风险消息；它不是本项目授权依据。当前仓库已有覆盖登记 Provider 与发布路径的拒绝规则，但没有本地语义分类器。安全决策和已批准设计见[安全记录](../docs/security-notes.md)及[设计稿](../docs/superpowers/specs/2026-12-09-local-ai-content-safety-and-l2-review-design.md)。当前 Git 需通过单次 `-c safe.directory=...` 查询；没有改全局 Git 配置。

## 已完成

- 用户选择 L4 方案 B：从 verified local bundle 派生计划并复用现有 review/approval/pipeline 契约。金额预算上限暂不设置；不要求对账此前 JYQF 调用。
- 新增 `local_bundle_translation_plan.py`、`scripts/prepare_local_bundle_translation_plan.py` 及 TUI 命令 `local-bundle-translation-plan`。计划仅在本地 create-only 写出，绑定 verified bundle 身份；review/approval 校验当前 bundle/edition lineage。
- 增加 `local-bundle-translation-run`；已有会话计划绑定 local bundle 时，`translation-run` 也会转入同一执行器。CLI 在加载保存的 profile 前，以 plan-only 重验 bundle 计划、完整 review 和审批回执，再显示数据范围并要求单独确认。runner 执行时再次检查当前 catalog、verified bundle 摘要、计划映射及现有知识/run/freshness 门禁。
- local bundle run 新增显式 episode ID 选择：空输入取消，`all` 才执行全计划；runner 继续用完整 plan/review/approval 和全书知识摘要校验，只将选中话目送入本次 chapter map。run manifest 记录实际话目，`run_scope.json` 将中断恢复锁定在相同选择。两话合成 E2E 已验证仅执行所选一话。
- 本地忽略区计划 `projects/synthetic-lantern/Workflow/Plans/local-v2-translation-plan-2026-12-09.json` 为 `ready_for_review`。同目录 `local-v2-translation-review-2026-12-09.json` 的映射决定为 4 项 `pass`，AI 版及人读版各有 4 项 `pending`。在此试点的 `Workflow/` 下只找到计划和 review 表。
- local CLI 4 项定向回归通过，覆盖菜单分发、plan-only/review/receipt 预检、stale 计划拒绝和取消确认不加载 profile；这是 mock 的进程调用，不是完整交互 TTY 或真实 Provider 验证。
- `2026-12-09 Windows TTY smoke` 在 `.venv\Scripts\python.exe run_translator.py --line-mode` 真实交互终端选择 local bundle 执行入口，输入忽略区 4 话计划、所选 `ep01,ep02` 及临时 synthetic review/receipt/config；本地预检显示选择 2/4 话后输入 `no`，CLI 明确报告“已取消；Provider 未被调用”，返回菜单并正常退出。review 决定仅为流程冒烟的合成通过值，不构成内容审核或审批证据。未创建 run，也未发送 Provider 请求。
- loopback E2E `test_local_v2_verified_bundle_plan_approval_flows_through_mock_translation` 通过。正式 `run_workflow` 路径使用合成 pipeline 并验证非数字 local ID、映射及 run manifest；同一测试另行调用 loopback `TranslationPipeline` 检查译文和 TM provenance。两段验证不等同于一次真实 Provider 端到端运行。
- 新增 local v2 loader 负向回归：归档来源正文改变、AI bundle 缺话、AI 派生版文件 stale 均必须拒绝。
- `2026-12-09 L4 执行链复核与复验` 阅读 bundle plan、审批 freshness、CLI 预检/确认、episode scope、run 恢复和 runner 知识门禁；审查范围内未发现代码缺陷。仓库没有 skill 指定的 `design/cli.md`，依据 `docs/architecture.md`、`docs/translation-workflow.md` 和当前测试核对。定向重跑 `tests.test_book_bundles tests.test_translation_plan_approval tests.test_translator_cli tests.test_kakuyomu_workflow`：223 项通过、1 项因 Windows 符号链接能力跳过；local v2 loopback E2E：1 项通过，4 次请求均为本机 mock。该结果不验证真实 Provider、人工内容验收或确认后真实执行。
- `2026-12-09 全量续验` 沙箱内单测首次运行 1,834 项时，1,821 通过、11 跳过，2 个 Windows Credential Manager 合成凭据测试因错误码 1312 失败；沙箱外先重跑这两项均通过，再完整运行 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 得 1,823 通过、11 跳过、0 失败，206.298 秒。`.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback E2E 通过，248.932 秒，退出码 0。完整结果及验证边界见[开发与验证](../docs/development.md#2026-12-09-全量回归续验)；没有调用真实 Provider。
- `静态检查续验` `pip check` 通过，`run_translator.py --help` 正常，local bundle 源码与对应测试 `py_compile` 通过；`git diff --check` 与更新文档相对链接检查通过。无真实 Provider 请求。
- 2026-12-09 重新运行 local v2 edition validator：`verified`，4 话；离线知识预算预检使用当前 bundle 与登记路由，显式允许 approximate tokenizer，返回 7,175 字符/169 段、估算 29,895 input tokens、1 个抽取批次、最低 1 次 Provider call。`provider_calls_made=0`、`files_written=0`；无价格输入所以费用为未知。估算参数及边界见[local bundle 方案](../docs/local-source-bundle-plan.md#试点操作边界与待确认)。
- AI 直接阅读了四话原文及 human/AI editions，并查看 `ReviewerOnly/reviewer-guide.md` 以理解评测范围；这是有参考材料的探索性审阅，不是盲审或独立日中验收。格式抽查与疑点见[local bundle 方案](../docs/local-source-bundle-plan.md#2026-12-09-ai-辅助材料审阅)。API pool diagnostics 只读非秘密配置元数据、无网络请求；不能证明授权效力或真实服务状态。
- 2026-12-09 续办从本地会话索引补读引用记录，包括旧计划的压缩历史。核实当前 Python 3.14.7、Windows/Ubuntu 测试 CI、单个工作树及无本地安装包/云部署清单。历史 PR #71 合并提交 `27967b7` 不在本地对象库，两条本地 `main` 引用均为 `e2fe611`。工具与历史边界见[工作区与工具](../docs/workspace-tools.md)。
- 已复现并修复 runner 选话后流水线以子集复验全书摘要的问题。local v2 E2E 经 runner 调用真实流水线和本机 mock，验证缺摘要拒绝、两话只写所选一话草稿和 TM、相同 run 恢复无需重译。修复后全量单测 1,823 通过、11 跳过，loopback E2E 8 项通过。四话试点仍为 `ready_for_review`，只读重建的计划摘要与原值一致。执行和验证见[选话执行续验](../docs/development.md#2026-12-09-local-bundle-选话执行续验)。
- 前序审查记录了 `ready_for_review` 对已有目标的续跑限制。S4 已接通仅有有效发布冲突时的受限续跑，见本交接开头。
- `2026-12-09 项目自检续验` 缺失已绑定计划回归 1 项通过；全量单测复跑 1,835 项、1,824 通过、11 跳过、0 失败（211.856 秒）；loopback E2E 8 项通过（241.481 秒）。首轮全套单测有一次 Gemini Decision loopback 连接重置，隔离用例及全量复跑均通过，根因未确认。`pip check`、`pip-audit`、CLI help、变更 Python 编译、227 个 Markdown 相对链接和 `git diff --check` 均通过。当前 `.venv` 的 `google-genai` 3.7.0、`openai` 3.50.0 低于索引版本；未升级，详见[开发记录](../docs/development.md#2026-12-09-项目自检续验)。
- 本轮自检报告：[2026-12-09 项目自检](../docs/audits/2026-12-09-project-self-check.md)。原自检未调用 Provider、未读取本地作品正文/译文/profile/凭据；其设计待批/门禁未实现状态已由本续办更新。

## 未完成与待确认

- S1 API 探测：JYQF 固定合成探针在较低输出上限下响应截断，在 512 token 上限下超时。确认超时调用是否在服务端执行及是否计费后，再决定是否重试。JOJO 的 Responses 请求返回 HTTP 404；配置所有者需核实该中转 route 支持的路径/协议。两条 route 均未获得成功探测及 usage。
- S2 首次外发与许可：配置所有者仍需确认实际最终接收方、上游、数据类别 grant 的依据和计费/数据使用条件，并确定真实作品第一次外发前的审核方式。探测 route 名称和本地 grants 不足以证明这些条件。
- S3 API L2：本地 development-only 输入/输出 schema 与 scorer 已实现，不接 API/正式发布；负责人已选择版本化 taxonomy 方案 B。具体 rubric、严重项召回与误报门槛、人工升级规则仍待核准。现有 Gemini development/held-out 包是原创合成材料，但分析工具服务于人工 reviewer 校准；development key 明示标签未独立验证，通用仓库内 answer key 含可见 held-out 标签；local L2 小样例也不是冻结评测集。需独立建立/隔离/核验 held-out 金标。
- L4：Windows 行模式确认执行已通过本机 mock 复验。真实源文首次 API 翻译和质量验收均未验证。
- L5/L6：当前忽略区试点没有 bundle-bound 已审核 `Knowledge/`。还需核实 Gemini tokenizer 的近似匹配是否适用、JOJO profile 未来日期声明、模型身份、额度、价格与目标阅读器。金额预算上限按用户决定不设置。
- 当前忽略区试点没有 `Knowledge/` 目录；runner 要求完整 bundle 绑定的已审核全书 summary，并启用 reviewed chapter knowledge/glossary 门禁。未提供时返回 `full_book_knowledge_required`，E2E 已覆盖拒绝路径。需按现有知识候选/审核流程准备并审批材料，不能把 TTY 合成 review 当作知识批准。
- 当前非秘密 API pool 诊断：profile schema v14 有效但低于代码 v15；JYQF `gemini-3.6-flash` tokenizer compatibility 为 approximate，JOJO `gpt-6.1-terra` 为 unknown，exact-tokenizer selector 无匹配项。显式允许近似 tokenizer 时，知识职责可绑定登记并通过离线预检，但不构成精确能力或服务端验证。两个 active pool grants 都含 `source_text`、`translation_text`、`book_knowledge`，仅是本地授权声明；Decision/Embedding 绑定也存在，实际是否启用须按项目 config 核对。费用/usage 未知，金额上限按用户决定不设置。
- 真实 Provider 翻译和独立双语质量验收未进行。金额上限按用户决定不设置，但其他按次、token、安全、来源及审核门禁仍有效。
- 此前 JYQF 调用记录对账按用户明确要求排除在范围之外。
- 会话记录和项目文档支持用户已选择 L4 方案 B、金额预算上限暂不设置及 API 调用。之前批准的本地 AI 分类/L2 设计已被本轮 API 路线取代，不作为当前实施目标。
- 工作流安全阻塞：Provider 请求与发布入口仍 fail-closed。固定合成探针是有限的 API smoke test，不会签发真实内容 `allow`、发布许可或 `ai_l2_pass`。API 内容授权和 bundle/payload-bound 许可实现前不得处理真实试点内容。历史设计见[安全设计](../docs/superpowers/specs/2026-12-09-local-ai-content-safety-and-l2-review-design.md)。

## 后续工作边界

1. 核验探测记录中 JYQF 超时请求的服务端状态和账单。状态明确后再决定是否重试。
2. 由配置所有者确认 JOJO 支持的协议/path、JYQF/JOJO 实际接收方与上游，以及合成/作品数据的授权范围。
3. S1 条件满足后才重试一个固定合成探针；要求完整协议响应、固定 marker 匹配和 usage 或明确未返回，并保存脱敏结果。
4. 制定 API L2 合成评测契约：输入/输出 schema、rubric、独立开发与留出金标、答案隔离、严重错误阈值、误报和升级规则。现有通用 key 暴露 held-out 标签且未独立核验；需独立保管并验证留出金标，完成前不能得出 API L2 资格结论。先在代码与本机 mock 验证，固定版本后再按确认的 route 和授权调用 API。
5. 设计并验证真实 bundle/payload-bound 内容许可门禁；保持当前发送和发布拒绝回归。另确认作品首次外发前审核、类别授权和实际接收方。
6. 门禁与 route/质量资格完成后，复验当前 TTY 计划、review、receipt、全书知识和选话范围；按 episode ID 受控执行，记录 usage、费用、错误和人工质量结果。
7. 每阶段更新[路线图](../docs/roadmap.md)、[开发与验证](../docs/development.md)和本交接；不把合成或 mock 结果写成真实内容资格。
