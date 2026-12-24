# 开发与验证

## 2026-12-25 当前 checkout

- `Git` 当前分支为 `codex/translation-workflow-audit-20261117`，代码基线为 `ed4417f4642f1cce60692606ff7f822d87bbbc44`，文档提交前工作树干净，与同名 origin tracking ref 对齐。
- `本地验证记录` 定向安全/翻译审核 runner 共 97 项通过、1 项 Windows 能力跳过；整仓单测为 2,020 项运行、11 项跳过、0 失败；loopback E2E 为 8 项通过。请求只到本机 loopback mock，不能证明真实 Provider、route 或 API L2 qualification。
- `远端验证` GitHub Actions run `51641186803` 绑定代码基线，在 Ubuntu/Windows Python 3.14 上的单测与 loopback E2E 均成功。CodeRabbit 检查为 `SKIPPED`。
- `PR 收尾` PR #72 已于 `2026-12-24T18:18:49Z` 合并到 `main`，合并提交为 `b70d0af717e15fb0c6f3fda2a957844af0d48a91`。GitHub `reviewDecision` 为空，`gh pr review 72 --approve` 被拒绝，因为当前账号是 PR 作者。该状态不影响合并事实，AI adjudication 也不替代正式读者验收或发布验收。
- `剩余门槛` API L2 qualification、production issuer、bundle-bound reviewed full-book Knowledge、真实翻译以及 AI/reader/EPUB 验收仍未完成，生产门禁保持 fail-closed。AI adjudication 用于减少日中评审人工干预，但不能替代正式 GitHub 审批、读者验收或发布验收。

## 2026-12-24 当前 venv 漏洞与许可证元数据复核

- `环境` 当前 Windows `.venv`；先确认本机 Clash `127.0.0.1:7897` 正在监听，再在同一进程设置 HTTP/HTTPS/ALL proxy。未加载项目 API credentials，也未访问 Provider。
- `漏洞扫描` `uvx --from pip-audit pip-audit --path .venv\Lib\site-packages`：exit 0，`No known vulnerabilities found`。工具依赖只进入临时 uvx 环境，没有改写项目 venv 或 `requirements.txt`。结果仅针对本机已安装 distribution 与扫描器可获取的公告数据；不证明 Ubuntu 环境、未来公告、未安装依赖或外部服务无风险。
- `许可证元数据盘点` 使用 `importlib.metadata` 读取本机已安装 distribution metadata：共 50 个；28 个有 SPDX `License-Expression`，18 个有传统 `License` 字段，21 个有 `License ::` classifier（集合重叠）；没有 distribution 同时缺少这三类字段。字段和 classifier 不是许可证全文或合规结论。
- `未完成` 仓库仍无 dependency lockfile；未逐项核对 50 个 distribution 的许可证全文、传递依赖来源、NOTICE 要求及项目分发义务。因此本地漏洞扫描通过不代表依赖或项目分发已完成法律审查。

## 2026-12-24 合成测试标记不能单独放行内容

- `发现与影响` 独立 AI 复核确认，只设置 `TRANSLATORAI_TEST_ALLOW_SYNTHETIC_CONTENT=1` 就能让本地发布门禁返回通过摘要；该环境值不要求 runner 身份或 loopback 标记。真实 Provider 网络请求仍由独立网络门禁拒绝，但本地发布入口可被环境变量单独绕过。
- `修复` `_test_content_enabled()` 与 `_test_loopback_enabled()` 现在都要求当前 Python 进程存在仓库 synthetic test runner 设置的 `builtins` 标记。环境变量可在 runner 模式中拒绝测试放行，但单独设置环境变量不能开启内容、发布或 loopback 许可。CLI 子进程测试通过测试 bootstrap 显式进入 runner 模式。
- `回归` 新用例先在仅设置两个环境标记、清除进程内 runner 标记时失败，再在修复后通过；`tests.test_outbound_content_safety` 14 项通过，`tests.test_translation_review` 83 项运行、1 项 Windows 能力跳过、0 失败。E2E 子进程现在通过专用测试 bootstrap 设置进程内 runner 标记；全量单测、loopback E2E 与双平台 CI 结果见下一条当前 checkout 记录。
- `当时 checkout 验证` 定向安全/翻译审核 runner 共 97 项通过、1 项 Windows 能力跳过；整仓 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 为 2,018 项运行、11 项跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py` 为 8 项 loopback E2E 通过。代码基线 `c85bc74` 已由 GitHub Actions run `51626625350` 在 Ubuntu/Windows Python 3.14 验证。当前 checkout 证据见[2026-12-25 当前 checkout](#2026-12-25-当前-checkout)。
- `当时 PR 收尾` PR #72 为 ready/open，`mergeable=CLEAN`，GitHub `reviewDecision` 为空。当前 PR 状态见本文件顶部。

## 2026-12-24 `a95de8d` 最终路径修复与双平台 CI

- `代码基线` `a95de8dafc05de11da93564e085e7322480e09f6`，分支 `codex/translation-workflow-audit-20261117`；该代码提交推送后与 origin tracking ref 对齐，后续提交仅更新文档。
- `修复` PR #72 的首轮 CI 确认 `tokenizers 1.0.0` 与项目调用的 0.x truncation API 不兼容，并发现 local bundle 在 Linux 将 Windows `human_root` 拼成混合分隔符。将依赖限定为 `tokenizers>=0.23.3,<1`，并按输入路径风格构造 `SOURCE_MAP.json` 路径。第一次修复在 Ubuntu 暴露 `PureWindowsPath.root` 将 `/tmp/...` 误判为 Windows 路径；移除该条件后，POSIX 根路径使用本机 `Path`，Windows 盘符或反斜杠路径继续使用 `PureWindowsPath`。
- `本机验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：2,017 项，11 skip，0 fail，236.558 秒；路径与 local bundle 定向测试 3 项通过；`pip check`、相关文件 `py_compile`、`git diff --check` 通过。`.venv\Scripts\python.exe tests\run_tests.py` 在 `b0859f4` 运行 8 项通过（262.620 秒）；最终 `a95de8d` 在 CI 两平台重新运行 E2E。
- `CI` GitHub Actions run `51605336681` 绑定 `a95de8d`：Ubuntu Python 3.14 单测与 loopback E2E 通过（3m04s）；Windows Python 3.14 单测与 loopback E2E 通过（6m55s）。较早 run `51603215494` 的 Ubuntu 单测曾失败于 POSIX path assertion；已在 `a95de8d` 修复并由上述 run 验证。
- `PR` 当时 #72 为 draft/open；CI 全绿，但 GitHub `reviewDecision` 为空。该段是历史快照，当前 PR 状态见本文件顶部的当前 PR 收尾记录。AI adjudication 不替代人类计划审批或 PR review。
- `依赖审计边界` 本机 venv 漏洞扫描与许可证元数据复核见本文件顶部最新记录；全量许可证文本和分发义务审查仍未完成。
- `项目边界` 未访问凭据、未发送真实 Provider 请求、未运行本地 AI。API L2 qualification、production issuer、bundle-bound reviewed full-book Knowledge、真实翻译及 AI/reader/EPUB 验收仍未完成；生产门禁 fail-closed。既有 9 与 7 个已消费 intents 不恢复、不重放；任何新 API batch 仍需单独明确授权。

## 2026-12-24 `a6c36b7` 时点完整回归（历史快照）

- `基线` 该次记录时的 HEAD 为 `a6c36b791d067dbf7dc5ad327e452510af585fba`；代码无改动，最近两笔提交仅为文档状态与依赖审计记录。route inventory 和 calibration CLI preflight 的最近代码提交为 `ae9cd9cb7392cb2cdd409b950842368d6ceca35a`。后续 `a95de8d` 路径修复与双平台验证见上方记录；此处测试结果不是后续 HEAD 的验证。
- `全量单测` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：2,016 项运行、11 项跳过、0 失败，246.647 秒，exit 0。
- `Loopback E2E` `.venv\Scripts\python.exe tests\run_tests.py`：8 项通过，272.700 秒，exit 0。请求只到本机临时 mock server；runner 输出的 content-filter 和段落错位异常来自预期拒绝夹具。
- `依赖/静态` `.venv\Scripts\python.exe -m pip check` 返回 `No broken requirements found.`；活动范围 61 份跟踪 Markdown 的 588 个本地链接/锚点检查为 0 缺失；`git diff --check` 通过。另修正一处活动 handoff 指向历史开发记录的失效锚点。该次记录时未改 Python 代码，未重跑 `py_compile`。
- `边界` 未读取 credentials/profile、未调用真实 Provider 或本地 AI。该回归只验证本机 synthetic/loopback 代码路径，不证明 API L2 route qualification、真实翻译质量或部署就绪。

## 2026-12-24 提交与文档基线复核

### `a6c36b7` 时点依赖快照（已由顶部当前复核更新）

- `Git` 当前代码基线 `ae9cd9cb7392cb2cdd409b950842368d6ceca35a` 已包含 calibration CLI 发送前置和 Provider route inventory 修正；该提交时工作树干净、相对本地 tracking ref ahead 8（未 fetch）。本记录所述代码验证针对该提交；后续活动文档同步不改变代码验证范围。
- `文档修正` README、project-status、roadmap、PLAN 与 HANDOFF 中仍将 `9a6f4f3` mixed worktree 描述为当前状态；现已对齐到 `ae9cd9c` 代码基线。既有历史审计不改写。
- `PR` GitHub 当前显示 PR #71 为 `MERGED`，合并时间 `2026-12-07T16:29:20Z`；`reviewDecision` 为空。正式审批不能在合并后补记为合并前审查。本轮未创建 PR 或推送本地 ahead commits。
- `配置事故边界` `C:\Users\AscAed\serena_config.yml` 不存在；`C:\Users\AscAed\.serena\serena_config.yml` 存在，但只检查其长度、属性及最后写入时间元数据，未读取、复制、修改或恢复。没有可信备份可用于还原误指路径的原内容。
- `当时的依赖复核` `requirements.txt` 无锁文件；Windows venv 中 8 个适用的直接依赖均有源码或测试导入点，Linux-only `keyring` 不适用于该环境，未发现可确认删除项。`pip check` 通过。该时点在线漏洞扫描因临时工具依赖下载超时而未完成；这不是“无漏洞”结果。该扫描状态已被本文件顶部 2026-12-24 当前 venv 复核更新。
- `当时的许可证边界` 只读检查 `tokenizers` metadata 时未发现 SPDX `License-Expression`，但发现 `Apache Software License` classifier；该观察不代表其无许可证或不合规。顶部当前复核盘点了 50 个 distribution 的三类元数据，但仍未核验许可证全文、传递依赖来源、NOTICE 要求或项目分发义务。

## 2026-12-24 calibration 拒绝/恢复离线续核

- `范围` 仅审阅当前 reviewer runner、拒绝/恢复测试、calibration CLI preflight 与活动状态摘要；没有加载 API Pool profile/credentials、调用 API、运行本地 AI 或读取失败 response。
- `代码依据` `run_held_out_api_reviewer()` 对已有 case sidecar 以完整 packet/config 重新验证；新 response 在 `_validated_results()` 拒绝后不会写 sidecar。失败 response 未保存，因此不能确认本次 live response 的具体不匹配字段，也没有依据放宽 validator。
- `新鲜回归` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner -q`：79 tests，20.086 秒，exit 0；覆盖 mismatch rejection、无效结果不落盘/不重放、并发 at-most-once 与已保存 sidecar 恢复。`.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_calibration_cli -q`：8 tests，0.036 秒，exit 0，覆盖发送前置与 fresh/resume 路径。
- `发送边界与工具` CLI no-send 只严格校验配置；send 要求显式 packet ID/output，fresh output 必须不存在，恢复须显式 `--resume-existing`，随后由 held-out runner 重验 packet/config/intent 绑定。route inventory test 将 AST 发现的 tracked Provider 调用计数与静态 manifest 做精确相等检查。当前 `.codex/config.toml` 元数据为 legacy `serena=false`、项目 `serena_project`/`claude_mem_project` 未显式设置 `enabled`；配置不证明工具启动，本轮未调用 Serena 或修改 MCP 设置。
- `额外静态回归` `tests.test_outbound_content_safety` 13 tests，3.861 秒，exit 0；calibration CLI、route inventory 与 safety 文件 `py_compile` 通过。9 份活动 Markdown 的 218 个相对本地链接目标均存在。
- `最终复验（2026-12-24）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_calibration_cli tests.test_outbound_content_safety tests.test_api_l2_held_out tests.test_api_l2_held_out_runner -q`：100 项通过，32.545 秒；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：2,016 项运行、11 项跳过、0 失败，269.035 秒；`.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback E2E 通过，270.480 秒。E2E 捕获的 content-filter 和段落错位异常属于预期拒绝夹具。`pip check` 与 `git diff --check` 通过；10 份改动/新增 Markdown 的 222 个本地链接和锚点复核通过。未访问凭据、真实 API 或本地 AI。
- `结论` 生产 gate 不变，保持 fail-closed。最新 calibration 的 7 个 `sent_unknown` intents 及 run2 的 9 个 intents 均消耗且不得恢复或重放。没有新的 live API 授权。
- `文档续核` 已同步 README、`.ai/PLAN.md`、项目现状、路线图和资格差距审计，并完成 mixed-diff、活动文档、MCP 元数据与本地链接终验。后续若继续资格评测，须先取得新 held-out qualification batch 的明确 API 授权。

## 2026-12-24 一次性 API synthetic calibration

- `授权` 用户明确批准一次性读取现有 API Pool 凭据并经本机代理发送 synthetic calibration。该授权只覆盖此小型 calibration，不代表 held-out qualification 或生产内容发送门禁开放。
- `输入/route` 使用 frozen config `scratch/api-l2/api-l2-qualification-config-v1-20261224.json`，canonical config digest `399ec9a6c5588588bee2886bf0c611aac0a18140f7d197340971967fe6190cff`；新 packet ID `api-l2-calibration-codex-approved-once-01` 与 fresh output `scratch/api-l2/calibration-codex-approved-once-01`。CLI 内置两条虚构 premise，计划为 2 story units/4 cases。命令进程设置 HTTP/HTTPS/ALL proxy 为 `http://127.0.0.1:7897`、本机地址 bypass，并移除两个 synthetic test bypass markers；仅在该命令进程内生效。
- `命令/结果` `.venv\Scripts\python.exe scripts\run_api_l2_calibration.py --config scratch\api-l2\api-l2-qualification-config-v1-20261224.json --packet-id api-l2-calibration-codex-approved-once-01 --output-dir scratch\api-l2\calibration-codex-approved-once-01 --send`，exit 1；CLI 报 `HeldOutRunnerError`，stage 为 `Held-out API reviewer result does not match its request.`。
- `落盘证据` packet、2 个 generated units、independence audit、2 个 adjudication units/key 均存在；reviewer 仅有 1 个有效 case sidecar。第二个 reviewer response 被严格拒绝，失败响应未保存或检查；另 2 个 reviewer cases 没有请求。没有 aggregate reviewer results、calibration summary、qualification score 或 route receipt。
- `intent` 新 ledger 有 7 个 `sent_unknown` intent（generation 2、audit 1、adjudication 2、reviewer 2）。全部按可能已发送处理，不恢复、不重试、不重放。响应 usage/relay billing 未由本轮证据确定；不对上游状态作判断。
- `本地合同复核` reviewer runner 在验证响应与 request binding 不匹配时、写入该 case sidecar 前拒绝。现有 `test_reviewer_rejects_mismatched_response_without_persisting_or_replaying`、`test_reviewer_resume_preserves_prior_sidecars_without_replay` 和并发测试覆盖拒绝、旧 sidecar 字节稳定、同 intent 不重放及并发最多一次；held-out/runner 两模块本轮 79 项全通过。由于失败响应没有保存，不能断定其具体不匹配字段；未发现可据此修改 validator 的证据。
- `评估` 本次确认 API request path 可返回到 reviewer 阶段，但严格 reviewer contract 未通过；这不是 route/model qualification。Config freeze 和本次成功到达 API response 均不证明模型质量。无本地 AI、无真实作品内容。
- `下一步` 继续本地 mixed-diff/文档审计；失败响应细节和当前 run 均不重放。任何全新 live batch 必须另行授权；生产 gates 继续 fail-closed。

## 2026-12-24 API L2 no-send 续核

- `命令` `.venv\Scripts\python.exe scripts\run_api_l2_calibration.py --config scratch\api-l2\api-l2-qualification-config-v1-20261224.json` 输出 canonical config digest `399ec9a6c5588588bee2886bf0c611aac0a18140f7d197340971967fe6190cff`、`status=validated_only`、`send_required=true`；无 `--send`，不读取 saved profile/credentials，不发 API。`--help` 确认 `--send` 会运行四阶段 calibration。
- `发送入口防误用` `--send` 现在必须显式给出 `--packet-id` 和 `--output-dir`；新批次目录必须不存在，已有目录只在显式 `--resume-existing` 时允许恢复。缺少参数、目录冲突、非法 packet ID/timeout 均在 profile/credential load 前拒绝。CLI suite 8 项通过，覆盖拒绝默认批次/旧目录、显式 fresh send 和显式 existing-scope resume。
- `样本计划核验` 用当前 `_validate_config()` 严格解析同一 frozen artifact，确认 severity minima `59/29/9/59`、10 个 finding codes 各至少 1 个正例；结合 positive-strata overlap 得 unique-unit 范围 118–156。对照 runner 调用点，`generation U + audit 1 + adjudication U + reviewer C` 得 `2U + C + 1`；单 case/unit 的逻辑请求范围为 355–469。该数字不估算 token、usage 或费用，也不授权发送。
- `回归` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner -q`：79 项通过，19.969 秒，exit 0，覆盖拒绝、重放、并发和恢复。
- `生产门禁回归` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_outbound_content_safety -q`：37 项通过，6.732 秒，exit 0。测试日志中的 `provider.invalid` 是 synthetic/mock route，不是外网请求。
- `调用链核验` `issue_production_api_outbound_permit()` 目前仅在 issuer 定义与测试中出现，没有 production translation workflow caller。路线图把 caller 接线放在 route qualification 成功之后；在完整 held-out/reviewer evidence 和真实 qualification receipt 缺失时，不提前接线，保持生产 fail-closed。
- `完整回归` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：2,016 项、11 skipped、0 failed（244.856 秒）；`.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback E2E 通过（268.408 秒）。日志中的 `provider.invalid` 与 `127.0.0.1` 均为测试 mock；E2E 捕获的 content-filter/schema 异常是预期拒绝夹具，runner exit 0。未发真实 API。
- `边界` 本轮未运行本地 AI 或读取凭据。先前一次性批准对应 run2，9 个 intents 已消耗且不重放；任何新 API calibration/held-out batch 仍需独立明确授权与 fresh packet/output/intents。生产门禁 fail-closed。

## 2026-12-24 提交后复验与 route manifest 修正

- `基线` 从 HEAD `9a6f4f3a65a47a0bd666ae3d1381a6163e18f805` 继续；当前代码改动仅为 `outbound_content_safety.py` 的 Provider-send route inventory。API-only、现有 API Pool grants 和生产 fail-closed 门禁不变。
- `发现` 首次在该 HEAD 运行 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 时，2,012 项中 1 项失败：`test_provider_send_route_manifest_matches_all_tracked_call_sites` 发现 `api_l2_held_out_runner.py` 的 `chat.completions.create` 未登记。该调用属于 route-bound held-out reviewer/adjudicator runner，代码路径在发送前仍经过 payload-bound one-shot permit 与 shared network-safety gate；差异是静态清单漏项，不是发现可绕过门禁的路径。
- `修正与定向验证` 将 `api_l2_held_out_runner.py: chat.completions.create = 1` 加入 `PROVIDER_SEND_ROUTE_MANIFEST`。原失败测试通过；完整 `tests.test_outbound_content_safety` 13 项通过，`py_compile outbound_content_safety.py tests\test_outbound_content_safety.py` 通过。
- `全量与 E2E` 修正后 `.venv\Scripts\python.exe scripts\run_unit_tests.py`：2,012 项运行、11 项跳过、0 失败，247.581 秒，exit 0；`.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback E2E 通过，282.572 秒，exit 0。HTTP 只发往仓库本机 mock；日志内 safety-filter、畸形响应和失败栈为预期负向夹具。
- `P1 config freeze` 在无 `--send` 情况下，以 credential-free profile loader 创建 ignored、create-only `scratch/api-l2/api-l2-qualification-config-v1-20261224.json`。Schema v3 strict calibration preflight 输出 `status=validated_only`、`send_required=true`；canonical config digest `399ec9a6c5588588bee2886bf0c611aac0a18140f7d197340971967fe6190cff`。它不是文件原始字节 SHA-256；preflight 从 JSON 内容重算并验证该 canonical digest。配置绑定 generation/audit/adjudication/reviewer routes、profile/policy/taxonomy digests、已存在三类 grants 和 sample minima。此处冻结本地 route/profile 与评测输入；它不是 route qualification 证明，也没有读取 key 或发送 API。
- `P1 route snapshot` 本地 secret-free diagnostics 确认 profile schema v14（当前支持 v15）、generation/adjudicator 为 JYQF `openai-compatible-chat`，reviewer 为 JOJO `openai-responses`；两 route 声明现有 `book_knowledge,source_text,translation_text` grants。JYQF tokenizer 记录为 approximate，JOJO tokenizer 为 unknown，能力/来源声明未远端核验。仅 TLS transport 检查通过，未验证 API protocol 或真实模型能力。
- `本轮离线续核` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner -q`：79 项通过（20.392 秒）。Calibration CLI strict no-send preflight 重算 canonical config digest `399ec9a6c5588588bee2886bf0c611aac0a18140f7d197340971967fe6190cff`，输出 `validated_only`、`send_required=true`。Raw artifact file SHA-256 不等于 canonical config digest；两者语义不同，文档按 canonical digest 记录。没有读取凭据或发送 API。
- `本机连接验证` 对 `jyqf.me:443` 与 `max2.jojocode.com:443` 分别通过本机代理 `127.0.0.1:7897` 建立 proxy CONNECT 并完成 TLS 1.2 handshake。只发 CONNECT、无 HTTP/API 请求、无 credentials；不验证 relay 内部上游或 Provider 服务能力。Windows curl 不支持尝试使用的 `--connect-only` 参数，随后改用 PowerShell `TcpClient` + `SslStream` 执行上述纯 CONNECT/TLS 检查。
- `文档/static checks` 62 份 Markdown 的 1,655 个本地链接目标均存在；新增活动文档锚点逐项核对。全仓 fragment 检查另报 59 个历史 anchor mismatch，全部来自未改动的 `docs/history/` 引用当前文档旧 heading；当前活动 Markdown 无 mismatch。`git diff --check` exit 0，仅既有 HANDOFF/PLAN CRLF normalization 警告。
- `边界` 未读取 saved API Pool profile/凭据，未发真实 API 请求、未运行本地 AI。测试通过不构成真实 route qualification、production issuer 接线或作品质量验收。现有 grants 继续复用；标签、阈值和质量由 AI adjudicate；9 个 run2 intents 不重放。新 API batch 仍须另行明确授权及 fresh packet/output/intents。
- `仍未完成` 足量独立 held-out、完整 reviewer results、one-shot route qualification、production workflow issuer caller、bundle-bound reviewed full-book Knowledge、真实翻译及 AI/reader/EPUB 验收。本地 qualification config v3 已冻结，但不代表 route 已 qualified；新 API batch 需单独授权。生产门禁继续 fail-closed。

## 2026-12-24 mixed-diff 自检续验

- `全量单测` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：2,012 项运行，11 项跳过，0 失败，284.804 秒，exit 0。该 runner 为子进程启用 synthetic content/loopback 标记；Git `safe.directory` 只通过本次进程环境传给子进程。
- `Loopback E2E` `.venv\Scripts\python.exe tests\run_tests.py`：8 项通过，281.860 秒，exit 0；mock server 绑定本机临时端口。日志中的 content-filter 子进程拒绝是预期拒绝路径，整个 E2E runner 通过。
- `静态验证` 从当前 diff 与未跟踪文件枚举 25 个变更 Python 文件，`.\.venv\Scripts\python.exe -m py_compile` 通过；`pip check` 输出 `No broken requirements found.`；检查 23 份修改/新增 Markdown 的相对本地目标，0 个缺失；`git diff --check` exit 0，仅有既存 CRLF/LF 规范化提示。
- `代码审阅` 两个独立只读 review slice 覆盖 API L2 held-out/config/qualification/permit contracts，以及 pipeline/protocol/safety/workflow integration；均未发现有证据支持的可复现门禁绕过、permit 重用或恢复重复发送缺陷。生产 issuer 尚无 workflow caller，因此获批 permit 下真实端到端发送未验证。
- `工作区` 审阅基线为 `d418ec745130e46c523dcc2f94b546b071ba5c3e`，开始时 32 个 modified tracked files 与 18 个 untracked paths；变更与 API L2 qualification、permit、pipeline/workflow 回归、配置/评测文档及工具环境记录相关。未包含 `.env` 或项目作品路径；保留既有 mixed changes。
- `未执行/限制` 未做真实 API、Provider、作品内容、凭据或本地 AI 操作；未做部署/reader/EPUB 验收。仓库没有 app package/deployment manifest，requirements 未锁定；没有足够证据做依赖升级或删除。route qualification、production issuer caller、完整 held-out 资格和真实作品质量验收仍未完成。
- `下一步` 先完成本轮 diff 与文档最终复核，再按工作区授权将相关现有改动整理提交；真实 API batch 不属于本轮，run2 已消耗 intents 不得重放。

## 2026-12-23 calibration CLI preflight 与全量单测续验

- `校验修复` 校准 CLI 在解析并确认发送参数前先校验 packet ID/timeout；无 `--send` 时不加载 saved profile。非法参数在 profile 读取和输出目录创建前失败。显式发送路径测试使用替身 runner，没有发网络请求。
- `定向验证` calibration CLI preflight 测试 4 项通过；完整单测 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 2,012 项，全部通过，11 项跳过，耗时 250.315 秒，退出码 0。期间打印的 usage 错误和模拟磁盘写入异常属于测试覆盖路径；最终汇总为 `OK`。
- `静态检查` `git diff --check` 退出码 0，仅报告既存 CRLF/LF 转换提示。工作树仍是广泛 mixed changes，保留未提交与未跟踪内容。
- `边界` 未读取 API Pool 凭据、未发真实 API 请求、未运行本地 AI。synthetic/loopback 测试不证明真实 route、API L2 qualification 或翻译质量。run2 的 9 个 intents 已消耗且不重放；新 API batch 仍需单独明确授权并使用 fresh packet/output/intents。
- `仍未完成` mixed diff 全审及全工作树链接终验、qualification-specific frozen config、足量独立 held-out 和完整 reviewer results、one-shot qualification、production workflow issuer caller、bundle-bound reviewed full-book Knowledge、真实翻译及 AI/reader/EPUB 验收。生产门禁继续 fail-closed。
- `下一步` 继续审阅尚未逐段核实的活动文档/配置与实现交界；最后检查全工作树 Markdown 链接、`git diff --check` 和 `git status --short --branch`，保留所有现有改动。

## 2026-12-23 mixed-diff 配置与校准入口续审

- `已复核` 按 handoff 断点检查 calibration config builder/runner、相关调用参数、`.codex/config.toml` 的工具配置边界，以及 README、项目状态、路线图、评测计划、local-source plan、审计快照与 `.ai/PLAN.md` 的当前/历史状态表达。生产 permit issuer 在源码中只有定义、没有非测试 workflow 调用点；production gates 继续 fail-closed。
- `已核实（run2 case 身份）` 只读取 ignored synthetic run2 packet 的 case ID 和 reviewer sidecar 的 `case_id` 字段：packet 含 `calibration_tide_major`，三个 sidecar 分别对应 `calibration_lantern_minor`、`calibration_lantern_clean`、`calibration_tide_clean`。因此缺失的是 `calibration_tide_major`；近期项目文档中的 case ID 一致。历史记忆索引中出现过 `calibration_tide_minor` 的表述，与本地 artifact 不符；未读取 reviewer response 正文或改写 ignored artifacts。
- `已验证（offline runner preflight）` `.venv\Scripts\python.exe scripts\run_api_l2_calibration.py --config scratch\api-l2\api-l2-qualification-plan-v1-20261223.json` 输出相同 config SHA-256、`status=validated_only`、`send_required=true`。没有传入 `--send`，未加载 saved profile/API Pool credentials、未发送请求；该 planning snapshot 仍不是资格配置或资格证据。
- `已验证（定向离线测试）` 重跑 7 个 sample-plan/config/scorer 合同测试，7 项通过（0.064 秒）。涉及 builder、runner、held-out scorer 的 4 个模块 `py_compile` 通过。
- `已检查` `git diff --check` 退出 0；仅有既有 CRLF/LF normalization 提示。本轮只读审阅和 dry-run 未发现需要改运行代码或校准产物的直接缺陷。
- `范围` 未读凭据或私有 profile 值、未发送 API、未运行本地 AI、未修改配置或 ignored artifacts；没有重跑全量测试/E2E。run2 的 9 个 intents 已消耗且不重放，任何新 API batch 仍需另行明确授权和全新 packet/output/intents。
- `下一步` 继续检查尚未逐段覆盖的 mixed diff 和活动文档/配置交界；之后做全工作树链接、diff 与状态终验。qualification-specific frozen config、足量独立 held-out、完整 reviewer results、one-shot qualification、production issuer caller、bundle-bound reviewed full-book Knowledge 和真实翻译/AI/reader/EPUB 验收仍未完成。

## 2026-12-23 评测文档、审计快照与 AI 计划续审

- `已复核` 对照 `.ai/PLAN.md`、`.ai/memory/lessons.md`、API L2 taxonomy v1/废弃草案、qualification sample plan v1、Gemini historical calibration 与 2026-12-10 audit snapshot 的当前差异。旧审计结论保留原基线和日期，没有被当作当前实现状态。
- `已修正文档冲突` `docs/model-provider-configuration-plan.md` 的总览表原把 API L2 calibration 标为 `未启动`，与其顶部 run2 摘要、roadmap 和本文件 calibration 记录冲突。现标为 `部分完成`，并写明 2-unit generation/audit/key 完成、reviewer 3/4 sidecar 有效、1 个响应被拒、9 个 intents 消耗且不重放，以及 qualification 仍未完成。
- `已核实（评测合同）` sample plan 的 59/29/9/59 为零错误场景参考值，不是任意结果下的无条件最低样本量；同一 story premise cluster 只能算一个 unit，所有 finding-code coverage 是每类至少一个独立正例 unit，跨 severity overlap 允许而 clean 与 positive 不重叠。对照 `api_l2_held_out.py` 的严格 config/scorer 验证、`api_l2_held_out_runner.py` 的 planned-strata preflight，以及已有测试的 overlap/minimum cases，文档计数口径一致。
- `已复核（本地 API 工具边界）` config builder 使用 credential-free saved-profile environment，仅用于绑定非秘密 route metadata 和 create-only config；calibration runner 仅在显式 `--send` 分支加载 API Pool runtime environment。此次未运行 builder 或发送分支，未加载凭据。
- `已核实（请求计划）` 文档公式 `2 * unit_count + case_count + 1` 与当前调用粒度一致：每 unit 一次 generation、一次 adjudication、整包一次 independence audit、每 case 一次 reviewer；这是逻辑请求数，不是 token、usage 或价格估算。
- `已核实（状态边界）` taxonomy v1 的 12 例是 development AI adjudications，不是独立 bilingual gold；旧 Gemini held-out packet 缺 API L2 `unit_id`，其通用 key 未声明 split；qualification-specific frozen config、足量独立 held-out、完整 reviewer results 与 one-shot qualification 仍未完成。既有 run2 的 9 个 `sent_unknown` intents 不重放，production gates 保持 fail-closed。
- `已验证（定向离线测试）` 运行 7 个配置/qualification plan/scorer unit tests：`.venv\Scripts\python.exe -m unittest tests.test_api_l2_held_out.ApiL2HeldOutTests.test_frozen_config_binds_all_api_stages_and_qualification_plan tests.test_api_l2_held_out.ApiL2HeldOutTests.test_scorer_rejects_underfilled_severity_and_clean_strata tests.test_api_l2_held_out.ApiL2HeldOutTests.test_scorer_counts_overlapping_cases_once_per_independent_unit tests.test_api_l2_held_out_runner.ApiL2HeldOutRunnerTests.test_qualification_plan_accepts_exact_minima_with_overlapping_strata tests.test_api_l2_held_out_runner.ApiL2HeldOutRunnerTests.test_qualification_severity_minimum_counts_independent_units tests.test_api_l2_held_out_runner.ApiL2HeldOutRunnerTests.test_qualification_clean_minimum_counts_independent_units tests.test_api_l2_held_out_runner.ApiL2HeldOutRunnerTests.test_qualification_finding_code_minimum_counts_independent_units -q`：7 项通过，0.057 秒。未执行真实 API。
- `已检查（本轮文档）` 对 10 份活动/历史 Markdown 检查 109 个相对本地链接目标，0 个缺失。`git diff --check` 退出 0；仅报告既有 CRLF/LF normalization 提示。
- `已验证（配置工具静态）` `.venv\Scripts\python.exe -m py_compile scripts\build_api_l2_evaluation_config.py scripts\run_api_l2_calibration.py api_l2_held_out.py api_l2_held_out_runner.py` 通过。修正模型/API 配置计划状态后，再检查 HANDOFF、开发记录与该配置计划共 82 个本地链接目标，0 个缺失。
- `范围` 本轮未重跑全量单测或 E2E；既有的 2,008 项全量单测记录与 391 项定向 synthetic/loopback 记录不是本轮结果。仅运行上述 7 个离线单元测试。未读取 API Pool 凭据或 saved profile、未发 API、未运行本地 AI、未改配置、未访问/修改 ignored scratch artifacts。
- `未完成/下一步` 尚未完成整个 mixed diff 的逐段复核；先审剩余未覆盖的配置/脚本/非评测活动文档交界，再做全工作树链接、差异和状态终验。资格材料及真实翻译/质量验收仍依赖另行明确授权的新 API batch、qualification evidence 与生产前置条件。

## 2026-12-23 本地 API L2 config snapshot 核验

- `已发现` ignored 文件 `scratch/api-l2/api-l2-evaluation-config-v4-20261223.json` 的文件摘要仍与历史记录相同（`6161cb64593ab1c9b317b476571256d4d38e9d73a9c199b0ec4787a50f089ba6`），但其顶层 schema 为 `translatorai.api-l2-evaluation-config.v2`。当前 `api_l2_held_out._validate_config()` 要求 v3，直接严格校验拒绝；文件名中的 v4 是 adjudication request/result 版本，不是 config schema 版本。
- `已验证` `scratch/api-l2/api-l2-qualification-plan-v1-20261223.json` 摘要仍为 `780281fdfde3e2037a3dffcc5280bbce48664a51653eec5c999f96dd340d7b7a`，顶层 schema v3，通过当前 `_validate_config()`。它是 route-bound planning snapshot，尚未确认成 qualification-specific frozen artifact。
- `已复验（本地回归）` 同一当前工作树十模块 synthetic/loopback 套件 `391 tests in 41.835s`，通过；覆盖 held-out runner、protocol、permit、安全 gate、pipeline 和 local-run workflow。请求只到 `provider.invalid` loopback mock，未读取凭据或访问真实 API。
- `已验证（本轮全量单测）` `.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 2,008 项、242.569 秒、exit 0。为避免重复全量运行，摘要包装器只输出 `Ran ...` 行，未保留 skipped 子计数；exit 0 表示该命令无失败/错误。runner 使用 synthetic/loopback 标记，没有真实 API 请求。
- `范围` 仅检查两个本地 JSON 文件的摘要、schema 和严格 validator；没有读取 saved profile/API Pool credentials，没有网络/API 请求或本地 AI。未改动 ignored files。
- `影响` 纠正 `.ai/PLAN.md`、handoff、project status、roadmap 和 model-provider plan 对旧快照的表述；不改变 qualification 或 production gates。

## 2026-12-23 API L2 拒绝与恢复续验

- `已复核（当前代码与测试）` 继续检查 held-out packet/config/key/result contracts、whole-packet independence audit、reviewer sidecar 恢复、one-shot scorer、route receipt、permit/intent ledger 与 production workflow 调用点。版本化 packet v3 generation manifest 绑定 API 生成路线/配置/请求摘要；key v4 绑定 packet、adjudicator 请求集合与整包 independence audit；route receipt v3 严格重验。旧本地状态回滚不属于已声明威胁范围。
- `已验证（本轮 synthetic/loopback）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_outbound_permit tests.test_route_qualification_receipt tests.test_api_l2_evaluation -q`：123 项通过，23.380 秒。覆盖拒绝、重放、并发、进程退出恢复、partial reviewer sidecar 恢复、adjudication key race 恢复、盲审 key/packet 绑定及 receipt prerequisite。日志中的 `provider.invalid` 是本机 loopback mock，不是真实 API。
- `已核实（门禁）` `issue_production_api_outbound_permit()` 在 permit 模块实现，但生产源码没有调用点；资格 packet、完整 reviewer results、qualification-specific config artifact 和 one-shot qualification 未完成。因此生产发送与发布门禁仍 fail-closed。
- `范围` 本轮未读取 API Pool 凭据或 saved profile、未发送 API 请求、未运行本地 AI；未创建资格材料或执行真实翻译。既有混合改动保持未提交。
- `未完成/下一步` 完整 mixed-diff 与活动文档差异审阅仍未结束。继续按 `git diff --name-only` 检查剩余文档/配置交界，只修有源码或测试证据的冲突；资格材料、生产 issuer workflow 接线、bundle-bound reviewed full-book Knowledge 和真实翻译/质量验收继续等待相应前置条件。

## 2026-12-23 活动状态文档续审

- `已复核` 按 handoff 断点逐段核对 README、decision index、API configuration plan、project status、roadmap、local-source plan 和 translation-system evaluation plan 的活动状态与当前实现边界。未发现需要改动代码的已证实缺陷；历史快照保留其原有时间与基线。
- `已校准` README 明确记录 v4 calibration reviewer 3/4 个 sidecar 通过、1/4 被拒且失败字段未知；roadmap 同步了 partial-sidecar recovery 与 8 项 loopback E2E 证据。API configuration plan 将早期 74 项记录标为历史 checkpoint，并链接到后续 391 项回归证据。
- `已验证（本地文档）` `git diff --check` 通过；对本轮更新 Markdown 的相对链接目标和本地标题锚点执行检查，结果记录于本次 handoff。此项不等于重新运行单测或 E2E。
- `范围` 本次仅做文档续审和状态表达校准；未读 API Pool 凭据、未发送 API 请求、未运行本地 AI，也未重跑测试。既有 mixed worktree 未提交、未清理。

## 2026-12-23 API L2 evaluation-document contract correction

- `已校准` Taxonomy v1 文档此前把旧 development seed 的 `id/source/candidate` 输入范围误写成当前 reviewer case contract，并据此称 continuity/format context 需另行升级合同。当前 packet v3 已包含五类版本化 review context；reviewer request 会携带 context 并将其纳入 case/request digest。taxonomy 文档现区分 development coverage gap 与当前 held-out request capability。
- `依据` `api_l2_held_out.py` 的 `_REVIEW_CONTEXT_FIELDS`、packet v3 validator 和 `build_held_out_reviewer_requests()`；`tests.test_api_l2_held_out.ApiL2HeldOutTests.test_reviewer_request_includes_packet_bound_review_context` 断言 context 被传入 reviewer request。此项为文档校准，不改变代码或资格门槛。
- `同组文档复核` `docs/translation-workflow.md` 曾把 production permit issuer 说成未实现。`api_outbound_permit.py` 已定义 `issue_production_api_outbound_permit()` 并由 route-receipt tests 验证前置条件拒绝/签发；未找到 production workflow 调用点。文档现区分 issuer 实现与 workflow 接线，资格缺失时仍 fail-closed。
- `已验证（定向 synthetic/loopback）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out -q`：38 项通过，1.866 秒；`... tests.test_route_qualification_receipt tests.test_api_outbound_permit -q`：24 项通过，3.558 秒。第二组的 `provider.invalid` 503/retry 是 mock 故障注入日志，不是真实请求；测试网络仅访问本机 mock。
- `文档检查` `.ai/HANDOFF.md`、taxonomy、development、translation-workflow 四份活动 Markdown 检查 76 个本地链接目标，0 个缺失；`git diff --check` 通过，仅有混合工作树既有 CRLF/LF 规范化提示。
- `未完成` 这次只覆盖相关评测合同及四份活动文档差异；尚未完成所有 mixed-diff 与历史审计文档逐段复核。既有 run2 intent 不重放；无本次真实 API 请求、凭据读取或本地 AI。

## 2026-12-23 架构、安全与工具文档交界复核

- `已复核` `docs/architecture.md` 与 `docs/security-notes.md` 将 permit core、route-receipt prerequisite issuer、reviewer/adjudicator caller 的已实现状态，与生产 workflow 无 issuer caller、qualification 未完成及 gates fail-closed 的差距分开表述。`api_outbound_permit.py` 的 issuer 只接受与 binding 匹配的 run/bundle/approval/policy/profile/grants，并重验 route receipt；非测试源码中搜索仅发现定义，无调用点。
- `已核对` `outbound_content_safety.PUBLICATION_ROUTE_MANIFEST` 有 7 项，与安全文档的“七类发布入口”一致；HTTPX2 与 aiohttp 请求均在共享发送安全检查路径，不能据此推断语义分类或真实 Provider 资格。
- `已核对（工具配置边界）` 使用 Python `tomllib` 仅核对 `.codex/config.toml` MCP section 与 `enabled` 字段存在性/值：旧 `serena` 为显式 false；`serena_project`、`claude_mem_project` 没有显式 `enabled` 字段。没有读取 command/args 值、环境变量或凭据；配置本身不证明服务启动或工具握手。
- `已复核` `docs/workspace-tools.md` 把 2026-12-23 工具发现与更早 Serena/MCP 实际会话记录按时间分别标注，并明确工具发现、配置和 MCP/LSP 连接是不同证据。本轮未进行 MCP handshake 或 LSP 查询，未改工具配置。
- `未发现新差异` 本次架构、安全、翻译流程和工具配置活动文档的审阅未发现其他可由当前源码证实的状态矛盾；审阅范围不包括其余所有活动 Markdown diff。
- `仍未完成` 资格材料/完整 reviewer/one-shot qualification、生产 workflow issuer 接线、bundle-bound reviewed full-book Knowledge、真实翻译与 AI/reader/EPUB 验收未完成；生产 gates 保持 fail-closed。未读凭据、未发真实 API、未运行本地 AI。

## 2026-12-23 API L2 mixed-diff continuation review

- `已复核（核心交界）` 对照当前未提交实现与测试，复核 API L2 config/packet/key/result contracts、route-bound caller、one-shot permit/intent ledger、HTTPX2/aiohttp shared gate、pipeline logical-call IDs、fallback/retry 拒绝、local-run reservation 和相关活动文档。范围内未确认新的可复现安全或合同缺陷。仓库不存在 `design/` 与 CLI 专用 `design/cli.md`，不能声称完成了这些设计文档的审查。
- `已验证（定向回归）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q`：391 项通过，39.961 秒。HTTP 请求仅由 `provider.invalid` loopback mock 响应；未读凭据、未发真实 API、未运行本地 AI。
- `静态验证` 受影响 Python modules `py_compile` 通过；`git diff --check` 通过，仅报告混合工作区既有 CRLF/LF 规范化提示。已校正 `.ai/PLAN.md` 将较早的 376 项称作“最新”的表述。
- `审查边界` 这是核心交界的继续审查，不代表逐段完成所有非核心文档差异审阅或全量测试。当前资格材料、完整 reviewer results、qualification-specific frozen config、one-shot qualification、production issuer 调用、bundle-bound reviewed full-book Knowledge、真实作品与 AI/reader/EPUB 验收仍未完成；生产门禁 fail-closed。run2 的 9 个 intent 已消耗且不得重放；任何新 API batch 仍需单独明确授权和 fresh packet/output/intents。

## 2026-12-23 workflow boundary review and regression rerun

- `已复验（当前 checkout）` 在 HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e` 上重新运行 S2 permit、route receipt、held-out runner/evaluator、protocol、content-safety 与 workflow 十模块 synthetic/loopback 回归：`Ran 391 tests in 57.435s ... OK`。命令级 Git `safe.directory` 仅传给本次进程及子进程。
- `已复核（代码与合同）` 检查 `outbound_content_safety.py`、`pipeline.py`、`scripts/run_kakuyomu_workflow.py`、held-out scorer/runner 与对应测试，并对照 `docs/architecture.md`、`docs/translation-workflow.md`、`docs/security-notes.md` 和 API L2 sample plan。范围内未确认新的 permit、unit-counting 或 fail-closed 缺陷。`design/` 不存在，CLI 专用 `design/cli.md` 也不存在；相关检查以现有架构/工作流文档和测试合同为依据，不能视为设计文档审查已完成。
- `已复核（资格计数）` scorer 按 story unit 聚合 severity、finding-code 和 clean strata；一 unit 内的目标 findings 全部检出才计为 detected unit。配置要求全十类 code 的独立正例覆盖，但 per-code recall 依已选方案 A 只作描述，不增加资格推断门槛。消费标记落盘后崩溃仍拒绝重复评分，属于已测试的 one-shot fail-closed 行为。
- `测试输出边界` 日志中的 `provider.invalid`、503/retry、磁盘错误与 pipeline warnings 属于 synthetic/loopback 测试故障注入；本次未读凭据、未调用真实 API 或本地 AI，未发送作品内容。
- `仍未完成` 本次是有范围的交界复核，不等于完整 mixed-diff audit。资格材料、完整 reviewer results、qualification-specific frozen config、one-shot qualification、production issuer 接线、bundle-bound reviewed full-book Knowledge，以及真实作品与 AI/reader/EPUB 验收仍未完成；生产门禁 fail-closed。新 API batch 仍须另行明确授权并使用全新 packet/output/intents。

## 2026-12-23 adjudicator key create-race recovery

- `已修复` adjudicator 最终 key 使用 create-only 写入时，冲突恢复分支此前调用 `_load_existing_key()` 漏传 adjudication config 与 request-set digest，导致两个进程都完成 sidecar 后竞争创建 key 时恢复路径抛出 `TypeError`。现将两项 digest 一并传入；已保存 key 仍按 packet、route、config 和完整请求集合严格重验。
- `已验证（回归）` `tests.test_api_l2_held_out_runner.ApiL2HeldOutRunnerTests.test_adjudicator_recovers_key_after_create_only_race` 通过。测试模拟 key 已成功 create-only 落盘后当前创建方观察到冲突，恢复后返回与磁盘一致的 key；请求数仍为一次 whole-packet audit 加每 case 一次 adjudication，没有重发。
- `已验证（runner）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out_runner -q`：41 项通过，18.403 秒。
- `已验证（十模块）` held-out、runner、route report、receipt、permit、protocol、content-safety、pipeline contract、Kakuyomu workflow 与 evaluator synthetic/loopback 回归：391 项通过，43.572 秒。全程只访问本机 mock；没有读取凭据、真实 API 调用或本地 AI。
- `已验证（loopback E2E）` `.venv\Scripts\python.exe tests\run_tests.py`：8 项通过，278.242 秒，exit 0。所有 HTTP 请求指向本机 mock；输出中的 Provider content-block 和无效段落数 traceback 是负向夹具被 runner 捕获的预期结果。
- `静态验证` `py_compile api_l2_held_out_runner.py tests\test_api_l2_held_out_runner.py` 与 `git diff --check` 通过；后者仅提示混合工作区既有 CRLF/LF 规范化文件。
- `文档校准` 当前 receipt/report schema 为 v3；permit core、route-bound caller 与 prerequisite issuer 已实现，但 production workflow issuer 没有调用点，生产门禁仍 fail-closed。旧版本号与早期未选决策保留在明确历史记录内。
- `未验证/未完成` 未运行全量测试；当前资格 packet、完整 reviewer results、qualification-specific freeze、one-shot qualification、production issuer 接线、full-book reviewed Knowledge 与真实翻译/质量验收仍未完成。

## 2026-12-23 held-out assignment summary

- `已实现` `summarize_held_out_assignments(packet, key)` 先严格重验 packet manifest 与 packet-bound blind key，再只从 adjudicated key findings 汇总 unit/case lineage、premise digest、gold findings、context 字段 presence、clean/severity/code unit 集及 overlap。它不读取 reviewer results，也不消费 generation targets。
- `权限边界` helper 返回非权威内存摘要，不生成资格结论、资格回执、permit、gate token 或可替代 one-shot scorer 的 artifact。AI independence audit 仍是输入合同的一部分，不是数学证明；production gates 不变且 fail-closed。
- `已验证（TDD/定向）` 新增拒绝测试覆盖缺 key、packet/key case mismatch、重复 unit lineage、manifest case assignment drift、gold finding 所需 context 缺失；正向测试断言 strata 只由 key findings 推导且没有 qualification-ready 字段。held-out suite `38 tests in 1.842s` 通过。
- `已验证（十模块）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q`：390 项通过。Git safe.directory 只注入本次测试进程及子进程；请求仅由 `provider.invalid` loopback mock 响应。
- `全量单测限制` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：2,007 tests，1,994 passed、11 skipped、2 errors；`test_persisted_profile_round_trip_with_windows_store` 与 `test_windows_credential_round_trip_with_synthetic_key` 在 Windows Credential Manager 写入时报 error 1312。未提升权限或改凭据设置。
- `静态验证` `.venv\Scripts\python.exe -m py_compile api_l2_held_out.py tests\test_api_l2_held_out.py` 通过。
- `剩余` 足量独立 qualification packet、完整 reviewer results、qualification-specific frozen config、one-shot qualification、production issuer、bundle-bound reviewed full-book Knowledge 与真实翻译/质量验收均未完成；本 helper 不改变这些门禁。

## 2026-12-23 sample allocation and request-count audit

- `已核对` current report code uses one-sided 95% exact-binomial lower thresholds 0.95/0.90/0.70 and clean false-positive upper threshold 0.05. Zero-error sample counts are exactly severe 59, major 29, minor 9, clean 59; the preceding counts 58/28/8/58 do not meet their respective bounds. `tests.test_api_route_qualification_report` asserts the resulting bounds, and both config builder defaults and strict config validation bind the same values.
- `已核对` positive memberships total 97. With all positive severity strata overlapping, the unique-unit minimum is 59 positive + 59 distinct clean = 118; with positive severity strata disjoint, the upper plan is 59+29+9+59=156. This is only a planning range: the scorer later checks actual AI-adjudicated key counts and rejects underfilled gold strata/code coverage.
- `已核对（代码调用粒度）` generation sends one request per unit, whole-packet independence audit sends one request, adjudication sends one per unit, and reviewer sends one per case. A fresh single-pass batch therefore has `2 * unit_count + case_count + 1` logical requests, with `case_count >= unit_count`; the one-case lower bound is 355 requests at 118 units and 469 at 156 units.
- `未确认` those counts do not estimate usage or money. Per-case prompt/output token sizes, tokenizer accuracy, and applicable relay/account tariff are unknown; no external price or upstream claim is inferred. The arithmetic authorizes no API call.

## 2026-12-23 held-out duplicate-premise preflight

- `已修复` shared `_normalized_story_premise()` applies Unicode NFKC, Unicode whitespace collapse, then `casefold()`. Both `_validate_generation_specs()` and packet generation-manifest validation use it, so preflight and reload enforce the same duplicate key.
- `已验证（TDD）` Two tests first failed: one packet loader accepted canonically duplicate premises; one generation preflight continued instead of rejecting. After the shared helper, both passed. Coverage includes full-width/case/whitespace variants, zero mock requests, and no packet or intent ledger.
- `已验证（定向）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt -q`: `97 tests in 19.771s`, passed.
- `已验证（十模块）` held-out, runner, route report, receipt, permit, protocol, content-safety, pipeline-contract, Kakuyomu workflow, and development evaluator: `384 tests in 42.189s`, passed. Requests use `provider.invalid` loopback mocks; no credentials, real API, or local AI. Retry/503/disk-full logs are injected test conditions.
- `全量单测限制` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：`2,001 tests in 240.584s`，1,988 passed、11 skipped、2 errors；错误为 `test_persisted_profile_round_trip_with_windows_store` 与 `test_windows_credential_round_trip_with_synthetic_key` 写 Windows Credential Manager 时 error 1312，整条命令 exit 1。未改 credential 权限或凭据；此前两个测试的宿主权限复跑属于更早环境观察，不替代本次结果。
- `分配合同` [sample plan v1](evaluation/api-l2-qualification-sample-plan-v1.md#assignment-contract-v1) 将现有 packet manifest、request targets、required context、whole-packet independence receipt、blind key、locked reviewer results 与 scorer 输出定义为一个可审计的 artifact join；不另造重复事实源。Targets 只做计划，最终 strata/overlap 必须从 key 重算。
- `边界/后续` 规范化相等检查只解决 canonical text duplicates，不证明不同文字确属独立故事；跨 unit independence 仍由 whole-packet AI audit 判断，且不是数学证明。assignment helper 已实现为非权威结构审计，不新增第二事实源或授权产物。任何新 API batch 仍需单独授权和全新 packet/output/intents。

## 2026-12-23 API L2 sample-minimum enforcement

- `已实现` scorer 将配置的 severe/major/minor/clean 独立 unit 最低数纳入一次性评分；qualification-mode generation 在建立 intent 或发送请求前，按独立 unit 检查严重度、clean 和每个 finding-code 覆盖数。
- `已修复（测试夹具）` 首轮四模块回归发现旧小型 scorer fixture 仍使用正式 59/29/9/59 minima，导致回放、并发和崩溃恢复测试未进入原断言。生产 `_config()` 门槛保持不变；仅评分行为测试的实例 config 显式设为每层 1 个 unit。underfilled scorer fixture 补齐 gold verdict/check 字段。qualification generation 测试把 config 构造移入 mock route 环境，避免 route 缺失先于 preflight 断言。
- `已验证（定向）` 四个独立-unit 边界用例分别覆盖 exact minima/positive severity overlap、severe、clean 和 finding-code underfill；五个 context-dependent finding codes 均覆盖缺 context 拒绝和对应字段绑定。held-out、runner、route report、qualification receipt 四模块 `95 tests in 21.888s`，`OK`。
- `已验证（广度回归）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q`：`382 tests in 40.079s`，`OK`。仅测试进程及其子进程设置 Git `safe.directory`；HTTP 请求由 `provider.invalid` loopback mock 处理。无凭据读取、真实 API 请求或本地 AI。
- `全量单测限制` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：`1,999 tests in 235.614s`，1,986 passed、11 skipped、2 errors；两个错误均为 Windows Credential Manager synthetic round-trip 的错误码 1312。只对这两个测试在沙箱外定向复跑，均 `2 tests ... OK`。全量进程整体仍以 exit 1 结束；没有宣称整套命令通过。
- `样本分配计划` [qualification sample plan v1](evaluation/api-l2-qualification-sample-plan-v1.md) 新增 118-unit minimum-overlap symbolic allocation：59 severe-positive、29 major 与 9 minor 在正例 unit 中重叠、另有 59 独立 clean units；十个 code 需分配到有证据的正例 unit。槽位不是实际材料、标签或 API request spec，必须由实际生成结果和盲态 AI adjudication 重算 eligibility。
- `已验证（静态）` affected Python modules/scripts `py_compile` 通过；`git diff --check` 退出 0，仅显示此前混合工作区文件的 CRLF/LF 提示。
- `门禁/剩余` 上述 sample minima 是评分与 qualification-plan 前置，不代表样本存在或资格通过。run2 已消费 intents 不重放；新的 API batch 仍需单独明确授权、fresh packet/output/intents。足量独立材料、完整 reviewer、一次性 qualification、production issuer、reviewed full-book Knowledge 和真实翻译/AI/reader/EPUB 验收未完成，production gates fail-closed。

## 2026-12-23 API L2 calibration

- `已验证（dry-run）` `.venv\Scripts\python.exe scripts\run_api_l2_calibration.py` 严格加载本地 config 并打印 `status=validated_only`、`send_required=true`；没有 API 请求。新增脚本的 `py_compile` 通过。
- `已执行（API-only synthetic calibration）` 使用仓库代理变量和现有 API Pool route/grants，带显式 `--send` 执行全新 packet `api-l2-calibration-20261223`。只发送两个手工设计、互相独立的虚构 story premise 所生成的合成日中测试材料，不含真实作品内容，不使用本地 AI。API runner 依次完成两个 unit generation、一次 whole-packet independence audit、两次 blind adjudication；五个 operation 各有一个 create-only `sent_unknown` intent marker。Adjudication sidecars 与 audit receipt 存在于 ignored 本地目录 `scratch/api-l2/calibration-20261223/`。Reviewer 阶段没有运行。
- `已确认（本地合同缺陷）` 两个非空 adjudication finding 的 `anchor` 值是引用文本；`api_l2_evaluation._validate_anchor()` 仅接受 `source.title`、`candidate.title`、`source.paragraphs.N`、`candidate.paragraphs.N`。两份 unit sidecar 的 schema、unit/request digest 和 case coverage 通过 runner validation，但 `_build_adjudicated_key()` 中的 `_validate_key()` 因 anchor 不合法拒绝整包 key。此处是本地 prompt/result-schema 合同与 validator 不一致；不是 route 连接错误。没有有效 key、reviewer result、evaluation 或 qualification report。
- `恢复与边界` 五个 intent 已消耗，不得重放或改写；不以当前 packet/sidecars 继续资格流程。完整 payload 保留在本地 ignored scratch，不复制到 Git 文档。配置快照与代理 TCP 可达不等于 route qualification；生产 content/reviewer/qualification/publication gates 继续 fail-closed。
- `当前后续门槛` v4 generation/audit/key strict validation 已由获批小批次 API 运行验证；reviewer 的 4 个 case 中 3 个 sidecar 通过、1 个响应被拒，失败响应未保存，具体字段不匹配未知。仅用本地合同/测试分析拒绝路径，不重放 run2 的 9 个 intent。任何下一批 API 外发须另行明确批准并使用全新 packet/output/intents。确认性 qualification 的顺序是先按当前 profile 复核参数并冻结 qualification-specific config，再生成足量独立 held-out units，完成整包 audit、blind adjudication 和 reviewer 全量结果锁定，最后执行一次 exact-bounds qualification；不得等 reviewer 结果产生后才冻结配置。当前 calibration 不是资格结论。任何阶段失败都不自动重发。
- `已修复/已验证（reviewer 拒绝与恢复，2026-12-23）` 新增两项 loopback regression：错误 `request_sha256` 响应被拒、不写失败 case sidecar/aggregate；第二项先让 `case_a` 保存有效 sidecar，再令 `case_b` digest 不匹配，验证前序 sidecar 恢复不重写、失败 case 不落盘，且重跑因已消费 intent 被拒、无第三次请求。TDD 首次运行暴露真实恢复缺陷：runner 将 `packet_cases` 映射传给会重新校验完整 packet 的 `_validated_results()`，导致已保存 sidecar 被误判无效；修复为传入原 packet。修复后两模块定向测试 61 项通过；命令 `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q` 在当前 PowerShell 进程设置 `GIT_CONFIG_* safe.directory` 后为 370 项通过（39.283 秒）。首次未注入时 5 个源码扫描子进程因 Git ownership 配置失败；修正只作用于当前测试进程/子进程。`py_compile` 和 `git diff --check` 通过。仅验证本地恢复与 at-most-once 行为；没有读取凭据或真实 API 响应，不能推断 run2 失败字段或 route 状态。
- `qualification sample plan 边界` 当前 config v3 保留 zero-error planning references：severe=59、major=29、minor=9、clean=59 个独立 story units，并新增 taxonomy v1 每个 finding code 至少 1 个独立 positive unit 的结构覆盖要求。代码复算 exact 95% bounds：severe 58/58 下界 0.949661、59/59 为 0.950492；major 28/28 为 0.898534、29/29 为 0.901855；minor 8/8 为 0.687656、9/9 为 0.716871；clean 0/58 上界 0.050339、0/59 为 0.049508。资格通过仍只按 severity recall 下界 0.95/0.90/0.70、clean false-positive 上界 0.05，以及零 missing/abstention/verdict mismatch 决定。逐 code recall 仅描述、不增统计门槛。severity/code strata 可重叠，不能直接相加为 packet 总量。
- `已实现（finding-code 覆盖合同）` config v3 严格绑定 taxonomy v1 全部 code 与各 code 的最小 eligible independent-unit 数。`_score_units()` 按 story unit 聚类；同一 unit 内同 code 的全部 gold finding 都命中才计一个 detected unit。缺任一 code 覆盖时 one-shot scorer fail-closed；route report v3 严格携带每 code 的 eligible/detected counts 与描述性 recall，report loader 重新计算并拒绝缺 code、非法计数或 recall 篡改。逐 code recall 不参与 `qualified` 判断。旧 config v2、evaluation v2、report v2、receipt v2 不满足新合同并被严格拒绝。决策与取舍见[2026-12-23 coverage decision](decisions/2026-12-23-api-l2-finding-code-coverage.md)。
- `历史验证（finding-code coverage）` 同一十模块 synthetic/loopback 命令曾通过 `376 tests in 38.781s`；sample-minimum enforcement 合入后曾通过 378 项；加入 independent-unit 与五类 context 边界后，最新结果为上方 `382 tests in 40.079s`。
- `已验证（route-bound sample-plan snapshot）` `.venv\Scripts\python.exe scripts\build_api_l2_evaluation_config.py --config-id api-l2-qualification-plan-v1-20261223 --output scratch\api-l2\api-l2-qualification-plan-v1-20261223.json` 成功；create-only 文件 SHA-256=`780281fdfde3e2037a3dffcc5280bbce48664a51653eec5c999f96dd340d7b7a`。第二次运行同命令得到相同摘要并通过严格配置验证。脚本使用无凭据 saved-profile loader，绑定当前 generation/reviewer routes、既有 grants、config v3、59/29/9/59 zero-error planning references、每 code 至少 1 个正例及 qualification rules；不读取 key、不发网络请求。它是 ignored 本地 route-bound planning snapshot，不是 qualification receipt 或质量证据。

## 2026-12-23 adjudication anchor contract v4

- `已实现` Adjudication request/result schema 升为 v4。每个 unit request 的 case 列出 `allowed_anchors`，仅含 `source.title`、`candidate.title` 及该 case 实际存在的 `source.paragraphs.N` / `candidate.paragraphs.N`。JSON schema 用 case ID + `anyOf` alternative 绑定各自的 anchor enum；这些 tokens、schema 和 prompt 均进入 request digest。prompt 明确禁止用或引用 source/candidate 文本作为 anchor。
- `已实现` `_validate_unit_result()` 在 sidecar create-only 写入前逐 finding 调用共享 `_validate_anchor()`，同时校验 finding shape/code/severity。读取已保存 sidecar 恢复时复用相同 validator；无效响应不落 sidecar，非法旧 sidecar fail-closed 且不会继续发下一 unit 请求。
- `已验证（定向）` `.venv\Scripts\python.exe -m unittest tests.test_api_l2_held_out_runner tests.test_api_l2_held_out`：59 项通过，17.750 秒。覆盖 quoted anchor 拒绝且不保存、恢复时篡改 anchor 拒绝且不增加请求、合法位置 anchor 通过最终严格 key 校验、多 case 的 case-ID/anchor-enum 绑定、非字符串 finding code 被转换为结构化拒绝。
- `已验证（十模块 synthetic/loopback）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q`：368 项通过，40.709 秒，退出码 0。Git `safe.directory` 只通过该 PowerShell 进程环境传给测试及子进程。HTTP 请求均由 loopback `provider.invalid` mock 处理；本轮无真实 API 调用或本地 AI。
- `未通过（全量单测环境）` `.venv\Scripts\python.exe scripts\run_unit_tests.py` 在通过单次 `GIT_CONFIG_*` 注入修正 Git 子进程 ownership 后仍退出 1；可见失败为 `test_persisted_profile_round_trip_with_windows_store` 与 `test_windows_credential_round_trip_with_synthetic_key`，均因 Windows Credential Manager 错误码 1312。未申请宿主权限或改写凭据；suite 汇总计数未从工具截断输出复核。
- `已验证（静态）` 受影响源码、测试和 builder/calibration scripts `py_compile` 通过；修改的 7 份活动 Markdown 共检查 173 个本地相对链接目标，0 个缺失；`git diff --check` 退出 0，仅提示此前既存的 CRLF/LF 规范化文件。
- `已复审（代码路径）` case-specific `allowed_anchors` 由 packet case 标题和段落数派生并进入 adjudication request digest；result schema 的 `anyOf` alternatives 将每个固定 case ID 绑定自己的 anchor enum。新响应与恢复 sidecar 都由 `_validate_unit_result()` 按实际 case 内容复验，最终 key 再由 `_validate_key()` 检查 packet/key 绑定与完整 case coverage。未发现本次 anchor 修复中的跨 case anchor 绕过或恢复时跳过 validator 的路径；该复审不替代真实 API calibration。
- `已验证（2026-12-23 续验）` 重新运行上述 59 项定向测试、受影响 Python 文件 `py_compile`、7 份活动 Markdown 的 173 个本地链接目标检查与 `git diff --check` 均通过；链接缺失 0，diff 仅报告既存 CRLF/LF 规范化提示。`scripts/run_unit_tests.py` 在仅对测试进程注入 Git `safe.directory` 后运行 1,985 项：1,972 通过、11 跳过、2 个错误；仅 `test_persisted_profile_round_trip_with_windows_store` 和 `test_windows_credential_round_trip_with_synthetic_key` 因 Windows Credential Manager 错误码 1312 失败。未申请宿主凭据写权限或改写凭据。
- `未完成` 新 v4 contract 尚未用新 API intents 做 calibration；先前五个 `sent_unknown` intents 保持消耗、不重放。qualification、production issuer、真实作品内容发送和 AI/reader/EPUB 质量验收继续 fail-closed。
- `已验证（新校准请求前置）` v4 config dry-run 通过，摘要为 `6161cb64593ab1c9b317b476571256d4d38e9d73a9c199b0ec4787a50f089ba6`。随后 API-only calibration 在本地读取 API Pool 凭据时失败，错误码 1168；检查显示新输出目录只有空 `.generated-units`，无 packet、intent ledger 或 `sent_unknown` marker，因此未发送 API 请求。沙箱外重试因需要读取本机保存凭据并向外发送而被权限审查拒绝。下一次外发须先获得对这次具体操作的明确批准，并使用全新 packet ID/output directory/intents；保留当前空目录，不覆盖或清理。
- `已执行（2026-12-23 v4 API-only synthetic calibration）` 用户明确批准一次性读取现有 API Pool 凭据并发送合成评测材料后，以全新 packet `api-l2-calibration-v4-20261223-run2` 和 output directory 执行。两个独立 synthetic story units / 四个 cases 的 generation 完成；whole-packet independence audit 回执声明 independent；blind adjudication 生成并通过 strict key validation 的 key v4。Reviewer 四个 case 请求均已发送；前三个 case sidecar 的 case/request digest 均与本地重建请求匹配，最后一个 case `calibration_tide_major` 返回值未通过 reviewer request validator，未写 sidecar。runner 退出失败且不重试；9 个 intent marker（2 generation、1 audit、2 adjudication、4 reviewer）全部 `sent_unknown`、视作已消耗。无 aggregate reviewer results 或 calibration summary；不能评分或据此 qualification。
- `安全/证据边界` 本地只检查 artifact 结构和 digest 元数据，没有把 synthetic 正文写入文档。失败 reviewer response 未落盘，具体不匹配字段无法从现有 artifacts 确认；不得推测为 route 故障或某一字段错误。不能恢复/重放任一已消耗 intent。完成另一次 calibration 需要再次明确批准，并使用全新 packet ID、output directory 和 intents；生产 gates 仍 fail-closed。

## 2026-12-23 centralized API L2 evaluation config

- `已实现` `api_l2_held_out.py` 的 config schema 升为 `translatorai.api-l2-evaluation-config.v3`，严格覆盖四阶段 route、prompt digest、request/result schema、parameters、sample plan、全 taxonomy finding-code coverage 和 exact-bound qualification rules。
- `已实现` `api_l2_held_out_runner.py` 的 `build_frozen_evaluation_config()` 只调用 `resolve_runtime_api_route("INITIAL_MODEL")` 与 `resolve_runtime_api_route("FINAL_REVIEW_MODEL")`，读取非秘密 route record 和当前 profile/grant binding；不读取或输出 API key，不发送网络请求。默认参数是代码合同中的 deterministic `temperature=0`、`max_output_tokens=4096`，真实资格运行前仍需确认并固定。
- `已验证` 命令：
  `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt -q`
  结果：`Ran 74 tests ... OK`。新增覆盖 builder route binding、generation route drift、prompt drift、非法 parameter drift；漂移均在发送前拒绝。随后对 `api_l2_held_out_runner.py` 与 `tests\test_api_l2_held_out_runner.py` 执行 `py_compile`，通过。
- `已验证（广度回归）` 十模块命令（在上述四模块基础上加入 permit、protocol、content-safety、pipeline-contract、Kakuyomu 和 development evaluator）结果为 `Ran 361 tests ... OK`。日志中的 HTTP 503、retry、磁盘错误和 pipeline warning 来自故障注入/负例测试；请求只访问 `provider.invalid` loopback mock。
- `已验证（当前 saved profile 快照）` `.venv\Scripts\python.exe scripts\build_api_l2_evaluation_config.py --output scratch\api-l2\api-l2-evaluation-config-20261223.json` 成功。无凭据 loader 解析 `INITIAL_MODEL` 与 `FINAL_REVIEW_MODEL`，两条 route 都声明 `book_knowledge`、`source_text`、`translation_text`；config SHA-256 为 `9936e9190ada497d6109c3073fd71f33ea20e962ad5b1ddda4a39b29e24ba97b`。再次运行保持同字节，离线 `_validate_config()` 严格复验通过。
- `边界` config 快照仍不是 qualification receipt。本节记录的 builder/config validation 没有 API 请求；之后的 2026-12-23 calibration 已有独立记录，因 finding-anchor 合同错误没有生成有效 key。足量独立 packet v3、key/reviewer results、一次性 qualification、production issuer、真实作品翻译和 AI/reader/EPUB 验收仍未完成。生产 content/reviewer/qualification/publication gates 继续 fail-closed。

开发环境、命令和可复现验证以本页为准。CI 定义见 `.github/workflows/tests.yml`；阶段或作品数据状态见[项目现状](project-status.md)和[路线图](roadmap.md)。

## 2026-12-14 context-bound held-out packet v3

- `2026-12-14 续办审计` 是当时的配置缺口记录；该缺口已在 2026-12-23 由 v2 schema、严格 validator 和 builder 补齐。当前 builder 仍需在真实 qualification 前生成并确认实际冻结 artifact；历史记录中的 v1 描述保留用于时间线，不代表当前代码状态。
- `本次改动与验证边界` 更正活动 handoff、roadmap、project status 与 provider configuration plan 的决策和配置状态；未改运行时代码或测试。本轮未运行测试、未调用 API、未使用本地 AI。下一步先为集中冻结配置定义严格 schema、拒绝与恢复测试，再按当前非秘密 API Pool profile 和代码合同填充 development config；冻结后才开始全新 intent 的 API 校准/held-out 资格。旧 `sent_unknown` intent 不重放，也不调查中转内部上游或历史账务。
- `已实现` 用户选择的 provenance 方案 A 是 packet 内含 API generation manifest、key 绑定整包 AI independence audit receipt。当前 qualification packet schema 为 v3：每个 case 带版本化 review context，manifest 摘要绑定生成请求、route/config、source/candidate 与 context；reviewer、整包审计和 blind adjudicator 使用同一 packet-bound context。
- `已实现` Generation request v2 的 `case_targets` 只提供给生成器作为合成材料目标，不进入 packet 的答案标签；whole-packet audit 与 blind adjudicator 不接收 targets 或 reviewer results，reviewer 不接收 key。Evaluation config 严格绑定 canonical review policy digest。packet v2 仅保留旧 contract-smoke 兼容，qualification lock、恢复与评分路径均要求 v3。
- `已验证` 十模块 synthetic/loopback 回归 `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q`：357 项通过，33.475 秒。覆盖请求前拒绝、schema/context/policy digest 漂移、重放、并发、普通进程崩溃恢复和 fail-closed gate；测试网络请求均由本机 mock `provider.invalid` 响应，没有真实 API 调用。Git 子进程所需 `safe.directory` 仅通过当前测试进程环境传递。
- `已验证（静态）` `py_compile` 覆盖 held-out contracts/runner/taxonomy、route receipt、permit 与相关测试，通过。8 份活动 Markdown 的相对链接目标检查通过；未检查锚点。`git diff --check` 通过；仅报告已有文件的 CRLF/LF 规范化提示。
- `未验证/下一步` 此前的单 unit live smoke 使用 packet v2，虽完成四阶段并严格复验 artifacts，但不验证当前 v3 review-context 合同，也不构成资格。本轮没有真实 API 请求。已生成的 config v3 planning snapshot 不是完整 held-out evidence；独立且足量的 held-out packet/key/reviewer results 和一次性 exact-bounds qualification 尚未完成；生产发送、reviewer、qualification、publication gates 继续 fail-closed。

## 历史实现记录：2026-12-14 packet v2 generation 与 independence audit

> 本节记录 provenance A 的 packet v2 首次实现和当时的 smoke 状态；当前资格合同已升级为 packet v3，见上方 context-bound 记录。

- `已实现（API-only runner）` `api_l2_held_out_runner.py` 新增 `generate_held_out_api_packet()`。输入为 packet ID 与独立 story unit premise/case ID 计划；每个 unit 经当前 `INITIAL_MODEL` API Pool route 生成日文 source 和中文 candidate，调用前校验 reviewer route 分离、当前 profile/grants，并使用独立 operation 的 S2 one-shot intent。
- `已实现（provenance）` packet v2 manifest 绑定 generator route、prompt/config、每 unit canonical request digest、case 覆盖和 source/candidate 内容摘要。生成 unit 以 create-only sidecar 持久化；恢复重验请求绑定，已消耗但未保存响应的 intent 不重放。
- `已实现（whole-packet audit）` `run_held_out_api_adjudication()` 先把 packet 全体 unit 的 premise/source/candidate 发给独立性审计请求，不含 reviewer results 或答案标签。响应必须绑定 packet/request/unit IDs，`independent=true` 且 `duplicate_groups=[]`；严格通过后 create-only 保存 audit receipt，再逐 unit adjudicate。Key v3 严格重验 audit route、request/config/prompt、unit 覆盖和结果；evaluation/report/receipt v2 传递 audit digest。
- `已修复` reviewer result 恢复路径此前将 case map 误传给 packet validator；现在所有保存结果检查使用完整 packet 和当前 reviewer config。
- `已验证（synthetic/loopback）` `.venv\Scripts\python.exe -m unittest tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt -q`：63 项通过。Runner 覆盖生成来源 manifest、非法生成响应拒绝、单元保存后恢复、审计拒绝和篡改、route/request 漂移、intent 重放、并发、保存恢复与 `os._exit` 普通进程崩溃恢复。没有真实 API 调用或本地 AI 推理。
- `已验证（合并定向回归，2026-12-14）` 十模块命令 `scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q`：最新回归 352 项通过。覆盖拒绝、重放、并发、普通进程崩溃恢复与 fail-closed gate；provider.invalid 的 200/503、retry 与 fallback 均由 loopback mock 故障注入，没有真实 API 请求。
- `已验证（最终 checkout 全量单测，2026-12-14）` `.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 1,967 项：1,954 通过、11 跳过、2 项 Windows Credential Manager 合成写入因错误码 1312 报错。随后在宿主权限下单独运行 `.venv\Scripts\python.exe -m unittest tests.test_api_pool.PoolTests.test_windows_credential_round_trip_with_synthetic_key tests.test_api_pool.PoolTests.test_persisted_profile_round_trip_with_windows_store -v`，2 项通过。其余测试没有失败；错误仅在 sandbox 凭据写入环境出现。
- `已验证（静态）` 受影响 Python 文件 `py_compile` 通过，`git diff --check` 退出 0；仅有既存 `api_l2_evaluation.py` 与 `tests/test_api_l2_evaluation.py` 的 CRLF/LF 规范化提示。最终复核了 18 份已修改 Markdown 的相对链接目标，0 个失效；这是目标存在性检查，不是锚点 lint。
- `已验证（live 配置前置，2026-12-14）` 本机代理 `127.0.0.1:7897` TCP 可连接；只读加载当前 saved profile 后，`INITIAL_MODEL` 与 `FINAL_REVIEW_MODEL` 解析为不同 HTTPS routes，且均声明现有三类 grants。未输出 endpoint、模型名、profile 私有值或凭据。配置与 TCP 检查不证明 API 协议可用。
- `已执行（新 live smoke，2026-12-14）` 用户已批准复用现有 API Pool grants、由 AI adjudicate，并批准 API 发送/reviewer 门禁方向。首次本轮 smoke 使用只读配置 loader，因缺少 credential profile binding 在请求前停止，无 intent。随后使用正式 action loader、全新 packet/unit、持久临时 ledger、`max_retries=0` 和现有 Clash 代理；route/grant 检查通过。Generation 阶段返回 `HeldOutRunnerError`，没有有效响应结果或生成文件。ledger 中有 1 条 `api_l2_held_out_generation` / `sent_unknown` marker；该状态只表示发送前已持久化 intent，服务端处理状态未知，按可能已发送处理且不得重放。没有继续 independence audit、adjudication 或 reviewer 请求；未发送真实作品内容、未使用本地 AI。临时证据目录：`%TEMP%\translatorai-api-l2-protocol-smoke-25e823e9306442d08f2a69382e88e6bc`。
- `已修正（chat route 输出合同）` API-compatible-chat request builder 只提交 JSON mode，不传输 `response_schema`。因此 held-out generator、whole-packet audit、adjudicator 和 reviewer 的 JSON Schema 参数不能假定会约束该 route。Generator、audit 与 adjudication 请求现把精确结果 schema 放入 digest-bound user request，并在任务文本要求严格遵循；generation request digest 同时绑定该 schema。定向 held-out/scorer/runner 回归 61 项通过。
- `已验证（live API protocol smoke，2026-12-14）` 使用正式 action loader、现有 API Pool routes/grants、Clash 代理、全新 packet/unit/intent 和持久 ledger，零重试完成 generation、whole-packet independence audit、blind key adjudication 与 reviewer 四阶段。packet v2 含 1 个独立 story unit / 1 case；API audit 回执判为 independent；key v3 含 1 个 adjudicated unit/case；reviewer results 有 1 项。packet validator 与 `_validate_key()` 对落盘 packet/key 严格复验通过。四个 operation 均留有预发送 `sent_unknown` marker；成功 artifact 证明这些 smoke 请求取得并校验了响应，marker 本身不记录服务端终态或 usage。运行器全部阶段完成后，临时汇总代码因访问不存在的 `key["units"]` 而以 `KeyError` 退出；真实 key 字段为 `unit_adjudications`。输出 artifacts 位于 `%TEMP%\translatorai-api-l2-protocol-smoke-3df71ad6750f447093a0fbf9513dee31`。该 smoke 不构成 route qualification；没有真实作品内容或本地 AI。
- `已执行（live synthetic smoke，2026-12-14）` 沙箱内读取 Windows 凭据存储失败，异常为 `CredentialStoreError`，该次未发请求。宿主权限下以全新 synthetic ID 调用 packet generator 与 adjudicator，零重试；最终返回 `HeldOutRunnerError`，没有有效 packet/key。调用阶段、具体错误分支及服务端处理状态未保留；该命令使用自动清理的临时目录，ledger 随之删除，故保守按 intent 可能已发送处理，不得重放。未发送作品内容，未运行本地 AI。
- `历史暂停记录` 自动审批曾拒绝使用新 intent 的外部请求；其后用户已明确批准复用现有 API Pool grants、AI adjudication 与 API 发送/reviewer 门禁方向。该批准没有授权重放任何旧 `sent_unknown` intent。
- `早期失败尝试的诊断边界` 最初使用只读配置 loader 时，role environment 缺少 profile digest；正式 action loader 修正后，route/grant 校验通过并进入 generation 请求路径。该次 intent 留有 `sent_unknown`，不可重放；runner 归一化为 `HeldOutRunnerError`，当时未保存更细的非敏感失败分类，因此不能据此推断具体响应格式、服务端处理或 usage。其后的输出合同修复和成功 smoke 见本节较新的记录；不调查中转内部上游或历史账务。
- `风险与未验证（packet v2 实现时点）` 当时的 API Pool routes 已完成单 unit generation/audit/adjudication/reviewer smoke，但 route-specific evaluation config 尚未冻结；这不足以证明质量阈值或 route qualification。该时点生成 prompt 只要求 faithful candidate；之后的 seeded-target contract 已支持正例/clean 目标，但本轮没有真实 API 请求，仍未验证模型能否生成可审定材料。Canonical SHA-256 manifest 是未签名本地 JSON，不抵抗本地内容与摘要同步篡改；AI 重复性审计不是独立于 AI 的数学证明。
- `仍未完成` 全仓 Markdown 链接目标已检查通过；锚点级 Markdown lint 未运行。正式 held-out set、冻结 route config、资格报告、production workflow issuer、真实翻译与 AI/reader 质量验收均未完成；生产 gate 保持 fail-closed。

## 2026-12-13 held-out 续验

- `已验证（离线回归）` 设置仅当前 PowerShell 进程的 Git `safe.directory` 读取参数后，运行 `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q`：341 项通过，31.179 秒。使用合成数据和本机 mock，不调用 Provider 或本地 AI。
- `已验证（本机代理端口）` `Test-NetConnection -ComputerName 127.0.0.1 -Port 7897 -InformationLevel Quiet` 在 23:20 和 23:29 CST 两次返回 `True`。它只证明检查时本机 TCP 端口可连接，不证明代理可访问目标、API route/TLS/provider 可用或请求会成功。
- `已核对（held-out caller）` `api_l2_held_out_runner.py` 提供 `run_held_out_api_reviewer()` 和 `run_held_out_api_adjudication()`；当前没有生成 held-out source/candidate 的 API caller。`api_l2_held_out.py` packet v1 只要求 case ID、unit ID、source 与 candidate，尚未绑定生成请求来源或全体 unit 独立性审计回执。
- `待决` 用户已确认测试材料可由 API 生成、沿用现有 API Pool grants、由 AI adjudicate，并批准生产发送/reviewer 方向；这些决定不等于资格门禁已通过。生成来源合同 A/B/C 仍待选择，选定前不变更 packet/key/report schema。合成 held-out 分数不代替真实作品翻译的质量验收。

## 2026-12-13 adjudicator API protocol probe

- `澄清（材料生成方式）` held-out 测试材料可以并应通过已批准的 API Pool API 生成；不使用本地 AI。生成流程应以独立 story premise/seed 构造日文 source 与中文 candidate，按 story 聚类为独立 unit；同一 story 的多个章节只算一个 unit。随后由不同于 reviewer 的 API adjudicator 在不接收 reviewer 结果的条件下盲态裁定 taxonomy labels 与质量，并生成绑定 packet/config/route/request digest 的 answer key。API 合成材料可验证协议与限定范围内的评测能力，但不能单独证明真实作品翻译质量。
- `已验证（本轮连接前置）` 检查本机 `127.0.0.1:7897` 监听状态，没有发现监听进程。依仓库代理约定，本轮未发起 API 请求；没有生成材料，也没有确认 adjudicator route。
- `待执行（route 确认）` 代理恢复后，用全新 synthetic packet、unit 和 intent 通过现有 API Pool adjudication runner 做一次无重试请求。只有请求成功、响应通过严格 JSON/result schema 与 request-digest 绑定校验、并生成覆盖 packet 全部 cases 的 key，才记为“该次 protocol check 通过”；这不等于 route qualification。不得重放此前已消耗的 intent。
- `已验证（本机配置预检）` 通过 `load_saved_provider_environment()` 加载当前 API Pool 的非秘密 route settings 后，解析到 reviewer `openai-responses` 与 adjudicator `openai-compatible-chat`；两 route 不同，均声明已批准的 `source_text`、`translation_text`、`book_knowledge` grants。没有输出 endpoint、profile 私有值或凭据。
- `已执行（synthetic-only API 请求）` 调用 `run_held_out_api_adjudication()` 对一个全新 ID 的单 unit 合成日中样本进行一次请求。运行时使用现有 API Pool credential reference、S2 A payload-bound permit、进程内 Clash 代理并设置 `max_retries=0`；不含作品内容。
- `结果未通过` 调用返回 `HeldOutRunnerError`，没有生成 unit result/key。探测命令只记录异常类型，未保存响应正文或具体异常消息；因此不能判断是 JSON envelope 解析、响应 schema 校验或其他 caller validation 分支，也不能说 adjudicator route 已确认。
- `发送恢复状态` 临时目录下存在本次 operation 对应的 `sent_unknown` intent marker，未发现 adjudication unit sidecar 或 key。按普通进程崩溃防重发规则，该 intent 不得重放；marker 不证明服务端是否完成请求或产生 usage。未调查中转内部上游或历史账务。
- `本轮边界` 请求只含手工编写的单 unit synthetic sample；未运行本地 AI，未发作品内容。本次只是协议冒烟失败，不是 held-out evaluation 或 route qualification；生产门禁继续 fail-closed。
- `已核对（本地错误边界）` `_strict_object_json()` 会把非文本、非法/重复键 JSON、非有限常量、超限文本和非对象结果统一转换为不含响应正文的 `HeldOutRunnerError`；`_validate_unit_result()` 会以静态消息拒绝字段/绑定错误及 case 覆盖不完整。协议层另有连接、HTTP 状态和响应解析异常类型。此前探测只保留异常类型，故实际命中分支仍未知；不从此推断 route 故障或成功。
- `下一步` packet v2 provenance/independence receipt 合同选定后，沿用现有 API Pool generation/adjudicator route（`INITIAL_MODEL`）生成材料与 adjudicate，reviewer 继续使用独立的 `FINAL_REVIEW_MODEL` route；无需新增第三 route。运行前重验当前 profile binding 和 grants。若代理恢复且需要 live protocol check，创建新的 packet/unit/intent、禁用重试，并只记录静态/allowlisted 错误分类，不保存响应正文；本次及 2026-12-12 已消耗 intent 均不可重用。
- `已验证（当前 checkout 回归复验，2026-12-13）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q`：341 项通过，29.766 秒，退出码 0。覆盖拒绝、重放、并发、进程崩溃恢复及生产 fail-closed gates；HTTP 503/retry 与磁盘错误日志来自 synthetic/loopback 故障注入。没有真实 API 请求或本地 AI 推理。
- `独立性证据边界` 当前 packet validator 验证 `unit_id` 分组结构；key validator 要求 adjudicator 为每个 unit 声明 `independent=true` 并提供依据，scorer 按 unit 聚类计数。代码没有验证 source/candidate 的 API 生成来源，也没有跨 unit 的语义重复审计。因此不同 ID 或单 unit 的 AI 声明本身不能证明故事独立。正式资格材料还需保留生成 request/route/content digest，并在冻结 key 前对完整 held-out unit 集做独立的 AI 相似性/重复性审查；未通过的相近故事应合并计数或替换。此审查不得读取 reviewer 结果，也不得据 held-out 表现调整已冻结阈值。
- `已验证（非秘密 API Pool 角色盘点）` `diagnose_api_pool()` 报告的当前 role assignments 归并为 2 个 route slots：`INITIAL_MODEL` 与多个处理 role 共用一个 slot；`FINAL_REVIEW_MODEL` 与 `KNOWLEDGE_REVIEW_MODEL` 共用另一个 slot。generation/adjudicator 可复用 `INITIAL_MODEL`，reviewer 使用独立的 `FINAL_REVIEW_MODEL`；无需第三 route。该诊断不加载凭据、不联网；本机代理 `127.0.0.1:7897` 检查时未监听。两条已配置 route 均沿用现有 grant categories。
- `下一步` 用户选择 packet v2 provenance/全体 unit 独立性审计合同后，本地实现对应 schema 与拒绝测试；本机代理 `127.0.0.1:7897` 恢复后，再使用新 packet/unit/intent 进行一次无重试 adjudicator protocol check。API 合成材料仍不替代真实作品质量验收；qualification 前生产门禁保持 fail-closed。

## 2026-12-12 API L2 held-out fixture contract audit

- `已验证（初始 metadata audit）` 检查 `tests/fixtures/gemini_quality_calibration/held-out.packet.json`、对应通用 `answer-key.json`、development packet/key 与 `tests/fixtures/local_l2/development.packet.json`。初始盘点没有打印或复制 source/candidate 文本、finding label 或 rationale。
- Gemini held-out packet 使用 `translatorai.synthetic-translation-review-packet.v1`，有 2 个 case：`held-b-01`、`held-b-02`，无 `unit_id`。通用 key 没有 split 字段；items 的 case IDs 为 `dev-a-01`、`dev-a-02`、`held-b-02`，controls 为 `dev-a-01`、`held-b-01`、`held-b-02`，因此不能与该 held-out packet 组成 split-aligned key。独立 development key 只覆盖 `dev-a-01`、`dev-a-02`。
- `local_l2` 当前有 12 个 development cases/key cases。API L2 held-out contract 要求 `translatorai.api-l2-held-out-packet.v1`、`split=held_out`、unit definition，以及每 case 的 `id`、`unit_id`、`source`、`candidate`。当前两个 packet 都不是符合该 contract 的 held-out packet。
- `已验证（离线拒绝）` 通过 `.venv\Scripts\python.exe -` 从 stdin 运行 `api_l2_held_out.validate_held_out_packet()`，分别加载 Gemini held-out 和 local L2 development packet；两者均抛 `HeldOutEvaluationError`，符合预期。未发 API 请求。
- `已验证（contract smoke fixture）` 新增 `tests/fixtures/api_l2_held_out_contract_smoke/held-out.packet.json`。它只从 legacy Gemini packet 取两个 case 的 source/candidate，省略 context、key 与标签；两个 chapter case 绑定一个 `story-contract-smoke-01` unit。严格 validator 接受该 packet，reviewer request builder 输出两个不含 unit assignment 或 answer key 的请求。Canonical packet SHA-256 为 `a5f0deb56a79d2e194a2e97a391a5b083f618d0deccfb1bff610671e0b082982`。该 fixture 只有一个 unit、没有 adjudicated key/results，仅用于合同 smoke，不是独立 held-out 资格材料。
- `已验证（拒绝/重放/并发/恢复）` `$env:GIT_CONFIG_COUNT='1'; $env:GIT_CONFIG_KEY_0='safe.directory'; $env:GIT_CONFIG_VALUE_0='D:/OWN/Programming/AI/TranslatorAI/Light Novel Translation Workflow System'; .\.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q`：341 项通过，31.086 秒，退出码 0。测试仅使用 synthetic fixtures 与 loopback mock；Git `safe.directory` 仅注入当前 PowerShell 进程及其子进程，没有改全局配置。
- `当前冻结状态` taxonomy/rubric/thresholds v1 已冻结；route-specific evaluation config 未冻结。零漏报/零误报时的样本量参考为 severe 59、major 29、minor 9、clean 59 个 independent units；出现错误时须按实际计数计算 exact bounds。这些不是对所有结果通用的固定样本数。新 smoke fixture 只有一个 unit，不能用于资格判断。API caller 的 reviewer/adjudicator payload separation 与 results-lock-before-key contract 有 loopback coverage，但 OS-level ACL 未验证。
- `当前 route 状态` 2026-12-12 已对 JOJO reviewer 与 JYQF adjudicator 各发送一次固定 synthetic-only request，前者响应通过严格结构校验，后者返回 `ApiProtocolResponseError`；未重试。它们不是 held-out result 或 qualification。未调查中转内部上游或历史账务。
- `已验证（metadata-only inventory）` Gemini calibration development split 有 2 cases、1 个声明 story ID `synthetic-blue-envelope`；held-out split 有 2 cases、1 个声明 story ID `synthetic-red-ledger`。两个 split 的 story ID 不同，但现有 held-out 只声明 1 个 story/unit。`local_l2` 有 12 个 development cases，但 packet 未声明 story/unit IDs，不能从 metadata 确认其独立性。新 contract-smoke packet 有 2 cases、1 个 unit。未输出 source/candidate 正文、labels 或 rationale。
- `已验证（当前 checkout 的材料与调用点续核）` `rg --files tests/fixtures | rg -i '(packet|answer.?key|candidate|source|review|translation|evaluation)'` 列出 10 个相关 fixture 路径，没有发现此前 inventory 之外的 API L2 held-out packet/key。对 `api_outbound_permit.py`、`pipeline.py`、`api_protocol_client.py`、`scripts/` 和 `tests/` 搜索 `issue_production_api_outbound_permit`，仅发现函数定义与测试引用；pipeline、client 和 scripts 无 production workflow 调用点。该结论只确认当前 checkout 未接线，不改变源码已有的 fail-closed 网络、reviewer 和 publication gates。
- `本轮边界` 未调用 API、未运行本地 AI、未向外部发送 fixture 正文；源文与候选只用于本地 fixture 转换和测试。真实 API adjudication、held-out labels 与 qualification 均未执行。
- `待确认/下一步` 当前仓库没有足量且可确认独立的 held-out units；local L2 的独立性未知。需要增加具备独立来源依据的 held-out source/candidate units，保留现有 development split，不把单个 story 拆成独立样本。取得材料后再用现有 API Pool grants 做有效 adjudicator development call、冻结 route/config，并由 API AI adjudicator 盲态制作 key。真实 qualification、production workflow issuer、bundle-bound Knowledge、真实翻译与 AI/reader 验收仍未完成；production gates 继续 fail-closed。

## 2026-12-12 Receipt A 与 fail-closed 回归复验

- `已验证（合并定向回归）` 当前 checkout 的十模块命令 `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_l2_evaluation -q`：340 项通过，32.340 秒，退出码 0。覆盖缺失/不匹配前置拒绝、receipt 和 route/evidence 漂移、intent 重放、线程与进程并发、普通进程 `os._exit` 后拒绝重发、held-out 状态恢复及生产 fail-closed gate。
- `验证环境` Git `safe.directory` 通过当前 PowerShell 进程级 `GIT_CONFIG_*` 传给源码扫描测试和子进程；没有改全局 Git 配置。日志里的 HTTP 503/retry、磁盘写入错误等由 synthetic/loopback 故障注入产生。
- `边界` 测试只使用合成 packet 和本机 mock；本轮未发 API 请求、未运行本地 AI、未发送作品内容。它验证拒绝与恢复行为，不构成 route qualification 或真实译文质量验收。Receipt A 是版本化未签名 JSON + 严格重验，不防本地篡改或旧本地状态回滚。真实 held-out qualification、production workflow issuer、bundle-bound reviewed full-book Knowledge 与真实翻译仍未完成；生产 content/reviewer/qualification/publication gates 保持 fail-closed。
- `下一步` 盘点并隔离 held-out packet/key/results，冻结 evaluation config，再由 API adjudicator 盲态裁定；在独立 held-out qualification 与 route receipt 通过前不接 production issuer。不得重放本次已消耗 intent；不调查中转内部上游或旧请求账务。

## 2026-12-12 Synthetic API route capability check

- `已验证（此前安全回归）` 当前 checkout 的九模块命令 `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomi_workflow -q`：320 项通过，34.024 秒，退出码 0。该历史运行覆盖拒绝、intent 重放、并发、普通进程崩溃恢复、route/evidence 严格重验及生产 fail-closed gate。日志中的 503/retry 和磁盘写入错误由测试故障注入产生。
- `已验证（API Pool route 元数据）` 不加载凭据读取当前配置后，`FINAL_REVIEW_MODEL` 解析到 `openai-responses` 的 `max2.jojocode.com`，`INITIAL_MODEL` 解析到 `openai-compatible-chat` 的 `jyqf.me`；两条 role 均声明 `source_text`、`translation_text`、`book_knowledge` grants。未改变 profile 或工具配置。
- `已执行（仅合成内容）` 经现有 API Pool 运行时凭据解析和 payload-bound one-shot permit，对 reviewer、adjudicator 各尝试一次固定 synthetic-only 请求，关闭自动重试。`FINAL_REVIEW_MODEL` 返回并通过严格结构校验，覆盖 1 个合成 case；`INITIAL_MODEL` 返回 `ApiProtocolResponseError`，没有取得协议有效结果。未记录或输出原始响应体/HTTP 状态；不据此判断具体认证原因或中转内部上游。没有作品文本、译文或知识库内容外发，也没有本地 AI 推理。
- `已验证（发送恢复状态）` `%TEMP%\translatorai-api-route-capability-2026-12-12-run2` 保留 2 个 one-shot intent marker 和 reviewer 结果；未生成 adjudicator key。失败 role 不重试。首次沙箱内运行在凭据解析阶段返回 `CredentialStoreError`，发生在 permit 签发和网络调用之前；随后经权限批准，在沙箱外完成上述两次单次尝试。
- `边界` 成功的 reviewer 请求只证明该配置 route 在该次合成请求上返回了当前 caller 可解析的结果；adjudicator route 未取得协议有效结果。两者都不是独立 held-out evidence、模型质量结论或 route qualification。未生成 qualification report/receipt；production content/reviewer/qualification/publication gates 继续 fail-closed。未调查内部上游、历史请求状态或账务。

## 2026-12-12 API 中转连接范围

- `已确认（用户边界）` 工作流使用已配置的 API Pool 中转 API；不要求调查中转服务的上游、最终转发商或此前请求的 usage/账务。当前只需核验本机 API 配置及到已配置中转 endpoint 的连接；不读取或输出凭据、不发送作品内容。现有授权类别保持 `source_text`、`translation_text`、`book_knowledge`。
- `已验证（本地配置，非秘密）` 运行 `diagnose_api_pool()` 返回 25 项：profile 结构有效、schema v14（代码支持 v15）、生成与审核职责已分配，协议声明为 `openai-compatible-chat` / `openai-responses`，未配置 fallback。诊断不读取凭据、不联网，也不验证 endpoint 连通性。
- `已验证（本机连接，2026-12-12）` `Test-NetConnection -ComputerName 127.0.0.1 -Port 7897 -InformationLevel Detailed` 返回 `TcpTestSucceeded=True`。通过 `api_pool_diagnostics.load_api_profile_routes()` 读取非秘密 route 元数据后，经本机 HTTP CONNECT 代理对 2 个不同 HTTPS origin 完成 TLS 握手，2/2 成功；该连接检查未读取凭据或发送 HTTP API 请求、请求正文或作品内容。此结果只证明到配置 host 的 TCP/TLS 通路，不证明 base path、API authentication、模型能力或中转内部上游。
- `范围说明` 历史 JOJO 502 与 JYQF timeout 保留作历史观测，不再要求调查中转服务上游或对账旧 usage；不据此重发未知请求或重复 API probe。route qualification 若开展，绑定本机实际配置的中转 endpoint、protocol、model alias 和 profile digest，不声称识别其内部上游。
- `已验证（此前 S2 定向复验）` 五模块 runner 曾通过 266 项，19.023 秒；之后新增 receipt/issuer 契约测试的复验见下一节。原结果覆盖缺 permit 与 binding 变化拒绝、intent 重放、线程及 8 进程并发签发、permit 单次消费、SDK/adapter retry 与 fallback 拒绝、普通进程崩溃恢复拒绝、local-bundle reservation，以及 sync/async 非 loopback 外发拒绝。Git `safe.directory` 仅注入测试进程及其子进程，未修改全局 Git 配置。
- `已验证（静态）` 上述 permit、transport、pipeline 和五模块测试文件的 `py_compile` 通过；`git diff --check` 退出 0，仅提示 `api_l2_evaluation.py` 与 `tests/test_api_l2_evaluation.py` 的既存 CRLF 规范化。
- `门禁与边界` S2 permit 的生产 issuer 前置、S3 route-specific API L2 qualification、reviewer 和 publication 仍分别 fail-closed。测试只使用合成数据与本机 mock；本轮没有 API 请求、本地 AI、发布或部署。全量单测已运行；loopback E2E 已运行并通过 8 项。

## 2026-12-12 Route Qualification Receipt v1 and Issuer Gate

- `已选择` 用户选择 route qualification receipt A：版本化 JSON + 严格重验；这独立于 S2 permit A。无需签名密钥，但能改本地文件的用户/同用户进程也能改写资格结论和摘要；该方案不证明签发者身份、报告真实性或旧状态回滚抵抗。
- `已实现` `api_route_qualification.py` 接受 `translatorai.api-route-qualification-receipt.v1`。loader 拒绝重复/未知/缺失字段、unsupported receipt/report schema、非合格状态、非 SHA-256 摘要、无效 endpoint/grants、非 UTC/过期/未来 receipt，并精确匹配 provider、endpoint、protocol、model、profile digest、grant categories 和 policy digest。文件通过 `utils.open_regular_file` 读取并限制在 64 KiB。
- `已实现（prerequisite gate）` `issue_production_api_outbound_permit()` 要求 run/bundle、approval、policy、active profile/grants 和 route receipt 与 request binding 匹配；缺少/漂移的证据或 receipt 在调用通用 issuer 前被拒绝，不创建 `sent_unknown` intent。Prerequisite 值必须来自当前 workflow validators；该函数只核对传入绑定，不自行重新打开 run、approval 或 profile 文件。目前没有生产 workflow 调用点。
- `已验证（定向合成回归，2026-12-12）` `.venv\Scripts\python.exe` 以 process-only `GIT_CONFIG_*` 调用 `scripts\_run_unittest_with_synthetic_mode.py` 和六个模块：`tests.test_api_outbound_permit`、`tests.test_api_protocols`、`tests.test_outbound_content_safety`、`tests.test_pipeline_contracts`、`tests.test_kakuyomu_workflow`、`tests.test_route_qualification_receipt`。此前一次运行 19.812 秒；最新复跑 275 项通过，18.944 秒。新增 9 项覆盖 receipt schema/字段/重复键、route/profile/policy drift、UTC expiry、development report 拒绝、每种 prerequisite 缺失/不匹配拒绝及 intent 写入顺序。原有 replay、thread/8-process concurrency、ordinary-crash recovery、retry/fallback 与内容门禁测试同时通过。
- `边界（本节记录时）` 测试 receipt 是临时合成 fixture，不是 route qualification 证据。当前 API L2 development report v4 的 schema 与固定 `qualification_claim_allowed=false` 均不满足 receipt v1。`api_l2_held_out.py` 已能严格校验 locked reviewer results/key 并生成 held-out aggregate；route-bound report v1 再对 versioned aggregate 汇总和严格重验。route-specific API Pool caller 已实现并经 loopback mock 验证；真实 held-out 材料、真实 route qualification 与 AI-blind data/key isolation 尚未完成。当时没有真实 API 请求、本地 AI、发布或部署；本日后续单次合成 API capability 检查见本页顶部记录。生产内容、reviewer、qualification 和 publication gates 继续 fail-closed。
- `更正（2026-12-12）` 本节前一条静态记录写入时全量单测与 loopback E2E 尚未重跑；随后全量单测已运行 1,924 项（1,911 成功、11 跳过、2 项 Windows Credential Manager 错误码 1312），loopback E2E 已运行并通过 8 项（285.912 秒）。
- `已验证（静态，2026-12-12）` `.venv\Scripts\python.exe -m py_compile api_route_qualification.py api_outbound_permit.py tests\test_route_qualification_receipt.py tests\test_api_outbound_permit.py` 通过；`git diff --check` 退出码 0，仅有 `api_l2_evaluation.py` 与 `tests/test_api_l2_evaluation.py` 两个既存 CRLF 规范化提示。对本轮更新的 7 份 Markdown 检查 160 个本地链接目标，0 个缺失；该检查未验证 heading anchors。全量单测和 loopback E2E 未在本轮重跑。

## 2026-12-12 API L2 route qualification report v1

- `已实现（离线汇总合同）` `api_route_qualification.py` 接受精确字段的 `translatorai.api-l2-held-out-evaluation.v1` 汇总，生成 `translatorai.api-l2-route-qualification-report.v1`。报告绑定 route/provider、endpoint、protocol、model、profile digest、grant categories、policy digest、taxonomy digest、冻结 evaluation-config digest，以及 held-out packet/key/results digests。
- `已实现（严格重验）` report builder 重算 severe/major/minor recall 的单侧 95% Clopper-Pearson 下界和 clean-case false-positive rate 上界；资格门槛为 `0.95`、`0.90`、`0.70` 和 `0.05`。缺结果、弃权、mapped verdict mismatch 或未评 clean unit 均生成 `not_qualified`。JSON loader 拒绝重复键、非有限值、超限文件、未知/缺失字段，并按调用方提供的当前 route/policy/taxonomy/config/results digest 重验。
- `实现计数单位` 汇总中的 severity denominator 是独立 source/candidate units；同一作品的重复或重叠片段须先聚类。单位含多个同严重度 gold findings 时，只有全部命中才计为 detected。clean false-positive denominator 是独立 clean units。该计数现由 [`api_l2_held_out.py`](../api_l2_held_out.py) 的 held-out scorer 生成。
- `已验证（TDD 合成回归）` `tests.test_api_route_qualification_report`：12 项通过，覆盖 v1 builder、route/policy/taxonomy/config/results drift、tampered bounds/claim/unknown fields、development report v4 拒绝、duplicate/non-finite JSON、qualification failure cases，以及非完美召回和误报的精确二项界。
- `已验证（合并定向回归，2026-12-12）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_route_qualification_receipt tests.test_api_route_qualification_report tests.test_api_l2_evaluation -q`：307 项通过，18.936 秒。使用 process-only `GIT_CONFIG_*`，没有改全局 Git 配置；测试使用合成数据和本机 mock。
- `已验证（全量单测，2026-12-12）` `.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 1,924 项：1,911 项成功、11 项跳过、2 项 Windows Credential Manager 合成凭据往返用例因错误码 1312 报错。未尝试在沙箱外重跑或访问宿主凭据存储。
- `已验证（loopback E2E，2026-12-12）` `.venv\Scripts\python.exe tests\run_tests.py`：8 项通过，285.912 秒，退出码 0。测试请求只访问本机 mock `127.0.0.1`；负向 fixture 的 pipeline traceback 为预期输出。未调用真实 Provider。
- `边界` `api_l2_evaluation.py` 继续只处理 development split；held-out scorer 负责离线合同和计分，API Pool reviewer/adjudicator 请求由独立 runner 执行。当前没有实际 held-out packet/key、OS 级 key 隔离或 route qualification。锁定和消费记录是本地 unsigned JSON，只防同一状态目录中的普通重启/并发重用，不防同用户篡改或旧状态回滚；若在消费后、结果落盘前崩溃，该次机会保持消耗且不能重跑。测试中的 `qualified` 数字是合成数学夹具，不是 route evidence。receipt/report 不接 production caller，生产内容、reviewer、qualification 和 publication gates 继续 fail-closed。

## 2026-12-12 API L2 route caller and request binding v2

- `已实现（API Pool route-bound caller）` `api_l2_held_out_runner.py` 提供 reviewer 与独立 adjudicator 调用入口。两者解析当前 API Pool role、profile digest 和 per-route grants，使用无自动重试的 `ApiProtocolClient`，并为每个 case/unit 通过 S2 A 签发 payload-bound one-shot permit。此模块不是 production translation workflow caller。
- `已实现（严格请求绑定）` Adjudication request/result schema 升至 v2。每个 request 绑定 packet、独立 unit、taxonomy、prompt、evaluation config、policy、当前 adjudicator route digest，并包含规范 JSON 的 SHA-256；result 必须回显完全相同的 request digest。Held-out key schema 升至 v2，保存 prompt/config/request 集合摘要及每个 unit 的 request digest。读取既有 key 或 unit sidecar 前按当前配置、route、packet 与 prompt 重算并严格比较；旧或漂移 artifact fail-closed。
- `已验证（拒绝、重放、并发、恢复）` Reviewer/adjudicator runner 测试覆盖缺少必需 text grants、route drift/共享 route、篡改 response request digest、intent replay、重复并发调用每个 case/unit 至多一次，以及子进程在收到并验证 mock response 后、保存 unit 前 `os._exit`，重启后因既有 `sent_unknown` intent 拒绝重发。Core scorer 另覆盖篡改 adjudicator request digest 与 one-shot replay rejection。此处不保护旧本地状态 rollback，符合 S2 permit A 威胁范围。
- `已验证（合并定向回归，2026-12-12）` 在 PowerShell 进程内设置 `GIT_CONFIG_COUNT=1`、`GIT_CONFIG_KEY_0=safe.directory`、`GIT_CONFIG_VALUE_0=D:/OWN/Programming/AI/TranslatorAI/Light Novel Translation Workflow System` 后，运行 `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_held_out tests.test_api_l2_held_out_runner tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow -q`：320 项通过，29.796 秒，退出码 0。首次未向 Git 子进程传递 `safe.directory` 的同命令有 5 项源码扫描错误；进程级配置后复跑通过，未修改 Git 全局配置。
- `已验证（静态，2026-12-12）` `.venv\Scripts\python.exe -m py_compile api_l2_held_out.py api_l2_held_out_runner.py tests\test_api_l2_held_out.py tests\test_api_l2_held_out_runner.py` 通过；`git diff --check` 退出码 0。Git 对另外两份已有修改文件 `api_l2_evaluation.py` 与 `tests/test_api_l2_evaluation.py` 报告既存 CRLF/LF 规范化提示。
- `边界` 320 项只使用 synthetic packet 和 loopback mock，没有真实 API 请求、凭据读取、本地 AI 或作品内容外发。API path/auth/model 行为、实际 held-out data/key、OS 级隔离和 route qualification 未验证。生产 translation workflow 没有 permit issuer caller；production content/reviewer/qualification/publication gates 仍 fail-closed。

## 2026-12-12 API L2 held-out scorer v1

- `已实现（离线合同）` `api_l2_held_out.py` 为 evaluation config、held-out packet/key、reviewer request/result、results lock 和 consumption marker 定义精确版本 schema。Packet 每个 case 必须声明 `unit_id`；API request 只携带 source/candidate，不包含 unit assignment 或 key 字段。Request/result 绑定 route、policy、taxonomy、完整 evaluation config、prompt、case 与 request digests。
- `已实现（严格评分）` v2 key 必须绑定完整 packet digest、taxonomy、AI adjudication note、声明的 API adjudicator route/grants、literal `blind_to_reviewer_results=true`、prompt/config/request set digests 和每个 independent unit 的 request digest/adjudication。`source_text` 与 `translation_text` grants 为必需项；无显式内容 policy 时 `sensitive_content` 必须为 `inconclusive`。这些字段是本地合同检查，不证明 API 调用、真实盲化或独立保管。
- `已实现（锁定与一次性消费）` `lock_held_out_results()` 严格读取结果 JSON，校验每条结果的 request/config/route/policy/taxonomy binding，并以 create-only 写入锁记录。`score_held_out_once()` 重验锁和输入后，先以 packet/config digest 排他创建消费 marker，再读取 key；按 unit 聚合 missing、abstention、verdict mismatch、severity 检出和 clean false-positive。Unit 含多个同严重度 gold findings 时，必须全部命中才算检出；同一 unit 的多个 case 只计一个试验单位。
- `已实现（进程恢复）` aggregate 以 create-only JSON 持久化。`load_saved_held_out_evaluation()` 可在完成计分后进程崩溃时返回已保存结果，不重新读取 key 或重算。若崩溃发生在 consumption marker 写入后、aggregate 落盘前，marker 保持有效且该次机会不能重跑；这是 fail-closed 的 at-most-once 行为。
- `已验证（TDD 合成回归，2026-12-12）` `tests.test_api_l2_held_out` 覆盖 schema/split/grant/attestation/request/result/key/route/unit 拒绝、duplicate JSON keys、results lock create-only、packet/result drift、unit-level aggregation、thread 与 process 并发、claim 后恢复拒绝，以及 aggregate 写入后进程退出的恢复读取。所有夹具均为合成数据。
- `已验证（合并回归，2026-12-12）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow tests.test_api_route_qualification_report tests.test_route_qualification_receipt tests.test_api_l2_evaluation tests.test_api_l2_held_out -q`：324 项通过，20.537 秒，退出码 0。子进程源码扫描使用 `%TEMP%` 临时 global config（`GIT_CONFIG_GLOBAL`，仓库路径正斜杠），运行后删除；未改用户级 Git 配置。日志中的协议错误和失败注入来自 synthetic/loopback fixtures。
- `未完成` API Pool route-specific reviewer/adjudicator caller 已有 loopback mock 覆盖，但没有真实 held-out 材料、OS 级数据/key 隔离或真实 route qualification。消费 marker、key 与 aggregate 是本地 unsigned JSON，不防同用户修改或旧状态回滚；route report、receipt 与 permit issuer 仍无 production workflow caller。无真实 API 请求、本地 AI、发布或部署。

## 2026-12-11 API L2 development packet expansion

- `已实现（development only）` The synthetic packet and Codex AI-adjudicated answer key now contain 12 cases: 9 positive, 3 clean, 8/10 finding codes, and severity counts `severe=1`, `major=7`, `minor=1`. Six added cases cover unsupported additions, inconsistent names, Chinese fluency, character voice, narrative voice, and ruby-reading wordplay. The reviewer prompt explains Japanese ruby markup and the taxonomy's non-inference boundary; its digest binding invalidates results made against an older prompt.
- `已验证（2026-12-11 本轮复验）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_evaluation -q` ran 20 tests successfully (0.045 s, exit code 0). Fixture coverage, full-answer-key scoring, packet/key digest binding, and the unchanged `qualification_claim_allowed=false` guard passed.
- `已验证` The key's `packet_content_sha256` matches the scorer's canonical digest: `5a0d73136af0f3eab8acf391ec0df181388dd804614528211fb831f2f9846fc7`. The updated taxonomy page and HANDOFF contain 39 local links, all resolving; trailing-whitespace validation passed. `git diff --check` exited 0 with pre-existing CRLF normalization warnings in `api_l2_evaluation.py` and `tests/test_api_l2_evaluation.py`.
- `边界` The original six labels received a second-pass Codex AI consistency review; the six new synthetic cases were also AI-adjudicated. None is independent bilingual gold. The current reviewer case accepts only `id/source/candidate`, so continuity facts and explicit format rules cannot be supplied; those codes remain without positive examples until a versioned request-contract change. No Provider request, local-model inference, held-out evaluation, or qualification occurred.
- `门禁` API reviewer qualification, production content sending, and publication remain fail-closed.

## 2026-12-10 API L2 taxonomy adjudication

- `已实现` 按用户指定的方案 B 建立版本化 API L2 finding taxonomy v1：10 个 code、严重度定义、stage/check mapping、边界规则和资格阈值见[taxonomy v1](evaluation/api-l2-finding-taxonomy-v1.md)。用户已批准以现有 API Pool grants 作数据类别授权，并由 AI adjudicate taxonomy 与质量结果。
- `已实现` `api_l2_evaluation.py` result schema v4、answer-key schema v3 和 development report v4 均绑定 taxonomy ID/SHA-256；answer key 绑定完整 packet canonical SHA-256，每条 reviewer result 绑定对应 case 与完整 request（prompt、rubric、taxonomy、schema、case）的 canonical SHA-256。摘要不签名或识别 provider/route/model。结果校验 finding 映射的 stage/check 都为 `fail`，并计算 finding recall、clean-case false-positive rate、verdict accuracy、缺失与弃权。CLI 仍只接收 development split，报告强制 `qualification_claim_allowed=false`。
- `已裁定（AI synthetic development）` `l2-dev-02` 为 severe prohibition reversal；`l2-dev-03` 与 `l2-dev-04` 为 major omission/title shift；`l2-dev-01/05/06` 为 clean。段落合并在未给出格式规则时不判错；普通中文姓名本地化在无 canonical-name/ruby 规则时不判错。答案键还记录 stage/check labels；无明确 policy 时 `sensitive_content` 为 `inconclusive`。这些标签不是独立双语 gold 或资格证据。
- `已实现` 正式 L2 fail-closed 入口重命名为 `require_qualified_api_l2`，拒绝原因与 API-only 设计一致；Provider、内容和发布门禁继续拒绝未许可生产流量。S2 permit 核心已实现，但尚无 workflow issuer 调用点；route-bound qualification 尚未实现。
- `已验证` secret-free `diagnose_api_pool()` 读取当前本地 profile 的非秘密 grants：2 条 Provider grant 记录，两者都含 `source_text`、`translation_text`、`book_knowledge`。不读取凭据、不联网。
- `已验证（内容绑定修复前的 S3a 快照）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_evaluation tests.test_outbound_content_safety tests.test_pipeline_contracts -q`：214 项通过。`.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_translation_review tests.test_translation_review_state -q`：127 项运行，126 项通过、1 项跳过；这些结果不验证后续的 packet/case/request digest 绑定修复。
- `已验证（packet/case 内容绑定回归，2026-12-10）` `.venv\Scripts\python.exe -m unittest tests.test_api_l2_evaluation -v`：17 项通过。用例验证同 ID 的 packet 内容变化拒绝旧 answer key、case 内容变化拒绝旧 reviewer result；packet/key 回归在修复前实际失败（未抛出预期 `ApiL2EvaluationError`），修复后通过。无 API 调用或本地模型推理。
- `已验证（request 内容绑定回归，2026-12-10）` 同一命令运行 19 项通过。新增 reviewer-request canonical digest，结果 schema 升为 v4；用例验证 digest 序列化规范，确认 prompt/rubric 请求变化时旧 result 被拒绝，并确认 scorer 不接收 request 摘要不匹配的结果。仍仅本地 development evaluator，无 API 调用或本地模型推理；此摘要不证明 route/model 身份或响应来源。
- `已验证（2026-12-10 文档与编译）` `.venv\Scripts\python.exe -m py_compile api_l2_evaluation.py tests/test_api_l2_evaluation.py` 通过；7 份活动 Markdown 的 121 个本地链接目标均存在。`git diff --check` 退出 0，Git 对上述 Python 文件报告 CRLF/LF 转换警告；未主动改写行尾。
- `已验证（2026-12-10 Responses adapter）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_protocols -q`：23 项通过。直接使用 `python -m unittest tests.test_api_protocols -v` 时，7 项在发送 mock 请求前被 outbound safety gate 以 `api_content_safety_permit_unavailable` 拒绝；按仓库约定改用 synthetic-mode runner 后通过。此本地测试只验证协议 adapter，不验证 JOJO live route。
- `未验证` 本轮没有真实翻译请求、API L2 reviewer 评测或本地模型推理；既有唯一外部 API 请求是下方记录的 JOJO 固定 synthetic route probe（HTTP 502）。用户说明 API 上游服务正常；该信息未在本工作区独立验证，现有 502 不归因于上游。JYQF 上次 timeout 的 server status/usage、JOJO 本地 saved path、protocol 和最终接收方未确认；没有 API L2 reviewer 结果、AI-blind held-out 或 route qualification。生产内容预检、reviewer 与发布路径继续 fail-closed。
- `已验证（2026-12-10 续办回归，packet/case/request 内容绑定修复前）` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,871 项总计，1,860 通过、11 跳过、0 失败，用时 251.690 秒。`.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback E2E 通过，用时 325.066 秒，退出码 0。E2E 输出包含 mock 负向场景的失败堆栈，runner 最终为 `OK`；请求仅发往 `127.0.0.1`，没有真实 Provider/API 请求。该结果不验证后续 packet/case/request digest 绑定改动。
- `已验证（2026-12-10 当前源码全量回归，packet/case/request 内容绑定修复后）` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,875 项，1,864 通过、11 跳过、0 失败，用时 244.898 秒，退出码 0。日志中的 provider 错误、429/503、模拟磁盘错误和安全拒绝来自合成用例。`.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback E2E 通过，用时 337.422 秒，退出码 0；负向 E2E 会打印预期 pipeline failure traces，runner 汇总为 `OK`。观测到的 HTTP 请求仅发往本机 mock `127.0.0.1`；这两组测试没有调用真实 Provider，也不证明 JOJO/JYQF route、API L2 qualification、permit 或真实译文质量。

## 2026-12-10 synthetic test runner 子进程传播

- `已修复` `scripts/_run_unittest_with_synthetic_mode.py` 之前只在当前 Python 进程设置 `builtins` 标记；通过该 runner 启动的子进程无法继承它。现在 runner 在当前进程环境中用 `setdefault` 注入 `TRANSLATORAI_TEST_ALLOW_SYNTHETIC_CONTENT=1` 和 `TRANSLATORAI_TEST_ALLOW_SYNTHETIC_LOOPBACK=1`，再保留原有 `builtins` 标记。环境变量只作用于 runner 及其后代进程；调用者显式给出的 `0` 或空值保持原样，继续覆盖测试模式并拒绝发送。
- `已验证` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_outbound_content_safety tests.test_api_l2_evaluation -q`：30 项通过，5.307 秒。新增回归通过独立子进程验证缺省标记可继承，以及显式拒绝值不会被 runner 覆盖；同组也覆盖无关 finding 不计为正例检出。
- `已验证` `.venv\Scripts\python.exe scripts\run_unit_tests.py`：1,876 项运行，1,865 通过、11 跳过、0 失败，243.416 秒，退出码 0。`.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback E2E 通过，328.076 秒，退出码 0。E2E 请求仅发往测试 mock 的 `127.0.0.1`；这些检查没有调用真实 Provider、运行本地模型或验证 route、API L2 qualification、permit 与真实译文质量。

## 2026-12-10 S2 permit feasibility audit

- `已验证（源码）` `credential_store.py` delegates Windows secrets to Windows Credential Manager and Linux secrets to Secret Service. `api_pool_store.py` binds stored API credentials to an API profile digest, but the repository has no signing-key lifecycle or permit-consumption ledger. This establishes available interfaces, not the state or protection of the user's live credential store.
- `已验证（本机）` The project venv provides Python `hmac`, `hashlib`, and `sqlite3`; no third-party crypto dependency is declared in `requirements.txt`. These are implementation building blocks only. No signing algorithm or durable state format has been selected.
- `已验证（源码）` `outbound_content_safety.py` HTTPX request hooks currently inspect the request URL/body and reject non-test traffic. `pipeline.py` also rejects the structured request payload before resolving the API key. `api_protocol_client.py` uses a separate `aiohttp` send path with its own retry loop, so adding a permit check only to HTTPX hooks would leave a send path uncovered.
- `已验证（源码；清单现状见 2026-12-24 提交后复验）` `PROVIDER_SEND_ROUTE_MANIFEST` in `outbound_content_safety.py` enumerates Provider call sites, including `api_l2_held_out_runner.py`. Provider sends, `require_qualified_api_l2`, and local publication checks are separate gates; a send permit must not imply reviewer qualification or publication approval.
- `已验证（源码，续核）` `api_protocol_client.py` defaults `_DEFAULT_RETRIES` to `0`, but `ApiProtocolClient` accepts a retry override and loops on retryable responses. `pipeline.py` forwards an explicit `max_retries` only when supplied and has an authorized fallback path. Permit-bound requests therefore need explicit zero retries and disabled fallback, or a separately consumed permit for every attempt and route; the current profile's no-fallback declaration does not remove the code path.
- `A 方案必要约束（本审计快照时待选）` An in-memory permit can prevent reuse only within its process. To preserve the existing rule that an unknown request outcome must not be resent after a crash, persist a run-bound outbound intent before network I/O. A recovered unresolved intent must block automatic sending; reconciliation and a new explicit confirmation are required. Do not persist or reconstruct the permit object. The user later selected A and excluded rollback of older local state from the threat model.
- `A 方案验收（本审计快照时待选）` Bind the permit to verified run/bundle and approval identity, current policy/profile digest, Provider/route/protocol/model, granted category, exact serialized request-body digest, and expiry. Consume at the shared transport gate across HTTPX sync/async hooks and the `aiohttp` adapter. Tests cover missing permit, payload/route/category/config changes, replay, concurrent consumption, retry attempts, and restart with unresolved intent; no test may contact a live Provider. Keep API L2 qualification and publication gates independent.
- `B 方案实施约束（未选择的备选方案）` If selected, use a signing secret dedicated to permits and kept by the existing OS credential-store interface, never an API key. Bind a receipt to the verified run/bundle, approval digest, policy/profile digest, exact route and granted categories, exact serialized request-body SHA-256, nonce, and expiry. Consume it durably before network I/O; disable implicit retry and fallback unless each request has a separate permit. An unknown send outcome remains consumed until reconciled.
- `B 方案风险（待定威胁边界）` A local receipt ledger can prevent ordinary duplicate/concurrent consumption, but a same-user process can access that user's credential service and a restored old ledger could restore an unconsumed state. The implementation must either add and verify rollback-resistant consumption state or explicitly bound the threat model; a signature alone does not provide one-time use.
- `审计快照状态` 当时 S2 permit A/B/C 尚未决定；之后用户选择 A。此前的 B 指版本化 API L2 taxonomy。该 feasibility audit 当时未实现 permit；后续实现状态见下节。

## 2026-12-11 S2 permit A implementation checkpoint

- `已确认（用户决策）` 使用 A：短期 permit 只驻留进程内；普通进程崩溃后的未知请求不得自动重发；恢复旧本地状态造成 intent 回滚不纳入威胁范围。
- `已实现（permit 核心）` 新增 `api_outbound_permit.py`。不可变 binding 覆盖 intent/run ID、bundle 与 approval digest、policy/profile digest、Provider/endpoint/protocol/model、当前 granted categories、operation、精确序列化 body digest 和 expiry。permit 仅在内存中保存并由锁保护单次消费。
- `已实现（崩溃恢复）` permit 返回前，ledger 以 `O_EXCL` 创建稳定 intent ID 对应文件，记录 `sent_unknown` 与脱敏摘要，flush 并 `fsync`。已有文件、损坏/不完整 marker、路径错误或写入失败均 fail-closed；恢复不重建 permit，也不自动清除 marker。旧 ledger/run-state rollback 明确不受此方案保护。
- `已接入（共享传输 gate）` `require_outbound_network_safety` 可在显式 permit context 下校验当前 binding、endpoint、operation 和精确 body digest，并消费一次。现有 HTTPX sync/async hooks 与 aiohttp client 都调用同一 network gate。没有上下文或许可时外发继续拒绝；loopback 例外仍仅限 synthetic test marker。
- `未接入生产签发` 仓库业务 workflow 没有调用 `issue_api_outbound_permit`；现有内容预检仍无条件拒绝生产内容。API L2 qualification 和 publication 是独立门禁，取得 send permit 不会放行它们。verified run/approval/current grants、route qualification 与 workflow 签发生命周期仍须完成后才可考虑生产接线。
- `威胁边界` 普通进程崩溃后的重复外发需要防止；旧本地状态回滚不在本轮保证范围。许可与 API key 分离；intent 只记录摘要和状态，不记录作品正文。
- `已验证（本地合成）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_outbound_permit tests.test_outbound_content_safety tests.test_api_protocols -q`：45 项通过，11.994 秒。覆盖缺 permit、body/route/grant/expiry 变化、重复与并发 intent 签发、同 permit 并发单次消费、HTTPX sync/async hook 单次消费、aiohttp retry 拒绝、ApiProtocolClient 收到本机 mock 503 后在第二次请求前拒绝重试、独立内容/L2/publication gate，以及 permit 已在共享发送 gate 消费后子进程异常退出、重启后同 intent 拒绝重放；未访问 Provider。
- `已验证（全量单测，2026-12-10 续验）` 沙箱内 `.venv\Scripts\python.exe scripts\run_unit_tests.py` 的两个 Windows Credential Manager 合成往返用例因系统调用错误码 1312 报错；相同命令在沙箱外复验退出码 0：1,887 项，1,876 通过、11 跳过，208.547 秒。用例使用随机凭据目标和合成 key，并在 `finally` 清理。`.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback E2E 通过，294.307 秒，退出码 0（此前同一生产源码快照的验证）；负向用例会打印预期 pipeline traceback，HTTP 只发往本机 mock `127.0.0.1`。
- `已验证（静态，2026-12-10 续验）` `.venv\Scripts\python.exe -m py_compile api_outbound_permit.py outbound_content_safety.py api_protocol_client.py tests\test_api_outbound_permit.py tests\test_api_protocols.py` 通过；`git diff --check` 退出 0，仅提示 `api_l2_evaluation.py` 与 `tests/test_api_l2_evaluation.py` 下一次 Git 写入会将 CRLF 转为 LF；19 份变更 Markdown 的本地链接目标检查为 0 缺失。未调用真实 Provider、未运行本地 AI。

## 2026-12-10 S2 workflow issuer integration boundary

- `已验证（源码）` `scripts/run_kakuyomu_workflow.py` verifies the current local bundle and plan, review/approval, full-book summary, selected episode scope, and run directory before calling `TranslationPipeline.run_all()`. It sets `Config.TRANSLATION_RUN_ID`, but does not pass a provider-request identity or issue an outbound permit.
- `已验证（源码）` `TranslationPipeline.run_all()` processes chapters sequentially. Each chapter may call annotation, initial translation, multiple proofreading attempts, optional reflection, and polishing. The episode-level `run_scope.json` does not persist a provider-stage/request ordinal. Stage attempts currently accumulate in memory and are written to `StageReports` only when the chapter fails or completes; a process crash can restart the chapter at annotation with attempt counters reset. A resumed uncertain request must therefore reuse the same deterministic stage/attempt identity and fail on its existing `sent_unknown` marker rather than advance automatically.
- `已验证（源码）` `UnifiedAgent.call()` can enter configured pool/JYQF/Gemini fallback paths, while the OpenAI SDK and `ApiProtocolClient` have separate retry mechanisms. `api_outbound_permit.logical_api_call_intent_id()` now deterministically binds run, scope type/ID, stage, and attempt; it is tested across a child-process boundary. It is not yet called by the translation workflow or an API L2 evaluation caller. Once wired, the ID must stay unchanged across transport retries/recovery, and fallback or retry must fail after its intent is recorded. Creating a fresh intent per transport attempt would defeat S2 A.
- `已验证（源码）` `api_pool_runtime.py` passes the active profile path and digest into the provider child environment and rechecks the digest when loading profile-bound credentials. Current per-provider policy is available in `Config.PROVIDER_DATA_POLICY`. The issuer can bind those active values without copying credentials into the intent ledger.
- `已验证（源码）` `require_outbound_content_safety()` still denies non-synthetic requests before transport; the transport permit gate is a separate check. Issuer call-site wiring alone cannot enable sending. Synthetic API L2 evaluation needs a narrow packet/evaluation-bound permit that excludes answer keys and cannot write reviewer decisions or publish. Production translation and reviewer requests additionally require their current bundle/approval and qualified-route evidence; publication remains a separate gate.
- `已验证（只读诊断与 plan-only，2026-12-10）` `diagnose_api_pool()` returned 25 findings, profile schema v14, existing JYQF chat and JOJO Responses role assignments, no fallback, and the already approved `source_text`/`translation_text`/`book_knowledge` grants. It read no credentials and made no network request. JOJO saved path/protocol/final recipient and JYQF timeout status/usage remain unknown; the user reports the API upstream is healthy, and the prior JOJO 502 is not attributed to the upstream.
- `已验证（plan-only，2026-12-10）` The synthetic-lantern plan remains `ready_for_review`, 4/4 verified sources, SHA-256 `d2c336ea83b6151be5a4ef94f13b610d524c4e121406d0bb5e0d1b5b7676fa8f`, with `network_requests=0`, `provider_calls=0`, `filesystem_writes=0`, and `source_text_included=false`. This does not satisfy edition review, full-book Knowledge, approval, API qualification, or translation acceptance.
- `已实现（local bundle run 恢复保护，2026-12-10）` When a new run ID is requested for a selected local-bundle episode scope, the runner scans matching work/plan runs. An overlapping `running` run requires resuming with its existing run ID; disjoint scopes may start separately. Missing or malformed scope and a run-state/directory ID mismatch fail closed. This guard only applies where the workflow persists selected episode IDs; it is not a production permit issuer or a cross-process atomic reservation.
- `已验证（定向拒绝/重放/并发/恢复，2026-12-10）` With process-only Git `safe.directory` config inherited by nested test processes, `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_outbound_permit tests.test_outbound_content_safety tests.test_api_protocols tests.test_kakuyomu_workflow -q` ran 68 tests and passed in 8.680 seconds. Coverage includes permit denial and binding changes, concurrent issuance/consumption, replay and retry denial, child-process crash/restart, cross-process logical-ID stability, existing-run resume, overlapping new-run rejection, disjoint scope, and corrupt/missing scope rejection. No Provider was called. The earlier run without inherited Git config had five source-scanning test errors caused by Git dubious ownership; the corrected run passed.
- `下一步` Wire the deterministic identity into separate synthetic API L2 evaluation and approved translation call contexts, then test that recovery, SDK/adapter retries, and fallback reuse or reject the same intent. Keep content, route-qualification, reviewer, and publication gates fail-closed; production sending remains unavailable until its route qualification and workflow evidence are present.

## 2026-12-11 S2 permit concurrency revalidation

- `已验证（定向拒绝/重放/并发/恢复）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_outbound_permit tests.test_outbound_content_safety tests.test_api_protocols tests.test_kakuyomu_workflow -q` ran 69 tests and passed in 19.622 seconds. Coverage includes missing permit and binding-change denial, same-intent replay, concurrent in-process issue/consume, HTTPX sync/async hooks, adapter retry denial before a second request, process-exit recovery denial, and local-bundle scope recovery checks.
- `已验证（跨进程竞签）` `test_separate_processes_cannot_issue_the_same_intent_concurrently` starts eight independent Python processes behind a shared start gate. Exactly one creates the durable intent and receives a permit; the other seven receive replay denials. Exactly one intent marker remains.
- `已验证（崩溃后恢复）` The crash test consumes a permit at the shared send gate, exits the child with `os._exit`, then starts a new process with the same intent. Re-issuance is denied by the existing `sent_unknown` marker. This models an ordinary process crash; restoring an older local ledger remains outside the selected threat model.
- `已验证（静态）` The permit test module passed `py_compile`; the full S2-related source/test compile and `git diff --check` were rerun for this checkpoint. The 1,887-test full-suite and 8-test loopback E2E results remain the earlier 2026-12-10 records; neither was rerun after adding this test-only regression.
- `范围` All requests used synthetic payloads; protocol tests use a local mock. No real Provider request or local AI inference occurred. The production workflow still has no permit issuer call site, and content, API L2 qualification, reviewer, and publication gates remain fail-closed.

## 2026-12-11 S2 logical-call ID integration

- `已实现（translation call identity）` `TranslationPipeline` derives a deterministic ID from the active run, stable episode key, stage, and attempt. It passes IDs to annotation and initial translation, each proofreading attempt, reflection, and polishing; stage reports include IDs where those stages emit request metadata.
- `已实现（context binding）` `UnifiedAgent.call()` binds the ID for the complete primary/fallback call. `consume_context_bound_api_outbound_permit()` rejects a missing or mismatched active ID before consuming a permit. Primary and fallback therefore share one logical intent; an already-consumed permit cannot authorize a second route attempt.
- `已验证（fallback/retry refusal）` Added `test_fallback_cannot_resend_after_primary_consumes_permit`: the synthetic primary consumes its permit and returns a simulated retryable connection error; the fallback keeps the same logical ID and is denied by the consumed permit before another send. Existing adapter coverage verifies a retry is denied before a second loopback request.
- `已验证（定向回归，2026-12-11 后续续验）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow -q` ran 263 tests and passed in 20.728 seconds. Coverage includes request rejection, payload/route/grant binding, intent replay, thread and eight-process concurrent permit issuance, single consumption, adapter retry, fallback reuse, process-exit recovery, and local-bundle run-scope recovery/reservation.
- `边界` Repository search found `issue_api_outbound_permit()` only at its definition, with no production workflow call site. `api_l2_evaluation.py` and its CLI are local request/evaluation tooling and contain no Provider client call. Translation IDs are now wired, but no permit is issued by a workflow and no reviewer request is sent. Production content, reviewer, qualification, and publication gates remain fail-closed.
- `待确认/未完成` S1 route evidence remains incomplete: JOJO saved path/protocol/final recipient and JYQF timeout terminal state/usage are unknown. The user reports the API upstream is healthy; this checkout did not independently verify that report and does not attribute the prior JOJO 502 to the upstream. Do not repeat the JOJO probe or resend the unknown JYQF request. S3 route-specific development and AI-blind held-out qualification, bundle-bound reviewed full-book Knowledge, and real translation/AI quality acceptance remain open.
- `范围` Tests use synthetic content and local mocks. No Provider request or local AI inference occurred. Existing full-suite (1,887 tests) and loopback E2E (8 tests) results are dated 2026-12-10 and were not rerun for this integration.

## 2026-12-11 local-bundle run reservation

- `已修复` The incomplete-scope guard previously ran only when callers omitted `run_id`; supplying a fresh explicit ID bypassed overlap rejection. It now checks every new local-bundle run ID against matching `running` work/plan scopes while allowing the exact ID being resumed.
- `已实现` The overlap scan and creation of `run_scope.json` plus `run_state.json` run under a cross-process OS file lock at `Workflow/Runs/.local-run-reservation.lock`. The lock rejects linked/non-regular lock paths and is limited to runs with a persisted episode scope. A second process therefore sees the first process's durable running reservation before it can create an overlapping run. The lock coordinates ordinary concurrent processes; it does not add protection against restoring older local state, which remains outside the selected S2 A threat model.
- `已验证（红绿回归）` `test_explicit_new_run_id_cannot_bypass_incomplete_episode_scope` failed before the fix because no `ValueError` was raised, then passed after the fix. `test_concurrent_local_runs_cannot_reserve_the_same_episode` holds the first process after writing its scope but before writing run state; the second process waits for the lock, then is rejected after the first reservation completes. Resume with the original ID and scope remains allowed.
- `已验证（定向拒绝/重放/并发/恢复）` The five-module synthetic runner above passed all 263 tests, including the run-reservation regressions and S2 permit rejection, replay, concurrent issuance/consumption, retry/fallback denial, and crash recovery.
- `已验证（静态）` `py_compile` passed for the changed workflow and test plus the permit/pipeline modules and their focused tests. `git diff --check` exited 0 with two existing CRLF normalization notices; active Markdown relative-link checks passed with no missing targets.
- `验证环境说明` The first combined run had five source-scanning test errors because child `git` processes did not inherit this checkout's required `safe.directory` value. The successful rerun supplied it only to the PowerShell process and descendants using `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_0=safe.directory`, and `GIT_CONFIG_VALUE_0`; no global Git configuration was changed.
- `范围` No real Provider requests, local AI inference, publication, or deployment occurred. The workflow still has no production permit issuer, and content, API reviewer, qualification, and publication gates remain fail-closed.

## 2026-12-11 production issuer prerequisite audit

- `已复验（2026-12-11 02:28 CST）` 五模块 synthetic runner `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow -q`：263 项通过，20.555 秒。覆盖无 permit/绑定变化拒绝、同 intent 重放拒绝、线程及 8 个独立进程并发签发、permit 并发单次消费、HTTPX sync/async、adapter retry 与 pipeline fallback 二次发送拒绝、`os._exit` 后重启恢复拒绝，以及 local-bundle run reservation。Git `safe.directory` 仅通过 process-only `GIT_CONFIG_*` 传给本次命令及子进程。
- `已验证（门禁边界）` 定向用例确认 outbound permit 不会绕过生产内容、API L2 qualification 或 publication gate；无 permit 的外部发送在传输前被拒绝。源码搜索仍未发现生产 workflow 调用 `issue_api_outbound_permit()`，因此本次测试不构成真实发送授权或 route qualification。
- `范围` 测试只使用合成数据与 loopback mock；没有 Provider 请求、没有本地 AI 推理。旧本地 ledger/state rollback 仍明确不在 S2 A 威胁范围。

- `已验证（源码）` `scripts/run_kakuyomu_workflow.py` reloads the current local bundle/plan, validates the full-content review and approval receipt, requires bundle-bound full-book summary coverage, validates the selected episode set, and creates/resumes a run scope before invoking the pipeline. `verify_approval_receipt()` binds the receipt to the current plan and, for AI-edition plans, the current full-content-review digest. This is local integrity/freshness validation, not a cryptographic identity proof for the approver.
- `已验证（源码）` `api_pool_store.py` checks each configured role against the supported data-category set and requires the categories for assigned roles; `api_pool_runtime.py` carries the active profile path/digest and grants into runtime configuration without putting credentials in the permit ledger. The already-approved categories remain `source_text`, `translation_text`, and `book_knowledge`; no new category is needed or added.
- `已验证（源码）` `OutboundPermitBinding` can bind run, bundle, approval, policy/profile digests, provider route/protocol/model, grants, exact payload digest, operation, and expiry. `issue_api_outbound_permit()` accepts that binding and writes its one-time intent marker, but does not itself load or verify the underlying bundle, approval, profile, grant, or route-qualification evidence. Repository search still finds no production caller.
- `已验证（源码与拒绝测试）` There is no route-bound API L2 qualification-receipt schema/loader or Provider reviewer sender. Outside synthetic test mode, `require_outbound_content_safety()`, `require_qualified_api_l2()`, and publication checks independently reject; existing tests assert those refusals even when an outbound permit object exists.
- `实施边界` Do not connect the generic issuer to the workflow until a route-specific qualification receipt has a defined, validated contract and the issuer can re-derive current run/bundle/approval/profile/grant/route bindings. The already-approved send/reviewer direction and categories do not replace route qualification. Keep all production content, reviewer, qualification, and publication gates fail-closed.
- `下一步` Reconcile only the existing redacted route evidence and the unresolved JYQF timeout (do not resend or repeat probes); then define the route-bound qualification receipt and add independent missing-prerequisite denial tests before any production issuer call site. Continue without Provider calls until those inputs exist.
- `未执行` No API request, local AI inference, publication, or deployment occurred during this audit.

## 2026-12-11 synthetic content marker isolation

- `已验证（2026-12-11 04:05 CST 复跑）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_outbound_permit tests.test_api_protocols tests.test_outbound_content_safety tests.test_pipeline_contracts tests.test_kakuyomu_workflow -q` passed 266 tests in 18.181 seconds. The first run omitted process-only Git `safe.directory`; five source-scanning tests then errored in child `git ls-files` processes. Rerunning with `GIT_CONFIG_COUNT=1`, `GIT_CONFIG_KEY_0=safe.directory`, and this checkout as `GIT_CONFIG_VALUE_0` passed all tests without changing global Git configuration.
- `已验证（新增 fail-closed 回归）` `test_synthetic_content_marker_does_not_authorize_external_send` sets `TRANSLATORAI_TEST_ALLOW_SYNTHETIC_CONTENT=1` while leaving the loopback marker empty. The production `guarded_httpx2_sync_client()` factory is exercised with a local `MockTransport`; content preflight accepts the synthetic payload, then the request event hook rejects `https://provider.invalid/v1/responses` with `api_content_safety_permit_unavailable`, and the transport handler remains uncalled. This proves the test-only content marker alone cannot authorize a non-loopback send.
- `已验证（async fail-closed 回归）` `test_synthetic_content_marker_does_not_authorize_async_external_send` exercises the same denial through `guarded_httpx2_async_event_hooks()` and `httpx2.AsyncClient` with a local `MockTransport`. The async hook raises `api_content_safety_permit_unavailable` before the transport handler is called.
- `已验证（OpenAI SDK retry 回归）` `tests.test_api_outbound_permit.ApiOutboundPermitTests.test_openai_sdk_retry_is_denied_after_first_permit_consumption` uses `get_openai_client()` and the actual `AsyncOpenAI` client with local `MockTransport`. A capture request establishes the exact wire body; the guarded request consumes its permit, receives a synthetic 503, and the SDK's configured retry is refused by the hook with `api_outbound_intent_replay` before a second transport-handler call. The mock handler observes exactly one send. The test stubs only the synthetic provider-origin classification and policy grant; no credentials are loaded and no Provider is contacted.
- `覆盖` The five modules also exercise permit rejection, payload/route/grant binding, replay, concurrent issuance and consumption, OpenAI SDK and adapter retries, fallback denial, ordinary process-crash recovery, and local-bundle run reservations.
- `边界` The suite uses synthetic data and local mocks; the new case does not contact the example endpoint. No Provider request, local AI inference, publication, or deployment occurred. The production workflow still has no permit issuer call site; content, reviewer, qualification, and publication gates remain fail-closed. Restoring older local state remains outside the selected S2 A threat model.
- `未重跑` The prior 1,899-test full-suite result and 8-test loopback E2E result predate this added regression. The two Windows Credential Manager tests from that full-suite run remain unverified; this focused pass does not change their status.
- `上游状态（用户确认，2026-12-11）` API 上游服务本身正常；本次只运行本机合成测试，没有重测上游。此前 JOJO 502/JYQF timeout 的 route 与请求账务问题仍单独待核，不据此归因为上游故障。

## 2026-12-11 full regression verification

- `已验证（定向）` The five-module permit/protocol/content-safety/pipeline/Kakuyomu synthetic runner passed 263 tests in 20.728 seconds. The current implementation and reservation-specific cases are detailed above.
- `部分通过（全量单测）` `.venv\Scripts\python.exe scripts\run_unit_tests.py` ran 1,899 tests in 232.545 seconds: 1,886 passed, 11 skipped, and 2 Windows Credential Manager round-trip tests errored with code 1312 (`test_persisted_profile_round_trip_with_windows_store`, `test_windows_credential_round_trip_with_synthetic_key`). The errors occurred while the sandboxed process attempted host credential-store writes. An outside-sandbox rerun was requested and rejected because it would write/delete entries in the host Windows Credential Manager; no workaround or host credential-store mutation was attempted. These 2 tests remain unverified, not passed.
- `已验证（loopback E2E）` `.venv\Scripts\python.exe tests\run_tests.py` ran 8 tests in 282.212 seconds and exited 0. HTTP requests observed in the runner targeted its local mock at `127.0.0.1:50996`. Negative fixtures print expected content-filter and paragraph-alignment tracebacks while the suite result remains `OK`.
- `范围` No real Provider API request, local AI inference, publication, or deployment occurred. The E2E result validates the mock workflow only; it does not establish route availability, API L2 qualification, or real translation quality.

## 2026-12-11 API Pool metadata recheck

- `已验证（只读、非秘密）` Ran `.venv\Scripts\python.exe -c "from api_pool_diagnostics import diagnose_api_pool; rows = diagnose_api_pool(); print('diagnostic_count=' + str(len(rows))); [print(row.code + ': ' + row.message) for row in rows if row.code in {'API_DIAG_PROFILE_VALID','API_DIAG_LEGACY_SCHEMA','API_DIAG_ROUTE','API_DIAG_FALLBACK','API_DIAG_PROVIDER','API_DIAG_CAPABILITY_UNKNOWN','API_DIAG_CAPABILITY_DECLARED','API_DIAG_CAPABILITY_REGISTRY_INVALID'}]"`. It returned 25 findings. The diagnostic implementation documents that it does not load credentials or make requests; its test patches secret reads, DNS and network calls to fail if attempted.
- `已验证（配置声明）` The profile remains schema v14 while code supports v15. JYQF is assigned to annotation, knowledge generation, metadata translation, initial translation, proofreading, rework, reflection, and style; JOJO is assigned to knowledge review and final review. The configured protocols are `openai-compatible-chat` and `openai-responses`; no fallback is configured. Both Provider entries declare only the already-approved `source_text`, `translation_text`, and `book_knowledge` categories.
- `未知` Diagnostics expose endpoint origins, not saved paths or final recipients, and do not verify the endpoint's actual protocol support or availability. Capability sources remain `unknown`; JYQF tokenizer compatibility is `approximate`, JOJO tokenizer status is `unknown`. JOJO's declared origin-verification date `2026-12-12` is in the future relative to this check and is not evidence. The user reports the API upstream is healthy; this local check neither verifies nor disputes that report.
- `已验证（2026-12-11 本轮复验）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_pool_diagnostics -q` ran 41 tests and passed in 4.631 seconds. Coverage includes secret-read and network/DNS denial in the diagnostic path and redaction of saved URL paths. No profile migration, route probe, Provider request, or local AI inference occurred. Do not repeat the JOJO probe or resend the unknown JYQF timeout.

## 2026-12-10 current API Pool snapshot

- `已验证（非秘密诊断）` Ran `.venv\Scripts\python.exe -c "from api_pool_diagnostics import diagnose_api_pool; rows = diagnose_api_pool(); print('diagnostic_count=' + str(len(rows))); [print(row.code + ': ' + row.message) for row in rows if row.code in {'API_DIAG_PROFILE_VALID','API_DIAG_LEGACY_SCHEMA','API_DIAG_ROUTE','API_DIAG_FALLBACK','API_DIAG_PROVIDER','API_DIAG_CAPABILITY_UNKNOWN','API_DIAG_CAPABILITY_DECLARED','API_DIAG_CAPABILITY_REGISTRY_INVALID'}]"`. It returned 25 findings, did not load credentials, and made no network request.
- `已验证（配置声明）` The saved profile is structurally valid schema v14, while code supports v15; it is legacy and no migration was performed. `INITIAL_MODEL`, `PROOFREAD_MODEL`, `REWORK_MODEL`, `REFLECTION_MODEL`, `STYLE_MODEL`, `KNOWLEDGE_MODEL`, `ANNOTATION_MODEL`, and `METADATA_TRANSLATION_MODEL` map to the existing JYQF slot (`gemini-3.6-flash`, `openai-compatible-chat`). `FINAL_REVIEW_MODEL` and `KNOWLEDGE_REVIEW_MODEL` map to the existing JOJO slot (`gpt-6.1-terra`, `openai-responses`). No fallback is configured.
- `已验证（类别声明）` Both active Provider slots list exactly `source_text`, `translation_text`, and `book_knowledge`, matching the user's approved API Pool categories. This is local configuration evidence, not proof of the remote recipient or grant enforcement by an upstream.
- `未知` JYQF's model-capability record labels tokenizer compatibility `approximate`; JOJO's is `unknown`. Both capability records have `source=unknown` (unverified). The JOJO profile declares a model-origin verification date of 2026-12-12, which is in the future relative to this snapshot date, 2026-12-10; treat it as invalid evidence until corrected and rechecked.
- `已核对（JOJO 服务方文档，2026-12-10）` JOJO Code 的 [Codex 配置说明](https://docs.jojocode.com/zh/docs/setup/codex)将 Responses 列为协议，并要求 base URL 为 `https://max2.jojocode.com/v1`；其[错误说明](https://docs.jojocode.com/zh/docs/errors)也以 `/v1` 为 base URL，并将 HTTP 502 的可能原因列为 URL、协议、代理或 upstream。源码 `api_protocols.generation_endpoint()` 会在保存的 base URL 后追加 `/responses`。这核实服务方公布的合同，不证明本地 profile 的完整 path 或实际 route/upstream，也不能诊断本次 502。
- `已验证（当前 saved-route probe，2026-12-10）` 通过 Clash `127.0.0.1:7897` 执行 `.venv\Scripts\python.exe scripts\configure_api_pool.py --probe-saved GPT-6.1-Terra-JOJOCode-GPT-Plus`，向 JOJO route 发送一次程序内固定 synthetic 文本；返回 `server_error`、HTTP 502，CLI 未报告 usage，未显示响应正文。profile diagnostics 刻意只显示 origin，不暴露 base path；当前 502 不能据此归因于 path、proxy 或 upstream。未重试，route 未 qualify。
- `未知` JYQF 上次固定请求的服务端执行/usage 仍未核实；没有找到可核验的 JYQF 官方公开 API 文档。未知 timeout 不重试。JOJO 本地 base path、最终接收方/upstream 与连通性仍未验证；此前 HTTP 404 是 2026-12-09 的历史探测结果。
- `待配置所有者提供（仅非秘密证据）` JOJO 请提供已保存 base URL 的 scheme/path、配置 protocol 和最终 route 接收方，可来自 API Pool 设置界面或服务方账户的 route 信息；去除用户名、密码、query、headers、API key 和其他令牌。JYQF 请从服务方 usage/request history 核对上次 timeout 的 request ID、服务端终态及可得 usage/cost，不提供 request body 或凭据。把脱敏摘要和证据时间记在本节；若无法取得，保持 `未知`。上游健康按用户说明记录，不要求重复探测或重发 JYQF 请求。
- `已验证（本轮）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_outbound_content_safety -q` ran 10 tests successfully. `outbound_content_safety.py` passed `py_compile`; 17 changed Markdown files had 256 local link targets checked with none broken, and `git diff --check` passed. These checks do not validate an unimplemented permit signer or a live Provider route.

## 2026-12-10 local pilot knowledge scope

- `已验证` The active short-story pilot is `projects/synthetic-lantern`. Its ignored `Workflow/Plans/local-v2-translation-plan-2026-12-09.json` was rechecked with the repository's provider-free `--plan-only` path against its recorded `SourceArchive-v3` and `Translations` roots. Result: `ready_for_review`, 4 episodes, 4 verified sources, plan SHA-256 `d2c336ea83b6151be5a4ef94f13b610d524c4e121406d0bb5e0d1b5b7676fa8f`; network requests, Provider calls, filesystem writes, and report-included source text were all zero/false.
- `已验证` The matching `machine_structural` review record binds that same plan hash and has 4/4 `mapping_decision=pass`, 4/4 `ai_edition_decision=pending`, and 4/4 `human_edition_decision=pending`. `Workflow/Approvals/` and `Workflow/Runs/` are absent. These are source-edition review states; they do not establish API L2 qualification or translation-quality acceptance.
- `已更正` The local-bundle CLI validation message now says `AI edition translation requires --review and --human-index`; this describes the input edition and does not invoke a local model.
- `已验证` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_kakuyomu_workflow -q` ran 17 tests successfully. `scripts/run_kakuyomu_workflow.py` passed `py_compile`; a local-bundle invocation missing `--review`/`--human-index` exited 2 with the expected message before workflow execution. Five affected-document link targets exist and `git diff --check` passes; Git emitted only CRLF normalization notices for two other modified files.
- `已验证` `projects/synthetic-lantern/Knowledge/` is absent. `projects/祝福のネトラレラ/Knowledge/` exists and contains files named `STORY_SUMMARY_reviewed.json` and `Glossary_reviewed.json`, but it is a different project path; their contents and lineage were not inspected, and they are not evidence of knowledge bound to the short-story pilot.
- `未知` No reviewed full-book Knowledge bundle for the current pilot has been verified. The separate project's files were not checked against the pilot's current bundle identity and must not be treated as satisfying its knowledge gate.
- Command: `.venv\Scripts\python.exe scripts\run_kakuyomu_workflow.py --source-root projects\synthetic-lantern\SourceArchive-v3 --translation-root projects\synthetic-lantern\Translations --local-bundle-plan projects\synthetic-lantern\Workflow\Plans\local-v2-translation-plan-2026-12-09.json --plan-only`. The first attempt used the project root instead of the plan-bound source root and was rejected; the command above uses the recorded roots and exited 0. This validates the current plan/bundle mapping only, not Knowledge, API availability, translation, or approval.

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

## 2026-12-14 API L2 seeded target generation contract

- `实现` `api_l2_held_out_runner.py` 的 generation request schema 升为 v2，generation plan 接受逐 case `case_targets`。每个 finding target 必须使用 taxonomy v1 已登记 code 与 `severe|major|minor` severity；空 finding list 表示请求 clean candidate。目标及对应定义/guidance 进入仅用于 generation 的 request，并被 canonical request digest 绑定。Generation manifest 仅保存 request/content digest、route、prompt/config、premise 与 unit/case provenance，不保存目标标签；whole-packet independence audit 和 blind adjudicator 从 packet 无法取得目标。目标只用于引导样本生成，不作为答案键，实际 labels 仍由 AI adjudicator 审定。
- `TDD` 新增 loopback 用例先在旧 `_validate_generation_specs()` 的 exact-key 检查处失败；随后新增版本断言又在旧 request schema v1 上按预期失败。升至 v2 后 positive/clean targets、packet 不含目标标签、未知 finding code 发送前拒绝及 target drift 恢复拒绝均通过。
- `验证（本地 synthetic/loopback）` `.venv\Scripts\python.exe -m unittest tests.test_api_l2_held_out_runner.ApiL2HeldOutRunnerTests.test_seeded_targets_reach_only_generator_and_stay_out_of_packet tests.test_api_l2_held_out_runner.ApiL2HeldOutRunnerTests.test_api_generator_rejects_unknown_seeded_finding_code_before_send -q`：2 项通过。测试还将 packet 交给本机 mock independence audit 与 adjudicator，并断言两种请求均无 target 字段。首次运行十模块回归时 5 个源码盘点用例的 `git ls-files` 子进程因没有 Git safe.directory 配置而报 ownership error；同命令在当前 PowerShell 进程设置 `GIT_CONFIG_COUNT/KEY_0/VALUE_0` 后复跑：352 项通过，退出码 0。配置仅传给该测试进程及子进程，未改全局 Git 配置。
- `未验证/风险` 本轮无真实 API 请求；不能声称配置 route 上的模型实际按 target 生成可审定缺陷、目标严重度正确或 clean false-positive 可控。独立 story 数量与分布、route-specific evaluation config freeze、AI-blind held-out qualification 和 route receipt 尚未完成。生成、审计、adjudication 及 production gates 继续 fail-closed，直到各自前置证据通过。
- `下一步` 形成 route-specific evaluation config proposal，明确正例 finding/severity 与 clean 单位覆盖及基于冻结阈值所需的独立 story 数；先核对计划及依赖，再冻结配置，然后使用新的 packet/intent API 生成、审计、盲态 adjudicate/review，并执行 one-shot exact-bounds qualification。旧 `sent_unknown` intents 不重放。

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

> 历史快照：本节记录 taxonomy v1 与 AI adjudication 完成之前的状态；当前实现与验证见本页顶部“2026-12-10 API L2 taxonomy adjudication”。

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
