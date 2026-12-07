# 项目现状

本页按当前状态优先记录；较早的日期条目是其记录时点的快照，不能覆盖本节。通用验证环境、命令及边界见[开发与验证](development.md)。

## 2026-12-02 K5-5 计划内容审阅被阻断（当前）

- `当前审阅` 映射决定 88/88 为 `pass`；AI edition 与 human edition 各 87 项 `pass`、1 项 `fail`，内容审阅未完成，翻译计划未获当前有效审批。工作文件 `projects/祝福のネトラレラ/Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-19.codex-full-content-review-2026-12-02.json` 的 SHA-256 为 `a19453a8ba210aa6723f99122804f9f5e9a8281d98ebdf99bb6586b39840c27e`，绑定 plan SHA `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`。发现一个内容安全阻断项后停止；review 文件中的其他既有 `pass` 值未在本轮重新核验，不视为本轮新确认。
- `旧回执失效` 旧 schema v3 回执 SHA-256 `a2dc3d13fcfc9013663db51e4afdce479418dcea0bde95ed207edda50784c335` 绑定旧 review SHA `523197e400a883e264b59394360579e80768221f91453a82e6ce97f3627471a9`。它与当前 review SHA 不同；当前验证器已拒绝该回执。重跑内容审阅会清除统一 CLI 会话中的旧回执引用，旧 JSON 未修改。
- `执行门禁` schema v3 回执验证现在要求调用方提供经完整内容模板验证得到的当前 review SHA，并逐字节摘要比较。统一 CLI 与 `scripts/run_kakuyomu_workflow.py` 在 AI edition 执行前重新验证当前 review 和 human index；不完整或含 `fail` 的 review 不会进入 Provider 执行。未创建新审批回执或翻译 run。
- `验证边界` 本次只读取计划、review 决定和回执元数据做 SHA 绑定验证；未重新读取或输出小说章节正文。Provider calls=0、network requests=0。逐话审阅停止后未作全书语义通过结论。

## 2026-12-02 K5 正式知识发布状态

- `K5-2 契约与失败恢复` synthesis v2 request/provenance/review/publisher/runtime/freshness 契约、只读诊断和 receipt-bound legacy recovery 已接入。checkpoint 诊断完整校验 retry 祖先链，并明确 request SHA 只做跨文件一致性校验、未重算原始 payload。真实 retry-0006 仍绑定旧 v1 prompt，仅能作为经审阅的 `legacy_response_reviewed` 知识来源；retry-0007 因 `finish_reason=length` 保持失败关闭，不得映射或发布。
- `K5-3 候选审核` v7 glossary 54/54 项 evidence-bound 决定为 approved；summary 回执覆盖 88 话。自报 reviewer 字段不是身份认证。
- `K5-4 reviewed 知识发布` `已完成/已验证`。标准 create-only publisher 已生成正式 `Knowledge/Glossary_reviewed.json`（54 项）与 `Knowledge/STORY_SUMMARY_reviewed.json`（88 话）。只读当前计划 `ready_for_review`、bundle `verified`、完整 source map 88 项；正式 summary loader 与 reviewed glossary 的 RAG runtime 均接受当前 bundle。具体 SHA 与映射修复见[开发记录](development.md#2026-12-02-k5-4-正式知识发布与运行时映射修复)。
- `旧请求身份边界` 两份知识的 provenance 明确保留 `legacy_response_reviewed`，来源 retry-0006 的 v1 prompt/request hash；正式发布不将它追认为 v2 Provider 响应。`complete.json` 未创建，retry-0007 的失败 checkpoint 未改。
- `验证` 当前映射/管道/workflow/API pool 定向 359 项通过；证据契约、只读诊断、审核、provenance、恢复与 freshness 定向 189 项通过；只读项目 runtime load 成功。新增章节级 summary lineage 回归通过；完整 mock E2E 为 7 项通过（259.193 秒），整仓单测为 1,794 项通过、9 项 Windows 能力跳过。全程没有调用真实 Provider。
- `下一阶段` K5-5 受控翻译仍未开始；当前 88 话内容审阅未完成且旧审批回执不再匹配。需先由编辑流程处理被阻断内容，并生成新的完整审阅和审批回执。Tokenizer 为 approximate，实际 JYQF 上游映射和费用未知；retry-0007 授权已消费，后续 Provider 请求需单独授权并按同次 PowerShell 网络命令配置 Clash 代理。

## 2026-12-02 K5 综合契约与恢复审计状态（历史快照）

- `K5-2 契约接入` `已实现/已验证` synthesis v2 request hash、item-level candidate/evidence lineage、provenance、两类审核 receipt、glossary/summary publisher、运行时 bundle loader 和 freshness audit 现共用 contract 校验。legacy `legacy_response_reviewed` 还必须通过绑定旧请求/响应与恢复结果的 recovery receipt 检查。
- `旧 checkpoint` retry-0006 的 request SHA 绑定 `candidate-lineage-v1`；测试证明 v2 payload 与旧 checkpoint 不匹配，禁止将旧响应作为新契约响应复用。旧响应只可经逐项 `map`/`exclude`/`escalate` 审阅与隔离恢复成为 legacy provenance，不能被追认成 v2 Provider 调用。
- `审阅准则` `map` 必须符合输出类别、请求输入范围、候选 evidence 身份和语义支持；`exclude` 要有理由；信息不足即 `escalate` 并阻断恢复。漏词只可按精确候选和段落 evidence 恢复。结构校验、哈希和唯一候选建议都不证明语义正确或 reviewer 身份。
- `retry-0007 只读诊断` 完整 retry 祖先链与 run/request/response 跨文件绑定已核验；request payload 未持久化，request SHA 未重算。响应因 `finish_reason=length` 被分类为 `rejected_incomplete`；未执行 evidence mapping 审阅、不可发布、诊断 Provider 调用数为 0 且源 run 未改动。该旧 intent 未显式记录 contract/prompt version，诊断返回 null，不补写或倒推。
- `历史 checkpoint 选择` legacy 恢复 CLI 现在要求显式 `--request-id`，先验证完整 retry 链再诊断或恢复指定版本，避免较新的 retry 遮蔽历史 checkpoint。retry-0006 的真实只读诊断复验了既有 request/response SHA、113 个输出、113 个缺映射、20 个越界相关候选问题和 1 个漏词；0 次 Provider 调用、源 run 未修改。retry-0007 仍由独立诊断判为截断且不可发布。
- `综合输出分批` `已实现/已验证` 新 synthesis 共用 `candidate-cap-v1`，按 `max(1, min(32, max_output_tokens // 512))` 限制每批输入候选；未知综合结果的显式重试将上限减半，最低 1。策略版本及上限写入新 request payload 并参与 request SHA，同时进入 intent/checkpoint、provenance 和多批次只读计划报告。512 token/候选是估算，不保证规避 `length`；现有响应完整性门禁继续拒绝截断响应。retry-0007 的旧 SHA 和 intent 未绑定此策略，不能补写或按新策略重验。
- `retry-0006 只读复验` 当前隔离 v6 provenance 重新通过 recovery receipt 和来源核验，88 verified、0 stale/mismatch/invalid/unverified。旧 run/checkpoint 未改写；单独的 retry-0007 请求不改变该审计结论。
- `v7 glossary 与 summary 审核` `已完成/已验证`。53 个未变化项沿用经逐项复核且绑定相同 evidence/provenance 的结论；唯一变化项经 `C0062P00050`、`C0062P00052`、`C0062P00053` 直接核对后批准其有来源支持的中文义项，v7 新 receipt 绑定 candidate/provenance/contract SHA，决定 54/54 approved。标准 publisher 在隔离目录生成 54 项 glossary 与覆盖 88 话的 summary；bundle-bound provenance audit 为 88 verified、0 stale/mismatch/invalid/unverified。详细 receipt/output SHA 见[开发记录](development.md#2026-12-02-v7-glossary-evidence-决定与全书隔离复核)。
- `retry-0007 实际请求` 用户授权的一次独立综合请求已消费。保存的 API profile 为 `pool-Gemini-3.6-Flash-JYQF-pg-Gemini-Free` / `gemini-3.6-flash` / `openai-compatible-chat`；`model_origin_class=overseas` 是本地声明，不独立证明中转上游。approximate tokenizer SHA 与 profile/capability 门禁复验通过。新 intent `synthesis-R001B0001-retry-0007` supersedes retry-0006，request SHA-256 `dde812d613007f1a6993cec3709d6a4e4bb85050a4ee962788bd4b8553d8052e`；HTTP 200 响应 SHA-256 `6b2c46e1b876540e27cd908bd3967e2480893ae8b75ecaf3eba73652d467d2ec`，87,785 UTF-8 bytes，reported prompt tokens=36,614，finish reason=`length`。response checkpoint 与 `response_checkpointed` failure 已保存，验证器拒绝，不产生本次候选或 `complete.json`。绕过 profile wrapper 的直接抽取脚本会读到 `.env` 默认路由，不能用于正式请求。
- `代理与账单` 启动 CLI 的 PowerShell 调用未在同一命令显式设置 `http_proxy` / `https_proxy` 到 `http://127.0.0.1:7897`；因此虽收到 HTTP 200，egress 是否经过 Clash 未验证，且不符合仓库网络命令规则。费用、配额与实际上游模型仍未知。后续 Provider 调用需新的明确授权，并正确配置代理。Tokenizer compatibility=`approximate`。
- `验证` 契约、诊断、审核、provenance、recovery 和 downstream freshness 定向 184 项通过；整仓单测 1,786 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过（253.801 秒）；`py_compile`、本地 Markdown 链接检查和 `git diff --check` 通过。本地测试未调用真实 Provider。
- `本轮验证` 当前隔离 v7 provenance audit 为 88 verified、0 stale/mismatch/invalid/unverified；glossary 与 summary 标准 publisher 分别通过 54 项 full-book coverage 和 88 话来源校验；证据映射、恢复、receipt、provenance、diagnostic 与 freshness 定向集 189 项通过。输出仍在隔离目录，未写正式 Knowledge。
- `验证增量` 整仓单测 1,790 项运行、9 项 Windows 能力跳过、0 失败；本机 loopback mock E2E 7 项通过（241.814 秒）。新策略与 summary review 定向回归 143 项通过，相关 Python `py_compile` 与 `git diff --check` 通过。真实 retry-0007 再次只读诊断为 `batch_policy_metadata_status=not_recorded_in_intent`、`provider_calls_during_diagnosis=0`、`source_run_modified=false`。
- `下一步` K5-3 隔离候选审核已完成。K5-4 尚未完成：正式发布流程须将已验证 bundle 写入正式 Knowledge 的 create-only 目标，并验证项目运行时按完整 88 话 bundle 加载；当前正式目录仍只有既有 legacy 文件。K5-5 仍依赖 88 话完整计划审批和翻译质量验收；retry-0007 授权已消费，任何新 Provider 请求需单独授权且同次 PowerShell 调用配置 Clash 代理。

## 2026-12-01 K5 v6 证据恢复与发布状态（最新）

- `证据映射处置` retry-0006 只读诊断复验报告 113 个综合输出、113 个缺候选映射问题、20 个所引证据超出相关候选范围、另漏 1 个输入 glossary 词。审阅规则为逐条 `map`、`exclude` 或 `escalate`：结构校验确认候选属于旧请求输入、字段类别正确、evidence 属于候选且回执与旧响应/来源摘要绑定；这些机器检查不证明原文语义支持，语义仍由 reviewer 逐项判断。缺证据或有歧义时升级，不能靠唯一候选提示自动放行。
- `旧 checkpoint 恢复` v4 recovery receipt SHA-256 `565a23da437e5dd69f6cbf0ecdd5ef9fc726cbf5cf453dea5c503ee6cb7f1681` 绑定原 run/request/response/候选/来源；113 项中 74 map、39 exclude、0 pending/escalate，遗漏 glossary 词绑定精确候选和 evidence。隔离 `RecoveredDraft-v6` 沿用该已审 recovery receipt；v4/v5 原件均保留。
- `契约身份` v6 provenance 为 `legacy_response_reviewed`，contract v2 / prompt `candidate-lineage-v2`；旧 retry-0006 request SHA-256 `4ddb0c8773cb669106a8f3f9d57e034fbe783cbd5be8eccfa7c7259ba01eacf6` 仍绑定 `candidate-lineage-v1`。恢复审核未重写旧哈希，也不把它认作 v2 Provider 响应。新的正式综合请求仍需使用 v2 prompt 并由账本记录其真实请求身份。
- `正式候选审核` v6 glossary receipt 对 54 项作出 53 approved、1 escalated；未决 `スジバー` 的来源支持“命运”词义，但不足以确定中文音译规范。标准 glossary publisher 在隔离目录生成 53 项 bundle。summary 已删除执行者不明的动作细节，并将 `worldbuilding-0004` 限定为慎一郎的观察/推测；标准 summary publisher 成功生成覆盖 88 话的隔离 bundle。
- `来源与发布` 当前 v6 provenance 绑定的 verified bundle audit 为 88 verified、0 stale/mismatch/invalid/unverified；summary 审核回执绑定当前 summary/provenance/contract 哈希。正式 `projects/祝福のネトラレラ/Knowledge/` 根目录没有 reviewed glossary、reviewed summary 或 `complete.json`；隔离输出不等于正式发布。`CodexAI/GPT-6` reviewer 是本地自报字段，无密码学身份认证。
- `下一步` 由有权限的审核者决定 `スジバー` 保留音译、仅译词义或升级；任何候选修改须另建隔离版本并重做 hash-bound 回执。之后再次运行两类 publisher 与 88 话 provenance audit，满足完整 glossary 要求后才评估正式 create-only 发布。K5-5 仍依赖 88 话完整计划审批；本轮 Provider 调用数为 0，retry-0006 授权已消费。
- `验证` 8 个知识契约/恢复/审核模块 165 项通过；summary publisher 成功（88 sources），glossary publisher 仅发布 53/54 项，provenance audit 88/88 verified。真实 checkpoint 诊断状态为 `legacy_checkpoint_verified_for_review`、`provider_calls_made=0`、`source_run_modified=false`；tokenizer compatibility 仍为 `unknown`。详见[开发记录](development.md#2026-12-01-retry-0006-v6-隔离候选审核与门禁续验)。

## 2026-12-01 K5 retry-0006 审阅恢复状态（正式审核前快照）

- `恢复结果` retry-0006 的 hash-bound v3 回执完成 113 项逐项处理：74 项 map、39 项 exclude、0 项 pending/escalate；遗漏的 1 个 glossary 项绑定精确来源候选恢复。只在隔离本地目录生成 `RecoveredDraft`，未改旧 request/response/checkpoint、未创建 `complete.json`、未发布正式知识。
- `契约边界` retry-0006 request SHA 仍绑定旧 v1 提示词。诊断仍是 `not_compliant_with_v2_until_reviewed`；旧请求未冒充新 v2 请求。恢复 provenance 显式记为 `legacy_response_reviewed`，并由回执绑定旧 run/request/response 与候选、来源摘要。
- `来源与门禁` recovery receipt 验证通过；知识审核模板 54/54 pending，summary review pending。绑定 verified bundle 的只读 provenance audit 为 88/88 verified、0 stale/mismatch/invalid/unverified。reviewer 标签为 `CodexAI`，身份未经过密码学认证；结构/来源校验不能保证所有语义判断都正确。
- `验证` 定向回归 26 项、整仓单测 1,778 项通过（9 项 Windows 能力跳过）、本机 mock E2E 7 项通过；真实恢复和 88 话 provenance 审计成功；本轮 Provider 调用数为 0。详见[开发记录](development.md#2026-12-01-retry-0006-逐项审阅与隔离恢复结果)。
- `下一阶段` 逐项审阅正式 glossary 与 summary 回执，执行 formal knowledge/summary review，再核验 provenance freshness/hash 并通过 bundle-bound 发布门禁。受保守排除影响的复合事实需要确认是否拆分重审。K5-5 仍依赖 88 话完整计划审批；新的真实 Provider 请求需要单独明确授权。

## 2026-12-01 K5 执行过程与本地费用策略（恢复前快照）

- `最新验证` evidence-scope/recovery/provenance/review/release 定向测试 71 项通过；整仓单测 1,772 项通过、9 项 Windows 能力跳过；本机 loopback mock E2E 7 项通过。旧知识生成 TTY smoke 使用隔离合成 profile，只发出 1 次本机 loopback 请求并通过，不代表真实 Provider 验收。契约接入与恢复路径见[开发与验证](development.md#2026-12-01-综合证据条目级校验增量)。
- `本轮增量验证` 综合执行、计划、审核、provenance、pipeline contracts 与 CLI 回归 495 项运行、1 项 Windows 能力跳过、其余通过。Windows TTY smoke 使用合成隔离 profile 完成 1 次 loopback 知识生成并通过 artifact/source-hash 断言。retry-0005 前 CLI 预算预检绑定原 `-05` 身份：88 话、8,866 段、18 批、模型 `gemini-3.6-flash`、注册 route `pool-Gemini-3.6-Flash-JYQF-pg-Gemini-Free`；JYQF 返回 HTTP 200，但严格校验失败，未生成草稿。
- `旧 run 对账` 用户明确选择跳过 `-01..04` 对账；这些历史目录和证据保留，不阻止 `-05`。该选择不改变 `-05` 新请求的恢复规则。
- `-05 批次状态` 原 run identity、verified bundle、JYQF route、approximate tokenizer SHA 和 Windows HTTP/HTTPS 代理均保持一致。预算预检为 88 话、8,866 段、18 批、至少 19 次请求。B1–B12 原 checkpoint 本地复验通过；B13–B18 响应均已 checkpoint，未重发已完成 batch。
- `证据拒绝记录` glossary 候选若未出现在其所列引文中，会连同 batch/evidence/固定拒绝码保存在 provenance 的 `batch_excluded_candidates`，且不进入可综合 glossary。summary provenance 发布校验会确认其引用位置有效、该术语确实不在引文中。B12 因此可继续处理；此规则不放松其它结构或证据校验。
- `当前阻塞` 原请求和 `retry-0001`、`retry-0002` 仍为 `APITimeoutError`/`sent_unknown`，送达及费用未知；`retry-0003` 至 `retry-0006` 均有响应 checkpoint，但未通过严格校验。retry-0006 当前已通过本地只读完整性诊断，可进入人工/授权审核，不等于通过 v2 契约。绑定回执模板有 113 项综合决定和 1 个缺失 glossary 决定待审；62 项有唯一候选提示，51 项没有唯一提示。只有明确 `map`、`exclude` 或 `escalate` 决定、且无升级项时，才可生成隔离恢复草稿；再经标准知识/summary 审核后才有资格进入发布。原请求 SHA-256 `4ddb0c8773cb669106a8f3f9d57e034fbe783cbd5be8eccfa7c7259ba01eacf6`、响应 SHA-256 `8058b45d8fb7b7d4cdddc98cb9e602378f009ac768ce1556fb205a4bb9164feb` 与真实诊断结果见[开发记录](development.md#2026-12-01-综合证据条目级校验增量)。实际费用未知；retry-0006 的请求授权已消费，任何新 Provider 请求需另行明确授权。
- `本地恢复续验` 旧版简单 checkpoint-only 重验曾失败且没有生成产物。现行 recovery path 将旧请求保持为 v1，通过实际输入重建生成只读诊断和独立审阅包；它不重写 checkpoint，也不把旧哈希升级为 v2。retry-0006 的审阅决定尚全为 pending，因此仍未生成隔离恢复草稿、provenance 或 complete marker；没有发送新 Provider 请求。retry-0005 的旧诊断存在越界 evidence ID，旧 checkpoint 同样不能直接按新契约通过。
- `bundle 与术语诊断` run identity 绑定的 AI bundle 位于 `RAWs_AI/collections/1eeeb07b599ea6f676e1bd5ec7b9d03a1af9134f47d7ea1c0a08299403d5437d/a18583594b3596270b8655c7c5e6534daab686d3a47defa1fb6f0e1ea7740f27/book-ai.json`，当前文件 SHA-256 与 identity 相符。综合输入有 86 个唯一 glossary 来源词；`retry-0003` 响应有 76 个唯一来源词，`retry-0004` 有 85 个唯一来源词。两份响应均无重复或非字符串项；未输出术语文本。
- `本地恢复实现` 综合 prompt 已增加完整来源词集合约束；ledger 仅允许显式 retry 以新 request ID supersede `response_checkpointed` 且 lineage/hash 一致的失败父请求。成功 checkpoint 不可 supersede；TUI 显示失败状态并保留重复处理与 Provider 调用两次确认。定向验证 220 项运行、1 项跳过、0 失败；随后一次真实 retry-0004 返回了仍不合格的响应。首次代理初始化失败没有创建新 intent；HTTPX/OpenAI SDK 本地初始化检查在设置 HTTP/HTTPS 代理并清除 SOCKS `all_proxy` 后通过。
- `授权和费用` 用户已授权向 JYQF 发送书籍原文并接受重复处理/费用风险；最新明确授权已用于 retry-0006。默认无本地费用上限，且费率未提供，因此费用估算和实际账单均未知。配置路由到 Google 同名模型仍是配置所有者声明，非独立运行时证明。约束和状态详见[当前交接](2026-11-15-translation-workflow.md)。
- `后续门禁` 全书知识综合后仍要逐证据审核、处理升级项并发布 bundle-bound reviewed 知识；88 话真实翻译仍要求完整的人类计划审批。

## 2026-12-01 官方目录刷新与 Gemini Decision 1 契约

- `已验证` Windows 代理环境下，完整 dry-run 与正式官方目录同步均成功。快照 `refreshed_at=2026-11-30T19:18:36+00:00`，包含 264 个模型、277 份文档（8 index、260 detail、1 capability、2 model_card、6 pricing）；详情解析 262 项，2 项 unrecognized。4 条当前 API 池 route 精确登记，拒绝/跳过/失败均为 0。同步只写公开模型快照和非秘密 binding，没有改 API profile 或凭据，也没有发起模型 Provider 请求。
- `xAI 源修复` 旧 `docs.x.ai` 模型索引转向 `docs.grok.com`；目录改用该 canonical host 和其公开 Markdown 索引/详情路径。allowlist 仅显式容纳旧、新官方文档 host，其他重定向仍被拒绝。当前索引实测解析 7 个文本模型，`grok-4.7` 详情身份、500,000 context 和别名通过 parser 核验。
- `Decision 1` 最新官方 binding 的 `official_provider=google`，`official_model_id=request_model_id=gemini-decision-1`；缓存详情声明 `max_input_tokens=262144`、`max_output_tokens=0`，输出为校准概率型结果。`gemini_decision.py` 使用专用 `google-genai` Decisions SDK 调用，生产逻辑消费 Noul yes probability/confidence；Choice 与 Score 只用于受控实验。mock/loopback 覆盖请求结构，不证明真实 endpoint 接受、校准质量或生产效果。
- `SDK` Windows venv 当前安装 `google-genai=3.6.1`；截至 2026-12-01 PyPI 最新发布亦为 3.6.1。`requirements.txt` 下限已提高至 `>=3.6.1,<4`，尚未引入精确锁文件。
- `验证` `.venv\\Scripts\\python.exe -m unittest tests.test_official_model_catalog -q`：37 项通过；跨模型目录、Decision、Embedding、协议与能力登记的定向回归 204 项通过；完整官方目录 dry-run 与正式同步退出码均为 0；安全 loader 回读 264/277 及 4 条 binding。`.venv\\Scripts\\python.exe scripts\\run_unit_tests.py`：1,741 项运行、9 项 Windows 能力跳过、其余通过（202.823 秒）。`.venv\\Scripts\\python.exe tests\\run_tests.py`：loopback mock E2E 7 项通过（265.154 秒，退出码 0）。测试未访问真实 Provider。

## 2026-11-30 K5 当前执行状态与本地费用策略（历史快照）

本节记录 2026-11-30 综合 B12 排除记录之前的状态；当前以 2026-12-01 小节为准。

- `最新验证` 证据契约定向回归 107 项通过；整仓 `.venv\\Scripts\\python.exe scripts\\run_unit_tests.py` 为 1,734 项运行、9 项 Windows 能力跳过（181.670 秒）；`.venv\\Scripts\\python.exe tests\\run_tests.py` 的本机 mock E2E 7 项通过（238.450 秒，退出码 0）。详细范围见[开发记录](development.md#2026-11-30-k5-独立运行续接与证据契约)。
- `当前执行断点` 用户选择跳过 `-01..04` 的服务端对账；这些旧运行保留未对账状态，不再阻止新的独立 `k5-jyqf-gemini36-20261130-05`。`-05` 的预检仍为 88 话、8,866 段、18 批，费用未知且无本地 cap。B1–B12 都有本地响应 checkpoint；按当前验证逻辑 B1–B11 可续过。B12 于 2026-11-30 23:37:40 收到 HTTP 200，finish reason 为 `stop`，但第 4 个 glossary 候选不在其两段引用原文中，NFC/NFKC 归一也不匹配；该批保持失败关闭，未生成草稿、综合结果或 `complete.json`。详见[最新 K5 续接记录](development.md#2026-11-30-k5-独立运行续接与证据契约)和[工作流交接](2026-11-15-translation-workflow.md)。
- `证据契约修正` 抽取器、AI 候选审核、summary provenance 共用每条最多 100 个 canonical paragraph evidence 的上限；输入引用仍最多 50 条。压缩范围必须是同一章节、长度不超过 100、并且每个段落 ID 在当前批次中唯一存在。修正承接 `-05` 的 55 段范围 checkpoint，不扩大跨批/跨章引用，也不放宽术语必须出现在所引原文中的规则。定向回归 107 项通过；当前工作树全量验证以本页后续最新记录为准。
- `已实现` `/knowledge-plan`、`/knowledge-generate`、`/knowledge-review-plan` 与 `/knowledge-review` 的费率、计价单位和本地费用上限均可选。费率留空则费用未知；提供费率但不设 cap 时只估算、不拦截；只有显式 cap 才执行本地费用门禁。每次 Provider 调用数仍最多 100 次，费用未知不会被当作零。
- `已验证` 本轮 K5 修正后整仓单测运行 1,727 项、9 项 Windows 能力跳过，其余通过（210.357 秒）；本机 loopback mock E2E 7 项通过（249.950 秒，退出码 0）。其中时限/客户端契约回归 244 项通过，checkpoint 修正后知识执行与抽取回归 57 项通过；修改文件 Python 编译及 `git diff --check` 通过。API 池与 Gemini Windows 合成 TTY 验收见[开发与验证](development.md#2026-11-30-api-配置与-gemini-windows-交互验证)。
- `已验证` 2026-11-30 重新校验当前 source manifest `356/356`、edition manifest `532/532`；双版本重清洗 `verified`，88/88 话。默认 AI 版只读计划 `ready_for_review`，88/88 来源有效、0 issue、0 网络/Provider/文件写入。绑定正确 catalog/checkpoint 的 bundle 预检为 `ready_for_extraction`：88 话、8,866 段、284,171 字符、18 批、approximate 估算 1,484,692 tokens、最大批次 85,118 tokens、最少 19 次/最多 100 次调用；费用为 `null`。本轮以 Windows PowerShell 参数数组复跑，Provider 调用和文件写入均为 0。
- `当前 route 复核` Windows 安全 profile reader 返回结构有效、无 grant mismatch；知识职责 route 的模型/protocol/limits 与本机 approximate tokenizer SHA 回读见[开发记录](development.md#2026-11-30-阶段验证与活动知识-route-复核)。此项不读取 Key、不访问网络，也不证明中转实际映射或账单。
- `授权与费用策略` 用户已明确授权本次向 JYQF 发送书籍原文，并指定默认无本地预算上限；实际费率、配额、账单和中转实时模型映射仍未知。K5 不提供费率时费用保持未知，100 次调用上限仍生效。
- `真实请求状态` 代理 GET `https://jyqf.me/v1/models` 返回 401，证明该次 TLS/HTTP 可达，不证明生成路由可用。`-01` 的 intent 于 16:48:04（Asia/Shanghai）记为 `sent_unknown`；用户截图显示 16:49:16 有一条 `gemini-3.6-flash` 非流式调用（70,063 输入/6,597 输出 tokens、34.0 秒、该行费用 0），与其时间/规模相符，但无唯一 Provider request ID 或响应，不能绑定或恢复。`-02` 于 18:11:25 创建 intent，18:11:36 遇到 `APITimeoutError`，是否送达未知。`-03` 于 20:05:50 创建 intent，20:06:01 遇到 `APITimeoutError`；当时 `API_TIMEOUT=10` 秒。以上三次都无 checkpoint 或候选，且均不自动重发。
- `补充 JYQF 日志截图` 用户后续截图显示 18:12:28 调用 70,063/3,932 tokens、25.0 秒，20:06:44 调用 70,063/4,167 tokens、16.0 秒；它们分别紧随 `-02`、`-03` 的 intent/本地超时，且输入规模与 K5 首批相符，故记为强相关服务端记录，但截图没有唯一 Provider request ID 或响应，不能严格绑定、恢复或认定本地 checkpoint。截图另有 20:31:30 调用 2,052/5,122 tokens、25.0 秒；与 `-04` 时间接近但输入规模不符当前 K5 首批预检，暂不归属。上述行显示费用 0，不证明渠道总账单为零。
- `真实请求状态续接` 新 run `k5-jyqf-gemini36-20261130-04` 于 20:30:28 创建 intent；同一工作树中的 CLI 于 20:30:54 收到 JYQF `/v1/chat/completions` HTTP 200。响应进入本地 JSON 校验后因无效 JSON 抛出 `ValueError`；旧实现先校验、后写 checkpoint，所以该响应未持久保存，也没有候选或完成标记。该命令未显式注入仓库要求的 Clash 代理变量，实际请求路径是否经过 `127.0.0.1:7897` 未验证。账单状态未知。HTTP 200 证明该次请求有响应，不证明中转上游型号与 Google 同名模型一致。详见[当前 K5 断点](2026-11-15-translation-workflow.md#2026-11-30-k5-请求时限与响应校验断点)。
- `K5 请求时限与恢复修正` 新增 `KNOWLEDGE_EXTRACTION_API_TIMEOUT`，默认 120 秒，可用环境变量或项目 JSON 覆盖；只用于有预算的全书知识抽取，普通 API 仍使用 `API_TIMEOUT`。有效时限写入 run identity。执行账本现先原子保存有界响应及 SHA-256，再验证响应；无效响应会保存在本地 checkpoint 并继续失败关闭，不会生成候选，也不会自动重发。此项不能补回 `-04` 丢失的响应。
- `失败诊断` `*.failure.json` 只记异常类型、可识别 HTTP 状态等白名单元数据，不记异常消息、请求/响应正文、headers 或 Key。按证据区分 `sent_unknown`、`response_received_uncheckpointed` 和 `response_checkpointed`，三种情况都拒绝自动重发；旧运行不会自动补造诊断文件。截图单行费用 0 不证明渠道零费或总账单。
- `审批边界` 知识抽取不消费翻译计划审批；候选生成后仍需逐证据审核、处理升级项并发布 bundle-bound reviewed 知识。88 话实际翻译仍须正式人类计划审批。
- `计划审批契约` 当前 review schema v2 区分 `machine_structural` 与 `full_content_review`。自动结构核验只通过 88 项映射，AI 版和人读版决定保持 `pending`；AI 版执行回执要求完整内容审阅，并使用 schema v3。原 schema v2 结构回执已由当前验证器拒绝，文件保留未覆盖。新机器审阅件和全 `pending` 内容审阅模板已创建，完整范围、验证及续接命令见[审批范围修正记录](development.md#2026-11-30-翻译计划审批范围修正)。

## 2026-11-30 Gemini 3.5 SDK tokenizer 近似路径

- `配置所有者选择` 按用户要求，复用 `google-genai 3.6.1` 本地 loader 的 `gemini-3.5-flash -> gemma4` 映射线索，为 `gemini-3.6-flash` 选择 Gemma 4 tokenizer 做本地 token 预算估算。SDK 映射指向 Hugging Face 仓库；3.5 与 3.6 的 tokenizer 等价性未知，登记状态为 `approximate`。SDK 的 Gemma 4 `LocalTokenizer` 路径要求 `local-tokenizer-transformers` extra（含 `transformers`、`torch`/`torchvision` 等）；本项目用 `tokenizers` 直接读取固定 `tokenizer.json`，不需要该 SDK extra。
- `已登记` 本机 Windows capability record 保存项目固定的 Hugging Face `tokenizer.json` 不可变 revision、文件路径、32,156,428 字节大小、SHA-256 `91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc`、来源模型与 artifact ID。该文件不是 SDK 随包 artifact，位于 `%LOCALAPPDATA%\TranslatorAI\model-artifacts\tokenizers\...`，没有加入仓库；API profile、凭据、grant 与原模型限额未修改。
- `已实现` capability registry schema v5 保留 `tokenizer_compatibility`、来源模型及 artifact ID；v1-v4 可读取，旧有 tokenizer path 不会自动升级为 exact。knowledge capability 默认拒绝 approximate；预算计划和有界抽取必须显式传 `--allow-approximate-tokenizer` 并匹配已登记 route/capability。预算计划、provenance 和审核记录保留近似来源。
- `已实现` Windows 统一 CLI 的知识预算、候选生成、审核预算和审核执行入口在 approximate 路径逐次要求明确确认；拒绝时不启动子进程。报告字段会核对登记的来源模型/artifact/opt-in，审核恢复身份与预算 artifact 保留 approximate 状态。opt-in 不代替 Provider 外发确认。
- `已验证` 本地只读全书预算预检读取当前 verified AI bundle 的 88 话、8,866 段（284,171 字符），按 approximate tokenizer 估算为 18 批、至少 19 次 Provider 调用；最大批次估算 88,958 tokens、最大请求输入 868,928 tokens，最多 100 次调用。结果 `ready_for_extraction` 只表示近似预算预检通过；计划不含原文、未写文件、未调用 Provider，费用估算为 `null`。
- `已验证` approximate CLI/审核 provenance 定向回归 290 项通过、1 项 Windows 能力跳过；拒绝确认会在任何本地预检子进程前停止。后续 K5 预算阶段增加计价单位和本地费用上限；该历史预检费用为 null，且真实 K5 外发尚未执行。
- `Windows 入口实走` 较早的 line-mode 统一 CLI `/knowledge-plan` 预检曾报告 1,553,812 tokens；随后按 bundle 实际绑定的 catalog/checkpoint 复核，当前基线为 1,484,692 approximate tokens。当前预检仍为 88 话、18 批、至少 19 次调用，不包含原文、无 Provider calls、无文件写入。早期预检耗时数分钟的问题已由后续批处理修正处理。
- `性能修正` `knowledge_batching.py` 以候选前缀二分探测代替逐段重算累计 prompt；最终选定 prompt 仍完整 tokenizer 计数。相同 88 话预算预检缩短至 50.23 秒，批次数与 token/call 报告不变；批处理、知识计划、抽取和审核专项通过；随后当前工作树整仓单测为 1,717 项运行、9 项 Windows 能力跳过，其余通过。
- `门禁状态` Gemini 3.6 exact tokenizer artifact/hash 仍未取得。strict/exact K5 路径继续关闭；近似值只支持操作者显式选择的本地预算估算，不代表精确分批保证、Google `countTokens` 授权或章节发送授权。K5 真实执行、reviewed 全书概要/术语表、Provider 行为和翻译质量均未验证。
- `已验证` 固定 artifact 可由项目 tokenizer loader 加载，SHA/大小复核通过；合成中日短文本计数稳定。默认 helper 返回 `API_DIAG_TOKENIZER_APPROXIMATE`，显式 opt-in 后安全回读 approximate 来源与现有限额。定向测试、CLI 检查及最新结果见[开发记录](development.md#2026-11-30-gemini-35-sdk-tokenizer-近似应用)。

## 2026-11-30 Gemini 3.6 官方资料与限额登记

- `已验证` 经 Clash 代理查询官方 PyPI，`google-genai` latest 为 `3.6.1`，项目 Windows venv 同为 `3.6.1`；`requirements.txt` 的 `>=3.2,<4` 已允许该版本，无需升级。
- `配置所有者确认` 用户确认 JYQF `gemini-3.6-flash` 映射到 Google `gemini-3.6-flash`。这是 route 配置所有者确认，不是独立中转运行时探测。
- `生命周期风险` Google Cloud 官方 Gemini 3.6 页面注明，新建及不活跃项目自 2026-11-19 起被阻止使用该型号，已有活跃项目保留至 2027-01-28 永久下线。该通知是否适用于 JYQF 中转未知；不能据 route 名称推断其上游项目资格或可用期限。任何真实试译前须由 route 所有者确认。
- `已实现` Google 型号 parser 登记 Gemini 3.6 Flash 的 stable ID、更新时间、14 项能力状态、3 项消费选项和 model card 来源。3.6 官方详情给出 max input `1,048,576`、max output `65,536`；独立官方 model card 说明 context window up to 1M，登记 `1,000,000`。3.7 Flash model card 明确称 3.7 基于 3.6，现作为有 SHA 的最近 lineage 参考写入 binding；其 `1M/64K` 仅标为参考，不作为 3.6 运行限制。
- `已修正` capability store 接受独立 context/max-input 字段及 `model_card` 来源；CLI 不再把高于 context 的输入规格误报为跳过，超过 context 的 max-output 仍受保护。批处理按两种输入预算计算较小值。
- `已验证` 当前 4 条 route dry-run 全匹配，正式同步登记 4、拒绝/跳过/失败均为 0；安全 loader 回读 4 条 public binding 与 2 条 generation capability。JYQF binding 含 3.6 与 3.7 model card SHA，能力来源不包含 3.7 卡。定向测试 100 项通过；该阶段快照的整仓单测为 `1,696` 项、9 项 Windows 能力跳过；随后当前工作树整仓复验为 1,717 项运行、9 项 Windows 能力跳过；mock E2E `7/7` 通过。全量命令和结果见[开发记录](development.md#2026-11-30-google-sdk-最新版与-gemini-近邻资料)。
- `阻塞与边界` SDK 当前 tokenizer loader 没有 Gemini 3.6 的精确映射；后续已登记的 3.5 artifact 标为 approximate，默认 strict helper 返回 `API_DIAG_TOKENIZER_APPROXIMATE`，因此 K5 strict tokenizer gate 仍关闭。未读取凭据或调用 Provider；真实中转路由、实际费用、兼容性及翻译质量未由公开目录同步验证。详细来源、命令和验证见[开发记录](development.md#2026-11-30-gemini-35-sdk-tokenizer-近似应用)。

## 2026-11-30 官方模型目录全量刷新

- `已验证` Windows 先完成全目录 dry-run，再执行正式同步。安全 loader 回读缓存 `2026-11-30T04:02:51Z`：265 个模型、278 份文档；详情状态 parsed 262、unavailable 1、unrecognized 2。当前 2 条 generation、1 条 Decision、1 条 Embedding route 均按 exact official ID 匹配，可登记 4、拒绝 0、跳过 0、失败 0。
- `已验证` 安全 loader 回读 4 条新 binding，`saved_at=2026-11-30T04:06:29Z`；每条 route/request ID、官方 model ID 和 model kind 均匹配，所有来源 SHA-256 均存在于本次缓存。
- `边界` 正式同步只更新公开目录缓存与非秘密 binding，没有改 API profile、grant 或凭据，没有读取 Key 或请求 Provider。目录中的 Google 官方价格与免费层不证明 JYQF 中转渠道的适用层级、实际收费或配额。剩余 1 条 unavailable、2 条 unrecognized 未猜测补齐。
- `失败与复验` 首次 dry-run 报告一次非 UTF-8 页面；后续完整扫描、dry-run 与正式同步均成功，未复现，未改解码逻辑。另修复了被拦截的跨域详情跳转只尝试一次的问题：现在只在原始 URL 上最多重试 3 次，不访问跳转目标；正式刷新结果仍为 262/1/2。Mistral Codestral 2405 仍为 404 unavailable，Google Lyria 3 Pro Preview 与智谱 GLM-5.4 仍因详情身份/代码未确认而不登记。详见[开发验证](development.md#2026-11-30-官方模型目录重定向重试修复)。

## 2026-11-29 八家官方目录身份修正与当前池自动登记

- `已实现` 固定第一方来源仍为 OpenAI、Anthropic、Google Gemini、Alibaba Model Studio、智谱 GLM、DeepSeek、xAI、Mistral。索引、可枚举详情、价目原文和字段 coverage 进入 profile 相邻的公开目录快照；按精确官方 ID、显式 alias 或受限确定形式匹配，身份/详情/模型类型不满足时不登记。
- `已实现` 智谱详情可在 `Model Code` 字段显式列出多个 API ID；这些变体各自独立登记并共享带哈希的官方详情来源，示例 JSON 中未列出的 ID 不会扩展目录。Alibaba 缺少调用 ID 标签时，仅接受与索引 ID 精确相同的页面标题和明确的阿里云百炼供应商说明。
- `已实现` 公开价格可按 provider 页面结构化为 `schedule + columns + rows`，覆盖 Anthropic、DeepSeek、xAI、Mistral 新增 parser，以及原有 OpenAI、Google、Alibaba、智谱 parser。解析结果保存原始单元格、抓取时间和 SHA-256，不折算为中转价格或账单。
- `已验证` 2026-11-29 Windows 代理下 dry-run 和正式刷新覆盖 265 个可核验 API ID（索引列出的 263 个候选加智谱 Model Code 明确列出的 2 个变体）、276 份文档。当前正式缓存时间为 `2026-11-29T14:20:26+00:00`，含 8 index、258 detail、3 detail_unavailable、1 capability、6 pricing；详情状态 260 parsed、2 unrecognized、3 unavailable。正式 CLI 退出码为 0，当前 API 池 4 条 route 均登记，拒绝/跳过/失败均为 0；安全 loader 回读确认 4 条 binding 的登记时间均为 `2026-11-29T14:25:04+00:00` 且来源哈希存在。
- `已实现/验证` 统一 CLI/TUI 新增 `/api-catalog-sync` 菜单与 slash command，提供当前 route/完整目录预览和同步。预览默认选择，正式写入前需要确认；固定 argv 调用既有同步器。CLI 定向 143 项通过、1 项 Windows 能力跳过；Windows keyboard TTY 以假 runner 验证主菜单与预览导航，没有网络或凭据访问。详见[统一入口开发记录](development.md#2026-11-29-windows-统一入口官方模型目录同步)。
- `已验证` 价格 coverage 按八家来源为 OpenAI 54/108、Anthropic 4/4、Google 37/47、Alibaba 23/34、智谱 7/8、DeepSeek 2/2、xAI 7/7、Mistral 11/55。未识别的价目仍由原文 URL/hash 保存；不能由 source-only/unknown 推断为官方未发布。智谱 FlashX 变体不会继承仅列出基础 Flash ID 的价格行。
- `已验证` 安全 loader 回读当前四条 binding，定价状态均为 parsed，表数为 OpenAI generation 4、Google generation 4、Gemini Decision 1、Gemini Embedding 2；全部来源哈希均存在于最新缓存。同步不改 API profile、职责、grant 或凭据，也不访问 Provider endpoint。
- `部分实现` 当前 route 的 `parsed/source-only/not-published/unknown` 字段数依次为 OpenAI generation `13/2/0/1`、Google generation `9/3/0/4`、Decision `10/2/0/4`、Embedding `12/2/0/5`。Tokenizer 仍为 unknown；八家及已定义字段集合不是全网穷尽，官方资料不证明第三方 endpoint 实际转发身份、权限、账单或可用性。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_public_model_binding_store tests.test_model_capability_store tests.test_model_capability_ui -q`：本次 88 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py` 最近一次为 1,689 项通过、9 项 Windows 能力跳过、0 失败。正式 CLI 退出码及最新缓存/binding 回读见[开发记录](development.md#2026-11-29-windows-官方模型目录退出码与登记复验)。
- `下一步` 按实际 route 优先补精确 tokenizer artifact 与高价值 source-only/unknown 字段；若要扩充“主流”范围，先维护可核验的第一方供应商清单，再逐家增加 adapter、字段 fixture 和覆盖验收。阶段、验收与回退见[模型/API 配置方案](model-provider-configuration-plan.md#2026-11-29-官方目录身份修正与当前-api-池登记)。

## 2026-11-29 K5 知识 route tokenizer 复核

- `已验证` 非秘密 capability reader 将 `KNOWLEDGE_MODEL` 解析到 `gemini-3.6-flash`、`openai-compatible-chat`；记录含 `max_input_tokens=1,048,576`、`max_output_tokens=65,536`，`context_window_tokens` 为空，`source_kind=unknown`，无 tokenizer 路径/hash。
- `已验证` 正常严格 helper 返回 `API_DIAG_TOKENIZER_UNKNOWN`。只有 `verify_tokenizer=False` 的只读检查能查看限额记录；这不会放行 `/knowledge-plan`。没有读取书籍数据或凭据，也没有调用 Provider。
- `配置所有者确认` 用户确认 `jyqf.me` 的 `gemini-3.6-flash` route 映射到 Google `gemini-3.6-flash`；这是 owner-confirmed route identity，不是独立运行时证明，不包含 tokenizer 文件/hash。
- `已验证` 本机 `google-genai 3.6.1` 实验性 `LocalTokenizer` 映射未包含 `gemini-3.6-flash`；该 loader 将 `gemini-3.5-flash` 映射为 Gemma 4，不能跨型号套用。安装可选依赖不改变此 allowlist，精确 tokenizer 仍未取得。
- `已验证` Google 官方文档描述的 `countTokens` 会将 input 发送至 Google 服务端计数，不是本地 tokenizer artifact；基于上述映射确认，其模型身份与该 route 声明一致，但 Google 是独立数据接收方。参考[Google token counting REST](https://ai.google.dev/api/tokens)与[指南](https://ai.google.dev/gemini-api/docs/tokens)。
- `下一步` 取得适用于该精确模型、可校验 SHA-256 的 tokenizer artifact；或者先明确授权 Google 作为接收方、允许计数的数据类别/用途及预算，再单独实施远端计数路径。此次映射确认不授权章节正文外发；此前 K5 与 `/knowledge-plan` 保持关闭。详见[开发复核](development.md#2026-11-29-k5-知识-route-tokenizer-与计数接口复核)。

## 2026-11-29 主流模型官方目录扩展

本节保留分组 API Code 解析之前的阶段快照；当前数量与身份规则以上方“八家官方目录身份修正与当前池自动登记”为准。

- `已实现` 固定第一方目录 adapter 已覆盖 OpenAI、Anthropic、Google Gemini、Alibaba Model Studio、智谱 GLM、DeepSeek、xAI、Mistral。Qwen/Tongyi 仅从 Alibaba 自有模型链接生成候选；智谱模型必须由详情页中的唯一 API `model` ID 验证。跨来源名称相似或页面 slug 本身不足以登记。
- `已验证` 隔离官方刷新中，Qwen `qwen3.8-max`、GLM `glm-5.3` 均精确匹配并解析详情。当前池 2 generation、1 Decision、1 Embedding route 的官方资料 `--dry-run` 为 4/4 可登记、0 跳过，未修改 profile/cache/registry 或读取凭据。
- `已实现` Qwen 与 GLM-5.3 可从精确官方 ID 或已验证别名关联价格行，保留分层表头与原始单元格；不把价格压为单一数值。Qwen 当前页解析 4 表/9 行，GLM-5.3 解析 1 表/1 行，价格字段均有对应来源 SHA-256。
- `已验证` 最新正式全目录刷新保存 8 index、257 detail、4 detail_unavailable、1 capability、5 pricing，共 275 份文档；263 个模型详情状态为 224 parsed、35 unrecognized、4 unavailable。当前池 4 条 route 全部自动登记；安全回读确认 4 条 binding 来源 URL/hash 均在快照中。
- `已验证` `.venv\\Scripts\\python.exe -m unittest tests.test_official_model_catalog -q`：32 项通过；`.venv\\Scripts\\python.exe scripts\\run_unit_tests.py`：1,681 项通过、9 项 Windows 能力跳过；`py_compile` 和最终 `git diff --check` 通过。
- `部分实现` 八家固定来源及 parser 字段集合不是全部主流厂商或全部公开信息的互联网穷尽。35 个模型详情未识别、4 个不可用；Qwen 模式冲突的 token 上限保持 unknown，其他未覆盖字段与 tokenizer 仍可能为 source-only/unknown。

## 2026-11-29 官方模型资料一键同步

- `已实现` Windows 统一 CLI/TUI `/api-catalog-sync` 和底层 `scripts/configure_api_pool.py --sync-public-model-catalog` 可刷新八家固定第一方来源并自动幂等登记已核验、详情已解析且类型匹配的当前 route。交互入口可预览/同步当前 route 或完整目录；`--all-model-details` 额外抓取八家当前索引列出的全部唯一详情；`--dry-run` 使用临时缓存且不写持久目录或登记库。快速 route-only 刷新保留仍列于最新索引中的已缓存详情、能力页和未刷新的价目页。读取范围仅为 profile 非秘密字段；不读 Key/Credential Manager、不请求 Provider endpoint、不改 API profile 或 grant。
- `已验证` 2026-11-29 真实全目录 CLI dry-run 与正式同步均成功。正式同步当时有 223 个索引模型、231 份文档：6 index、219 detail、2 detail_unavailable、1 capability、3 pricing；当时解析状态为 217 parsed、4 unrecognized、2 unavailable。当前代码重载同一已校验快照后为 220 parsed、1 unrecognized、2 unavailable；三条 Google agent 详情凭索引 ID、官方 URL slug、H2 ID 和页面代码的一致性通过解析。Lyria 显式 Model code 与索引 ID 冲突，仍不登记。四条当前 route 已自动登记，跳过/失败为 0；安全 loader 确认 2 条 generation capability、4 条 binding，所有 binding 来源哈希均在当前缓存。同步只写公开缓存与登记 sidecar，不读凭据、不请求 Provider endpoint、不修改 API profile 或 grant。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_official_model_catalog tests.test_model_capability_ui -q`：47 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,678 项运行、9 项 Windows 能力跳过、0 失败。Windows TTY/loopback 已覆盖 Chat Completions、Responses、Anthropic Messages、Google Gemini Interactions 的目录/选模/生成路径；Gemini Decision 1 与 Embedding 2 专用连接 smoke 已在同一检查点之前通过。全部仅为 synthetic/mock 本地验证；本增量未重跑 mock E2E。
- `范围限制` 六家固定来源不等于全网所有主流模型；完整详情原文保留 URL/time/hash，但结构化字段仍限于 parser 子集，1 个页面因身份冲突未识别、2 个详情不可用，source-only/unknown 和 tokenizer artifact 仍待处理。官方资料不证明第三方 endpoint 的上游映射、账户权限、计费或实际可用性。阶段细节见[全目录开发记录](development.md#2026-11-29-六家官方模型目录全详情抓取)。

## 2026-11-29 当前 API 池模型字段覆盖状态

- `已实现` 官方目录扫描读取已配置 route 的非秘密模型 ID，按第一方公开 ID、明确 alias 或受限确定形式精确匹配；Windows `/api-capabilities` 展示字段覆盖、官方价格来源和分层价目，支持预览后批量确认登记。public binding 新格式为 v4，保留 route 指纹、来源文档摘要、逐字段覆盖状态和结构化价目表，旧 v1-v3 可读取。
- `已验证` 当前配置池为 2 generation、1 Decision、1 Embedding route；2026-11-29 Windows line-mode TUI 使用本机 12 文档公开目录缓存，预览价目来源和条目后登记 4/4 binding。安全 loader 回读 v4 四条记录，价格字段均为 `parsed`，对应的来源哈希均存在；价目表数量为 Terra 4、Gemini 3.6 Flash 4、Decision 1、Embedding 2。generation capability 仍为 2 条。详细计数见[实施方案](model-provider-configuration-plan.md#2026-11-29-公开模型资料字段覆盖与实池登记)。
- `已验证` 目录解析、binding store、模型能力 UI 定向测试 53 项通过；`.venv\Scripts\python.exe scripts\run_unit_tests.py` 全量运行 1,670 项、9 项 Windows 能力跳过、0 失败。TUI 用本地缓存，无网络、凭据或 Provider 请求；只写非秘密公开登记库，没有修改 API profile。本增量未重跑 mock E2E，历史 7 项结果不作为本次证据。详细结果见[最新开发记录](development.md#2026-11-29-公开模型价格结构化与-v4-登记)。
- `部分实现` 价格结构化目前针对当前池中的 OpenAI 与 Google 型号，完整保留已识别价目表列、服务/上下文档、免费/付费层和生效日期；其他供应商及未解析字段仍是 source-only/unknown。六家固定 adapter、当前 route 和 parser 已知字段构成可验收范围，不是互联网全量目录。`not-published` 仅在明确证据出现时使用，本轮没有该类字段。Tokenizer 仍须精确匹配的 artifact/source/hash。
- `边界` 官方资料只证明上游文档中的身份和字段，不能证明第三方 endpoint 映射、账户权限、价格/配额、服务可用性或模型质量。完整阶段、字段矩阵与回退条件见[模型与 API 配置方案](model-provider-configuration-plan.md#2026-11-29-公开模型资料字段覆盖与实池登记)。

## 2026-11-29 官方模型目录六来源实时复核

- `已实现` Windows `/api-capabilities` 可从六个固定第一方来源获取 OpenAI、Anthropic、Google Gemini、DeepSeek、xAI、Mistral 的公开索引；按官方 ID、明确 alias、协议规定前缀或来源限定的厂商命名空间精确匹配，不按相似名称猜测。索引失败、身份歧义或详情无法解析时保留 unmatched/失败状态，不登记未核验项。
- `已验证` xAI `grok-4.7` generation、Mistral `mistral-large-4` generation、Mistral `codestral-embed` embedding 在隔离目录实时刷新后均匹配且详情解析。当前 Windows 池安全读取到 2 generation、2 dedicated routes；通过代理刷新后 4/4 匹配、4/4 detail parsed，来源为 OpenAI 1、Google 3；缓存六份索引、四份详情、两份独立价格页，共 12 份文档。
- `已验证` 交叉核对现有安全登记库，2/2 当前 generation capability、2/2 generation public binding、2/2 Decision/Embedding binding 均与最新官方来源身份一致。仅更新 profile 相邻的 `official-model-catalog.json`；未修改 profile/登记库、未读取凭据或 Credential Manager，也未向 Provider 发请求。
- `已验证` 新增隔离 Mistral `codestral-embed` 实时刷新：额外抓取独立能力页并解析最大维度 3072；官方页写有默认 1536，但示例返回 1553，结构化默认值保持 unknown。当前实际池无 Mistral route，因此 profile 相邻缓存仍为 12 份文档；没有修改当前 profile 或登记库。
- `部分实现` 缓存硬上限为 74 份文档与 32 MiB，单次最多扫描 64 条 route；结构化字段只覆盖解析器识别的子集。Mistral 索引是 HTML，82 个唯一模型详情路径中 55 个具有可用显式模型 ID，27 个无可用 ID 而跳过。只有精确匹配 `codestral-embed` route 才抓其能力页；最小维度与冲突默认值不猜测。未匹配 route 的详情不抓取；定价与多数未解析字段仅保留原始来源。
- `范围限制` 六个 adapter 不等于所有主流厂商；本次实际池只匹配 OpenAI 和 Google 来源。官方资料不证明第三方 endpoint 的实际路由、账号可用性、价格或兼容性，tokenizer 仍须独立来源和 artifact/hash。字段覆盖与后续计划见[模型/API 配置方案](model-provider-configuration-plan.md#2026-11-29-mistral-embedding-能力字段与-binding-登记修复)。

## 2026-11-29 API 池公开资料全池登记与覆盖

- `已实现` 官方目录公开 GET 对连接中断、超时及临时 HTTP 状态最多重试 3 次；永久 HTTP 错误、响应主机不合规和越域重定向不会重试。刷新失败继续保留旧缓存。
- `已验证` 经 Clash 代理检查四家模型索引和适用的定价页后，安全 route reader 刷新当前 4 条 route：4/4 精确匹配、4/4 详情解析；缓存有 4 份索引、4 份详情和 2 份独立定价页。随后本轮正式 Windows `/api-capabilities` 使用本机缓存预览并一次确认，登记 4/4 成功；安全 loader 复核 2 条 generation capability、2 条 generation public binding 和 2 条专用 binding。未读取凭据、改写 API profile 或请求 Provider。
- `已实现` 全池 TUI 可在一次确认后登记全部已核验且类型匹配的 route，也保留单 route 登记。generation 与公开 binding 分别原子保存；重跑可恢复，但不是跨文件事务。
- `部分实现` 定价页完整保存在公开目录缓存，TUI 显示来源和哈希；价格尚未统一结构化。模型字段仍限于 parser 明确认识的部分；覆盖矩阵见[模型/API 配置方案](model-provider-configuration-plan.md#2026-11-29-全池登记与字段覆盖)。
- `历史快照` 本节登记交互和测试结果早于 xAI/Mistral 适配器扩展；当前来源、缓存限制和实池刷新见顶部“官方模型目录六来源实时复核”。

## 2026-11-29 DeepSeek 目录适配状态

- `历史快照` 本节记录 DeepSeek 接入时的四来源快照；当前覆盖以本文顶部“官方模型目录六来源实时复核”为准。
- `已实现` 官方目录适配器已扩展到 OpenAI、Anthropic、Google Gemini、DeepSeek 四个第一方来源；DeepSeek 使用固定官方文档主机、显式模型表解析、精确官方 ID/文档别名匹配和 SHA-256 原文缓存。表结构不符合预期时拒绝猜测。
- `已验证` 通过 Clash 代理抓取并解析 DeepSeek 官方目录：合成 route 精确匹配，公开 context/max output 可解析，max input 未公开则保持未知。随后安全读取当前 API 池 4 条非秘密 route，用四家来源完成刷新并在 TUI 逐条确认登记；4/4 精确匹配且详情解析成功。
- `范围限制` DeepSeek 价格与 OpenAI、Anthropic、Google 的独立定价页仍仅保存在原始 Markdown，未进入结构化价格数据；四个来源不等于覆盖全部主流厂商或全部公开信息。实际池当前有 10 份文档快照；经正式 TUI 缓存导入再次确认后，安全 loader 复核到 2 条 generation capability 和 2 条专用 public binding 均精确对应当前 route；API profile、职责、授权和凭据未改。

## 2026-11-29 实际 API 池目录登记与 K5 状态

- `历史快照` 本节记录前次实池登记与 K5 检查；当前官方来源与目录缓存以本文顶部“官方模型目录六来源实时复核”为准。
- `已验证` 配置所有者确认登记前，安全 route reader 识别到 2 条 generation 与 2 条 Decision/Embedding route；官方索引及详情刷新后，4 条均精确匹配并成功解析。用户在 TUI 中逐条确认后，store loader 复核到 2 条 generation capability 与 2 条专用 public binding 记录。
- `已验证` 更新的是 profile 相邻的公开模型目录缓存和非秘密登记库；API profile、职责、授权和凭据未改。没有读取 Key/Credential Manager，也未向任何 Provider 发请求。诊断认为 profile 结构可读，同时报告其 schema 早于当前版本；没有执行迁移。
- `当前阻断` K5 安全 helper 返回 `API_DIAG_TOKENIZER_UNKNOWN`。公开模型资料不提供本项目已验证、与实际知识 generation route 精确匹配的 tokenizer artifact/hash；未运行 `/knowledge-plan`，未读取 bundle marker 或章节正文。
- `范围限制` 当前官方目录来源有 OpenAI、Anthropic、Google Gemini、DeepSeek。实际池的 4 条 route 已经四来源刷新、逐条确认并写入缓存和 registry；单次详情页及结构化字段受限，不能宣称已抓取所有主流厂商、所有模型或全部公开信息，也不能由官方 model ID 证明中转服务的实际路由。
- `下一步` 只在取得可验证且匹配的 tokenizer artifact 与 hash、确认 context/output 约束后，复核能力 helper 是否达到 `CAPABILITY_READY`，然后执行本地只读 `/knowledge-plan`。在此之前不生成全书候选或发真实 Provider 请求。实现与命令记录见[开发与验证](development.md#2026-11-29-实际-api-池公开资料登记与-k5-续接)。

## 2026-11-29 API 池全路由官方模型匹配

- `历史快照` 本节是 xAI/Mistral 扩展前的四来源/71 文档状态；当前基线见本文顶部。
- `已实现` Windows `/api-capabilities` 可对最多 64 条已配置生成、Decision、Embedding route 一次扫描 OpenAI、Anthropic、Google Gemini、DeepSeek 官方 Markdown 索引，并按官方 ID、明确列出的别名和受限命名空间规则精确匹配。安全 route reader 只取必要的非秘密字段；不唯一匹配时保持 unmatched。
- `部分实现` 单次全池刷新抓取四份索引、所有精确匹配 route 的唯一模型详情及适用的独立定价页；最多 64 条 route、71 份文档和 32 MiB 缓存，超限时拒绝替换旧快照。完整 Markdown 含来源、时间与 SHA-256；价格页已进入缓存，但价格及其它未识别字段尚未统一结构化。
- `已实现` 扫描后可预览全部已核验的精确匹配 route 并一次确认批量登记，也可只选一条；generation capability 与 public binding、Decision/Embedding binding 分别写入登记文件。生成登记保留已有非空字段；与既有 context 上限冲突的输入/输出字段跳过并提示。详情不足、类型不符或匹配不唯一时不写入。该动作不改 API profile、凭据、授权或 tokenizer。
- `已验证` Windows keyboard TTY `--profile-catalog-scan` 用隔离缓存完成 generation、Decision、Embedding 三条 synthetic route 的扫描、一次确认及分库登记；profile/cache 字节不变、无凭据读取、无网络请求。当前 API 池的 4 条 route 已四来源刷新、4/4 匹配；本轮正式缓存批量登记 4 条成功，安全 loader 复核 2 条 generation capability、2 条 generation binding、2 条专用 binding 精确对应当前 route。整仓单测 1,656 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 7 项通过。最新结果见[开发记录](development.md#2026-11-29-全池批量登记与字段覆盖补充)。
- `边界` 来源现包括 OpenAI、Anthropic、Google Gemini、DeepSeek。全池刷新抓取全部精确匹配 route 的唯一详情页；64 条 route、71 份文档和 32 MiB 缓存上限以上拒绝刷新并保留旧快照。完整 Markdown 缓存并不等于所有信息都已结构化登记；官方资料不认证中转服务实际映射、可用性、价格、配额或兼容性；未解析值保持 unknown，tokenizer 不从模型名或公开 token 上限推算。每条记录独立原子保存；中途取消或写入失败时之前已确认的记录保留，可重跑完成剩余 route。

## 2026-11-29 官方公开模型目录匹配

- `历史快照` 本节记录全路由扫描实现前的单 route 能力；当前状态见本文顶部“API 池全路由官方模型匹配”。
- `部分实现` `/api-capabilities` 可在线读取 OpenAI、Anthropic、Google Gemini 官方 Markdown 索引，并抓取当前选择型号的官方详情；按官方 ID、明确列出的别名或受限命名空间规则精确匹配 API 池模型 ID。没有唯一匹配时拒绝导入。该阶段仅支持这三家来源，不代表覆盖所有主流模型厂商或每个模型详情页。
- `已实现` 操作者确认后，才将已识别的上下文、最大输入/输出等字段写入精确生成 API/协议/模型/endpoint 能力记录；只填空字段，逐字段保存来源。缓存含抓取时间与 SHA-256，可在刷新失败后由操作者确认复用。公开文档请求不读取 API profile 或凭据。
- `已实现` 同一 `/api-capabilities` 入口可选已校验的 Gemini Decision/Embedding route；确认后将公开详情写入独立 `public-model-bindings.json`，按 route/provider/protocol/model/endpoint 指纹精确绑定，保留官方详情 URL、抓取时间及文档 SHA-256。D1 的 `max_output_tokens=0` 与 E2 的维度范围不进入 generation-only registry，也不改变 API profile、凭据、授权或 tokenizer。
- `已验证` 本阶段 route reader/store/UI 定向回归 64 项通过；Windows keyboard TTY `--decision-catalog-import`、`--embedding-catalog-import` 分别从隔离缓存成功导入。两个 smoke 均断言 profile、cache、generation registry 字节稳定且无凭据读取。整仓单测为 1,639 项通过、9 项 Windows 能力跳过，mock E2E 为 7 项通过。前一阶段 OpenAI generation route 的 `--catalog-import` TTY smoke 仍覆盖原 UI 路径。详细命令见[实施与验证记录](development.md#2026-11-29-gemini-decision-与-embedding-公开模型资料登记-windows-tty)。
- `边界` 来源仍只有 OpenAI、Anthropic、Google Gemini；每次刷新抓取三家索引和所选模型详情，不遍历全部详情、不批量登记 profile 中所有模型，也不代表覆盖所有主流供应商。完整 Markdown 会缓存，结构化资料仅记录解析字段。官方资料不认证中转服务实际映射、可用性、价格、配额或兼容性；未解析值保持 unknown，tokenizer 不从模型名或公开 token 上限推算。

## 2026-11-29 模型目录限制字段读取

- `历史快照` 下列“endpoint 目录自述”状态只描述该增量完成时的能力；官方公开资料匹配已在上方实现。
- `已实现` API 向导在用户显式查询模型目录并选择精确模型 ID 后，可显示 endpoint 目录项明确返回的 context/output 限制；字段缺失、类型无效或值冲突时显示未知。
- `边界` 该目录是所配置 endpoint 的自述，可能来自中转渠道；不认证官方模型身份，不从模型 ID 推断 tokenizer，也不自动写入模型能力 registry。知识 route 仍需既有能力登记提供经过核实的 tokenizer、context 和 max output，见[开发记录](development.md#2026-11-29-模型目录限制字段发现)。
- `未验证` 用户真实 endpoint 是否返回这些字段、目录字段是否准确、tokenizer 与该 route 是否匹配，以及真实 API profile/凭据均未在本轮检查。相关测试为本机 loopback/synthetic。

## 2026-11-29 K5 知识预算预检就绪度

- `已核实` 用户说明 API 池已配置；2026-11-29 再次通过安全本地 helper 检查知识职责，route 可解析但没有精确匹配的模型能力登记（`API_DIAG_CAPABILITY_UNKNOWN`）。未读取密钥/凭据、未联网，也未输出 route 值。
- `已实现/验证` `/api-capabilities` 现在会明确提示精确绑定与 `/knowledge-plan` 所需的 tokenizer/context/output/source；定向回归 76 项和 Windows keyboard TTY synthetic smoke 通过。此改进不代表真实 route 已登记。
- `未验证` tokenizer、模型 context/output 限额与当前 bundle identity；本轮未运行预算预检、未读取 bundle marker 或章节内容。SourceArchive、RAWs_AI、外部人读版根目录及两个 marker 的存在是 2026-11-28 的检查结果，不代表本轮复验。
- `已验证` 统一 CLI 能在预检前停止并提示 `/api`、`/api-capabilities`；本轮整仓单测 `scripts\run_unit_tests.py` 为 1,615 项通过、9 项 Windows 能力跳过，mock E2E `tests\run_tests.py` 为 7 项通过。此前 capability UI/诊断/K5/CLI 定向回归 193 项通过、1 项平台能力跳过；Windows interactive TTY `--capabilities` synthetic smoke 通过。loopback/合成记录不代表 Provider 验收。
- `下一步` generation route 继续使用精确 capability record；Decision/Embedding route 使用独立公开资料登记。按 API 池中出现但尚无第一方 adapter 的模型 ID 扩充来源，未唯一匹配时保持 unmatched。K5 知识 route 仍需精确 generation capability、可信 tokenizer 与 context/output 依据，通过安全 helper 复核后才运行 `/knowledge-plan`。真实翻译或知识请求仍须单独满足授权与预算。

## 2026-11-28 R8c-5 Windows TTY 与四协议组合验收

- `已验证` Windows keyboard TTY 分别贯通 Chat Completions、Responses、Anthropic Messages、Google Interactions 的 v15 职责意图配置、能力登记和 loopback runtime 请求。supported 时注入协议原生字段；能力设为 unknown 后省略字段。
- `已验证` 4 个协议 smoke、242 项定向回归、1,609 项整仓单测和 7 项 mock E2E 通过；完整命令见[开发记录](development.md#2026-11-28-r8c-5-windows-tty-与四协议组合验证)。
- `边界` 全程为临时 profile、synthetic credential 和本机 loopback；未读取用户真实 API 池/凭据或访问 Provider。真实 endpoint 兼容性、生产质量收益、Ubuntu TTY/Secret Service 和部署未完成。

## 2026-11-28 R8c-4 职责推理意图精确运行时映射

- `已实现` 已保存 profile v15 的非秘密职责意图随 runtime 传递并绑定 profile 摘要；`UnifiedAgent` 按当前实际 provider、endpoint digest、protocol、model ID 精确查 capability registry。仅有 supported 声明、协议字段一致且 evidence 为文档/契约/端点测试时注入对应 native value；其余情况保持服务默认。主路由与 fallback 各自匹配，Gemini Decision 1/Embedding 2 专用请求不受影响。
- `已实现` 翻译流水线、返工和终审 Agent 明确声明角色；Chat Completions 使用 SDK `extra_body`，其余协议使用既有 adapter 参数。没有增加推理字段错误重试或改变 fallback 语义。
- `已验证` 四协议 client-to-local-loopback 请求检查 wire payload；定向回归 443 项通过，覆盖知识抽取/审核与 runtime 恢复绑定；Windows TTY composite 已在 R8c-5 完成。2026-11-29 当前工作树整仓单测 1,615 项通过、9 项 Windows 能力跳过，mock E2E 7 项通过。
- `边界` 真实 API 池仍按用户报告视为已配置，但未读取 profile、密钥或 Credential Manager。registry evidence 是配置者声明，不代表真实转发端点接受参数；没有真实 Provider 请求或译文质量证据。
- `下一步` R8c 本地阶段已结束；从 K5 知识 route 的精确能力登记与本地预算预检继续。真实模型/endpoint 原生参数支持仍需独立授权和预算。

## 2026-11-28 R8c-3 职责推理意图配置

- `已实现` API profile schema v15 为已分配职责保存可选的内部推理意图；v1–v14 可读取，普通旧 profile 编辑不自动升级，新建 profile 使用空意图对象，旧 profile 只有在 `/api` 中显式配置并确认才升级。
- `已验证` Windows keyboard TTY 从统一 CLI 配置并保存 synthetic `INITIAL_MODEL=high`，重开菜单确认高亮回读；验证 profile v15、无明文 Key、无 Provider 请求，临时 synthetic 凭据已清理。跨配置/协议/runtime/CLI 定向回归 556 项运行、1 项能力跳过、0 失败；整仓单测 1,598 项运行、9 项能力跳过、0 失败；mock E2E 7 项通过。
- `边界` 此值是职责偏好，当前 runtime 尚未消费，不会更改任何协议请求。用户已说明真实 API 池已配置，但本阶段未读取真实 profile 或凭据；其 schema、endpoint 连通性与模型能力仍未知。
- `历史状态` R8c-4 已在本文件顶部记录；R8c-3 TTY 及 profile/schema 验收是前置阶段证据。

## 2026-11-28 R8c-2 原生推理能力登记

- `已实现` 四协议生成请求 builder 支持显式原生推理字段序列化；缺省时 payload 不变。能力 registry v2 按 provider、endpoint digest、protocol、model 精确登记 unknown/supported/unsupported、native field、四档内部意图值和证据等级。
- `兼容` v1 registry 可原样读取；仅显式保存升级为 v2，旧记录默认推理能力 unknown。Windows/line-mode 向导只操作选定绑定，diagnostics 只呈现状态与证据等级，不暴露映射值、来源引用或 tokenizer 路径。
- `边界` registry 与向导存的是配置者声明，不认证供应商文档或实际 endpoint 行为；没有改 API profile/runtime、没有启用原生参数。Gemini Decision 1 和 Embedding 2 是专用 API，不使用生成协议 reasoning 登记。
- `验证` capability store/UI/API diagnostics/四协议定向回归最终 82 项通过；整仓单测 1,589 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 7 项通过。完整时间点和边界见[开发记录](development.md#2026-11-28-r8c-2-推理能力登记)。
- `安全` 用户已告知 API 池配置完成；本任务没有读取真实 profile/密钥、访问 Credential Manager 或发送真实 Provider 请求。
- `下一步` R8c-3 为职责级内部推理意图增加显式 profile 配置，再实现精确 runtime join；unknown/unsupported 及 route mismatch 必须继续不传原生参数。

## 2026-11-28 Gemini Embedding 2 自定义维度

- `已实现` API 向导保留默认/推荐维度选择，并可配置 128–3072 之间的整数输出维度；统一校验覆盖 API profile、同步 provider、保存绑定 probe 和异步 batch state。
- `已验证` 相关单测 218 项通过；整仓单测 1,581 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 7 项通过、0 失败（227.083 秒，退出码 0）。SDK loopback 与 E2E 均只访问本机；相关 Python `py_compile`、`git diff --check` 通过。
- `未验证` 任意自定义维度的项目检索质量、延迟、存储和账单；需隔离候选、人工标签与 development/held-out 评测后再选择。

## 2026-11-28 E1 合成 development reviewer calibration analyzer

- `已实现` 新增 split-only development 答案键与离线分析器；读取 2-10 份冻结、仓库外 CSV，按源文/候选锚点保守匹配 seeded defects 与 control，输出检出率、严重错误检出、控制项误报、未匹配/多义项、维度评分均值及评审判断一致度。held-out packet/key 不由分析器加载。
- `已实现` 统一 CLI/TUI 提供 `/gemini-quality-review-analyze`；精确二次确认，报告在仓库外排他新建，只包含聚合和输入 hash，不含原始评审 ID、理由、source/candidate text 或 anchors。
- `已验证` 校准分析器/fixture/exporter 定向回归 17 项通过；Windows keyboard TTY 从 unified main menu 实际完成双 reviewer synthetic 表单读取与匿名 development 报告创建。整仓单测 1,579 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 7 项通过、0 失败。
- `未完成` 当前没有人工填写表单、校准结果、语义仲裁或 rubric 冻结；分析器不认证盲化、评审身份和独立性，不自动评判校准通过。仍未请求真实 Google，也无 D1/Embedding 2 或翻译质量证据。

## 2026-11-28 Gemini E1/G3 预登记准备

- `已实现` 新增[Gemini Decision 1 / Embedding 2 质量评测预登记模板](../../templates/gemini-quality-preregistration.md)，提供权利/接收方/数据类别、split 与 hash 冻结、双人标注与仲裁、模型/索引/策略冻结、数值门槛、账单证据、可选配对译文盲评、预算停止条件和回滚记录字段。
- `已实现` E1 有原创双故事合成校准包：development/held-out 各两话，按故事隔离；answer key 含严重/主要错误及正确控制锚点，review packet 不含标签。统一 CLI/TUI 可将 development packet 和空白表排他导出到仓库外新目录并生成 hash manifest。详见[评审者校准材料](../../evaluation/gemini-quality-calibration.md)。
- `部分实现` 导出和结构契约已验证，但答案键仍在同一工作树，导出器不能强制 reviewer 隔离；尚无独立双语评审表、仲裁记录、校准阈值或人审验收。
- `边界` 模板是待填写的受控记录骨架，不是审批、held-out 技术门禁或授权事实；项目、作品、endpoint、预算、评审人和阈值均未由本轮推定或填入。
- `未完成` E1 reviewer calibration、严重错误检出与分歧仲裁尚未实做；E3/G3 真实评测仍需数据及接收用途授权、独立标签、预算和事前量化门槛。
- `下一步` 评测负责人先从统一 CLI/TUI 导出并安排仓库外 development 盲评，完成仲裁与 rubric 冻结后再考虑 held-out；数据所有者与质量负责人需在真实模型/项目数据评测前完成适用的预登记、授权和配置冻结。

## 2026-11-28 E2 联合评测留出集门禁

- `已实现` 联合 evaluator 的 CLI/TUI 支持 development-only 查看、复核后冻结 development、冻结后一次性评估 held-out。单次命令的三份 gold 和 group sidecar 必须只含当前 split；冻结绑定输入和报告 hash、实验身份、bootstrap 配置及匿名 query ID hash，held-out query ID 重叠时拒绝。
- `已实现` 结果状态位于显式指定的仓库外已有目录；freeze 可幂等核对同一 development 状态，held-out 报告以排他创建保存并拒绝第二次运行。具体行为和剩余风险见[评测契约](../../decision-ranking-evaluation.md#2026-11-28-embedding-2-与-decision-1-联合评测)。
- `已验证` evaluator + unified CLI 定向测试 144 项运行、1 项 Windows 能力跳过、0 失败；整仓单测 1,566 项运行、9 项 Windows 能力跳过、0 失败。Windows keyboard TTY 实际完成 Development、freeze、held-out 三阶段，报告/状态 hash 和输入不变性通过，3 次 evaluator 子进程且无 Provider 请求。
- `边界` 这是执行防重复门禁而非权限系统；不能阻止直接访问输入/聚合输出或删除外部状态目录，不认证评审者、审批、数据用途授权或量化门槛。没有使用项目数据、外部 Provider 或真实 Google。

## 2026-11-28 Gemini Embedding 2 x Decision 1 联合评测器

- `已实现` 新增离线 2x2 TM 排名消融：baseline/candidate Embedding index 分别与 cosine、D1 Noul、Choice、Score 比较；校验同数据集、索引、D1 策略、候选顺序、标签和 capture 覆盖，报告 top-1/Hit Rate/MRR、配对主效应/交互及请求、token、可用费用和组合延迟。详见[评测契约](../../decision-ranking-evaluation.md#2026-11-28-embedding-2-与-decision-1-联合评测)。
- `已实现` 统一 CLI/TUI 菜单及 slash 命令注册 `/tm-model-ablation-evaluate`，用固定 argv 调用离线评测；要求仓库外匿名 gold、默认 development、held-out 显式选择和执行前确认，不读取 API profile/凭据、不联网。
- `已验证` 联合评测相关 65 项通过；CLI + evaluator 定向测试 138 项运行、1 项 Windows 能力跳过；Windows 整仓单测 1,551 项运行、9 项能力跳过、0 失败。dispatch 集成测试实际启动 evaluator 子进程；`tests/run_windows_tm_model_ablation_tui_smoke.py` 经 Windows keyboard TTY 菜单完成合成 gold 评估并确认输入哈希不变。mock E2E 既有结果为 7 项通过，本次未重跑；E2E 不覆盖该离线评估菜单动作。
- `边界` 本轮 mock E2E 运行了现有流水线集成用例，但不直接执行该离线评估菜单；没有运行真实模型，也没有可据此声称的 D1 排序、Embedding 召回或译文质量收益。该工具只生成匿名离线汇总，不改变运行时配置、Embedding snapshot 或生产排序。
- `下一步` E2 本地工具已实现；进入 G3 前须取得获准 development/held-out 材料及 Google 接收用途授权、独立标签/仲裁、预算和预登记验收门槛。缺少这些条件时保留未验证状态与现有生产策略。

## 2026-11-28 Gemini Decision trial v6 TTY recovery verification

- `已验证` Windows keyboard TTY 的 API 配置到 D1 trial 发送路径成功，v6 gold 保存 17 个 synthetic cached tokens；收到响应后模拟进程中断，再经人工 `RECORD ERROR` 恢复的路径成功，v6 cached-token 保持 `null`。两个 loopback smoke 均为 PASS，外部 Provider 请求数为 0。
- `已验证` 当前 Windows 工作树整仓单测 1,539 项运行、9 项平台能力跳过、0 失败；mock E2E 7 项通过、0 失败。
- `边界` 两条路径使用 synthetic profile、trial 与响应，不证明真实 Google 服务用量、费用或质量；G3 仍等待获准样本、独立标签/仲裁、接收用途授权、预算及预设门槛。详见[开发记录](development.md#2026-11-28-windows-gemini-decision-trial-tty-v6-harness)。

## 2026-11-28 Gemini Decision 1 cached-token trial v6

- `已实现` reviewed-run 的生产 RAG D1 observation 与 request intent / stage report 记录 SDK `total_cached_tokens`；request intent schema v2 写入新字段并继续读取 v1。数值缺失或不一致时保留未知，不改变 D1 排名。
- `已实现` controlled trial 输出 gold v6，离线 evaluator 兼容 v5/v6；v5 原字段和 report v3-v6 不变，v6 使用 report v7-v10 并追加 cached-token 聚合。v3 checkpoint/intent 仍可恢复，旧 v5 gold 文件保持原样。
- `已验证` evaluator/trial 定向 62 项通过；Windows 整仓单测 1,539 项运行、9 项能力跳过、0 失败；mock E2E 7 项通过、0 失败。E2E 只访问本机 mock server。
- `未验证` 实际服务缓存用量、账单、延迟/成本收益与模型质量均未知；本地 synthetic tests 不是 Google endpoint 或项目质量证据。

## 2026-11-28 Windows API / Provider 阶段验收

- `已验证` R8b-1 本地调用职责矩阵已按实际 outbound callsite、payload 类别、grant/source 拒绝顺序、protocol 与 fallback 测试完成交叉映射；覆盖翻译流水线、终审/返工、知识、metadata、Gemini Decision 1、Embedding 2 与配置 probe。具体入口和测试位置见[模型与 API 配置方案](model-provider-configuration-plan.md#2026-11-28-r8b-1-windows-route-矩阵对照与本地验收)。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,532 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 mock E2E 通过、0 失败。当前工作树这两项均为本轮实际执行。
- `已实现` 生成 API pool 的 Chat Completions、Responses、Anthropic Messages、Google Interactions 与 Google Decisions/Embeddings 专用 route 已有本地契约覆盖；Windows 四生成协议 TTY loopback 子项已验收。
- `边界` 没有真实服务/账户/费用/翻译质量验证。Gemini D1 的 Choice/Score 仍限受控 trial，风险 Noul 仍是 shadow；生产排序继续采用保守 reviewed-TM Noul rerank 与 cosine fallback。G3 前置未满足前不自动扩大职责。
- `下一步` 复杂模型职责等待明确业务触发规则；G3 需获准 development/held-out 样本、独立标签与仲裁、接收用途授权、预算及事前门槛。全项目阶段 0–5 与真实内容质量验收仍按[路线图](roadmap.md)继续。

## 2026-11-28 Gemini Decision 1 集成边界复核

- `已实现` Decision 1 生产用途是最多 8 条已审核 TM 原译候选的 Noul relevance/fidelity 保守重排；同 query 一次请求至多 16 个 Noul 问题。不确定、无效或失败时保持 cosine。
- `已实现` Choice（含 `none_usable`）与五档 Score 仅在受控 trial；单话 source/draft 风险 Noul 仅写独立 shadow ledger，不改变终审、返工或发布。
- `已核对` Google 当前官方契约仍为 Beta `/v1beta/decisions`；最多 1,000 个问题、256K-token 输入及文本/图像/音频/视频/PDF 是服务能力，不是本项目候选/数据范围。当前 D1 多问题共用一次请求，项目流程仍为文本-only。response usage 暴露 `total_cached_tokens`，当前公开 create 示例/reference 未给出项目可设置的 cache binding 参数；当前 reference 列单请求 route，未列独立 Decisions batch route。本机 probe 仅观测缓存 token 字段，不据此推算费用或宣称本项目配置了缓存。
- `已验证` Windows `/api` TTY probe loopback 显示 fixture 的 37 input tokens 与 7 cached tokens；一次本机请求、profile 字节不变、synthetic credential 隔离。最新 D1/Embedding 2/RAG/API pool 定向回归 506 项通过，相关 Python `py_compile` 与 `git diff --check` 通过；loopback 与单测均不代表真实 Google usage、费用、质量或延迟。
- `未验证` 没有真实 Google 模型准确率、项目检索/翻译收益、账号费用/延迟或多模态项目能力证据；G3/G4 门槛未完成。详细边界见[Decision 排序评测](../../decision-ranking-evaluation.md#2026-11-28-官方契约与项目集成复核)。

## 2026-11-28 Embedding 2 countTokens 限流诊断

- `已实现` Gemini Embedding 2 probe 保留经验证的 countTokens HTTP 状态码；429 显示为 `rate_limited` / HTTP 429，状态不可用时仍以 `token_preflight` 失败关闭。错误正文和密钥不显示，countTokens 失败不会发送 embedding。
- `已验证` 本机 loopback + 真实 Google SDK 只发一条 429 countTokens 请求；Windows keyboard TTY 显示限流和未发送 embedding，profile 字节不变、凭据隔离。API/probe/Embedding 定向 203 项和 TTY/probe 定向 46 项通过；整仓单测 1,532 项运行、9 项 Windows 能力跳过、0 失败。详见[开发记录](development.md#2026-11-28-embedding-2-counttokens-限流诊断)。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py` 的 mock E2E runner 退出码 0；负向 fixture 堆栈属于预期输出。
- `未验证` 未访问真实 Google endpoint 或用户账号。该诊断改进不证明实际配额、费用、召回或模型质量。

## 2026-11-28 Embedding 2 向导用量反馈

- `已实现` `/api` 保存的 Gemini Embedding 2 probe 在成功后显示 SDK `countTokens` 对最终带 document 前缀输入的计数；该值明确标注为预检 tokens，不是费用金额。Decision 1 的 SDK 响应用量显示保持独立。
- `已验证` Windows keyboard TTY + 本机 SDK loopback 显示 8 tokens、核验先 countTokens 后 embedding、profile 字节不变和凭据隔离。整仓单测 1,530 项运行、9 项 Windows 能力跳过；mock E2E 7 项通过。详见[开发记录](development.md#2026-11-28-embedding-2-probe-显示预检-token-数)。
- `未验证` 未访问真实 Google endpoint/账号，因此真实 token 计数行为、成本、检索指标、模型质量及对翻译质量的影响仍未知。
- `下一步` 继续 R8b-1 外发授权拒绝矩阵；G3 需获准 development/held-out 数据、独立标签/仲裁、接收用途授权、预算和事前门槛。

## 2026-11-28 Windows TUI Gemini Decision trial 闭环

- `已验证` Windows keyboard TTY smoke 从统一 `/api` 管理入口创建隔离 Gemini Decision binding，随后运行 `/tm-decision-trial` development split 并捕获 trial 结果。Harness 核验 profile 保存/回读、数据授权与来源声明、显式发送、单条 SDK 请求、checkpoint 完整、输入未变和结果不含原文/译文/凭据。
- `已验证` 本地 `127.0.0.1` loopback 收到一次 `/v1beta/decisions`；smoke 成功，外部 Provider 请求数为 0。测试中的 paid tier、overseas 来源和标签为 synthetic fixture。
- `未验证` 没有真实 Google endpoint/账号/账单或项目 gold set；此结果不证明 Decision 排序质量或译文收益，G3 前置仍见[路线图](roadmap.md#2026-11-28-gemini-decision-1-配置-probe-用量可见性)。

## 2026-11-28 Gemini Decision 1 配置 probe 用量可见性

- `已实现` `/api` saved-binding Decision probe 将 SDK 提供的有效输入 token 数带到 TUI 结果摘要；缺失或无效时明确显示“未返回”。这是 token 计数，不是费用金额；completion token 数不作推断。
- `已验证` Windows 键盘 TTY 本机 loopback 显示 fixture 的 37 input tokens，profile 字节保持不变，合成凭据隔离；定向测试 180 项通过，整仓单测 1,528 项运行、9 项 Windows 能力跳过、0 失败。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py` 的本机 mock E2E：7 项通过、0 失败（220.506 秒，退出码 0）；负向 fixture 的错误堆栈为预期输出。
- `未验证` 未访问真实 Google endpoint 或真实账号，因此实际 SDK 用量字段、费用、模型质量和服务表现仍未验证；当前改动不改变 Decision 生产路由或 RAG 策略。
- `下一步` 依[路线图](roadmap.md#2026-11-28-gemini-decision-1-配置-probe-用量可见性)继续 G3 前置与独立质量评测。

## 2026-11-28 Gemini Embedding 2 API probe 对齐

- `已实现` 配置向导的 Gemini Embedding 2 probe 会在发向量请求前执行与运行时相同的 `countTokens` 预检；预检错误会阻止 embedding 请求。输入为固定 synthetic 文本，不读取项目内容。
- `已验证` Windows TTY 本机 loopback 成功和 embedding 429 场景均通过；178 项 API pool/probe/TTY 定向测试通过，整仓单测 1,526 项运行、9 项平台能力跳过、0 失败。具体命令及结果见[开发记录](development.md#2026-11-28-gemini-embedding-2-api-probe-与运行时预检对齐)。
- `未验证` 未请求真实 Google endpoint、读取真实凭据或测量真实成本/延迟；D1 排序、Embedding 召回和最终译文收益仍无项目级 gold set 或 held-out 证据。
- `下一步` 继续按[路线图](roadmap.md#2026-11-28-gemini-embedding-2-api-probe-契约对齐)推进 G3 前置准备；未通过获准 held-out 评估前，不扩大 D1 生产用途或切换 Embedding snapshot。

## 2026-11-28 R8b-1 普通知识抽取来源拒绝顺序

- `已验证` 普通知识抽取在 `source_text` grant 存在但 provider origin 为 `unknown` 时，于读 Key、发现/读取章节和创建 client 前拒绝，且没有输出目录。TM Embedding paired trial 的默认入口及双 profile CLI 均验证了来源拒绝；双 profile CLI 另覆盖 candidate 缺少 `source_text` grant，两类拒绝均发生在 candidate Key、candidate map、intent 和 trial artifact 之前。整仓单测为 1,524 项运行、9 项 Windows 能力跳过、0 失败；E2E 本次未重跑。
- `未完成` R8b-1 仍需继续核对其余实际外发 action 的 payload、grant、source/protocol、Key 读取顺序与可达 fallback；本增量不构成矩阵整体验收。

## 2026-11-28 R8b-1 返工来源拒绝顺序

- `已验证` 显式 AI rework route 在类别 grants 完整但 provider origin 为 `unknown` 时，于 API Key 读取前拒绝；相关 pipeline/review、knowledge、metadata、Decision、Embedding、API runtime 与 CLI 回归 615 项运行、2 项平台能力跳过、0 失败。此增量只改测试。
- `未完成` R8b-1 的外发职责拒绝矩阵仍在逐入口补齐；本条不代表所有 action、payload、grant、source/protocol 与 fallback 组合均已验收。

## 2026-11-28 Gemini Decision 1 / Embedding 2 当前实现边界

- `已核实` 本次已读取引用的“翻译工作流文档体系”“翻译工作流计划方案”“翻译工作流开发实施（旧）”会话。旧会话包含只改文档阶段的历史范围；当前实现范围以本轮用户要求和仓库现行代码为准。
- `已实现` 生成 API 池支持 Chat Completions、Responses、Anthropic Messages 与 Google Interactions；Google Decision 1 和 Embedding 2 使用各自专用 Decisions/Embeddings SDK route，不伪装成普通文本生成协议。
- `已实现` D1 当前在 reviewed-TM RAG 中用 Noul 做保守 relevance/fidelity 重排；Choice、Score 和译文风险信号处于受控 trial/shadow。Embedding 2 已接入文本 RAG、TM/章节对齐和隔离候选评测；项目不能据 Google 的多模态能力推断已建立媒体输入与授权契约。
- `已补齐` `/api` D1 synthetic probe 已在一次共享输入请求中检查 Noul、Choice、Score 三种响应结构；不会测模型质量或发送项目内容。Embedding probe 仍检查一个 synthetic 向量。
- `已验证` Windows API probe/向导/协议定向回归 187 项通过；D1/Embedding/RAG/evaluator/API/TTY 扩展回归 393 项通过；整仓单测 1,520 项运行、9 项平台能力跳过、0 失败；mock E2E 7 项通过、0 失败。SDK loopback 仅访问随机本机地址；没有真实 Google 请求或用户凭据读取。详细耗时见[开发记录](development.md#2026-11-28-windows-gemini-decision-1-typed-probe-补齐)。
- `已验证` 后续 Windows 键盘 TTY loopback smoke 实走保存的 Decision binding 与 `/api` 菜单，一次本机 SDK 请求验证 Noul/Choice/Score，且 profile 字节保持不变；详见同一开发记录。该 smoke 的原 Noul-only fixture 与未初始化 profile 快照一并修正。
- `未验证` 没有本项目人工 gold set、held-out 指标或配对译文盲评；真实服务可用性、检索质量、质量增益、成本/延迟仍未知。G3 前置条件和路线见[模型配置方案](model-provider-configuration-plan.md#2026-11-28-windows-gemini-decision-1-typed-probe-补齐)。

## 2026-11-27 文档规划只读复核

- `已验证` 本次文档复核开始时分支为 `codex/translation-workflow-audit-20261117`，HEAD 为 `3d38478334d6dbe37a98ab792fa904efb51c35b5`，工作树干净；本机虚拟环境 Python 为 3.14.7。此为编辑前快照，不代表其他 checkout、安装包或部署环境。
- `部分实现` 当前 [API 向导](../../../scripts/configure_api_pool.py) 引用生成协议目录，并包含知识审核、元数据翻译、独立返工和可选复杂校对的配置路径；[协议适配器](../../../api_protocols.py) 与下方四协议 loopback 记录相互印证本地接线，不能证明真实渠道兼容。统一入口和职责边界见[统一 CLI 计划](unified-interactive-cli-plan.md)及[架构与边界](../../architecture.md)。
- `部分实现` [Embedding provider](../../../embedding_provider.py) 对 Gemini Embedding 2 请求执行 token 预检；[RAG](../../../rag_engine.py) 包含 reviewed-TM Decision 重排调用。下方记录和测试证据说明本地契约已有覆盖；真实服务、项目检索质量及成本仍未验收。
- `部分实现` 路线图阶段 0–3 有局部能力但未整体验收；阶段 4 的第二场景为`计划`，阶段 5 的本地交互入口为`部分实现`。目标是从获准来源到知识审核、逐话翻译和可追溯发布；目前真实全书知识、首话试译及质量评价尚无本次复核的完成证据。差距与近期顺序见[路线图复核](roadmap.md#2026-11-27-全流程差距与近期实施顺序)。
- `已验证` 本次仅检查代码、依赖声明、Git 状态和既有记录；没有重跑测试、读取私有 profile/凭据或书籍正文，也没有调用 Provider。下方 1,515 项单测与 7 项 mock E2E 是已有记录，不是本轮新运行结果；其工作树、环境和覆盖范围以[开发记录](development.md#2026-11-27-windows-http-consent-按活动-action-路由限定)为准。
- `未知` 用户引用的“翻译工作流文档体系”和“翻译工作流开发实施”两条对话：本次工具检索未发现可调用的 `read_thread`，无法读取其内容；不以对话标题或历史推测替代内容。现有仓库文档和代码是本次分析依据。真实 endpoint、账号、私有 profile、凭据、费用、真实作品质量和已部署 artifact 均未核验。

## 2026-11-27 Windows API action 凭据与 Google 协议状态

- `已实现` CLI provider action 按用途选择 generation-only、embedding-only 或通用配置；profile activation 只传脱敏 metadata、路径和摘要，pool/Decision/Embedding secret 在对应 route 授权后惰性读取。临时 API session 会清除 profile 懒加载上下文，Decision trial 在写 `sent_unknown` 前完成 preflight 与凭据解析，Embedding async batch 在 `SEND` 后读 key。直接环境 Key 的兼容优先级保留。
- `已实现` profile activation 仍校验全 profile HTTP route 的结构；公网 HTTP 同意针对当前 Provider 子进程环境中已分配职责/fallback routes，以及该操作装载的 Embedding route。未分配 pool slot 和未装载的专用 route 不触发确认或读取其 Key。生成环境会包含全部已分配职责 routes，所以确认范围不一定只对应某个单独阶段实际发出的请求。细节见[开发记录](development.md#2026-11-27-windows-http-consent-按活动-action-路由限定)。
- `已补齐` Gemini Decision rerank/shadow/trial 和 Embedding 2 sync/async 的若干来源、grant 拒绝顺序测试。D1 shadow 与 trial 在来源 unknown 时、trial 在 grant 缺失时，均于密钥解析和发送状态前失败。
- `已验证` 当前 Windows checkout `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,515 项运行、9 项 Windows 能力跳过、0 失败（159.271 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 mock E2E 通过、0 失败（231.342 秒，退出码 0）。负向 fixture 的 content-filter/段落错配堆栈是预期输出。回归使用 synthetic profile/vault 或 loopback；未调用真实 Provider。
- `已复核` Google Interactions adapter 默认使用稳定 `v1`、请求显式 `store: false`，Decision 1 与 Embedding 2 继续走各自 Developer API 专用 SDK route。当前 D1 生产用途是 reviewed-TM relevance/fidelity 保守重排；Choice/Score 与风险分类仍处受控试验，Embedding 2 仍是文本索引/查询路径。
- `边界` 没有读取真实 profile、Credential Manager 或项目正文。实际 Windows Credential Manager 读取、真实 endpoint、价格、配额、延迟、召回与译文质量均未验证；HTTP 同意只覆盖当前子进程环境的 route，不验证网络路径安全。
- `下一步` 继续完成 R8b-1 其余 action 的 payload/grant/source/protocol/fallback 拒绝矩阵；G3 等待获准 development/held-out 样本、独立标签与仲裁、Google 接收用途授权、预算和事前质量门槛。详见[最新验证](development.md#2026-11-27-r8b-1-外部调用授权拒绝与-key-读取顺序)、[配置计划](model-provider-configuration-plan.md#2026-11-27-r8b-剩余职责矩阵与执行顺序)、[续接点](2026-11-22-unified-cli.md#2026-11-27-最新续接点google-调用授权拒绝矩阵)。

## 2026-11-27 Windows API runtime 凭据范围

- `已实现` Provider runtime 只从系统密钥库读取被职责分配或 fallback 实际引用的 API pool 凭据；未分配 slot 保留在 profile，但不进入运行环境。配置向导和管理流程的全量读取行为未变。
- `已验证` API pool、runtime、CLI 与 Windows TUI smoke 279 项通过、1 项平台能力跳过；没有访问真实用户凭据或 Provider。
- `边界` 已绑定的生成凭据及配置中的 Gemini Decision/Embedding 凭据仍在明确启动 Provider 操作时读入环境；单条请求执行时仍有各自的授权和来源门禁。详见[开发验证](development.md#2026-11-27-windows-api-运行时跳过未分配凭据)。
- `下一步` R8b-1 仍需逐入口完成实际 payload × grant × route 契约；更细的凭据延迟加载需要覆盖 CLI 的每种 Provider action。

## 2026-11-27 Windows API 向导四协议复验

- `已验证` Chat Completions、Responses、Anthropic Messages、Google Interactions 四条 Windows 键盘 TTY loopback 场景均通过模型目录查询、模型选择/保存及一次固定 synthetic 请求；每条仅有一次 catalog GET 和一次 generation POST，认证、payload 和 profile 状态通过 harness 断言。
- `已验证` 四协议、API probe、Windows TUI smoke 定向回归 58 项通过；无真实 Google 或其他 Provider 请求。
- `范围` 这闭合 R8b-3 中 API 池四协议 TTY 子项，不代表 R8b-1 所有职责授权矩阵或 R8b 整体完成。
- 证据：[开发验证记录](development.md#2026-11-27-windows-api-向导四协议-loopback-全链路复验)、[API 向导 smoke harness](../../../tests/run_windows_api_pool_tui_smoke.py)。

## 2026-11-27 Gemini Embedding 超限失败边界全量回归

- `已验证` Windows 当前工作树 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,492 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、0 失败。E2E 的内容过滤与段落错配异常属于预期负向 fixture，HTTP 测试只访问本机 mock。
- `已验证` 合成 pipeline regression 确认 Gemini Embedding 2 query token 预检失败会停止章节的 context 阶段，不调用 annotation/translation/refinement，也不生成译文、chapter transaction 或包含正文的错误报告。
- `未验证` 没有真实 Google 请求、项目章节 token 统计或实际质量/性能评测；本地 mock/SDK 测试不能证明 Google 账号、endpoint、费用或模型行为。
- 证据：[开发与验证记录](development.md#2026-11-27-gemini-embedding-查询超限的章节失败边界)、[pipeline contract](../../../tests/test_pipeline_contracts.py)。

## 2026-11-27 API 配置与路由矩阵续接

- `已验证` 本轮 Windows 当前树整仓单测 1,491 项运行、9 项能力跳过、0 失败；loopback mock E2E 7 项通过、0 失败。Embedding 相关扩大回归 155 项通过；没有真实 Provider 请求。详细时长和边界见[开发记录](development.md#2026-11-27-gemini-embedding-2-token-preflight)。
- `已核实` 四种生成协议与 Google Decision/Embedding 专用路线已在当前代码接线；实际 pipeline 与专用脚本的 payload categories、复杂度及 fallback 状态见[模型/API 阶段方案](model-provider-configuration-plan.md#2026-11-27-r8b-剩余职责矩阵与执行顺序)。
- `当前边界` R8b 全职责逐入口契约矩阵仍未验收；本轮没有新增运行时行为。除了 severe 校对升级和 strict-mode 反思，没有为其他职责确认复杂任务触发规则。
- `已实现` Gemini Embedding 2 同步和异步路径现在在 embedding 请求前调用 `countTokens`，递归检查 aggregate，并在单项超 8,192 或计数失败时拒绝发送；异步超限不会创建 durable send intent。38 项 Embedding SDK/批任务定向回归通过，具体证据见[开发记录](development.md#2026-11-27-gemini-embedding-2-token-preflight)。
- `未验证` token 预检只通过本机 SDK loopback 验证；真实 Google endpoint/model/account 是否支持该调用、实际调用开销及费用未知。额外计数请求可能增加延迟；未实施文本切块。
- `下一步` 为具体未覆盖的 route/授权拒绝组合补定向测试；R8b 全职责矩阵仍未验收。获准 Google synthetic endpoint/层级和预算到位后，再验证真实 token 计数；G3 质量验收仍需获批样本、独立标签/仲裁、用途授权及预设门槛。
- 证据：[本轮开发记录](development.md#2026-11-27-api-route-矩阵复核与整仓验证)。

## 2026-11-27 R8b fallback 按实际可达职责预检

- `已修复` 复杂校对主 route 仍做完整来源、授权、URL 和凭据 preflight；因其运行时禁止 fallback，不再要求不可达的 API-pool/JYQF/Gemini fallback 授权或 Key。JYQF 只对运行时可达的 JOJO fallback stage 生效。
- `已验证` pipeline contract 182 项通过；整仓单测 1487 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过、0 失败；`py_compile` 与 `git diff --check` 通过。证据见[开发记录](development.md#2026-11-27-r8b-按阶段可达性校验回退路由)。
- `当前边界` 不改 profile/schema、不扩大授权；这是 R8b 的 fallback 可达性子项，不代表全职责矩阵完成。没有真实 Provider 调用或作品数据验收。
- `下一步` 继续逐职责覆盖实际 payload、normal/complex 选择、来源/协议及 fallback 错误边界；R8c reasoning mapping 和 Gemini G3 获批 held-out 评测仍待推进。

## 2026-11-27 R8b 终审 route runtime 独立性

- `已修复` 显式终审执行前除初译外，现检查已配置的常规校对、返工及复杂校对 endpoint/model identity；任何冲突都会在授权与 Key 读取前失败。
- `已复核` 终审和返工 prompt 含本地 review-policy definitions，按既有 `book_knowledge` 类别授权；不含 glossary、summary、TM 等作品知识。翻译流程及架构说明已同步修正。
- `已验证` 定向 pipeline contract、AI 终审、API pool 共 `396` 项通过、`1` 项平台能力跳过；随后整仓单测 `1485` 项运行、9 项 Windows 能力跳过、0 失败，loopback mock E2E `7` 项通过、0 失败。E2E 负向 fixture traceback 属预期输出。完整范围见[开发记录](development.md#2026-11-27-r8b-终审-route-独立性与-review-policy-授权)。
- `当前边界` 只补齐该终审 route 子项，不表示 R8b 完成；其他职责的 complexity/provider-source/protocol matrix 与 R8c reasoning mapping 仍待实现。没有真实 Provider/作品内容验证。
- `下一步` 继续逐职责核对真实 payload、complexity trigger、route/protocol 和授权拒绝不回退边界；Gemini G3 仍等待独立批准的样本/授权/预算/held-out 门槛。

## 2026-11-27 R8b AI rework 授权类别对齐

- `已修复` AI rework prompt 包含作品级 review-policy definitions；运行时 preflight 和实际 agent 都按 `source_text`、`translation_text`、`book_knowledge` 三类授权。缺少 `book_knowledge` 时在读取 Key 前拒绝。
- `已验证` `tests.test_pipeline_contracts` 179 项通过；默认 rework agent 契约失败回归 1 项通过，覆盖完整类别、禁止 fallback、无效响应不落候选。整仓单测 1484 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 7 项通过、0 失败（224.564 秒）。编译和 `git diff --check` 通过。
- `当前边界` profile schema v14 对 `REWORK_MODEL` 已要求三类 grant，不需迁移；历史授权不自动扩大。本修正未改变 Gemini D1/Embedding 2 路由或生产策略。
- `下一步` 继续完成 R8b 其余职责的实际 payload × complexity × source/protocol preflight 矩阵；G3 仍等待获批样本、接收用途/类别授权、独立标签、预算及预设门槛。详见[开发记录](development.md#2026-11-27-r8b-ai-rework-授权类别对齐)和[断点交接](2026-11-22-unified-cli.md#2026-11-27-最新续接点r8b-ai-rework-授权类别对齐)。

## 2026-11-27 Gemini Decision 1 / Embedding 2 当前状态

- `已实现` 本地 D1 reviewed-TM 保守重排、受控 Choice/Score 评测与风险 shadow；Embedding 2 文本路径接入 RAG、TM 向量和章节对齐，candidate 可隔离比较。
- `已验证` 当前 Gemini/API/RAG/trial/evaluator/shadow 定向 222 项通过；Windows TTY 配置及两种 Google SDK 本机 loopback 探针通过，没有外发到 Google。
- `已验证` 本轮整仓单测 1483 项运行、9 项 Windows 能力跳过、0 失败（160.525 秒）；mock E2E 7 项通过（228.201 秒）。E2E 中的过滤/段落错配堆栈来自预期负向 fixture。
- `已验证` 2026-11-27 复跑 Gemini 12 模块仍为 222 项通过；同步与异步 Embedding SDK loopback 都断言不发 `autoTruncate`，因为本机 google-genai 3.6.1 的 Developer API 转换器不支持该字段。
- `已实现` Gemini Embedding 2 同步及异步请求在 embedding 前调用 `countTokens`；单项超过 8,192 或计数不可用时 fail closed。RAG 当前仍把整章作为单个 query，不自动切块。
- `已验证` 合成章节集成回归确认超限拒绝会记录 StageReport `failure_stage=context` 并停止章节，不进入 annotation/translation/refinement、不产生译文或事务，也不把章节正文写入报告。命令和结果见[开发记录](development.md#2026-11-27-gemini-embedding-查询超限的章节失败边界)。
- `部分实现` 尚无项目 token 计数样本、切块候选评测或经人工审核的 Embedding gold set。D1 evaluator 证明的是候选排序，不证明下游生成译文质量；配对盲评方案见[Decision 评测契约](../../decision-ranking-evaluation.md#d1-排序到译文输出的验收)。
- `未验证` 真实模型效果、召回、费用、配额、外网延迟和完整 pipeline 性能。尚无人工 gold set；D1 生产阈值未校准；旧 TM snapshot 未切换。
- `当前断点` G3 仍需要获批样本、独立标签/仲裁、Google 接收端与用途/类别授权、预算及预设 held-out 门槛；真实 token endpoint 兼容性、超限频率与长查询策略也未验证。细节见[开发记录](development.md#2026-11-27-gemini-embedding-查询超限的章节失败边界)与[模型/API 配置方案](model-provider-configuration-plan.md#2026-11-27-r8b-剩余职责矩阵与执行顺序)。

## 2026-11-27 Gemini fallback 使用 Interactions

- `已实现` 内置 Gemini fallback 现复用 Google Interactions adapter，stable `/v1/interactions`、`store=false`、结构化 JSON 与 safety refusal 走统一协议处理；Decision 1 和 Embedding 2 专用 API 保持不变。
- `已验证` fallback loopback contract 与两组显式 fallback E2E 通过；整仓单测 1483 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 7 项通过。
- `边界` 测试只使用 loopback，没有请求真实 Google。真实 endpoint/model 权限、质量、费用和延迟仍未知；production fallback model 沿用现有配置。
- 依据：[开发验证记录](development.md#2026-11-27-gemini-fallback-迁移到-interactions)；Google 将 Interactions API 说明为默认并推荐新项目采用，legacy generateContent 继续受支持。[官方公告](https://blog.google/innovation-and-ai/technology/developers-tools/interactions-api-general-availability/)

## 2026-11-27 Gemini fallback 按实际路由检查凭据

- `已修复` 仅有 Gemini `source_text` grant、但没有配置 Gemini fallback route 时，不再读取或要求 `GEMINI_API_KEY`。启用 fallback 后仍先按实际 stage 校验 grant 和模型来源。
- `已验证` 整仓单测 1481 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。新回归曾在旧行为上失败，修复后通过。
- `边界` 未请求真实 Provider；R8b 全职责 route/复杂度矩阵仍未完成，Gemini G3 的数据授权和 held-out 验收条件仍待落实。
- 详见[开发验证记录](development.md#2026-11-27-gemini-fallback-按实际路由读取凭据)和[断点交接](2026-11-22-unified-cli.md#2026-11-27-gemini-fallback-按实际路由检查凭据续接点)。

## 2026-11-27 Gemini fallback 授权顺序修复

- `已修复` 显式 Gemini fallback 在读取 `GEMINI_API_KEY` 前检查数据类别 grant 和模型来源；已授权但缺 Key 时保留明确配置错误。
- `已验证` 两项回归通过；整仓单测 1480 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。没有真实 Provider 请求。
- `当前边界` R8b 的跨职责 payload/复杂度/preflight 矩阵仍未完成；Gemini G3 仍需获批样本、接收用途授权、独立标签、预算与预设门槛。
- 详见[开发验证记录](development.md#2026-11-27-gemini-fallback-授权前置修复)和[断点交接](2026-11-22-unified-cli.md#2026-11-27-gemini-fallback-授权顺序修复续接点)。

## 2026-11-27 API 授权前置校验与 Gemini 配置复验

- `已实现` 主 pipeline、全书知识抽取、知识候选审核和元数据翻译执行路径在读取 API Key 前校验 endpoint、数据类别 grant 与 high-exposure 模型来源；不满足时 fail closed。
- `已验证` Windows keyboard TTY 的 Gemini Decision 1 与 Embedding 2 独立配置均保存并回读当前 profile v14。Embedding binding 保留 paid 声明、`source_text` grant、来源证据及 768 维；普通生成 route 未变，未请求 Google endpoint。
- `已验证` 整仓单测 1478 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 7 项通过（222.436 秒）；本轮 Python 编译检查与 `git diff --check` 通过。
- `当前边界` Gemini Decision 1 继续用于 reviewed-TM 的保守 Noul 重排；译文风险 shadow 仅提供旁路信号，Choice/Score 限受控评测。Gemini Embedding 2 已接入 RAG/TM/章节对齐。没有真实 Google 请求、项目质量/召回、费用、延迟或端到端性能证据。
- `后续` R8b 仍需完成其他职责的输入类别、normal/complex 触发器和 route preflight 矩阵。G3 需获批 development/held-out 样本、Google 接收端及用途/类别授权、独立标签、预算和预设门槛；条件未齐前不发送项目文本、不调整 D1 阈值或切换 TM snapshot。
- 详见[开发验证记录](development.md#2026-11-27-api-授权前置校验与-gemini-windows-配置复验)、[配置方案](model-provider-configuration-plan.md#2026-11-27-r8b-风险判级与显式复杂度选择基础)及[断点交接](2026-11-22-unified-cli.md#2026-11-27-api-授权前置校验与-gemini-配置复验续接点)。

## 2026-11-27 R8b 风险判级与复杂度策略基础

- `已实现` provider payload 判级统一到 `utils.py`：全部现有内容类别均为 high；空类别为 unknown；当前 low-exposure whitelist 为空；high/unknown 内容只允许显式登记为 `overseas` 的模型来源。Provider grant 与类别检查仍独立执行。
- `已修复` 已按真实静态 payload 修正标注/初译 API 类别声明：二者均携带 TM 原译上下文，运行时与 preflight 现声明 `source_text`、`translation_text`、`book_knowledge`。profile schema 当前为 v14；历史 v1–v13 grants 保持原样，缺少 `translation_text` 时在读取 Key 前拒绝，不静默扩权。
- `已实现` pipeline 校对 trace 记录 normal/complex 选择、high 暴露度和严重度升级原因；complex route 必须显式配置，不隐式回落到 normal。
- `部分实现` R8b 目前覆盖共享暴露判级和 proofreading complex route；其余职责的复杂候选、统一 preflight 矩阵、low 白名单及 R8c 推理 intent 映射仍未完成。
- `已验证` 标注/初译授权与 API pool 定向测试分别为 173、135 项通过；Windows TTY smoke 单测 7 项通过；`--new-profile-complex` 与统一 `/api` 新建保存 TTY 均保存并回读正确授权和隔离凭据，统一路径 endpoint 请求为 0。整仓单测 1476 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过（235.662 秒）。`py_compile` 和 `git diff --check` 通过；本次没有 Provider 外网请求。
- `未验证` Gemini G3 真实质量/召回、费用、延迟与端到端性能；继续等待获批样本、独立标签、Google 接收用途授权、预算及预设门槛。
- 详见[开发记录](development.md#2026-11-27-r8b-标注初译数据授权修正与统一-api-tty-复验)、[配置方案](model-provider-configuration-plan.md#2026-11-27-r8b-风险判级与显式复杂度选择基础)及[续接点](2026-11-22-unified-cli.md#2026-11-27-r8b-标注初译授权修正续接点)。

## 2026-11-27 R8a 首次 API 配置的可选复杂校对职责

- `已实现` 新建 API 向导可显式配置 `COMPLEX_PROOFREAD_MODEL`；候选必须与 `PROOFREAD_MODEL` 和可选 `FINAL_REVIEW_MODEL` 使用不同 endpoint/model。选定候选时向导要求填写该模型的来源分类、生产方、依据与日期；只有显式 `overseas` 才保存绑定，`domestic`/`unknown` 会被排除。拒绝复杂模型授权时，grant 确认仍先于 Key 读取。profile 自动保存为 v13，旧 profile 读取不自动分配该职责。
- `已实现` 运行时仅在常规校对报告 `severe` 时把已修订候选送至复杂校对一次；该 route 不允许自动 fallback，复杂响应契约失败时停止该话质量门禁。未配置复杂职责时沿用原常规校对流程。
- `已验证` `tests.test_api_pool` 133 项通过；API pool/runtime/pipeline contract/Windows TTY 合计 318 项通过，协议/Gemini Decision/Embedding/RAG/评测子集另有 284 项通过。Windows keyboard TTY 新建 profile 完成复杂职责选择、overseas 来源声明、grant 确认、v13 保存/回读及 Key 不入 profile 检查。smoke 未联网或调用 Provider。
- `未完成` R8 全职责的 low/high/unknown × normal/complex 风险决策矩阵、低暴露白名单及四档推理强度映射仍未实现；当前 low-exposure whitelist 为空。此增量仅闭合严重校对的复杂 route 初始配置，不代表全局风险/复杂度路由已完成。
- `未验证` 没有真实模型质量、延迟、费用或端点兼容性结论；Gemini D1/Embedding 的 G3 仍需获批开发/留出样本、独立标签、接收端/用途授权、预算和预设门槛。
- 详见[API 配置计划](model-provider-configuration-plan.md#2026-11-27-r8a-首次-api-向导复杂校对配置)与[Windows TTY smoke](development.md#2026-11-27-windows-api-向导复杂校对职责)。

## 2026-11-27 Gemini Decision / Embedding 当前树集成复验

- `已验证` Gemini/API/RAG/trial/evaluator 13 个定向模块 381 项通过；Windows keyboard TTY 通过统一 CLI 完成 synthetic D1 risk-shadow 请求到本机 loopback；整仓单测 1463 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 7 项通过。
- `已确认` 当前本地实现包括 reviewed-TM Noul 保守重排、独立译文风险 shadow、受控 Choice/Score 评测、Embedding 2 RAG/TM/章节对齐及离线比较工具。未调整生产阈值或切换 TM snapshot。
- `未验证` 没有真实 Google 请求、项目质量/召回/成本/延迟对照或端到端性能证据。G3 仍需获批 development/held-out 样本、独立标签、接收端/用途授权、预算及预设门槛；未满足前不发送项目文本。
- 详见[当前树集成复验](development.md#2026-11-27-gemini-decision--embedding-当前树集成复验)。

## 2026-11-27 Gemini Embedding 2 并发 query 去重

- `已实现` 每个 `RAGEngine` 对相同 embedding 配置和 query 的并发缓存未命中执行 single-flight；每个调用仍先重新检查 grant、tier、Key 与 route。兼容向量才进入原有 64 项内存 LRU；错误只共享给当前等待者、不缓存，后续可重试。
- `已验证` RAG 定向回归 50 项通过；整仓单测 1452 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过（222.235 秒，退出码 0）。新增并发单请求、失败共享和后续重试覆盖。
- `边界` 当前 `TranslationPipeline.run_all` 按章节顺序运行；没有端到端加速证据。此项仅减少同一进程、同一 RAGEngine、同 route/query 同时 miss 的重复请求，不覆盖多进程，也不改变 D1 排序、生产 TM snapshot 或 Embedding identity。
- `未验证` 未请求真实 Google；费用、模型质量、服务延迟及整体 pipeline 性能均无本项目实测数据。详见[开发记录](development.md#2026-11-27-gemini-embedding-2-同-query-并发-single-flight)。

## 2026-11-27 Gemini Decision 译文风险 shadow

- `已实现` Windows 工作树新增统一 CLI/TUI 的“Gemini D1 译文风险旁路”动作，对当前 run 候选发送单次固定三问题 Noul 请求；双重确认、输入摘要预览、24,000 序列化字符硬上限、每话锁和 hash-bound `sent_unknown` 恢复均沿用本地工作流边界。
- `已验证` D1 相关定向测试 159 项运行、1 项平台能力跳过、0 失败；整仓单测 1450 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过、退出码 0。最新 TTY 运行细节见[Windows keyboard TTY 闭环记录](development.md#2026-11-27-gemini-decision-shadow-windows-keyboard-tty-闭环)。
- `已验证` `tests\run_windows_translation_decision_shadow_tui_smoke.py` 实际驱动 Windows keyboard TTY 菜单及双重确认；只向本机 loopback 发出一条真实 SDK 序列化的 Decisions 请求，确认完成 ledger、输入哈希绑定、凭据隔离、review/run/policy 不变、无发布产物且外部 Provider 请求为 0。
- `已修复` shadow completion 回调必须携带与准备记录相同的 `google_data_tier`；不一致时拒绝完成并保留 `sent_unknown`，tier mismatch 回归覆盖此失败关闭路径。
- `未验证` 未执行真实 Google 请求，也未将原文/译文发往任何 Provider；没有 D1 风险准确率、误报漏报、质量提升或延迟/成本证据。旁路不进入 AI 终审 verdict、返工或发布；G3 仍需获批样本、接收端/用途授权、独立标签、预算和预设门槛。
- `当前路线` G4a 本地实现和 Windows TTY/loopback 闭环已完成；真实 Google 请求、质量/成本收益和 G3 held-out 评估未完成。G4 决策阈值或自动升级复核仍为计划，不能凭固定 probability/未校准 confidence 改变现有审核流程。

## 2026-11-27 Gemini Decision Windows TTY 闭环

- `已验证` Windows keyboard TTY 从统一 API 向导保存 Decision 1 synthetic binding 后，能完成双重确认并经真实 Google SDK 向 `127.0.0.1` loopback 发送单次 `/v1beta/decisions`；响应捕获 trial 结果，外部 Provider 请求为 0。profile 版本断言引用 `CURRENT_PROFILE_VERSION`，当前为 v13。
- `未验证` loopback 只验证本地交互、SDK 请求形状和 trial 持久化，不验证 Google 服务、费用或模型质量。生产 Decision 排序边界不变；G3 的获批样本、接收用途授权、预算、独立标签和预设门槛仍未满足。
- 命令与覆盖边界见[开发记录](development.md#2026-11-27-gemini-decision-windows-tty-配置与-trial-发送闭环)。

## 2026-11-27 Gemini Embedding 2 RAG query cache

- `已实现` 每个 `RAGEngine` 为查询向量保留最多 64 项内存 LRU；缓存键使用逐实例随机 HMAC 的精确 query 指纹和已验证 embedding route 配置摘要，不保存 query 明文、Key 或磁盘状态。命中前仍重新验证当前数据授权、Key、Google 数据层级；仅复用与当前 embedding identity 兼容的向量。
- `已验证` RAG 单测 48 项通过；Decision/Embedding/RAG 聚焦回归 98 项通过；整仓单测 1436 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过（230.151 秒）；Python 编译通过。覆盖重复 query 命中、授权/Key/tier 门禁、输出维度/路由变化隔离和 LRU 淘汰。
- `边界` 该 LRU 快照形成时还未合并并发首次 miss；同日较新的 single-flight 增量已补齐此项。缓存不缓存 Decision、不改变余弦或 Decision 排序，也不证明真实 Google 延迟、费用、召回或译文质量改善。Embedding paired-ranking collector 不经过此缓存。

## 2026-11-26 R7c Metadata translation 独立职责

- `已实现` profile v12 新增 `METADATA_TRANSLATION_MODEL`，最小类别授权为 `source_text`；配置向导、runtime、diagnostics、metadata 生成脚本及统一 CLI 预检已使用该持久职责。
- `已实现` metadata 执行 route 必须引用 `pool:<slot>`，且 provider/model/endpoint/protocol 必须与 profile 中该角色的精确 capability 一致。旧 v1–v11 profile 仍可读取，但不会默默添加或重分配该角色；用户明确配置后才写 v12。
- `已验证` API pool/runtime/diagnostics、CLI 和 metadata 相关定向回归 329 项通过、1 项平台能力跳过；Windows API TUI 与 Gemini Decision/Embedding/RAG 相关回归 85 项通过；整仓单测 1432 项运行、9 项 Windows 能力跳过、0 失败。`.venv\Scripts\python.exe tests\run_tests.py` 的 7 项 loopback mock E2E 通过，237.221 秒，退出码 0。
- `已验证` Windows `tests\run_windows_api_pool_tui_smoke.py --new-profile` 经真实键盘 TUI 建立并回读 v12 临时 profile；metadata `--m1-loopback` TTY smoke 完成 8 字段只读预算预检和一次 `127.0.0.1` 请求，候选为 `review_pending` 且来源计划字节未变。
- `未验证` 没有调用真实模型服务、读取真实用户 profile/凭据或项目元数据。模型来源/能力与 metadata 翻译质量仍以实际配置和外部验收为准。
- `当前路线` R7c 本地验证闭环已完成；下一阶段推进 R8 风险/复杂度路由。Gemini G3 真实质量评估仍未完成，需要获准数据、用途/接收方授权、独立标签、预算和预设门槛。

## 2026-11-26 Gemini Decision / Embedding saved-binding TTY probe

- `已实现` Windows API smoke runner 增加已保存 Decision 1 与 Embedding 2 binding 的 SDK loopback TTY 场景；Embedding 路径按本机 `google-genai 3.6.1` 的 Developer API 实际 `batchEmbedContents` 调用契约校验单个输入和保存的 768 维配置。
- `已验证` 成功与 HTTP 429 两类场景均由 PowerShell 交互键盘路径实跑：只发一个 `127.0.0.1` SDK 请求，成功响应形状通过，429 显示 `rate_limited`，profile 字节保持不变。定向 API pool/probe/Windows smoke 162 项通过；整仓单测 1428 项运行、9 项 Windows 能力跳过、0 失败；编译和 diff 检查通过。
- `已修复` Gemini SDK HTTP 错误状态兼容 Decision `status_code`、Embedding `APIError.code` 及 response status，限流不会误报成通用 Provider 错误。
- `未验证` 没有真实 Google 请求、用户 profile/凭据、作品/TM 数据；本地 TTY/SDK loopback 不能证明线上服务、费用或模型质量。Decision/Embedding G3 仍待获准评测数据、标签、接收用途授权、预算与门槛。
- 详见[开发记录](development.md#2026-11-26-gemini-decision--embedding-saved-binding-tty-probe)。

## 2026-11-26 Gemini Decision / Embedding 配置探测

- `已实现` API 池已保存 Decision 1 与 Gemini Embedding 2 binding 可从 Windows 键盘管理菜单运行一次性 synthetic probe；发送前需 `yes` 确认，取消不会读取 Key，探测不改 profile、不记录响应正文、无自动重试/回退。
- `已验证` API pool/probe/Windows TTY 定向回归 160 项通过；SDK loopback 验证 Decisions `v1beta` 200 响应可解析，429 只发一个请求。
- `未验证` 未请求 Google 或读取用户配置/凭据/作品数据。单次 probe 不代表持续可用、质量、费用或 G3 验收；G3 仍待获准样本、授权、预算及预设门槛。
- 详细命令和边界见[开发记录](development.md#2026-11-26-gemini-decision--embedding-配置连通性探测)。

## 2026-11-26 Gemini Embedding 2 截断回执保护

- `部分实现` 同步与异步 Embedding 2 路径在响应明确提供 `truncated=true` 或逐项 `statistics.truncated=true` 时拒绝结果；但 Gemini Developer API 不支持这些响应字段。官方说明每项最多 8,192 tokens，超限输入会静默截断；当前没有精确预检，因此长章节 query 是否完整尚未得到保证。
- `已实现` Gemini Decision 1 在每个 query 的一次共享输入请求内评估最多 8 个 reviewed-TM 候选的相关性与译文忠实度；Choice/Score 仅用于受控 trial。跨 query 合批尚未验证，也不是当前性能计划。
- `已验证` Embedding/provider batch/API runtime 定向 43 项、整仓单测 1413 项（9 项 Windows 能力跳过）和 loopback mock E2E 7 项通过。
- `未验证` 未调用真实 Google。保护不能代替逐项 token 预检；Developer API 是否支持/返回逐项 token 数或截断状态、超限请求行为均未知。

## 2026-11-26 API 池 v11 Gemini Embedding binding

- `已修复` 独立 Embedding binding 加载器现接受 profile v11。之前 v11 虽能保存并由通用 profile loader 读取 Gemini Embedding 2，但专用运行时加载会返回空配置，导致 RAG 子进程拿不到已保存的 embedding route。
- `已验证` API runtime 9 项、API pool 119 项、Embedding/RAG 66 项定向测试通过；回归测试以一个 v11 profile 同时加载 Decision 1 和 Embedding 2 binding，确认模型配置与独立 Key 进入 Provider 子进程环境，且 Key 不写入 profile。详细结果见[开发记录](development.md#2026-11-26-api-池-v11-gemini-embedding-binding-加载修复)。
- `已验证` 修复后整仓单测为 1411 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 为 7 项通过、退出码 0。E2E 日志中的 content-filter 与段落数量失败来自预期负向 fixture。
- `未验证` 未调用真实 Google endpoint 或读取用户 profile/凭据及作品数据；Google 质量、召回、延迟与费用仍待 G3。

## 2026-11-26 API 池 v11 知识审核职责

- `已实现` API 池 profile v11 新增 `KNOWLEDGE_REVIEW_MODEL`，知识候选审核可使用独立模型；最小授权为 `book_knowledge` 与 `source_text`。旧 profile 缺少该绑定时仍兼容回退到 `PROOFREAD_MODEL`。
- `已实现` v1–v11 profile 可读取且不会因读取自动迁移；用户在 `/api` 明确重分配职责后才写入 v11。配置和读取仍不验证真实端点能力或审核质量。
- `已验证` API pool/diagnostics/runtime、Windows API smoke、CLI 与知识审核定向回归 297 项运行、1 项能力跳过、0 失败；整仓单测 1410 项运行、9 项 Windows 能力跳过、0 失败。随后 Windows PTY v11 新建 profile smoke、359 项 Gemini/API/RAG 定向回归和 7 项 loopback mock E2E 通过，详见[开发记录](development.md#2026-11-26-api-池-v11-知识审核职责与整仓复验)。
- `未验证` 本轮未访问 Google、真实 profile/凭据或项目文本。知识审核语义质量与 Gemini D1/Embedding 质量、费用、延迟和召回收益均无新增证据。
- `未验证` Gemini Developer API 的 Embedding 2 对单项超 8,192 tokens 输入如何处理尚未实测；当前 SDK 不允许在该 API 路径显式设置 Vertex 专用 `auto_truncate`。Interactions、Decisions、Embeddings 三类端点边界和后续 synthetic 验证条件见[模型与 API 配置方案](model-provider-configuration-plan.md#2026-11-26-gemini-developer-api-与模型专用端点边界)及[最新复验](development.md#2026-11-26-gemini-decision--embedding-当前树全量复验)。

## 2026-11-26 Gemini Decision / Embedding 评测现状

- `已实现` Decision 与 Embedding 已有受控采集、匿名数据契约和离线 evaluator；Decision 比较候选内 Noul/Choice/Score 与 cosine，Embedding 比较 reviewed baseline/candidate 的 paired Top-8 排名。两个 evaluator 可选读取仓库外匿名章节分组 sidecar，计算可复现的 cluster-bootstrap 95% 区间。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_evaluation_statistics tests.test_tm_decision_evaluation tests.test_tm_embedding_evaluation tests.test_translator_cli -q`：175 项运行、1 项平台能力跳过、0 失败。覆盖 sidecar 完整性、跨 split 组拒绝、区间重现、计算量上限、报告脱敏、CLI/TUI argv 与旧报告兼容。
- `已验证` loopback mock E2E 7 项通过；整仓最新单测 1410 项运行、9 项 Windows 能力跳过、0 失败。此前 5 项失败来自仍按旧职责顺序/v10 编写的测试夹具，已在 v11 续接中修正并通过完整复验；相关记录见[开发与验证](development.md#2026-11-26-api-池-v11-知识审核职责与整仓复验)。
- `未验证` 在仓库及其上级 TranslatorAI 工作区按匿名 trial/gold/ranking 常见文件名未找到预生成评测 JSON；没有项目人工 gold set、held-out 结果、真实 Google 请求、账单、并发吞吐或端到端翻译质量数据，因此没有项目区间或效果数值。Embedding Top-8 pooled 结果不代表完整语料 recall，也不评估章节配对准确率。
- `下一步` 用户提及的预生成匿名 trial/evaluation 文件尚未定位；需要提供其目录，或先按章节隔离准备获准的匿名样本、双人独立标签及仲裁、接收用途/费用条件和预先量化门槛。数据具备前不调整 D1 阈值、不启用 Choice/Score 生产排序、不切换 Embedding snapshot。

## 2026-11-26 API 池 v10 返工职责增量

- `已实现` 新建 API 向导和已保存职责重分配包含独立 `REWORK_MODEL`；定向返工优先用该 route，缺少时继续走 `PROOFREAD_MODEL`。v10 grants、Windows runtime env、provider preflight、诊断及终审 route 隔离已接通。
- `已实现` 现有 v1–v9 profile 不会在加载时自动迁移。新建 profile 使用 v10；已保存 profile 经 `/api` 明确重新分配后才迁移，v9 Google Decision/Embedding binding 保留。
- `已验证` API pool/diagnostics/runtime/pipeline/Windows selector 定向回归 320 项通过；返工/审阅/编排回归 100 项通过、1 项平台能力跳过。Windows PTY 新建 profile smoke 保存并回读 v10，配置七项职责并确认 grants，Provider 请求为 0。
- `已验证` 整仓单测 1391 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。验证详情见[开发与验证](development.md#2026-11-26-api-池-v10-独立返工职责)。
- `未验证` 未访问真实 Provider/Google、真实用户 profile/凭据或项目内容；尚无模型质量、费用或延迟试点证据。旧版程序不识别 v10，当前无自动 v10→v9 降级。
- 后续顺序：R7 的返工、知识审核和 Metadata translation 独立职责已接入当前工作树；继续完成整仓与 Windows 新建 v12 profile/metadata TTY 验证，再推进 R8 复杂度/风险模型。Gemini D1 的 G3 获批数据、接收用途授权、预算和预设门槛未变化。

## 2026-11-26 Gemini Decision / Embedding 当前树复验

- `已验证` 当前 Gemini/API/RAG/trial/evaluator/TUI runner 16 个定向模块重跑 516 项通过；Windows PTY D1 v8 与 Gemini Embedding 2 v9/768 维配置 smoke 通过。两者保留普通生成 route，使用合成 profile/credentials，Provider 请求数为 0。详细记录见[开发记录](development.md#2026-11-26-gemini-decision--embedding-当前树复验)。
- `已修复` smoke runner 的旧 profile fixture 不再把新增 `REWORK_MODEL` 塞入 v6 profile；旧版本迁移验证和新建 v10 配置验证现在分别使用各自的职责集合。
- `未验证` 本次未重跑整仓或 mock E2E，也未连接 Google 或访问真实 profile/凭据/项目数据；质量、费用、延迟及 Embedding 召回收益仍待 G3。

## 2026-11-26 Gemini RAG 调用并发性修复

- `已修复` RAG 的异步 TM 检索此前直接在事件循环线程调用同步 Embedding/Decisions SDK；检索及 provider 调用现在线程池执行。取消会等待已启动调用收尾后再传播，不留下脱离调用方的模型请求或观测写入。
- `已验证` RAG 与 pipeline 契约回归共 206 项通过；包括 Embedding/Decision 阻塞不占用事件循环和 Decision 取消收束。未调用 Google endpoint。详见[开发记录](development.md#2026-11-26-gemini-rag-模型调用异步隔离)。
- `已验证` 后续整仓单测为 1386 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 为 7 项通过。本地 synthetic/loopback 不代表 Google 服务验收。
- `已验证` 当前 venv 为 Python 3.14.7、`google-genai` 3.6.1、`prompt-toolkit` 3.0.53，`pip check` 无依赖冲突。
- `未验证` 未测真实模型延迟、用户可见吞吐或翻译质量；G3 的质量/费用验收仍待获准数据、标签、用途授权、预算和门槛。

## 2026-11-26 Gemini Decision / Embedding Windows TTY 复验

- `已验证` 当前 Gemini/Decision/Embedding/RAG/pipeline/API pool/protocol/trial/evaluator 定向回归 506 项通过；整仓非 E2E 1383 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。Decision profile v8 与 Embedding 2 profile v9/768 维 Windows 键盘 TTY 保存/回读均通过，普通生成 route 未变，外部 endpoint 请求为 0。详细范围见[开发记录](development.md#2026-11-26-gemini-decision--embedding-windows-tty-复验)。
- `未验证` 本轮未运行整仓单测或 mock E2E；未访问真实 Google endpoint/profile/凭据/项目文本。质量、账户可用性、费用、延迟与 Embedding 召回收益仍未知；G3 授权样本、人工标签、接收用途、预算和预设门槛未满足。

## 2026-11-26 Google Decisions 当前能力复核

- `已核对` 官方 Decisions API 支持最多 1,000 个共享输入 `noul`/`choice`/`score` 问题；共享输入按请求计量一次，每题 instructions/criteria 仍增加输入 tokens。no-cost tier 可用，paid tier 公开输入价 `$0.10`/百万 tokens，output tokens 不计费，两个 tier 的数据条款不同。供应商宣称的 150–250 ms 不是本项目实测。
- `已实现` 项目正式 reviewed-TM 路径每次一个请求承载最多 16 个 Noul 判断；受控 trial 同请求最多 25 个问题。已利用共享输入减少请求次数，但生产仍为 Noul 保守重排，Choice/Score 未启用，8 候选上限不变。
- `未验证` 没有获准 gold set、真实 endpoint、账单或延迟数据，不能据供应商能力或本地模拟声称提升质量、性能或成本；公开单价也不是账户实际费用。详见[Decision 计价与能力复核](model-provider-configuration-plan.md#2026-11-26-google-decisions-能力与计价复核)。

## 2026-11-26 Gemini Decision / Embedding 2 当前验证

- `已验证` Gemini async Batch helper 与 TM candidate recovery 定向测试 21 项通过；整仓 `scripts\run_unit_tests.py` 当前发现 1367 项并以退出码 0 完成；loopback mock E2E 7 项退出码 0。详情见[开发记录](development.md#2026-11-26-gemini-embedding-2-异步-batch-实施)。
- `已实现` Gemini Decision 1 仍只对 reviewed-TM cosine top-k 执行至多 8 条候选的 Noul relevance/fidelity 重排，Choice/Score 仅受控评测。Embedding 2 继续服务 RAG/TM/章节对齐，并新增只用于 paid 离线 TM candidate 的可续接 async Batch；同步和在线行为未改变。
- `未验证` 未访问 Google endpoint 或真实 profile/项目数据；Noul 门槛无项目 gold set 校准，Embedding candidate 未在项目样本上比较，真实模型可用性、质量、费用和延迟未知。G3 所需的获准数据、人工标签、接收方/用途授权、预算与预设门槛尚未满足。
- `部分实现` async Batch 使用 `--google-async-batch-state` 和仓库外 state，要求 source 来源/授权、paid tier 与 TTY `SEND`；支持未知提交对账和候选写入恢复。SDK 方法标注 experimental；未请求真实服务、没有项目级质量或成本证据，也未切换 snapshot。具体边界见[模型与 API 配置方案](model-provider-configuration-plan.md#2026-11-26-gemini-embedding-2-异步-batch-路线)。

## 2026-11-26 Gemini/API 当前树集成复核

- `已验证` 当前工作树专项 469 项通过、1 项 Windows 能力跳过；整仓 Windows 单测 1352 项运行、9 项跳过、0 失败；loopback mock E2E 7 项通过。Python 编译通过。详见[开发记录](development.md#2026-11-26-gemini-api-集成复核)。
- `已复核` 本地已接通四种生成协议、独立 Gemini Decisions API 与 Gemini Embedding 2 的 RAG/TM/章节对齐路径；D1 的 Choice/Score 仍仅用于受控评测，Embedding snapshot 未切换。该复核没有改变运行时策略。
- `已实现` Windows API 新增/编辑 Google Interactions 配置会展示实际生成与模型目录 endpoint；默认稳定 `v1` 与 `v1beta` 目录组合会警告模型版本差异及无自动 beta 降级，明确设置 `/v1beta` 时则展示 beta 两条路径。135 项 API pool/protocol/Windows TUI 回归通过，协议编辑键盘 TTY smoke 实测提示与保存边界。
- `已实现` Windows D1 binding 向导会提示配置后正式 RAG 将自动启用未按项目人工 gold set 校准的 `0.8/0.15` Noul 重排；不配置或停用 D1 可保持 cosine-only。115 项 API pool 测试和 D1 binding keyboard TTY smoke 通过；配置 schema 和生产策略未变。
- `未验证` 未调用真实 Google 服务、读取用户 profile/凭据或项目文本；没有 D1 质量、Embedding 召回、费用、延迟或模型服务可用性证据。G3 的获批样本、授权和预设门槛仍待满足。

## 2026-11-26 Gemini Decision trial Windows TTY 发送与恢复

- `已修复` trial 保存的 grants 在 runtime adapter 前统一解析为 set-like policy，修复真实 TTY send 首次暴露的 list/set 类型错误；新增回归覆盖该传递契约。
- `已验证` Windows 键盘 TTY 经统一菜单先运行 `/api` 保存 Gemini Decision 1 profile v8 binding，再运行 `/tm-decision-trial` 完成合成发送；同时通过 development 冻结和服务响应后模拟进程崩溃、再把 `sent_unknown` 记录为 `request_error` 的恢复流程。恢复不重发，冻结只创建一个标记；发送仅到本机 `127.0.0.1` stub。synthetic Credential Manager 项已清理，真实凭据和 Google endpoint 未使用。
- `已验证` 修复后的整仓回归为 1352 项运行、9 项 Windows 能力跳过、0 失败；mock E2E 7 项通过；trial 定向测试 20 项通过。详见[开发记录](development.md#2026-11-26-windows-gemini-decision-trial-tty-发送冻结与恢复)。
- `未验证` 未测真实 Gemini Decision 服务、项目质量、召回收益、费用或延迟；G3 的获批样本/标签、接收项目与用途授权、预算和数值验收门槛仍待提供。

## 2026-11-26 API 四协议当前工作树复核

- `已验证` Chat Completions、Responses、Anthropic Messages、Google Interactions 的协议/探测/pipeline 定向测试共 203 项通过；Anthropic Messages payload 丢弃流水线通用 `temperature`/`top_p`，与当前请求版本契约测试一致。详见[开发记录](development.md#2026-11-26-api-四协议当前工作树复核)。
- `已验证` 当前代码最近完整 Windows 回归为 1351 项运行、9 项能力跳过、0 失败，loopback mock E2E 7 项通过；计数绑定于[开发验证记录](development.md#2026-11-26-gemini-decision-noul-概率范围-契约)，本轮未重跑全量。
- `未验证` 真实 provider/代理 endpoint 的协议兼容、模型权限、实际翻译质量及部署状态；本地协议契约和 loopback 测试不替代真实服务验收。

## 2026-11-26 Gemini Decision HTTP 拦截错误观测

- `已实现` D1 观测按当前 Decisions SDK 的 `BadRequestError.status_code/body` 区分结构化 HTTP 400 拦截与一般错误，并兼容 `code/details` 形态；不持久化 provider 错误详情，拦截仍终止重排并保留 cosine fallback。
- `已验证` Decisions/观测/恢复/评测定向回归 68 项通过；Windows 整仓单测 1348 项运行、9 项能力跳过、0 失败；loopback mock E2E 7 项通过。细节见[开发记录](development.md#2026-11-26-gemini-decision-http-拦截错误观测)。
- `未验证` 未收到真实 Google 拦截响应，也未验证模型质量、账单、时延或真实 endpoint 兼容性；G3 仍依赖获准标注集和预算。

## 2026-11-26 Gemini Decision / Embedding 2 定向复验

- `已验证` Decision、Embedding、RAG、API pool/probe 与离线 trial/evaluator 定向测试共 314 项通过；四种 Windows API TTY synthetic 场景均通过。本轮另复验 v9/768 维 binding TTY 与 116 项 API pool/smoke 回归；当前整仓 1344 项运行、9 项 Windows 能力跳过、0 失败，loopback mock E2E 7 项通过。详细记录见[开发验证](development.md#2026-11-26-gemini-当前工作树整仓与-loopback-e2e-复验)及[定向/TTY 验证](development.md#2026-11-26-gemini-decision-与-embedding-2-定向及-windows-tty-复验)。
- `未验证` 未请求 Google endpoint 或触碰真实 profile/凭据/项目数据；模型质量、账单与服务延迟仍无项目级证据。
- `计划` 生产仍保持 reviewed-TM Noul 路径和现有 Embedding identity。Choice/Score 生产用途及向量 candidate 切换须等待获批 development/held-out 标签、接收方/用途授权、预算和预设门槛。

## 2026-11-26 Windows Google Interactions TTY

- `已验证` `.venv\Scripts\python.exe tests\run_windows_api_pool_tui_smoke.py --loopback-probe-google` 从统一 `/api` 管理菜单完成一次模型目录查询、方向键选模/确认保存及一次固定合成生成；请求分别为 `/v1beta/models` GET 与 `/v1/interactions` POST，Harness 检查 payload 和无重试。
- `已验证` `--loopback-generation-429-google` 在 TTY 下只发一次 Interactions POST，429 被识别为 `rate_limited`，profile 字节与 endpoint/model/grant/Key 引用不变，无自动重试。
- `已验证` 仅使用隔离 synthetic profile/key 与 `127.0.0.1` loopback；未连接 Google、未读取真实 profile/凭据或项目内容。
- `未验证` 真实 Provider 协议兼容、模型身份、账户权限、内容政策与质量仍未验收；此项不改变 G3 数据/预算门禁。

## 2026-11-26 Gemini Decision trial 统一 CLI/TUI

- `已实现` 新增 `/tm-decision-trial` 统一入口，覆盖仓库外 trial 的 dry-run、显式发送、development 冻结和 `sent_unknown` 消歧；确认未收到与记录为错误使用独立操作，并保留子脚本的精确二次确认。
- `已验证` `tests.test_translator_cli` 与 `tests.test_tm_decision_trial` 共 138 项运行、1 项 Windows 能力跳过、0 失败；Windows 键盘 TTY 从统一菜单实际完成 synthetic development dry-run，trial 字节不变、结果目录为空、临时 API profile 未创建、Provider 请求为 0。当前 Windows 工作树整仓回归为 1344 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。`py_compile` 与 `git diff --check` 通过。
- `未验证` 未执行 send/freeze/recovery 的真实 TTY 操作、未请求 Google endpoint 或读取用户 profile/凭据/项目样本。G3 质量与费用验收仍需获准样本、人工标签、接收端、授权、预算和预设门槛。

## 2026-11-26 Windows API TUI smoke 参数保护

- `已修复` API TUI smoke runner 的 `--help`、未知参数和互斥场景会在进入配置向导前处理；协议编辑参数默认 `openai-responses`，并校验支持列表。
- `已验证` 新增参数入口测试，与 API pool/protocol 定向回归共 133 项通过；随后当前工作树整仓 1338 项运行、9 项 Windows 能力跳过、0 失败，loopback mock E2E 7 项通过；`py_compile`、`pip check`、`git diff --check` 通过。
- `未验证` 未请求 Google endpoint，也未触碰真实 profile/凭据或项目数据。该记录不改变 Gemini Decision/Embedding 的实际服务验收状态；G3 仍受获准样本、数据授权、接收项目与预算等条件阻塞。

## 2026-11-26 Gemini 当前完整回归

- `已验证` 整仓单测 1338 项运行、9 项 Windows 能力跳过、0 失败；仓库 runner loopback mock E2E 7 项通过。覆盖当前 Google Decisions/Embedding SDK 契约、协议 adapter 与本地工作流接线。
- `未验证` 未请求真实 Google endpoint、未读取用户配置/密钥/TM/书籍数据；没有人工 held-out 质量、账单或真实服务时延证据。Gemini G3 扩展门槛未通过验收，生产仍保持 reviewed-TM Noul 和当前 Embedding identity。

## 2026-11-26 Gemini Decision 与 Embedding 2 拓展路线

- `已实现` 当前 D1 生产接点为 reviewed-TM rerank，Embedding 2 接于 RAG 查询、TM 向量写入及章节对齐；两者有独立 profile binding、数据类别门禁和 Windows TTY 配置路径。本轮没有改运行时代码或生产策略。
- `已验证` 本轮 Windows TTY 重新保存/回读 D1 binding 与 Embedding 2 profile v9/768 维配置；普通生成 route 不变，两次都没有 endpoint 请求。Decision、Embedding、trial/evaluator、API、RAG 与 pipeline 定向 unittest 模块通过；未重跑整仓单测/E2E。具体边界见[开发记录](development.md#2026-11-26-gemini-decision-能力扩展路线与-windows-配置复验)。
- `计划` 先用获准的 development/held_out 人工样本验证 Choice 弃权、Score 校准和 Embedding candidate；质量门槛通过后才考虑“无可用 TM 时不注入示例”或译文风险升级。知识 triage 需额外 `book_knowledge` grant，多模态路径需来源资产契约。阶段依赖、验收和回退见[模型与 API 配置方案](model-provider-configuration-plan.md#gemini-decision-1-集成顺序)。
- `未验证` 没有项目 gold set、真实 Google endpoint/账单或 held-out 质量数据；不能声称质量、召回、费用或延迟已经改善。真实评测仍需数据接收端、用途授权、Google 项目层级、预算和预先确定的数值门槛。

## 2026-11-26 Gemini Embedding 2 输出维度配置

- `已实现` Windows API 向导可为 `gemini-embedding-2` 选择 API 默认维度、3072、1536 或 768；显式设置写入 profile v9 并传入 Google Gen AI SDK。v1–v8 文件保持原样，默认请求不添加 dimension config。
- `已实现` 返回向量维度必须与所请求维度相等；向量身份继续记录实际返回维度，RAG 不会把不同维度混用。向导在保存前提示该更改不会重建或切换 TM，并要求明确确认。
- `已验证` 定向 API pool/runtime/Embedding adapter 回归 179 项通过；Windows 键盘 TTY 保存/回读 v9 的 768 维配置，并重新确认 Decision-only v8 保存/回读；两个场景 endpoint 请求均为 0。整仓单测 1328 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。`py_compile`、`pip check` 通过。细节见[开发记录](development.md#2026-11-26-gemini-embedding-2-输出维度配置)。
- `未验证` 未调用真实 Google endpoint，也未创建候选索引或评测真实召回/延迟/费用；降低维度是否带来项目收益尚无数据。生产切换前仍需隔离候选、development/held-out 对照和人工审核。

## 2026-11-26 Gemini Embedding API 路径修正

- `已修复` Gemini Embedding SDK 显式采用 `v1beta`，与当前 Google `batchEmbedContents` 方法参考路径一致；此前未固定版本的 loopback 请求落在 `/v1`。测试现逐字检查完整 endpoint path。
- `已验证` Embedding 定向 19 项通过，Embedding 加章节对齐/RAG timeout 定向 21 项通过；整仓 1321 项运行、9 项 Windows 能力跳过、0 失败；本机 loopback mock E2E 7 项通过。细节见[开发与验证](development.md#2026-11-26-gemini-embedding-api-version-correction)。
- `未验证` 未调用 Google endpoint 或用户凭据。真实模型可用性、召回质量、延迟和费用仍未验收；Embedding 2 candidate 评估与显式向量切换门禁不变。

## 2026-11-26 Gemini Decision 正式运行观测

- `已实现` formal reviewed translation run 将 RAG 的 D1 observation 接入现有 `StageReports`。只保留状态、请求数、SDK 时延和输入 token 数，并绑定固定模型/策略；候选分数、排序与文本均不落盘。Choice/Score 仍不参与生产决策。
- `已实现` 诊断回调校验非法/超大数值并隔离内部异常；损坏或缺失的轨迹结构不会被重置，也不会让诊断失败改变 RAG 排序。
- `已验证` pipeline/RAG/Decision observation/API runtime 定向回归 213 项通过；整仓非 E2E 1321 项运行、9 项 Windows 能力跳过、0 失败，loopback mock E2E 7 项通过。覆盖 formal-only callback wiring、content-free metrics 落盘及异常回调隔离；未调用 Provider。详细记录见[开发记录](development.md#2026-11-26-gemini-decision-正式运行观测接入)。
- `未验证` 尚无真实 formal run 的观测样本、Google endpoint 兼容/质量数据、账单或 held-out gold set。进程若在请求返回后、StageReports 写入前终止，观测会丢失；这不是请求幂等或完整计费账本。细节见[开发记录](development.md#2026-11-26-gemini-decision-正式运行观测接入)。

## 2026-11-26 Gemini Decision 输入拦截状态

- `已实现` D1 adapter 将 SDK 返回的非 unspecified `prompt_feedback.block_reason` 降为无内容的 `prompt_blocked` observation；Noul、Choice、Score 均回退 cosine，计入一次已发请求，不重试、不改写 prompt、不换 provider。trial/evaluator 状态契约与 fallback 指标已同步。
- `已验证` D1 observation/trial/evaluator 定向测试 48 项通过；当前整仓单测 1318 项、9 项 Windows 能力跳过、0 失败。新增跨模块合约测试实际贯通 RAG rerank 到翻译提示上下文，断言候选次序随合成 D1 结果改变。loopback mock E2E 最近一次 7 项通过；本次仅增加测试和文档，未改应用运行时代码。
- `已验证` Windows 键盘 TTY 重新通过 Gemini Embedding 2 profile v9/768 维配置/回读，以及 D1 盲标 trial v2 + 0–4 sidecar + dry-run。两者仅使用临时合成配置/样本，endpoint 请求数均为 0。
- `已验证` Windows API 管理 TTY 保存/回读 Gemini Decision 1 profile v8 binding、双文本授权、来源证据及普通生成 route 不变；Google Interactions 统一 API 向导 loopback TTY 成功读取本机模型目录并完成一次合成生成。所有调用均指向本机 loopback 或内存凭据后端，没有访问 Google endpoint/真实 Credential Manager。
- `未验证` 尚未用真实 Google Decision endpoint 验证此反馈形态；没有真实质量、费用、配额或延迟数据。跨模块测试 stub 了 Decision 排序结果，不能作为真实模型证据。Windows 本地 TTY 证据见[开发记录](development.md#2026-11-26-gemini-decision-与-embedding-windows-键盘-tty-复验)；拦截状态与数据契约见[Decision 排序评测](../../decision-ranking-evaluation.md)及[开发记录](development.md#2026-11-26-gemini-decision-输入拦截观测)。

## 2026-11-25 Gemini Decision 本地人工标签闭环

- `已实现` 新增 `scripts/label_tm_decision.py` 与统一 CLI `/tm-decision-label`。工具读取仓库外 worksheet，在本机终端随机排列候选并逐项记录 relevance、translation-faithfulness 判断及 0–4 复用分；确认摘要显示 trial 与 sidecar 两个仓库外 create-only 输出；不读取 API profile/凭据、不联网、不调用模型。
- `已实现` 一次标注生成兼容既有 trial v2 的二元标签文件和独立 `translatorai.tm-decision-human-score-labels.v1` sidecar。二者带相同的 worksheet SHA-256/reviewer/UTC/数量回执；manifest 仍按 development/held-out 分开绑定 trial 回执。旧 trial v1 输入仍可用。
- `已实现` `scripts/evaluate_tm_decision.py --human-score-labels <path>` 和统一 CLI `/tm-decision-evaluate` 的可选 sidecar 路径校验 sidecar 与所选 gold split 的数据集/索引/rubric、query/candidate coverage 和二元判断一致性。带 sidecar 的聚合报告为 schema v3，增加 cosine/Noul/Choice/Score 的人工等级 NDCG、Score 等级误差/Brier 与等级 3 阈值的一致性；不带 sidecar 仍使用原 schema v2。完整字段及命令见[Decision 评测契约](../../decision-ranking-evaluation.md#人工评分评估)。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_labeling tests.test_tm_decision_trial tests.test_translator_cli -q`：133 项运行、1 项 Windows 能力条件跳过、0 失败。覆盖随机展示与 ID 映射、标签契约、uncertain 停止、仓库外 create-only 输出、receipt 验证、逐 split manifest 绑定与菜单路由。
- `已验证` 评分 sidecar 与统一入口回归 `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_labeling tests.test_tm_decision_evaluation tests.test_translator_cli -q`：145 项运行、1 项 Windows 能力跳过、0 失败。除参数/边界检查外，新增统一 dispatch 启动本地 evaluator 子进程并验证 v3 聚合结果与匿名 ID 不泄漏。
- `已验证` 当前工作区整仓单测 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1314 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项本机 loopback mock E2E 通过（214.533 秒）。历史 1306/1310 计数保留为各自当时的快照。
- `已验证` 初始本地标注增量整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1306 项运行、9 项按 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、runner 退出码 0。该历史回归早于本次评分 sidecar CLI 路由；具体耗时及 E2E fixture 边界见[旧续接点](2026-11-22-unified-cli.md#2026-11-25-最新续接点gemini-decision-本地人工标签入口)。
- `已验证` `tests\run_windows_tm_decision_label_tui_smoke.py` 已在 Windows 键盘 TTY 运行：真实菜单筛选与 slash 路由、trial+sidecar 两路径摘要与新建确认、人工输入均通过；输出为 v2、回执匹配 worksheet SHA-256、候选 identity 保留、输入字节不变。生成的 trial 继续通过无联网 dry-run，且没有 profile/凭据读取、正文回显或 trial state 写入；Provider 请求 0，退出码 0。
- `未验证` 还没有真实人工标签或项目 gold set。synthetic TTY 不是人工质量证据；审核者标签未经身份认证，随机展示只是界面层偏差控制，不能证明 reviewer 独立性。真实样本授权、Google endpoint/grants、预算与预设 held-out 验收门槛仍待数据所有者确认。完整状态与本次增量测试见[开发记录](development.md#2026-11-25-gemini-decision-人工评分校准)。

## 2026-11-25 Gemini 离线评估 CLI/TUI

- `已实现` 统一 CLI/TUI 提供 `/tm-decision-evaluate` 与 `/tm-embedding-evaluate` 本地离线聚合入口；要求仓库外普通 JSON 文件、选择 development/held-out 并二次确认。D1 可选提供仓库外 human-score sidecar；固定 argv 启动现有 evaluator，不读取 API profile/凭据、不联网、不改写输入。
- `已修复` D1 与 Embedding evaluator 均可读取单 split 或合并 split 文件；默认只报告 `development`，选择 held-out 只报告 held-out。由此可在 held-out 采集前先评估 development；D1 门槛 sweep 仍只读 development。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_decision_evaluation tests.test_tm_decision_trial tests.test_tm_embedding_evaluation tests.test_translator_cli -q`：158 项运行、1 项按 Windows 能力条件跳过、0 失败。结果只证明本地数据隔离和菜单路由，不是 D1/Embedding 模型质量证据。
- `已验证` Windows line-mode 与默认键盘 TTY 均分别实跑 D1、Embedding 评测菜单项。line-mode 使用 development-only 数据；键盘 TTY 使用临时合成合并数据并选择默认 development。四份结果均只含 development 聚合报告。TTY 随后回到菜单并以 exit code 0 退出；没有读取用户 profile/凭据或发送 Provider 请求。详见[开发验证记录](development.md#2026-11-25-gemini-离线评估-统一入口与-held-out-隔离)。
- `未验证` 尚无经人工审核的项目 gold set，未加载真实 profile/Key、未发送 Google 请求；真实排序/召回质量、费用和延迟仍未知。后续真实 held-out 验收继续依赖数据所有者批准、development 冻结及预先约定的门槛。

## 2026-11-25 Gemini Decision Noul 契约复核

- `已修复` D1 adapter、受控 trial observation、checkpoint 恢复与离线 evaluator 统一验证二元 Noul 的 confidence 与 `max(yes_probability, 1 - yes_probability)` 相符，容差 0.01；矛盾的服务响应回退到 cosine，矛盾数据不能进入评测聚合。Choice 和 Score 各自保留独立契约。
- `已验证` 相关 48 项通过；当前整仓非 E2E 为 1292 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 为 7 项通过。精确命令和边界见[开发记录](development.md#2026-11-25-gemini-decision-noul-confidence-契约复核)。
- `部分实现` 此复核只加强结果契约，不是模型准确率证据。生产仍仅以 Noul 辅助重排已审核 TM；Choice/Score 仍限受控评测。真实 Google endpoint、人工 gold set、held-out 质量/成本/延迟和任何 production 扩展均未验收。

## 2026-11-25 Windows K5 知识候选键盘 TTY

- `已实现` 统一 CLI 在启动领域脚本前规范化已知相对路径参数；Windows 风格 `\` 转为 `/`，绝对路径保持原样，后续仍经既有安全路径解析。覆盖知识、来源、翻译和元数据入口。
- `已验证` Windows 键盘 TTY 使用合成 bundle 与临时 profile 完成预检及一个 loopback mock Provider 请求；候选 artifact 和来源哈希核验通过，未发布 reviewed 知识。CLI 定向模块 108 项运行、0 失败、1 项平台跳过。详见[开发记录](development.md#2026-11-25-windows-知识候选生成键盘-tty-与相对路径兼容)。
- `部分实现` 这只验证 Windows 本地交互、路径和合成 Provider 闭环；实际 K5 数据、真实 Provider、知识审核发布及端到端翻译仍未验收。

## 2026-11-25 Windows 已保存 API 协议编辑

- `已实现` API 池管理菜单允许编辑已保存 route 的 endpoint、生成协议或模型 ID；切换协议时显示旧/新协议，并保留同一 endpoint 的 grant、Key 与模型来源。endpoint 改变仍按新接收方重新确认授权和 Key。
- `已验证` Windows TTY synthetic profile 已分别实走保存后切换到 Chat Completions、Responses、Anthropic Messages、Google Gemini Interactions；保存/回读均通过，endpoint、model、来源证据、职责、grant 和 Key 保持不变，未请求 endpoint。API pool/protocol/probe 定向回归 150 项通过。详情见[开发验证](development.md#2026-11-25-windows-已保存-api-协议切换-tty)。
- `已验证` 本轮整仓非 E2E 为 1288 项运行、9 项 Windows 能力跳过、0 失败；仓库 mock E2E 为 7 项通过、0 失败。完整记录见[开发验证](development.md#2026-11-25-windows-已保存-api-协议切换-tty)。
- `未验证` 没有连接目标服务；配置中的协议 ID 不证明 endpoint 支持该协议或当前模型可用。

## 2026-11-25 Windows Gemini Embedding 配置生命周期

- `已实现` 已保存 API 池菜单可配置/轮换/停用 Gemini Embedding 2；profile v8 提供独立 Google Embedding binding、`source_text` grant、数据层级与凭据引用，显式记录 Gemini Embedding 2 输出维度时使用 v9。取消配置或拒绝停用不会改写 profile；停用只清理该 binding 并保留普通 API route 与 Gemini Decision 1。
- `已验证` Windows 真实键盘 TTY synthetic smoke `tests\run_windows_api_pool_tui_smoke.py --embedding-binding` 和 `--embedding-disable` 均通过；API 池定向回归 108 项、完整非 E2E 1287 项（9 项 Windows 能力跳过）、mock E2E 7 项均通过。完整命令和边界见[开发记录](development.md#2026-11-25-windows-gemini-embedding-2-已保存配置管理-tty)。
- `未验证` 未连接真实 Google 服务、未读取用户 profile/Key/TM/书籍，也没有模型质量、费用、配额、延迟或检索召回结果；现有 TM 向量没有重建/切换。真实质量评测仍需获准样本、人工标签与预先冻结的 held-out 门槛。

## 2026-11-25 Gemini Decision Score 受控评测增量

- `已实现` Gemini Decision 1 的 Noul 与现有受控 Choice 之外，新增逐候选有序 Score rubric。固定 0–4 rubric 评估 TM 候选的 query 相关性与原译可复用度；仅受控 trial 显式启用，同一 Decisions 请求内收集，不改变生产 RAG。
- `已实现` trial/evaluator 升为 v5 独立工件命名空间，保留 v4 私有结果。严格校验五档概率、加权期望分、legend、confidence 和稳定排序；Score 无效时仍可保留 Noul/Choice 结果。Evaluator 并列报告 Score usable 排名与等级 3/4 概率对人工 usable 标签的 Brier 分数。
- `已验证` 定向回归 `.venv\Scripts\python.exe -m unittest tests.test_gemini_decision tests.test_gemini_decision_observation tests.test_tm_decision_trial tests.test_tm_decision_evaluation -q`：45 项通过。该验证覆盖 Google SDK loopback request/response、本地 schema、隐私及未知请求恢复，不代表真实模型能力。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1283 项运行、9 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过、退出码 0。涉及模块 `py_compile`、v5 JSON 样例经 evaluator 校验、trial/evaluator `--help` 和 `git diff --check` 均通过。
- `部分实现` Score 目前只完成本地协议与评测设施；本项目无人工 D1 gold set，真实 Google endpoint、质量、成本、延迟及 rubric 与人工标签的一致性均未验证。production Score、译文审核分流和知识 triage 保持关闭。
- 数据所有者仍需批准仓库外样本、Google 接收端、`source_text`/`translation_text` grants、费用上限、人工标签责任和预设 held-out 标准。完成 development 并冻结后才执行一次 held-out；Embedding 2 也尚需实际同 query 质量评估，旧 TM 向量未重建或切换。

## 2026-11-25 Gemini Embedding 跨 identity 排名采集

- `已实现` Windows 受控采集器可为 baseline/candidate 分别加载已保存 Embedding profile，并按各索引自身的向量身份生成 query 向量。要求章节顺序及 reviewed 原文/译文 pair map 完全相同；每个 query 在各自向量空间独立排序，绝不跨空间比较 cosine。
- `已实现` dry-run 不读取 profile/凭据；真实发送须显式 `--send` 并输入 `SEND`。相同 profile 路径和相同 identity 共用一次 query 请求；不同 profile 各发送一次。逐 profile 核对模型 identity、API Key、来源和 `source_text` 授权；请求前 create-only intent、未知状态禁止自动重发、development freeze 与 held-out 封存继续有效。状态文件使用 v2 命名空间，保留旧 v1 工件。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_tm_embedding_trial tests.test_embedding_provider_unit tests.test_api_pool_runtime -q`：40 项通过。跨 identity、profile 授权隔离、SEND 前不加载凭据、取消不读 profile、未知双接收端确认与身份不符时停止第二次外发均有测试。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1280 项运行、9 项 Windows 能力跳过、0 失败（128.898 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：7 项 loopback mock E2E 通过（212.579 秒，退出码 0）。
- `未验证` 没有读取用户 profile/Key/TM/书籍或发送真实 Google 请求，也没有人工 gold set。真实 Embedding 2 召回、质量、延迟和费用未知；没有重建或切换 reviewed snapshot / `TM_REVIEWED_PATH`。整仓回归结果见[开发记录](development.md#2026-11-25-gemini-embedding-cross-identity-ranking-capture)。

## 2026-11-25 Gemini TM 文档向量修正

- `已修复` 新 TM 原文向量改用 document 模式，并将同次更新中缺失的向量批量交给 Embedding adapter（每批最多 50 条）；query embedding 继续使用 query 模式。失败/响应不完整时 TM 不落盘。
- `已验证` 定向 93 项、章节事务恢复 2 项、整仓 1263 项（9 项 Windows 能力跳过）均通过；loopback mock E2E 7 项通过。精确命令与测试范围见[开发记录](development.md#2026-11-25-gemini-tm-文档向量批处理修正)。
- `未验证` 旧 TM 向量没有自动迁移；真实模型召回、费用、延迟及翻译质量未验证。后续需获准数据集、隔离 candidate、人工排名标签与显式索引切换。

## 2026-11-25 Gemini 本地复核续接

- `已验证` 当前工作树 Gemini Decision 1、Embedding 2、RAG、TM candidate 与章节对齐定向回归 144 项通过；完整 Windows 非 E2E runner 为 1261 项运行、9 项平台能力跳过、0 失败。记录见[当前工作区复核](development.md#2026-11-25-gemini-decision-1-与-embedding-2-当前工作区复核)。
- `已实现` 本地集成面为 reviewed TM 的保守 D1 重排、仅限受控评测的 Choice、Embedding 2 批量向量生成与旧身份隔离；这不是质量提升证据。Decision `score` 尚未接入生产。
- `未验证` 未调用真实 Google endpoint、未访问用户凭据/本机 TM、未建人工 gold set，亦未重建或切换真实 embedding snapshot。D1 排序和 Embedding 召回的真实质量、费用、配额与延迟未知。
- 该复核时点的下一断点是数据所有者批准样本、接收 endpoint、最小数据类别授权、预算与人工标签/held-out 门槛；paired ranking collector 已由顶部最新续接点实现。相关阶段和回滚边界见[Decision 排序评测](../../decision-ranking-evaluation.md)、[Embedding 检索评测](../../embedding-ranking-evaluation.md)。

## 2026-11-25 Gemini Decision 1 与 Embedding 2 本地接入

- `已实现` Gemini Decision 1 经独立 `gemini_decision.py` 接入 RAG 的已审核 TM 候选排序；生产 RAG 仍仅使用 `noul` yes/no，每批最多 8 条候选共用一个 Decisions API 请求，为相关性和译文忠实度分别提问。另有仅供受控评测调用的 `choice` 试验臂，同一请求同时返回两种判断，不改变生产排序。模型 ID 使用裸 `gemini-decision-1`。D1 不生成或批准内容；未审核兼容 TM 不发送给 Decision。
- `已实现` 当前 Decision adapter 使用 Gemini API / Google AI Studio API key；没有接 Vertex / Google Cloud auth 或 endpoint。
- `已实现` Google Decision 与 Google GenAI Embedding 配置使用 API profile v8 数据层级扩展，具有独立模型/凭据 binding、数据授权、来源资格及 `google_data_tier` 声明；schema v9 仅扩展 Gemini Embedding 2 的可选 `output_dimensionality`。普通文本生成路由仍遵循 schema v6。旧 profile 不自动迁移；旧 Decision binding 缺少层级时按 `unknown` 处理并阻止 live request。向导支持配置、轮换和停用 Decision；两种 CLI 激活入口都可传递独立 Decision Key。Windows 使用隔离凭据后端验证了 profile 生命周期。
- `已实现` Google 层级由操作者依据目标 AI Studio 项目和对应模型的当前条款声明，向导无法读取账户状态。`paid` 表示操作者确认该模型当前付费层的数据使用条款；`free_approved` 要求明确接受免费层内容可能用于产品改进；`unknown` 不发送真实请求。该声明不是账户或 Provider 的远程验证。
- `已修复` 统一 `/translation-run` 外发摘要明确列出可选 D1 的独立 Google 接收端、专用凭据、`source_text`/`translation_text` grant、当前原文和最多 8 条 reviewed TM 原译文；确认提示分别称生成端为本机已配置 Provider，并点名启用时的 Gemini Decision 1 API。确认仍发生在加载保存凭据之前。回归见[开发记录](development.md#2026-11-25-翻译运行确认中的-decision-接收端说明)。
- `已修复` Gemini Embedding 2 每批将输入包装为独立 `Content` 项，既逐项保留向量，又避免每段单独发请求。查询与文档使用不同任务前缀，向量身份改为 `gemini-embedding-2-search-v1`；旧向量不会与新空间混用。现有 TM 未重建或切换。官方契约更正和测试见[开发记录](development.md#2026-11-25-gemini-embedding-2-batching-correction)。
- `已验证` D1 Choice 试验增量后的整仓为 1261 项运行、9 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。当前记录见[Choice 受控对照检查点](development.md#2026-11-25-gemini-decision-choice-受控对照与-v4-数据)。Windows TTY 对 profile v8 首配、授权拒绝、Decision Key 轮换和停用的验证见[数据层级门禁检查点](development.md#2026-11-25-google-gemini-数据层级门禁与-profile-v8)；未发真实 endpoint 请求。
- `未验证` 未访问真实 Google endpoint、未使用真实 Key、未重建 TM 向量；Decision 判断质量、Embedding 语义与维度、真实延迟/费用/配额均未知。实施与验证详情见[开发与验证](development.md#2026-11-25-google-gemini-数据层级门禁与-profile-v8)。
- `已实现` D1 的 reviewed TM 两项判断使用 Decisions API `noul` yes/no，逐项校验 yes 概率与 confidence 后才考虑重排；无效或不确定结果回退 cosine 顺序。
- `计划` D1 的生产 `choice`/ordered rubric `score` 启用、知识 triage 与译文预警仍待人工标注评测及目的专属授权；Choice/Score 目前只用于受控对照，不得成为唯一审核或发布结论。
- `已实现` 本地 G2 evaluator `scripts/evaluate_tm_decision.py` 使用 schema v5，接受匿名 ID、排序、逐候选四项 Noul 概率/置信数值、Choice 闭集概率、Score 五档概率/期望分/置信度、人工标签与请求遥测；交叉校验冻结策略和实际结果，并并列报告 cosine、Noul、Choice 与 Score 排名及 Score usable-probability Brier 分数。可选 `--dev-policy MIN_SCORE:MARGIN` 只对 development 上捕获的 Noul 分数做离线回放，报告不含 held_out 指标。token 用量缺失记为未观测，不影响排序；token 数不代替实际账单。数据契约见[Decision 排序评测](../../decision-ranking-evaluation.md)。
- `已实现` `scripts/run_tm_decision_trial.py` 可从仓库外的人工标注 JSON 受控采集 D1 Noul/Choice/Score 结果；默认 dry-run 不读取 profile/凭据，真实发送须使用 `--send` 并精确输入 `SEND`。三类问题共用每 query 一次请求，每个请求前后写入不含内容的 v3 intent/checkpoint；v5 工件使用独立命名空间并保留 v4 结果。未知完成状态阻止自动重发，development 需完整冻结后才能运行 held-out。
- `已实现` `scripts/evaluate_tm_embeddings.py` 以 `translatorai.tm-embedding-gold.v1` 对 baseline/candidate 索引做离线比较，验证两套向量身份、匿名 query/candidate ID、相关/忠实标签和可选查询耗时；汇总 relevance、faithfulness、usable 的 top-1/Hit Rate/MRR、有害 top-1 变化及配对耗时。默认只报告 development；冻结前不能用该命令查看 held-out，需显式 `--split held_out`。输入无文本、报告不含 query/candidate ID；evaluator 本身不请求 Provider。排名采集器另见顶部最新续接点。
- `未验证` 仓库尚无已审核 D1 gold set 或真实 endpoint 评测数据；evaluator 与 collector 的 synthetic tests 只验证数据、恢复和边界契约，不证明 D1 Noul/Choice/Score 的实际质量、成本、延迟或服务可用。held-out 规则与需由所有者确认的授权/指标门槛见[评测契约](../../decision-ranking-evaluation.md)。
- `未验证` 尚无经人工审核的 baseline/candidate Embedding 排名数据。跨 identity 受控采集器已实现，但真实召回、质量或耗时改善仍无证据；候选构建、人工标注、development/held-out 验收与显式切换边界见[Embedding 检索评测](../../embedding-ranking-evaluation.md)。
- `已验证` K5.1 输入重验：source manifest 356/356，edition manifest 532/532，HTML replay 与双版本清洗 88/88 verified，实际 checkpoint 绑定的 AI bundle 88 话 verified。当前项目仍没有 bundle-bound reviewed glossary/summary 或正式 translation run；K5.2–K5.5 前置与当前摘要见[开发记录](development.md#2026-11-25-k51-source-and-bundle-revalidation)。

## 2026-11-25 Windows 知识来源契约与协议门禁复验

- `已修复` AI edition 章节曾将 `RAWs_AI` 文件摘要与 normalized-source manifest 摘要直接比较，导致知识候选在 Provider 请求前失败。现在以 `raw_source_sha256` 绑定归档 manifest，以 `source_edition_sha256` 绑定实际 AI 文件字节；章节映射、对齐、知识 provenance、候选审核和摘要审核各自验证对应摘要。
- `已修复` 全书知识审核的 bundle map 现在传递 raw/edition 双摘要，避免拒绝刚由已验证 bundle 生成的 provenance。Anthropic Messages 当前 adapter 也省略已不受支持的共享采样参数；诊断回归改用真正未知的协议 ID。
- `已实现` 能力登记和知识计划使用同一四协议白名单，允许 `openai-compatible-chat`、`openai-responses`、`anthropic-messages`、`google-interactions`；未知协议拒绝。
- `已验证` 8 个知识来源/抽取/审核模块共 312 项通过；bundle 抽取、审核与双摘要回归 15 项通过；四协议、API 诊断、能力登记及知识计划组合 66 项通过；Anthropic 适配复测 15 项通过。
- `已验证` 该知识工作流集成增量当时的全量非 E2E 为 1241 项运行、9 项平台能力跳过、0 失败；loopback mock E2E 为 7 项通过、0 失败。Windows line-mode TTY 经统一 CLI、只读预检、独立确认和 1 次 loopback 请求生成待审核候选，核验 raw/edition 双摘要、完成状态、Key 不入产物和来源树哈希不变。当前最新整仓结果见[Decision Score 受控评测](development.md#2026-11-25-gemini-decision-score-受控评测实现)，该知识路径详情见[知识工作流 TTY 记录](development.md#2026-11-25-最终集成回归与协议兼容修复)。
- `未验证` 真实 Provider/endpoint、模型与 tokenizer 能力、实际费用、Ubuntu TTY/Linux Secret Service 和部署。先前一次预检前退出的 synthetic smoke 工作区保留在 `%LOCALAPPDATA%\Temp\translatorai-knowledge-generation-tty-ali3sxbd`；未发送请求、没有 candidate run。

## 2026-11-25 Windows API 四协议与 Interactions 版本复验

- `已实现` API 池 schema v6、运行时路由、向导协议选择、模型目录探测与一次合成生成测试现支持 OpenAI-compatible Chat Completions、OpenAI Responses、Anthropic Messages 和 Google Gemini Interactions。旧 v1–v5 profile 显式迁移时仍映射到 Chat；Google 新配置默认用稳定版 `/v1/interactions`，模型列表走 `/v1beta/models`，明确填写的 v1beta 生成路径保留。
- `已实现` Responses、Anthropic 与 Google 使用独立 REST adapter 并归一化成现有流水线使用的 Chat-style 文本结果；支持文本输入/输出和供应商结构化 JSON 请求。Anthropic `2026-10-21` adapter 不发送该版本不接受的 `temperature`/`top_p`。流式响应、工具调用、多模态内容和供应商事件流不在本阶段范围。非 Chat 请求默认不重试，避免跨供应商缺少幂等契约时重复计费。
- `已验证` 四协议契约、API 池/探测和 pipeline 路由回归 `.venv\Scripts\python.exe -m unittest tests.test_api_protocols tests.test_api_pool_probe tests.test_api_pool tests.test_pipeline_contracts -q`：当前工作树 292 项通过。Windows 键盘 TTY 分别运行 `--new-profile`、`--new-profile-responses`、`--new-profile-anthropic` 与 `--new-profile-google`，对四种协议各自完成首次配置、schema v6 保存和回读，核验协议、路由、grant、凭据引用及 profile 无 Key 明文；记录见[四协议 TTY 复验](development.md#2026-11-25-windows-api-四协议-tty-配置保存与回读复验)。
- `已验证` 上述协议定向结果在该阶段的整仓回归中覆盖（1241 项运行、9 项平台能力跳过、0 失败）；loopback mock E2E 7 项通过。TTY 使用临时 profile 和进程内内存凭据后端，没有访问真实 Credential Manager、endpoint、公网或 Provider。当前最新整仓结果见[Decision Score 受控评测](development.md#2026-11-25-gemini-decision-score-受控评测实现)，协议阶段记录见[开发记录](development.md#2026-11-25-gemini-decision-sdk-input-token-telemetry)。
- `已验证` Windows API 管理 TTY 另对四种协议分别完成模型目录查询、方向键选模、确认保存和一次合成生成；loopback harness 核对目录/生成路径、协议认证与 payload。Google 实测路径为 `/v1beta/models` 与稳定版 `/v1/interactions`，Anthropic 核对 `x-api-key` 与 `anthropic-version: 2026-10-21`。命令与边界见[四协议 W4 loopback TTY](development.md#2026-11-25-windows-api-四协议-w4-loopback-tty-验收)。
- `已验证` 后续 Windows TTY 边界 smoke：Google 空目录接受离线手动模型 ID 并只发送一条目录 GET；HTTP 429 显示 `rate_limited`、只发送一条 Interactions POST 且 profile 路由/授权不变。Google 成功路径已重跑；API/协议/探测/pipeline 定向回归 292 项通过。详见[空目录与 429 边界](development.md#2026-11-25-windows-api-tty-空目录回退与-429-边界)。
- `未验证` 未访问真实服务或用户 profile/凭据；真实 endpoint 兼容、模型能力/来源及翻译质量仍未知。Windows 本地协议配置可复验，不代表 Provider 可用或 W5 外部验收完成。

## 2026-11-24 Windows API 配置到 EPUB 候选 synthetic TTY

- `已验证` API 向导增量：首次双 API 创建与已保存池新增 API 两条 Windows TTY 路径均无模型来源输入提示，profile 将来源字段保存为 `unknown`；职责选择、类别授权与隐藏 Key 输入仍按原流程执行。`tests.test_api_pool` 为 95 项通过，API/CLI 定向组合为 302 项运行、4 项跳过、0 失败；本增量未重跑整仓测试，旧的 1165/9 结果仅是较早快照。详见[开发与验证](development.md#2026-11-24-windows-api-来源默认值与-tty-复验)。
- `已验证` 默认键盘 TUI 从统一 CLI 主菜单进入 `/api`，完成 API/职责选择与授权，显式向本地 mock 发送一条固定 Chat；拒绝保存后进入临时工作流菜单并正常退出。未留下 profile/capability registry。
- `已验证` 默认键盘 TUI 另完成 unified `/api` 首次保存：隔离 schema v6 profile 和 synthetic Windows Credential Manager Key 回读成功，profile 不含 Key 明文；endpoint 探测未执行，退出时清理随机凭据和临时 profile。该项验证配置保存，不验证真实服务。
- `已验证` 统一 `/api` 的未保存配置可贯穿 Windows TTY 翻译、审核与发布路径；随后 `/epub-candidate` 消费已发布译文构建单话候选。
- 合成端点收到 4 个 Chat 阶段请求和 1 个 embedding 请求。发布器按 run manifest 发布到映射文件；harness 核验草稿/译文字节、批准回执/review snapshot 字节、摘要和 `published` 状态。
- EPUB sidecar 的来源版本、Pandoc 版本、章节/产物 hash 与字节数、ZIP/container/spine 检查通过，输入保持不变；`epubcheck=not_run`，artifact 仍为 `candidate`、质量状态为 `not_evaluated`。
- 审核/独立性输入均由 synthetic fixture 提供，不是人工语义审核或身份认证；未访问真实 Provider、用户 profile 或公网。完整命令与路径边界见[开发记录](development.md#2026-11-24-windows-临时-api-配置到审核发布与-epub-候选-tty-闭环)。
- 下一步：Windows API W0–W4 的统一键盘/line-mode 配置入口、保存和临时会话、本地 synthetic 翻译审核/发布和 EPUB 候选入口均已有 TTY 证据。真实 Provider W5 仍需配置所有者批准 endpoint、数据类别、合成输入和预算；其他 CLI/TUI 工作按[统一交互 CLI/TUI 计划](unified-interactive-cli-plan.md)继续。

## 2026-11-24 Windows 双版本准备与校验 TTY

- `已实现` 统一 CLI 新增 `/editions-prepare`，复用既有双版本 exporter；明确提示输入、输出和字节范围，要求单独确认，并提供受底层安全校验约束的可选索引刷新。
- `已验证` Windows line-mode TTY 在隔离 synthetic 来源上连续执行 `/editions-prepare` 与 `/editions-check`；1 话双版本生成 7 个文件，校验器报告 `status=verified`。输入、归档 raw 和 source manifest 字节均符合预期。
- `已验证` CLI/source-edition 定向测试 133 项运行、1 项平台能力跳过、0 失败；详细命令及边界见[开发记录](development.md#2026-11-24-windows-双版本准备与校验统一-cli-tty)。
- 后续审核与发布 synthetic TTY 已通过，见[当前记录](development.md#2026-11-24-windows-临时-api-配置到审核发布-tty-闭环)；真实内容、人类语义审核及 Provider 验收仍保持独立。

## 2026-11-24 Windows 本地来源导入与校验 TTY

- `已验证` 统一 CLI 在 Windows line-mode TTY 中连续执行 `/source-import` 与 `/source-check`：合成一话本地导入完成，manifest 校验报告 `schema_version=1 artifacts=2 files_verified=2`；checkpoint complete，所有 artifact hash 有效，原输入未变化，归档 raw artifact 与输入字节一致。
- `已验证` 来源导入/统一 CLI 定向回归 116 项运行、1 项 Windows 能力跳过、0 失败；导入错误、边界和取消契约仍由单测覆盖。
- harness 使用临时 catalog/source/archive/LOCALAPPDATA；没有访问真实作品内容、网络或 Provider。命令和具体断言见[开发记录](development.md)。
- 双版本准备与校验的后续 Windows TTY 证据见页面顶部当前记录。

## 2026-11-24 Windows unified CLI：metadata M0–M4 synthetic 成功路径

- `已修复` `metadata-epub-candidate` 明确提示 catalog 为相对于译文输入根目录的正斜杠相对路径，并在子进程启动前验证根目录约束和普通文件类型；非法绝对路径等输入不会进入确认或构建。
- `已验证` Windows 键盘 TTY harness 已依次实走 metadata 导入、pending 模板、synthetic review finalize、artifact publish 和 Pandoc EPUB candidate。8 个字段、批准 lineage、1 章 EPUB、sidecar digest、ZIP/container/spine 检查通过；输入 catalog 字节保持不变，临时 overlay 清理。
- `已验证` CLI/metadata/EPUB builder/book bundle 组合回归 187 项运行、1 项跳过、0 失败；harness `py_compile` 与 `git diff --check` 通过。完整命令和 TTY 证据见[开发记录](development.md#2026-11-24-windows-metadata-m0m4-synthetic-tty-成功路径与-catalog-校验)。
- synthetic reviewer fixture 不是人类语义审核或真实批准；真实项目 M2/M3/M4、EPUBCheck/阅读器/Notion consumer、真实 Provider 和用户数据仍未验收。W5 真实服务及 Linux TTY/Secret Service 继续等待授权/环境。
- 下一步：继续总计划中尚未覆盖的 Windows 本地 CLI/TUI 业务路径；保持真实 Provider 和用户作品流程关闭，直到配置所有者提供明确 endpoint、数据授权、synthetic 输入及预算。

## 2026-11-24 Windows API 配置 W0–W4 本地验收

- `已实现` 统一入口 `/api` 复用 schema v6 API profile 与共享键盘/行模式 selector；当前 Windows 本地配置路径覆盖新建/保存、已保存池新增 API/职责绑定/来源证据录入、endpoint 编辑/授权和 Key 轮换、API 移除、全池清理、v5→v6 显式迁移、模型目录/合成 Chat 探测及独立非秘密能力登记。
- `已验证` 本轮 API/CLI/embedding 定向回归 302 项运行、4 项跳过、0 失败；此前整仓非 E2E 回归为 1160 项运行、9 项跳过、0 失败，本轮未重跑整仓。Windows 隔离 TTY smoke 覆盖 `--new-profile`、`--migrate-v5`、`--endpoint-edit`、`--remove-api`、`--clear-all`、`--loopback-probe`、`--capabilities`、`--capabilities-line-mode`、`--unified-keyboard-temporary-probe`、`--unified-keyboard-save-profile` 和经统一 `/api` dispatch 的临时配置/W4 loopback Chat/继续菜单；本轮重新实走双 API 保存/Down-Enter 职责选择、模型目录/单次合成 Chat，以及统一入口默认键盘 TUI profile 保存。精确命令、场景行为和验证边界见[当前 API 复验](development.md#2026-11-24-windows-api-w0w4-当前工作树复验)与[统一 CLI 检查点](2026-11-22-unified-cli.md)。
- `已验证` Windows 临时配置也已通过业务翻译闭环：统一 `/api` 配置后不保存 profile，工作流子进程仍消费会话内 Chat/embedding 配置，完成四个合成翻译 Chat 阶段及一次 embedding，停在 `review_pending` 并写入隔离 TM；没有发布。见[开发记录](development.md#2026-11-24-windows-临时-api-配置到翻译-tty-闭环)。
- `已验证` saved-profile TTY 缺口已补齐：统一 `/api` 将 schema v6 profile 和 synthetic Key 保存到隔离位置，profile/Chat/embedding Key 回读成功，再通过统一 CLI 完成四个 Chat 阶段及一次 embedding；运行停在 `review_pending`、更新隔离 TM、未发布，Credential Manager 合成条目与临时目录均清理。详见[完整复验记录](development.md#2026-11-24-windows-saved-profile-api-翻译-tty-完整复验)。
- `已验证` API 池专项为 95 项通过，覆盖新增 API 来源字段收集和凭据样式拒绝；Windows 新增 API TTY 在来源元数据校验变更后重跑通过。临时 API 翻译 TTY 最新复验也已通过：会话内 API 配置不落盘，实际执行 4 个 loopback Chat 阶段和 1 个 embedding，停在 `review_pending`、更新隔离 TM 且未发布；审核/计划输入由 harness 生成的 synthetic fixture 提供，不代表人工语义审核。此前未完成的重跑记录已由本次成功复验取代，详见[开发记录](development.md#2026-11-24-windows-api-到翻译-synthetic-tty-复验)。
- `已验证` Windows 原生 Credential Manager 两项 synthetic round-trip 通过：随机 target 清理、profile 内不含明文 Key，见[开发记录](development.md#2026-11-24-windows-api-到翻译-synthetic-tty-复验)。未枚举已有凭据。
- `已验证` 最新 Windows TTY 新增 API 场景通过：为新 API 显式登记来源（本次合成数据选择 `unknown`）、绑定知识抽取并单独授权最小类别；重新读取 profile 验证来源、职责/grant 与 Key vault 绑定。无探测请求。详见[开发记录](development.md#2026-11-24-windows-已保存-api-新增及来源-tty-验收)。
- `未验证` 未读取用户 profile/Key、未枚举 Credential Manager、未访问真实 endpoint/Provider；真实服务 W5、Ubuntu TTY、Linux Secret Service 和 hosted CI 尚未验收。合成/loopback 结果不证明真实 Provider 兼容、模型身份/能力、费用或翻译质量。
- 当前优先级：Windows API 配置本地 W0–W4 已完成。后续复核发现已保存 API 菜单缺少 Embedding binding 管理；现已补齐 Gemini Embedding 2 配置/轮换/停用及 Windows TTY 验收，详见本页顶部当前增量。真实 Provider W5、Ubuntu TTY/Secret Service 仍未完成。metadata M0–M4 synthetic CLI/TUI 成功路径已由页面顶部当前记录覆盖。
- 下一步：当前仍按 API 配置优先。Windows 本地 W0–W4 已验收；继续 API 范围需配置所有者明确提供获准 endpoint、允许发送的数据类别、合成请求内容和预算上限，以开展 W5 真实服务验收。Ubuntu TTY/Secret Service 另需 Ubuntu/Linux 环境。其他未覆盖的 Windows CLI/TUI 工作流留在总计划后续推进；未获 W5 输入前真实服务保持`未验证`。

- `已验证` 随后的完整非 E2E 复验 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1165 项运行、9 项跳过、0 失败（127.743 秒，退出码 0）；该结果取代上项的 1160 项历史计数。

## 2026-11-24 Windows CLI 翻译计划审批 TTY

- `已验证` 统一 line-mode CLI 在 Windows 真实 TTY 中，以一话 synthetic 双版本来源实走计划保存、映射审核模板生成和完整 SHA-256 审批回执创建；计划不含正文，回执绑定计划及审核模板摘要。
- `已验证` CLI/计划领域定向回归 143 项运行、1 项跳过、0 失败；完整执行记录见[开发与验证](development.md#2026-11-24-windows-cli-翻译计划审批-tty)。
- 审核决定由隔离 harness 填入 synthetic pass，不能替代人读版映射审阅、实际审批者身份或真实试点验收。未读取私有配置/Key，没有 Provider、网络或真实作品调用。
- 下一步：扩大 Windows TTY 对其他本地只读/审核路径的端到端覆盖；真实来源和 Provider 路径继续受配置所有者授权及预算门禁约束。

## 2026-11-24 P0 本地只读契约复验

- `已验证` 当前 checkout 的 P0/K5 定向组合 185 项运行、1 项跳过、0 失败；覆盖 profile 安全诊断、能力登记、只读知识预算计划、mock 全书候选/审核和 bundle-bound reviewed 发布。命令与测试边界见[开发记录](development.md#2026-11-24-p0-本地只读契约与-k5-合成闭环复验)。
- `部分实现` P0 的本地机器可验证部分有当前测试证据；真实配置所有者检查仍未完成。该结果不证明 profile 凭据、真实 endpoint/allowlist、model provenance、tokenizer/context 或费用约束正确。
- `未验证` 未读取用户 profile/Key、未枚举 Credential Manager、未访问真实 Provider；P1 真实候选、P2 真实审核与 reviewed 发布、P3 受控首话试译仍未开始。需要配置所有者在本机核验 P0 外部项后，才可显式进入 Provider 阶段。路线依据见[只读准备与契约复核](../../audits/2026-11-23-workflow-roadmap-review.md#p0-只读准备与契约复核)。

## 2026-11-24 Windows API 角色候选约束

- `已修复` API 首次配置、添加 API、职责重分配与移除重绑会过滤终审/主职责冲突及已占用备用 API；保存前的 profile 校验仍保留。
- `已验证` API 池专项 89 项通过；API/CLI/TUI 组合 288 项运行、4 项跳过；整仓非 E2E 1152 项运行、9 项跳过，均 0 失败。详细命令和 W5 未验证边界见[开发记录](development.md#2026-11-24-windows-api-角色候选约束)。
- `未验证` 未读取用户 profile/Key、未枚举 Credential Manager、未访问真实 endpoint/Provider；Ubuntu TTY、Linux D-Bus Secret Service、hosted CI 与真实服务验收仍待完成。下一断点见[统一 CLI handoff](2026-11-22-unified-cli.md#2026-11-24-当前断点windows-api-角色候选约束)。

## 2026-11-24 Windows API W4 loopback TTY 验收

- `已验证` 扩展 Windows API TTY harness 的 `--loopback-probe` 场景，实走已保存 profile 管理菜单、目录查询确认、Down/Enter 选择模型、确认 profile 更新、Chat 请求确认和退出。仅调用本机 `127.0.0.1` mock server；API pool/probe 105 项定向回归及整仓非 E2E 1147 项回归均通过，9 项跳过、0 失败。
- `已验证` Harness 断言只发生一条 `GET /models` 与一条 `POST /chat/completions`，Key 只作为 Authorization header，Chat 使用选定 model ID、固定 synthetic prompt 和 4-token 输出上限；profile 已更新 model 且无明文 Key，临时 vault 保持 Key。
- `未验证` 未访问真实 endpoint/Provider、用户 profile、Windows Credential Manager 或公网。结果不证明真实模型身份/能力、费用、服务政策或持续可用。W5 Ubuntu/D-Bus 与真实服务验收保持未完成。
- 运行方式、命令和边界见[开发与验证](development.md#2026-11-24-windows-api-w4-loopback-probe-tty)；API 全阶段路线见[模型与 API 配置方案](model-provider-configuration-plan.md#2026-11-24-windows-优先-api-配置实施路线与验收断点)。

## 2026-11-24 Windows metadata M0 TTY 验收

- `已验证` 合成两话来源经当前采集、双版本和 verified bundle 实现后，从 Windows 统一键盘 TUI 进入 `metadata-prepare`，创建 create-only source-bound 计划。8 个字段均为 pending；计划不含章节正文，Provider 调用数为 0。Harness 隔离临时 `LOCALAPPDATA`，仅在临时目录写入。
- `已验证` 本轮 API/CLI/selector/凭据/探测/运行时回归 271 项运行、4 项平台跳过；metadata/bundle/CLI 回归 157 项运行、1 项平台跳过，均 0 失败。命令及入口帮助、编译和差异检查见[开发记录](development.md#2026-11-24-windows-metadata-m0-verified-bundle-tty-smoke)。
- `未验证` 该结果不是真实项目数据验收；没有执行 metadata Provider、导入、审核、正式发布或 EPUB/Pandoc，也没有接触 API 凭据或真实端点。
- 实施记录和重跑方式见[开发与验证](development.md#2026-11-24-windows-metadata-m0-verified-bundle-tty-smoke)；该 M0 交互补充不改变 Windows API 向导 W0–W4 已验证、W5 外部/跨平台验收仍未完成的状态。

## 2026-11-24 Windows metadata M1 loopback TTY 验收

- `已验证` `tests/run_windows_metadata_tui_smoke.py --m1-loopback` 在 Windows 键盘 TUI 选择 `metadata-generate`，经只读预算预检和独立外发确认后执行现有生成脚本。合成 M0 计划列出 8 个字段；loopback 收到 1 个 `/v1/chat/completions` 请求并返回完整 field ID 集。候选来源摘要校验通过，状态保持 `review_pending`。
- `已验证` Profile/capability/tokenizer 均在临时 `LOCALAPPDATA` 和临时目录中；profile 保存走 schema v6 正式校验但 secret writer 为内存桩，Provider 子进程使用 synthetic session env。Harness 断言 Key 未落 profile/candidate、章节正文哨兵未进入请求/candidate、计划字节未改变、仅访问 `127.0.0.1`。
- `已验证` 本轮整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1160 项运行、9 项跳过、0 失败（119.808 秒）；M1 与 M0 的交互命令、详细验证及边界见[开发记录](development.md#2026-11-24-windows-metadata-m1-loopback-tty)。
- `未验证` loopback 不证明真实 Provider、模型来源/能力/费用、语义质量或跨平台凭据行为。M2 最终审核回执、M3 publish 和 M4 EPUB TTY 路径仍未完成；没有人类审核或正式 artifact 验收。M1 导入与 M2 待审模板只在下一节的 synthetic TTY 验收过。

## 2026-11-24 Windows metadata M1 导入与 M2 待审模板 TTY 验收

- `已验证` `.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py --import-review-template` 经统一 Windows 键盘 TUI 执行 M1 `metadata-import` 与 M2 `metadata-review` prepare：完整 8 字段 synthetic manual input 被导入为 `review_pending` 候选，再由当前来源核验生成绑定计划/候选的待审模板。
- `已验证` 候选与模板的生产 verifier 通过；8 个字段覆盖完整，模板检查全为 `pending`，没有 reviewer 或审核时间。source plan 与输入逐字节不变，章节正文未进入输入/候选/模板；临时 API profile 和 capability registry 均未创建，导入声明 0 Provider calls。
- `已验证` metadata/bundle/CLI 定向回归 157 项运行、1 项跳过、0 失败；整仓非 E2E 回归 1160 项运行、9 项跳过、0 失败。重跑命令、隔离方式和限制见[开发记录](development.md#2026-11-24-windows-metadata-m1-import-与-m2-pending-review-template-tty)。
- `未验证` 不代表译文语义、人类审核或批准。M2 finalize/receipt、M3 publish 和 M4 EPUB TTY、真实项目数据/Provider、Notion/Pandoc 尚未执行。

## 2026-11-24 Windows metadata pending finalize/publish refusal TTY

- `已验证` `.venv\Scripts\python.exe tests\run_windows_metadata_tui_smoke.py --pending-finalize-refusal` 实走导入、创建 all-pending 模板、finalize 尝试和 publish 尝试。两项拒绝均由 harness 检查子进程 stderr 确认；没有 review receipt 或 Metadata artifact，模板原字节保持不变。
- `已验证` 本地键盘 TUI 命令退出码 0；合成输入、项目、profile 根均隔离于临时目录，无 Provider 请求或凭据读取。该证据覆盖拒绝边界，不覆盖成功 finalize/publish。
- `未验证` 逐字段真实人工审核、有效 receipt 后的成功发布、M4 EPUB candidate/consumer、真实项目数据与 Provider 仍未验收。

## 2026-11-24 Windows metadata M4 missing-artifact refusal TTY

- `已验证` Windows 键盘 TTY 经统一入口导入 synthetic manual translation、创建 pending review template，再尝试构建 metadata EPUB candidate；缺少 approved artifact 时以 `FileNotFoundError` 拒绝。
- `已验证` Harness 断言没有 approved artifact、EPUB 输出或 overlay 临时目录，且 EPUB 输入 catalog 字节不变。缺失 artifact 在 Pandoc 之前读取失败，因此本场景未调用 Pandoc。
- `已验证` 定向 metadata/bundle/CLI 回归 157 项运行、1 项跳过、0 失败；harness 编译和 `--help` 通过。上一次成功 Windows TTY 命令及本轮被中断的重复复跑均记于[开发记录](development.md#2026-11-24-windows-metadata-m4-missing-artifact-refusal-tty)。
- `未验证` 此项只覆盖 M4 失败拒绝分支；有效人工审核与 approved artifact 后的成功 EPUB build/consumer、真实项目数据、真实 Provider 和 Pandoc 集成仍未验收。

## 2026-11-24 Windows API 配置生命周期与端到端复验

- 基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`、ahead origin 2；工作树保留既有未提交代码、文档及测试，未暂存、提交、回滚或清理。受保护 freshness JSON 未读取或修改。
- `已实现` 统一 CLI `/api-capabilities` 现在将显式 `--line-mode` 传入子进程；`configure_api_pool.py --manage-capabilities --line-mode` 接受该模式并强制编号选择，避免父级选择行模式后子进程重新打开键盘 TUI。向导 `--help` 已列出此组合。
- `已验证` Windows TTY 隔离 smoke 七个场景全部通过：`--new-profile` 双 API 首次配置与 Down/Enter 职责选择；`--migrate-v5` 显式升至 v6、版本化备份逐字节不变；`--endpoint-edit` 新接收端授权、Key 轮换和来源重置；`--remove-api` 六项职责重绑与旧 Key 清理；`--clear-all` 输入完整 `CLEAR` 后清理 profile/凭据而保留独立能力登记；`--capabilities` 经统一 CLI dispatch 进入键盘 TUI；`--capabilities-line-mode` 进入显式编号模式。两能力场景均登记合成声明并断言 API profile 字节不变。所有场景使用临时 profile 和进程内凭据桩，未读取用户 profile 或访问网络。
- `已验证` Windows Credential Manager 两项集成测试通过：随机 synthetic target 写入/读取/删除，以及临时 profile 凭据引用 round-trip。测试使用合成值并在 `finally` 清理，没有枚举现存条目。
- `已验证` API/CLI/TUI 定向组合（包含 line-mode dispatch 和帮助文本回归）`.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_api_pool_probe tests.test_api_pool_runtime tests.test_api_pool_diagnostics tests.test_credential_store tests.test_model_capability_store tests.test_model_capability_ui tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty tests.test_knowledge_ai_review -q`：283 项运行、4 项跳过、0 失败。整仓非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1147 项运行、9 项跳过、0 失败（123.150 秒）。
- `已验证` `.venv\Scripts\python.exe tests\run_tests.py`：本地 mock E2E 7 项通过、退出码 0（508.836 秒），执行早于此次 `/api-capabilities` 行模式透传修复。runner 输出的 safety-filter 和段落错配失败属于负向 fixture；未连接真实 Provider。
- `已验证` 最新修改相关 Python `py_compile`、`git diff --check` 通过；能力登记 TTY smoke 检查临时 profile 字节不变、能力登记字段有效且无 credential reference/key material。
- `未验证` 未读取用户 profile/Key、未枚举 Credential Manager、未访问真实 endpoint/Provider；Linux D-Bus、Ubuntu TTY、dirty-worktree hosted CI、真实模型能力与翻译质量仍待验收。W0–W4 的 Windows 本地交互/合成路径已验证，不等同于 W5 真实环境验收。
- 详见[开发验证记录](development.md#2026-11-24-windows-api-配置生命周期与端到端复验)及[Windows API 实施路线](model-provider-configuration-plan.md#2026-11-24-windows-优先-api-配置实施路线与验收断点)。

## 2026-11-24 Windows API 能力登记接入知识审核

- `已实现` `/knowledge-review-plan` 与 `/knowledge-review` 在存在已保存 API profile 时，严格从 `PROOFREAD_MODEL` 解析精确 provider/model/endpoint/protocol 能力登记，自动取得模型、tokenizer、context 和 output limits；调用数、安全余量与消息开销继续由操作者输入。没有 API profile 时保留旧手动声明流程并明确标为未验证；profile 存在但能力登记无效或缺失时失败关闭。
- `已实现` 子进程只读预检复核能力摘要和 tokenizer SHA。操作者单独确认外发后，执行器在读取 Key 前再次校验 profile registry、tokenizer 与实际 Provider route；路由/登记变化不启动 Provider。能力登记是本地配置声明，不等于 endpoint 或模型实测。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_diagnostics tests.test_translator_cli tests.test_knowledge_ai_review -q`：138 项运行、1 项 Windows 能力跳过、0 失败；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1145 项运行、9 项跳过、0 失败（270.146 秒）。覆盖知识角色与校对角色分流、无 profile 兼容、缺能力失败关闭、preflight/execution 指纹一致及 route mismatch 时不读取 Key。本增量未运行 mock E2E。
- `未验证` 未读取或迁移真实 profile/Key、未枚举 Credential Manager、未访问真实 endpoint/Provider；未在 Windows TTY 手动操作知识审核，因为这里只改变已有命令的非秘密能力解析与固定 argv。真实 Provider、模型能力声明、Linux/D-Bus 与端到端翻译仍未验收。
- 详情见[开发与验证](development.md#2026-11-24-windows-api-能力登记绑定知识审核)及[统一 CLI/TUI 计划](unified-interactive-cli-plan.md#已登记模型能力与-provider-运行时连接)。

## 2026-11-24 Windows API 凭据与 endpoint 授权时序

- `已验证` Windows API/CLI 组合最新复测 254 项运行、3 项跳过、0 失败（26.698 秒）；整仓非 E2E 单测 1139 项运行、9 项跳过、0 失败（212.396 秒）。mock E2E 7 项通过（421.346 秒，退出码 0），执行时间早于最后增加的 metadata `overseas` selector gate；pipeline 未因此变更。API 池清理 TTY smoke、编译、API 向导帮助和 `git diff --check` 通过。
- 当前阶段判定：W0–W4 的 Windows 本地配置/交互路径有代码、合成测试和隔离 TTY 证据；W5 的 Ubuntu/D-Bus、hosted CI、真实 profile/Provider 仍未验收。具体交付、阶段标准与风险见[Windows 优先 API 路线](model-provider-configuration-plan.md#2026-11-24-windows-优先-api-配置实施路线与验收断点)。
- `已实现` 首次 API 配置完成职责 grant 和可选 embedding 配置后才读取生成 API Key；拒绝 grant 时不读取 Key。
- `已实现` 已保存 API 的 Base URL 变更按新接收端重新确认其当前路由所需类别，并要求新 Key 或明确授权复用旧 Key。拒绝任一步骤均不保存；endpoint/model 变更将来源标记重置为 `unknown`。
- `已验证` API 池专项 81 项通过；API/CLI 组合 236 项运行、4 项平台能力跳过、0 失败；完整非 E2E 单测 1128 项运行、9 项跳过、0 失败；mock E2E 7 项通过（552.916 秒）。Windows TTY 首次保存从空 profile 配置两个 API，并以 Down/Enter 将 `INITIAL_MODEL` 绑定到 secondary；两项 grant 和两条 Key 均持久化后回读通过。既有 endpoint 更新 TTY 也通过授权、Key 轮换、保存和来源重置检查。此次 harness 增量 `py_compile` 通过。
- `已验证` Windows TTY 另以 synthetic v5 profile 实走显式 v6 升级：版本化备份逐字节保留旧 profile，v6 活动 profile 与备份均可通过内存 vault 读取 synthetic Key；相关 102 项 API 配置回归通过。详见[开发记录](development.md#2026-11-24-windows-api-v5-to-v6-profile-migration-tty)。
- `已验证` Windows API 管理 TTY 另实走移除 `main` 并把六项职责重绑到 `secondary`；新增 grant 确认、profile 回读及移除 Key 清理均通过。API/探测定向回归 102 项通过（17.795 秒）；使用临时 profile 和内存凭据桩，未访问 Credential Manager 或网络。详见[开发记录](development.md#2026-11-24-windows-api-移除与职责重绑-tty)。
- `已实现` 已保存 API 池管理菜单可清除整个向导管理的 profile、迁移备份及引用凭据；需要输入完整 `CLEAR`，取消不变，清理失败保留可重试的 pending 记录，成功后退出配置会话。非秘密模型能力 sibling registry 保留。
- `已验证` Windows TTY 清空 smoke 从临时双 API profile 清除 profile 和两条内存 synthetic Key，并断言能力 registry 字节不变；API 池专项 83 项通过，API/CLI 组合回归 238 项运行/4 项平台跳过，完整非 E2E 单测 1130 项运行/9 项平台跳过，均 0 失败。本轮未重跑 mock E2E，未访问 Credential Manager 或 Provider。详见[开发记录](development.md#2026-11-24-windows-api-池清空-tty)。
- 未读取、迁移用户 profile/Key，也未枚举 Credential Manager；未访问真实 endpoint/Provider。Ubuntu/Linux 密钥服务、hosted CI 和真实 Provider 仍待验收。
- 细节见[开发记录](development.md#2026-11-24-windows-api-凭据读取时序与-endpoint-更新授权)与[API 配置方案](model-provider-configuration-plan.md#2026-11-24-windows-api-接收端点变更与-key-授权)。

## 2026-11-24 元数据 M0–M4 统一 CLI 接入

- `已实现` 统一入口现提供 metadata prepare/generate/import/review/publish/EPUB candidate 六个命令，复用现有本地脚本与 `Workflow/Plans`、`Metadata/` 路径契约；没有新建 Notion 或 Web UI 接口。
- `已实现` Provider 生成需选择活动、model origin 明确登记为 `overseas`、获得 `source_text` grant 且 endpoint/model/protocol/tokenizer/capability 精确匹配的 API；其他来源在预算预检前隐藏/阻断，不读取凭据。先作只读预算预检并核验报告与操作者输入的调用/费用上限，单独确认后复查 route/capability，再经保存 profile 运行时装载；路由错配或未知执行结果不会自动重发。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_api_pool_diagnostics tests.test_metadata_translation -q`：161 项运行、1 项平台跳过、0 失败。覆盖命令参数适配、审核/发布上下文、EPUB 限额、预算报告错配阻断、来源分类 gate 和 route 变更阻断。
- `未验证` 本轮未对真实 metadata bundle/artifact 执行端到端导入/审核/EPUB，也未调用 Provider、Notion 或 Pandoc。全量单测和 mock E2E 通过不等于真实 metadata 路径验收。当前菜单共 39 个业务动作，含 6 个 metadata 命令，完整入口清单见[统一 CLI 计划](unified-interactive-cli-plan.md#当前菜单动作)。

## 2026-11-24 Windows API 职责重分配

- `已实现` 已保存 API 池管理可直接重分配六项职责、可选终审与备用 API，不必新增或删除 API；保存前重新汇总数据授权并确认新增 grant，冲突或取消不改 profile。
- `已验证` API 池专项 79 项通过；API/CLI 组合 234 项运行、4 项平台能力跳过、0 失败；完整非 E2E 单测 1126 项运行、9 项跳过、0 失败；本机 mock E2E 7 项通过（216.292 秒）。另用 `tests/run_windows_api_pool_tui_smoke.py` 在真实 Windows 交互 TTY 中以方向键完成重分配、授权、保存和 profile 重载检查。
- 未读取用户 profile/Key，也未枚举已有 Credential Manager 条目；API 池模块的两个既有 Windows 凭据测试仅操作随机合成 target 并清理。未访问真实 Provider。Ubuntu PTY、真实 Linux Secret Service 和真实 endpoint 仍待验收。
- 细节见[开发记录](development.md#2026-11-24-windows-api-职责重分配入口)。

## 2026-11-23 Windows API 配置完整本地回归

- `已验证` 当前 Windows 工作树 API/CLI 定向回归 199 项运行、4 项平台能力跳过、0 失败（13.182 秒）；完整非 E2E 回归 1117 项运行、9 项平台能力跳过、0 失败（123.921 秒）；本地 mock E2E 7 项通过（212.593 秒，退出码 0）。
- 默认键盘 TUI PTY 已实走 API 配置、双 API 角色列表 Down/Enter 选择、W4 默认不联网、拒绝保存和菜单续会话；隔离 LOCALAPPDATA 没有 profile/能力登记。详细命令与边界见[当前开发验证记录](development.md#2026-11-23-windows-api-配置完整本地回归复验)。
- `未验证` 未读取或迁移本机 profile/凭据，未接入真实 endpoint 或 Provider。真实模型能力/费用、Ubuntu TUI、Linux Secret Service 和真实业务质量仍未验收。

## 2026-11-23 Windows 默认键盘 TUI API 向导 smoke

- `已验证` Windows 默认 `run_translator.py` 键盘 TUI 可从主菜单进入 API 向导，录入合成配置、完成六项职责映射、选择可选终审/备用 API、完成授权确认，并从 W4 默认不联网项继续到工作流菜单。第二个隔离 PTY 配置两个合成 API 后，在职责列表用 Down/Enter 选择第二项。两次均拒绝保存，隔离 LOCALAPPDATA 中没有 profile 或能力登记文件。
- 本次人工按键覆盖 Down/Enter；筛选、Home/End 和 Esc 仍由 selector 自动测试覆盖。没有 instrument 网络流量；使用未监听 loopback URL 并选择默认不联网选项，未读取本机 profile、Key 或 Credential Manager，未访问真实 Provider。
- 具体步骤与边界见[开发记录](development.md#2026-11-23-windows-默认键盘-tui-api-向导实跑)。API 专项回归仍为 91 项通过、完整单测为 1117 项运行且 9 项平台能力跳过；这些是此前工作树验证结果，本次 TUI smoke 未重跑自动测试。

## 2026-11-23 Windows API 向导离线回退复验

- 当前基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree；相关实现和验证属于当前未提交工作树。保留既有修改，未暂存、提交、回滚或清理；受保护 freshness JSON 未读取或修改。
- `已实现` W4 目录请求因 endpoint HTTP 授权拒绝、请求失败或无模型项返回时，可继续离线手动输入 model ID；取消保持配置不变。首次配置、已保存 API 新增/编辑及目录选择均将 model ID 限制为 1–256 字符且无首尾空格。校验仅约束交互输入，不改变既有 profile schema/迁移。
- `已验证` API 向导定向回归 91 项通过；完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1117 项运行、9 项平台能力跳过、0 失败。loopback mock E2E 最近一次 7 项通过；此后仅增加测试/文档，未重跑 E2E，生产代码未改变。细节见[开发记录](development.md#2026-11-23-windows-api-向导离线模型-id-回退与长度校验)。
- `已验证` Windows line-mode PTY 从统一 CLI 进入 `/api`，请求隔离的未监听 loopback endpoint 后走手动 model ID 回退，确认应用到当前会话并进入工作流菜单；拒绝保存后隔离 LOCALAPPDATA 中无 profile/registry 文件。未触碰 Credential Manager。
- `未验证` 未访问真实 endpoint、模型目录或 Provider，未读取用户 profile/Key。真实模型 ID、身份、能力和费用仍未知；Ubuntu PTY、真实 D-Bus Secret Service 与 dirty worktree hosted CI 未验收。

## 2026-11-23 Windows API profile 子进程集成与 W4 检查

- 当前基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree；本增量补充首次 API 配置的 W4 loopback 闭环测试及状态文档。未暂存、提交、回滚或清理；受保护 freshness JSON 未读取或修改。
- `已实现` API 向导 W4 现在提供显式、分离的 `GET /models` 目录查询与单次 synthetic Chat 检查。新配置页默认继续、不联网；保存配置仍不联网。目录最多展示 200 个模型项，获取时间仅在本次终端显示。目录模型须再次确认才写入；沿用现有 profile digest/vault 替换，保留 Key、职责和 grants，model 来源变为 `unknown`。
- `已实现` synthetic Chat 请求最多 1 MiB 响应、10 秒超时、固定合成文本与 4 token 输出上限；API Key 含 ASCII C0/DEL 控制字符时请求前拒绝；拒绝重定向，不做 retry/fallback，错误信息不含响应正文或 Key。每次联网前显示 scheme/host/port、模型、固定文本和潜在费用并显式确认；公网 HTTP 再进行逐 endpoint 确认。
- `已验证` 首次 API 配置菜单与已保存 API 管理菜单的模型目录/连接检查均有 loopback 集成覆盖；首次配置路径验证 model ID 只更新内存 settings，并以该 ID 单次发送固定 synthetic Chat，不输出 Key 或响应正文。保存 API profile 到统一 CLI Provider 子进程的集成测试也通过：临时 profile/vault 验证旧 route 被替换、Key 只入活动子进程环境、父环境稳定且无明文 Key 输出。API/profile/凭据/CLI/selector/PTY/runtime/诊断定向回归 219 项运行、4 项平台能力跳过、0 失败；完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 1111 项运行、9 项跳过、0 失败（120.292 秒）。Windows Credential Manager 临时 profile 往返 1 项通过，使用随机合成凭据并由测试清理，未读取其他用户凭据。最近一次 loopback mock E2E 为 7 项通过（212.884 秒，退出码 0），早于本次测试文件增量；负向 fixture 的 content-filter/段落错配 traceback 是预期输出。Windows line-mode PTY 到达 W4 菜单并选择继续，在隔离 LOCALAPPDATA 下未联网、未保存、进程退出码 0。
- `未验证` 未访问任何真实 Provider、未查询真实模型目录/连接真实 API；目录/探测结果不持久化。Ubuntu PTY、真实 Linux Secret Service、当前 dirty worktree hosted CI 与真实业务质量仍待验收。详见[开发记录](development.md#2026-11-23-windows-api-w4-模型目录与合成连接测试)和[API 配置计划](model-provider-configuration-plan.md#2026-11-23-api-向导实施状态)。

## 2026-11-23 Windows API 向导会话与凭据时序

- 当前基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree。改动属于当前工作树，不归属 HEAD；未暂存、提交或回滚。受保护 freshness JSON 只从 Git 状态确认存在，未读取或修改。
- `已实现` `/api` 启动现有 API 向导子进程，并保留独立脚本入口。临时未保存设置在明确选择继续后只激活于隔离向导进程，后续业务脚本通过固定 argv 子进程接收配置环境；内部 session 标记会在启动业务脚本前剔除。
- `已修复` 对已保存 profile，选择直接继续工作流时不在菜单前读取 profile/Key；只检查 profile 路径。Provider 动作仍在本地预检及用户最终确认后加载凭据。选择“管理已保存 API 池”才进入原有 profile 加载、迁移和维护路径。
- `已修复` 实际 TTY 检查发现 `--line-mode` 在可用 TTY 上没有覆盖 `prompt_toolkit` selectors；共享 line-mode 上下文现用于统一 CLI 会话和 API 向导子进程，编号选择覆盖整个流程。
- `已验证` API/session/凭据/CLI/selector/PTY 定向回归 164 项运行、2 项平台能力跳过、0 失败；完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1093 项运行、9 项 Windows 平台能力跳过、0 失败（109.552 秒）。loopback mock E2E 最近一次为 selector 修复前的 7 项通过，本轮未重跑。相关 `py_compile` 和 `git diff --check` 通过。
- `已验证` Windows PTY 执行 `.venv\Scripts\python.exe run_translator.py --line-mode`，从编号菜单进入 `/api`，录入 synthetic API 并编号分配职责、确认合成类别授权、拒绝保存后继续到工作流菜单，最后 `/quit` 退出。使用临时 `LOCALAPPDATA`；profile 和 capability registry 均未创建，未运行 Provider 操作。
- `未验证` 未读取本机 profile/Key/Credential Manager，也没有连接真实 Provider。先前预填 stdin EOF 探测不作为 TTY 证据，已由本次 PTY 验证临时会话路径；Ubuntu/D-Bus、dirty worktree hosted CI 和真实服务仍未验收。

## 2026-11-23 Windows API D4 预算预检接入

- 当前源码基线：分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加 dirty worktree。本增量未暂存、提交、回滚或清理；受保护 freshness JSON 未读取或修改。
- `已实现` `/knowledge-plan` 与 `/knowledge-generate` 在存在已保存向导 profile 时，按有效 `KNOWLEDGE_MODEL` 精确使用 D1 registry；profile 没有知识职责时按当前运行时行为回退到 `PROOFREAD_MODEL`。缺 registry、route/model/endpoint/protocol 错配、tokenizer 失效或 limits 不完整均停止；不允许改走手工声明。无保存 profile 时兼容现有环境变量/手工预检，但输出明确标记为未验证。
- `已实现` 预检不读取 Credential Manager 或联网。能力记录只自动提供 model、tokenizer/hash、context/output；调用数、字符量、安全余量和消息开销仍由操作者每次指定。实际生成须在最终确认后复核 registry，再载入 profile 凭据；执行子进程取凭据前及每个 bounded 请求写 intent 前均复核 route/capability digest，失配不发送且不会留下错误的 `sent_unknown` intent。
- `已验证` Windows 定向回归 `.venv\Scripts\python.exe -m unittest tests.test_api_pool_diagnostics tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_plan tests.test_knowledge_extraction_unit tests.test_translator_cli -q`：170 项运行、1 项平台能力跳过、0 失败。完整单测 1085 项运行、9 项平台能力跳过、0 失败（108.891 秒）；loopback mock E2E 7 项通过（212.800 秒）；相关 Python `py_compile` 与 `git diff --check` 通过。详见[开发记录](development.md#2026-11-23-windows-api-d4-预算预检绑定)。
- `未验证` 未读取或迁移用户私有 profile、Credential Manager 或 Key，未访问真实 endpoint；registry 来源、模型身份、真实 tokenizer/context 能力、费用及 Provider 兼容性仍未认证。D5 在线目录/合成验证须单独显式选择；真实 Linux Secret Service、Ubuntu TUI 与 dirty worktree hosted CI 未验收。

## 2026-11-23 API 配置优先阶段复验（Windows）

- 当前源码基线为分支 `codex/translation-workflow-audit-20261117`、HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749` 加未提交工作树；API 向导实现与测试均在工作树中，验证结果不归属 HEAD 提交。未暂存、提交或回滚；受保护 freshness JSON 未读取或修改。
- `已实现` API 配置核心 W0–W3、D0/D1/D2：`/api` 使用现有 profile 向导；新建 API 输入名称、Base URL、模型 ID 和隐藏 Key；唯一可用生成协议自动采用 `openai-compatible-chat`；职责、终审、备用项用方向键选择；schema v6 升级显式兼容 v1–v5。Windows Key 保存在 Credential Manager，保存不触发网络请求。`/api-diagnose` 只读检查 profile 结构、路由和授权摘要。`/api-capabilities` 独立解析已验证的非秘密 route 元数据，将 tokenizer/hash、context/output limits 和配置者证据声明写入 profile 旁注册表，不读取凭据、不联网、不修改 profile/grants。
- `已验证` Windows 定向 API/凭据/CLI/selector/PTY/runtime/诊断/能力登记回归 202 项运行、4 项平台能力跳过、0 失败。完整非 E2E 单测 1070 项运行、9 项平台能力跳过、0 失败（119.399 秒）；变更文件 `compileall`、`pip check` 和 `git diff --check` 通过，334 个本地 Markdown 链接目标存在。loopback mock E2E 最近一次结果为 7 项通过，但本轮未重跑。隔离 LOCALAPPDATA 合成 profile 的真实能力登记子进程通过，profile 字节不变；统一 CLI 固定 argv 接线及 Credential Manager 未访问断言通过。详细命令与范围见[开发记录](development.md)。
- `部分实现` D3 对应的 v1–v5 显式迁移已有合成覆盖，但未核验或迁移用户私有 profile。D4 registry 与知识预算预检的本地接线现已实现，具体验收见本页顶部。Ubuntu TUI、真实 Linux Secret Service 和当前 hosted CI 未验收。`未验证` 未读或迁移用户私有 profile/凭据，也未访问真实 Provider；真实模型身份、endpoint、授权、context 和费用仍需配置所有者/渠道证据。

## 2026-11-23 Windows Provider profile 运行时接线

- `已实现` 新增 `api_pool_runtime.py`，将已保存 API profile 转为单次 Provider 子进程环境；Key 只从系统凭据库取回并通过子进程 `env` 传递，不写入父进程环境或输出。
- `已实现` `/translation-run`、`/translation-ai-review`、`/knowledge-generate`、`/knowledge-review`、`/tm-embedding-candidate` 仅在用户确认 Provider 外发后加载 profile。知识/翻译只读预检以及本地和只读菜单动作不读取 profile 凭据；无保存 profile 时继续使用现有环境配置。
- `已实现` 公网 HTTP profile 每次 Provider 操作按 endpoint 重新请求 `yes`；拒绝、EOF、中断、profile 校验或系统凭据读取失败均停止执行，不启动 Provider 子进程。父 CLI 环境保持不变。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool_runtime tests.test_api_pool tests.test_translator_cli -q`：148 项运行、1 项平台能力跳过、0 失败。完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1032 项运行、9 项平台能力跳过、0 失败（114.515 秒）；loopback mock E2E `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过（224.857 秒，退出码 0）。覆盖合成 profile/vault、活跃/fallback 路由和 Key 环境、闲置槽位排除、无 profile、HTTP 拒绝、确认时点、凭据错误失败关闭和输出脱敏。
- `未验证` 未读取本机 API profile/Credential Manager，未请求真实 endpoint；本记录不证明真实凭据库、Provider 连通性、allowlist、模型兼容或翻译质量。全量回归和 mock E2E 均为合成/loopback 验证，不代表真实 Provider。

## 2026-11-23 Windows CLI/TUI 与 API 向导最新增量

- `已修复` API 向导 Ctrl+C 显示为取消并返回统一菜单；EOF 明确显示输入结束、配置未完成。统一入口不把显式取消显示为普通子进程失败。
- `已验证` 新增 4 项取消/EOF/session 恢复测试通过；相关 API/凭据/CLI/selector/PTY 回归为 157 项运行、4 项平台能力跳过、0 失败。完整非 E2E 为 1025 项运行、9 项平台能力跳过、0 失败（145.997 秒）；loopback mock E2E 7 项通过（229.018 秒，退出码 0）。`compileall`、`pip check` 与 `git diff --check` 通过。
- `已验证` Windows TTY 实际启动统一菜单、从 `/api` 子进程在隔离 `LOCALAPPDATA` 下取消并返回菜单；未创建配置或访问本机 profile/凭据。应用 session 的取消后退出码由自动化测试确认是 0；PTY 宿主注入 Ctrl+C 后报告外层会话码 1，不将其单独归因为应用退出码。
- `未验证` Ubuntu Python 3.14 TUI/PTY、真实 Linux D-Bus Secret Service、dirty worktree hosted CI、真实 Provider/端点及试点作品质量。详细证据见[开发记录](development.md#2026-11-23-windows-api-向导取消状态与完整回归)和[续接检查点](2026-11-22-unified-cli.md#2026-11-23-windows-api-向导取消状态与完整回归)。

## 2026-11-23 统一 CLI/TUI 与 API 向导落地

- 基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`，本地领先 origin 2 个提交。开工时工作区已有 API 池、pipeline、CLI 和文档修改；本任务保留并在其上增量实施。受保护未跟踪 `downstream_freshness_ai_index_refreshed_2026-11-17.json` 未读取或修改；本轮未暂存、提交或回滚。
- `已实现` `run_translator.py` 统一入口现提供方向键 TUI、slash 命令和行模式回退。已接入来源采集/本地导入、来源核验、翻译计划预览/保存/审批、经审批的 Provider 翻译、译文 AI 审核/有限返工/发布、人工审核与单话/批量发布、知识预算/候选生成/证据审核/人工批准发布、TM 核验/嵌入候选/人工审核发布及 EPUB candidate。写动作由固定 argv、`shell=False`、操作摘要和显式确认驱动；Provider 外发在只读预检后另行确认。
- `已实现` API 配置向导 profile schema v6 将生成协议限制为已落地的 `openai-compatible-chat`；v1–v5 需显式迁移。职责绑定使用共享键盘选择器，向导提供 API 项新增/编辑/移除、职责重绑、Key 轮换、来源证据登记/清除和最小必要授权摘要。新建模型默认 `unknown`，独立来源维护按配置者提供的证据更新，不按别名或 endpoint 推断。Windows 使用 Credential Manager，Linux 使用 Secret Service；profile 分别位于 LOCALAPPDATA 与 XDG_CONFIG_HOME（默认 `~/.config`），均不明文保存 Key。保存配置不自动查询目录或连接端点。公网 HTTP 继续要求逐 endpoint、仅当前进程授权。
- `已修复` profile 替换/保存回滚无法删除旧引用时，会原子记录不含 Key 的凭据引用；下次进入 API 向导时重试过期项并保护活动 profile 的引用，仍失败则告警但继续使用有效配置。`--clear-all` 也处理这些记录。全量清除中断时通过原子停用 pending profile 保存恢复点，并连同版本化备份幂等续清。配置父目录不存在时维持无配置返回，恢复只匹配专用文件名并跳过符号链接。
- `已实现` TM 人工审核/发布现在可接收已验证 AI edition root、edition manifest 和 catalog 索引；通过现有完整索引验证器构造来源映射，再把同一映射用于模板创建与 snapshot 发布核验。未提供 AI edition 时保留原 archive-source 路径。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_api_pool tests.test_credential_store tests.test_translator_cli tests.test_interactive_selector tests.test_cli_pty -q`：153 项运行、4 项平台能力跳过、0 失败。完整 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1021 项运行、9 项平台能力跳过、0 失败（117.294 秒）；loopback mock E2E `.venv\Scripts\python.exe tests\run_tests.py`：7 项通过、退出码 0（220.903 秒）。变更 Python 文件 `compileall`、`pip check`（`No broken requirements found`）和 `git diff --check` 通过。Windows PTY 中统一菜单到 42×16 窄视口导航、`/api` 子进程隔离保存/激活并返回菜单、selector 选择、取消与终端恢复均有本地实测；Linux PTY 测试在 Windows 按平台跳过。
- `部分实现` CLI/TUI 与 API 向导已提供 Windows 和 Linux 的 profile/系统凭据适配；Linux profile 私有目录、Secret Service 后端失败关闭、XDG 路径和隔离 profile 保存有回归覆盖。新增 42×16 Linux PTY smoke 由现有 Ubuntu CI 矩阵自动发现，但当前 Windows 上只验证了平台跳过，尚无 Ubuntu 执行结果；真实 D-Bus/密钥环解锁和 dirty worktree hosted CI 仍未验收。当前 WSL 只有停止的 Docker Desktop 发行版，Docker Linux Engine named pipe 不存在；未向该内部发行版安装软件或启动/改动其他发行版。未读取用户 profile/凭据、未访问真实 Provider、未操作真实书籍产物。真实用户 profile 迁移、端点协议/授权和受控书籍试译仍待配置所有者处理。模型目录/连通探测是可选后续工作，不属于当前基础向导交付。
- 阶段表、文件边界、验收标准和回退条件见[统一交互 CLI/TUI 计划](unified-interactive-cli-plan.md#2026-11-23-clitui-与-api-向导实施状态)；API 向导 W0–W5 状态见[模型/API 配置方案](model-provider-configuration-plan.md#2026-11-23-api-向导实施状态)。验证细节见[最新开发记录](development.md#2026-11-23-api-来源证据管理与完整回归)，续接命令与剩余验收见[当前检查点](2026-11-22-unified-cli.md#2026-11-23-api-来源证据与完整回归续接)。

## 2026-11-23 综合路线图复核

本节是本任务继续实施前的路线图审计快照；后续 CLI/API 向导实现及验证见本页上方“统一 CLI/TUI 与 API 向导落地”。

- 复核基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `634e83b`（`feat: add recoverable knowledge workflows and model origin gates`）；相对跟踪分支领先两个提交。跟踪文件无未提交修改；存在未跟踪文件 `downstream_freshness_ai_index_refreshed_2026-11-17.json`，本次未读取、修改或清理。
- `部分实现` 路线图阶段 0–3 均有代码和合成验证支持的局部交付，但整体验收未完成；阶段 4 仍为`计划`；阶段 5 的本地统一 CLI/TUI 为`部分实现`，不代表所有业务入口、跨平台交互或部署已验收。
- `部分实现` K5 已有统一 CLI 的预算/来源预检、候选生成和逐证据审核执行入口，以及请求 intent/checkpoint 恢复约束；尚无与当前 bundle 绑定并已发布的 reviewed 全书知识。生成与审核记录中的测试均为本地合成验证，没有对试点作品调用真实 Provider。
- `计划` 下一步顺序为：配置所有者核验当前模型来源/route/allowlist、匹配 tokenizer/context 与预算；执行只读预检；生成候选、完成证据审核及待决项处理；发布当前 bundle 绑定的 reviewed 全书知识；此前置满足后再进行受控首话真实试译。
- `未验证` 在该路线图审计快照形成时，HEAD `634e83b` 未重新运行测试；其后本任务已在同一 HEAD 上运行全量回归和 loopback mock E2E，结果见本页上方及[最新开发记录](development.md#2026-11-23-api-来源证据管理与完整回归)。真实 Provider 可用性、实际翻译质量及产品部署状态仍未验证。
- 完整差距、方案取舍和阶段验收见[2026-11-23 综合路线图审计](../../audits/2026-11-23-workflow-roadmap-review.md)。历史验证细节继续由[开发与验证](development.md)维护；本节不把历史结果扩大为当前验收。

## 2026-11-23 R6 模型来源绑定与策略解析复验

- `已修复` 高暴露来源声明按实际 provider/model 组合绑定，不能由共享 provider ID 跨模型继承；direct registry、embedding 和 API pool 配置均对重复 JSON 键或无效组合失败关闭。Provider policy 键支持点号；字符串策略 JSON 的重复 provider 键及任何未知数据类别都被拒绝，包括 loopback 请求。Policy 键可表示 direct provider 名称，不与 API 池槽位标识共用完整格式约束。
- `已验证` 定向 53 项通过；完整非 E2E 969 项运行、6 项平台能力跳过、0 失败；loopback mock E2E 7 项通过。命令、耗时及负向 fixture 边界见[开发记录](development.md#2026-11-23-r6-模型来源绑定与策略解析复验)。
- `已验证` HTTP 不被一概禁用：用户可逐 endpoint 显式授权当前运行使用公网 HTTP；该确认不持久化，也不提供 TLS 机密性/完整性。实际服务商、隧道/TLS、安全处理和真实 endpoint 本轮未核验。
- `未验证` 未运行真实 Provider/书籍试译、真实 tokenizer/context/费用校验或线上部署验收。依赖漏洞扫描未执行：本机未安装 `pip-audit`，且 requirements 未锁定版本；`pip check` 不是 CVE 扫描。没有读取私有配置、凭据、书籍内容或受保护 freshness JSON。

## 2026-11-23 K5 可恢复候选执行接入

- `已实现` 统一 CLI 新增 `/knowledge-generate`：先运行只读 bundle/tokenizer/budget 预检，展示模型声明、批次/调用上限、数据类别与候选目录，再单独确认 Provider 外发。bounded 脚本要求显式项目或 JSON 配置，并比对其来源根、AI 根、source manifest、实际 request model、预检 tokenizer digest 及 `Knowledge/Candidates/<run-id>` 路径。
- `已实现` 全书/单话 bounded 抽取对每请求使用 create-only intent、经 schema/evidence/token-budget 校验后的 response checkpoint、请求级跨进程锁及 SDK `max_retries=0`。输入、bundle、model、tokenizer、预算、类别和输出目录身份不变时复用已完成请求；未知 intent 没有 checkpoint 时拒绝自动重发。草稿以原子 create-only 发布；恢复仅接受字节相同的既有草稿。
- `已验证` 相关合成回归 `.venv\Scripts\python.exe -m unittest tests.test_knowledge_extraction_execution tests.test_knowledge_extraction_unit tests.test_translator_cli -q`：99 项运行、1 项平台能力跳过、0 失败。覆盖路径/模型错配、两段确认、固定 argv、并发互斥、已完成请求复用、未知结果不重发和现有抽取边界。没有真实 Provider 调用，也没有对用户书籍 bundle 运行 tokenizer 预检。
- `已验证` 最新完整非 E2E 回归 960 项运行、6 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过、退出码 0。具体命令、时长和预期负向 fixture 日志说明见[开发与验证](development.md#2026-11-23-k5-候选生成与请求恢复)。
- `部分实现` 本节记录候选生成执行接入时的状态；逐证据审核执行入口已在下方新节接入。当前仍未执行真实 Provider 审核、处置未决决定或发布 bundle-bound reviewed 知识。未知 intent 暂无 CLI 裁决入口，需人工核对 Provider 侧状态；实际 endpoint/allowlist、模型兼容、tokenizer/context、费用和语义质量仍未验证。

## 2026-11-23 K5 逐证据审核执行接入

- `已实现` 新增 `/knowledge-review`，先运行只读 bundle/evidence/tokenizer/预算预检，再单独确认 Provider 外发；只输出审核状态、决定计数和报告路径。执行脚本要求显式 `--project` 或 `--config`，匹配配置 source root、AI root、source manifest、预检声明的实际 request model 和 `Knowledge/Candidates/<run-id>` 直接子目录。
- `已实现` 审核沿用当前 `PROOFREAD_MODEL` route 与 `source_text`/`book_knowledge` 授权门禁，保留 route 的 HTTP opt-in，SDK 自动重试关闭。每 run 使用跨进程锁；每批调用前 create-only 写 intent，只有经过结构、证据引用和 token budget 校验的响应才成为 request-bound checkpoint。未知结果不自动重发；报告不自动发布 reviewed 知识，并保留 `independent_reviewer_established=false`。
- `已验证` 定向 unittest `.venv\Scripts\python.exe -m unittest tests.test_knowledge_ai_review tests.test_knowledge_extraction_execution tests.test_translator_cli -q`：69 项运行、1 项 Windows 能力跳过、0 失败。覆盖 executor route/model/path 绑定、SDK `max_retries=0`、锁、checkpoint/intent 恢复及 CLI 双确认/取消。
- `已验证` 标准完整非 E2E `.venv\Scripts\python.exe scripts\run_unit_tests.py`：965 项运行、6 项 Windows 能力跳过、0 失败（355.247 秒）。本次相关源码/测试 `py_compile`、`review_knowledge_candidates.py --help`、`run_translator.py --help` 通过；没有真实 Provider 调用、真实候选审核或私有配置读取。
- `部分实现` 没有人工裁决未知 intent 的 CLI；Provider 侧状态须先由配置/运行负责人核对。真实 route/allowlist、匹配 tokenizer/context、调用与费用预算仍未核验；报告不证明 reviewer 独立、候选完整或知识语义正确。真实试点审核/发布及受控首话试译未完成。

## 2026-11-23 K5 本地候选到 reviewed 发布合成验证

- `已验证` `tests.test_book_bundles.BookBundleTests.test_verified_bundle_knowledge_generation_review_and_publication` 将双版本 bundle、mock 候选抽取、mock 证据审核、独立人类回执及 glossary/summary 发布串成临时目录端到端路径；发布门禁重验当前 full-book bundle 和 AI 来源映射。
- `已验证` K5 定向回归 178 项运行、1 项平台能力跳过、0 失败；随后全量回归 1003 项运行、6 项平台能力跳过、0 失败。合成回执不代表真实人工语义审核，AI 报告不认证 reviewer 或候选完整性。
- `部分实现` 该路径没有使用当前试点候选、用户配置或真实服务。真实 route/allowlist、tokenizer/context/费用核验、未知 intent 人工处置、真实 reviewed 知识及受控首话仍待完成。详情见[开发记录](development.md#2026-11-23-k5-全书知识合成闭环)。

## 2026-11-23 R6 类别收紧续验

- `已实现` 在保留现存脏工作树的前提下，API profile 已从职责拆分 v4 推进到 v5：生成模型槽位及 embedding 都要求显式生产方来源分类与证据字段；`source_text`、`translation_text`、`book_knowledge` 和组成未知的 `evaluation_samples` 按 high 门禁，只有显式 `overseas` 可调用，`domestic`/`unknown` fail closed，远端现有类别 allowlist 仍独立生效。源码与迁移边界见[模型/API 计划](model-provider-configuration-plan.md#2026-11-22-r6-来源分级门禁实施)。
- `已验证` 模型来源门禁定向回归共 201 项通过（7.043 秒），覆盖 `(provider ID, request model ID)` 登记以及知识、metadata 和审核调用点传递实际模型 ID；完整非 E2E 为 952 项运行、6 项 Windows 能力跳过、0 失败（116.178 秒）；loopback mock E2E 7 项通过（226.122 秒，退出码 0）。相关 `compileall`、`pip check`、10 份 Markdown 相对链接目标检查和 `git diff --check` 通过。合成结果不证明真实配置已迁移、Provider 可用或译文质量合格。
- `已验证` 当前 M0 metadata schema 的字段族已逐项审查：作品自由文本、标签、章节组标题和话标题都会作为 `source_text` 发送，均为 high；当前 low-exposure field whitelist 为空，新增字段默认 high。没有读取真实试点 metadata 值。字段依据见[模型/API 暴露盘点](model-provider-configuration-plan.md#当前-metadata-字段暴露盘点)。
- `部分实现` R6 代码门禁已按模型级来源登记完成并复验，但实际 registry 值仍未由配置所有者提供；用户 profile v1–v4 兼容加载不自动标记或迁移，其高暴露调用继续按 unknown 拦截，实际 profile 来源核验/迁移未完成。`evaluation_samples` 没有生产调用点且数据组成未知，当前保守视为高暴露。没有来源证据的模型应保持 unknown。
- `未验证` 当前私有 profile/凭据、真实 route/allowlist、模型生产方资料、TLS/传输路径、tokenizer/context、费用和真实翻译质量均未核验。direct-provider 登记与 v5 embedding runtime 兼容已完成本地代码及合成回归；下一步仍需配置所有者提供可审计的来源证据并核验/迁移实际 profile，之后再推进 K5 的真实 tokenizer/预算预检。本轮未发起外部服务请求。

## 2026-11-22 当前提交复核

- `已验证` 文档复核时分支为 `codex/translation-workflow-audit-20261117`，HEAD 为 `2f36fe47cbc366f97458a470499f426faf9bb3f1`，比对应本地远端跟踪分支领先一个提交；编辑前跟踪文件无未提交改动，已有未跟踪 freshness JSON 保留且未读取。后续工作须重新检查状态。
- `部分实现` 路线图阶段 0–3 均有局部实现，阶段 4 为`计划`；阶段 5 的本地统一 CLI/TUI 已有实现，整体改为`部分实现`，不代表部署、全部功能接入或端到端验收完成。入口和未接入范围见[统一交互计划](unified-interactive-cli-plan.md#当前功能状态)及[路线图](roadmap.md#进度快照)。
- `已实现` 根入口 `run_translator.py` 提供持续交互与 `/api` 向导入口；API 池支持独立的六项职责、可选终审和独立嵌入配置。向导、配置存储和运行时均校验 API 池标识；具体规则及本次定向验证见[开发记录](development.md#2026-11-22-当前提交的-cli-与-api-标识复核)。
- `已验证` 本次复核针对当前提交运行 `tests.test_translator_cli` 与 `tests.test_api_pool`：88 项运行、1 项跳过、0 失败。下面的 940 项非 E2E 和 7 项 loopback mock E2E 是此前综合自检记录，本次没有重新执行全量或 E2E。
- `未验证` 用户此前报告已通过向导保存 API 池和 Windows 凭据；本次未读取私有 profile 或凭据，也未连接真实 Provider、核实模型/tokenizer/实际费用或评估翻译质量。来源结构审批不等于全书知识语义审核；真实试译仍依赖当前来源、知识、路由、授权及预算条件。

## 2026-11-22 当前自检收尾

- `已验证` 此前综合自检的工作树全量非 E2E 运行 940 项、6 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过；`compileall`、`pip check`、`git diff --check` 通过。负向 fixture 的 content-filter、段落错配、模拟磁盘满和 CLI 参数错误日志不代表失败。本次文档复核未重跑这些检查。
- `已实现` 公网 HTTP 默认拒绝；API/embedding 配置向导按 endpoint 要求当前进程内的显式 `yes`，profile 不记录同意位，下一次运行重新确认。HTTP 仍不提供 TLS 机密性或完整性。
- `未验证` 当前私有 API profile/Credential Manager 内容、真实 endpoint/模型/tokenizer/context/费用、Provider 连通性、人工语义质量、Ubuntu TUI、窄终端视觉、部署和 PR CI。

## 2026-11-22 单话审核记录与受控发布接入

- `已实现` 统一 CLI 已接入 `/translation-review-record`、`/translation-review-prepare`、`/translation-review-finalize` 和 `/translation-publish`。记录动作收集当前 candidate SHA-256、review policy、reviewer 声明、时间、返工上限及逐项 fidelity/fluency/style 结论，既有状态机记录 `passed`、`rework` 或 `needs_human`；`fail` 须提供 policy 允许的问题代码。只有记录完成后重新准备、绑定最终候选的 checklist，才可进行 finalize。
- `已实现` `/translation-review-finalize` 要求八项发布检查全部明确为 pass，确认审核者未参与候选生成/返工，并填写 reviewer 声明与 UTC 时间；工具复验 run/source/decision/checklist 后，在 `ReviewApprovals/` create-only 生成不可变审核回执，不改写原 pending checklist。未决或失败检查不会产生批准回执。reviewer 身份仍未经认证，CLI 不推断质量结论。
- `已实现` `/translation-publish` 先从 `run.json` 显示该话的映射发布目标，取得显式确认后调用既有 publisher；底层重新校验当前来源、候选、审核和策略，并以 create-only 语义发布。相同已发布字节可按底层规则复用；冲突、陈旧输入或未通过门禁会失败关闭。reviewer 身份是调用者声明，不认证实际审核者。
- `已验证` 统一 CLI `/status` 在本机确认 API profile 文件存在；实现只调用 `default_profile_path().is_file()`，未读取 profile 内容或凭据。该事实不验证 profile schema/version、职责路由、allowlist、端点连通性、模型兼容性或 Provider 质量。
- `已验证` `tests.test_translator_cli tests.test_translation_review` 当前增量为 131 项运行、2 项 Windows 能力跳过；合成 run 串接记录、准备、批准回执与发布，42×16 虚拟终端测试菜单滚动和退出选择。完整测试结果见[开发与验证](development.md#2026-11-22-单话审核结论与受控发布-cli-接入)。
- `部分实现` 本次没有对真实 run 写入人工决定或发布真实译文；尚未接入 AI reviewer、自动返工、批量审核发布或真实 Provider 翻译。只有候选、策略和经授权的数据条件齐备后，才能对具体 run 使用这些入口；合成测试不证明文学质量或真实部署。

## 2026-11-22 逐话译文审核表准备接入

- `已实现` 统一 CLI 新增 `/translation-review-prepare`，调用现有 `scripts/prepare_translation_review.py` 为指定 run 中的一话创建或核对 `Reviews/<episode-id>.json`。`/project` 可选保存 `translation_run` 作为当前会话默认目录；只在脚本成功后更新上下文。
- 审核表绑定当前 run manifest、来源版本和当前 draft/review candidate 哈希，所有审核决定保持 `pending`。已存在且对应相同模板的文件可幂等复用；已有审核决定或其他差异不会被覆盖，底层脚本拒绝不匹配文件。该动作本地读取来源及候选以校验新鲜度，不加载配置/凭据、不联网、不调用 Provider，也不输出正文。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli -q`：42 项通过、1 项因 Windows 符号链接能力跳过；`.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_translation_review -q`：120 项通过、2 项平台能力跳过。底层审核/发布领域逻辑由合成夹具覆盖；本次未对真实 run 生成审核表。
- `已验证` 完整非 E2E 回归 918 项运行、6 项 Windows 能力跳过、0 失败（111.363 秒）；loopback mock E2E 7 项通过（220.665 秒，退出码 0）。E2E 仅验证本地 mock 与既有流程；本次的 CLI 审核表动作由适配器单测和领域合成测试覆盖。
- `部分实现` 尚未从统一 CLI 录入人工质量结论、启动 AI 审核/返工或发布译文；真实候选、语义审核和下游新鲜度仍需后续阶段验收。

## 2026-11-22 翻译计划本地审批材料链

- `部分实现` 当前 checkout 为 `codex/translation-workflow-audit-20261117`、HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1`；工作区保留本任务和此前已有的未提交修改。受保护的未跟踪 freshness JSON 未读取、修改、暂存或清理。
- `已实现` 统一 CLI 增加 `/translation-plan-save`、`/translation-review-template` 和 `/translation-plan-approve`：分别 create-only 保存计划、创建全部决定为 `pending` 的映射/人读版审核模板、在摘要确认后写本地审批回执。每个动作展示所读路径与单一输出路径、要求 `yes`，拒绝启动已存在的目标；子进程失败/中断后要求先检查目标状态。成功产物路径只进入当前进程上下文。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translator_cli tests.test_kakuyomu_translation_plan tests.test_translation_plan_approval -q`：78 项运行、1 项因 Windows 符号链接能力跳过、0 失败；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：914 项运行、6 项 Windows 能力跳过、0 失败（114.722 秒）。仅使用合成测试与 mock 子进程，未读取真实作品数据或创建试点产物；编译、相关 CLI `--help`、实际逐行 `/help`/`/quit`、`pip check`、7 份 Markdown 链接目标及 `git diff --check` 均通过。mock E2E 7 项未因本次 CLI-only 增量重跑；细节见[开发与验证](development.md#2026-11-22-翻译计划本地审批材料链)。
- `部分实现` 审核模板生成会读取人读版索引列出的本地文件；计划和回执输出必须位于计划绑定的来源根目录之外（当前试点为 `SourceArchive/`）。审批回执的 reviewer 是未认证声明，摘要匹配不证明人工身份或语义质量。统一 CLI 仍未接入知识候选生成/审核、Provider 翻译、译文终审/发布和 EPUB；真实 Provider 阶段继续依赖 tokenizer/模型/route/费用条件及未决 HTTP 数据政策。

## 2026-11-22 统一 CLI 会话上下文续接

- `部分实现` 当前 checkout 仍为 `codex/translation-workflow-audit-20261117`、HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1`；工作区有此前已有及本轮追加的未提交修改。受保护未跟踪 JSON 未读取、修改、暂存或清理。
- `已实现` `/project` 可确认并应用仅当前进程有效的来源归档、catalog、checkpoint、bundle-set、manifests、人读版/AI 版、可选 Knowledge 根目录、译文根目录、知识 provenance 和 TM 路径；后续来源/edition、计划、知识与 TM 表单使用其作为默认值，单次输入可覆盖；`/project-clear` 清空上下文，退出自动丢弃，不保存项目配置。
- `部分实现` 统一 CLI 现提供 API、本地状态、来源/版本只读检查、翻译计划预览、知识抽取与候选审核预算预检、知识/TM provenance 审计；知识候选生成、Provider 驱动的正式审核、正式翻译、审阅/发布、EPUB 动作和跨平台完整 TUI 验收仍未完成。最新审核预算预检定向回归 39 项通过；完整非 E2E 回归 907 项通过、5 项 Windows 能力跳过。E2E 7 项在本轮 CLI 增量前通过，未覆盖新菜单适配器；详情见[开发与验证](development.md#2026-11-22-会话内项目路径上下文)。

## 2026-11-22 当前路线图复核基线

- `已验证` 该只读基线快照的 checkout 为分支 `codex/translation-workflow-audit-20261117`、HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1`；当时跟踪文件无未提交改动，唯一未跟踪项是此前已记录的受保护 JSON。本节描述的是本轮实现前快照；当前工作树状态见本页顶部续接节。
- `部分实现` 该快照时阶段 0–3 均有局部实现但未整体验收，阶段 4–5 当时为`计划`。当前阶段状态见[路线图进度快照](roadmap.md#进度快照)；来源采集、版本化双版本、知识候选、翻译草稿及审核发布等局部能力，不代表完整端到端流程已通过。
- `部分实现` 该只读快照中的统一入口 `run_translator.py` 已接入 API 向导、本地 profile 存在性检查、来源 manifest/AI/人读版只读校验、K5 全书知识预算预检、帮助和退出；知识候选与审核、翻译、审阅发布、TM/EPUB 表单和动作在该快照时仍未接入，跨平台与完整 TUI 验收未通过。后续新增的菜单动作与会话路径上下文见本页顶部续接节。来源校验不会联网或写文件；知识预算预检仅在用户明确输入所有路径/预算并确认后读取本地 AI bundle，不读取凭据、不调用 Provider、不写候选。详见[统一 CLI 计划](unified-interactive-cli-plan.md#2026-11-22-首批入口实施记录)。
- `部分实现` K5 当前已完成 88 话映射、来源 lineage、AI/人读字节与 profile 的结构审阅并有匹配回执；但没有当前 bundle 绑定的 reviewed 全书知识、正式翻译 run 或真实译文。下一步及其前置条件见本页[K5 输入复核](#2026-11-22-k5-输入复核与当前阻塞)。
- `部分实现` 元数据 M0 已实现；M1–M4 已有候选执行、人工语义检查、create-only 批准 artifact 和 EPUB 标题消费等局部实现及合成验证；统一 CLI/TUI 的六个命令已接线，但没有真实试点元数据译文/批准 artifact。Notion 与 Web UI 消费未接入。细节见[元数据翻译基线](#2026-11-22-元数据翻译-m0m4-基线与-m1-执行器)和[CLI 接入记录](#2026-11-24-元数据-m0m4-统一-cli-接入)。
- `未验证` 本次为文档复核，没有运行代码测试、真实 Provider、Notion 或 EPUB 阅读器验收；历史测试结果仍仅适用于各自记录的提交和环境。

## 2026-11-22 统一 CLI 知识与 TM 审计增量

- `部分实现` 该审计增量快照位于同一分支与 HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1`，当时继续存在未提交工作树修改；该阶段新接入 `/translation-plan`、`/knowledge-check` 与 `/tm-check`，沿用显式路径、操作摘要、`yes` 确认和固定 argv。项目选择上下文在该阶段之后接入；候选生成/审核、正式翻译和审阅发布仍未通过统一入口接入。
- `已实现` 知识 provenance 检查要求当前 verified AI bundle 上下文，比较 draft 内 bundle identity，再使用 AI edition source map 核对来源版本/哈希。TM 检查通过独立显式参数读取 TM、译文、SourceArchive 与 RAWs_AI，并从当前 AI index 验证/生成 source map；这条 unified CLI 路径不加载 `Config` 或 `.env`。
- `已验证` 六个相关合成测试模块共 102 项通过，覆盖 provenance、AI edition、bundle、TM 原译对和段落映射；源码/测试编译、两个 validator 的 `--help` 和 `git diff --check` 通过。没有检查真实书籍、知识草稿、TM、译文或用户配置，也未连接 Provider。
- `部分实现` 旧 TM validator `--project`/`--config` 用法继续兼容，但会经过 `Config.load_config`，因此不由统一 CLI 调用；AI/人读 bundle 语义质量、真实知识/译文 freshness 及任何真实 API 能力仍未验证。

## 2026-11-22 翻译计划预览接入

- `已实现` `/translation-plan` 显式收集归档、现有 catalog、现有译文目录、AI edition 及来源 manifests，调用 `scripts/run_kakuyomu_workflow.py --plan-only`。没有 project/config 参数，不传可选的 `--plan-output`，由已有计划器验证 AI index/hash 并只向终端输出映射报告。
- `已验证` 统一 CLI 与 `tests.test_kakuyomu_translation_plan` 合计 40 项通过；测试覆盖固定 argv、取消、空格/Unicode 路径和底层 `provider_calls=0`、`filesystem_writes=0`、`source_text_included=false` 契约。没有对真实 catalog、译文目录或 AI 版运行计划预览。
- `部分实现` 该预览只支持当前 Kakuyomu catalog 计划路径，不自动保存项目上下文，也不审批计划或启动翻译。完整验证及下一步见[统一 CLI 开发记录](development.md#2026-11-22-现有翻译计划只读预览)。

## 2026-11-22 API 职责拆分 v4

- `部分实现` 在上述只读基线之后，当前工作树于同一 HEAD `352d1e5cea3280ac60641f08590e2ef3acda07c1` 增加 API 池职责拆分。schema v4 可独立绑定上下文标注、知识抽取、初译、校对、反思重译、润色及可选终审；v1–v3 仍按原三角色路由/授权加载，需操作者显式确认才升级。旧职责会预填新映射，授权新增类别按接收 Provider 单独确认，迁移创建非秘密备份并复用既有凭据引用。
- `已实现` `pipeline.py` 将上下文标注、严格反思重译接入新 role，并在未设新变量时分别回退到 `PROOFREAD_MODEL`、`INITIAL_MODEL`；`scripts/auto_extract_knowledge.py` 使用 `KNOWLEDGE_MODEL`，缺省时回退校对模型。AI 定向返工继续使用 `PROOFREAD_MODEL`；元数据生成仍是单次显式 `--model-id`，未新增 metadata role。
- `已验证` `tests.test_api_pool` 31 项、`tests.test_pipeline_contracts` 150 项、`tests.test_knowledge_extraction_unit` 41 项通过。验证仅覆盖本地/合成配置和调用契约；完整回归结果见[开发记录](development.md#2026-11-22-api-池职责拆分-v4)。本机 profile、Credential Manager 和 Key 均未读取，未调用 Provider。
- `部分实现` 统一 CLI 的 API 向导现可显式升级旧职责 profile，但来源/知识/翻译/审阅发布/TM/EPUB 菜单仍未接入；K5 当前 bundle 仍缺 reviewed 全书知识，真实服务与受控试译仍须先满足 tokenizer、route、授权及预算条件。公网 HTTP 默认拒绝；用户可按 endpoint 明确 opt-in 供当前进程使用，profile 不持久化同意。明文网络仍可能暴露 Key 和请求内容；当前 endpoint、网络环境和真实调用未核验。详见[开发记录](development.md#2026-11-22-公网-http-逐端点运行时授权)。
- `已验证` 当前工作流持久数据使用本地 JSON profile、manifest、bundle、run/审批 artifact 和 JSON TM；本次对代码/依赖/文件名搜索未发现 SQLAlchemy/SQLite/SQL migration 或关系型数据库 schema。此结论限于当前仓库代码，不涵盖外部本机服务。

## 2026-11-22 K5 输入复核与当前阻塞

- `已验证` 当前试点来源仍与 88 话计划匹配：`source_manifest.json` 为 356/356 文件通过，`source_editions_manifest.json` 为 532/532 文件通过；双版本验证状态为 `verified`，AI 版 774,253 bytes、人读版 799,293 bytes。`run_kakuyomu_workflow.py --plan-only` 返回 88/88 来源、0 issue、0 网络请求、0 Provider 调用、0 文件写入，计划 SHA-256 为 `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`。
- `已验证` 当前 AI bundle 经 `load_verified_ai_book_bundle` 使用其实际绑定的完整 checkpoint `source_checkpoint.raw-html-refresh-2026-11-17.json` 复核通过，覆盖 88 话；bundle-set SHA-256 为 `434b86a037c0c4f9f31a8a85b3ac482504758f63134015efae52ee9b2653f22f`，AI bundle SHA-256 为 `173666f05cb172cca71d751c161db91e33496409fac78e626356fc8623069bb0`。误用默认 `source_checkpoint.json` 会因不是该 bundle 绑定的完整 checkpoint 而失败；不能据此判断 bundle 已过期。
- `已验证` 当前项目 `Knowledge/` 根目录没有 `Glossary_reviewed.json`、`STORY_SUMMARY_reviewed.json` 或完整书知识候选三件套；`Workflow/Runs/` 不存在。`Workflow/Approvals/` 只有 2026-11-21 结构审阅回执。旧 `Glossary.json`、`STORY_SUMMARY.md` 不满足当前 bundle-bound reviewed 知识门禁。
- `未验证` 本轮没有在仓库、`D:\OWN\Programming\AI\TranslatorAI` 父目录或常见用户级 Hugging Face 缓存位置发现 `tokenizer.json`。已检查的 Provider 模型、route、allowlist、JOJO/JYQF endpoint/key、API pool 与 fallback 环境变量在 Process/User/Machine 均未设置；根 `.env` 存在且会由 `Config.load_config()` 读取，但本轮未读取其内容。`api_pool_store.default_profile_path()` 使用 `%LOCALAPPDATA%\TranslatorAI\api-pool.json`；截至本轮该路径存在，但未读取其内容；`%APPDATA%\TranslatorAI\api-pool.json` 不存在。Credential Manager 未检查。因此活动 route 仍未知，未调用真实 Provider。
- `计划` 继续 K5.2 前，需要配置所有者提供不含密钥的目标模型 ID、与该模型匹配的 tokenizer 文件路径及可验证来源、context/output/message/safety/call 上限和可接受费用预算，并在本机确认活动 route 与 `source_text`/`book_knowledge` allowlist。随后先运行只读知识预算预检；通过后才可生成候选、逐证据审核、发布 reviewed 知识并进入第 1 话受控试译。详细复现和边界见[开发记录](development.md#2026-11-22-k5-输入复核与当前阻塞)及[续接交接](2026-11-15-translation-workflow.md#2026-11-22-k5-输入复核与当前阻塞)。

## 2026-11-22 元数据翻译 M0–M4 基线与 M1 执行器

- `已实现` 从当前 verified AI book bundle 生成作品字段、章节标题和话标题的 source-bound metadata inventory；计划写在本地项目 `Workflow/Plans/`，create-only，不调用 Provider，不包含章节正文。
- `已验证` 当前试点 103 个已采集字段（作品 12、章 3、话 88）均有源值；103 `pending_translation`、0 `missing_source`。源版本绑定经当前 manifest/bundle 重验，计划 SHA 可重复生成。定向命令、结果和 M0 边界见[开发与验证](development.md#2026-11-22-元数据翻译-m0-来源盘点)。
- `部分实现` `metadata_translation.py` 与 `scripts/import_metadata_translation_candidate.py` 可将完整的外部译文映射导入为 source-bound、`review_pending` 候选；全字段覆盖、摘要绑定、create-only 和同内容幂等均有合成测试。`scripts/plan_metadata_translation_generation.py` 可重验当前来源并按调用方 tokenizer、预算及单价分批估算；新增 `scripts/generate_metadata_translation_candidate.py` 默认只输出摘要，显式 `--execute` 才按每次调用传入的 model ID 路由、检查现有 `source_text` 授权并生成 review-pending 候选。严格逐字段响应校验、零 SDK retry、source freshness 复核、create-only intent/checkpoint/receipt、相同 run 互斥与 checkpoint 恢复均有合成测试。没有新增持久化 metadata Translator role。模型/tokenizer/endpoint 匹配、价格准确性和服务端兼容性未验证；费用估算不是服务商硬性限额。详见[执行器验证](development.md#2026-11-22-元数据翻译-m1-provider-执行器合成验证)。
- `部分实现` `metadata_translation_review.py` 与 `scripts/review_metadata_translation_candidate.py` 提供 schema v2 逐字段人工语义检查和 source-bound 回执，规则版本为 `metadata-translation-semantic-v1`。模板固定检查原意保真、完整性、适用术语、中文自然度和本地化处置；结果由这些检查派生，失败/冲突拒绝，不确定或需要独立注释时升级，任何未批准项阻止报告批准。来源摘要仍会复核。reviewer ID 未认证，术语参考未绑定 reviewed knowledge snapshot；这不是 AI 审核、身份认证或真实样本质量验收。schema v1 文件保留原样，当前 finalize 不接受旧模板。M2 仍需获准样本校准。
- `部分实现` 新增 `metadata_translation_publication.py` 和 `scripts/publish_metadata_translation.py`，仅在 M2 完整批准且 candidate/current catalog/manifest 摘要一致时，在计划所属项目已存在的 `Metadata/` create-only 写入双语 artifact。全计划字段保持原序；已批译文与 `missing_source` 状态分开表示；artifact 绑定 plan/candidate/review/rubric/source hashes。`Metadata/` 是[来源发布方案](../../source-ingestion-and-publication-plan.md#目标目录与版本约束)既有默认目录，本地试点该目录存在；本轮未读取目录内容或写真实试点 artifact。验证见[开发记录](development.md#2026-11-22-元数据翻译-m3-本地批准-artifact)。
- `部分实现` M4 增加 metadata-aware EPUB 入口：只消费 approved work/episode titles，先验证 M3 artifact 的原批准 lineage，再逐字段重验当前来源；只要本次使用的 source text/hash 不变，无关字段或 manifest 变化不会误使该译名 stale。变更/移除的选中字段拒绝构建。临时 EPUB catalog 不覆盖原文件；译文 Markdown 的来源标题 H1 经校验后，仅在 Pandoc 临时章节快照中替换成批准译名，原文件不变。`build.json` 同时绑定批准 snapshot、当前 source snapshot 和所用字段 version/hash，并分别记录原 Markdown 与 Pandoc 输入的哈希/字节数；要求 work ID、target locale 匹配，作者/identifier 等结构字段保持输入值。字段级 freshness 目前仅供 EPUB consumer 使用；M1/M2/M3 生成与写入仍要求全计划来源 freshness。验证见[开发记录](development.md#2026-11-22-元数据翻译-m4-freshness-与-epub-消费)。未接入 Notion/UI，也未使用真实试点 artifact/译文构建。
- `未验证` 本轮未运行真实 103 字段 Provider 生成；metadata 专属长期 role 映射、当前 route/allowlist/凭据、试点适配 tokenizer/context/template 和实际费用仍待配置所有者核验。根 `.env` 存在但未读取；本轮所查 Process/User/Machine 变量均未设置，API pool profile 与 Credential Manager 未检查，因此不能推断当前 route。未调用外部服务、未读或改试点 candidate/review/Metadata 内容。前记/后记/作者的话没有独立来源字段，未纳入 103 项。Notion/UI 消费与真实语义质量验收仍未完成。

## 2026-11-22 提交与 PR 状态

- `已验证` `e1e3a72`（审核路由、章节知识与 metadata-aware EPUB 输入修复）和 `f0a4829`（最终审计记录）以及此前的 M0–M4、Windows 路径和交付记录提交已推送到 `codex/translation-workflow-audit-20261117` 与 PR #71；提交及验证时间线见[开发与验证](development.md#2026-11-22-提交-e1e3a72-与-pr-复核)。
- `已验证` hosted run `44975447891` 对 `e1e3a72`、run `44975913978` 对 `f0a4829` 的 Ubuntu/Windows Python 3.14 jobs 均通过；PR #71 当前为 `OPEN`、`MERGEABLE`、`CLEAN`，但没有正式 review approval，因此未合并。
- 唯一未跟踪文件是受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json`，保持未读、未改、未暂存和未提交。

## 2026-11-21 当前工作树综合自检

- `已验证` 起始 HEAD 为 `b0a4f3d24fc5809e133a824ff81d03d7ea773a82`。该工作树的完整非 E2E 回归为 816 项运行、5 项因 Windows 能力跳过、0 失败；loopback mock E2E 为 7 项通过。依赖、静态检查及扫描范围见[当前工作树综合自检](development.md#2026-11-21-当前工作树综合自检)。
- `部分实现` 只读安全扫描未报告发现，但范围不包含项目数据、凭据配置或运行中部署；它不是生产环境安全认证。
- `未验证` 当前试点没有 reviewed 全书知识、正式翻译 run 或译文。真实 Provider 路由/预算、语义质量、人工验收与线上部署仍缺少验证证据；项目交付形态仍是本地 Python CLI。

## 2026-11-21 K5 全书知识抽取预检

- `已实现` `scripts/plan_knowledge_extraction.py` 提供无 Provider、无 key、无文件写入的全书知识抽取预检；它重载并验证当前 AI book bundle，复用抽取器的段落编号、prompt、tokenizer 计数和分批器，给出内容无关的调用预算摘要。
- `已验证` 27 项预检/batching/book-bundle 回归及 41 项知识抽取回归通过；合成 bundle 真实经过 loader。报告确认 `provider_calls_made=0`、`files_written=0`、`source_text_included=false`，并拒绝错误来源摘要、超限输入、无效覆盖和缺少 synthesis call 预留。
- `部分实现` 模型 ID 和 tokenizer/context 参数由运行者声明，尚未证明彼此匹配或端点模板兼容；综合调用实际次数可能高于下限，价格未配置则无法估算。预检不生成真实候选或审核语义。

## 2026-11-21 K5 全书知识候选语义审核

- `已实现` `scripts/review_knowledge_candidates.py` 会重新验证当前 verified AI bundle、章节 map、候选哈希和逐段 evidence；审核决定只能是 `approved`、`rejected` 或 `escalated`，且必须覆盖所有候选；理由拒绝短证据整段复现及连续 16 个以上字母/数字字符的归一化原文片段。此文本启发式不能阻止语义改写泄漏。
- `已实现` 默认模式不加载配置、不读 key、不联网、不写文件；显式 `--execute` 才使用 `PROOFREAD_MODEL` 并检查 `source_text`/`book_knowledge` 授权。批次 checkpoint 和最终报告绑定当前候选、bundle、模型/tokenizer 和预算，支持中断后复用。
- `已实现` 复用最终报告时与当前批次 checkpoint 逐项交叉核验，验证输入摘要/token 预算和决定一致；报告被改写或 checkpoint 缺失/不匹配时失败关闭。
- `已实现` 报告不会自动转成 reviewed glossary/summary；有拒绝或升级项时要求解决，全部批准也不替代现有 `apply_knowledge_review.py`、`story_summary_review.py` 的发布门禁。
- `已验证` 审核入口、book-bundle 与 reviewed 发布器相关回归 73 项通过，含格式变化/长片段原文引文拒绝和改写报告后拒绝复用用例；完整非 E2E 与 loopback mock E2E 最新结果见[当前工作树综合自检](development.md#2026-11-21-当前工作树综合自检)。未对试点书或真实 Provider 执行语义审核。候选完整性、独立审核者身份、整书遗漏和语义质量仍未由该工具证明。

## 2026-11-21 持续集成基线

- `已实现` `.github/workflows/tests.yml` 为 push、pull request 与手动触发建立 Ubuntu/Windows Python 3.14 测试矩阵；动作按提交 SHA 固定，权限仅为 `contents: read`。安装依赖后执行 `pip check`、稳定排序的非 E2E 单测入口和仓库 loopback mock E2E runner。
- `已实现` `scripts/run_unit_tests.py` 将非 E2E 测试集合固定为除 `test_e2e.py` 外所有 `test_*.py` 模块；真实集成 E2E 仍由 `tests/run_tests.py` 自行启动 mock server。
- `已验证` 当前工作树 Windows/Python 3.14.7 非 E2E 回归 816 项运行、5 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过。具体最新检查结果见[综合自检](development.md#2026-11-21-当前工作树综合自检)。K5 知识来源/bundle 门禁、本轮预检和候选审核分别见[开发与验证](development.md#2026-11-21-k5-全书知识-bundle-绑定与审核入口)、[全书知识抽取预检](development.md#2026-11-21-k5-全书知识抽取预检)及[全书知识候选语义审核](development.md#2026-11-21-k5-全书知识候选语义审核)；I4 扫描回归历史见[开发记录](development.md#2026-11-21-i4-k4-已发布译文新鲜度审计)。
- `已验证` hosted run `44853150345` 对代码提交 `f6131b34396feec9d5f7145d0ace8b8a513c18d6` 的 Ubuntu/Windows Python 3.14 jobs 均通过依赖检查、非 E2E 单测和 loopback mock E2E；新 K5 审阅入口已包含在该验证中。此前 hosted run 的失败定位与修复见[开发与验证](development.md#持续集成)。
- `已验证` hosted run `44843028671` 对当前文档提交 `d569d3cecc4a4b249d1040f7c79d3a226019e9c1` 的 Ubuntu/Windows Python 3.14 jobs 均通过；该文档提交未改代码，前一实现提交 `180afdcb5f0f0b9f353819cf5ef57e445b412179` 的 CI 也通过。CI 细节见[开发与验证](development.md#持续集成)；CodeRabbit 为 `SKIPPED`。
- `未验证` 依赖仍未锁版本；该矩阵不代表其他 Python 版本/操作系统支持，也不验证真实 Provider、语义质量、K5 人审或部署。
- CI 实现、历史失败定位和复现命令见[开发与验证](development.md#持续集成)。

## 2026-11-21 K5 全书知识运行时绑定

- `已实现` glossary AI 来源与 archive normalized 来源采用分离的原始字节/规范化文本哈希核验；全书发布要求完整 AI 章节 map 与 bundle identity，严格 RAG 再核验当前映射和 bundle，Kakuyomu 项目入口传入从已验证 bundle loader 得到的身份。
- `已实现` 全书审核 CLI 从当前 catalog、checkpoint、bundle-set、AI/人读版根重载并验证 bundle，再派生来源 map 与 expected identity；CLI 不让调用者自行声明“已验证”map。
- `已验证` 相关定向回归 240 项通过；完整非 E2E 798 项运行、5 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过（219.369 秒）。首轮 mock E2E 找到过时的合成 glossary fixture 缺字段，按当前 schema 补齐后复跑通过。
- `部分实现` 只实现候选发布与运行时来源门禁，不会生成/语义审核全书知识。回执未签名；当前试点仍无 reviewed 全书知识、run、真实译文或真实 Provider 记录。下一步按[路线图 K5](roadmap.md#2026-11-21-k5-结构审阅后续状态)继续。

## 2026-11-21 K3 正式润色失败门禁

- `已验证` 正式项目的润色阶段返回不可读响应时会阻断章节事务：不写出译文、不更新 TM，且 StageReport 将失败归属到 `polishing`。此行为有新增 `run_chapter` 集成回归覆盖。
- `部分实现` 该门禁只验证结构化响应和阶段/事务状态，不判断译文是否达到语义上的“信、达、雅”；独立语义质量阈值仍需经人工定义和验收。
- 详细测试命令、计数与边界见[开发与验证](development.md#2026-11-21-k3-正式润色失败事务门禁)。

## 2026-11-21 I4 已发布译文新鲜度审计

- `已实现` I4 freshness snapshot 新增 `published_translations` consumer：依据当前版本化话目映射，扫描对应输出根下的 K4 runs，校验历史来源 artifact、审核快照、发布回执及可见译文字节；仅当输出与有效发布证据一致时标为 `verified`，来源版本变化标为 `stale`，缺失或无有效回执按具体情况标为 `unindexed`/`unverified`/`invalid`/`mismatch`。
- `已实现` 审计还递归发现当前映射外残留的 Markdown 输出并标为 `unindexed`，熟肉根内符号链接为 `invalid`；遍历最多处理 100,000 个目录项，不跟随链接或读取正文，扫描受限时标为 `unverified`。
- `已实现` `scripts/snapshot_downstream_freshness.py --runs-root ... --project ...` 可显式请求该审计；Kakuyomu 编排和项目采集在有完整当前 AI 话目映射时自动纳入 run/output 状态。AI edition index 不是 `verified` 时，译文新鲜度会在快照构建阶段降为 `stale` 或 `unverified`，并与最终 consumer 摘要一起计算摘要。
- `已验证` 最新完整非 E2E 回归 792 项运行、787 项通过、5 项 Windows 能力跳过、0 项失败；loopback mock E2E 7 项通过（210.577 秒）。新增回归覆盖嵌套未映射 Markdown、扫描上限、符号链接拒绝和目录枚举失败；普通权限/管理员安全路径结果和用户另行报告的历史结果分别见[开发记录](development.md#2026-11-21-i4-k4-已发布译文新鲜度审计)。
- `部分实现` 本审计只读且只核验已有 K4 证据和当前可见输出，不修复或重译 stale 译文，不写回 TM/知识库，也不替代正式运行时门禁。当前 AI 映射不可用时，若项目采集检测到非空 run 根或译文文件，会记录聚合 `current_mapping_unavailable` 的 `stale`/`unverified` finding，不声称逐话已核验；两根均为空时不生成 consumer。显式快照 CLI 的 `--runs-root` 仍要求可加载当前项目映射。
- `未验证` 当前试点已有 AI 结构审阅与匹配计划回执，覆盖 88 话映射、来源 lineage、AI/人读文件字节和清洗 profile；这不等于语义内容或阅读器视觉验收。当前仍无 reviewed 全书知识、翻译 run 或译文，也未连接真实 Provider；此功能不构成部署验收。
- 详情和当前工作树证据见[开发与验证](development.md#2026-11-21-i4-k4-已发布译文新鲜度审计)。

## 2026-11-21 K5 门禁复核

- `已验证` 当前只读预检仍返回 `ready_for_review`、88/88 来源有效、0 issue/目标冲突/网络请求/Provider 调用/文件写入，`source_text_included=false`；摘要与计划绑定值一致。
- `已验证` 当前 raw/AI/人类版 88 话经 `validate_source_editions.py` 字节与 lineage 校验通过；用户指定的 `book-ai.json` 与其 bundle-set 经正式 loader 验证通过，摘要及范围见[开发与验证](development.md#2026-11-21-k5-只读门禁复核)。
- `已实现` `scripts/create_verified_translation_plan_review.py` 只在全量双版本 validator 返回 `verified` 且话数/AI 与人读索引摘要均匹配当前计划时，才 create-only 生成结构审阅；三类决定限于映射、来源 lineage、文件字节和清洗 profile，不调用模型/API。
- `已验证` Codex AI 依据当次 88 话计划预检、raw/AI/人读版全量重算及 HTML archive replay，创建独立结构审阅，mapping/AI edition/human edition 各 88 项 `pass`、0 issue；审批 CLI 创建并复核 schema v2 回执，绑定计划 SHA `63b286ca...` 和 review SHA `92a37df0...`。原始 264 项 pending 模板保留不变。
- `部分实现` 结构审阅明确不证明逐段语义保真、第三方阅读器视觉呈现或平台公开目录以外的作品完整性。`Workflow/Runs/` 与 `Knowledge/STORY_SUMMARY_reviewed.json` 仍不存在；没有翻译 run 或译文。
- `用户报告` 部分单话与合集抽样未发现明显问题；该局部结果单独记录，不作为本次 88 话全量结构审阅的证据。抽样详情见[开发与验证](development.md#2026-11-21-用户报告的原文抽样核实)。
- `未验证` reviewed 全书知识、真实 Provider 路由/授权/预算、译文语义质量、阅读器视觉效果和部署仍未验证；创建审批回执没有触发翻译。具体命令、摘要与边界见[开发与验证](development.md#2026-11-21-k5-codex-ai-结构审阅与计划审批)。

## 2026-11-21 PR #71 自检与恢复修复

- `已实现` 非正式 pipeline 校验章节映射目标，阻止绕过审核写入正式发布目录；正式 Kakuyomu 新 run 忽略没有本次 Drafts 输出对应的孤立 TM 键，让新逐章事务提交译文及候选记忆；失败后恢复会把 `recovered` 结果补入阶段报告；create-only JSON 写入先完整落盘再原子发布。
- `已验证` 新增及扩展六项回归覆盖目标路径、孤立 TM、知识预检、阶段恢复记录幂等和原子 JSON 写入。定向 181 项通过；全量非 E2E 776 项运行、772 项通过、4 项 Windows 能力跳过；loopback mock E2E 7 项通过、402.149 秒、退出码 0。没有连接真实 Provider。
- `部分实现` `Knowledge/translation_memory.json` 仍是共享可写候选存储。新事务成功时可能替换没有当前 Drafts 输出对应的旧词对；TM 无版本历史且未实现多写入者协调。已审核快照仍是正式默认检索来源。
- `未验证` 试点 88 话映射/双版本验收、匹配计划回执、reviewed 全书知识、真实 Provider/译文质量和部署仍未完成；依赖仍未锁定，也没有 UI、容器或云部署清单。当前 hosted CI 基线见本页首节。实施和审查项归类见[开发与验证](development.md#2026-11-21-pr-71-安全与恢复缺陷修复)。

## 2026-11-21 PR #71 批量发布 bundle 校验优化

- `已实现` 批量审核/发布在首个有效发布输入时验证整书 AI bundle 一次，批次结束、run 状态协调前再校验一次；episode 级 AI 索引和来源仍逐话核验。单话发布保持原有逐次完整 bundle 校验。大 bundle 仍使用独立 512 MiB 聚合上限，不受 16 MiB run manifest 上限影响。
- `已验证` 16 MiB 以上 bundle 回归确认批次中重复输入只触发一次完整 bundle 校验，批尾再次校验可拒绝改写；翻译审核、审核状态、Kakuyomu 编排和流水线契约 271 项通过。完整非 E2E 772 项运行、768 项通过、4 项 Windows 能力跳过、0 失败；loopback mock E2E 7 项通过（367.555 秒，退出码 0）。详情见[开发与验证](development.md#2026-11-21-pr-71-批量发布-bundle-校验优化)。
- `未验证` 此优化未连接真实 Provider，也未做 88 话真实 run 性能基准；对真实书籍的 wall-clock 提升量尚无测量。K5 人工映射/双版本审阅、匹配审批和 reviewed 全书知识仍是正式翻译前置项。

## 2026-11-20 PR #71 审查跟进

- `已实现` 对终审决定链与人工仲裁增加摘要绑定、追加前链校验和并发快照一致性保护；对 AI 返工在锁内读取改用内部无锁 helper，避免文件锁重入。历史发布复用按话目来源身份校验，不要求旧发布绑定当前整本索引摘要。正式 Kakuyomu run 强制要求 reviewed glossary；配置了 API 池回退时预检不要求不可达的 Gemini 路由。
- `已验证` 依赖更新后完整非 E2E 回归 772 项运行、768 项通过、4 项 Windows 能力跳过、0 失败；普通权限安全路径模块 11 项运行、7 项通过、4 项跳过（3 项符号链接缺少权限、1 项 FIFO 不受 Windows 支持），管理员权限重跑 11 项运行、10 项通过、仅 FIFO 跳过且 3 项符号链接均通过；完整本机 mock E2E 7 项通过（368.550 秒，退出码 0）。`.venv` 的 `pip check` 无冲突，`pip-audit` 未报告已知漏洞；`compileall`、Markdown 本地链接目标及 `git diff --check` 通过。初次 E2E 暴露 reviewed glossary fixture 缺失，补齐合成审核 bundle 后复跑通过。详细环境差异见[开发与验证](development.md)。
- `未验证` 真实 Provider、译文语义质量、K5 全书人工映射/双版本审核和部署；截至本记录日期（2026-11-20），仓库尚无 CI。2026-11-21 已增加并验证 Ubuntu/Windows Python 3.14 hosted CI；依赖仍未锁定，也没有 UI、容器或云部署清单。完整边界及测试命令见[开发与验证](development.md#2026-11-20-pr-71-审查跟进与完整回归)。

## 2026-11-20 K4 AI 工作流 CLI 验证

- `已验证` 用户入口 `scripts/run_ai_translation_workflow.py` 的参数转发、配置/终审/返工静态预检、JSON 输出和预检拒绝路径均有 CLI 回归覆盖；另从此 CLI 入口以合成模型响应跑通 run 草稿的终审失败、定向返工、复审通过和 create-only 发布。
- `已验证` CLI 到审核发布合成集成及 I4 provenance/freshness 定向回归 40 项通过；完整非 E2E 764 项运行、760 项通过、4 项因 Windows symlink/FIFO 能力跳过，0 失败；本机 mock E2E 7 项通过（212.461 秒，退出码 0）。负向夹具输出不表示测试失败。
- `未验证` CLI 回归使用 mock，不证明 Provider 连通性、语义质量或部署状态；真实试点仍待 88 话人审、reviewed 全书知识及获准的 Provider 首话试译。
- 详情见[开发与验证](development.md#2026-11-20-k4-ai-workflow-cli-contract)。

## 2026-11-20 I4 TM lineage fail-closed

- `已实现` 带来源 manifest 的 TM provenance 若缺少 `source_version_id`，只读审计现标为 `unverified`，不再因来源与译文字节相同就报告完整版本验证。未配置 manifest 时的旧式 hash-only 兼容审计保持不变。
- `已验证` 36 项 freshness/provenance 定向回归、93 项采集/编排集成、完整非 E2E 760 项（756 通过、4 项 Windows 能力跳过）及本地 mock E2E 7 项（206.248 秒）通过。审计快照记录状态，不写回 TM 或译文。
- `部分实现` I4 仍未把 stale 状态自动传播写回 TM、译文、知识消费者，也不自动重建派生物；K5 计划映射/双版本人审及 reviewed 全书概要仍未完成。
- 详情见[开发记录](development.md#2026-11-20-i4-manifest-bound-tm-lineage)及[来源版本计划](../../source-ingestion-and-publication-plan.md#i4-manifest-bound-tm-lineage-2026-11-20)。

## 2026-11-20 K5 试点门禁复核

- `已验证` 当前试点计划 `Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-19.json` 为 `ready_for_review`，88 话、88 个来源有效、0 个 plan issue；摘要为 `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`。计划绑定 `source_catalog.raw-html-2026-11-17.json`，不应替换为摘要不同的 `source_catalog.discovered.json`；后者会触发 88 个 `stale_ai_edition_catalog`，属于输入不匹配，不是当前计划失效。
- `已验证` 使用计划绑定的 catalog、manifest、AI 输入根及译文根执行 `scripts/run_kakuyomu_workflow.py --plan-only`，返回同一计划摘要、88/88 来源有效、0 issue/目标冲突/网络请求/Provider 调用/文件写入，且 `source_text_included=false`。同一来源清单下 `scripts/validate_source_editions.py` 返回 `verified`、88 话；AI/人读版输出分别为 774,253/799,293 bytes。该验证证明版本与文件一致性，不证明语义保真或人工阅读质量。
- `部分实现` 当前人审模板与计划摘要、AI 索引和人读索引均匹配；`mapping_decision`、`ai_edition_decision`、`human_edition_decision` 各 88 项仍为 `pending`。`Workflow/Approvals/` 和 `Knowledge/STORY_SUMMARY_reviewed.json` 不存在，因此尚无匹配计划审批回执或 reviewed 全书概要；没有产生知识、译文或正式产物。
- `用户报告` 2026-11-21 人类版与 AI 版的部分单话文件及大合集抽样未发现明显问题；实际检查日期、样本清单和标准未知，不代表全量验收。目录与对象路径、复核边界见[开发与验证](development.md#2026-11-21-用户报告的原文抽样核实)。
- `未验证` 真实 Provider、模型路由/计费、译文质量和部署仍未验证。下一步先由有权限的人完成模板中的映射及双版本审核并生成匹配回执，再审核当前 bundle 绑定的全书知识；之后由凭据所有者核验端点、授权、模型路由和预算，执行获准单话试译及人工质量验收。用户已确认作品授权和职责所需数据类别，不应重复列为待确认项。
- 完整命令、摘要、索引绑定和验证边界见[开发与验证](development.md#2026-11-20-k5-试点门禁复核)及[当前交接](2026-11-15-translation-workflow.md)。

## 2026-11-20 K4 自动返工与复审

- `已实现` 新增 `scripts/run_ai_translation_workflow.py`，显式运行或恢复单话有限循环：双次终审、finding 定向返工、复审，直到通过发布或进入人工状态。不会在初译流水线中自动触发。
- `已实现` `ai_translation_rework.py` 将完整 source/candidate、阻断 findings 和命中的策略定义发送给 `PROOFREAD_MODEL`，最多 64,000 个合并字符，不发送 book knowledge；严格解析 JSON 后只替换目标译文段落，并复核候选字节、段落映射和现有日文引号契约。终审与返工路由必须是不同的规范化端点/模型身份。
- `已实现` 下一候选和内容无关 sidecar 分别 create-only 写入 `ReviewCandidates/<episode_id>/revision-NNNN.md` 与 `AIReworks/<episode_id>/revision-NNNN.json`。摘要绑定父决策/候选、来源、策略、报告、findings 与路由。重跑可复用既存候选；未配套生成记录的候选会标记 `reused_existing`，不伪称由本次模型生成。
- `已实现` 只有 `quality_failure` 的 `rework` 可自动修订；`rework_limit_reached` 必须先有人工 `increase_budget` 回执。`approve_current` 仍转入人工八项 checklist，不会由 AI 自动发布。预算回执成功结果包含 `new_max_rework_attempts`，供调用方核实获准的新预算并续跑。模型返回不合 schema、目标索引不完整、候选冲突、内容过长或授权/路由预检失败时，停止且不发布。
- `已实现` 单话 AI 终审、返工及总工作流共用 run 内 `AIWorkflowLocks/<sha256(episode_id)>.lock` 异步文件锁。同一事件循环的等待通过异步轮询让出执行权；跨进程使用操作系统文件锁。决策追加仍由独立话目锁保护，锁目录位于 `ReviewDecisions/` 外，不会因评估失败创建决策目录。
- `已实现` 终审每次结构化评估通过校验后，都会把只含规范化字段的 sidecar 原子 create-only 写入 `AIReviews/<episode_id>/`，并绑定 run、source、candidate、policy、reviewer route 和评估序号。重试先校验并复用已完成评估，只调用缺失的评估；报告与决策 schema 不变。
- `已验证` 新增两个终审恢复用例：第一份评估 sidecar 落盘后进程终止，恢复只请求第二次评估并完成发布；sidecar 身份篡改会在 Provider 调用前拒绝。原有返工/续审/发布、恢复和并发测试仍覆盖重复终审复用评估、并发只生成一份返工候选、跨进程互斥、锁恢复、快照写失败及发布过程两个认证进程终止点。终审与状态模块 106 项通过；当前工作树定向回归 269 项通过，完整非 E2E 动态发现 758 项运行、754 项通过、4 项 Windows symlink/FIFO 能力跳过；本地 loopback mock E2E 7 项通过（208.149 秒）。结构测试使用合成 assessor/generator，不调用真实 Provider 或试点正文；进程终止测试只证明指定用户态边界，不证明内核崩溃或断电持久性。完整复核命令见[开发记录](development.md#2026-11-20-当前工作树回归复核)。
- `部分实现` 定向修改依赖 reviewer findings 的完整性与准确度；代码只证明格式/版本绑定，不证明修订确实解决问题或保留所有语义。Provider 已返回但评估 sidecar 尚未原子落盘时终止，恢复仍可能重复该次请求及费用；返工候选也有对应的响应后落盘窗口。收益门仍为模型自报的定性 `none/low`，无默认质量 taxonomy 或语义阈值。
- `未验证` 真实 Provider、API profile/凭据、译文质量、试点 88 话审批和正式产物均未验证。本地应用是 CLI，无可部署服务。
- 详细契约、命令和验证见[翻译流程](../../translation-workflow.md#ai-终审与发布)、[逐次评估恢复记录](development.md#2026-11-20-k4-终审逐次评估持久化)和[返工续审记录](development.md#2026-11-20-k4-ai-返工续审工作流)。

## 2026-11-20 K4 AI 终审执行器

- `已实现` `scripts/review_translation_candidate.py` 显式运行一个话目的 AI 终审。它校验 run/source/candidate 与策略文件，要求原文和候选段落数对齐，默认最多发送 64,000 个合并字符且不截断；对同一候选顺序发起两次无会话的结构化评估。完整原文和候选会发送到配置的终审 Provider；代码不存储模型自由文本意见。
- `已实现` 仅当两次均通过三阶段、两次均报告 `none` 或 `low` 优化潜力、且两次均将八项检查全部判为 pass，决策 schema v4 才会记载两个最终门。AI 审核快照绑定决定和候选，并调用现有 create-only 发布器。任何失败均不发布；失败且预算尚余时返回 `rework`，冲突、不确定、终审门不满足或预算耗尽返回 `needs_human`。
- `已实现` 初审返工预算默认 2，可用 `--max-rework-attempts` 覆盖；续审须沿用决定链中预算，预算扩展须先追加人工仲裁回执。策略文件以原始字节摘要存入 `ReviewPolicies/`，新 code/门禁决定使用 schema v4；旧决策 schema 保持读取兼容。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translation_review tests.test_translation_review_state -q`：91 项通过，含双评估发布/恢复、报告篡改拒绝、失败原因摘要、失败不发布、意见冲突、收敛不足、零返工预算、重复 JSON 字段及草稿变更拒绝。当前完整非 E2E 回归 740 项运行、736 项通过、4 项 Windows symlink/FIFO 能力跳过；mock E2E 7 项通过（212.673 秒）。`py_compile`、CLI `--help`、本地文档链接目标和 `git diff --check` 均通过。审阅测试使用合成 run 与注入 assessor，未调用真实 Provider。
- `部分实现` `none/low` 是对“继续优化边际收益降低”的定性代理，模型自报八项检查不是语义正确性的证明；两次请求走相同 reviewer route，不能证明判断在统计或语义上独立。此记录形成时 `rework` 仅返回状态；自动续接行为见本页上方 2026-11-20 增量。
- `未验证` 本机 API profile/凭据、真实 Provider 行为、模型上下文容量、语义质量和项目试点。项目 88 话映射/双版本验收、匹配计划审批与 reviewed 全书知识仍未完成；没有运行真实项目文本或启动服务。详细实现与回滚边界见[开发记录](development.md#2026-11-20-k4-ai-终审执行器)。

## 2026-11-20 K4 人工仲裁与预算续接

- `已实现` 新决策链默认最多返工 2 次，可由 CLI 覆盖。耗尽后 `scripts/resolve_translation_review.py` 可创建明确的人工 `approve_current` 或严格增加返工预算；回执绑定当前失败决定和候选版本，不将失败 verdict 改成 AI 通过。
- `已实现` 人工放行只解锁 schema v3 checklist，仍须完成现有八项检查后才可发布。增加预算可从同一决策链追加一个版本，要求候选路径、父摘要、策略摘要及新预算全部匹配。
- `已实现` 决策 schema v2 显式记录分阶段 `issue_codes_by_stage`；可选 schema v1 策略登记表启用 schema v3 决策，并按内容 SHA-256 归档到 run，校验 code 定义和阶段归属。CLI 对阶段判定 JSON 拒绝重复字段和非有限数值。v1/v2 记录仍可读取；兼容 v2 输入不验证策略语义。
- `已验证` 策略绑定和 K4 审核定向回归 81 项通过；全量非 E2E 727 项运行、723 项通过、4 项 Windows symlink/FIFO 能力跳过；mock E2E 7 项通过（209.005 秒）。`py_compile`、CLI help、修改文档链接及 `git diff --check` 均通过。结果绑定当前混合工作树，详细范围见[开发与验证](development.md#2026-11-20-k4-策略文件绑定)。
- `部分实现` 当前只有由策略维护者提供的 code 登记表契约，没有项目默认质量 taxonomy、跨话目作用范围或豁免逻辑；相同 code 不会让其他话目自动豁免或跳过人工暂停。人工仲裁 reviewer 身份不认证；AI reviewer 执行器已实现合成路径，但真实 Provider/语义质量及客观收敛阈值仍未验证。
- `未验证` 本地 API 池、真实端点、试点 88 话映射/双版本审批、reviewed 全书知识、正式翻译 run 和 `熟肉` 产物均未在本次读取或执行。

## 2026-11-20 API 池 v2/v3 与可配置 embedding

- `已实现` API 池 schema v2 保存生成配置及可选的 Gemini/OpenAI-compatible embedding 配置；embedding Key 使用单独的 Windows Credential Manager 引用，授权类别限制为 `source_text`。含终审槽的新配置使用 schema v3，并沿用 v2 embedding 字段。
- `已实现` 交互向导支持独立启用 embedding，并要求确认接收方授权后才读取 Key。API 池 v1 可加载；只有用户明确确认后才备份并迁移到 v2。替换失败保留旧配置及旧凭据引用。
- `已实现` 新配置可选绑定 `FINAL_REVIEW_MODEL`；配置后使用 schema v3，校验终审与初译使用不同的规范化端点/模型身份，并要求终审接收方授权全部三类翻译数据。v1/v2 仍按原契约读取，v1 显式迁移仍生成 v2；运行时有意清除未配置的旧终审环境值。此项不发起审核，也不证明模型在语义上独立。
- `已实现` RAG、TM 写入和章节对齐共用 embedding 适配器；OpenAI-compatible 向量身份包含模型、Provider、端点摘要与维度。未知或不兼容向量保留但不参与检索。
- `已实现` `scripts/rebuild_tm_embeddings.py` 生成 source-verified 的新 TM 候选文件；原 TM 和 reviewed snapshot 不覆盖。现有逐对审核/发布流程可接收此候选，正式切换仍由操作者审查并设置 `TM_REVIEWED_PATH`。
- `已验证` API 池 v3 角色绑定定向回归 22 项通过；相关 API 池、pipeline 和 Kakuyomu 模块 176 项通过；完整非 E2E 回归 730 项运行、726 项通过、4 项 Windows symlink/FIFO 能力跳过；mock E2E 7 项通过（206.907 秒）。覆盖 v1/v2 兼容、v3 凭据摘要往返、授权类别、路由区分及旧环境变量清理；未访问真实 Provider。详见[开发记录](development.md#2026-11-20-api-池可选终审角色)。
- `已验证` 新增迁移/授权/凭据回滚、embedding 协议和 TM 候选隔离合成测试。完整非 E2E 回归 704 项运行、700 项通过、4 项因普通 Windows symlink/FIFO 能力跳过；mock E2E 7 项通过（239.655 秒）。详见[开发与验证](development.md#2026-11-20-api-池-v2-与可配置-embedding)。
- `未验证` 本机 API 池 profile 未读取，故其版本和迁移状态未知；真实端点兼容、计费、质量、实际授权与部署未验证。本机 TM 未重建或切换。试点 88 话映射/双版本审核、计划审批回执和 reviewed 全书知识仍是正式翻译前置条件；K4 人工仲裁和 AI 终审均只有合成路径验证。API 池配置本身不发起审核；显式 reviewer CLI 会使用 `FINAL_REVIEW_MODEL`，但真实端点尚未验收。

## 2026-11-20 Gemini embedding 与 TM 身份

> 阶段快照：以下是 API 池 embedding Provider 配置接入前的状态；当前配置/迁移事实见本页上方“API 池 v2 与可配置 embedding”。

- `已实现` RAG 和章节对齐现共用 `embedding_provider.py` 的 Gemini Embedding 2 调用和向量身份定义；TM 新向量保存 schema、Provider、协议、模型、task type 与维度。
- `已实现` TM 查询和章节语义回退排除没有身份或身份不匹配的向量。旧向量和审核数据被保留，尚未自动重建；对旧 reviewed TM 的影响是可能不再返回向量匹配。
- `已验证` 当前工作树非 E2E 682 项运行、678 项通过、4 项因普通 Windows 进程的 symlink/FIFO 能力跳过；本地 mock E2E 7 项通过（235.372 秒）；RAG/对齐/TM 审核定向集 64 项通过。命令、具体身份字段和验证边界见[开发与验证](development.md#2026-11-20-gemini-embedding-与-tm-向量身份)。
- `未验证` API 池 embedding 配置、版本化配置迁移、旧 TM 重嵌入、真实端点兼容/质量及部署。没有调用真实 Provider、网络服务或项目原文。

## 2026-11-19 当前工作树续验

- `已实现` 版本化空来源通过章节事务提交空产物和 provenance，支持一致性复核及正式 run 阶段记录；重试验证后跳过。
- `已实现` 新采集的原始 HTML 响应字符集已规范化并写入 episode metadata，沿 metadata parent 关系绑定到 HTML artifact；回放按 charset 解码，旧记录缺字段时兼容 UTF-8，原始响应 bytes 不变。
- `已实现` AI 索引验证会复核索引绑定的 catalog 当前字节摘要和完整 episode 映射；catalog 原路径内容变化、重排或删项会阻断使用。
- `已验证` 当前分支最近一次非 E2E 回归 666 项运行、662 项通过、4 项跳过：普通权限下 3 项符号链接用例因 `WinError 1314` 跳过、1 项 FIFO 用例因 Windows 能力限制跳过；另一次提升权限安全路径模块运行 11 项、10 项通过，3 个符号链接用例通过、1 项 FIFO 跳过。本次 mock E2E 7 项通过，201.455 秒；试点 HTML archive validator 另有 88/88、356 文件有效、`verified` 的只读结果。命令和证据范围见[开发与验证](development.md#2026-11-19-审核决定并发与人读版身份绑定修复)。
- `未验证` Shift_JIS 仅经合成 fixture 验证，未对站点做 live 请求；真实 Provider、译文质量、人工试点映射/双版验收及线上部署仍未验证。

## 2026-11-19 续跑与结构化审批回归

- `已实现` AI 版计划审批要求绑定已完成的映射/双版本结构化审阅摘要；续跑会从待翻译输入和 run manifest 中排除已核验发布的话目，同时保留对完整计划和整书知识覆盖的校验。
- `已验证` 相关 5 个测试模块 211 项通过；完整非 E2E 回归 645 项运行、641 项通过、4 项因 Windows 符号链接权限/FIFO 能力跳过；本地 mock E2E 7 项通过。准确命令和限制见[开发记录](development.md#2026-11-19-续跑恢复与审批发布复核)。
- `未验证` 当前 runner 无符号链接创建权限，故 3 项路径边界测试未执行；FIFO 测试在 Windows 平台不适用。此次验证不调用真实 Provider、不证明译文语义质量或部署可用性。
- `未验证` 试点新计划的 88 话/264 项结构化决定仍待人类审阅和批准；用户报告的人类版与 AI 版文件抽样核实已单独记录，不能替代全量映射、清洗文本或阅读体验验收。

## 2026-11-19 K4 决策链发布门禁（历史快照）

- `部分实现` `translation_review_state.py` 要求 `fidelity`、`fluency`、`style` 三阶段均明确通过；显式预算内失败进入返工，缺报、不确定、冲突或耗尽转人工。`record_translation_review_decision` 将 run/episode/source、候选修订、run-relative 路径、父摘要、策略摘要和状态绑定为 create-only 决策链；调用者必须提供审阅时的候选 SHA-256，写入按话目串行并以完整 JSON 原子创建。审核发布还会校验人读版索引中登记的 artifact ID、版本、归档路径和摘要与已验证清单一致。
- `已实现` 发布器消费决策链：链尾未通过不能发布；链尾通过后，schema v2 人工 checklist 和回执绑定最终候选路径、版本及决策摘要。返工候选位于 `ReviewCandidates/<episode_id>/`，原始草稿不变；发布与 run 状态复核均比较批准候选的实际字节。没有决策链的旧 schema v1 checklist 仍可走原人工审核路径。
- `已验证` `.venv\Scripts\python.exe -m unittest tests.test_translation_review_state tests.test_translation_review -q`：47 项合成测试通过，覆盖旧路径、直通和返工发布、绕过拒绝、篡改、排他写入与状态恢复。该结果不证明真实 Provider、语义判定或审核身份。
- `未验证` 终审 Provider/model、语义阈值、生产返工上限、冲突/耗尽时人工响应仍未确定；`needs_human` 目前硬停止，尚无同一 run 的人类仲裁回执/恢复入口，不能把旧 checklist 当作绕过。hash 不认证审核者或策略执行。当前仅为本地 CLI，没有部署服务。当前试点尚未生成 run/译文；计划模板 88 话、264 个决定仍为 pending，未创建计划回执或 reviewed 知识。
- `已验证` 门禁接入后完整非 E2E 回归 630 项运行，626 通过、4 项因 Windows FIFO/符号链接能力跳过、0 失败；mock E2E 7 项通过（418.613 秒）。这是合成验证，不证明真实 Provider、语义质量或审核身份。完整命令与边界见[开发记录](development.md#2026-11-19-k4-决策链接入审核发布门禁)。

## 2026-11-19 K3 阶段轨迹续接

- `部分实现` 正式项目的 `StageReports` 将校对、反思重译和润色分别保存为哈希化尝试列表，并在阶段异常时记录子阶段名称。仅校对回执中保留模型给出的严重度枚举；不存批注或正文。它仍是调用轨迹，不是“信、达、雅”独立审核报告、评分、终审或质量证明。
- `已验证` 本次定向回归覆盖三类子阶段的分离、重复校对/反思尝试、Provider 异常归属及轨迹不含原文/译文/批注；完整验证命令与结果见[开发与验证](development.md#2026-11-19-正式项目校对反思润色分项轨迹)。

## 2026-11-19 K5 试点计划续接

- `已验证` 当前无网络预览核对了 88/88 `RAWs_AI` 来源和计划字段，0 问题；检测到旧计划的 88 个 TM key 仍为 `kakuyomu:`，与当前 `source-edition:` 契约不匹配。来源版本、AI 索引/manifest 与其余映射字段一致。
- `已实现` 已在 `Workflow/Plans/` create-only 新建 schema v2 计划 `translation_plan_review_ai_raw_html_schema2_2026-11-19.json`，摘要 `63b286ca64e506e467239035c779f834acdc699c5765b4988e8b2088c013a329`；状态 `ready_for_review`，88/88 来源有效、0 问题。摘要由当前 `translation_plan_approval.load_translation_plan` 复核一致。
- `已实现` 新增内容无关的结构化审阅模板：`scripts/prepare_translation_plan_review.py` 绑定当前计划与人读 `SOURCE_MAP.json` 的摘要，逐话保留映射、AI/人读文件哈希及 `mapping`、`ai_edition`、`human_edition` 三项决定；审批 CLI 可用 `--review`/`--human-index` 将已全部通过的模板摘要写入 schema v2 回执。模板与回执均 create-only，模板不保存章节正文。
- `已验证` 合成测试覆盖 pending 拒绝、三项通过后 v2 回执、索引伪报哈希/章节变化拒绝和旧回执兼容；实际试点只读核对通过 88 个章节文件，已生成待审模板 `Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-19.human-review.json`。264 个逐话决定仍全部 pending，审批验证按预期拒绝；`Workflow/Approvals/` 当前目录不存在，未生成回执。仍需人工审阅 88 话映射及两种清洗版本。
- `已验证` 2026-11-19 重跑双版本 validator，88 话 `verified`；从 raw 重算出的 AI/人读字节数分别为 774,253/799,293，新计划绑定的 AI 索引摘要与当前索引一致。该结果证明版本、文件哈希和确定性清洗一致，不证明文本语义或阅读观感通过。
- `未验证` 新计划尚未人工批准；当前无匹配审批回执，Knowledge 目录无 reviewed 全书概要或术语表。AI/人读版本质量、Provider 端点兼容和真实单话翻译仍未验收。详情见[开发与验证](development.md#2026-11-19-试点计划映射续接核验)与[当前交接](2026-11-15-translation-workflow.md)。

## 2026-11-18 文档复核基线

- `已验证` 本次文档复核开始时，分支 `codex/translation-workflow-audit-20261117` 指向 `7ea8e1012878a7d9ea7ad8302b3666b5bf114115`；存在一个既有未跟踪 JSON 文件，未读取或修改其内容。本机项目虚拟环境 Python 为 3.14.7，`python -m pip check` 报告无已安装依赖冲突，且能找到 Pandoc 可执行文件。依赖未锁定；这些检查不证明全新安装、EPUB 渲染或生产部署可用。
- `部分实现` 路线图阶段 0–3 均有局部实现，阶段 4 有局部实现但未验收，阶段 5 仍为 `计划`；局部验证不等于阶段完成。当前代码具备版本化采集、双版本及三版合集、全书/单话知识候选及局部人工审核、翻译草稿、逐话审核和可恢复的批量发布；未审核 pipeline 必须显式声明 `compatibility_draft`，项目发布根仍有独立保护。当前工作树另有 OpenAI-compatible API 池向导、Windows Credential Manager 凭据保存、三个既有生成绑定和一次性授权备用路由的部分实现；仅合成验证，未测试真实端点。RAG/对齐共享 Gemini embedding 适配器但仍独立配置，旧 TM 向量尚未重建。入口契约与剩余工作见[兼容入口保护](development.md#2026-11-18-兼容入口正式目录保护)、[模型与 API 配置方案](model-provider-configuration-plan.md#2026-11-20-api-池配置)，整体门禁见[全书到单话工作流](../../end-to-end-workflow-target.md#当前输入输出与门禁)。
- `未验证` 本次未重新运行代码测试、采集、真实 Provider 或 Notion；未重新检查试点数据、人工验收正文与映射、模型质量、凭据状态和真实部署。历史的 88/88 公开目录及本地测试仅对其记录的时间、输入与环境有效；公开目录不包含私有或未公开内容。
- `部分实现` 审核回执绑定版本和内容，但 reviewer/独立性字段未认证；现有人工审核发布不等于 AI 独立终审或有限返工。TM 默认仅检索已配置且来源核验通过的审核快照，未配置时不检索候选；显式兼容开关是例外而非默认。来源更新的快照审计不自动完成全链路失效传播或重建。
- `部分实现` 截至 2026-11-19 的检查点，正式项目翻译在 `Workflow/Runs/<run_id>/StageReports/` 追加不含原文、译文和提示词的阶段哈希轨迹，记录阶段状态、输入/输出摘要、模型标识、失败类型及重复尝试。2026-11-26 增量另加入有限 D1 状态/请求数/时延/token 观测；这些报告仍不等同于“信、达、雅”独立审核、语义评分、账单或终审结论。
- 引用会话：本次通过 `read_thread` 读取三条用户引用会话的近期内容；部分较早分页和过长响应未完整审阅，不推断不可见历史。会话用于识别用户目标及决策，代码和带范围的验证记录用于核对实现。

> 当前汇总（2026-11-17 原始 HTML 全量刷新后）：来源 manifest 356/356、合并 edition manifest 532/532；HTML 回放验证器对 88/88 个最新页面响应按 parser v4 重放出与当前 `raw_source` 一致的正文哈希，双版本 validator 也对同一批 raw source 返回 `verified`。默认翻译输入是从 `RAWs_AI` 直接读取的 `ai-efficient-v1`；`SourceArchive` 只保留版本归档和来源校验数据。当前映射计划为 `ready_for_review`、88/88 来源有效、0 问题；映射/清洗人工验收和真实翻译尚未完成。下方较早的日期记录保留其检查时的数字，不代表刷新后的当前计数。

> 2026-11-18 单话知识候选阶段检查点：抽取器新增互斥 `--chapter-position N`，从当前 verified AI bundle 只读取指定话，并按来源版本隔离保存带段落证据的知识草稿；复用 tokenizer/context/call 预算和 Provider 授权门禁。该检查点的抽取器单测 37 项通过、非 E2E 回归 542 项通过、4 项因 Windows 能力跳过。当时尚无审核/发布接口，翻译管线未消费这些候选；后续审核和上下文接入见下文。该检查点未重跑长时 mock E2E，也未调用真实 Provider。

> 2026-11-18 单话知识审核与上下文接入已完成本地实现：复用现有概要/术语回执发布器；Kakuyomu 翻译前预检所有待翻译非空章节的 approved 单话概要，按位置、当前来源/AI 输入哈希及同次整书 bundle 身份核验。每章上下文注入单话概要，局部术语表可选；局部/全局同词或别名译名冲突会阻断，逐章构建上下文时再次复核。跨模块定向回归 197 项、全量非 E2E 回归 551 项通过（4 项 Windows 能力跳过），mock E2E 7 项通过，详见[开发与验证](development.md#2026-11-18-最终续接验证)。未调用真实 Provider，试点 88 话仍未生成或批准知识。

> 2026-11-18 全书跨批候选综合：`scripts/auto_extract_knowledge.py --full-book` 在分批提取后，现按 tokenizer/context 预算对候选做分层 Provider 综合；综合请求只接收结构化候选，并要求 `source_text` 与 `book_knowledge` 均获授权。批次候选、每轮 lineage、token 预算和最终段落证据写入 provenance，由概要审核器复核。定向回归 63 项通过；此后的全量非 E2E 回归 551 项通过、4 项因 Windows 能力跳过，mock E2E 7 项通过。真实 Provider、目标 tokenizer/template 匹配、候选语义质量及人工审核仍未验证。该能力不等于已生成或批准本书知识草稿；详见[开发与验证](development.md#2026-11-18-全书跨批候选综合)及[最终续接验证](development.md#2026-11-18-最终续接验证)。

> 2026-11-17 默认项目知识门禁：`pipeline.py --project` 现要求来源版本有效的 `Knowledge/Glossary_reviewed.json`，与 reviewed 全书概要门禁并列。当前试点知识目录只有旧式 `Glossary.json`，尚无 reviewed glossary bundle；默认项目模式会在 RAG 初始化时失败关闭，不读取旧表。显式 JSON 配置保持调用者选择的兼容行为。合成回归 194 项通过；未读取术语正文或调用 Provider。详见[开发与验证](development.md#2026-11-17-项目模式已审核术语表门禁)。

> 2026-11-17 AI/人读清洗结果可重复验证：新增 `scripts/validate_source_editions.py`，对当前 catalog 的 88 话重读 manifest 绑定 raw 字节，分别重跑 AI 与人读清洗 profile，并逐话比较索引、不可变归档和镜像。当前结果 `verified`，输入 793,183 bytes、AI 输出 774,253 bytes、人读输出 799,293 bytes；没有输出正文或写入书籍数据。19 项双版本定向单测通过。该项证明当前文件与代码 profile 一致，不代替人工章节/语义/阅读器验收；详见[开发与验证](development.md#2026-11-17-ai-与人读版清洗产物可重复验证)。

> 2026-11-17 Kakuyomu 追加无变化复查：真实主页目录复查仍为 88 话；追加模式发现/完成 88 话、追加 0、复用 88、待处理 0，因此没有 episode 正文请求。本次只验证目录未新增时的真实路径，新增话正文抓取仍未 live 验证。安全刷新后 AI/人读索引各更新 1 个、章节 Markdown 未改写；基础 manifest 268/268 校验通过。默认参数 `--plan-only` 再次验证 `RAWs_AI` 索引对应的 `ai-efficient-v1` 版本，88/88 归档来源有效、0 问题、0 Provider/网络请求。TM 下游快照记录 19 条未索引；已审核全书概要缺失。定向采集/清洗/快照回归 56 项通过。详见[开发与验证](development.md#2026-11-17-kakuyomu-追加无变化复查与-ai-默认输入)。

> 2026-11-17 试点路径与产物复核：`workflow_paths.json` 指向的括号版外部 `生肉`/`熟肉` 目录均存在；人读版 `SOURCE_MAP.json` 加 3 个章节目录，话数为 30/40/18，共 88；AI 根有 88 个单话 Markdown，译文根为空。原始与双版本 manifest 分别通过 268/268、444/444 文件校验。当前默认 AI `--plan-only` 返回 `ready_for_review`、88/88 来源有效、0 问题且未输出正文。映射及格式仍待人工验收，未生成审批回执或译文；详见[开发与验证](development.md#2026-11-17-试点数据落点与目录复核)。

> 2026-11-16 只读复核快照：该快照记录的 `main` HEAD 为 `e2fe611`（PR #70），当时工作区干净；目录差异、纯追加、显式刷新和来源新鲜度门禁已合入该基线。Python 3.14.7 的 `pip check` 通过；试点 manifest 268/268 文件哈希通过，已有 catalog 的只读计划预览返回 `ready_for_review`，未输出正文。这些检查不证明映射已人工批准、正文格式完整或真实翻译质量。历史测试和真实刷新结果保留各自的基线及范围，未在本次续接重跑。本次续接开始时 HEAD 仍为 `e2fe611`，但 `docs/development.md`、`docs/project-status.md`、`docs/roadmap.md` 与 `docs/source-ingestion-and-publication-plan.md` 已有未提交改动，均予以保留并在其上更新。两条引用会话已在本任务较早阶段通过 `read_thread` 读取；本续接以项目代码和文档核对具体实施状态。

> 2026-11-16 Kakuyomu 显式正文刷新：在纯追加续采能力上增加按显式命令重抓完整目录正文、比较正文 SHA-256 和保留不可变 raw 历史版本。真实试点刷新重取 88/88 话，0 话变化；刷新后 manifest 268/268 文件哈希通过，计划预览 88 项、0 问题。旧 schema v1 基线不含章节分组，因此本次未验证旧/新分组相同。定向回归 109 项通过，`py_compile`、CLI `--help`、`git diff --check` 和 147 个本地 Markdown 链接目标检查通过。刷新只报告变化与下游复核提示，不会自动传播译文/概要/知识过期状态。详情见[开发与验证](development.md#2026-11-16-kakuyomu-显式正文全量刷新)。

> 2026-11-17 全书知识预读增量：显式全书抽取现依本地 tokenizer JSON 和调用者提供的模型 context/output/safety/message 预算按段落串行分批；所有配置段落恰好覆盖一次，每批最多 500 段、最多 100 次 Provider 请求。来源超限、单段超预算、响应无效、结论引用无效或中途 Provider 失败时不写草稿。批次摘要按来源顺序合并为带段落来源指针的候选集合，未做跨批模型综合。概要审核保留并校验批次预算与结论证据。定向 75 项通过、依赖检查通过；未调用真实 Provider，模型 tokenizer、服务端 chat template、context 参数与输出参数尚未验收。详见[开发与验证](development.md#2026-11-17-token预算分批全书知识预读)。

> 2026-11-17 原文双版本清洗与翻译接入：试点采集版本归档位于 `projects/祝福のネトラレラ/SourceArchive/`，AI 版位于 `projects/祝福のネトラレラ/RAWs_AI/`；用户指定外部 `D:\OWN\Programming\AI\TranslatorAI\祝福のネトラレラ(祝福的寝取系女主)\生肉` 专用于人读版，同书外部 `熟肉` 是译文根。两版都从采集器产出的同一份 88 话原文派生，只在清洗规则上按 AI 识别效率或人类阅读体验分别选择；不是不同来源或彼此复制。两版均为 88 话/3 组；人读版 88 个 Markdown + `SOURCE_MAP.json`，AI 版 88 个 Markdown + `catalog.json`。`source_manifest.json` 保留 268/268 采集 artifact；独立 `source_editions_manifest.json` 合并来源与 176 个派生版本，444/444 文件校验通过。88/88 人读版镜像与版本归档 SHA-256 匹配。Kakuyomu 编排器在完整采集后自动运行双版本清洗，默认从 `RAWs_AI` 读取 AI 清洗正文；章节映射的 `source_input_file`/`source_sha256` 指向并校验该正文，`raw_file`/`source_version_id` 只用于 `SourceArchive` 中的来源归档、版本 lineage 与溯源核验。`SourceArchive` 保存不可变归档内容及其清单/元数据，不作为 AI 正文读取源。AI 来源缺失、过期或目录缺项时停止，不改读归档文件或人读版。通用 `pipeline.py --project` 模式也默认直接从 `RAWs_AI` 读取 AI 版。试点 `workflow_paths.json` 保留外部 `熟肉` 译文根，并新增用户指定外部 `生肉` 人读根；不会改变 AI 默认输入。Kakuyomu 只有显式 `--source-edition normalized_source` 才改用采集版本；通用项目模式没有 AI 版时明确失败，旧目录必须由显式 JSON 配置指定。本轮路径实现与验证见[开发与验证](development.md#2026-11-17-raws-ai-作为默认翻译输入)。人读版观感与逐段保真、目录映射仍待人工验收；未调用真实 Provider、未生成试点译文。详见[双版本清洗实施](../../source-ingestion-and-publication-plan.md#2026-11-17-双版本清洗实施)。

> 2026-11-17 独立 Kakuyomu 采集新鲜度留档：`scripts/ingest_kakuyomu_pages.py --project <项目名>` 现可在明确项目边界下运行。它要求输入/输出根均为该项目 `SourceArchive/`，采集后同步来源历史到 `source_editions_manifest.json`，追加包含 AI 索引状态的只读快照；旧清洗文件和索引不被重写，索引过期时默认翻译入口仍会失败关闭。此模式不执行双版本清洗；完整采集到 AI 默认输入仍使用 `scripts/run_kakuyomu_workflow.py`。合成定向验证：来源清单 14 项、Kakuyomu 页面/CLI 33 项通过；不代表当前真实书籍目录被写入或刷新。详见[开发与验证](development.md#2026-11-17-独立-kakuyomu-采集的项目新鲜度留档)。

> 2026-11-17 试点 Provider 配置：忽略的根 `.env` 已为《祝福のネトラレラ》选择 JOJO `gpt-6-Luna` 作为三阶段主模型、JYQF `deepseek-v4.1-flash` 作为显式备用，并仅列出两方职责所需的三类翻译数据授权。配置不含凭据；Process/User/Machine 未设置 JOJO/JYQF key 或 endpoint，未调用服务。真实端点兼容、账号、账单与模型表现仍未验证；计划审批和 reviewed 全书概要门禁仍有效。

> 2026-11-16 I4 来源新鲜度审计补强（前一检查点）：TM、知识 provenance 和概要发布/运行时加载现在核对最新 normalized artifact 的 raw 父版本是否仍为 manifest 当前 raw 版本；raw 已更新但 normalized 尚未重建时报告 `stale`，父 lineage 或文件哈希无效时拒绝。该检查点 14 个相关测试模块共 295 项通过；后续当前工作集验证见下项。此项只读发现不自动重建派生物或持久化过期状态，详情见[开发与验证](development.md#2026-11-16-原文版本新鲜度审计补强)。

> 2026-11-16 合并前实现工作集验证：目录 catalog schema v2/v3 保存章节分组与主页作品元数据；离线差异工具可比较快照并导出新增/更新话目；采集器增加验证旧快照前缀的纯追加续采和显式全目录正文刷新，raw 变更会追加不可变版本。I4 将 normalized→raw 当前版本检查接入映射、翻译运行、章节对齐、知识发布、审计和 EPUB 候选入口。基于当时 `main` `a3813c3` 的工作集，22 个非 E2E 测试模块 410 项通过 406、跳过 4、失败 0；管理员路径安全复跑 11 项通过 10、跳过 1；mock E2E 7 项通过（214.086 秒）。相关实现现已合入 `e2fe611`；这些是历史测试，不是本轮重新运行的结果。详细命令和限制见[开发与验证](development.md#2026-11-16-当前实现工作集回归)。该状态不表示真实目录增量、真实 Provider 翻译、Notion、部署或人工格式验收已完成。

> 2026-11-16 Kakuyomu 纯追加增量采集（前一检查点）：在已有未提交工作基础上新增 catalog append-only 兼容检查、完整旧 checkpoint/raw 版本复核及纯追加续跑路径。增量模式会保留旧话 ID/顺序/标题/URL 与既有章节归属，只从旧目录末尾请求新增 episode，并创建新的完整 checkpoint；同一目录版本可从暂停点续跑。该阶段定向合成回归 105 项通过，`py_compile` 与 CLI `--help` 通过，本次未请求真实 Kakuyomu 页面或改写外部书籍数据。它本身不检测正文变更；后续阶段已实现显式正文刷新。原始 HTML、下游概要/知识失效传播、AI/人类双版本、人工格式验收及真实翻译仍未完成。详见[开发与验证](development.md#2026-11-16-kakuyomu-纯追加增量采集正文刷新前一阶段)。

> 2026-11-16 Kakuyomu 元数据版本归档与实时采集复核（正文刷新前的历史检查点）：`main` HEAD `a3813c3`；当时已有未提交文档、代码和测试改动并予以保留，随后继续增加来源 manifest 归档逻辑、回归测试和文档。该检查点的实现支持主页完整目录发现、普通 episode URL 采集、catalog v2 分组元数据、v3 作品元数据白名单/差异比较，以及将变化后的主页元数据写入带 UTC 记录时间、哈希和父版本的 `kind=work` artifact；旧 v1/v2 catalog 仍可读取。历史 source-only run 为主页声明的 88/88 话；当时实时重新发现 88/88 URL 并从普通 episode URL 检查一话格式，另核验既有试点 manifest 的 267/267 artifact 文件。该阶段联合合成回归 99 项通过，未重跑真实 88 话采集，因此旧试点 manifest 是否含新 artifact 未验证。该阶段尚未实现正文刷新，后续已在本页最新状态实现；原始 HTML、作品字段对概要/知识的失效传播、AI/人类双版本仍未实现，人工格式验收及真实翻译未完成。详细范围见[开发与验证](development.md#2026-11-16-kakuyomu-元数据版本归档与实时采集复核)。

> 2026-11-16 文档规划复核（前一检查点）：与最近代码变更 `ba9979e` 比较，Python 源码及依赖声明无差异。此前只读清单核验记录为 267/267 文件通过；试点计划预览为 `ready_for_review`。此前进程环境变量存在性检查未发现相关渠道变量，根目录无 `.env`；其他进程或外部配置未知。前一检查点的 127 项合成测试记录见[开发与验证](development.md#2026-11-16-文档规划复核)。

> 引用会话复核：本轮通过 `read_thread` 读取了两个引用会话的近期分页；第一个会话更早分页的响应超出工具大小限制，不能据此声称完整读取全部历史。此前记录中的 `hasMore=false` 是较早复核的读取结果。会话用于确认用户目标和决策，实施状态仍以当前代码、测试和工作树为准。

> 历史已合并代码基线为 `ba9979ed272152ee2ce3039306dfc685b4476374`（PR #67）；PR #68/#69 是后续文档同步，目录元数据、增量/刷新采集和来源新鲜度门禁后续已随 PR #70 合入 `e2fe611`。历史 source-only 采集为主页声明的 88/88 话；2026-11-16 显式刷新又请求 88/88 话，哈希均未变化。刷新后 manifest 的 268/268 文件通过校验，计划预览为 `ready_for_review`、88 项、0 问题。历史检查时译文文件仍无。未调用真实 Provider/Notion；此前本机存在性预检未发现 `.env`、Provider allowlist、JOJO/JYQF endpoint/key 或 `PROOFREAD_MODEL`，其他进程或服务商状态未知。88/88 不包含草稿/私有话，也不等于平台背书或公开分发许可。详细边界见[当前交接](2026-11-15-translation-workflow.md)。

## 2026-11-16 历史试点计划导出

- `已验证` 在主线代码基线 `c988c4b` 上导出旧计划文件 `translation_plan_review_2026-11-16.json`；计划摘要为 `36dae9c08069ce5c66eddc1e870a0aa4aa4d1724b00589ed9a5be62ce4bc22d4`，重新计算一致。该计划生成早于 AI 版默认选源实现，不再是当前映射审阅对象。
- `已验证` 计划包含 88 个目录位置、88 个有效来源版本、0 个问题；episode ID、位置、原文文件、来源版本、译文目标和 TM key 均无重复，88 个译文目标当前均不存在。标题包含 1–87 连续编号话目，另有位置 48 的幕间。
- `未验证` 自动检查不能确认章节正文格式、内容完整性或人工认可的原文到译文路径。旧计划未获批准，也未创建审批回执或运行翻译。历史计划原先误放在 `SourceArchive/`，现统一移至 `projects/祝福のネトラレラ/Workflow/Plans/`；待审计划和审批回执不属于来源归档。该书籍数据目录由 `.gitignore` 排除。
- 本次 `--plan-only --plan-output` 仅写出该 JSON 文件；没有网络请求、Provider 调用或正文写入。配置、数据外发和真实翻译限制见[开发与验证](development.md#2026-11-16-pr-6465-合并与试点计划导出)。

## 2026-11-17 默认 AI 版翻译计划

- `已验证` 未指定 `--source-edition` 时，Kakuyomu 计划预览和正式入口直接从 `RAWs_AI` 读取 AI 清洗正文；计划中的 archive 路径只记录来源 lineage/provenance。缺少或过期的 AI 清洗索引会阻止运行，不会回退到归档正文或 collector `normalized_source`。该来源选择是用户确认的翻译输入契约。
- `已验证` 当前默认模式计划：`projects/祝福のネトラレラ/Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-17.json`，schema v2，摘要 `331013b8fdaab3195d30e640bc737029cea0408adc6d7b42554ebbc8486b5d1f`。它绑定原始 HTML 刷新后的 catalog 与 AI 索引；状态 `ready_for_review`，profile `ai-efficient-v1`，88/88 `RAWs_AI` 正文及对应归档 provenance 通过校验，episode ID 和译文目标均唯一，0 问题。此前 schema v1 `ai_raw_html` 及 `ai_default`/`ai_append` 计划均不可用于当前审批。
- `已验证` 当前计划经 `translation_plan_approval.load_translation_plan` 重算摘要一致；计划不含章节正文，生成仅有 0 个网络请求、0 次 Provider 调用和 1 次文件写入（新计划 JSON）。试点计划位于 `.gitignore` 排除的书籍数据目录。
- `未验证` 映射仍需人工审阅；尚未生成审批回执、调用 Provider 或创建译文。当前审阅对象及核对项目见[试点映射人工审阅](../../handoffs/2026-11-16-pilot-plan-review.md)。

## 翻译计划审批门禁（PR #62）

- `部分实现` Kakuyomu 编排入口的翻译计划人工审批：计划摘要绑定原文/译文根目录、catalog/manifest 和逐话来源版本及目标映射；审批 CLI 展示映射并要求人工输入完整摘要，缺少匹配回执时在创建该入口的流水线前停止。其他直接调用流水线的路径未被此门禁覆盖。回执为本地未签名 JSON，审核者标签未认证；不构成可信身份或语义质量证明。
- `已验证` PR #62 合并前，非 E2E unittest 共 368 项、0 失败、4 项平台能力跳过；定向回归 25 项通过，审批路径 synthetic E2E 1 项通过；完整 mock E2E runner 7 项通过（253.608 秒）。用户另行提供的安全路径结果为 9 项、3 项跳过，未绑定此 checkout；管理员复跑为 11 项、10 项通过、1 项 Windows FIFO 跳过。
- `未验证` 真实 Provider/API、人工检查 88 话映射与文本格式、Notion、EPUB 阅读器及部署。
> 历史引用会话记录：较早复核曾分页读取两个引用会话至 `hasMore=false`；2026-11-16 本轮重新检查近期分页时，第一个会话的更早分页因响应超出工具大小限制未能读取。不可见的历史内容不作推断；会话仅作目标/决策线索。

> 2026-11-15 历史复核快照：分支 `codex/translation-workflow-20261115`、HEAD `c3f313b`；当时工作区包含此前的未提交修改和任务增量。两个引用会话已分页读取至 `hasMore=false`，并以当时源码交叉核对。URL adapter 增量后的相关回归和 mock E2E 见[开发与验证](development.md#2026-11-15-当前-checkout-回归验证)；来源到版本化 mock 翻译端到端路径见同日端到端记录。当前状态以本文首段及开发与验证中的最新检查点为准。

> 来源接入表述说明：Kakuyomu 主页 adapter 从 `__NEXT_DATA__.__APOLLO_STATE__.Work.tableOfContentsV2` 发现公开 episode ID/title 和 `Chapter` 分组元数据，要求唯一条目数等于 `publicEpisodeCount`，随后生成普通 URL。catalog schema v2 保存分组 ID、章节 ID/标题/层级、话目位置范围及 episode ID 顺序；schema v3 增加主页作品元数据白名单，v1/v2 catalog 仍可读取。`scripts/run_kakuyomu_workflow.py --work-url` 可保存发现 catalog、获取目录中全部公开 episode 页面、生成带来源版本的确定性 `CHAPTER_MAP` 并运行生产流水线；synthetic mock E2E 已验证该链路。它不发现/获取草稿或私有话，不证明站点声明外的完整性，也不代表真实 Provider 翻译或全书真实站点 E2E。

> 用户决定与试点边界：指定书籍已明确获得授权；用户是普通读者，要求从主页发现完整公开目录并通过普通 episode URL 逐话采集，不依赖作者 ZIP，也明确不需要官方澄清。Kakuyomu adapter 检查 robots，不登录、不跟随重定向、不请求 `/read`。2026-11-17 显式全量刷新再次读取 88/88 话，正文 hash 无变化，并将 88 个原始 HTML 响应体作为独立 `raw_page_html` artifact 保存；每个 artifact 均绑定 episode metadata 与同一话 `raw_source`。当前 `source_manifest.json` 356/356、合并 edition manifest 532/532；AI/人读 88 话可重算校验，默认计划使用 `ai-efficient-v1` 且 88/88 AI 来源有效。旧 catalog v1 不含章节分组，不能证明旧/新分组一致。作品授权不代表平台背书、法律结论或公开分发许可；采集范围不含草稿/私有话或主页公开计数外完整性。AI/人读人工格式与映射验收、下游过期后自动重建、真实 Provider 调用和 Notion 操作未完成。用户已授权 JOJO/JYQF 接收各自职责的最小类别；运行时 allowlist、端点/数据流和渠道兼容性仍未验证。

> 2026-11-15 平台规则观察与用户决定：robots 允许普通 work/episode URL，禁止相应 `/read`；普通 HTML anchor 只有 7/88 条目，完整目录解析读取 `__NEXT_DATA__.__APOLLO_STATE__.Work.tableOfContentsV2`。此前查阅的服务条款中有关于分析站点/应用结构的限制；该规则作为风险背景保留，不作法律结论。用户明确表示无需官方澄清并要求按普通 URL 路径继续，因此官方答复不设为本试点前置条件；实际采集已完成 88/88。此记录不称为平台背书或公开分发授权；仍遵守 robots，不访问 `/read`，不登录或绕过访问控制。

## 已实现

- `pipeline.py`：Python CLI；按章节读取 Markdown，构建上下文，依次执行上下文标注、初译、校对、润色，并写入译文和翻译记忆。
- `部分实现` 响应契约与质量门禁：标注对象与源段落保真校验、初译字段/段落检查，以及提示词和调用端 schema 对齐。显式 JSON/兼容路径保留历史回退行为；`REQUIRE_REVIEWED_PUBLICATION` 正式项目路径对无效校对/反思/润色响应及未解决的严重校对意见失败关闭，异常发生在逐章提交前，不写入本章译文或 TM。未完成 Kakuyomu run 仍可由操作者使用相同 run ID 和计划显式恢复；计划变化拒绝复用。`STRICT_REFLECTION_MODE` 仍默认关闭；当前严重度由模型返回，门禁不证明模型判断准确，也没有实现自动重试、“信、达、雅”独立审核报告、评分或语义质量验收。
- `部分实现` Provider 路由与数据类别预检：`get_primary_provider_route` 集中管理 Sakura/Qwen、DeepSeek 及显式 JOJO/JYQF 别名；未知模型名在读章节或创建客户端前拒绝。当前主 pipeline、知识抽取、知识候选审核及元数据翻译执行器在读取 Key 前校验 endpoint、实际数据类别 grants 与 high-exposure 模型来源；标注/初译需要 `source_text`、`translation_text`、`book_knowledge`。旧 profile 不自动增加授权，allowlist 默认拒绝；high/unknown 内容要求显式 overseas 来源。R8b 尚未覆盖所有职责的统一复杂度矩阵。真实 endpoint、模型兼容性和当前凭据未在此工作树验证。
- `rag_engine.py`：翻译记忆向量检索、术语匹配、分章指导检索及记忆写入。
- `scripts/align_chapters.py`：双语章节段落对齐、对齐结果向量化并写入翻译记忆。
- `scripts/validate_tm_provenance.py`：只读核对 TM 来源索引的文件哈希、段落引用和词对内容；配置 manifest 时还可检测同一来源 artifact 的更新版本。不修改 TM，也不判断译文质量或审核状态。
- `scripts/validate_knowledge_provenance.py`：只读核对知识候选 provenance 的来源文本哈希、版本关联及 manifest 中的最新来源；不修改或批准知识草稿。
- `scripts/apply_story_summary_review.py` 与 `story_summary_review.py`：生成哈希绑定的概要审核模板、发布明确批准的 JSON bundle，并在翻译流水线加载时复核 bundle 与 provenance 来源版本新鲜度。旧 Markdown 概要仍可加载但未经此审核门禁；回执未签名/审核者身份未认证。
- `scripts/auto_extract_knowledge.py` / `knowledge_batching.py`：读取章节正文前依据 `Config.PROOFREAD_MODEL` 解析 Provider/URL/专属 Key 并检查该 Provider 的 `source_text` 外发授权；全书及 `--chapter-position` 模式还要求 `book_knowledge` 授权，创建客户端时复检。默认模式仍只取前三章并截到 20,000 个 Unicode 字符；全书模式读取当前全部配置章节（最多 1000 章），单话模式只选一个版本化 catalog 位置。两种预算模式都要求 verified bundle、总字符上限、本地 tokenizer JSON、context/output/safety/message 参数，并按 token 预算分批和综合，最多 100 次请求。provenance 记录章节/段落覆盖、tokenizer hash、候选 lineage 和结论证据；单话输出隔离于来源版本与 bundle 目录，概要与可选术语现可人工审核后进入匹配的章节上下文。字符预算不证明目录覆盖，tokenizer/context 可信度依赖调用者提供正确的模型文件/参数；真实 Provider、综合语义质量、reviewer 身份和全局/局部知识语义冲突仍未验证。草稿排他新建且不自动批准。合成测试记录见[2026-11-17 全书知识预读增量](development.md#2026-11-17-token预算分批全书知识预读)、[2026-11-18 全书跨批候选综合](development.md#2026-11-18-全书跨批候选综合)、[单话知识候选草稿（审核接入前检查点）](development.md#2026-11-18-单话知识候选草稿审核接入前检查点)及[单话审核知识接入翻译上下文](development.md#2026-11-18-单话审核知识接入翻译上下文)。
- `scripts/apply_knowledge_review.py`：可为当前 glossary/provenance 候选排他新建绑定原始字节 SHA-256 的未完成审核回执模板（所有决定均为 `pending`，不可发布），也可消费完整回执，校验候选哈希、provenance 来源新鲜度和术语段落命中，仅将明确批准项写入新的 reviewed glossary bundle；模板模式不读章节或 manifest，也不调用审核 Provider，任何模式均不覆盖既有文件。回执 reviewer 字段未签名、未认证，是调用者声明。项目名模式固定加载 `Knowledge/Glossary_reviewed.json` 并校验来源新鲜度；显式 JSON 配置仍由调用者指定 `GLOSSARY_PATH`。
- `prompts/`：初译、逻辑校对和文风润色提示词。
- `tests/`：标准库 `unittest` 测试、独立 mock HTTP 服务、RAG/对齐/路径安全测试。
- `projects/example/`：小型示例原文、译文和书籍知识样例；不代表实际运行产物或真实书籍数据。

## 部分实现与差距

- `部分实现` 多 Agent：当前由单进程按阶段调用多个模型端点；未发现独立 Agent 运行时、队列、调度器、持久化任务状态或用户交互界面。
- `部分实现` 翻译记忆：使用 JSON 文件和嵌入向量并自动写入；新的流水线/对齐写入附带可选 `source_provenance`，记录源文/译文哈希和段落映射，可用只读脚本核验文件和词对是否仍匹配。历史条目不自动补录；审核、版本和冲突治理仍未实现。逐章恢复日志可在进程中断后校验输出与 TM 基线并恢复本章提交；日志冲突时保留待处理状态，不覆盖内容。日志明文保存在输出目录，单条上限 64 MiB；不保证多进程并发或断电持久性。
- `部分实现` 章节格式保护：已验证本地响应 schema、非空文本/段落数及引号字符序列检查；格式门禁失败不写译文或 TM。其他格式需依据获准样本进一步定义，术语和语义质量仍未成为统一硬门禁。
- `部分实现` 章节发现：未配置 `CHAPTER_MAP` 时，流水线与对齐器只扫描配置目录第一层，暂不递归；项目名模式默认不扫描人读版 `生肉/`，而是验证 `RAWs_AI/` 并生成版本映射。默认输出 `熟肉/` 若含子目录，需由 `workflow_paths.json` 指定一个已存在输出根，或由显式 JSON 配置给出路径。空扫描会失败，对齐器在没有任何可处理译文时也会以非零状态退出，不会把空运行报告为成功或保存 TM。多卷映射的通用契约已实现；真实章节和输出映射仍需核验。
- `部分实现` 显式多卷映射契约：JSON `CHAPTER_MAP` 按用户给出的顺序记录 `raw_file`、`translation_file`、`tm_key`，并可选记录 `source_version_id`；版本 ID 要求 `SOURCE_MANIFEST_PATH` 并验证 manifest artifact 类型、相对路径及字节 SHA-256。流水线、对齐器、知识抽取和 TM 来源审计共用映射；TM/知识来源记录保留版本 ID。旧三字段映射保持兼容，拒绝路径穿越、符号链接、重复路径/键及缺失源文件。用户已决定缺译文作为新任务、同名旧译文先归档后人工判定；真实书籍映射条目和章节对应仍未核定，未在忽略项目中启用。
- `部分实现` API 容错：Gemini 故障转移默认关闭；显式开启后仅连接/超时、HTTP 408/429 和 5xx 触发回退。鉴权/请求错误、响应 schema 错误及内容拦截不回退；通用 Provider 抽象、逐阶段错误策略和真实端点验证未完成。
- `部分实现` 运行日志隐私：校对严重意见不再输出；RAG embedding 失败日志、知识抽取和章节对齐 CLI 的已处理错误不输出异常正文；TM 来源审计 CLI 会转义不可打印字符，且拒绝空白 `TEST_WORKSPACE_DIR`。第三方 SDK、测试 runner 和其他外围工具仍可能产生自己的诊断输出，未做全局日志脱敏保证。
- `部分实现` 路径边界：章节映射路径拒绝绝对路径、路径穿越和符号链接，译文/草稿采用排他新建，TM 采用原子替换；显式配置根目录仍由操作者负责，平台级并发链接竞态未完全封闭。
- `部分实现` 配置：支持环境变量、项目目录及 JSON 配置路径；阶段模型可由 `INITIAL_MODEL`、`PROOFREAD_MODEL`、`STYLE_MODEL` 环境变量覆盖 JSON 配置；`API_TIMEOUT` 默认 10 秒并拒绝非有限或非正数，覆盖 OpenAI-compatible 聊天、Gemini 生成、RAG 和章节对齐 embedding。代码默认空 `PROVIDER_DATA_POLICY` 并拒绝远端数据；当前试点忽略配置已按确认职责列出 JOJO/JYQF 类别，但未配置凭据或验证端点。有基础 `requirements.txt`，但依赖未锁定，也没有完整部署配置。
- `部分实现` 默认翻译来源：Kakuyomu 编排器与通用 `pipeline.py --project` 都要求项目根存在 `SourceArchive/` 和 `RAWs_AI/`，先校验 AI 索引、其对应 catalog 摘要及 episode ID/title/position 全覆盖、清洗清单、AI 镜像字节哈希与归档 manifest lineage 元数据。章节映射以 `source_input_file`/`source_sha256` 指向 `RAWs_AI` 实际读取 AI 正文，以 `raw_file`/`source_version_id` 记录 `SourceArchive` 中的归档版本作溯源校验。翻译运行时从 `SourceArchive` 读取 manifest/catalog 元数据，不打开归档章节正文；AI 镜像文件字节哈希与归档 manifest 登记的 artifact `content_sha256` 一致。归档正文实字节核验由 `scripts/validate_source_manifest.py`、`scripts/validate_source_editions.py` 等显式验证命令执行。映射按位置生成 `episode-<位置>-<ID>.md` 译文文件名和 `source-edition:<work_id>:<episode_id>` TM 键。AI 来源目录缺失或验证失败即停止，不退回归档文件或人读版；旧目录需通过显式 JSON `RAW_DIR`/`CHAPTER_MAP` 指定。两种默认入口均要求与当前完整章节映射、AI 来源版本绑定的 approved 全书概要；Kakuyomu 另要求其计划审批回执，通用项目模式不要求 Kakuyomu 专用计划回执。显式 JSON 兼容配置可保留旧概要行为。以上不证明人工映射或译文质量。
- `部分实现` 来源版本清单：`source_manifest.py` 提供本地 JSON schema v1、版本追加、SHA-256/相对路径语法和父版本图校验；图校验使用迭代算法，不受 Python 调用栈深度限制。`verify_manifest_files` 可验证清单列出的文件；`verify_manifest_artifact` 只校验指定版本。`scripts/validate_source_manifest.py` 提供只读 CLI。`source_ingestion.py::materialize_episode_markdown` 与 `scripts/materialize_source_markdown.py` 可将显式指定的 raw artifact 校验为 UTF-8 后，按原字节派生 `.md` 并记录其父版本；这是无格式转换的 I3 基线，不等于完整规范化、差异映射或站点适配。
- `部分实现` 来源接入：`source_ingestion.py` 提供 `SourceAdapter`、显式路径 `LocalFileAdapter`、checkpoint v5 与版本化归档；本地导入只读 catalog 指定文件。Kakuyomu adapter 从作品主页解析 Apollo 目录，唯一 Episode ID 数必须等于 `publicEpisodeCount` 才产出公开 URL；主页与普通 episode 请求均检查 robots，不登录、不跟随重定向、不请求 `/read`。解析后的 UTF-8 可见文本保存为 `raw_source`，原始 HTTP HTML 响应体精确字节另存为 `raw_page_html`，后者绑定话目元数据及同一话正文版本。checkpoint 保存每话完成时的版本；append-only 只抓目录尾部新增话，全量刷新重取全部话目。采集为跨时间滚动快照；正文与页面 bytes 分别由 artifact hash 记录，不自动发现未刷新的静默正文修订。限制为页面 HTML 4 MiB、提取文本单话 16 MiB、全目录 128 MiB、最多 1000 话，请求间隔 1.5–3 秒、默认 2 秒。页面结构、目录数或正文标题不符时 fail-closed；parser v4 保留 ruby/旁点关系标记和 U+3000。2026-11-17 全量刷新完成 88/88，正文 hash 无变化，归档 `raw_page_html` 88 个版本；source manifest 356/356、合并 edition manifest 532/532 文件校验通过。采集不包括草稿/私有话或主页公开计数以外的完整性证明；未调用 Provider，正文人工格式验收仍未完成。
- `部分实现` Kakuyomu 映射预览：`scripts/run_kakuyomu_workflow.py --plan-only` 从本地 catalog/manifest 验证作品/episode 元数据、当前 raw/normalized artifact、来源父版本与目标输出路径，不加载 Provider 配置、不联网或输出章节正文；默认 stdout 模式不写文件，显式 `--plan-output` 才会排他新建计划 JSON，目标必须位于 `SourceArchive/` 之外。默认从项目 `RAWs_AI` 核验 AI 索引的完整目录覆盖、清洗版本清单/镜像 hash 和 raw lineage；翻译正文直接从 `RAWs_AI` 读取，归档版本只用于来源 provenance 与校验。计划与审批回执分别放在 `Workflow/Plans/`、`Workflow/Approvals/`，审批 CLI 也拒绝在计划绑定的来源归档根内写回执。`--ai-edition-root` 可覆盖 AI 根位置，只有显式 `--source-edition normalized_source` 才选择 collector `normalized_source`。审批摘要绑定 AI profile/索引/清单哈希，执行时 pipeline 使用清洗清单复核。当前 2026-11-17 schema v2 计划位于 `Workflow/Plans/translation_plan_review_ai_raw_html_schema2_2026-11-17.json`，为 `ready_for_review`，`ai-efficient-v1`，88/88 `RAWs_AI` 正文与对应归档 provenance 有效、0 问题；摘要 `331013b8fdaab3195d30e640bc737029cea0408adc6d7b42554ebbc8486b5d1f`，计划不含章节正文。旧 schema v1 计划不可用于审批。人工审阅、匹配回执、AI 版本绑定的已审核全书概要及 Provider 配置仍是正式翻译前置项。详见[开发与验证](development.md#2026-11-17-原始-html-归档与默认-ai-计划复核)。
- `已实现` 来源采集空输入保护：2026-11-15 修复 `source_ingestion.py` 对零章节终端结果仍可报告完成的问题；空终页在未发现章节前会失败，complete checkpoint 必须至少包含一个已发现章节。空中间页仍可继续分页。本地 `scripts/ingest_local_sources.py` 还会在创建 adapter 或输出前拒绝空 `episodes` catalog；核心和 CLI 回归测试覆盖这些边界。
- `部分实现` I3 Markdown 物化与章节导出：按显式 ID 校验 manifest 关联的 raw 版本哈希、UTF-8 和上限后，可字节保真生成不可变单话 `.md`；试点现有 88 个目录话目均已有 normalized artifact，且按完整 checkpoint v5 导出一份 88 话有序 Markdown。集合模式可显式选择递增位置的 episode ID，也可按完整 checkpoint 当前记录的 discovered/completed ID 和 raw 版本绑定选择章节，并核对 raw 版本仍与 manifest 当前版本相符。导出以 `\n\n` 分隔，要求输出字节上限，并把所有 normalized 版本作为父节点。checkpoint 未签名且可编辑；模式只验证当前所列集合，不证明记录未经改写或平台目录枚举穷尽。仍不做语义清洗、段落差异映射或真实章节人工验收。
- `部分实现` I4 来源版本衔接：人工映射可把 `source_version_id` 绑定到 manifest 中 `.md` artifact。通用章节映射加载、翻译运行前与提交前、章节对齐、知识审核发布、TM/知识/概要审计及 EPUB 候选构建都会核验 normalized 文件和 manifest 哈希，并要求其 raw 父版本仍是最新版本；旧 normalized 或 raw 更新后尚未重建 normalized 会被拒绝。损坏文件或父 lineage 报 `invalid`，过期来源报 `stale`。TM 审计仍分开验证 manifest 原始字节哈希和文本读取哈希。`scripts/snapshot_downstream_freshness.py` 可将 TM、知识来源和已审核全书概要审计结果写成绑定 manifest/消费者输入哈希的只读 schema v2 快照；概要快照校验当前版本化章节映射的全书覆盖，只保存文件哈希、状态和详情，不保存概要正文。Kakuyomu 完整编排会在计划生成后自动追加翻译前快照、成功翻译后追加翻译后快照；项目模式 `scripts/ingest_kakuyomu_pages.py --project` 会在来源采集后同步来源历史并记录 AI 索引及下游状态。相同状态幂等复用，状态变化追加新文件。版本化通用翻译入口还会校验已有译文与 TM 是否匹配当前输入，仅跳过已提交且版本一致的结果，否则保留既有字节并阻断。快照不会自动修改消费者数据或替代运行时门禁；source-only/本地导入路径仍需显式生成快照，自动重建派生物及真实章节验收未完成。
- `部分实现` I5 EPUB 候选构建：离线 builder 可消费显式排序的 Markdown catalog，要求 Pandoc 版本精确匹配且不覆盖既有输出；构建前对每个 `source_version_id` 校验来源 manifest 的文件哈希、work/episode identity 与最新版本，并在 sidecar 记录 manifest 路径/hash。只处理文本 Markdown、拒绝图片；candidate 和有限 ZIP/OPF/XHTML 检查不是完整 EPUBCheck，也不证明质量、完整选集或阅读器兼容。试点已生成 88 个原文 Markdown，但译文目录仍为空，因此没有真实译文 EPUB 输入。

## 2026-11-18 翻译工作流续接

- `部分实现` 全书数据契约：`book_bundles.py` 现生成 raw JSON、AI JSON、human Markdown 和 bundle-set marker；marker 最后写入，重跑按内容寻址复用。AI bundle contract v2 绑定逐话来源版本、AI 镜像摘要、分组和当前索引。试点 loader 对 88 话 bundle-set 返回 `verified`；source manifest 及双版本校验结果沿用本轮前已验证的 356/356 与 532/532 记录。该目录是公开 catalog 快照，不证明平台声明之外的完整性。
- `部分实现` full-book 知识抽取 CLI 需要显式 bundle-set、AI bundle 路径、catalog、checkpoint 和 human root，并在授权预检后加载经校验的 AI bundle 正文；输出 provenance 绑定快照和 AI bundle 哈希。合成集成测试通过；本轮未调用 Provider，未生成本书知识候选。
- `部分实现` Kakuyomu 编排器把当前 bundle 身份绑定到 approved 全书摘要和译文 run；项目模式流水线要求活动 run 并只把逐话草稿写进 `Workflow/Runs/<run_id>/Drafts/`。新增本地逐话 checklist 和 create-only 发布器，发布前重验来源、bundle 和译文哈希。审核者身份及独立性声明未认证，终审 AI、有限返工版本链和返工次数仍未实现/决策。
- `部分实现` K3 正式项目路径现对无效校对/反思/润色响应及未解决的严重校对意见失败关闭，并在提交章节输出/TM 前停止；Kakuyomu CLI 返回非零码，只显示固定原因与计划话目位置。相同 run ID/计划可显式续跑，已提交草稿保留，计划变更会拒绝复用。该门禁不自动重试，不证明语义质量，也不改变显式 JSON 兼容入口。完整测试和边界见[开发与验证](development.md#2026-11-18-正式项目翻译质量门禁)。
- `已验证` 编排器会在早期返回、异常和成功后恢复其显式覆盖的 `Config` 字段，避免同进程后续项目继承旧的输出目录、run ID、bundle 或质量门禁状态；这只覆盖编排器配置隔离，不改变配置文件加载或真实 Provider 状态。
- `已验证` K1 模式契约要求未审核 `TranslationPipeline` 调用明确选择 `compatibility_draft`，正式 run 则须经编排器设置 `reviewed_run_draft` 并验证活动 run；任意 JSON 输出路径只能以草稿模式使用。审核发布器现支持逐话和批量 run 发布、冲突预检、不可变审核快照及发布回执中断后的幂等补齐；整批状态在标记 `published` 前复核所有正式译文字节、批准快照和回执摘要，缺件会降回 `review_pending`，冲突不覆盖现有文件。它仍不认证审核者身份，也没有 AI 终审和有限返工版本链。细节见[兼容入口保护](development.md#2026-11-18-兼容入口正式目录保护)和[发布恢复](development.md#2026-11-18-发布回执中断恢复测试)。
- `已验证` 最新全量非 E2E 回归 594 项运行、590 项通过、4 项 Windows 能力跳过；完整本地 mock E2E 7 项通过（211.406 秒）。两者均为合成/本地验证，不证明真实 Provider 或语义质量。完整命令见[开发与验证](development.md#2026-11-18-正式项目翻译质量门禁)。
- 试点 bundle-set：`projects/祝福のネトラレラ/SourceArchive/collections/1eeeb07b599ea6f676e1bd5ec7b9d03a1af9134f47d7ea1c0a08299403d5437d/bundle-set.4b051e6b8f0ece9dee951b1c00f0a64db4f31582746bd94f88b5d9b82ba36f38.json`。本轮没有生成真实审核概要、翻译草稿或外部 `熟肉` 输出；映射/清洗质量人工验收和 Provider 端到端试译仍待处理。验证命令和限制见[开发与验证](development.md#2026-11-18-整书快照与审核发布门禁)。

## 计划

- `部分实现` 术语和概要已有本地回执校验与 approved-only bundle；TM 候选仍自动写入，但 RAG 默认只检索显式配置且来源核验通过的审核快照，未配置快照时不注入候选；`ALLOW_UNREVIEWED_TM=true` 仅兼容调用可用，正式项目 pipeline 会在读取知识前拒绝该开关。全书知识抽取已支持 tokenizer/context 预算分批及概要、世界观、叙述候选的段落级来源指针；人物与术语候选仍须纳入人工审核。审核者身份与审核质量、风险分层、低风险抽查、升级/更正/废弃仍待实现。
- `部分实现` K3 正式项目路径已有阶段响应/严重问题失败门禁；`计划` 独立终审、语义评分阈值、有限返工版本链和 reviewer 身份认证仍待定义与实现。
- `计划` 评估扩展到多语言和多文本类型；当前实现聚焦日译中轻小说，不可据长期方向宣称已支持通用翻译。

## 未知与待验证

- `未知` Sakura 服务实际部署位置、模型权重/版本和运行参数。代码默认 URL 为 `http://127.0.0.1:6006/v1`；2026-11-14 本次 `Test-NetConnection` 复核该端口不可达，其他地址未探测。
- `未验证` 用户要求将疑似旧凭据按已轮换处理；当前凭据、供应商侧审计、账户权限、配额、API 兼容性和真实端到端翻译质量。2026-11-17 最新本地检查确认：忽略的根 `.env` 仅含试点阶段模型、回退开关和类别 allowlist，不含密钥；Process/User/Machine 均未设置 JOJO/JYQF key 或 endpoint。未读取密钥，也未访问供应商控制台或调用外部 API。
- `未知` 除当前工作区外是否存在云端部署、业务自动化任务或用户界面。仓库已有[GitHub Actions CI](development.md#持续集成)，仅运行依赖检查与测试；它不是业务自动化或应用部署。仓库未发现应用部署清单。
- `未验证` 当前试点的语义与视觉验收：2026-11-21 已为当前计划生成绑定计划摘要的结构审阅和 schema v2 审批回执，88 话的映射、来源 lineage、AI/人读文件字节及清洗 profile 均通过结构检查；旧人审模板的 264 个 `pending` 值保留为历史模板，不再是结构审阅的当前阻塞。计划和哈希验证不能证明原文语义完整、AI 清洗表达无损或阅读器中的 Ruby/旁点/缩进显示合意。用户报告的部分抽样另见开发记录。试点来源/版本和历史 manifest 数量见[2026-11-21 K5 Codex AI 结构审阅与计划审批](development.md#2026-11-21-k5-codex-ai-结构审阅与计划审批)；该回执不批准全书知识，也不触发翻译。作品授权已由用户确认；Provider 和 Notion 接收范围分别处理。
- `未知` `TEST_READY.md` 中历史“71”计数与当前测试的对应关系；最近一次测试报告按实际 unittest 方法和命令记录，不沿用该计数。
- `未知` 不同操作系统对无符号链接打开标志和目录并发修改的实际保证；最近一次回归测试状态见[开发与验证](development.md)。

## 历史需求差异

- `ORIGINAL_REQUEST.md`（2026-06-08）要求 Provider 内容拦截后将请求转发到 Gemini 并设置 `BLOCK_NONE`；当前代码和测试将 Provider 内容拦截视为终止状态。本次自检保留该终止边界并移除了显式放宽的安全设置。
- 原始需求列出 `text-embedding-004`，当前代码请求 `gemini-embedding-2`。2026-11-13 的历史复核未能访问真实 Gemini 端点，模型 ID 与向量兼容性均待确认。
- `.agents/` 中的旧计划、handoff 和测试结论来自不同工作阶段，含旧路径和过期“71 项”状态，只作历史记录，不作为当前运行、部署或验收证据。

## 历史验证与本次证据边界

2026-11-15 文档复核只检查 Git 工作区与源码；`git diff --stat a71e8ee d7e2afd -- '*.py' requirements.txt` 无差异，说明下述 `a71e8ee` 验证涉及的 Python 源码和依赖清单与本次基线一致，但不是在 `d7e2afd` 上重新执行测试，也不覆盖环境变化。

2026-11-14 最新代码验证：代码提交 `a71e8ee149f7d20858e8334d8456ade74c7fa7e7` 的来源/本地 CLI 两模块 28 项通过；连同路径安全模块共运行 39 项，35 项通过、4 项跳过。普通权限下 3 个符号链接用例因 `[WinError 1314]` 跳过、FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过；管理员 PowerShell 对同一代码提交运行路径安全模块 11 项，10 项通过、仅 FIFO 用例跳过，符号链接用例均通过。`compileall` 与 `git diff --check` 通过。用户提供的 `Ran 9 tests ... OK (skipped=3)` 没有 SHA 或逐项跳过信息，作为独立证据保留；该计数与旧版 9 用例模块相符，不替代当前 11 用例版本的管理员运行。验证只使用本地合成数据，不覆盖真实 Provider、站点或部署。更早的十模块 174 项与 mock E2E 4 项结果属于 `e5c3154` 基线工作树，不能替代当前代码提交验证。

历史 GitHub 状态快照（2026-11-14 15:50 UTC，非当前 PR 状态）：PR #57 当时为 open，head 为 `5ada9462244375010c38a16a9198edd9c2fc76f5`，检查列表为空；读取分支保护设置返回 403。该快照不说明此后 PR 是否合并或检查是否变化；当时本地 `main` 为 `d7e2afd`。Codex Security Standard 报告仅针对 `e5c3154`，覆盖为 partial，不覆盖本次基线。历史审查细节见[开发与验证](development.md)、[安全记录](../../security-notes.md)及[续接交接](../../handoffs/2026-11-14-translation-workflow.md)。

2026-11-15 补充验证：在 HEAD `5ada9462244375010c38a16a9198edd9c2fc76f5` 普通权限运行路径安全模块，11 项中 7 项通过、4 项跳过、0 项失败；`-v` 输出明确显示 3 个符号链接用例因 `[WinError 1314]` 跳过、FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过。该提交仅包含 Markdown 更新，相关测试/实现代码与 `a71e8ee` 相同。管理员 PowerShell 在 `a71e8ee` 上的 11 项结果为 10 项通过、仅 FIFO 跳过；因此三个符号链接行为已有管理员运行覆盖，但未在 `5ada946` 这一文档提交上再次提权运行。

2026-11-15 当前工作区续接验证：代码基线为本地 `main` HEAD `d7e2afd`。I2 对空 catalog/零章节终页 fail-closed，并为本地 catalog/章节输入增加有界读取；本轮后续新增可选 `--max-archive-bytes`，按 manifest 所有文件型 artifact 历史版本的内容字节和预检每话新增项，额度绑定 checkpoint，无默认值。该限制不是物理磁盘配额，不覆盖未登记文件、清单/断点文件及其他写入工具。I3 可校验原始 manifest artifact 并按原 UTF-8 字节物化 `.md`，但尚无格式转换。I4 新增可选 `CHAPTER_MAP.source_version_id` 到 `normalized_source` manifest artifact 的显式绑定，贯通翻译、对齐、知识来源记录和 TM/知识候选只读审计；两种审计均可比较同一 artifact 的最新版本并报告旧引用 `stale`、最新 artifact 校验失败 `invalid`。TM 审计分别验证 manifest 原始字节哈希和 TM 读取文本哈希，避免 CRLF 字节/文本摘要混淆；旧映射保持兼容。D-11 后续新增 `chapter_transaction.py` 逐章恢复日志，重跑时核验当前映射、源文/译文、输出和 TM 基线后恢复；冲突停止且保留日志。它不提供多进程锁、断电持久性或自动冲突合并；详见[开发验证记录](development.md#2026-11-15-d-11-逐章恢复日志)。

2026-11-15 I2 清单内容累计上限增量：定向 `source_manifest`、`source_ingestion`、本地 CLI 三模块 60 项通过；加入来源链接、知识/TM 来源、翻译契约和路径安全模块后，12 个模块共 212 项运行、208 项通过、4 项跳过、0 项失败。涉及 Python 文件 `py_compile`、CLI `--help`、`git diff --check` 和 13 份活动 Markdown 的 75 个本地文件链接检查通过。未重跑完整 mock E2E。额度超限时当前 episode 不追加 metadata/raw artifact，checkpoint 暂停；改变额度需新 checkpoint 路径。物理磁盘配额及未来 HTTP adapter 的流式响应限制仍待设计。

2026-11-15 I0/I3 续接历史检查点：当时复核 Kakuyomu 官方规约第 5、12–14 条和 `robots.txt`，并未访问作品/章节页面；随后用户明确要求普通读者路径直接读取指定 episode URL，第一话已在下方更新记录的 I2 增量中导入。I3 增加显式章节集合 Markdown 导出及完整检查点目录模式：checkpoint v5 记录每话完成时的 raw 版本，导出核对当前 JSON 记录的发现集/完成集、manifest 绑定和 raw 版本新鲜度。checkpoint 未签名且可编辑；该校验不能证明记录未经改写或来源平台目录穷尽，也不执行格式清洗。初始时原文/译文目录为空；当前第一话 raw 来源已归档，译文目录仍为空。

2026-11-15 I3 集合导出验证更新：11 项 `tests.test_source_markdown_materialization` 通过；加入其他 11 个相关测试模块后，12 模块共运行 219 项、215 项通过、4 项因 Windows 符号链接/FIFO 支持跳过、0 项失败。`py_compile`、合并 CLI `--help`、README/`docs/` 13 个活动 Markdown 的 75 个本地文件链接、9 个本地标题锚点和 `git diff --check` 通过。未重跑 mock E2E；集合导出尚未接入翻译流水线。

2026-11-15 I3 checkpoint v5 增量：12 个相关单测模块运行 224 项、220 项通过、4 项因 3 个 Windows 符号链接创建权限限制和 1 个 FIFO 不支持而跳过、0 项失败；Python 编译、`scripts/merge_source_markdown.py --help`、`git diff --check` 通过。完整 mock E2E 未重跑。验证含完整 catalog 导出、缺失完成项/旧 raw 版本/已完成 v4 checkpoint 拒绝；没有真实作品内容或平台/Provider/Notion 调用。导出只校验当前 checkpoint 所记录 catalog 条目及其 raw 版本，不证明 checkpoint 未被改写或上游枚举穷尽。

2026-11-15 I2-I4 本地 catalog 合成联测增量：原测试从两个虚构本地章节贯通 catalog 导入、normalized 物化、完整 checkpoint 导出和生产章节映射来源版本读取。后续新增 `tests.test_e2e.E2ETestSuite.test_local_source_archive_flows_through_versioned_mock_translation`，另以一个合成 UTF-8 TXT 贯通显式 catalog 导入、normalized 物化、带来源版本的 `CHAPTER_MAP`、本地 mock 四阶段翻译和 TM provenance。当前相关 17 模块运行 286 项、282 项通过、4 项因 Windows 能力跳过、0 项失败；完整 mock E2E 5 个测试方法通过，231.163 秒。两组均未调用真实平台/Provider/Notion或读取书籍正文，不代表平台目录完整、真实章节格式合格或真实翻译质量。

2026-11-15 阶段 2 知识草稿输入保护增量：新增启动期文件名门禁，直接阻止 `Glossary_draft.json` 进入 RAG，或 `Glossary_draft.json`/`STORY_SUMMARY_draft.md` 作为翻译正式输入；精确针对生成器固定文件名，不检测重命名文件，不能替代候选/批准 schema。12 个相关模块运行 227 项、223 项通过、4 项因 Windows 符号链接/FIFO 能力限制跳过、0 项失败；4 项本地 mock E2E 于本增量后通过。未调用真实 Provider/Notion，未读取作品正文。

2026-11-15 阶段 2 术语审核回执发布增量：新增 `scripts/apply_knowledge_review.py`，用本地 schema v1 回执将按原始字节哈希绑定的候选术语表和来源清单核对后，发布仅含 `approved` 项的新 bundle；发布前重新审计 manifest 版本、源文本/样本摘要及术语段落位置，RAG 加载 bundle 时再次核验来源新鲜度。13 个相关单测模块 236 项运行、232 项通过、4 项因 Windows 符号链接/FIFO 能力限制跳过、0 项失败；审核/来源/RAG/流水线/抽取定向集合 106 项通过；完整本地 mock E2E 4 项通过（237.034 秒）。回执不签名、不认证审核者字段，也不证明模型实际审阅或语义正确；需显式配置 `GLOSSARY_PATH` 才使用 reviewed bundle。未调用 Provider/Notion/站点，未读取作品正文。

2026-11-15 阶段 2 审核回执模板增量：新增 `--create-template` 模式，为当前候选术语表及来源 provenance 生成排他新建、SHA-256 绑定的未完成回执；模板决定为 `pending`，不能直接发布，且不读取章节或 manifest。13 个相关单测模块 239 项运行、235 项通过、4 项因 Windows 符号链接/FIFO 能力限制跳过、0 项失败；完整 mock E2E 未在此 CLI 增量后重跑，最近一次结果见上一条。当前没有调用 Provider/Notion/站点或读取作品正文。指定试点作品已由用户明确确认获得授权，不列为阻塞；平台自动化访问规则和 Provider/Notion 接收方范围分别处理。

此前 I2 累计内容上限实现前：`.venv\Scripts\python.exe -m unittest tests.test_source_manifest tests.test_source_ingestion tests.test_local_source_ingestion_cli tests.test_source_markdown_materialization tests.test_source_pipeline_linkage tests.test_knowledge_provenance_audit tests.test_security_path_traversal tests.test_pipeline_contracts tests.test_align_chapters_unit tests.test_knowledge_extraction_unit tests.test_tm_provenance_unit tests.test_rag_engine_unit -q`：208 项运行、204 项通过、4 项跳过、0 项失败。3 项符号链接用例因 `WinError 1314` 跳过，FIFO 用例因 Windows 不支持 `os.mkfifo` 跳过。随后 `.venv\Scripts\python.exe tests\run_tests.py`：4 项本地 mock E2E 通过，231.440 秒，runner 退出码 0；runner 验证当时的 mock 流水线成功路径，不单独调用 I4 审计 CLI 或模拟 TM 磁盘写失败。真实章节目录当前为空，未调用真实 Provider、站点、Notion 或访问作品正文；E2E 的负向 fixture 日志不代表真实服务调用。I3 仍待样本驱动的格式规则/差异映射和合并；I4 仍无持久化/传播译文及知识过期状态。D-11 在该验证检查点尚无跨文件日志，后续实现和最新测试见上文。此前 1 GiB 是单次本地导入上限；当前可选清单内容预算及其物理磁盘配额边界见上方 2026-11-15 增量记录。

2026-11-15 D-11 验证检查点：13 个相关单测模块 244 项运行、240 项通过、4 项跳过、0 项失败；完整 mock E2E 在 D-11 生产代码变更后 4 项通过（232.043 秒）。当时 E2E 之后只增加了测试用例；后续知识抽取资源限制变更后的单测结果见下方最新增量。`py_compile` 覆盖 `chapter_transaction.py`、`pipeline.py`、`rag_engine.py` 和两份测试文件，通过。跳过原因为 3 个 Windows 符号链接权限限制与 1 个 FIFO fixture 不支持。测试只用本地合成数据。

2026-11-15 阶段 2 知识抽取授权预检与输入限制：共享 `resolve_openai_client_settings` 统一检查 OpenAI-compatible URL、Provider 数据类别授权和远端 API key；知识抽取在读取章节正文前预检，创建客户端时再次检查。未获 `source_text` 授权或缺少远端 key 时均验证为不读取章节、不创建客户端。每个最多前三个所选章节仍限制读取 16 MiB，保留 UTF-8 文本解码、通用换行归一化和 20,000 字符提示词截断。抽取单测 15 项、流水线契约 66 项通过；最新 13 模块回归 249 项运行、245 项通过、4 项跳过、0 项失败；共享客户端增量后的本地 mock E2E 4 项通过（227.106 秒）。跳过原因为 3 项 Windows `WinError 1314` 符号链接权限限制和 1 项 Windows FIFO 不支持。相关 `py_compile` 与 `git diff --check` 通过。全书 token/context 预算和分批抽取未实现；未调用真实 Provider/Notion/站点或读取作品正文。
2026-11-15 阶段 2 概要审核：新增本地回执模板和 approved-only JSON bundle。发布时绑定概要/provenance 候选字节哈希，并要求来源版本与 manifest 最新 normalized artifact 一致；翻译流水线在加载项目信息和 RAG 前重验 bundle 状态、概要/provenance 摘要与当前来源版本。旧 Markdown 概要兼容路径未审核，回执不签名且 reviewer 身份只是声明。定向、全回归、mock E2E 与剩余限制详见[开发与验证](development.md#2026-11-15-阶段-2-概要审核与运行时来源核验)。指定试点书籍权利已由用户明确确认；平台自动访问、Provider 与 Notion 范围仍分开处理。

2026-11-15 阶段 2 TM 审核快照：新增逐原译对回执模板和只含批准项的来源核验快照。RAG 只有在显式设置 `TM_REVIEWED_PATH` 时才使用快照；完整可写 TM 仍是运行时写入目标，未配置时维持旧检索行为。JSON 配置/环境变量覆盖顺序已由测试验证。15 个相关模块回归 270 项运行、266 项通过、4 项跳过，mock E2E 4 项通过（204.831 秒）；reviewer 字段未认证、未调用 Provider。完整限制及复现命令见[开发与验证](development.md#2026-11-15-tm-审核回执与显式检索快照)。指定作品已由用户确认获得授权；平台自动访问与 Provider/Notion 接收方数据范围仍独立核定。

2026-11-16 TM 默认检索门禁：`RAGEngine` 默认只使用来源核验通过的审核快照；未配置快照时不检索候选，也不生成查询 embedding。完整 TM 仍接收流水线候选写入；`ALLOW_UNREVIEWED_TM=true` 可显式启用兼容检索，审核快照始终优先。

2026-11-16 Kakuyomu 全书概要翻译前门禁：全书抽取 CLI 和概要/术语审核器支持最多 1000 个配置来源，输入字符预算超限在创建 Provider 前失败；Kakuyomu 正式编排入口要求 approved 全书概要 bundle 的来源覆盖、顺序文件名和来源版本与当次完整 `CHAPTER_MAP` 一致，否则在创建翻译管线前返回 `full_book_knowledge_required`。全书抽取仍是单请求字符预算，未校验配置映射等于主页完整目录，也未实现 tokenizer/context 预算、分批合并和逐条结论证据；通用 `TranslationPipeline` 直接调用不受该入口门禁约束。22 个相关单测模块 423 项运行、419 项通过、4 项因 Windows symlink/FIFO 能力跳过；本地 mock E2E 7 项通过（219.088 秒）。详细实现、命令及限制见[开发与验证](development.md#2026-11-16-全书知识预读输入模式)。

2026-11-17 全书知识预算分批：新增本地 tokenizer JSON 预算、段落批次规划、批次内候选来源引用和概要审核 provenance 校验；Kakuyomu 入口原有 approved 全书概要门禁不变。当前配置章节集是否覆盖作品主页公开目录、真实 tokenizer/chat template/端点预算兼容、跨批模型综合及候选语义仍未验证。23 个模块 431 项通过 427、Windows 能力跳过 4；本地 mock E2E 7 项通过（220.525 秒）。完整命令与边界见[开发与验证](development.md#2026-11-17-token预算分批全书知识预读)。

以下为各自提交基线下的历史验证记录，不表示当前工作树的验证结果：

2026-11-14 PR 复审修复后，六模块定向单测 133 项运行、130 项通过、3 项因 Windows 符号链接权限跳过、0 项失败；mock E2E 4 项通过（221.997 秒）；Python 编译和 `git diff --check` 通过。覆盖段落来源映射、多卷章节号、可选阶段解析回退、TM 畸形结构分类和测试 API key 隔离；均使用合成数据。细节见[开发与验证](development.md)。

2026-11-14 显式映射改动的 116 项定向单测运行、113 项通过、3 项因 Windows 符号链接权限跳过、0 项失败；知识抽取来源键定向测试 9 项通过；Provider 路由/URL 校验定向测试 23 项通过；在一次性 Python 3.14.7 venv 中干净安装当日解析依赖后，`pip check` 通过、完整流水线契约模块 55 项通过、mock E2E 4 项通过（203.436 秒）。合成 fixture 覆盖，未运行真实项目数据或 Provider。细节见[开发与验证](development.md)。

2026-11-14 本地契约、Provider 路由回归和 mock E2E 验证结果记录在[开发与验证](development.md)；没有调用真实 Provider 或部署服务。

以下证据来自 2026-11-13 的历史执行记录，不是本次新跑的测试。

- 2026-11-13 的历史检查记录工作区干净；本任务开始时分支为 `main...origin/main`，但已有本轮需保留的文档修改，具体见[续接交接](../../handoffs/2026-11-14-translation-workflow.md)。
- `StartUP.txt` 被 `.gitignore` 忽略；`git ls-files` 与 `git log --all -- StartUP.txt` 未发现版本控制/历史记录。该检查不能证明凭据未曾在其他位置泄露。
- 本机快照：Python 3.14.7；`.venv` 中安装 `openai 3.50.0`、`google-genai 3.3.0`、`aiohttp 3.14.5`、`numpy 2.5.4`。依赖声明未锁定版本。
- 完整 mock E2E runner 与单元测试结果见[开发与验证](development.md)；符号链接测试因 Windows 权限未授予而可能跳过。
- 当时涉及的 Python 文件 `py_compile` 通过；活动 Markdown 链接检查和暂存差异检查结果见[开发与验证](development.md)。
- 当时本机 `127.0.0.1:6006` 连通性检查失败。
- E2E 只连接本机 mock server；没有真实 Provider、生产部署或翻译质量验收证据。
- 2026-11-13 的一次历史 Codex Security 扫描未生成正式报告；2026-11-14 后续 Standard 扫描已形成 `partial` 报告，覆盖限制见[安全记录](../../security-notes.md)。
