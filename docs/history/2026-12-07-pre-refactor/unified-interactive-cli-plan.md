# 统一交互 CLI/TUI 开发计划

## 2026-12-02 当前 Windows 基线与续接顺序

- `已验证` 当前源码 profile 版本为 v15。Windows 统一入口、四种生成协议（Chat Completions、Responses、Anthropic Messages、Google Interactions）、职责级 reasoning intent、独立 Gemini Decision/Embedding 配置，以及官方模型目录预览/同步均已有本地测试或隔离 TTY/loopback 验证。它们证明项目本地契约，不证明真实 Provider 兼容性或模型质量。
- `已验证` 最近一次完整官方目录 dry-run 与正式同步（2026-12-01）成功：264 个模型、277 份文档；当时四条 API 池 model ID 均匹配到公开资料。xAI 源已转到其 canonical `docs.grok.com` 文档 host；两个无法识别的详情保持未登记。覆盖限于八家声明的第一方来源与可枚举资料，并非全网穷尽，也不证明第三方 endpoint 的实际上游映射；详见[项目现状](project-status.md#2026-12-01-官方目录刷新与-gemini-decision-1-契约)。
- `本轮 Windows 续验` API/协议/catalog 定向集合 655 项运行、1 项跳过、0 失败；目录同步菜单经真实键盘 TTY 选择 dry-run，fake process runner 验证固定 argv 与无 shell 调用；“当前 API 池同步并登记”的确认路径也由隔离 runner 覆盖。其 TUI smoke 没有访问站点或 Provider；后续完整 catalog 网络检查与正式登记见[最新开发记录](development.md#2026-12-01-xai-官方文档迁移与全目录正式刷新)。
- `K5 当前状态` synthesis v2 的 request/prompt、evidence-scope、provenance、review receipt、publisher、runtime 和 freshness 契约已接入。`map` 必须绑定请求输入内的正确候选及其精确 evidence，并有语义支持；`exclude` 必须说明理由；缺失或含糊时 `escalate` 并阻断恢复。retry-0006 的 request hash 仍绑定旧 v1 prompt，只能经逐项审核和 recovery receipt 标为 `legacy_response_reviewed`；不得追认为 v2 响应。retry-0007 因 `finish_reason=length` 被拒绝发布，真实响应 checkpoint 保持失败状态。K5-4 已完成正式 create-only 发布和运行时加载验证；K5-5 尚未开始。详见[当前项目状态](project-status.md#2026-12-02-k5-正式知识发布状态最新)。
- `实施顺序` 保留旧 request、failure 与 response checkpoint，不改写 Provider 响应、不放宽 evidence 校验、不自动重试截断响应。K5-5 前置是 88 话完整计划内容审批和翻译质量验收；retry-0007 授权已消费，任何后续 Provider 请求都须单独授权，并在同一次 PowerShell 网络命令中配置 Clash 代理。并行剩余项是 Ubuntu TTY/Secret Service 与真实 Provider/作品质量验收；mock 和本地 CLI 测试不代替这些验收。

## 2026-11-29 Windows 统一入口官方模型目录同步

- `已实现` `/api-catalog-sync` 同时注册为菜单项和 slash command，调用现有 `configure_api_pool.py --sync-public-model-catalog`。四种模式分别为当前 route 预览/同步与完整目录预览/同步；预览默认选中，正式同步要求额外确认。完整模式显式追加 `--all-model-details`；调用使用固定 argv，不经过 shell。
- `安全边界` 同步读取已校验 profile 的非秘密 route 字段和固定第一方公开资料，不读取 API Key/Credential Manager、不访问 Provider endpoint；dry-run 使用同步器既有临时缓存语义，正式同步写公开目录快照和核验后的非秘密 binding。该功能由用户在统一入口显式启动，不后台扫描。
- `已验证` `tests.test_translator_cli` 143 项运行、1 项 Windows 能力跳过、0 失败；Windows keyboard TTY smoke 实走主菜单到预览选项，假 runner 校验固定 argv；受影响源码和测试 `py_compile`、`git diff --check` 通过。smoke 未联网或读取 profile/凭据。
- `边界` 公开目录仍只覆盖已声明的八家固定第一方来源及各自当前可枚举页面；结构化字段、第三方 endpoint 映射与真实模型质量仍有限制。详见[模型目录与当前 route 登记](model-provider-configuration-plan.md#2026-11-29-官方目录身份修正与当前-api-池登记)。

## 2026-11-29 Windows API/TUI 当前状态

- `已验证` R8c-1 至 R8c-5 的本地 Windows 配置/runtime 阶段完成；Chat Completions、Responses、Anthropic Messages、Google Interactions 均有隔离 profile、能力匹配/unknown 与 loopback 请求验收。Google `xhigh` 仅作为精确 route 能力登记后的原生值，Decision 1 和 Embedding 2 仍走各自专用 API。
- `已验证` 当前工作树整仓单测 1,692 项通过、9 项 Windows 能力跳过；loopback mock E2E 7 项通过。模型目录/binding/capability store/UI 定向测试最近一次 88 项通过；Windows reasoning-intent TTY smoke 使用隔离 profile 与合成凭据通过。均未证明真实 Provider 能力或作品质量。
- `配置所有者确认` 用户确认 JYQF `gemini-3.6-flash` 映射到 Google `gemini-3.6-flash`。安全 capability reader 另读到 max input 1,048,576、max output 65,536、context null；此 capability 的 `source_kind=unknown`，无 tokenizer artifact/hash。严格 helper 返回 `API_DIAG_TOKENIZER_UNKNOWN`，不是 capability 缺失；`/knowledge-plan` 仍未运行。
- `本地 tokenizer 复核` 当前 `google-genai 3.6.1` 的实验性 `LocalTokenizer` 未登记 `gemini-3.6-flash`，不把 3.5 的 tokenizer 映射推定给 3.6；见[本地 SDK 复核](development.md#2026-11-29-k5-知识-route-tokenizer-与计数接口复核)。
- `下一步` 取得适用于精确模型且来源/hash 可复验的本地 tokenizer artifact；若采用 Google 官方 `countTokens`，须另行确认 Google 接收方、允许发送的数据类别/用途和预算，再实现及验证远端计数路径。映射确认不构成项目文本外发授权；此前不读取章节正文、不运行 K5 Provider 调用。

## 2026-11-28 R8c-5 Windows TTY 与四协议组合验收

- `已验证` 新增 `tests/run_windows_reasoning_tui_smoke.py`，在隔离 `LOCALAPPDATA` 下通过真实 Windows keyboard TTY 向导保存 v15 职责意图、登记合成 route 能力并执行 loopback runtime 请求；四种生成协议各自验证 supported 原生字段与 unknown 时省略字段。
- `已验证` 四协议 runner、242 项定向回归、1,609 项整仓单测和 7 项 mock E2E 全部通过；记录的具体命令与隔离边界见[开发记录](development.md#2026-11-28-r8c-5-windows-tty-与四协议组合验证)。
- `边界` 未访问真实 API 池或 Provider。能力声明是本地 fixture，不代表真实 endpoint 兼容；拒绝授权相关契约由既有配置测试覆盖。Ubuntu TTY/Secret Service、真实服务兼容性、生产部署和质量收益仍未验收。

## 2026-11-28 R8c-4 职责推理意图 runtime

- `已实现` 仅在实际路由四元身份精确命中 capability registry、状态为 supported 且证据等级不是仅配置者自述时，将 profile 中对应职责意图映射至协议原生字段。fallback 依其自己的身份再次查询；拒绝/未知时省略字段并保留服务默认。
- `已实现` runtime helper 同时供 `UnifiedAgent`、知识抽取/层级综合、知识审核执行器使用；有效生成选项进入抽取 ledger 或审核请求哈希，profile/能力变化时在发送前停止。
- `已验证` 定向回归 443 项通过，覆盖四协议、route mismatches、unknown/unsupported、无映射、低证据、profile 摘要过期、primary/fallback、知识抽取 ledger 与审核恢复哈希；整仓单测 1,609 项运行、退出码 0，mock E2E 7 项通过。受影响文件编译及 `git diff --check` 通过。
- `后续` R8c-5 的 Windows TTY 组合验收已完成，见本文顶部；后续从 K5 知识 route capability 登记断点继续。

## 2026-11-28 R8c-3 API profile 职责推理意图

- `已实现` API profile schema v15 新增职责级内部推理意图；v1–v14 可读，普通旧 profile 编辑不自动迁移。仅 `/api` 管理菜单中的显式设置与确认才升级既有 profile。runtime 已于 R8c-4 增量实现，状态见本计划顶部。
- `已验证` Windows keyboard TTY 在隔离 `LOCALAPPDATA` 中创建 synthetic profile、保存初译 High 并重新打开回读；profile/凭据字段、无 endpoint 请求及临时 Credential Manager 引用清理均由 runner 校验。跨配置/协议/runtime/CLI 定向回归 556 项运行、1 项能力跳过；整仓单测 1,598 项、9 项能力跳过；mock E2E 7 项通过。
- `历史状态` 此项本身不证明 endpoint 支持模型推理设置；R8c-4/5 的精确 route join 与 TTY loopback 组合验收已在本文顶部记录。

## 2026-11-28 Gemini 联合评估 CLI/TUI 入口

- `已实现` 注册 `/tm-model-ablation-evaluate`，菜单和 slash 命令共用 `translator_cli.py` 命令表与 dispatch；要求分别选择匿名 Embedding、baseline Decision、candidate Decision 数据，split 默认 development，held-out 需显式选择，并在固定 argv 子进程启动前确认。
- `安全边界` 数据须为仓库外普通文件；可选章节分组 sidecar 同样受路径限制。工具只在本地读取匿名 gold，不加载 API profile/凭据、不联网、不修改评测输入；空路径、路径不合规或拒绝确认均不启动子进程。
- `已验证` CLI + evaluator 定向测试 138 项运行、1 项 Windows 能力跳过；联合评测相关 65 项通过；整仓单测 1,551 项运行、9 项能力跳过。dispatch 子进程集成测试和 `tests/run_windows_tm_model_ablation_tui_smoke.py` 均通过；后者经真实 Windows keyboard TTY 菜单运行 evaluator，临时 gold 输入哈希保持不变。mock E2E 既有结果为 7 项通过，本次未重跑。
- `边界` 该入口运行的是离线评估器，不发送模型请求、不改变 RAG 排序或 Embedding snapshot。真实 Google、检索收益和译文质量仍未验证；G3 前置见[路线图](roadmap.md#2026-11-28-e2-gemini-联合离线评测工具)。

## 2026-11-28 Embedding 2 probe TTY token 摘要

- `已实现` `/api` 的 saved-binding Gemini Embedding 2 测试成功后，在 Windows TUI 显示同一输入的 `countTokens` 预检数量；和 D1 SDK usage 分开标注。
- `已验证` Windows keyboard PTY loopback 显示 8 tokens；定向 API pool/probe 202 项、整仓单测 1,530 项（9 项 Windows 能力跳过）及 mock E2E 7 项通过。profile 不变，使用 synthetic credential，外部请求为 0。
- `边界` 不能从 token 数推算费用；loopback 不证明真实 Google、召回或译文质量。详细证据见[开发记录](development.md#2026-11-28-embedding-2-probe-显示预检-token-数)。

## 文档状态与基线

- 状态：`部分实现`（Windows 统一入口、四种文本生成协议 API 向导、本地合成闭环及 profile v15 职责意图配置已实现；当前配置含 10 个生成/复核职责绑定槽位，其中复杂复核为可选，另有可选终审绑定。Windows TTY 已验证 profile v15 意图保存/回读、Google loopback 路径及职责意图到四协议 runtime 的组合路径。真实 Provider/作品验收、Ubuntu 人工 TUI/Secret Service 验收与部署未完成）
- 调查日期：2026-12-02
- 当前复核基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `b0978ff9f0ba2c9052e2e619c063b357352b1bee`（ahead origin 4）；工作区含与翻译工作流相关的既有修改，本轮继续保留，未暂存或提交。K5 的当前实现与验证状态见[项目现状](project-status.md#2026-12-02-k5-正式知识发布状态最新)和[当前交接](2026-11-15-translation-workflow.md)。
- 原计划基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `b0a4f3d24fc5809e133a824ff81d03d7ea773a82`。2026-11-21 复核基线：同分支，HEAD `006b1c5cf4b32b49a4b74cbf1e096be60b95e39c`。
- 2026-11-22 实施基线：同分支，HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1`；本轮新增统一 CLI 文件和依赖声明，保留工作区中原有 API 池及文档修改。
- 本文记录后续实现计划和已完成增量；未标为已验证的阶段仍不代表完成。
- 2026-11-21 复核时工作区无 tracked 修改，只有既有未跟踪文件 `downstream_freshness_ai_index_refreshed_2026-11-17.json`；本轮未打开或改动该文件。后续工作必须重新检查 Git 状态，不得覆盖或清理用户现有变更。

## 2026-11-28 Windows TUI D1 配置与 trial 集成验证

- `已验证` `.venv\Scripts\python.exe tests\run_windows_tm_decision_trial_tui_smoke.py --loopback-configure-and-send` 实走统一 CLI 的 `/api` Gemini Decision 配置，保存临时 profile 后继续 `/tm-decision-trial` development split，确认后发送一条 synthetic 请求。
- SDK 只向本机 loopback 发送一次 `/v1beta/decisions`；harness 核对 profile v14 binding、grants/tier/origin 字段、Key 不泄漏、trial input 未变、checkpoint 合法、无正文/凭据 artifact 与 intent 清理。smoke 输出 `PASS`，外部 Provider 请求数为 0。
- tier=`paid`、origin=`overseas` 与 query/标签均为合成夹具，不能当作真实项目层级、模型来源或质量验证。G3 的获准数据、独立标签、接收用途、预算和预设门槛仍未满足。
- 同一工作树整仓单测为 1,528 项运行、9 项能力跳过，mock E2E 为 7 项通过。总计划仍为`部分实现`；真实 Provider/语义质量和 Ubuntu TTY/D-Bus 验收仍未完成。

## 2026-11-27 Windows API 向导隔离与 Google loopback TTY 复验

- `已实现` `tests/run_windows_api_pool_tui_smoke.py` 的 direct API-wizard 场景现在用进程内 stub 拦截 `translator_cli.run_session`。误选“继续到工作流菜单”会立即失败，不会启动工作流或读取真实 profile；由 `run_translator.py` 启动、且已设置临时 `LOCALAPPDATA` 的 unified-dispatch smoke 不受影响。
- `已验证` Windows 键盘 TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe-google` 完成已保存 synthetic profile 管理、Google Interactions 模型目录查询、方向键选择并保存模型、一次合成生成，拒绝进入工作流后正常退出。Harness 校验本机 loopback 各有一次 `GET /v1beta/models` 与 `POST /v1/interactions`；未连接 Google。
- `已验证` Windows 键盘 TTY 隔离 profile v14 的 Gemini Decision 1 / Embedding 2 binding 保存/回读和 SDK loopback 单请求通过；Embedding 返回 768 维合成向量，Decision 响应由本机 harness 合成。未连接 Google。D1/Embedding/RAG/trial/evaluator/shadow 定向回归 12 个模块、222 项通过。
- `已验证` 本轮整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1483 项运行、9 项 Windows 能力跳过、0 失败（160.525 秒）；本轮 mock E2E `.venv\Scripts\python.exe tests\run_tests.py` 为 7 项通过、0 失败（228.201 秒，退出码 0）。日志中的内容过滤和段落数错配堆栈来自预期负向 fixture。`git diff --check` 通过。
- `配置恢复记录` 一次早期 TTY 操作误确认进入了工作流菜单；当前 API profile 被自动从 schema v3 迁移到 v6。随后从迁移工具自动生成的 v3 备份恢复原 profile，备份保留。仅核对恢复文件与备份的长度/时间戳相同（各 1625 bytes）；未计算散列作独立字节校验。向导路径可能将既有凭据载入当时进程内存；未打印、记录或复制凭据值，未发送 Provider 请求。之后所有验证均使用隔离临时 profile。
- `边界` 上述 Windows 与 loopback 结果只证明本地交互、请求序列化和 harness 断言；不证明真实 Google endpoint、权限、计费、模型身份或翻译质量。真实 profile 和凭据没有参与成功复验。
- `下一步` 后续 TTY/API 管理测试继续使用隔离 profile；未经配置所有者核验，不删除保留的 schema v3 备份。G3 真实模型质量仍需获批数据、接收端/用途授权、预算、独立标签和预设门槛。
- 详情见[开发记录](development.md#2026-11-27-windows-api-向导隔离与-google-loopback-tty-复验)和[当前交接](2026-11-22-unified-cli.md#2026-11-27-windows-api-向导-smoke-保护与-profile-恢复)。

## 2026-11-26 API 池 v11 知识审核职责与整仓复验

- `已实现` API profile v11 增加 `KNOWLEDGE_REVIEW_MODEL`，配置、最小 grants、runtime 环境、知识候选审核入口和只读 diagnostics 已接通；旧 profile 缺少该绑定时回退 `PROOFREAD_MODEL`。v1–v11 可读取，读取不自动迁移，显式职责重分配后才写为 v11。
- `已修复` 重分配测试和 Windows API smoke 中按旧职责顺序/v10 编写的 fixture；没有改变 profile 自动迁移策略。
- `已验证` API pool/diagnostics/runtime、Windows API smoke、CLI 与知识审核回归 297 项运行、1 项能力跳过、0 失败；整仓单测 1410 项运行、9 项能力跳过、0 失败（146.498 秒）。
- `未验证` 本轮未实跑 v11 新建 profile 的 Windows PTY smoke 或 mock E2E；没有 Google 请求。Gemini Decision/Embedding 质量、费用、真实延迟与召回收益仍待 G3。

## 2026-11-26 Gemini RAG 异步调用与集成回归

- `已修复` RAG async TM lookup 此前在事件循环中直接执行同步 Embedding/Decisions SDK；现在把检索与模型调用放入线程池。取消时等待已启动工作收尾，保留审核 TM、类别授权、D1 请求意图、观测和 cosine fallback 契约。
- `已验证` `tests.test_rag_engine_unit` 与 `tests.test_pipeline_contracts` 206 项通过；整仓单测 1386 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。新增测试覆盖模型调用期间事件循环可推进及取消收束。结果不证明真实服务兼容性或质量。
- `已验证` 本机 venv 是 Python 3.14.7、`google-genai` 3.6.1、`prompt-toolkit` 3.0.53；`pip check` 无依赖冲突。
- `阶段状态` Windows 本地阶段 0–4 的核心入口/API/协议/合成工作流与集成验证已有实现及本地证据；总计划仍为`部分实现`，因为真实 Provider/作品质量、人工审核与发布、Ubuntu TUI/Secret Service 和部署未验收。详细断点见[当前交接](2026-11-22-unified-cli.md#2026-11-26-最新续接点gemini-rag-异步模型调用)。
- `下一步` 若要继续真实 K5/翻译质量闭环，需配置所有者核对私有 endpoint/profile/额度、数据所有者提供获准 development/held-out 数据及标签、明确接收用途和费用门槛；不得据 synthetic/loopback 证据发送项目内容或宣称质量提升。

## 2026-11-26 Windows Gemini 本地交互复验

- `已验证` 当前 checkout 的 `tests\run_windows_api_pool_tui_smoke.py --embedding-binding` 真实键盘 TTY 选择 768 维并保存/回读 Gemini Embedding 2 profile v9 binding，确认普通 API route、grant 与独立凭据引用边界；endpoint 请求为 0。完整单测为 1328 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。详见[维度配置检查点](development.md#2026-11-26-gemini-embedding-2-输出维度配置)。
- `已验证` `tests\run_windows_tm_decision_label_tui_smoke.py` 真实键盘 TTY 经统一菜单运行盲标，生成 trial v2 与共享 worksheet receipt 的 0–4 score sidecar；随后 trial dry-run 成功，Provider 请求为 0。
- `已验证` `tests\run_windows_api_pool_tui_smoke.py --loopback-probe-google` 真实键盘 TTY 经统一 API 管理菜单完成 Google Interactions 模型目录查询、方向键选模与保存，以及固定合成生成；Harness 精确核对 `/v1beta/models` 与 `/v1/interactions` 请求各一次。endpoint 仅为本机 loopback，使用隔离 synthetic profile/key。
- `已验证` `--loopback-generation-429-google` 在统一 TTY 下收到 mock HTTP 429，显示 `rate_limited`，单请求失败关闭且不重试；保存的 profile 字节和路由配置不变。
- `已验证` 当前 Windows checkout 又分别经真实键盘 TTY 重跑四协议成功路径、Google 空模型目录手动 fallback 和 429 边界；定向回归 157 项通过。官方版本复核确认默认 `/v1/interactions` 是 v1 稳定路径，Models API 仍列 `/v1beta/models`，现有协议代码无需更改。详见[2026-11-26 复验](development.md#2026-11-26-windows-api-四协议-与-google-interactions-版本复验)。
- `部分实现` 这些结果关闭了本机 Windows D1 标注与 Embedding binding 管理的当前交互缺口；不改变真实 Provider、Ubuntu/D-Bus、dirty-worktree CI 或项目质量验收状态。

## 2026-11-26 API 池 v10 独立返工职责

- `已实现` API 向导新增 `REWORK_MODEL`，贯通 profile、最小 grants、运行时、定向返工执行器与诊断；新建 profile 使用 v10，旧 v1–v9 不自动迁移，用户明确重分配后才升级。完整基线、变更与 v10 回退风险见[统一 CLI 交接](2026-11-22-unified-cli.md#2026-11-26-最新续接点api-池-v10-定向返工职责)。
- `已验证` Windows TTY 新建双 API profile，绑定七项职责、确认两组 grants 并保存/回读 v10；API pool/diagnostics/runtime/pipeline 定向回归 320 项通过，返工/审阅/编排回归 100 项通过、1 项平台能力跳过。整仓单测 1391 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。
- `下一步` 继续审计 Metadata translation 与 knowledge review 的实际调用点和授权边界，确定它们是否需要独立 profile role；R8 复杂模型绑定与风险/复杂度路由保持后续独立阶段。Gemini Decision/Embedding 的真实 G3 仍需获准数据、接收用途/类别授权、预算和预设门槛。

## 2026-11-24 CLI/TUI 与 API 向导实施状态

本节覆盖用户本轮指定的统一交互入口与 API 向导范围。`已实现` 表示本地代码有对应路径；`已验证` 仅表示下列测试/命令结果，不表示真实 Provider、用户私有配置、语义质量或部署验收。

2026-11-25 API 协议复核：Google Interactions 默认生成使用稳定版 `/v1/interactions`，模型目录使用 `/v1beta/models`，显式 v1beta generation URL 保留 beta；四协议/API pool/probe/pipeline 定向回归为 292 项通过。Windows 键盘 TTY 已分别为四协议完成首次配置、schema v6 保存/回读、模型目录选择和 loopback 合成生成；详见[协议配置 TTY](development.md#2026-11-25-windows-api-四协议-tty-配置保存与回读复验)与[W4 loopback TTY](development.md#2026-11-25-windows-api-四协议-w4-loopback-tty-验收)。

2026-11-25 知识候选 Windows 增量：修正 AI edition 摘要与归档摘要误比较，knowledge provenance/review 持续保留双摘要；模型能力登记和知识计划接受共享的四协议列表。Windows 统一 CLI knowledge TTY loopback smoke 与 312 项定向回归通过，失败前置检查现场保留。验证边界和准确命令见[开发记录](development.md#2026-11-25-windows-知识候选双摘要与-tty-闭环)。

2026-11-25 Google binding 管理 TTY 增量：已保存 API 池菜单现支持 Gemini Embedding 2 配置/轮换/停用；Windows 键盘 smoke 验证 profile v8、`source_text`/数据层级保存、Embedding credential 清理，以及停用后 Gemini Decision 和普通 API route 保留。API pool 单测 108 项、整仓非 E2E 1287 项（9 项 Windows 能力跳过）、mock E2E 7 项通过。没有调用真实 Google endpoint；完整限制见[Embedding 管理检查点](development.md#2026-11-25-windows-gemini-embedding-2-已保存配置管理-tty)。

2026-11-25 已保存 API 协议编辑增量：API 管理菜单明确提供 endpoint、协议和 model ID 编辑，保存摘要准确列出变化；仅切换协议时保留 endpoint grant、Key、model-origin evidence 和 route assignments。Windows TTY 已对 Chat Completions、Responses、Anthropic Messages、Google Gemini Interactions 四种目标协议分别实走 schema v6 synthetic profile 保存与回读，没有请求 endpoint；API pool/protocol/probe 定向回归 150 项通过。当前完整 Windows 非 E2E 为 1288 项运行、9 项能力跳过、0 失败；loopback mock E2E 为 7 项通过。此项验证本地 profile 生命周期，不证明具体 Provider 支持所选协议。详见[协议编辑 TTY 检查点](development.md#2026-11-25-windows-已保存-api-协议切换-tty)。

2026-11-25 Gemini 评测入口增量：统一 CLI/TUI 提供 D1 与 Embedding 2 的离线评估动作；仓库外匿名 JSON、开发/留出 split 选择及独立确认后，固定 argv 启动现有聚合器，不加载 profile/凭据或联网。D1 可选传入仓库外 human-score sidecar；Embedding 不读取此 sidecar。两个 evaluator 都默认只输出 development，并接受单 split 或合并文件，因此可在 held-out 采集前先评估 development。当前 D1 sidecar CLI/evaluator 定向回归 145 项运行、1 项 Windows 能力跳过、0 失败，新增统一 dispatch 的真实本地子进程回归；标注键盘 TTY 重跑通过。真实金标数据及模型质量仍未验证。详见[Decision 评分校准记录](development.md#2026-11-25-gemini-decision-人工评分校准)。

2026-11-25 Gemini Decision 标注增量：统一 CLI/TUI `/tm-decision-label` 在 Windows 本机从仓库外 worksheet 随机显示候选并采集 relevance/translation-faithfulness 与 0–4 人工复用分，生成 trial-input v2 和评分 sidecar；确认摘要显示并预检两个新文件。不读 API 凭据、不联网。定向测试与键盘 TTY 验收见最新[Decision 评分校准记录](development.md#2026-11-25-gemini-decision-人工评分校准)。回执中的 reviewer 标签未经身份认证，尚无真实人工 gold set。

2026-11-26 Gemini Decision 受控采集增量：统一 CLI/TUI `/tm-decision-trial` 提供本地 dry-run、二次确认发送、development freeze、`sent_unknown` 人工消歧；输入和结果目录均须为仓库外普通路径。固定 argv 启动现有试验脚本，发送前摘要列出 query/原文/译文、Google 接收方、授权类别和预算提醒，脚本仍保留 `SEND` 或精确消歧确认。138 项 CLI/trial 定向测试通过、1 项平台能力跳过；Windows 键盘 TTY 实跑 synthetic dry-run，未读取 profile/凭据、未写结果、未访问 Provider。详细验证见[开发记录](development.md#2026-11-26-gemini-decision-trial-统一-clitui-受控采集入口)。

2026-11-26 Gemini Decision 双人标注一致性增量：统一 `/tm-decision-agreement` 接受两份仓库外 0–4 人工评分 sidecar，固定 argv 调用本地聚合器；要求审核者声明不同且 worksheet、split、protocol、实验和候选覆盖一致。只读取 sidecar，不读取含原译文 trial 文件或凭据、不联网；输出 Cohen κ/二次加权 κ 等聚合值，不裁决/合并标签。κ 在退化分布下返回 `null`；reviewer 声明不证明身份或审核独立性。详见[Decision 排序评测](../../decision-ranking-evaluation.md#双审核者一致性)。

| 阶段 | 目标、交付物与依赖 | 验收与验证 | 风险、回退与状态 |
| --- | --- | --- | --- |
| 0 现状基线 | 基于 HEAD `634e83b` 和当前工作树盘点入口、profile v14、业务适配器和现存修改；确定统一注册表与既有脚本作为业务边界。 | 已通过代码/测试契约核对；无数据库迁移。v14 对齐标注/初译实际携带 TM 原译上下文的三类 grant 要求；v1–v13 保留历史 grants，不自动扩权。成功 smoke 使用隔离 profile；一次误入工作流造成的本机 profile 迁移已从自动备份恢复并保留备份，详见 2026-11-27 检查点。 | 保留既有 dirty changes；不读受保护作品 freshness JSON。`已验证`。 |
| 1 交互框架 | `run_translator.py` 启动器、统一命令注册、菜单/slash 路由、共享键盘选择器、行模式回退、会话内项目路径和固定 argv 子进程适配。依赖现有业务脚本。 | 方向键过滤/滚动/取消/编号回退、42×16 虚拟菜单和 API 列表导航单测通过；Windows PTY 实际 42×16 启动主菜单、滚动退出并恢复终端；显式 `--line-mode` 在 TTY 下仍强制编号模式的回归通过；Windows 默认键盘 TUI 本轮已实际走过完整 API 向导、职责列表、Down/Enter 选择第二 API、W4 不联网继续、拒绝保存、工作流菜单及会话退出；新增 `tests.test_cli_pty` 会在 Ubuntu CI 中以 42×16 PTY 启动真实菜单并检查退出/终端恢复；Linux 用例当前只在 Windows 验证了预期跳过。 | TUI 不支持时回退行模式；会话上下文退出即丢弃。`已实现`。 |
| 2 API 向导与本地诊断 | 复用 `scripts/configure_api_pool.py`；当前 schema v15：生成协议字段自 v6 起、Google binding 自 v8 起、Embedding 2 输出维度自 v9 起、职责扩展至可选 `COMPLEX_PROOFREAD_MODEL` 自 v13 起，v14 对齐标注/初译实际授权类别，v15 保存可选职责级内部推理意图。v1–v14 可读取，旧 profile 普通编辑不自动迁移；仅用户显式配置并确认才升至 v15。缺授权时在读取 Key 前拒绝，只有显式确认必要授权后才保存新版本。API 项维护、职责/备用重分配、Key/来源/授权规则。D0/D2 `/api-diagnose` 为本机只读检查；D1 `/api-capabilities` 维护 endpoint/model/protocol 精确匹配的非秘密能力声明；D4 将能力声明绑定知识计划、生成与审核路径；W4 按 Chat Completions、Responses、Anthropic Messages 或 Google Interactions 协议显式查目录或发送一次合成文本请求，目录失败/空结果时可离线手动输入。首次配置和新增 API 的来源保持 `unknown`；只有在 API 管理中依据可信资料单独登记来源证据时才改变分类。Base URL 变更视为新接收端，重新授权当前职责的最小类别，并要求新 Key 或明确同意复用旧 Key。 | `tests.test_api_pool` 覆盖迁移/保存失败/凭据引用/职责与协议约束、职责重分配/取消/冲突、Key 收集时序、endpoint 更新授权与失败回滚；reasoning-intent tests 覆盖 v1–v14 兼容、v15 保存、普通编辑不升级、取消/失败原样保留；line-mode 和键盘 selector 使用隔离凭据桩。Windows TTY harness 覆盖四协议配置与探测、隔离 profile v15 意图保存/回读、Gemini Decision 1/Embedding 2 binding 与 loopback、已保存池新增/编辑/移除/重绑、来源登记、能力声明、协议迁移和统一 `/api` dispatch 合成闭环。协议单测覆盖四协议请求/响应映射、结构化 JSON、endpoint/auth 和失败边界。 | 本地验证见本表第 4 阶段与[2026-11-27 Windows Google loopback TTY 检查点](#2026-11-27-windows-api-向导隔离与-google-loopback-tty-复验)及[开发记录 R8c-3](development.md#2026-11-28-r8c-3-api-职责推理意图配置)。这些验证不证明真实服务兼容性或翻译质量；真实 endpoint、Ubuntu TTY 与 D-Bus 仍待验收。`部分实现`。 |
| 3 业务入口 | 按既有契约接入来源导入/采集、双版本准备/校验、计划/审批、Provider 翻译、AI 与人工审核/发布、元数据 M0–M4 计划/生成/导入/审核/发布/EPUB candidate、知识候选/审核/人工发布、TM 候选/审核/发布和 EPUB candidate。 | 保存 profile 由 Provider action 按需加载；临时 API 配置可在隔离配置子进程选择继续后留在该会话，业务脚本仍以固定 argv 子进程运行。 | 执行入口有参数/取消/确认/失败覆盖；Provider 操作先本地预检后单独确认。已保存 profile 直接续会话时菜单前不读 profile/Key；管理 profile 才进入加载/迁移流程；具体 Provider action 在确认后读 vault。临时 profile 由当前隔离会话传递，内部 session 标记会剔除。HTTP consent 按 endpoint/本次运行再次确认。Windows TTY 已实走本地 synthetic `/source-import` → `/source-check`、`/editions-prepare` → `/editions-check`、`/knowledge-review-prepare` → synthetic summary decision → `/knowledge-publish`、`/tm-review-prepare` → synthetic pair decisions → `/tm-publish-reviewed`，以及未保存 API 配置 → 4 Chat + 1 embedding → review record/prepare/finalize → publish → `/epub-candidate`；译文/知识审核回执、发布 snapshot、reviewed summary/TM artifact 与 EPUB sidecar、来源 lineage、哈希、ZIP/container/spine 均经核对。Provider 翻译、计划审批和 metadata M0–M4 synthetic TTY 链也已覆盖。 | 写入仍由底层脚本控制；未知 Provider intent 不自动重发；失败后保留 artifact 供核查。synthetic review 不等于人类审核；真实 Provider 调用、真实项目映射/语义验收、真实 metadata M2/M3/M4 和 consumer 仍未验收；Ubuntu Python 3.14 与真实 D-Bus 交互也未验收。`已实现`。 |
| 4 集成回归与交接 | 固化工作流说明、验证结果和断点；同步项目现状、路线图与 API 向导计划。 | 最新记录（2026-12-02）：整仓单测 1,794 项通过、9 项 Windows 能力跳过，loopback mock E2E 7 项通过；均不证明真实 Provider 或作品质量。Windows K5 TTY/loopback smoke 仅向本机 mock 发送请求。K5-2 的新 synthesis v2/evidence contract、provenance、审核回执、发布门禁、只读诊断和 receipt-bound legacy recovery 已接入；retry-0006 仍是旧 v1 请求、retry-0007 截断响应失败关闭。K5-4 已完成正式 create-only 发布和运行时加载验证。 | 人类语义审核、Ubuntu PTY/D-Bus、外部 consumer、部署、真实 Provider 与作品质量仍未验收。K5-5 等待 88 话计划完整内容审批及翻译质量验收；approximate tokenizer 不满足 strict/exact gate。retry-0007 授权已消费，任何新 Provider 请求需新授权并遵守同次 PowerShell 代理注入。D1/Embedding 质量与生产收益仍须满足 G3 门槛。`部分实现`。 |

2026-11-24 最新复验补充：当前完整非 E2E 回归为 1165 项运行、9 项跳过、0 失败（132.921 秒）；mock E2E 为 7 项通过、0 失败（222.199 秒）；API/CLI/TUI 定向回归为 302 项、4 项跳过。TM 路径修复及 TM/知识概要 TTY 验证之后的回归见[开发记录](development.md#2026-11-24-windows-知识概要审核发布-tty-闭环)。

### 2026-11-24 Windows 默认键盘 TUI API unified dispatch

- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-temporary-probe` 从 `run_translator.py` 默认键盘菜单进入 `/api`，完成 API/职责配置、grant 确认、一次 loopback 合成 Chat、拒绝保存、继续到工作流菜单并退出嵌套和外层菜单。
- Harness 断言只发生一条固定合成 Chat 请求，profile 和 capability registry 均未持久化。此前 API 到翻译/审核/发布/EPUB 的业务闭环使用 line-mode TTY；本次证明键盘 TUI 配置与临时会话入口，不声称键盘模式下已跑过完整翻译流程。
- 仅使用 Windows 临时 `LOCALAPPDATA`、合成 Key 和 `127.0.0.1` mock；未访问用户 profile、Credential Manager、公网或真实 Provider。W5 仍需 endpoint/数据类别/预算授权和 Ubuntu/D-Bus 环境。

### 2026-11-24 Windows 默认键盘 TUI API profile 保存

- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --unified-keyboard-save-profile` 从默认主菜单进入 `/api`，完成 API/职责/grant 配置、保存 schema v6 profile、Credential Manager Key 回读，并继续退出工作流菜单。
- 使用临时 `LOCALAPPDATA` 和 synthetic Key；profile 无 Key 明文，随机凭据与临时 profile 已清理。没有选择 endpoint 探测，故不代表 Provider 可用。

本轮 API/CLI 定向回归已重跑，整仓非 E2E 结果沿用此前记录；可复现命令、保存/不保存 profile 的 TTY 闭环及当前下一步见[开发记录](development.md#2026-11-24-windows-saved-profile-api-翻译-tty-完整复验)、[审核发布闭环](development.md#2026-11-24-windows-临时-api-配置到审核发布-tty-闭环)与[当前交接](2026-11-22-unified-cli.md)。

### 已登记模型能力与 Provider 运行时连接

`已实现` `/api-capabilities` 通过固定 argv 调用 `configure_api_pool.py --manage-capabilities`，该模式复用 `api_pool_diagnostics.load_api_profile_routes()` 的 profile 解析和 schema 校验，向能力 UI 只提供 base URL、request model、protocol 与来源分类白名单。API profile 中 credential reference 不会被复制到 settings，模式不调用 `load_profile()`、`read_secret()` 或 `activate()`。能力注册表为 profile 同目录 `model-capabilities.json`，按 provider ID、request model ID、endpoint SHA-256 和 protocol 精确绑定，原子写入；Tokenizer 在 Windows 仅允许本地盘上的非链接普通文件并限制为 64 MiB，记录文件 SHA-256。来源引用拒绝本地绝对路径、URL 凭据和明显 token/key 字段；profile 与 grants 不随登记改变。

`已实现` `/api-diagnose` 读取 sibling registry 并只显示精确匹配登记的限额、来源类型/日期、tokenizer 文件名及匹配状态。registry 缺失、能力字段未知、tokenizer 缺失/无效或 hash 不符均保持未知/不匹配；登记值不是上游认证事实。

`已实现` D4 将知识预算 preflight 接入 registry：统一 CLI 只读解析已验证 profile，优先取 `KNOWLEDGE_MODEL`，旧职责 profile 回退 `PROOFREAD_MODEL`，精确绑定 provider/model/endpoint fingerprint/protocol。只读计划脚本也会自行重读登记并校验 model/tokenizer/context/output 输入，不信任 CLI 传入的身份声明。调用数、字符量、安全余量和消息开销仍需操作者输入。有 profile 但能力缺失/错配时停止，不允许退到手工声明；无 profile 时保留 legacy 环境变量/手工路径并明确标为未验证。生成在最终确认后、凭据读取前再检查 registry digest；子进程取凭据前复核 route，且每个 bounded 请求在写入 `sent_unknown` intent 前再核对当前 registry 与实际 route。失配不发送且不创建 intent。Tokenizer 文件在执行启动与加载时完整校验，逐请求核对不重复解析 tokenizer。

`已实现` 2026-11-24 将 registry 绑定扩展到知识审核：`/knowledge-review-plan` 与 `/knowledge-review` 按 `PROOFREAD_MODEL` 角色解析能力，不再误用知识抽取职责；存在有效 API profile 时自动取模型、tokenizer、context/output limits，调用次数、安全余量和消息开销仍由操作者设置。只读审核脚本复核 provider/model/endpoint fingerprint/protocol/capability digest 与 tokenizer SHA；得到外发确认后，执行脚本在读取 Key 前再次核对登记和实际 Provider route。profile 存在但审核能力缺失、错配或在两阶段间变化时失败关闭；没有 API profile 时保留旧手动声明模式并标为未验证。该绑定只是配置者登记，不证明 endpoint、模型生产方或能力真实。

未通过统一 CLI 提供 capability identity 的旧脚本直调不宣称受登记保护。

### 已保存 profile 的 Provider 运行时连接

`已实现` `api_pool_runtime.py` 将 `api_pool_store.load_profile` 的当前职责/fallback 池路由、类别 grant、embedding 与凭据引用转成单次子进程环境；未使用的 API 槽位和 Key 不会进入子进程。只在 `/translation-run`、`/translation-ai-review`、`/knowledge-generate`、`/knowledge-review`、`/tm-embedding-candidate` 完成本地预检并取得外发确认之后读取保存 profile；其他菜单动作及只读预检不解密凭据。profile 不存在时使用原有环境路由。公网 HTTP 每次分别确认，profile/vault 错误和取消均阻止子进程，父 CLI 的环境变量不被修改。

`已实现` `/api-diagnose` 是 TUI 菜单和 slash 命令中的只读本机入口：1 MiB 上限、UTF-8/重复 JSON 键检查、schema/职责/grant/来源摘要和 endpoint scheme+host 脱敏；不调用 `load_profile()`/Credential Manager，不联网、不写文件。未登记 tokenizer、context、调用和费用信息均报告为未知，不将 endpoint 响应或来源声明说成实际验证。

`已验证` D1 接入前的 API/CLI/selector/runtime 定向回归为 178 项运行、4 项 Windows 平台能力跳过；D1 接入后扩展至 202 项运行、4 项跳过、0 失败。完整非 E2E 单测为 1070 项运行、9 项跳过、0 失败；相关静态检查通过。既有 loopback mock E2E 最近一次结果为 7 项通过，本轮未重跑。结果只证明本地/合成路径；真实 endpoint、私有 profile 和真实业务内容仍未验收，续接点见[当前检查点](2026-11-22-unified-cli.md)。

### 当前菜单动作

`translator_cli.py` 注册 48 个业务动作（`MENU_OPTIONS` 共 51 项，另含帮助、命令输入和退出），并复用固定 argv 启动底层脚本。覆盖来源采集及本地导入；双版本准备与校验；计划预览、保存、审核模板和审批；已批准翻译执行、单话 AI reviewer/rework 与发布、批量发布、EPUB candidate；元数据计划/候选生成或导入/审核/批准发布/EPUB candidate；知识预算、候选生成、Provider 证据审核、人工审核和 reviewed artifact 发布；TM provenance、Decision、Embedding 及 Decision x Embedding 联合离线评估、embedding candidate、人工审核模板与 reviewed snapshot；API 配置、`/api-diagnose` 本机只读诊断、`/api-capabilities` 非秘密能力登记、`/api-catalog-sync` 显式公开目录预览/同步和项目会话上下文。离线评估要求仓库外匿名数据，默认只输出 development，held-out 须显式选择；不读取 profile/凭据或联网。无当前实现的动作不以可用状态展示。

### 2026-11-24 元数据 M0–M4 统一 CLI 接入

- `已实现` 六个命令复用既有 M0–M4 脚本和数据目录契约：`metadata-prepare`、`metadata-generate`、`metadata-import`、`metadata-review`、`metadata-publish`、`metadata-epub-candidate`。计划、候选和审核记录沿用项目会话上下文；输出文件采用简单 JSON 文件名并由底层工具 create-only 创建。
- `已实现` Provider 生成只显示脱敏 route 信息，要求 model origin 明确为 `overseas`、API 职责和 `source_text` 授权有效，并且 endpoint/model/protocol/capability/tokenizer 精确匹配；未知/国内来源在预算预检前被排除，不读取凭据。预算预检不读凭据、不联网、不写文件；核验输出状态、模型/tokenizer、调用/费用上限、字段和批次数、估算费用及零调用/写入后，另行确认才重新核验 route 并加载保存 profile。报告异常或 route 改变时停止；底层 intent/checkpoint 的未知响应不自动重发。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_api_pool_diagnostics tests.test_metadata_translation -q`：161 项运行、1 项平台跳过、0 失败。覆盖计划/导入/审核两步/批准发布/EPUB 参数绑定、来源分类过滤、route/capability 变化、预算报告与请求上限错配；`py_compile` 与 `git diff --check` 通过。
- `已验证` Windows 键盘 TUI 已在隔离 synthetic verified bundle 上实走 `metadata-prepare`，create-only 写入含 8 个 pending 字段的来源绑定计划；计划不含章节正文且 Provider 调用数为 0。可复跑入口见[开发记录](development.md#2026-11-24-windows-metadata-m0-verified-bundle-tty-smoke)。
- `已验证` Windows 键盘 TUI `metadata-generate` 已用临时 schema v6 profile、匹配的 tokenizer/capability 和 loopback API 完成 M1 合成闭环：本机单请求覆盖 8 个字段，候选摘要/来源绑定验证通过并保持 `review_pending`，源计划字节不变且章节正文未进入请求。profile 与密钥写入仅使用临时目录和内存 stub；来源类别仅为合成 fixture 声明。复跑及完整回归见[开发记录](development.md#2026-11-24-windows-metadata-m1-loopback-tty)。
- `已验证` Windows 键盘 TTY 另实走 M1 `metadata-import` 和 M2 `metadata-review` prepare：完整 synthetic manual translation 导入为 8-field `review_pending` candidate，再创建所有检查为 `pending` 的来源绑定模板。没有 reviewer/时间、审核回执或发布；临时 profile/capability registry 未创建。复跑见[开发记录](development.md#2026-11-24-windows-metadata-m1-import-与-m2-pending-review-template-tty)。
- `已验证` Windows TTY 对 all-pending 模板实际尝试 M2 finalize 与 M3 publish，两步均被拒绝；stderr 拒绝标记、无 receipt/artifact 和模板未变均由 harness 断言。未伪造 reviewer 或通过决定。详见[拒绝路径记录](development.md#2026-11-24-windows-metadata-pending-review-finalize-与-publish-refusal-tty)。
- `已验证` Windows TTY 实际进入 M4 `metadata-epub-candidate`，在缺少 approved metadata artifact 时按 `FileNotFoundError` 拒绝；无 EPUB 输出/overlay，输入 catalog 字节不变，失败发生于 Pandoc 前。仅 M4 拒绝分支通过，未证明成功构建。详见[拒绝路径记录](development.md#2026-11-24-windows-metadata-m4-missing-artifact-refusal-tty)。
- `已验证` 后续 Windows TTY 合成成功路径已补齐：import 8-field candidate、创建 pending template、由 harness 写入明确的 synthetic review fixture、CLI finalize receipt、publish metadata artifact，并由 Pandoc 3.9.0.2 构建 EPUB candidate。Harness 校验 lineage、sidecar/hash、ZIP/container/spine、原 catalog 不变及 overlay 清理；复跑见[开发记录](development.md#2026-11-24-windows-metadata-m0m4-synthetic-tty-成功路径与-catalog-校验)。
- `已验证` M4 catalog 的 CLI 提示和前置校验已明确相对路径契约；绝对路径拒绝测试通过。CLI/metadata/EPUB builder/book bundle 组合回归为 187 项运行、1 项跳过、0 失败。这里的 Pandoc 成功只证明 synthetic candidate 路径，不等于真实项目 EPUB 验收。
- `未验证` 未以真实项目 bundle、译文或人类审核结果完成 M2/M3/M4；Notion、epubcheck、阅读器/consumer 未接入或未运行。synthetic review fixture 不代表人类语义审核或真实批准；loopback 与 manual-import 不代表服务兼容、模型身份或译文质量。

已保存 API 池的管理子菜单提供“重新分配职责与回退”和“清除整个 API 池及其引用凭据”：前者可只改六项职责、可选终审和备用绑定，不要求新增或移除 API，并重新汇总授权；后者显示清理范围、要求输入完整 `CLEAR`，成功后结束本次配置会话。独立非秘密模型能力 registry 不属于该清理范围。

### 2026-11-24 Windows API 池清空入口

- `已实现` `/api` 管理已保存 API 池时，可以清除整个 profile、版本化迁移备份及其引用凭据。精确确认不匹配时回到菜单、现有配置不变；成功后不续入工作流，避免继续用已清除 Key。非秘密模型能力 sibling registry 保留。
- `已实现` 清理沿用 `api_pool_store.clear_profile()` 的停用与 pending 清理机制。删除凭据失败会保留恢复记录；用户可退出并重跑 `.venv\Scripts\python.exe scripts\configure_api_pool.py --clear-all` 继续清理。
- `已验证` Windows TTY `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --clear-all` 从临时双 API profile 实走滚动菜单、`CLEAR` 确认、profile 与内存 vault 清空和会话退出，并断言 sibling 模型能力 registry 字节不变。API 池专项 83 项通过；API/CLI 回归 238 项运行、4 项跳过；完整非 E2E 单测 1130 项运行、9 项跳过，0 失败。mock E2E 本轮未重跑，真实 profile/Provider 未访问。

### 2026-11-24 API 职责重分配增量

- `已实现` 管理现有 API 池时可独立重分配职责和备用，不需通过新增/删除 API 间接调整。
- `已验证` 此增量时 `.venv\Scripts\python.exe -m unittest tests.test_api_pool -q` 为 79 项通过；Windows 交互 TTY 完成真实方向键/Enter 流程与临时 profile 回读。后续 API 凭据时序、endpoint 更新 TTY 及最新回归见下方 `2026-11-24 Windows API 配置授权时序与 endpoint 编辑`，避免将此历史计数当作当前值。
- 未读取私有 profile/Key 或枚举已有 Credential Manager 条目，也未访问网络/真实 Provider。API 池模块中的两个既有 Windows 平台测试仅对随机合成凭据执行写入、读取和清理。完整 suite 数值已从 2026-11-23 历史快照更新为 2026-11-24 当前工作树结果。

### 2026-11-24 Windows API 首次保存与 endpoint 编辑

- `已实现` 首次配置先完成生成职责数据类别授权和可选 embedding 配置，再读取生成 Key；拒绝授权时不读取生成 Key。
- `已实现` 编辑已保存 API 的 Base URL 时按新接收端重新确认当前职责/fallback 的最小类别；要求新 Key 或明确授权复用旧 Key。拒绝或保存失败不改 profile；endpoint/model 变化重置来源为 `unknown`，schema v6 不变。
- `已验证` API 池专项 81 项通过；API/CLI 组合 236 项运行、4 项跳过；完整单测 1128 项运行、9 项跳过；mock E2E 7 项通过（552.916 秒），均为此前同一生产源码工作树结果。Windows TTY 命令 `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --new-profile` 从空目录配置两个 API，实走 `INITIAL_MODEL` Down/Enter 选择 secondary 和双 Key/grant 保存；`--endpoint-edit` 实走既有 endpoint 授权与 Key 轮换；新增 `--migrate-v5` 实走显式迁移。三类场景均通过临时 profile/vault 重载断言。新增迁移场景后的 API 池/探测回归 102 项通过；harness `py_compile` 与 `git diff --check` 通过。
- 未读取、迁移私有 profile/Key，未枚举 Credential Manager 或访问真实 Provider。Ubuntu TTY/Secret Service、dirty worktree hosted CI 与真实服务仍待验收。

TM 审核脚本支持可选 `--ai-root`、`--edition-manifest`、`--ai-index`；传入 AI 根时先用完整 edition index 验证构建来源映射，并在模板准备/快照发布的领域复验中继续使用。若项目上下文提供 AI 根目录，输入 `-` 可改按 archive source 核验。`tests.test_apply_tm_review` 覆盖两种写动作共用映射；未传 AI 根时维持 archive-source 模式。

### 2026-11-23 历史验证快照

- `.venv\Scripts\python.exe -m unittest tests.test_apply_tm_review tests.test_tm_review tests.test_tm_provenance_unit tests.test_translator_cli -q`：107 项运行、1 项 Windows 能力跳过、0 失败。
- `.venv\Scripts\python.exe -m unittest tests.test_credential_store -q`：11 项运行、2 项 Windows 平台能力跳过、0 失败。
- `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_credential_store tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：153 项运行、4 项平台能力跳过、0 失败；包含来源证据登记/清除回归。
- API 向导 Ctrl+C/EOF 状态与统一入口恢复测试 4 项通过；此前阶段相关回归为 164 项运行、4 项平台能力跳过、0 失败。Windows TTY 从统一菜单进入 API 子进程后，在隔离 `LOCALAPPDATA` 下取消并返回菜单。
- `.venv\Scripts\python.exe -m unittest tests.test_cli_pty -v`：Windows 上 1 项按平台跳过；新 Linux PTY 子进程 smoke 已加入 `scripts/run_unit_tests.py` 自动发现范围，Ubuntu 执行待 CI 验收。
- `.venv\Scripts\python.exe scripts\run_unit_tests.py`：加入 API 诊断和损坏 endpoint 边界回归后的完整结果为 1046 项运行、9 项平台能力跳过、0 失败（116.909 秒）；包含 profile 诊断、真实 line-mode 子进程、API 向导取消/EOF、42×16 selector、隔离向导保存、来源证据管理、凭据清理恢复及 Linux backend 合成回归。
- `.venv\Scripts\python.exe tests\run_tests.py`：本机 loopback mock E2E 7 项通过（229.018 秒）、退出码 0；content-filter 和段落数错配日志来自负向 fixture。
- 最后源码增量后的补充检查：变更 Python 文件 `compileall`、`pip check`（`No broken requirements found`）、`git diff --check` 通过；完整单测和 E2E 均在该源码状态下通过。本轮 Windows PTY 实际启动 TUI、用 End 选中退出并观察到终端恢复；行模式 `/help` 和 `/quit` 也再次实际执行。

剩余验收：Ubuntu Python 3.14 TUI 与新增 Linux PTY smoke 的实际 CI 结果、Linux D-Bus Secret Service 实际解锁与保存、当前 dirty worktree hosted CI；当前用户 profile/凭据迁移；真实 endpoint 协议/授权和受控书籍试译；候选的人工语义审核及产品部署。Windows 42×16 PTY、API 新建/职责选择/endpoint 编辑与隔离凭据保存路径已实际走通；Linux 使用合成 keyring backend 测试 fail-closed、路径权限和 profile 保存，未连接真实 D-Bus。当前完整单测和定向回归以 `2026-11-24 Windows API 配置授权时序与 endpoint 编辑` 的 1128 项全量单测为准；更早计数属于历史阶段记录。测试不调用真实 Provider，也不读取私有 profile 或书籍正文。无需启动 Web 服务；该产品入口是本地 CLI。

### 2026-11-23 Windows 交互取消复验

- API 子向导在 Ctrl+C 时返回专用取消状态 `130`，EOF 保持为未完成输入错误；统一菜单对两种状态分别处理。
- 新增 4 项状态/恢复测试通过；相关 CLI/API 回归 157 项运行、4 项平台能力跳过，完整非 E2E 1025 项运行、9 项平台能力跳过，loopback mock E2E 7 项通过。
- Windows TTY 从菜单启动隔离 `/api` 子进程，在输入处取消后恢复主菜单。真实用户 profile、系统凭据和 Provider 均未访问。外层终端宿主在 Ctrl+C 后报告码 1；应用 session 返回 0 由自动化测试确认。
- 本增量将本文较早 1021 项单测和 220.903 秒 mock E2E 结果替换为上述最新结果；未改变 Ubuntu PTY、真实 D-Bus、dirty worktree hosted CI 或真实 Provider 的未验收状态。

## 2026-11-23 K5 候选生成与可恢复执行接入

- `已实现` 新增 `/knowledge-generate`。它收集同一轮预检/执行所需的来源、bundle、tokenizer、模型、预算、项目/配置和候选运行 ID；先运行 `plan_knowledge_extraction.py`，输出通过后再单独要求 Provider 外发确认。执行使用固定 argv 和 `shell=False`，声明类别 `source_text` 与 `book_knowledge`，未确认时不启动执行脚本。
- `已实现` bounded 脚本现在要求显式 `--project` 或 `--config`，并在提取前核对 `RAW_DIR`、`AI_EDITION_ROOT`、`SOURCE_MANIFEST_PATH`、实际 Provider request model、plan tokenizer SHA-256 和候选目录。候选路径必须是已选项目 `Knowledge/Candidates/<run-id>` 的直接子项；软链接/junction 和其他路径均拒绝。`CHAPTER_MAP` digest、当前 verified bundle identity、provider ID/endpoint digest、类别和完整预算写入 run identity，提示词只参与请求摘要计算、不写入 intent。
- `已实现` `knowledge_extraction_execution.py` 为每个请求在网络调用前原子新建 intent；取得并通过当前批次 schema、evidence、来源覆盖与 token budget 校验后，原子保存 response checkpoint。跨进程锁覆盖每个请求及其 Provider 调用；bounded 客户端将 `max_retries=0`。同一 run 的有效 checkpoint 可复用，intent 存在而 checkpoint 缺失时拒绝重发。三份草稿采用原子 create-only；恢复时只有字节完全相同才复用，全部完成后写 `complete.json`。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit tests.test_translator_cli -q`：99 项运行、1 项平台能力跳过、0 失败。合成覆盖有效检查点复用、未知响应不重发、并发锁、批次失败恢复边界、项目/模型路径绑定、CLI 固定 argv 和两段确认。`py_compile` 通过；没有真实 Provider 调用、真实 tokenizer 预检或真实作品文件读取。
- `部分实现` 阶段 3 的候选执行、逐证据审核与 reviewed 发布契约已通过全书合成闭环；真实试点候选、人工语义判断和当前 bundle-bound reviewed 知识发布尚未完成。未知 intent 没有 CLI 重置/裁决动作；必须先人工核对 Provider 侧状态，不能自动换新 run 重发。没有经过匹配 tokenizer/model/context、活动 route/allowlist 和费用输入的真实预检或外发。

## 2026-11-23 K5 逐证据审核执行接入

- `已实现` 新增 `/knowledge-review`，复用现有审核脚本的只读预检，并在有效预算报告后单独确认 Provider 外发。命令固定收集候选目录、当前 verified bundle、AI/人读来源、tokenizer、实际 request model、预算和项目/JSON 配置；执行使用固定 argv、`shell=False`，只把状态、决定计数和报告路径写入终端。
- `已实现` `scripts/review_knowledge_candidates.py --execute` 要求显式 `--project` 或 `--config`，核对配置的 source root、AI root、manifest、实际 Provider request model 和 `Knowledge/Candidates/<run-id>` 直接子目录。执行复用现有 `PROOFREAD_MODEL` 路由，检查 `source_text` 与 `book_knowledge` 授权，保留 endpoint 的 HTTP opt-in，并将 SDK `max_retries` 设为 0。
- `已实现` 每个审核 run 有跨进程文件锁；每批发送前 create-only 保存 `sent_unknown` intent，审核决定通过结构/预算校验后写入含 request SHA-256 的 checkpoint。匹配 checkpoint 可恢复；intent 存在而 checkpoint 缺失时失败关闭、不自动重发。最终报告仍不自动发布知识，且明确 `candidate_completeness_assessed=false`、`independent_reviewer_established=false`。
- `部分实现` 审核调用代码、菜单和 glossary/summary reviewed publisher 已有本地合成串接验证；尚无真实候选/Provider 审核结果或未知 intent 人工裁决命令。tokenizer/model/context、实际 route/allowlist/费用和 reviewer 独立性需另行核验；不能把 AI 报告本身当作独立审核或知识批准。

## 2026-11-22 首批入口实施记录

本节记录首批入口完成时的功能快照；后续菜单增量和当前连接范围以本文较新的续接记录及“当前功能状态”表为准。本节中“尚未接入”的表述只描述该快照时点。

- **阶段 0：`部分实现`**。当前 Windows Python 3.14.7 虚拟环境安装 `prompt_toolkit 3.0.53`；本机交互终端已实测方向键移动、Enter 选择、中文菜单、命令输入和返回菜单。Ubuntu Python 3.14、窄窗口、Ctrl+C 中断和其他终端仿真器尚未验证。
- **阶段 1：`部分实现`**。新增根入口 `run_translator.py`；菜单与 slash 命令共用 `translator_cli.py` 注册路由，现有动作有 `/api`、`/status`、`/help`、`/menu`、`/quit`。无 TTY 或显式 `--line-mode` 时使用逐行菜单。
- **阶段 2：`部分实现`**。`/status` 仅检查本地 API profile 文件是否存在，不读取其内容、不读取凭据，也不验证端点。`/project` 与 `/project-clear` 设置或清除当前进程内的路径上下文；后续表单显示这些值作为默认项，允许单次动作覆盖，退出时丢弃。`/source-check` 核验显式来源根目录下 manifest 列出的文件哈希；`/editions-check` 收集归档、catalog、人读版、AI 版路径及可覆盖的 manifest/index，原文读取上限默认为 128 MiB；`/translation-plan` 只读预览 AI 话目映射；`/translation-plan-save` 通过底层 `--plan-only --plan-output` create-only 保存计划；`/translation-review-template` 读取计划和已索引人读版文件并生成全为 `pending` 的内容无关模板；`/translation-plan-content-review` 逐话显示哈希校验过的 raw/AI/human 版本，把决定逐项原子写入可续审工作文件，不创建回执；`/translation-plan-approve` 验证已完成的 full-content review、展示映射并要求输入完整计划 SHA-256 后 create-only 写本地回执。写动作显示读取范围/目标并使用固定 argv 与 `shell=False`；计划、模板、回执拒绝已有目标，内容工作文件可在契约校验后续写；失败/中断后提示检查目标。内容审阅和审批不调用 Provider/网络，但会在终端显示已验证的本地章节版本；回执 reviewer 字段是未经认证的声明。`/knowledge-plan` 显式收集 bundle、tokenizer、模型声明、可覆盖的 manifests 和调用预算；`/knowledge-review-plan` 做只读证据/预算预检；`/knowledge-generate` 和 `/knowledge-review` 在只读预检后分别要求独立 Provider 确认；`/knowledge-check` 与 `/tm-check` 核验当前来源和段落映射，不加载项目配置。K5 真实 Provider 执行、reviewed 知识发布、正式翻译、译文 AI reviewer/rework 及 EPUB 动作仍未验收。
- **阶段 3：`部分实现`**。菜单和 `/api` 调用原有 `scripts/configure_api_pool.py`，通过固定脚本路径和 argv 启动子进程，继承标准输入/输出/错误流，保持隐藏 Key 提示与现有凭据边界。为保护已保存配置，本轮只以路由测试验证调用契约，没有实际重新运行向导或发出 Provider 请求。
- **2026-11-22 API 职责/来源增量：`部分实现`**。profile v5 增加模型生产方来源证据；v1–v3 可显式拆分职责并升级到 v5，v4 可显式只升级来源字段。迁移备份不含 Key，复用凭据引用；旧 profile 未迁移时高暴露调用按 unknown 拦截。向导不连接 Provider；来源规则和定向验证见[R6 开发记录](development.md#2026-11-22-r6-来源分类与高暴露门禁)。
- 定向验证：`tests.test_translator_cli tests.test_source_manifest tests.test_source_editions tests.test_knowledge_extraction_plan` 联合运行 73 项通过；覆盖固定 argv、空格/Unicode 路径、拒绝确认、取消/中断、预算参数校验和底层来源/预算契约。`py_compile`、两个来源/知识预检 CLI 的 `--help` 和 `git diff --check` 通过。没有用真实 tokenizer 对书籍 bundle 执行预检。较早的 API 池/流水线回归及本机菜单交互证据见[开发与验证](development.md#2026-11-22-统一入口首批实施)及[检查点](2026-11-22-unified-cli.md)。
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

## 2026-12-02 Windows 计划完整内容审阅

- `已实现` `/translation-plan-content-review` 已接入统一命令表与 slash 路由，可从模板创建独立工作文件或续审同一文件；每项变更决定后原子保存，`q`/EOF/中断路径保留可恢复状态。失败项要求填写理由。CLI 不创建审批回执，批准命令仍重新验证 full-content review 和计划摘要。
- `安全边界` 终端会展示当前 hash-verified raw/AI/human 章节文本；工作文件不覆盖 plan、template、人读索引，拒绝链接，并不得放入绑定的 `SourceArchive/`。审批后继续由既有 create-only 回执规则把 review SHA 绑定到 plan。
- `Windows 缺陷` 以 UTF-8 bytes 原子写入解决 Windows 换行转换造成的复审 SHA 不匹配。
- `已验证` 定向 218 项通过、2 项因 Windows 链接能力跳过；Windows TTY synthetic smoke 完成新命令和后续 schema v3 审批，相关 Python 编译、CLI `--help` 与 diff 检查通过。真实 88 话的内容和语义审批仍未完成。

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

本节保留初始方案核验的架构说明；统一入口当前可用动作、平台边界和本次验证以本文顶部 2026-11-27 检查点及[开发与验证](development.md#2026-11-27-windows-api-向导隔离与-google-loopback-tty-复验)为准。下文“建议架构与交互”中的命令分组是早期候选设计，不是当前命令清单。

### 当前功能状态

| 主题 | 状态 | 当前证据 |
| --- | --- | --- |
| 技术栈与交付 | `已实现` | 项目为 Python 本地 CLI。入口、数据流和模块职责见[架构与边界](../../architecture.md#当前结构)及[模块职责](../../architecture.md#模块职责)。 |
| 功能入口 | `已实现` | `scripts/` 中有多个独立入口，包括 `run_kakuyomu_workflow.py`、`run_ai_translation_workflow.py`、`configure_api_pool.py`、来源/清单验证、知识抽取、审阅发布、TM 和 EPUB candidate。多数脚本提供 `main()` 并自行解析参数；具体调用关系以[架构与边界](../../architecture.md#模块职责)为准。 |
| API 配置 | `部分实现` | `run_translator.py` 的 `/api` 和菜单动作调用 `scripts/configure_api_pool.py`；当前 profile schema v15，支持 Chat Completions、Responses、Anthropic Messages、Google Interactions 四种文本协议、10 个生成/复核职责绑定槽位、可选终审/Embedding/Decision 独立 binding、共享键盘选择器、API 项维护和职责级 reasoning intent。v14 对齐标注/初译的实际授权类别，v15 保存可选 reasoning intent；v1–v14 不自动升级。缺授权时在读取 Key 前拒绝；来源未知时高暴露请求拒绝。Windows 已验证 profile v15 与四协议 loopback TTY 路径。真实 endpoint、真实 profile/凭据验收及 Ubuntu TTY/D-Bus 仍未完成。 |
| 常驻界面 | `部分实现` | 键盘 TUI、slash 命令、行模式回退和来源、翻译、AI/人工审阅发布、知识、TM、EPUB candidate 等业务动作均已接入；当前本地全量回归和 mock E2E 通过。跨平台人工 TUI、真实 Provider/作品质量及部署仍未验收。 |
| 依赖与打包 | `部分实现` | `requirements.txt` 现有依赖上增加 `prompt_toolkit>=3.0.53,<4`；当前 `.venv` 使用 Python 3.14.7 并已安装 3.0.53。未发现 `pyproject.toml`、`setup.py` 或打包入口；Ubuntu Python 3.14 的安装和交互尚未验证。 |
| 部署与验证 | `部分实现` | 没有应用容器、云服务或独立服务部署清单。GitHub Actions 在 Ubuntu/Windows Python 3.14 执行依赖检查、`scripts/run_unit_tests.py` 和 loopback mock E2E；CI 不验证真实服务或翻译质量。见[开发与验证](development.md#持续集成)。 |
| 路线图关系 | `部分实现` | [路线图阶段 5](roadmap.md#阶段-5交互与部署条件阶段) 已包含本地统一 CLI/TUI 的局部实现；全功能、跨平台及部署验收仍未完成，不据此启动其他部署形态。 |

### 事实边界

- `docs/architecture.md` 是模块和数据流的主索引；`README.md`、`docs/project-status.md` 和 `docs/roadmap.md` 提供产品形态、状态与阶段定位。
- 脚本数量及存在不等于这些功能已经可从新界面安全自动化；每项需检查参数、前置条件、写入范围和交互行为后才能注册到菜单。
- 当前本机缺少某个 TUI 包只能证明调查环境未安装，不证明该包在目标平台不兼容。
- 当前工作树的完整测试和交互验证结果见本文顶部实施状态及[开发与验证](development.md)；没有连接 Provider、执行真实来源采集或部署操作。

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
- API 需要既有已保存配置时调用 `configure_api_pool.py` 的加载路径。统一入口以固定 argv 在隔离子进程启动向导；用户确认继续后，该子进程进入统一工作流菜单。未保存配置只在该隔离会话内有效，Provider 动作继承本次路由环境且跳过旧 profile 重载；退出时丢弃。父级 TUI 不读取 Key，业务脚本仍按固定 argv 在受控子进程运行。
- API Key 继续由隐藏输入收集，不读取、回显、记录或加入命令历史。Windows 使用 Credential Manager；Linux 使用显式 Secret Service backend，并要求 XDG profile 目录仅当前用户可访问。密钥环缺失/锁定时不降级到明文或其他自动选择的 backend。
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
- **验收**：密钥使用现有隐藏输入，不进入父 TUI/历史/日志；拒绝授权或最终确认时零 Provider 子进程启动；选择“配置后继续”后，配置与后续工作流菜单在同一隔离 CLI 子进程内，临时配置不得被旧 profile 覆盖，内部临时态标记不得传给业务脚本；缺失知识、配置或授权时保留后端 fail-closed 行为。`--line-mode` 从父入口传到隔离会话。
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

- **未验证**：Ubuntu Python 3.14 上 TUI、API 子进程交互和真实 Secret Service 解锁/持久化；本地 Windows 环境没有可用 Ubuntu/D-Bus 会话。
- **已实现**：Linux 仅使用 keyring Secret Service backend 和 XDG profile path；缺少服务/权限过宽时失败关闭。CI 合成用例覆盖代码路径，但不能证明具体桌面环境的 D-Bus/密钥环可用。
- **未知**：macOS 与其他未支持平台的 profile 和凭据持久化。未支持平台只允许当前进程内临时配置，不提供持久化保存选项。
- **默认决定**：首版不记忆跨会话项目路径；如后续需要，再以独立决策评估隐私和配置位置。
- **默认决定**：单用户、本地、单项目上下文、前台顺序任务；不支持并发后台任务和跨会话恢复。
- 若阶段 0 发现脚本的参数/副作用与本文假设不符，应先更新命令注册表和本计划，再接入对应菜单项；不得以统一界面名义改变既有业务行为。

## 文档关系

- 当前技术结构、脚本职责与数据边界以[架构与边界](../../architecture.md)为准。
- 当前操作命令、环境与测试入口以[开发与验证](development.md)为准。
- 项目阶段状态和验收进度以[路线图](roadmap.md)为准。
- `/api` 向导的字段精简、协议/profile 兼容、模型目录可信度及职责 API 方向键选择方案见[模型与 API 配置方案](model-provider-configuration-plan.md#2026-11-23-api-配置向导与职责选择体验优化)；这里只维护统一入口到向导的调用边界，不重复维护表单细节。
- 本文只定义统一本地交互层的目标和实施工作包，不取代上述权威文档，也不证明任何阶段已经完成。
