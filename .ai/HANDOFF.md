# 工作交接

## 2026-12-25 当前断点：合成安全 runner 修复与 PR 收尾

- `Git` 分支 `codex/translation-workflow-audit-20261117`，HEAD `c85bc7414e0009bf8dbfaf6f09f1f6c5fc0bf11b`，工作树只包含本轮文档同步的待提交修改。已保留此前工作，不读取或修改凭据和 ignored 作品数据。
- `修复` `outbound_content_safety.py` 要求 synthetic 环境开关同时具备进程内测试 runner 标记；`tests/_run_script_with_synthetic_mode.py` 为 E2E 子进程和 CLI 派生脚本设置该标记；`tests/test_e2e.py` 使用该 bootstrap；安全测试和翻译审核测试覆盖 env-only 拒绝。
- `验证` 定向安全/翻译审核 97 项通过、1 项 Windows 能力跳过；整仓单测 2,018 项运行、11 项跳过、0 失败；loopback E2E 8 项通过；相关 Python `py_compile` 与 `git diff --check` 通过。E2E 日志中的拒绝和对齐错误为预期失败注入，runner 最终 exit 0。
- `文档` README、项目现状和开发记录已同步当前 checkout、远端 CI 与 GitHub 权限边界。
- `PR` PR #72 当前为 ready/open，HEAD `c85bc74`，`mergeable=CLEAN`，GitHub `reviewDecision` 为空；run `51621671445` 的 Ubuntu/Windows 任务均通过。正式批准、Copilot review 请求和合并均被当前 PAT 以 `403 Resource not accessible by personal access token` 拒绝，不能把 PR 记录为已审批或已合并。不要把 AI adjudication 当作正式 GitHub 审批。
- `继续命令` `git status --short --branch; git diff --check; gh pr view 72 --json state,mergeable,mergeStateStatus,reviewDecision,statusCheckRollup`

## 2026-12-24 历史状态：跨平台路径修复与 PR CI

- `Git` 最近验证的代码提交为 `a95de8dafc05de11da93564e085e7322480e09f6`；本轮后续只同步文档状态。分支为 `codex/translation-workflow-audit-20261117`。
- `修复` tokenizer 依赖限定在 0.x，local bundle SOURCE_MAP 路径按 Windows/POSIX 风格拼接；首次 Linux 路径修复暴露的 POSIX root 误判已修正。
- `验证` 全量单测 2,017 项、11 skip、0 fail；本机定向路径用例 3 项通过；GitHub Actions run `51605336681` 的 Ubuntu/Windows Python 3.14 单测与 loopback E2E 均通过。详细依据见[开发记录](../docs/development.md#2026-12-24-a95de8d-最终路径修复与双平台-ci)。
- `PR` 当时 PR #72 为 draft/open；CI run `51605336681` 全绿，GitHub `reviewDecision` 为空。该段是历史快照，当前 PR 状态见上方 2026-12-25 记录。
- `配置事故核验` 误指的 `C:\Users\AscAed\serena_config.yml` 当前不存在；另一个 `C:\Users\AscAed\.serena\serena_config.yml` 仅核对了文件元数据，未读取或修改。没有已知可信备份，不能安全恢复或重建配置。
- `剩余审计限制` 当前 Windows venv 的 `pip-audit` 未发现已知漏洞；50 个 distribution 均至少有一类许可证元数据，但许可证全文和分发义务仍未逐项核验，仓库也没有 lockfile。API L2 qualification、production issuer、bundle-bound reviewed full-book Knowledge 及真实内容质量验收仍未完成，生产门禁 fail-closed。
- `下一步` 新 API batch 需另行明确授权并使用 fresh artifacts；不得恢复或重放已消耗的 9 与 7 个 intents。PR #72 需独立正式审批后再评估合并。其余门槛见[路线图](../docs/roadmap.md)。

## 2026-12-24 最新续办：一次性 API synthetic calibration

- `授权与范围` 用户批准一次性读取现有 API Pool credentials，并通过本机代理发送 synthetic calibration；实际调用复用已保存的 generation/adjudicator 与 reviewer routes/grants。全程只用 CLI 内两条虚构 premise、2 个 story units、4 个 cases；未加载本地 AI、未读或发送真实作品内容。
- `执行` 使用 frozen config `scratch/api-l2/api-l2-qualification-config-v1-20261224.json`（no-send digest `399ec9a6c5588588bee2886bf0c611aac0a18140f7d197340971967fe6190cff`）、新 packet ID `api-l2-calibration-codex-approved-once-01`、全新目录 `scratch/api-l2/calibration-codex-approved-once-01`。进程内配置 Clash HTTP/HTTPS/ALL proxy 为 `127.0.0.1:7897`，移除 synthetic test bypass markers；本机代理 TCP 连接此前检查可用。
- `结果` 命令以 exit 1 结束：`status=failed`、`error_type=HeldOutRunnerError`、`error_stage=Held-out API reviewer result does not match its request.`。落盘 packet、2 个 generation unit、whole-packet independence audit、2 个 adjudication unit 与 key；reviewer 只保存 1/4 个有效 case sidecar，第二个 reviewer 响应严格拒绝，后两 case 未发送。未生成 aggregate reviewer results 或 calibration summary。没有读取失败响应来判断具体不匹配字段。
- `防重放` 当前 run intent ledger 有 7 个 `sent_unknown`：generation 2、independence audit 1、adjudication 2、reviewer 2。全部视为已消耗；不得用 `--resume-existing`、新 output、相同/新 packet ID 重发本批已尝试请求。无 usage/账单证据；不调查中转内部上游。
- `资格/生产边界` 这是小规模 synthetic calibration，不是足量 held-out qualification；不产生 qualification score/route receipt，不开放 production issuer。生产 content/reviewer/qualification/publication gates 继续 fail-closed。该一次性授权已使用；任何新 API batch 需新的明确授权及 fresh artifacts。
- `离线复核（2026-12-24 续办）` 重新检查 `run_held_out_api_reviewer()`：saved sidecar 按完整 packet/config 严格重验，新 response 在 `_validated_results()` 拒绝后、写新 sidecar 前抛错。held-out/runner 两模块 79 项通过（20.086 秒），calibration CLI 8 项通过（0.036 秒）；覆盖拒绝、不落盘、不重放、并发 at-most-once、有效 sidecar 恢复与 fresh/resume preflight。失败 response 未保存，具体字段仍未知；无依据修改 validator。
- `文档续办` 已同步 README、`.ai/PLAN.md`、project-status、roadmap 和 qualification roadmap audit；sample plan/config bindings 与当前摘要未发现冲突。
- `完成的离线审计` calibration CLI 发送前置、route inventory AST contract 与 API 工具配置说明已复核；13 项 safety tests 通过。MCP section 元数据与工具文档一致；本轮未调用 Serena、未改工具配置。最终检查 10 份改动/新增 Markdown 的 222 个本地链接和锚点均存在，`git diff --check` 通过，仅有 HANDOFF/PLAN 既存 CRLF 提示。
- `下一步原子动作` 如继续 S3 qualification，先取得针对新 held-out qualification batch 的明确 API 授权；样本计划为 118–156 个独立 story units，当前 runner 调用粒度约 355–469 个逻辑请求，不等同 token/费用估算。获批后必须使用全新 packet ID、output directory 和 intents；旧批次失败响应不查看，run2 的 9 个和最新 run 的 7 个 sent_unknown intents 均不恢复、不重放。未获新授权前只做本地工作；生产路线仍依赖完整 reviewer results、one-shot qualification、production issuer 与 bundle-bound reviewed full-book Knowledge。

## 2026-12-24 历史续办：HEAD 回归与 route manifest 修正（提交前）

- `基线` HEAD `9a6f4f3a65a47a0bd666ae3d1381a6163e18f805`，分支 `codex/translation-workflow-audit-20261117`，本地 tracking ref ahead 7；未 fetch。当前尚有此前文档差异、route manifest 修正及 calibration CLI preflight 代码/测试，未提交。
- `修正` 新 HEAD 首次全量单测发现 route inventory test 漏登记 `api_l2_held_out_runner.py` 的 `chat.completions.create`。确认调用在 S2 one-shot permit 和 shared network-safety gate 保护内；仅补全静态 manifest，不改变发送授权或生产门禁。
- `验证` 漏项修复后 `test_outbound_content_safety` 13 项通过；全量单测 2,012 项、11 skip、0 fail（247.581 秒）；loopback E2E 8 项通过（282.572 秒）；两受影响 Python 文件 `py_compile` 通过。详见[开发记录](../docs/development.md#2026-12-24-提交后复验与-route-manifest-修正)。
- `文档检查` 62 个 Markdown 的 1,655 个本地 target 全存在；新增 active anchors 已核验。59 个旧 fragment mismatch 全部位于未修改 `docs/history/`；active docs 无 mismatch。`git diff --check` exit 0，仅 CRLF 提示。
- `P1 config/route` credential-free builder 已创建并冻结 ignored/create-only config v3 `scratch/api-l2/api-l2-qualification-config-v1-20261224.json`，canonical config digest `399ec9a6c5588588bee2886bf0c611aac0a18140f7d197340971967fe6190cff`；无 `--send` strict preflight 为 `validated_only`。本机代理到两配置 HTTPS origins 的 TCP CONNECT/TLS 1.2 成功。profile schema v14，JYQF tokenizer approximate、JOJO unknown，实际 API behavior/quality 未验证；config freeze 不等于 qualification 或新批次发送批准。
- `本轮离线续核` 确认 builder 返回值和 runner 输出均为 canonical JSON config digest，不是 raw file SHA-256；preflight 重算为 `399ec9a6c5588588bee2886bf0c611aac0a18140f7d197340971967fe6190cff`。`tests.test_api_l2_held_out` 与 `tests.test_api_l2_held_out_runner` 共 79 项通过。未加载凭据、未发送 API、未改 scratch artifact。
- `2026-12-24 再续核` 同一 config 的 no-send preflight 再次输出上述 digest、`status=validated_only`、`send_required=true`；CLI help 确认 `--send` 执行四阶段 calibration。两测试模块重跑 79 项通过（19.969 秒）；`git diff --check` 退出 0，仅有既存 CRLF 提示。没有加载 profile/credentials、发送请求或运行本地 AI。
- `生产门禁续核` `issue_production_api_outbound_permit()` 在生产 workflow 之外仅有定义及测试；路线图将 caller 接线置于真实 route qualification 之后。`.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_outbound_content_safety -q`：37 项通过（6.732 秒）；日志中的 `provider.invalid` 是 synthetic 测试目标。未触及外网或凭据。缺真实资格回执时不提前接 caller。
- `P2 离线准备` frozen config strict validation 确认 `59/29/9/59` severity/clean minima、10 个 code 各 1 个正例及 118-156 unique-unit planning range。当前 runner 的单 case/unit 逻辑请求下界/上界为 355/469（`2U+C+1`）；不是 token 或费用估算，也不授权 API 请求。样本计划与开发记录已同步该验证。
- `校准 CLI 防误用` 新 `--send` 要求显式 `--packet-id`、`--output-dir`；fresh 目录必须不存在，已有目录恢复要带 `--resume-existing`。CLI 8 项通过，含明确恢复路径；全量单测 2,016 项、11 skip、0 fail（244.856 秒）；loopback E2E 8 项通过（268.408 秒）。所有请求使用合成/mock；无真实 API、凭据或本地 AI。
- `约束与状态` 仅 API，不用本地 AI；复用已批准 API Pool categories；AI adjudicates taxonomy/labels/thresholds/quality。新 API batch 需单独明确授权及 fresh packet/output/intents；9 个 run2 intents 消耗且不重放。资格材料与生产 issuer 未完成，生产门禁 fail-closed。本轮修改仅为 calibration CLI 发送前置保护及其测试/文档；仅执行本地 no-send/test/mock checks，未加载凭据或发真实 API。
- `下一步原子动作` 此前一次性 synthetic calibration 批准已用于 run2，9 个 intents 已消耗；不可作为新批次批准或重放。P1 route/config snapshot 已冻结并记录限制；进入 P2 前取得新 held-out batch 的明确授权，然后使用新的 packet ID 和不存在的 output directory。仅恢复同一批次时显式传 `--resume-existing`。授权未给出前不加载 credentials、不发 API；随后复核文档 links/diff/status。

## 2026-12-24 复验前续接点（历史状态）

- `历史基线` 本节原记录文档编辑开始时的分支/HEAD/干净工作树；随后出现的 API L2 差距文档及提交后复验以本文件顶部最新续办点为准。
- `任务范围` 本节记录提交后回归之前的文档/路线审计状态；后续 route manifest 修复和验证见本文件顶部最新续办点。
- `路线位置` local v2 S4 有 synthetic/loopback 验证；S2/S3 机制已实现但 API L2 route qualification 未完成。S5 真实试点与 S6 质量交付尚未开始。
- `资格断点` v4 calibration reviewer 3/4 sidecars 有效，`calibration_tide_major` response 被拒且未保存，具体不匹配字段未知；9 个 run2 intents 均已消耗、不得重放。没有 aggregate、qualification score 或 route receipt。
- `最近回归限制（当时）` 该记录形成时，2,012 项单测/11 skipped 和 8 项 E2E 属于 `d418ec7` 混合工作树；随后已在 route manifest 修复后的当前工作树复验，结果见顶部最新续办点。
- `下一步（已更新）` P1 config v3 route/profile snapshot 已冻结；后续依赖 P2 新批次单独授权及 fresh held-out packet，然后才可运行完整 reviewer 与 one-shot qualification；production issuer 和真实内容试点继续等待资格门槛。
- `边界` 不重放旧 intents；不把“暂不设预算上限”解释为费用已知。任何新 API batch 须单独明确授权、全新 packet/output/intents，并记录实际 usage/账单未知项。

## 2026-12-24 mixed-diff 审计快照（历史基线 d418ec7）

- `分支/基线` `codex/translation-workflow-audit-20261117`，HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，相对本地跟踪引用 ahead 6；恢复时 32 modified tracked + 18 untracked，均保留。详细记录见[自检续审](../docs/audits/2026-12-24-project-self-check-continuation.md)。
- `已验证` 全量单测 2,012 项、11 skipped、0 failed（284.804s）；loopback E2E 8 passed（281.860s）；25 个变更 Python 文件 `py_compile`、`pip check`、23 份 Markdown 的本地链接目标及 `git diff --check` 通过。
- `已复核` held-out/config/route qualification/permit 与 pipeline/protocol/safety/workflow 核心差异；两个独立只读代码审查未发现可证实的发送绕过、permit 重用或恢复重复发送缺陷。production issuer 仍无 workflow caller，获批 permit 下端到端发送未验证。
- `边界` 仅本机 synthetic/loopback 测试；未读 profile/credentials、未调用 Provider/API、未运行本地 AI、未改 ignored artifacts。run2 的 9 个 intents 已消耗，绝不重放；任何新 API batch 必须重新明确授权并使用 fresh packet/output/intents。
- `仍未完成` qualification-specific frozen config、足量独立 held-out、完整 reviewer results、one-shot qualification、production caller、bundle-bound reviewed full-book Knowledge、真实翻译与 AI/reader/EPUB 验收；生产门禁继续 fail-closed。
- `下一步原子动作` 完成全量 diff、文档入口、链接和状态终验后，将相关现有改动按 Conventional Commit 提交；不要触碰凭据或 ignored project data。

## 2026-12-23 最新断点：mixed-diff 配置与校准入口续审

- `分支/基线` `codex/translation-workflow-audit-20261117`，HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，ahead 6。保留全部既有 mixed tracked changes；未提交、清理或覆盖用户改动。
- `已复核` calibration builder/runner 与相关 CLI 边界、MCP 配置元数据、当前 API L2/工作流活动文档及历史审计状态。`issue_production_api_outbound_permit()` 在非测试源码中只有定义，没有 production workflow caller；生产 gates fail-closed。
- `已核实` run2 ignored synthetic packet 的 case ID 与 sidecar case ID：缺少 `calibration_tide_major`，三个已保存 sidecar 对应 lantern minor、lantern clean、tide clean。活动文档一致；部分历史记忆把缺失项写成 tide minor，与 artifact 不符。未读取 reviewer response 正文或修改 ignored artifact。
- `已验证（本轮）` 校准 CLI preflight 相关测试 4 项通过；完整单测 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 2,012 项，0 失败、11 跳过，250.315 秒，退出码 0。`git diff --check` 退出 0，仅既有 CRLF/LF 提示。此前 dry-run 仍为 `status=validated_only`、`send_required=true`，无 `--send`。
- `边界` 本轮未读 profile/凭据、未发 API、未用本地 AI、未改配置或 ignored artifacts。run2 九个 intent 已消耗且不重放；新 API batch 需另行明确批准并使用 fresh packet/output/intents。
- `仍未完成` mixed diff 全审、全工作树 links/diff/status 终验；资格专用 frozen config、足量独立 held-out、完整 reviewer results、one-shot qualification、production issuer caller、bundle-bound reviewed full-book Knowledge、真实翻译和 AI/reader/EPUB 验收。所有 production gates 继续 fail-closed。
- `下一步原子动作` 从 `git diff --name-only` 中尚未逐段审阅的活动文档/配置交界继续；按代码/测试证据修正直接冲突，最后执行全工作树 Markdown link target、`git diff --check` 与 `git status --short --branch` 终验。完整验证记录见 `docs/development.md#2026-12-23-calibration-cli-preflight-与全量单测续验`。

## 2026-12-23 最新断点：配置与 calibration 文档状态续审

- `已复核` API config builder、synthetic calibration runner、相关 runner/permit tests 与 MCP configuration metadata。Builder 的 profile 读取路径为 credential-free metadata；calibration 只有显式 `--send` 才进入运行时凭据/网络路径。本轮没有执行这些路径。
- `已修正` `docs/model-provider-configuration-plan.md` 总览曾把 calibration 标为 `未启动`，与 run2 记录冲突；现准确记为 `部分完成`，3/4 reviewer sidecar 有效、1 个响应拒绝，9 个 intent 消耗且不重放，qualification 未完成。
- `已验证` 7 个离线 qualification contract tests 通过；两个配置/runner 模块和两个核心 contract modules `py_compile` 通过；三个更新文档的 82 个本地链接目标无缺失，`git diff --check` 通过（仅既存 CRLF/LF 提示）。详见 `docs/development.md#2026-12-23-评测文档审计快照与-ai-计划续审`。
- `下一步原子动作` 审阅剩余活动配置/文档和未完整检查的 mixed diff，再进行全工作树链接、diff、状态终验；未授权新 API batch 前不加载凭据、不外发。

## 2026-12-23 评测文档、审计快照与 AI 计划续审

- `已复核` `.ai/PLAN.md`、`.ai/memory/lessons.md`、API L2 taxonomy v1/废弃草案、qualification sample plan v1、Gemini historical calibration 与 2026-12-10 audit snapshot；审计快照继续绑定各自历史基线。
- `已复核` API config builder、synthetic calibration runner 与对应测试。config builder 使用 credential-free profile metadata；calibration runner 只有在显式 `--send` 下才进入 runtime credential/send path。本轮未执行上述脚本。
- `已修正文档冲突` 模型/API 配置计划总览此前将 API L2 calibration 标记为 `未启动`，现更新为 `部分完成`，与获批 run2 和 roadmap/development evidence 一致。
- `已核实` 59/29/9/59 是 zero-error planning references；story premise cluster 是独立 unit；code coverage 每类至少一个正例 unit；clean units 与 positive units 分离。`api_l2_held_out.py` strict config/scorer、runner preflight 和对应测试的口径与样本计划一致。
- `已核实` logical request formula `2U+C+1` 与 runner 粒度相符；只计 generation、adjudication、whole-packet audit、per-case reviewer 请求，不代表 token/usage/价格。
- `已核实` 12-case taxonomy fixture 是 development-only AI adjudication；legacy Gemini held-out/key 不构成 API L2 独立材料。qualification-specific frozen config、足量独立 packet、完整 reviewer results、one-shot qualification、生产 workflow issuer caller、bundle-bound reviewed full-book Knowledge、真实翻译及 AI/reader/EPUB 验收仍未完成。
- `已验证（定向离线测试）` 7 个 config/qualification plan/scorer unit tests 通过（0.057 秒），覆盖 config 绑定、分层最低样本、独立 unit 计数和跨层重叠；完整命令及测试名见 `docs/development.md#2026-12-23-评测文档审计快照与-ai-计划续审`。
- `已验证（本轮文档检查）` 10 份相关 Markdown 的 109 个本地链接目标无缺失；`git diff --check` 退出 0，仅有既存 CRLF/LF normalization 提示。
- `本轮未做` 未重跑全量单测/E2E；已记录的 2,008 项全量单测与 391 项定向 suite 不作为本轮结果。没有读取 API Pool 凭据/profile、没有 API 请求或本地 AI，也未改配置或 ignored scratch。
- `下一步原子动作` 继续逐段审阅剩余 mixed diff，优先检查尚未覆盖的配置、脚本及活动文档交界；仅按源码/测试证据修复直接冲突，再做全工作树链接、diff 和 Git 状态终验。run2 的 9 个 intent 已消耗且不重放；任何新 API batch 需另行明确授权并使用 fresh packet/output/intents；production gates fail-closed。

## 2026-12-23 最新断点：API L2 本地 config 快照核验

- `已发现并校准` ignored scratch 中 `api-l2-evaluation-config-v4-20261223.json` 仍匹配历史 SHA-256 `6161cb64593ab1c9b317b476571256d4d38e9d73a9c199b0ec4787a50f089ba6`，但顶层 schema 实为 v2；当前代码要求 config v3，strict validator 拒绝。文件名 v4 指 adjudication contract，不是 config schema。未修改或删除此 ignored artifact。
- `已验证` `api-l2-qualification-plan-v1-20261223.json` 的 SHA-256 为 `780281fdfde3e2037a3dffcc5280bbce48664a51653eec5c999f96dd340d7b7a`，顶层 schema v3，当前 strict validator 通过。它仍是 planning snapshot，不能替代经确认的 qualification-specific frozen config。
- `已复验（当前 checkout）` 十模块 synthetic/loopback 回归 391 项通过、41.835 秒；包括 API protocol、permit、安全 gate、pipeline 与 local-run workflow。`provider.invalid` 仅是本机 mock；真实 API/凭据均未触及。
- `已验证（本轮全量单测）` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：2,008 项，242.569 秒，exit 0。摘要包装器只输出 `Ran ...` 行，精确 skipped 子计数未记录；全程由 synthetic/loopback runner 执行。
- `范围` 本次只读本地 snapshot，不读取 saved profile/API Pool credentials、不发 API、不运行本地 AI。
- `已同步` `.ai/PLAN.md`、`docs/model-provider-configuration-plan.md`、`docs/project-status.md` 与 `docs/roadmap.md` 对两份 artifact 的当前/历史状态。
- `下一步原子动作` 继续审阅剩余活动文档与 config contract 差异；production gates 保持 fail-closed，run2 已消耗的 9 个 intent 不重放。

## 2026-12-23 最新断点：API L2 拒绝与恢复续验

- `已复核` 当前 mixed worktree 的 held-out config/packet/key/result、整包 AI independence audit、reviewer partial-sidecar、one-shot scorer、route receipt、permit/intent ledger 与 production workflow 调用点。未确认新的可复现合同或 fail-closed 缺陷；本轮范围不等于完整 mixed-diff 审查。
- `已验证（本轮）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_outbound_permit tests.test_route_qualification_receipt tests.test_api_l2_evaluation -q`：123 项通过，23.380 秒。覆盖拒绝、重放、并发及恢复；HTTP 日志中的 `provider.invalid` 为本机 loopback mock。
- `当前边界` packet v3 的 API generation manifest、key v4 的整包 independence audit binding、route receipt v3 均严格重验。普通进程崩溃后 durable intent 阻止自动重发；旧本地状态回滚不在威胁范围。production issuer 有实现但无 workflow 调用点，生产门禁 fail-closed。
- `本轮未做` 未读取 API Pool 凭据或 saved profile，未发送真实 API 请求，未运行本地 AI；未生成资格配置、材料或评分结果。
- `未完成` 完整 mixed-diff/活动文档审阅、qualification-specific frozen config artifact、足量独立 held-out、完整 reviewer results、one-shot qualification、production workflow issuer caller、bundle-bound reviewed full-book Knowledge、真实翻译及 AI/reader/EPUB 验收。
- `下一步原子动作` 继续对照尚未逐段审阅的 `docs/evaluation/`、`docs/audits/`、`.ai/` 和配置差异；发现直接证据冲突才修复，再检查 Markdown 本地链接、`git diff --check` 和最终 Git 状态。不得覆盖既有混合改动；不得重放 run2 已消耗的 9 个 intents。任何新 API batch 仍需另行明确授权并使用全新 packet/output/intents。

## 2026-12-23 最新断点：评测文档与计划状态续审

- `已复核` 继续检查 `.ai/PLAN.md`、taxonomy v1、qualification sample plan v1、Gemini historical calibration 文档、2026-12-10 审计快照及 permit 实施计划。历史审计基线与旧夹具身份均保留为历史事实。
- `已校准` `.ai/PLAN.md` 将早期 config-builder/anchor/test-count 项明确标为历史 checkpoint，并同步“低置信/冲突先由 AI adjudicator 复核”的当前决定。Sample plan 将 59/29/9/59 标为 zero-error planning references，避免误读为所有结果下的固定最低样本数。
- `已纠正` 开发记录明确 qualification config 必须在确认性 held-out 生成、reviewer 请求和评分前冻结；其依据是 sample plan 的 generation order 与当前 strict config contract。获批 v4 calibration 不等同确认性 qualification。
- `已核实` sample plan 的请求数 `2U+C+1` 与当前 runner 每 unit generation、一次整包 audit、每 unit adjudication、每 case reviewer 的调用粒度相符。taxonomy v1 的 development-only 标签数和 code coverage 与样本计划相区分。
- `已验证` 此次编辑后对 17 份活动/历史 Markdown 检查本地目标与简单标题锚点，均通过；`git diff --check` 通过，仅有既存 CRLF/LF 规范化提示。
- `范围` 此次只改文档；未运行测试、未读 API Pool 凭据、未发送 API、未运行本地 AI。之前记录的 391 项 synthetic/loopback 与 8 项 loopback E2E 不是本轮执行结果。
- `未完成` 剩余 `.ai/`、`docs/audits/` 和所有活动评测文档仍需全量差异核对；完整 mixed diff 审阅、qualification 与真实翻译验收未完成。run2 的 9 个 intents 消耗且不重放，新批次另行明确授权，production gates fail-closed。
- `下一步原子动作` 继续审阅剩余 mixed diff 的代码交界，优先 route/config/result contracts、workflow 调用点与 fail-closed 行为；逐项对照源码和对应测试。遇到需要新 API 批次的验证先停在单独授权门，不读取凭据、不发送请求。

## 2026-12-23 最新断点：活动路线文档续审

- `已复核` 从上一断点继续逐段核对 README、decision index、model-provider configuration、project status、roadmap、local-source bundle plan 与 translation-system evaluation plan 的活动声明；历史记录继续按原日期/范围解释。
- `已校准` README 和 roadmap 将 run2 reviewer 结果写清为 3/4 个 sidecar 通过严格校验、1/4 响应被拒；响应未保存，具体失败字段仍未知。model-provider configuration plan 将旧 runner 25/四模块 74 项标为历史 checkpoint，并指向后续 391 项回归记录。Roadmap 记录既有 8 项 loopback E2E 通过证据。
- `未发现` 本次文档审阅中未发现需要改动代码的、可由当前源码/测试直接证实的新冲突；不表示全仓库 mixed diff 已完整审查。
- `范围与验证` 本次不读凭据、不发 API、不用本地 AI；未重跑测试。完成文档链接/锚点检查和 `git diff --check` 后记录实际结果。所有现存混合改动保留，未提交、重置或清理。
- `未完成` qualification-specific frozen artifact、足量独立 packet、完整 reviewer results、one-shot qualification、production workflow issuer caller、bundle-bound reviewed full-book Knowledge、真实作品翻译及 AI/reader/EPUB 验收仍未完成，production gates fail-closed。run2 的 9 个 intents 已消费且不得重放；任何新 API batch 需另行明确授权并使用 fresh packet/output/intents。
- `下一步原子动作` 审阅剩余 `docs/evaluation/`、`docs/audits/` 与 `.ai/` 活动/历史状态记录的 mixed diff，优先以 `git diff --name-only` 划分审阅范围；只修正能由源码、测试或带日期历史基线证明的冲突。继续不读凭据、不发送新 API batch。

## 2026-12-23 最新断点：架构、安全与工具文档交界复核

- `已复核` architecture/security/translation-workflow 文档将 permit core 和 production prerequisite issuer 已实现，与 production workflow 调用点缺失、route qualification 未完成及 fail-closed gate 区分清楚。源码搜索仅在 permit 模块定义 `issue_production_api_outbound_permit()`，排除 tests 后没有生产调用点。
- `已核对` 代码 `PUBLICATION_ROUTE_MANIFEST` 为 7 项；安全文档的七类发布入口数与实现一致。shared HTTPX2/aiohttp gate 是发送控制，不构成语义分类器或 route qualification 证据。
- `已核对（工具配置）` Python `tomllib` 只读解析 `.codex/config.toml` MCP section/启用字段：`serena.enabled=false`；`serena_project` 和 `claude_mem_project` 未显式设置 `enabled`。没有读取 command/args 值、环境变量或凭据；本轮没有 MCP handshake/LSP 查询或配置修改。
- `已复核` `docs/workspace-tools.md` 对配置元数据、工具发现与历史实际连接按证据类型/日期区分。此次没有发现需进一步修改的架构、安全或工具状态声明。
- `已验证（定向 synthetic/loopback）` 当前相关回归为 held-out 38 项通过、route receipt+permit 24 项通过；覆盖请求 context binding 与 issuer prerequisite/permit 行为。`provider.invalid` 日志是 loopback mock 故障注入，未连外网。
- `未完成` 以上不代表全部活动 Markdown diff 已逐段审完；全量测试未运行。qualification materials/results/config/one-shot qualification、生产 workflow issuer caller、reviewed full-book Knowledge 与真实翻译/AI/reader/EPUB 验收仍未完成，production gates fail-closed。
- `边界` run2 9 个 `sent_unknown` intents 已消耗且不得重放。无本次凭据读取、真实 API 请求或本地 AI。
- `下一步原子动作` 核对剩余 `README.md`、`docs/decisions/README.md`、`docs/model-provider-configuration-plan.md`、`docs/project-status.md`、`docs/roadmap.md`、`docs/local-source-bundle-plan.md` 与 `docs/translation-system-evaluation-plan.md` 的活动状态段，优先查找实现状态、历史计数、资格/生产门禁冲突；只修正可由当前代码/测试直接证实的内容，再复验 Markdown 链接、`git diff --check` 和 Git 状态。

## 2026-12-23 最新断点：API L2 评测文档合同校准

- `已校准` `docs/evaluation/api-l2-finding-taxonomy-v1.md` 此前把 development seed 的 `id/source/candidate` 形状误称为当前 reviewer contract，并错误推断 continuity/format context 需另做版本升级。现已明确区分 development positive-example 缺口与 packet v3 已支持的 version-bound context。
- `依据` `api_l2_held_out.py` 定义五类 `_REVIEW_CONTEXT_FIELDS`；packet v3 validator 要求 context；`build_held_out_reviewer_requests()` 将 context 带入 reviewer case，并将其纳入 canonical case/request digest。`tests/test_api_l2_held_out.py::test_reviewer_request_includes_packet_bound_review_context` 直接断言 reviewer request 含已绑定 context。
- `已校准` `docs/translation-workflow.md` 不再把 production issuer 本体误称未实现。`api_outbound_permit.py` 有 `issue_production_api_outbound_permit()` 且 route-receipt tests 覆盖；源码搜索确认生产 workflow 没有调用点，故 gate 仍 fail-closed。
- `已复核` 修改过的 `docs/audits/2026-12-10-project-self-check.md` 明确保留审计时基线并提示后续决策；`.ai/PLAN.md` 当前状态区分 run2 calibration、资格缺口及历史测试计数。此次核对未发现新的可证实活动状态冲突；未声称完成其余全部 Markdown diff 审阅。
- `已验证（定向 synthetic/loopback）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out -q`：38 项通过，1.866 秒；`... tests.test_route_qualification_receipt tests.test_api_outbound_permit -q`：24 项通过，3.558 秒。第二组 `provider.invalid` 503/retry 是本机 mock 故障注入，不是真实请求。
- `已验证（文档）` 对 `.ai/HANDOFF.md`、taxonomy、development 和 translation-workflow 四份活动 Markdown 检查 76 个本地链接目标，0 个缺失；全工作树 `git diff --check` 退出 0，仅有混合工作树既存 CRLF/LF 规范化提示。本次无真实 API、凭据读取或本地 AI。
- `未完成` 评测文档相关合同误述已修正，但 `docs/audits/` 与其余 `.ai/` 状态记录尚未逐段完成当前/历史状态复核；全量测试也未运行。资格 packet、完整 reviewer results、qualification-specific frozen config、one-shot qualification、production workflow issuer 调用、bundle-bound reviewed full-book Knowledge 及真实翻译/AI/reader/EPUB 验收未完成，生产门禁 fail-closed。
- `边界` run2 的 9 个 `sent_unknown` intent 已消耗且不重放。任何新 API batch 仍须单独明确授权，并使用全新 packet/output/intents；本轮不读凭据、不发 API、不使用本地 AI。
- `下一步原子动作` 继续只读核对尚未逐段审阅的活动 Markdown diff，优先 `docs/architecture.md`、`docs/security-notes.md` 与 `docs/workspace-tools.md`，逐条对照当前代码、测试或明确历史基线；仅修复有直接证据的当前事实冲突，然后检查改动文档链接、`git diff --check` 和最终 Git 状态。保留所有既有混合改动。

## 2026-12-23 最新断点：API L2 mixed-diff 核心交界续审

- `已校准（活动文档）` model-provider plan、decision index、project status、`.ai/PLAN.md` 现在区分最初六个 historical seeds 与当前 12-case development packet；provenance 方案 A 标作提案名称，不误称当前 qualification schema。代码仍要求 packet v3；evaluation/report/receipt v3，packet v2 仅为 contract-smoke legacy。
- `已验证（本次文档核对）` development fixture 含 `l2-dev-01` 至 `l2-dev-12`；源码常量确认 held-out packet v3、evaluation/report/receipt v3。9 份活动 Markdown 的本地 link targets 无缺失；`git diff --check` 通过，仅有既存 CRLF/LF normalization warnings。未运行测试；本次无 API、凭据或本地 AI。
- `已校准（活动状态与计划）` security-notes 不再将已实现的 API L2 schema/binding 合同写成待核准；model-provider plan 与 roadmap/PLAN 将 357、390 项标为历史阶段结果，当前定向回归为 391 项。route qualification、完整 reviewer 结果与 production caller 的剩余门禁仍明确保留。
- `已核对（项目 AI 工具配置）` `.codex/config.toml` 中旧 Serena section 明确禁用；`serena_project` 与 `claude_mem_project` section 存在但未显式设置 `enabled`。本轮未读取命令参数值或凭据。tool discovery 未返回 Serena callable，返回 Claude-Mem code-search tools；没有进行 MCP handshake/LSP 查询。证据与边界见 `docs/workspace-tools.md#2026-12-23-项目-mcp-配置续核`。
- `已复核` 继续审查 API L2 route/config/result contracts、held-out packet/key/report/receipt lifecycle、permit/intent ledger、shared transport gate、pipeline logical-call IDs、retry/fallback 和 local-run reservation。范围内未确认新的可复现安全或合同缺陷；仓库没有 `design/` 或 CLI 专用 `design/cli.md`，不声称这些缺失文档已审。
- `已验证` 十模块 synthetic/loopback runner 本次为 391 项通过、39.961 秒；受影响 Python modules `py_compile` 通过，`git diff --check` 通过（仅有既存 CRLF/LF 规范化提示）。HTTP 仅到 `provider.invalid` 本机 mock；未读凭据、无真实 API、无本地 AI。测试中的 503/retry/disk-full 是注入场景。
- `已同步` `.ai/PLAN.md` 当前验证值从过时的 376 更新为 391，并注明该值只代表定向回归。详细记录见 `docs/development.md#2026-12-23-api-l2-mixed-diff-continuation-review`。
- `未完成` 未逐段完成所有非核心文档差异审阅；全量测试本轮未运行，既往全量结果仍有两个 Windows Credential Manager synthetic 用例错误码 1312。资格材料、完整 reviewer results、qualification-specific frozen config、one-shot qualification、production issuer workflow 调用、bundle-bound reviewed full-book Knowledge 和真实作品/AI/reader/EPUB 验收未完成。生产 gates fail-closed。
- `边界` run2 的 9 个 `sent_unknown` intent 已消耗且不重放。任何新 API batch 需另行明确授权并使用 fresh packet/output/intents；本轮不读凭据、不发 API、不用本地 AI。
- `下一步原子动作` 继续只读审阅尚未逐段覆盖的文档差异，优先检查 `docs/evaluation/`、`docs/audits/` 与其余 `.ai/` 状态记录中的活动性/历史性标签，再核对 `git diff --name-only`。不得改写或清理原有混合改动；只修复可由当前代码/测试证实的不一致，完成后运行本地 Markdown link-target 检查与 `git diff --check`。

## 2026-12-23 最新断点：workflow 边界复核与回归复验

- `已复验` 当前 HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e` 的十模块 synthetic/loopback 回归为 391 项通过、57.435 秒；Git `safe.directory` 只通过本次进程及子进程注入。未读凭据、未发真实 API、未运行本地 AI，测试网络只指向 `provider.invalid` loopback mock。
- `已复核（有限范围）` 检查 outbound permit、translation pipeline logical-call IDs、local run reservation、held-out scorer/runner 与关联测试，并对照现存架构/工作流/安全文档和样本计划；范围内未确认新的 fail-closed 缺陷。仓库缺少 `design/` 与 `design/cli.md`，因此未能按不存在的设计文档验收。
- `未完成` 这不是完整 mixed-diff 审查。仍须继续核对其余 API L2、配置/协议和活动 Markdown 交界，针对可复现缺陷修复并验证。禁止覆盖/清理既有混合改动。
- `未完成/门禁` qualification-specific frozen config、足量独立 held-out packet、完整 reviewer results、one-shot qualification、production issuer caller、bundle-bound reviewed full-book Knowledge、真实翻译及 AI/reader/EPUB 验收尚未完成；生产门禁保持 fail-closed。run2 的 9 个 intent 已消耗且不得重放；任何新 API batch 需另行明确授权并使用 fresh packet/output/intents。
- `下一步原子动作` 从 `docs/development.md#2026-12-23-workflow-boundary-review-and-regression-rerun` 继续审查剩余混合 diff，优先核验 API L2 route/config/result contracts 与 active status claims；不要读取凭据或启动新的 API batch。

## 2026-12-23 最新断点：最终 key 并发恢复与状态文档校准

- `已修复` `_load_existing_key()` 的 create-only 冲突恢复调用此前漏传 `adjudication_config_sha256` 与 `adjudication_requests_sha256`，会在最终 key 并发创建时触发参数 `TypeError`。现补齐两项绑定并严格重验已存在 key。
- `已验证` runner 模块 `41 tests in 18.403s`；十模块 synthetic/loopback `391 tests in 43.572s`。新增回归确认已 create-only 落盘的 key 在冲突恢复后经 packet/route/config/request digest 重验并返回，loopback 请求严格为一次 whole-packet audit + 每 packet case 一次 adjudication，无重发。
- `已验证（端到端）` `.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback E2E 通过，278.242 秒，exit 0；日志中被 runner 捕获的 content-block/paragraph mismatch 属于预期负向场景。
- `已同步` architecture、decision、project-status、roadmap、security-notes 的活动状态：receipt/report 当前 schema 为 v3；permit core 与 route-bound caller 已实现，但 production workflow issuer 未接线，生产门禁仍 fail-closed。历史快照保留原版本。
- `证据边界` 未读取凭据、未调用外部 API 或本地 AI；测试仅使用本机 mock。基线 HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，分支 `codex/translation-workflow-audit-20261117`，原有混合修改均保留。
- `静态验证` `py_compile api_l2_held_out_runner.py tests\test_api_l2_held_out_runner.py` 与 `git diff --check` 通过；未运行全量单测，已知先前全量运行的两个 Windows Credential Manager 1312 环境错误仍未解决。
- `下一步原子动作` 继续审阅尚未完成的混合工作区 diff，优先核对翻译/安全 workflow 调用链与新增 API L2 模块的交界；仅修复可复现且与当前目标一致的问题，并重跑受影响 loopback tests。不得清理或覆盖既存改动；不读取凭据、不发 API、不扩展生产 issuer 接线。

## 2026-12-23 最新断点：离线 assignment summary

- `已实现` `summarize_held_out_assignments(packet, key)` 重验现有 packet manifest 与 packet-bound blind key，输出 unit/case lineage、premise digest、真实 gold findings、context 字段 presence、clean/severity/code unit 集及 overlap。只从 key findings 推 strata，不读取 reviewer results、不消费 generation targets。
- `安全边界` 返回值是非权威内存结构摘要；没有资格结论、qualification receipt、permit 或 gate token，不替代 one-shot scorer，不开放 production gates。缺 key、packet/key case mismatch、重复 unit lineage、manifest case assignment drift、gold finding 所需 context 缺失均拒绝。
- `已验证` held-out suite `38 tests in 1.816s` 通过；十模块 synthetic/loopback `390 tests` 通过。第一次十模块运行有 5 个源码扫描子进程 Git ownership errors；本次仅用进程级 `GIT_CONFIG_* safe.directory` 复跑通过，未改全局配置。`py_compile api_l2_held_out.py tests\test_api_l2_held_out.py` 通过。
- `全量验证限制` 本轮 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 2,007 tests，1,994 passed、11 skipped、2 个 Windows Credential Manager 写入 error 1312，exit 1；失败用例为 `test_persisted_profile_round_trip_with_windows_store` 与 `test_windows_credential_round_trip_with_synthetic_key`。未改凭据设置。
- `范围` 仅本地 synthetic/loopback，无 API Pool 凭据读取、真实 API 请求或本地 AI。
- `已核对（allocation/request count）` 当前 95% exact-binomial thresholds/default sample minima 对应 zero-error 59/29/9/59；118 unique units 是 positive-strata 全重叠时下界，156 是 positive-strata disjoint 时上界。源码请求粒度为 generation U + whole-packet audit 1 + adjudication U + reviewer C，即 fresh single-pass `2U+C+1`；118 units 且每 unit 1 case 是 355 logical requests 下界。Usage/token size/relay tariff 未知，不能据此估价。
- `工作区` branch `codex/translation-workflow-audit-20261117`、HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，ahead 6；存在广泛混合改动，本轮保留。未提交、push、reset、clean 或触碰用户数据。
- `仍未完成` 足量独立 held-out packet、完整 reviewer results、qualification-specific frozen config、one-shot qualification、production issuer、bundle-bound reviewed full-book Knowledge、真实翻译与 AI/reader/EPUB 验收。run2 的 9 个 intent 仍已消耗、不得重放；新 API batch 需单独授权并使用 fresh packet/output/intents。
- `已验证（Markdown 链接与锚点）` 审核发现并修复 5 个旧标题锚点，涉及 `docs/model-provider-configuration-plan.md`、`docs/project-status.md`、`docs/workspace-tools.md`；随后检查 22 份改动 Markdown 的本地目标与标题锚点，均通过。
- `下一步原子动作` 整合剩余翻译/安全工作流与 API L2 新模块的只读 diff 审阅结果，按证据修复任何可复现问题并重跑受影响测试。保留 `per-case token size` 和 relay/account tariff 为待确认，不读取凭据、不发 API。材料生成前须另获新批次授权并使用全新 packet/output/intents。

## 2026-12-23 本轮续验

- `已复验` S2 permit、route receipt、held-out runner/evaluator、protocol、content-safety 与 workflow 十模块 synthetic/loopback 回归：`.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q`，390 项通过，41.220 秒。命令级 `GIT_CONFIG_* safe.directory` 仅用于本次测试及子进程。
- `已复核` 拒绝/重放/并发/普通进程崩溃恢复回归仍覆盖 permit 一次性约束；reviewer partial-sidecar 恢复保留已验证 sidecar 字节，失败 case 不落盘且恢复不产生额外请求。测试全部为 synthetic/loopback；无凭据读取、真实 API 请求或本地 AI。
- `已复核（源码边界）` intent ledger 以 `O_EXCL` create-only 写入 `sent_unknown`，写入/flush 失败保留阻断重放的 marker；qualification 入口只接受 packet v3，key 严格绑定 packet digest、整包 independence-audit digest 和 blind API adjudication requests。源码搜索未发现 `issue_production_api_outbound_permit()` 的生产调用点；production issuer 仍未接线。当前聚焦审阅未发现新的 permit/receipt/held-out lifecycle 缺陷。
- `已验证（文档链接）` 审核发现 5 个指向改名标题的旧锚点并已修正；当前 22 份改动 Markdown 的相对目标和标题锚点检查通过。
- `已同步` 路线图及项目状态的活动摘要更新为 assignment-summary 后十模块 390 项。packet provenance 决策 A 保持为 packet 内含 generation manifest、blind key 绑定整包 AI independence audit receipt；当前资格 packet v3 是含 review context 的扩展合同，不回退到 v2。
- `当前 Git` 分支 `codex/translation-workflow-audit-20261117`，HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，ahead 6；混合工作区变更保留，未提交或执行清理。
- `下一步` 整合剩余翻译/安全工作流与 API L2 新模块只读审阅结果；如有发现，先复现再按范围修复并重跑对应测试。qualification sample plan 已存在，但生成正式 held-out 材料前需另获 API 批次授权并使用新 packet/output/intents。真实 held-out qualification、production issuer、作品翻译和 AI/reader/EPUB 验收仍未完成，production gates fail-closed。

## 2026-12-23 最新断点：独立 premise preflight

- `已修复` shared premise identity uses NFKC, Unicode whitespace collapse, and casefold. Generation preflight and packet loader now reject the same canonical duplicates.
- `已验证（TDD）` 新增两条 RED 测试先复现：packet loader 未拒绝 full-width/whitespace 重复 premise，generation preflight 会继续 mock request。修复后两条通过，并断言零 request、无 packet/intent。四模块 `97 tests in 19.771s`；十模块 synthetic/loopback `384 tests in 42.189s`。仅使用 `provider.invalid` mock；无凭据读取、真实 API 或本地 AI。
- `全量验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：`2,001 tests in 240.584s`，1,988 passed、11 skipped、2 errors；两个 Windows Credential Manager synthetic round-trip 写入 error 1312，exit 1。未提升权限、读写用户凭据或调整系统设置。
- `分配合同已落文档` [sample plan v1](../docs/evaluation/api-l2-qualification-sample-plan-v1.md#assignment-contract-v1) 将 premise/request/case lineage、target-only slots、required context、whole-set AI independence receipt、blind key 与 scorer-recomputed strata 绑定到现有 artifacts；不另造第二事实源。唯一 normalized premise 不等于语义独立证明。
- `基础资格合同已验证` `_score_units()` 按配置要求 severe/major/minor/clean 独立 unit minima；generation 在建 intent/发送前检查 severity、clean、每 code 覆盖。四个独立-unit边界用例覆盖 exact minima/positive severity overlap、severe、clean、finding-code underfill；五个 context-dependent code 有缺 context拒绝和字段绑定测试。
- `Git/工作区` 当前分支 `codex/translation-workflow-audit-20261117`，HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，ahead 6。存在广泛混合未提交修改；本次保留所有既存改动，新增共享 premise normalization、两项回归和 sample-plan/development/status/roadmap/handoff 文档更新。命令级 safe.directory 使用，未改全局 Git 配置；没有提交、push、重置或清理。
- `仍未完成/门禁` 资格材料、可审计 case/story-unit/premise lineage 分配与独立性证据、完整 reviewer、一次性 exact-bounds qualification、production issuer、bundle-bound reviewed full-book Knowledge、真实翻译与 AI/reader/EPUB 验收未完成；生产门禁 fail-closed。run2 的 9 intents 已消耗，永不重放；新 API batch 需另行明确授权并使用 fresh packet/output/intents。
- `已完成（离线分配模板）` [sample plan v1](../docs/evaluation/api-l2-qualification-sample-plan-v1.md) 现在列出 118-unit symbolic minimum-overlap allocation、ten-code positive-unit coverage 和禁止把生成 targets 当 gold 的边界。模板不是材料或 packet spec。
- `断点说明` 本节的下一步已由顶部“离线 assignment summary”断点完成；后续按顶部原子动作继续。

## 2026-12-23 最新断点：finding-code coverage v3

- `已完成` 按方案 A 实施 finding-code coverage：evaluation config、held-out evaluation、route report、qualification receipt 均为 v3；严格要求 taxonomy v1 全部十个 finding code 满足配置的独立正例覆盖数，按 story unit 聚类计数；逐 code eligible/detected/recall 仅作描述，不增加资格统计门槛，原 severity/clean exact-bound gate 不变。
- `已验证` 最新十模块 synthetic/loopback 命令完成 `376 tests in 38.781s`，状态 `OK`。该回归不读取凭据、不发真实 API 请求；结果不代表真实 route qualification。
- `边界` v4 calibration run2 的 reviewer 3/4 sidecars 有效，第 4 个响应被严格拒绝且未持久化；9 个 intent 全部消耗、不得重放。没有完整 reviewer aggregate、qualification score 或 route receipt；不推测失败字段或中转站内部问题。
- `工作区` 分支 `codex/translation-workflow-audit-20261117`，HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，ahead 6；存在广泛混合 tracked/untracked 改动，必须保留。Git 检查使用命令级 `safe.directory`，未改全局配置。
- `未完成/阻塞` route-bound planning snapshot 已创建，但资格样本方案和实际运行参数还需完成核对；足量独立 held-out materials 与完整 reviewer results、一次性 exact-bounds qualification、production workflow issuer、bundle-bound reviewed full-book Knowledge、真实作品翻译和 AI/reader/EPUB 验收均未完成。生产 content/reviewer/qualification/publication gates 继续 fail-closed。任何新 API 批次须单独明确授权并使用全新 packet/output/intents；不得使用本地 AI。
- `已验证（planning snapshot）` 使用 credential-free builder 创建 `scratch/api-l2/api-l2-qualification-plan-v1-20261223.json`，config ID `api-l2-qualification-plan-v1-20261223`，SHA-256=`780281fdfde3e2037a3dffcc5280bbce48664a51653eec5c999f96dd340d7b7a`；create-only 重跑同摘要。该本地 route-bound config 不是资格结果。
- `断点说明` sample allocation 与 exact-bound 复核已完成，逻辑请求数公式已记录；本节的旧下一步已被顶部 allocation/request-count audit 取代。缺少的 per-case usage/tariff 仍是待确认项。

## 2026-12-23 当前断点

- `已执行（synthetic packet v3 calibration）` 本机代理端口检查可连接；默认 dry-run 只验证 config 并通过，随后在用户要求的 API-only 路线上运行一次全新 calibration。只发送手工设计的虚构故事 premise 生成的合成日中材料，没有发送真实作品内容或使用本地 AI。Generation 两个 unit 与 whole-packet independence audit 均落盘；两次 adjudication response 也各自落盘，但最终 key 未通过本地严格校验，reviewer 阶段没有运行。五个已发阶段请求的 intent marker 均留在 `scratch/api-l2/calibration-20261223/intent-ledger/`，全部视为已消耗、不得重放。
- `已修复/已验证（本地 anchor 合同）` Adjudication request/result 已升为 v4。每个请求 case 携带由自身 title/paragraph 数量派生的 `allowed_anchors`；动态 JSON schema 用 case ID + `anyOf` 分支绑定对应位置 enum，prompt 禁止把原文短语当 anchor。响应写入 sidecar 前和恢复读取时均按对应 case 的实际段落范围严格重验。拒绝引用文本、case 间 anchor 越界、非法 sidecar 恢复、合法位置 anchor 进入严格 key 校验均有回归。
- `未完成` 本次结果不是 key、reviewer result、held-out score 或 route qualification。Config v2 快照仍不是 qualification-specific receipt；足量独立 held-out 样本、完整 reviewer 结果、一次性 exact-bounds qualification、production workflow issuer、bundle-bound reviewed full-book Knowledge、真实翻译与 AI/reader/EPUB 验收均未完成。production content/reviewer/qualification/publication gates 继续 fail-closed。
- `已完成（断点复核）` v4 anchor 代码路径复审通过；59 项定向测试、受影响文件编译、7 份活动 Markdown 的 173 个本地链接目标检查与 `git diff --check` 续验通过。全量单测 1,985 项中 1,972 通过、11 跳过、2 个 Windows Credential Manager 错误码 1312。
- `已验证（新校准前置）` v4 config dry-run 通过。一次 fresh-ID calibration 在本地 Credential Manager 读取阶段以错误码 1168 停止；`scratch/api-l2/calibration-v4-20261223-run1/` 仅含空 `.generated-units`，没有 packet、intent ledger 或 `sent_unknown` marker。权限提升重试被拒；本次没有 API 请求。
- `已执行（新 v4 API-only synthetic calibration）` 用户批准后使用全新 packet `api-l2-calibration-v4-20261223-run2`。Generation 2/2 units、whole-packet independence audit、blind adjudication 2/2 units 和严格 key v4 均成功；reviewer 3/4 sidecars 合法落盘，第 4 个 `calibration_tide_major` 结果不匹配 request validator。aggregate reviewer file 与 summary 未生成。9 个 intents（2 generation/1 audit/2 adjudication/4 reviewer）全是 `sent_unknown`，全部消耗；没有重试。
- `已修复/已验证（reviewer sidecar 恢复）` TDD 复现 reviewer 保存首个合法 sidecar、第二个响应 request digest 错误后，恢复时合法 sidecar 被误判无效。根因是 runner 将 `packet_cases` 映射传给要求完整 packet 的 `_validated_results()`；已改为传完整 packet。回归验证前序 sidecar 字节保持不变、失败 case 无 sidecar/aggregate、同 intent 恢复不产生第三次请求。held-out 与 runner 两模块现 61 项通过；十模块 synthetic/loopback 回归 370 项通过（39.283 秒）。全为本地 mock，不读取凭据或发真实 API 请求。
- `历史下一步（已被最新断点取代）` run2 的失败响应字段仍未知，旧 intents 不读取、不修补、不恢复或重放。方案 A 已在 v3 config/evaluation/report/receipt 合同实施并通过本地回归；qualification-specific sample plan 与真实资格材料仍未完成。新 API 外发仍须单独明确批准并使用全新 packet ID、output directory、intents，生产 gates 继续 fail-closed。
- `已实现` `api_l2_held_out.py` 的 `translatorai.api-l2-evaluation-config.v3` 严格校验四阶段 route、prompt、request/result schema、parameters、sample plan、finding-code coverage 和 exact-bound qualification rules。`api_l2_held_out_runner.py` 的 `build_frozen_evaluation_config()` 只读取当前非秘密 `INITIAL_MODEL`/`FINAL_REVIEW_MODEL` route metadata，不读取或输出凭据、不发送 API 请求；生成、整包 independence audit、blind adjudication 共用 `INITIAL_MODEL`，reviewer 使用独立 `FINAL_REVIEW_MODEL`。
- `已验证（本地回归阶段）` anchor 修复时 held-out/runner 两模块 59 项、十模块 368 项通过；随后新增 reviewer 错误 request digest 的拒绝/重放回归，两模块 60 项通过。继续模拟先保存有效 reviewer sidecar、后一个 case 响应 digest 错误并恢复时，先红测复现合法 sidecar 被拒；修复恢复分支把 `packet_cases` 误传给完整 packet validator 的问题后通过。当前两模块 61 项通过；十模块 synthetic/loopback 回归 370 项通过（39.283 秒）。覆盖拒绝、不落盘、历史 sidecar 字节稳定、重放、并发及恢复。一次广度运行因测试子进程缺少 Git ownership 配置而有 5 个源码扫描错误；仅为复跑设置进程级 `GIT_CONFIG_* safe.directory` 后 370 项全通过，未改全局 Git 配置。请求仅由 `provider.invalid` loopback mock 响应，无真实 API 请求。
- `历史验证（当前 artifact 已过期）` 当时 create-only builder 记录 `scratch/api-l2/api-l2-evaluation-config-v4-20261223.json` 严格验证通过，SHA-256=`6161cb64593ab1c9b317b476571256d4d38e9d73a9c199b0ec4787a50f089ba6`。当前续核发现该文件实际顶层 schema v2、当前 v3 validator 拒绝；文件名 v4 对应 adjudication schema。两条 route grants 的历史观察保留，不作为当前 profile 事实。
- `已确认` 用户选择 packet provenance A：packet 内含 API generation manifest，key 绑定整组样本的 AI independence audit receipt；S2 permit A 与 route qualification receipt A 保持不变。沿用现有 API Pool grants `source_text`、`translation_text`、`book_knowledge`；由 AI adjudicate taxonomy、labels、thresholds 和质量。生产发送/reviewer 方向已批准，但不代表 route qualification 或生产门禁已开放，所有 production gates 继续 fail-closed。
- `未完成` 尚未把当前 profile 生成的 config 落成 qualification-specific frozen artifact，也没有足量且独立的 packet v3/key/reviewer results、一次性 exact-bounds qualification、production workflow issuer、bundle-bound reviewed full-book Knowledge、真实作品翻译或 AI/reader/EPUB 验收。builder 的默认参数是本地合同默认值，真实资格运行前仍需由配置所有者确认并固定参数与 sample plan。
- `历史下一步（已被顶部断点取代）` 使用全新 packet/intent 做少量 packet v3 API calibration。该批 calibration 未形成有效 key；本地 anchor contract 已修复并由 loopback 回归验证。

## 2026-12-14 当前断点

- 用户已选择 provenance 方案 A：packet 内含 API generation manifest，key 绑定整包 AI independence audit receipt。之后资格合同升为 packet v3，增加版本化 review context；这是对 A 的扩展，不是另一项 provenance 决策。用户确认只用 API、不用本地 AI，沿用已批准的 API Pool grants；由 AI 审定 taxonomy、labels、thresholds 与质量，并批准 API 发送/reviewer gate 的实施方向。`INITIAL_MODEL` 用于生成、整包 independence audit 和盲态 adjudication，`FINAL_REVIEW_MODEL` 用于 reviewer。批准的是实施方向，不代表 route 已 qualification 或生产门禁开放。
- 方案 A 已实现；当前资格合同已从 packet v2 升为 packet v3，以绑定版本化 review context。Generation manifest v2 仍记录 API route/prompt/config/request/content 摘要；key v4、evaluation/report/receipt 继续绑定整包 independence audit digest。packet v2 仅保留旧 contract smoke 兼容，不能进入 qualification lock 或评分。生成和审计均经过 S2 one-shot permit；audit 先写 create-only 回执再进入逐 unit adjudication。
- 验证：runner 19 项，held-out/runner/route-report/receipt 四模块 63 项通过，全部为 synthetic/loopback；本轮十模块合并回归 357 项通过（33.475 秒）。日志中的 provider request 仅访问 `provider.invalid` loopback mock。覆盖生成 manifest、非法响应拒绝、生成恢复、审计拒绝/漂移、replay、并发和进程崩溃恢复。最终 checkout 全量单测 1,967 项，1,954 通过、11 跳过、2 项因 Windows Credential Manager 错误码 1312 报错；两项随后在宿主权限下单独复跑通过。全仓 Markdown 链接检查通过；`git diff --check` 仅有既存 CRLF/LF 提示。
- `2026-12-14 live smoke 续验` 本机代理 TCP 可连接；已确认 route 使用不同 HTTPS slots 和现有 grants。先前一次宿主权限 smoke 的临时目录自动清理、ledger 不可检查，按可能已发送处理且不得复用该 intent。本次续验只发生本地失败：临时 config 首次因 route schema 不匹配在请求前拒绝；按正式 `resolve_runtime_api_route()` 修正后，沙箱运行于读取 Windows API Pool 凭据时返回 `CredentialStoreError`。持久临时目录 `C:\Users\AscAed\AppData\Local\Temp\translatorai-api-l2-live-smoke-20261213T170753Z` 只含空的 `.generated-units` 目录，没有 packet、key 或 intent ledger；自动审批随后拒绝宿主权限重试，理由是此前发送状态未知时，新外发仍可能重复计费。上述续验没有 API 请求；旧 `sent_unknown` intent 未重放。
- `2026-12-14 live smoke 授权与结果` 用户确认复用现有 API Pool grants、由 AI adjudicate，并批准 API 发送/reviewer 门禁方向。重新加载 action profile 后，非秘密 route 检查通过：`INITIAL_MODEL` 为 `openai-compatible-chat`，`FINAL_REVIEW_MODEL` 为 `openai-responses`，routes 不同且都声明现有三类 grants。使用新 packet/unit 与持久 ledger 的 smoke 在 generation 阶段停止，异常类别为 `HeldOutRunnerError`；ledger 有 1 条 `api_l2_held_out_generation` / `sent_unknown` marker，`.generated-units` 为空，无 packet、key 或 reviewer results。请求处理状态未知；该 intent 不得重放。没有继续发 audit、adjudication 或 reviewer 请求。此前第一次本轮 smoke 在请求前因只读配置 loader 缺少 profile binding 而停止，不产生 intent。
- `2026-12-14 输出合同修复与完整 live smoke` chat route 忽略 `response_schema` 参数，generation/audit/adjudication 请求现把完整 result schema 放进 digest-bound request 并明确要求遵循；61 项 held-out/scorer/runner regression 通过。后续使用全新 packet/unit/intent、正式 API Pool action loader 与持久 ledger、零重试，generation、whole-packet audit、blind key adjudication、reviewer 四阶段全部完成。临时 evidence `%TEMP%\translatorai-api-l2-protocol-smoke-3df71ad6750f447093a0fbf9513dee31` 包含 1-unit/1-case packet v2、independent audit、key v3 和 1 项 reviewer result；offline packet validator 与 `_validate_key()` 复验通过。临时汇总脚本只在所有阶段结束后因读 `key["units"]`（实际字段为 `unit_adjudications`）而 KeyError；不影响已写入并验证的 artifacts。四个操作的 `sent_unknown` marker 与响应 artifacts 一同保留；旧 smoke 的 markers 均不重放。该链只证明当前 route/config 下的单元级协议 smoke，不构成 qualification。
- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`，HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，ahead 6。混合工作区改动已存在；全部保留，未提交、重置或清理。Git ownership 只用单次/进程级 `safe.directory`，未改全局配置。
- `2026-12-14 seeded-generation contract` generation request 升为 v2，并接受逐 case `case_targets`：空 finding list 表示 clean；positive target 必须使用 taxonomy v1 finding code 与 `severe|major|minor`。目标和 taxonomy guidance 只进入 generator 的 digest-bound API request；packet v2 manifest 只保存 request/content digests，因此 independence audit 与 blind adjudicator 不接收目标字段。目标仅指导生成，不作为答案；AI adjudicator 独立生成实际 key labels。
- `2026-12-14 context-bound packet v3` packet v3 在每个 case 中绑定版本化 review context 与内容摘要；reviewer、independence audit、blind adjudicator 均读取同一 packet-bound context，但 audit/adjudicator 不接收 `case_targets`，reviewer 不接收 key。Evaluation config 必须绑定 canonical review policy digest；无效 digest、缺失目标所需上下文、v2 qualification lock/score 均拒绝。十模块 synthetic/loopback regression 本轮 357 项通过；本轮没有真实 API 调用。
- 验证：新合同测试先因旧 generation-plan validator 拒绝 `case_targets` 而失败；另一个版本断言先因 request 仍标 v1 而失败，升为 v2 后通过。定向合同测试 2 项通过，覆盖 positive/clean request、packet 标签隔离、目标漂移恢复拒绝、未知 finding code 发送前拒绝。十模块 synthetic/loopback 回归 352 项通过。首次运行有 5 个子进程 Git ownership 错误；仅对复跑进程和子进程注入 `GIT_CONFIG_*` 后全过，未改全局配置。未调用 API 或本地 AI。
- 限制：manifest/receipt 是未签名 JSON 摘要，不防本地同步篡改；AI 独立性审计不是数学证明。当前 route-specific evaluation config 未冻结，contract-smoke fixture 不是资格数据；生产 content/reviewer/qualification/publication gates 继续 fail-closed。不得重放旧 `sent_unknown` intent，不调查中转内部上游或旧账务。
- 下一步：建立单一严格版本化的冻结 config，汇总四阶段 API Pool route、各自 prompt/request/result contract 与参数、policy/taxonomy digest、独立 story-unit 样本计划及 exact-bound 规则。字段值须由当前 API Pool profile 与代码合同核验，不能从历史快照推定。冻结后使用全新 packet/intent 生成足量样本，执行整包 independence audit、AI-blind key、reviewer 与一次性评分。本轮未验证真实模型的 seeded-generation 效果；此前单 unit v2 live smoke 不构成资格。旧 `sent_unknown` intent 一律不重放。真实作品翻译与 AI/reader 质量验收仍未完成。

## 历史快照：2026-12-13 held-out 材料生成与 route 检查续办

- 用户确认：只使用 API，不使用本地 AI；复用已有 API Pool grants；由 AI adjudicate taxonomy、labels、thresholds 与质量。生产发送/reviewer gate 的方向已批准，但实际门禁仍 fail-closed，需满足资格前置。
- 测试材料可以由 API 生成。新 held-out 数据按独立 story premise/seed 生成 source/candidate，并按 story 聚类计数；同一 story 的章节不能拆成多个独立 unit。独立 adjudicator API 在不接收 reviewer 结果的条件下盲态定 key。合成评测结果不替代真实作品的质量验收。
- `2026-12-13 23:20 CST 续验` 十模块 synthetic/loopback 回归 341 项通过、31.179 秒；`Test-NetConnection -ComputerName 127.0.0.1 -Port 7897 -InformationLevel Quiet` 返回 `True`。这只证明本机端口当时可连接，不证明 API route 或 TLS/provider 可用。未发 API 请求、未生成新材料、未做 live route confirmation。现有单 unit contract-smoke fixture 仍不是资格数据。
- `当前实现边界` 当前有 API reviewer 与 blind adjudicator caller，没有 API source/candidate generator。Scorer 按 `unit_id` 聚类计数，API key 要求 adjudicator 对每个 unit 声明独立性并说明依据；代码尚无生成来源回执或跨 unit 语义重复审计。不同 ID 不足以证明独立故事。上述回归不证明真实 route、held-out 独立性或真实质量。
- `已复核（当前非秘密 API Pool 诊断）` 本轮重跑 `diagnose_api_pool()` 返回 25 项；role 仍归并为两组：`INITIAL_MODEL` 与处理角色共用一条 route，`FINAL_REVIEW_MODEL` 与 `KNOWLEDGE_REVIEW_MODEL` 共用另一条。两条 Provider 记录声明同一组 grants：`source_text`、`translation_text`、`book_knowledge`。诊断不读取凭据；输出仅含 role 分组、grant 类别和数量，未打印 endpoint/model。没有独立第三 route，也无需新增 route。23:29 CST 本机 TCP 端口复查通过，未做 route 请求。
- `route 决定` 用户此前选择“用现有的” API routes；沿用 API Pool 已配置的 generation/adjudicator route 和 reviewer route，不新增第三条 route。当前本机 profile 的非秘密诊断显示 adjudicator 与 reviewer 绑定到不同 route slots；运行前仍须重验当前 profile binding 与 grants。生成与 adjudication 可复用现有 generation/adjudicator route，reviewer 保持独立。
- `待决数据合同（实施前）` 方案比较与代码影响见[决策记录](../docs/decisions/README.md#api-generated-held-out-provenance-contract)：A. packet v2 内嵌 API generation manifest，key/report 绑定 packet-bound 的全体 unit AI independence audit receipt（推荐）；B. packet v1 加 digest-bound sidecar；C. 只保留现有 unit 声明（仅 development smoke，不能 qualification）。实施涉及 packet validator、reviewer request/hash、result lock、key strict validator/builder、qualification aggregate 与 recovery tests。用户确认 API 可用于生成测试材料及沿用现有 grants，但尚未选择该数据合同；收到选择前不改 schema。任一方案均沿用现有 grants，不扩大授权。
- `已核对（本地错误边界）` `_strict_object_json()` 将无效 JSON/文本/对象结构转成不含响应正文的 `HeldOutRunnerError`；`_validate_unit_result()` 以静态错误拒绝 schema、绑定或 case 覆盖问题。协议层另有连接、HTTP 状态及响应解析异常类型。此前探测只记录异常类型，所以具体失败分支仍未知。
- 下一步原子动作：用户选定数据合同后实现来源回执和全 held-out 集跨 unit 独立性审计合同/拒绝测试；生成 trace 至少绑定 source/candidate 内容摘要、生成 request 摘要及 route 摘要。之后用全新 synthetic packet/unit/intent 调用 API Pool held-out adjudication runner，禁用重试；检查响应 JSON、adjudicator result schema、request digest 绑定及全 packet key 覆盖。成功只确认该次协议调用可用，不构成 route qualification。旧 `sent_unknown` intent 不得重放。
- 其后：通过 API 生成足量且经独立性审计的 held-out units；保持 reviewer 与 adjudicator route/payload 隔离；冻结 route-specific evaluation config；一次性完成 AI-blind key、reviewer results 与 qualification。production issuer、bundle-bound reviewed full-book Knowledge、真实翻译与 AI/reader 质量验收仍未完成。

## 2026-12-13 adjudicator API protocol probe

- 当前 checkout 仍为 `codex/translation-workflow-audit-20261117` / `d418ec745130e46c523dcc2f94b546b071ba5c3e`；本轮前已有的 mixed tracked/untracked edits 全部保留。
- 只读加载现有 API Pool profile 后，route 解析通过：reviewer=`openai-responses`，adjudicator=`openai-compatible-chat`，两 route 不同，且都声明现有 `source_text`、`translation_text`、`book_knowledge` grants。未输出 endpoint、profile 私有值或凭据。
- 依据用户确认的 API-only 路线，对一个全新 ID 的单 unit 合成日中样本调用 `run_held_out_api_adjudication()`；使用现有 API Pool role、payload-bound S2 A permit、进程内 Clash 代理和 `max_retries=0`。没有作品内容或本地 AI。
- 结果未通过：调用抛出 `HeldOutRunnerError`，没有创建 unit result 或 answer key。命令只记录异常类型，没有保留或输出响应正文/具体异常消息，因此具体失败分支未知；不得声称 route protocol 已确认。
- 临时 intent ledger 留有对应 `api_l2_held_out_adjudication` 的 `sent_unknown` marker。按 S2 A 规则，此 intent 永久不可重放；不能据 marker 推断服务端处理/usage，也不调查中转上游或账务。该目录在 `%TEMP%` 下，保留作恢复证据。
- 生产 content/reviewer/qualification/publication gates 继续 fail-closed。Held-out 数据、AI-blind key、route-specific frozen config、qualification、production issuer caller、reviewed full-book Knowledge 和真实试点验收仍未完成。
- 下一步原子动作：先用不含内容的本地源码/配置核对定位 `HeldOutRunnerError` 可能分支与 API protocol response parser；需要再次外发时使用全新 packet/unit/intent，并在运行前把异常分类以安全元数据记录下来。不得重用本次或 2026-12-12 的 intent。独立且足量的 held-out 样本仍需由 API 生成并按 story 聚类，不能把同一 story 的章节拆成多个单位。

## 2026-12-12 API L2 route caller v2 与 Receipt A

- 当前 checkout：分支 `codex/translation-workflow-audit-20261117`，HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，领先本地跟踪引用 6 个提交；一个 worktree。当前 `git status --porcelain` 有 32 个已修改 tracked 路径和 13 个 untracked paths（含新增 contract-smoke fixture）；原有混合工作区修改全部保留。未暂存、提交、重置或清理。
- 用户决策：只使用 API，不使用本地 AI；沿用已有 API Pool grants `source_text`、`translation_text`、`book_knowledge`；AI adjudicate taxonomy、labels、thresholds 和质量验收；生产发送/reviewer gate 已批准但须满足 fail-closed 前置。taxonomy 选 B，S2 permit 选 A，独立的 route qualification receipt 选 A（版本化 JSON + 严格重验）。不调查中转内部上游或历史账务。
- 已实现：`api_l2_held_out.py` 负责 held-out scorer/key 合同；`api_l2_held_out_runner.py` 提供当前 API Pool route-bound reviewer/adjudicator caller。每个 case/unit 使用无自动重试的 API protocol client 和 S2 A payload-bound one-shot permit。该 caller 只供隔离 L2 评测使用，尚无生产 translation workflow 调用点。
- 已实现：adjudication request/result schema v2 与 key schema v2 严格绑定 packet/unit/taxonomy/prompt/evaluation config/policy/adjudicator route 和 canonical request digest。响应必须回显相同 request digest；key 与 unit sidecar 恢复前按当前 route/config/request 重算，漂移则拒绝。Route receipt/report 仍为 unsigned JSON；不防本地篡改或旧本地状态 rollback。
- 已验证（RED/GREEN）：新增用例先因 v1 request、缺少响应绑定与未检查 config drift 而失败；实现后 reviewer/adjudicator 定向 11 项与 held-out scorer 19 项均通过。另有 `os._exit` 子进程在 mock response 校验后、unit 落盘前退出，恢复时 replay 被拒绝。
- 已验证（本次复验，2026-12-12 17:31 CST）：十模块命令 `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q` 通过 340 项，32.340 秒，退出码 0。覆盖拒绝、receipt/route/evidence 漂移、intent 重放、线程/进程并发、`os._exit` 后恢复和 fail-closed gate。Git `safe.directory` 仅通过当前 PowerShell 进程的 `GIT_CONFIG_*` 传给测试及子进程；未改全局配置。测试只使用合成数据和本机 mock。
- 已验证（静态）：4 个触及的 Python 文件 `py_compile` 通过；`git diff --check` 退出码 0，仅报告另外两份既有修改 Python 文件的 CRLF/LF 规范化提示。
- 本次文档续办：同步 `README.md`、`.ai/PLAN.md`、`.ai/HANDOFF.md`、`docs/roadmap.md`、`docs/project-status.md`、`docs/development.md`、`docs/workspace-tools.md` 与 `docs/decisions/README.md` 的 route capability 状态。production workflow issuer、真实 held-out qualification 与真实翻译仍未完成。
- 已执行（2026-12-12 route capability）：在权限批准后，使用现有 API Pool grants、运行时凭据解析和 S2 A payload-bound one-shot permit，对两个已配置 role 各发送一次固定 synthetic-only 请求，`max_retries=0`。JOJO `FINAL_REVIEW_MODEL`（`openai-responses`）返回并通过严格结构校验的 1 case；JYQF `INITIAL_MODEL`（`openai-compatible-chat`）返回 `ApiProtocolResponseError`，没有协议有效结果，不重试。未读取或输出密钥；未发送作品正文、译文或知识库；未调查中转内部上游或历史账务。
- 已验证（发送恢复状态）：`%TEMP%\translatorai-api-route-capability-2026-12-12-run2` 保留 reviewer result 和 2 个 one-shot intent marker；adjudicator key 未生成。失败 route 的 intent 已消耗，恢复时不得用相同 scope 重发。首次沙箱内运行在凭据解析阶段返回 `CredentialStoreError`，尚未签发 permit/发出请求；权限批准后的第二次运行才完成两次单次尝试。
- 已验证（初始 held-out 夹具审计）：Gemini held-out fixture 是旧版 translation-review schema，2 cases `held-b-01`/`held-b-02`，无 API L2 `unit_id`；通用 key 混有 development/held-out IDs、无 split 且缺少一条 held-out item。`local_l2` 有 12-case development packet/key。离线调用 `validate_held_out_packet()` 对两种旧 packet 均按预期拒绝。初始盘点只读 metadata；之后新增的 smoke fixture 仅复制 source/candidate，不带 context、key 或 labels。
- 已验证（2026-12-12 contract smoke）：`tests/fixtures/api_l2_held_out_contract_smoke/held-out.packet.json` 通过 `validate_held_out_packet()`；2 个 chapter cases 共用 `story-contract-smoke-01`，packet/case 只含合同字段。Reviewer request builder 生成 2 个请求，均不含 unit assignment/key。Canonical packet SHA-256 为 `a5f0deb56a79d2e194a2e97a391a5b083f618d0deccfb1bff610671e0b082982`。该 fixture 只有 1 个 unit、没有 labels/key/results，只用于合同 smoke。
- 已验证（本轮测试）：`tests.test_api_l2_held_out` 20 项通过；十模块 synthetic/loopback regression 341 项通过、31.086 秒。覆盖拒绝、重放、线程/进程并发、普通进程崩溃恢复和 fail-closed gates。Git `safe.directory` 仅注入当前 PowerShell 进程及子进程；未改全局 Git 配置。无 API 请求、无本地 AI。
- 实现边界：API reviewer caller 不接收 key；adjudicator 请求不包含 reviewer results；scorer 先锁定 reviewer results 再读 key，已有 loopback regression 覆盖。OS-level ACL 未验证，不能声称任意同用户代码不可读本地 key。
- 冻结状态：taxonomy/rubric/thresholds v1 已冻结；route-specific evaluation config 尚未冻结。零漏报/零误报情景的样本量参考为 severe 59、major 29、minor 9、clean 59 个 independent units；出现错误时按实际计数计算 exact bounds。新 smoke fixture 有 2 个 cases、1 个 unit，且无 labels/key/results，不是 qualification data。JOJO reviewer 曾有一次合成响应通过校验；JYQF adjudicator 曾有一次 `ApiProtocolResponseError`，未重试；两者均不是 qualification。
- 未完成：与 development 分离且有足量独立单位的 held-out packet/key/results、有效 adjudicator route 的 AI key adjudication、route-specific qualification、production workflow issuer、bundle-bound reviewed full-book Knowledge、真实翻译与 AI 日中/reader 质量验收。生产 content/reviewer/qualification/publication gates 保持 fail-closed。用户已批准复用现有 API Pool grants、由 AI adjudicate taxonomy/labels/thresholds/质量，并批准生产发送与 reviewer gate 的方向；不调查中转内部上游或历史账务。
- metadata-only inventory 已完成：Gemini calibration development/held-out 各有 2 个 cases，声明 story IDs 分别为 `synthetic-blue-envelope` 和 `synthetic-red-ledger`；held-out 仅有 1 个 story/unit。`local_l2` 有 12 个 development cases，但不声明 story/unit IDs，独立性未知。当前材料不足以形成 qualification-ready held-out set。
- 本次续核（2026-12-12）：`rg --files tests/fixtures | rg -i '(packet|answer.?key|candidate|source|review|translation|evaluation)'` 列出 10 个相关 fixture 路径；没有发现此前 inventory 之外的 API L2 held-out packet/key。production call-site 搜索在 `pipeline.py`、`api_protocol_client.py` 和 `scripts/` 中没有 `issue_production_api_outbound_permit()` 调用；当前仅有 issuer 定义和测试引用，生产 workflow 仍未接线。
- 下一步原子动作：等待增加或明确指向具备独立来源依据的 held-out source/candidate units；保留 development/held-out split，不把同一 story 的章节拆成独立统计单位，也不把 local L2 development 重标。材料可用后，先按 schema/hash/unit contract 离线验收；再按顺序用已批准 API Pool grants 完成有效 adjudicator development call 并冻结 route/config，AI adjudicator 盲态制作 key，锁定 reviewer results 后一次性评分。不得重放已消耗 intent；route qualification/receipt 通过前不接 production issuer。

## 历史快照：2026-12-12 中转 API 本机连接边界

> 本节记录 receipt A 决策前的连接检查和 266 项测试状态；当前实现、验证和下一步以本文件顶部的最新快照为准。

- 当前现场：分支 `codex/translation-workflow-audit-20261117`，HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，领先本地跟踪引用 6 个提交；工作树含既存 tracked/untracked 修改，全部保留。未暂存、提交、重置或清理。
- 用户澄清：工作流通过现有 API Pool 配置调用中转 API；不要求调查中转服务的上游、最终转发商或此前请求的 usage/账务。S1 范围为核验本机 API 配置及到已配置中转 endpoint 的连接；不读取或输出凭据、不发送作品内容。现有 API Pool categories 继续限定为已批准的 `source_text`、`translation_text`、`book_knowledge`。
- `diagnose_api_pool()` 本轮只读检查返回 25 项：profile 结构有效、schema v14（代码支持 v15）、生成和审核职责已分配、协议声明为 `openai-compatible-chat` / `openai-responses`、未配置 fallback。诊断不读取凭据、不联网，也不验证 endpoint 连通性。
- `Get-NetTCPConnection -State Listen -LocalPort 7897` 未发现本地代理监听；依据仓库代理约定，当前不能继续进行代理连接检查。没有发起网络/API 请求，也没有本地 AI 推理。profile 结构有效不等于中转 endpoint 已连通。
- 旧 JOJO 502 与 JYQF timeout 仅保留为历史观测；不调查上游或历史账务，不重发未知请求、不重复 API probe。若后续需要真实 route qualification，结果绑定本机配置的中转 endpoint、protocol、model alias 和 profile digest；不声称识别或资格认证其内部上游。
- `已验证（2026-12-12）` S2 permit 五模块 synthetic runner 复验 266 项通过、19.023 秒；拒绝、重放、线程/进程并发、retry/fallback、崩溃恢复及 local-bundle reservation 均有覆盖。静态编译通过，`git diff --check` 退出 0；完整命令、范围和 CRLF 提示见[开发记录](../docs/development.md#2026-12-12-api-中转连接范围)。
- 仍缺 production issuer 对 verified run、approval、active grants/profile 和 qualified route 任一缺失时的 fail-closed 拒绝测试；通用 issuer 只接收预组装 binding，生产 workflow 无调用点。Route receipt 的 A/B/C 方案及适用场景见[决策记录](../docs/decisions/README.md#route-bound-qualification-receipt)，尚待用户选择；production gates 继续 fail-closed。
- 下一步：确定 receipt 信任格式后，记录设计并按选择实现严格 loader/revalidation 或冻结证据重算，再补 issuer 缺前置拒绝测试。中转连接检查须等用户启动仓库约定的 Clash 代理后再做；只验证到配置中转 endpoint 的网络/TLS 可达性，不检查其上游。

## 历史快照：2026-12-11 S2 logical-call ID 与 local run reservation 验收

> 本节记录 2026-12-11 的状态；当前范围、代理状态与下一步以本文件顶部的 2026-12-12 快照为准。

- 当前现场：分支 `codex/translation-workflow-audit-20261117`，HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，本地跟踪引用领先 6 个提交；Git 子命令通过单次 `-c safe.directory` 或 process-only `GIT_CONFIG_*` 处理 ownership，不修改全局配置。本轮不提交、暂存、重置或清理，保留混合工作树中所有既有修改。本轮新增 run reservation guard/lock 与跨进程回归。
- 用户决策：仅用 API、不使用本地 AI；复用已批准的 API Pool 类别 `source_text`、`translation_text`、`book_knowledge`；taxonomy 方案 B；taxonomy、labels、thresholds 与译文质量验收由 AI adjudicate。生产发送和 reviewer gate 方向已批准，但未完成资格条件前继续 fail-closed。S2 选 A：防普通进程崩溃后的重复发送；旧本地状态回滚不属于威胁范围。
- 已实现：`TranslationPipeline` 为 annotation、translation、每次 proofreading/reflection 和 polishing 生成稳定的 run/episode/stage/attempt ID；`UnifiedAgent.call()` 在 primary 与 fallback 期间绑定同一 ID；共享 permit consumer 在消费前检查活动 ID 与 permit intent 是否相同。阶段报告记录 ID，支持故障定位。
- 已实现：local-bundle 重叠 episode guard 不再只检查自动生成的 run ID；显式新 ID 同样拒绝与未完成 run 重叠。扫描与 `run_scope.json`/`run_state.json` 建立由 `Workflow/Runs/.local-run-reservation.lock` 串行化，锁只覆盖带选定话目范围的 local-bundle run；原 ID、原 scope 恢复仍允许。旧本地状态回滚不受此锁或 S2 A 保证。
- 已验证：五模块合成 runner `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow -q`：263 项通过，20.728 秒。覆盖 permit 拒绝、binding、重放、8 进程并发签发、单次消费、retry/fallback 拒绝、进程崩溃恢复，以及显式 run ID 重叠拒绝和受控双进程 episode reservation。测试只使用合成数据/本机 mock。
- 当前复验：同一五模块合成 runner 于 2026-12-11 02:28 CST 再次通过 263 项，用时 20.555 秒。确认普通进程 `os._exit` 后新进程无法重用已有 `sent_unknown` intent；8 个进程争用仅一份 permit；生产内容、API L2 qualification 与 publication gate 仍独立 fail-closed。未调用 Provider 或本地 AI。
- 最新复验（2026-12-11 04:05 CST）：五模块 synthetic runner 通过 266 项，用时 18.181 秒。首次重跑未向子进程传递 Git `safe.directory`，5 个源码扫描测试在 `git ls-files` 报 ownership 错误；使用 process-only `GIT_CONFIG_COUNT=1`、`GIT_CONFIG_KEY_0=safe.directory`、`GIT_CONFIG_VALUE_0=<本仓库路径>` 后全数通过，未修改全局 Git 配置。sync/async guarded HTTPX2 hooks、本机 `MockTransport` 与实际 OpenAI SDK mock 覆盖 synthetic-content 标记不能授权非 loopback 外发、SDK 首次 503 后自动 retry 被拒绝且仅发送一次；并覆盖 permit 拒绝、重放、线程/进程并发、adapter retry/fallback 与普通进程崩溃恢复。相关模块 `py_compile` 通过，`git diff --check` 退出 0（仅两个既存 CRLF 提示）。无 Provider 请求、无本地 AI。完整命令与边界见[开发验证](../docs/development.md#2026-12-11-synthetic-content-marker-isolation)。
- AI 工具状态（2026-12-11 本会话）：项目 `.codex/config.toml` 配置 `claude_mem_project` 与 `serena_project` 为 enabled、旧 `serena` 为 disabled；当前会话可用 Codex app 与 Claude-Mem，但未暴露 Serena namespace。未读命令参数/环境变量/凭据，未改工具配置。详细边界见[工作区与工具](../docs/workspace-tools.md#2026-12-11-本会话工具与项目配置复核)。
- S3 development seed：2026-12-11 Codex AI 二次复核确认原六条标签符合 taxonomy v1，随后新增并 adjudicate 六个合成 case；当前共 12 case、9 positive、8/10 finding code、severe 1 / major 7 / minor 1、clean 3。continuity/format 因 reviewer request 缺少版本化上下文/规则字段未造正例。不是独立 reviewer/gold 或 route qualification；明细见 [taxonomy coverage audit](../docs/evaluation/api-l2-finding-taxonomy-v1.md#development-seed-coverage-audit)。
- S3 verifier（2026-12-11 本轮复验）：`.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_evaluation -q` 运行 20 项通过（0.045s）；packet/key canonical digest 匹配 `5a0d73136af0f3eab8acf391ec0df181388dd804614528211fb831f2f9846fc7`。报告继续固定 `qualification_claim_allowed=false`。这是本地 synthetic development 验证，不是 route/API qualification。命令与边界见[开发验证](../docs/development.md#2026-12-11-api-l2-development-packet-expansion)。
- 静态检查：permit/transport 与测试模块 `py_compile` 通过。完整定向 runner 首次执行的 5 个 Git 源码扫描用例因子进程未继承 safe.directory 而报错；通过 `GIT_CONFIG_COUNT=1`、`GIT_CONFIG_KEY_0=safe.directory`、`GIT_CONFIG_VALUE_0=<本仓库路径>` 传递给本次 PowerShell 及子进程后全数通过，未修改全局 Git 配置。最新文档同步后 `git diff --check` 退出 0，仅有 `api_l2_evaluation.py` 与其测试文件的既存 CRLF 规范化提示；19 份变更 Markdown 的 295 个本地链接目标均存在。
- 未完成：仓库业务 workflow 尚无 `issue_api_outbound_permit()` 调用点；本地 API L2 evaluator 是离线 scorer/request builder，没有 API reviewer 发送入口。因此本轮 ID 接线只覆盖翻译阶段，尚未开放任何真实发送。route-bound qualification receipt 信任格式仍待单独选择，schema/loader 与 issuer 缺前置拒绝测试未实现。route-specific API L2 development/AI-blind held-out qualification、JOJO saved path/protocol/最终接收方、JYQF timeout 服务端状态/usage、短篇试点审核过的 bundle-bound full-book Knowledge、真实翻译和 AI 日中/reader 验收均未完成。生产内容、reviewer 与 publication gates 继续 fail-closed。
- 外部状态边界：用户确认 API 上游服务本身正常；本轮未发起网络探测。上游正常不等于已确认 JOJO 本地 saved path/protocol/最终接收方或单条 route 可用，也不对账 JYQF 未知 timeout 的服务端状态/usage；历史 JOJO 502 的具体原因仍未知，不归因于上游。未重复 JOJO probe，未重发 JYQF 未知 timeout，未调用 Provider 或本地 AI。
- S1 非秘密复核：2026-12-11 `diagnose_api_pool()` 返回 25 条；profile v14（代码支持 v15）、JYQF/JOJO role 声明、无 fallback 和已批准类别 grants 与前次一致。诊断测试本轮复验 41 项通过（4.631s），覆盖不读凭据、不联网及 URL path 脱敏。它只显示 endpoint origin，saved path、最终接收方、route 可用性和 JYQF timeout 服务端状态仍未知。详见[开发记录](../docs/development.md#2026-12-11-api-pool-metadata-recheck)。
- 本轮只读契约核对：runner 重验 verified bundle/plan、完整 review 与 approval、全书 Knowledge、选话范围及 run state；API Pool role/grant 验证类别并将 active profile digest 与 policy 放入运行环境。通用 `issue_api_outbound_permit()` 仅接受预组装 binding，不重载这些证据。当前没有 route-bound qualification-receipt schema/loader，也没有 production issuer caller 或 API reviewer sender；已有 content/L2/publication gates 在 synthetic mode 外独立拒绝。
- 全量验证续验：`.venv\Scripts\python.exe scripts\run_unit_tests.py` 收集 1,899 项，1,886 通过、11 跳过、2 个 Windows Credential Manager 合成往返测试错误码 1312；沙箱外重跑被安全审批拒绝，因为会写入/删除宿主 Windows 凭据项，不尝试旁路，2 项保持未验证。`.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback E2E 全通过，282.212 秒，退出码 0；请求只到本机 mock `127.0.0.1`，负向 fixture 的 tracebacks 为预期。无 Provider 或本地 AI 调用。
- 下一步原子动作：S2 permit 威胁模型 A 已定，拒绝/重放/并发/恢复及 OpenAI SDK retry 共享 gate 测试通过；route qualification receipt 的信任格式是独立决策，仍须选择后再定义 loader，并补 verified run、approval、active grants/profile、qualified route 任一缺失时的 issuer 拒绝测试。continuity/format positive cases 暂不编造，需要先版本化 reviewer request context。用脱敏资料核对 JOJO saved path/protocol/最终接收方及 JYQF timeout 服务端终态/usage 时，不重复 JOJO probe、不重发 JYQF 请求。只有证据链与 route qualification 可验证后，才考虑添加 workflow issuer caller；当前 production gates 继续 fail-closed。详见[开发验证](../docs/development.md#2026-12-11-production-issuer-prerequisite-audit)、[路线图](../docs/roadmap.md#下一步小批次推进)与[taxonomy coverage audit](../docs/evaluation/api-l2-finding-taxonomy-v1.md#development-seed-coverage-audit)。

## 历史快照：2026-12-10 S2 permit 与 issuer 调用链审计

> 本节只记录该时间点的状态与下一步；当前决策、未完成项和恢复动作以本文件顶部的 2026-12-11 快照为准。下方历史待办保留作审计线索，不应作为当前指令执行。

- 当前现场（2026-12-10）：分支 `codex/translation-workflow-audit-20261117`，HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，领先本地远端跟踪引用 6 个提交；未 fetch，远端状态未知。当前有 28 个已修改 tracked 文件、5 个 untracked 路径；全部保留，未暂存、提交、重置或清理。仓库 owner SID 与执行进程不同，普通 Git 查询报 dubious ownership；只读查询使用单次 `-c safe.directory`，未改全局配置。
- 用户决策：仅用 API、不用本地 AI；复用已批准的 API Pool grants（`source_text`、`translation_text`、`book_knowledge`）；AI adjudicate taxonomy/labels/阈值/质量验收；API-only 生产发送与 reviewer gate 方向已批准。S2 选择 A：短期 permit 只在内存；普通进程崩溃后未知请求不自动重发；恢复旧本地状态造成 intent 回滚明确不在威胁范围。taxonomy 的 B 与 permit 的 A 是两个独立决策。
- 已实现：新增 `api_outbound_permit.py`，binding 覆盖 intent/run、bundle/approval/policy/profile digest、Provider/endpoint/protocol/model、grants、operation、精确序列化 body digest 和 expiry。签发前用 create-only `O_EXCL` intent 文件记录 `sent_unknown`，只含摘要/枚举元数据、不存正文或 permit；flush + `fsync` 后才返回内存 permit。已存在 intent 拒绝重放；同进程 permit 由 lock 单次消费；ContextVar 把实际 binding 交给共享 network gate。HTTPX sync/async hooks 和 aiohttp `_request_json` 均调用此 gate。
- 门禁边界：当前业务 workflow 没有 `issue_api_outbound_permit` 调用点；生产内容预检仍 fail-closed，API L2 qualification 与 publication gate 独立 fail-closed。新 permit 核心不代表可发真实内容，不代表 route-qualified，也不具备旧本地状态回滚防护。
- issuer 调用链审计：`scripts/run_kakuyomu_workflow.py` 核验 bundle/plan/review/approval/full-book summary/run 后调用 `TranslationPipeline.run_all()`；后者逐话执行 annotation、初译、proofreading（多次 attempt）、可选 reflection 和 polishing。当前 `run_scope.json` 没有 provider stage/request ordinal；`UnifiedAgent.call()` 与 adapter 还有 retry/fallback 路径。要接线，intent ID 须跨崩溃/恢复保持为同一逻辑请求，并区分 run、episode 或 evaluation case、stage、attempt；自动 retry/fallback 不得创建新 intent。`require_outbound_content_safety()` 仍在传输前拒绝非合成请求，因此仅添加 issuer 调用点不会开启发送。详细依据见[issuer 接线边界](../docs/development.md#2026-12-10-s2-workflow-issuer-integration-boundary)。
- 本轮验证：`.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_outbound_permit tests.test_outbound_content_safety tests.test_api_protocols -q`：45 项通过（11.994 秒），覆盖无 permit、body/route/grant/expiry 变化、重复与并发 intent 签发、同 permit 并发单次消费、HTTPX sync/async hook 单次消费、aiohttp retry 拒绝、ApiProtocolClient 收到本机 mock 503 后在第二次网络请求前因 permit 重放被拒绝、生产内容/L2/publication gate 独立拒绝，以及通过共享发送 gate 消费许可后子进程异常退出、重启后同 intent 拒绝重放。沙箱内 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 的两个 Windows Credential Manager 合成往返用例报错码 1312；相同命令在沙箱外复验退出码 0：1,887 项，1,876 通过、11 跳过（208.547 秒）。`.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback E2E 曾在本次 permit 生产源码改动后通过（294.307 秒，退出码 0）；本轮后续只改测试和文档。E2E negative cases 会打印预期 pipeline traceback；请求仅发往 `127.0.0.1` mock。`py_compile` 涉及的 5 个实现/测试模块通过；`git diff --check` 退出 0，仅提示两个既有修改文件有 CRLF→LF 规范化提示；19 份变更 Markdown 的本地链接目标检查为 0 缺失。没有真实 Provider 请求、没有本地 AI 推理。
- 本次 route 复核：再次运行文档记录的非秘密 `diagnose_api_pool()` 命令，`diagnostic_count=25`，无凭据读取与网络请求。profile 仍为 schema v14（代码支持 v15）；生成/知识职责指向 JYQF chat，终审/知识审核指向 JOJO Responses；无 fallback；两条 grant 类别仍为已批准的 `source_text`、`translation_text`、`book_knowledge`。类别授权不待重复确认；诊断只显示 origin，不含保存的完整 path；能力来源仍 unknown，JOJO 声明核验日期 `2026-12-12` 晚于当前日期 `2026-12-10`。
- route 状态：用户说明 API 上游服务正常；此信息未由本工作区独立验证，当前 JOJO HTTP 502 不归因于上游。JOJO saved path/protocol/最终接收方仍待配置所有者或脱敏资料核实；JYQF timeout 服务端执行与 usage 未知。不得重发未知请求，也不重复未变化的 JOJO probe。
- 本次只读复核：非秘密 API Pool diagnostics 仍为 25 项，profile v14、JYQF chat/JOJO Responses、无 fallback、现有三类 grants；plan-only 为 `ready_for_review`、4/4 verified sources、同一 SHA-256，网络/Provider/写入均为 0、未包含 source text。
- 下一步：配置所有者只需补充尚未由仓库安全诊断证明的非秘密 route 事实：JOJO saved path/protocol/最终接收方；JYQF timeout 对应 request ID、服务端终态和 usage/cost。不要重复确认已批准的 API Pool 类别 grants，不重复 JOJO probe、不重发未知 JYQF 请求。逻辑请求 ID helper 与 68 项拒绝/重放/并发/恢复测试已完成；下一步接入 synthetic API L2 evaluation 和 verified translation run 的调用上下文，并验证 SDK/adapter retry 与 fallback 复用同一 intent。`require_outbound_content_safety()`、route qualification、reviewer 与 publication 在各自证据满足前保持 fail-closed。
- 准确断点：S2 A permit 核心、稳定 ID helper、选话 run 恢复保护及 68 项定向验收完成；production issuer 调用点、API L2 route development/AI-blind held-out qualification、完整 Knowledge 与真实翻译验收未完成。恢复后第一条命令：`git status --short --branch`（如遇 ownership 限制，使用单次 `git -c safe.directory=... status --short --branch`）；随后按本节末尾的 `rg` 命令核对最小调用上下文接线点。历史段落中“permit 未选择”仅是当时快照。

## 历史快照：2026-12-10 local bundle run 恢复防重复

- 本次在 `scripts/run_kakuyomu_workflow.py` 增加 local bundle selected-episode 防误建新 run：同 work/plan 下存在 `running` 且 episode scope 重叠时，必须提供原 run ID；scope 缺失、损坏或 run-state ID 与目录不符时拒绝。非重叠 scope 可独立启动。该扫描保护只覆盖持久化 episode scope 的 local bundle workflow，不是生产 permit issuer，也没有提供跨进程原子 reservation。
- 新增 2 个拒绝回归及确定性 `logical_api_call_intent_id()` helper，ID 绑定 run、scope type/ID、stage、attempt，子进程复算相同身份得到相同 ID；helper 仍未接入翻译/API L2 调用点。定向组合命令 `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_outbound_permit tests.test_outbound_content_safety tests.test_api_protocols tests.test_kakuyomu_workflow -q` 在子进程继承 process-only Git `safe.directory` 配置后运行 68 项并通过（8.680 秒）。覆盖 permit 拒绝、binding 变化、并发签发/消费、重放与 retry 拒绝、子进程崩溃恢复，以及 run ID/episode scope 恢复；未调用 Provider。首次未向 Git 子进程传递 safe.directory 时有 5 个源码扫描用例报 dubious-ownership 错误，重跑全通过。
- 全量 1,887 单测、8 项 loopback E2E 和 permit 核心 45 项的记录来自本次 run guard 修改前的既有验证；本次尚未重跑全量和 E2E。production issuer 仍未接入，内容、API reviewer 与发布门禁继续 fail-closed。用户已批准现有 grants（`source_text`、`translation_text`、`book_knowledge`）、AI 质量 adjudication 和生产发送/reviewer gate 方向；类别授权不再待确认。用户报告上游正常，先前 JOJO 502 不归因于上游。
- 未完成：将稳定 logical-call ID helper 接入 API L2 development 与翻译 workflow 的调用上下文，并补 issuer 级恢复/retry/fallback 拒绝测试；route-specific API L2 development/AI-blind held-out qualification；配置所有者提供 JOJO saved path/protocol/最终接收方与 JYQF timeout 对应服务端状态/usage；bundle-bound reviewed full-book Knowledge；真实翻译和 AI 日中质量/EPUB-reader 验收。旧本地状态回滚不在威胁范围；不得重发未知 JYQF timeout 或重复 JOJO probe。
- 下一步原子动作：先运行 `git -c safe.directory='D:/OWN/Programming/AI/TranslatorAI/Light Novel Translation Workflow System' status --short --branch`，再以 `rg -n "class UnifiedAgent|async def call|def _begin_stage_attempt|async def run_chapter|async def run_all|profile_sha256|TRANSLATION_RUN_ID" pipeline.py api_pool_runtime.py scripts/run_kakuyomu_workflow.py` 复核 provider call context 的最小接入点。stage report 只在章节结束/失败时写入，进程崩溃续跑时已存在的 `sent_unknown` 必须拒绝重发。production gate 在 qualification 与当前 route 证据齐全前保持关闭。

## 历史快照：2026-12-10 API L2 taxonomy v1（S2 permit 决策前）

- 当前现场：分支 `codex/translation-workflow-audit-20261117`，HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，相对本地远端跟踪引用领先 6 个提交；未 fetch，远端状态未知。续办开始时有 25 个已修改跟踪文件、2 个未跟踪路径；本次添加 runner 与回归测试后为 26 个已修改跟踪文件、2 个未跟踪路径。过程中保留既有工作，未覆盖、暂存、提交或清理。
- 用户决策：仅使用 API；沿用现有 API Pool grants，类别范围为 `source_text`、`translation_text`、`book_knowledge`；taxonomy、development labels、质量阈值及质量验收由 AI adjudicate；API-only 生产发送与 reviewer gate 方向已批准。此处的批准不代表 route 已验证或 API L2 已 qualify。
- 已完成：taxonomy v1（10 个 finding codes、严重度、stage/check mapping、边界规则及预登记阈值）；六个 synthetic development cases 的 finding 与 verdict AI adjudication；result schema v4、answer-key schema v3、report v4；answer key 绑定 canonical packet digest、每条 result 绑定 case 与完整 reviewer-request digest；development-only scorer。摘要不证明 route/model 身份或响应来源。`qualification_claim_allowed` 固定为 `false`。旧方案草案已标为 superseded。
- 门禁事实：per-route provider policy 会检查请求类别；S2 的 bundle/policy/route/payload 绑定一次性 permit 尚未实现。Provider、AI L2 reviewer、发送及发布入口仍 fail-closed。本轮唯一外部请求是 JOJO saved-route 的固定 synthetic probe，经本地代理返回 HTTP 502；CLI 未报告 usage 或显示响应正文。未发送作品内容、未运行本地模型；`--probe-saved` 使用已保存凭据引用认证请求，但本会话未查看、显示或记录凭据值；未发布/部署。
- 续办只读复核（2026-12-10）：重新执行非秘密 `diagnose_api_pool()` 检查，结果仍为 2 条 Provider grant 记录，类别集合均为 `source_text`、`translation_text`、`book_knowledge`；未发网络请求。用户注释中的 B 确认版本化 API L2 taxonomy 方案，S2 permit A/B/C 仍未选择。
- 试点再次复验（2026-12-10）：按 `docs/development.md` 记录的参数重跑 `scripts/run_kakuyomu_workflow.py --plan-only`，仍为 `ready_for_review`、4/4 verified sources，SHA-256 `d2c336ea83b6151be5a4ef94f13b610d524c4e121406d0bb5e0d1b5b7676fa8f`；网络请求、Provider 调用、写入为 0，source text 未进入报告。试点 `Knowledge/`、`Workflow/Approvals/`、`Workflow/Runs/` 仍不存在。
- S2 续办核查（2026-12-10）：`credential_store.py` 可通过 OS 凭据服务保管独立密钥；当前无 permit 签名/消费实现。HTTPX request hooks 与 `api_protocol_client.py` 的 aiohttp 路径分离，必须一并覆盖。该 adapter 默认重试为 0，但可显式启用重试；`pipeline.py` 也有可选 fallback。A 方案若入选，须禁用 permit 请求的自动重试/fallback，并持久化 run-bound outbound intent，以免进程崩溃后未知请求被自动重发；旧 run 状态回滚的威胁边界也待定。B 的本地消费状态还需处理并发、未知结果和旧状态恢复；详情见[开发记录](../docs/development.md#2026-12-10-s2-permit-feasibility-audit)。
- 当前 route 快照（2026-12-10）：非秘密 diagnostics 确认 profile v14（有效但旧于代码 v15），生成 route 配置为 JYQF/chat、终审与知识审核为 JOJO/Responses；无 fallback。类别与用户授权一致，但不证明上游或 route 可用。JOJO 服务方文档声明 Responses 使用 `/v1` base URL；当前 saved-route fixed probe 返回 HTTP 502，safe diagnostics 隐去完整 base path，usage 未报告。JOJO profile 的来源核验日期仍声明为未来 2026-12-12，能力登记未认证；详见[开发与验证](../docs/development.md#2026-12-10-current-api-pool-snapshot)。
- 较早续办复核（2026-12-10，添加 runner 修复前）：Git 为同一分支和 HEAD、25 个已修改跟踪路径及 2 个未跟踪路径；`git worktree list` 仅列出当前工作树。重新运行 plan-only 为 `ready_for_review`、4/4 verified sources、同一 plan hash，`network_requests=0`、`provider_calls=0`、`filesystem_writes=0`、`source_text_included=false`；非秘密诊断见 2 条 grant 记录，类别集合未变。当前文件数见本节首条快照，为 26 个已修改跟踪文件、2 个未跟踪路径。
- 本轮再次通过 `.venv` 调用 `api_pool_diagnostics.diagnose_api_pool()`：仅读取非秘密 profile，不加载凭据、不联网。确认 profile schema v14 / code schema v15、两条 grant 类别一致、生成/知识 route 声明为 JYQF chat、审核 route 声明为 JOJO Responses；route 能力、上游、接收方和连通性仍未验证。
- 本次工具/会话依据：Serena 2.1.0 项目 `translatorai-workflow` 活跃、Python LSP ready；本次读取 Serena Instructions Manual 并复核配置。Claude-Mem `work_state_read` 与 `work_state_write` 可用，已更新当前项目清单；`smart_search` 因 tree-sitter CLI 缺失返回 0 个匹配，改用本地 `rg`，未运行修复/安装。Codex app 历史窗口范围见[工具记录](../docs/workspace-tools.md)；历史信息仅用于定位决策与风险，当前事实以代码、测试和验证结果为准。
- 本轮试点范围复核（2026-12-10）：当前短篇试点为 `projects/synthetic-lantern`，该路径下没有 `Knowledge/`。忽略区另一个项目 `projects/祝福のネトラレラ/Knowledge/` 有 reviewed summary/glossary 文件名，但未读取正文或核验 lineage，不能替代短篇试点知识。按计划记录的 `SourceArchive-v3` 与 `Translations` 根运行仓库 `--plan-only` 后，现行 4 话/4 source 计划为 `ready_for_review`，plan SHA-256 为 `d2c336ea83b6151be5a4ef94f13b610d524c4e121406d0bb5e0d1b5b7676fa8f`；无网络请求、Provider 调用、文件写入，report 不含 source text。绑定同一 plan hash 的 `machine_structural` review 为 4/4 mapping pass，4/4 AI-edition 与 4/4 human-edition decision pending；`Workflow/Approvals/`、`Workflow/Runs/` 均不存在。此处 edition review 不等同 API L2 qualification 或译文质量验收。细节见[开发与验证](../docs/development.md#2026-12-10-local-pilot-knowledge-scope)。
- 较早全量验证（2026-12-10、packet/case/request 内容绑定修复前）：`.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 1,871 项，1,860 通过、11 跳过、0 失败，用时 251.690 秒；`.venv\Scripts\python.exe tests\run_tests.py` 运行 8 项 loopback E2E，全部通过，用时 325.066 秒、退出码 0。E2E 有 mock 负向用例输出预期失败堆栈；网络请求均发往 `127.0.0.1`，未访问真实 Provider。该结果不验证后续 packet/case/request digest 绑定改动。
- 当前源码全量验证（2026-12-10、packet/case/request 内容绑定修复后）：`.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 1,875 项，1,864 通过、11 跳过、0 失败，用时 244.898 秒、退出码 0；`.venv\Scripts\python.exe tests\run_tests.py` 运行 8 项 loopback E2E，全部通过，用时 337.422 秒、退出码 0。E2E 负向用例会打印预期 pipeline failure traces，最终汇总 `OK`；可见 HTTP 请求只发往本机 mock `127.0.0.1`。这不验证真实 Provider、route、permit、API L2 qualification 或真实译文质量。
- 其他本轮检查：此前定向 `tests.test_outbound_content_safety` 10 项、`tests.test_kakuyomu_workflow` 17 项通过；`scripts/run_kakuyomu_workflow.py` `py_compile` 通过。local-bundle 缺 `--review/--human-index` 的参数路径返回 exit 2 和预期提示，未进入 workflow；5 个受影响文档链接目标存在。
- 文档续办修正（2026-12-10）：`docs/model-provider-configuration-plan.md` 的 S3d 当前步骤已与 AI-blind held-out 决定同步：AI adjudicator 依据冻结 rubric 裁定标签，对被测 API reviewer 输出保持盲态；key 隔离，锁定结果后才评分。旧 taxonomy 说明仍明确标为历史快照。此步骤和隔离设施尚未实现；本轮只做文档修改，未调用 API 或本地模型。
- S3a evaluator 内容绑定修正（2026-12-10）：同 ID packet/case 内容变更原可复用旧 key/result；现 answer-key schema v3 绑定完整 packet 的 canonical SHA-256，reviewer result schema v4 绑定 case 与完整请求（prompt、rubric、taxonomy、schema、case）的 canonical SHA-256，report schema v4 输出 packet 内容摘要。19 项 `tests.test_api_l2_evaluation` 通过，覆盖 packet/key、case/result、request/result 绑定，并验证 scorer 拒绝过期 request 摘要；packet/key 变更前回归曾按预期失败。摘要不认证 provider/route/model 或响应来源；evaluator 仍是本地 development-only，不执行 API 调用或本地推理。
- 本次续办验证（2026-12-10）：`.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_evaluation -q` 19 项通过；`.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_protocols -q` 23 项通过。直接运行 `python -m unittest tests.test_api_protocols -v` 有 7 项被 outbound safety gate 拒绝（缺 synthetic-mode marker），改用仓库 runner 后通过。两模块 `py_compile` 通过；`git diff --check` 退出 0，但提示两个 Python 文件下一次 Git 写入会将 CRLF 转为 LF，未执行行尾批量转换。当前源码全量单测和 E2E 已通过，具体计数见上一条；最近一次 18 份活动 Markdown 的 280 个本地链接目标检查全通过。
- 本次续办修复与复验（2026-12-10）：核实 synthetic-mode runner 只设置当前进程的 `builtins` 标记，子进程无法继承；标准 unit/E2E 外层 runner 注入环境变量因此未覆盖直接调用包装器的场景。现包装器通过 `os.environ.setdefault` 设置两个 synthetic-only 环境标记，保留显式 `0`/空值拒绝。新增独立子进程回归验证标记继承与显式拒绝。`.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_outbound_content_safety tests.test_api_l2_evaluation -q`：30 项通过、5.307 秒；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,876 项运行，1,865 通过、11 跳过、0 失败，243.416 秒；`.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback E2E 通过，328.076 秒、退出码 0。仅合成测试及 `127.0.0.1` mock；无真实 API 请求或本地推理。旧的 S3a 19 项和全量套件结果仍作为历史记录保留。
- 决策一致性复核（2026-12-10）：当前项目状态、路线图、API L2 评测方案、taxonomy v1 和决策记录均反映仅用 API、复用现有 grants、由 AI adjudicate taxonomy/labels/阈值/质量与交付验收，以及已批准 API-only 发送/reviewer gate 方向。旧“质量负责人核准”措辞仅在明确标记的 2026-12-09 历史提案中；当前 AI 评测结果、route-specific qualification 和真实试点验收仍未完成。试点 source-edition `pending` 决定与译文质量验收是不同门槛。taxonomy 方案 B 已选；S2 permit A/B/C 仍未选。复核未发现需改实现或更正活动文档的矛盾。
- 未完成：核实 JYQF 上次 timeout 的服务端执行/usage；通过配置所有者或合适的脱敏诊断核对 JOJO saved base path 与服务方 `/v1` 合同，并调查 HTTP 502 和实际 upstream；用户选择 S2 permit 的签发/消费机制后实现并验证；route 与 permit 前置满足后才做 API development 和 AI-blind、隔离 held-out qualification；随后准备 bundle-bound reviewed full-book knowledge，完成 AI 质量及 EPUB/目标 reader 验收。JYQF 未知 timeout 不重试，JOJO 502 未核实前不再 probe。
- 下一步原子动作：先读取非秘密 route diagnostics 并核对 JOJO saved base path/protocol 与 JYQF timeout/usage 的现有证据，不发网络请求；随后评估 permit issuer 接入 verified run/bundle、approval、当前 profile/grants 和 route qualification receipt 的最小闭环。逐条核查 HTTPX/aiohttp retry 与 fallback；无独立 permit 的再次发送必须拒绝。S1/S3 前置完成前生产 gate 保持 fail-closed。

## 历史快照：2026-12-10 项目自检与提交（HEAD dfedf765）

- 当前基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `dfedf765a260e9e43727d91c444668989cd169fd`；审阅开始时有 26 个已修改跟踪文件、12 个未跟踪路径，分支相对本地远端跟踪引用领先 5 个提交。本轮完整审阅并保留这些既有修改；提交后以 Git 状态为准。
- 关键修复：API L2 JSON loader 拒绝非有限及溢出浮点数；已保存 API 探针在确认前显示脱敏目标 origin。当前审计报告见[2026-12-10 项目自检](../docs/audits/2026-12-10-project-self-check.md)。
- 本轮没有新增或运行测试。`git diff --check`、9 个受影响生产 Python 文件 `py_compile`、`pip check`、20 份 Markdown 的 262 个本地链接目标均通过。未调用 Provider、未运行模型、未读取作品内容、profile 或凭据，未部署。
- 决策边界（截至 dfedf765）：本地 AI 分类/本地 AI L2 设计曾于 2026-12-09 获批，随后被 API-only 路线取代。taxonomy 方案 B 选择与 AI adjudication 发生在此历史快照之后；当前状态见本文件顶部快照。
- 待续项（截至 dfedf765）：核实 JYQF 未知超时的服务端状态和 usage、JOJO 实际 API 路径及最终接收方/上游；此后现有 API Pool grants 的授权范围已获用户确认，taxonomy、development 标注和阈值已由 AI adjudicate。当前剩余项见本文件顶部快照。
- 恢复命令：`git status --short --branch`，随后按[路线图](../docs/roadmap.md#下一步小批次推进)继续。

## 历史快照：2026-12-09 API 路线续办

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

## 历史未完成项（S2 permit 决策前；现状以顶部快照为准）

- S1 route 技术状态以顶部 2026-12-10 续办快照为准：JYQF 先前固定合成探针发生截断/客户端超时，服务端执行与 usage 未知；JOJO 2026-12-09 曾返回 HTTP 404，2026-12-10 当前 fixed probe 返回 HTTP 502，usage 未报告。JOJO saved base path、实际 protocol/最终接收方/upstream 仍未核实；JYQF 未知 timeout 不重试。
- S2 permit（当时快照）：现有 API Pool grants 的类别范围已获用户批准，当前诊断类别为 `source_text`、`translation_text`、`book_knowledge`；per-route policy 已执行类别检查。该快照形成时许可机制待选择；用户后来选择 A 并已实现核心，当前细节见顶部快照。Provider/review/publication 仍 fail-closed。
- S3 API L2：taxonomy v1、六个 synthetic development labels/verdicts、阈值、result v4/answer-key v3/report v4 与本地 scorer 已由 Codex AI adjudicate 并完成定向验证。Key 绑定 packet 内容摘要，result 绑定 case 与完整 request 内容摘要。摘要不证明 route/model 身份或响应来源。报告仍禁止 qualification claim；没有 API reviewer 输出、AI-blind held-out 或 route qualification。通用 Gemini key 在仓库可见，不能作为隔离 held-out key。
- 试点与交付：真实 Provider 翻译、AI 质量验收和 EPUB/目标 reader 检查均未完成。启动前需要 permit、route-specific API reviewer qualification、bundle-bound reviewed full-book Knowledge，并复核当前 route/model/tokenizer、可得 usage/费用与额度。金额预算上限按用户决定不设置。
- 当前请求记录与未完成项以本文件顶部续办快照为准：本轮仅有一次 JOJO 固定 synthetic probe（HTTP 502），没有真实翻译请求或本地模型推理；JYQF 先前 timeout 的服务端状态/usage 仍待核实，未知请求状态不重试。

## 历史后续工作边界（S2 permit 决策前）

1. （当时待办）用户选择 S2 permit A/B/C 并明确旧本地状态回滚是否属于威胁范围；后续已选择 A，旧状态 rollback 明确排除，核心测试结果见顶部快照。
2. （当时待办）按选择实现 permit 与拒绝、payload 篡改、重放、route/grant 变化及进程恢复验证；后续核心已完成，production gate 在 workflow issuer 与 route-specific qualification 完成前继续 fail-closed。
3. 核对 JYQF timeout 服务端状态/usage，以及 JOJO 支持的 protocol/path 和实际接收方/upstream；未知状态前不重发请求。
4. route 与适用 permit 条件满足后，以已批准 API Pool grants 运行合成 development；随后由 AI adjudicator 盲态裁定隔离 held-out labels，并对固定 route/config 做一次性 qualification。
5. 准备 bundle-bound reviewed full-book Knowledge，核对预算与运行边界，之后才进行受控单话试点、AI 质量验收和 EPUB/目标 reader 检查。
6. 每阶段更新[路线图](../docs/roadmap.md)、[开发与验证](../docs/development.md)和本交接；不把合成或 mock 结果写成真实内容资格。
