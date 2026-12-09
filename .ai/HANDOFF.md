# 工作交接

## 2026-12-09 内容安全续办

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
- 本轮审查发现 local bundle CLI 仅接受 `ready_for_review`；目标译文已存在时重建计划为 `blocked`，该入口无法续跑其他待处理话目。通用 Kakuyomu runner 与 approval verifier 对仅有目标冲突另有恢复分支。当前将其记录为限制，未接通执行路径；真实 Provider 路径须先完成安全架构决策、设计与全入口验证。
- `2026-12-09 项目自检续验` 缺失已绑定计划回归 1 项通过；全量单测复跑 1,835 项、1,824 通过、11 跳过、0 失败（211.856 秒）；loopback E2E 8 项通过（241.481 秒）。首轮全套单测有一次 Gemini Decision loopback 连接重置，隔离用例及全量复跑均通过，根因未确认。`pip check`、`pip-audit`、CLI help、变更 Python 编译、227 个 Markdown 相对链接和 `git diff --check` 均通过。当前 `.venv` 的 `google-genai` 3.7.0、`openai` 3.50.0 低于索引版本；未升级，详见[开发记录](../docs/development.md#2026-12-09-项目自检续验)。
- 本轮自检报告：[2026-12-09 项目自检](../docs/audits/2026-12-09-project-self-check.md)。原自检未调用 Provider、未读取本地作品正文/译文/profile/凭据；其设计待批/门禁未实现状态已由本续办更新。

## 未完成与待确认

- L2：负责人已选择隔离本地 AI 首审，检查日中质量、双版本 ruby/旁点、标题和换行；低置信、冲突及无法自动检查的阅读器呈现再升级人工。此前探索审阅曾接触 reviewer-only 参考，不能作为 L2 结果。
- L4：runner 到本机 mock 的执行已通过。确认后 TTY 执行、真实网络/API 和真实翻译待验证。
- L5/L6：由配置所有者确认实际接收方、外发类别授权和当前运行条件；核实 Gemini tokenizer 的近似匹配是否适用；JOJO profile 声明来源日期 2026-12-12 晚于当前日期，须核实。凭据、连通性、模型身份、额度、价格与真实服务能力未知。
- 当前忽略区试点没有 `Knowledge/` 目录；runner 要求完整 bundle 绑定的已审核全书 summary，并启用 reviewed chapter knowledge/glossary 门禁。未提供时返回 `full_book_knowledge_required`，E2E 已覆盖拒绝路径。需按现有知识候选/审核流程准备并审批材料，不能把 TTY 合成 review 当作知识批准。
- 当前非秘密 API pool 诊断：profile schema v14 有效但低于代码 v15；JYQF `gemini-3.6-flash` tokenizer compatibility 为 approximate，JOJO `gpt-6.1-terra` 为 unknown，exact-tokenizer selector 无匹配项。显式允许近似 tokenizer 时，知识职责可绑定登记并通过离线预检，但不构成精确能力或服务端验证。两个 active pool grants 都含 `source_text`、`translation_text`、`book_knowledge`，仅是本地授权声明；Decision/Embedding 绑定也存在，实际是否启用须按项目 config 核对。费用/usage 未知，金额上限按用户决定不设置。
- 真实 Provider 翻译和独立双语质量验收未进行。金额上限按用户决定不设置，但其他按次、token、安全、来源及审核门禁仍有效。
- 此前 JYQF 调用记录对账按用户明确要求排除在范围之外。
- 会话记录和项目文档都支持用户已选择 L4 方案 B、金额预算上限暂不设置、以 AI 辅助减少常规人工审阅。负责人已批准安全架构 B 和 AI-first L2 设计。AI 审阅不替代配置所有者授权确认。
- 工作流安全阻塞：请求与发布 fail-closed 拒绝屏障已接入，但本地分类器、bundle/payload-bound `allow` 回执、OS 隔离、AI L2 reviewer 和资格评测尚未完成。真实内容继续被代码拒绝。见[安全设计](../docs/superpowers/specs/2026-12-09-local-ai-content-safety-and-l2-review-design.md)。

## 后续工作边界

1. 核对当前 HEAD 与工作区；若本轮安全门禁改动尚未提交，复查完整 diff 和 staging 范围后本地提交。
2. 之后评估本地模型/runtime、分类策略、合成评测门槛及 Windows/Ubuntu 出站网络与文件隔离。模型/系统资格达成前不处理或发送真实作品内容。
3. 实现并验证 bundle/payload-bound 分类回执后，再实现隔离的本地 AI L2 日中和格式评审；ReviewerOnly/答案材料不得进入 reviewer 上下文。只把低置信、结果冲突及无法自动验证的阅读器呈现问题升级人工。
4. 内容安全门禁与上述配置确认完成后，按既有候选审核流程准备并审批 bundle-bound 全书 summary、chapter knowledge 和 glossary；当前离线预检使用 approximate tokenizer 且无价格数据。
5. 前置齐备后，先复验当前 TTY 计划、review、receipt 与选话范围，再按 episode ID 受控执行；记录可得 usage、费用、失败与人工质量结果。
6. 若后续修改代码或测试，复跑定向与全量验证，更新[开发与验证](../docs/development.md)和本交接；真实 Provider、AI L2、人工升级和部署只按实际证据报告。
