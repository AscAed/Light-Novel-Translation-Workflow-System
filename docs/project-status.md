# 项目现状

本页只记录当前代码、仓库配置和明确标注日期的数据状态。历史验证明细见[历史文档索引](history/README.md)。

## 2026-12-25 当前 checkout：合成安全 runner 修复与 PR 收尾

- `已修复` 内容安全测试的环境变量不能单独开启 synthetic content、publication 或 loopback 许可；这些开关仍要求当前进程设置仓库测试 runner 标记。E2E 子进程及其 CLI 派生脚本现在通过专用测试 bootstrap 继承该标记，生产 CLI 的授权逻辑未放宽。
- `已验证（本地）` `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_outbound_content_safety tests.test_translation_review -q`：97 项通过、1 项 Windows 能力跳过；`.venv\Scripts\python.exe scripts\run_unit_tests.py`：2,018 项运行、11 项跳过、0 失败；`.venv\Scripts\python.exe tests\run_tests.py`：8 项通过。请求只到本机 loopback mock。
- `Git 边界` 以上修复已提交并推送到 HEAD `c85bc7414e0009bf8dbfaf6f09f1f6c5fc0bf11b`；PR #72 的 run `51621671445` 已重新通过 Ubuntu/Windows CI。正式 GitHub reviewDecision 仍为空，当前 PAT 的批准和合并请求均被权限拒绝。
- `未改变的限制` API L2 qualification、production issuer、bundle-bound reviewed full-book Knowledge、真实翻译和 AI/reader/EPUB 验收仍未完成，生产门禁继续 fail-closed。AI 复核和本地 mock 结果不能替代正式审批或真实质量验收。

## 2026-12-24 API synthetic calibration 更新

- `已执行（一次性授权）` 用户批准读取现有 API Pool credentials，并经本机代理运行一次小型 synthetic calibration。调用使用新 packet ID `api-l2-calibration-codex-approved-once-01`、2 个虚构 story units/4 cases；未发送真实作品内容或使用本地 AI。
- `结果` generation 2 units、whole-packet independence audit、2-unit adjudication/key 完成；reviewer 仅 1/4 cases 有效 sidecar，第二个 reviewer response 被严格拒绝，另外 2 个 cases 未发送。CLI exit 1，未生成 aggregate reviewer results、qualification score 或 route receipt。失败字段未知，没有检查失败 response。
- `防重放` 新 ledger 有 7 个 `sent_unknown` intent，全部按已消耗处理，不重放。该 one-time API authorization 已用完；新 live batch 需要重新明确授权。生产发送与资格门禁继续 fail-closed。
- `下一步` reviewer contract、CLI 发送前置、route inventory 与活动文档审计均已完成；拒绝、不落盘、不重放、并发和 partial-sidecar 恢复回归通过。最新失败 response 未保存，字段未知；7 个新 intent 与 run2 的 9 个 intent 均消耗且不得重放。继续 S3 qualification 前须另行明确授权新 held-out batch；样本计划为 118–156 个独立 story units、约 355–469 个逻辑请求（不是 token/费用估算），并使用全新 packet/output/intents。新授权之前不发 API，生产门禁 fail-closed。证据与限制见[开发记录](development.md#2026-12-24-calibration-拒绝恢复离线续核)及[交接记录](../.ai/HANDOFF.md)。

## 2026-12-24 当前 checkout 与提交后状态

- `已验证（代码基线）` 当前代码提交为 `c85bc7414e0009bf8dbfaf6f09f1f6c5fc0bf11b`；GitHub Actions run `51621671445` 的 Ubuntu/Windows Python 3.14 单测与 loopback E2E 均通过。此前 `a95de8d` 与 run `51605336681` 保留为历史基线，当前依赖、路径和 synthetic runner 修复见[开发验证](development.md#2026-12-24-合成测试标记不能单独放行内容)。
- `路线图位置` local v2 S4 有合成与 loopback 验证；S2 permit 核心和 S3 API L2 工具链已有实现，但 S3 route qualification 未完成。项目整体仍停在 S3 资格门槛之前，S5 真实内容试点及 S6 质量交付验收尚未开始。
- `此前代码复验（ae9cd9c 基线）` route manifest 修正与 calibration CLI preflight 改动后，全量单测 2,016 项、11 项跳过、0 失败；loopback E2E 8 项通过。完整证据见[开发与验证](development.md#2026-12-24-calibration-拒绝恢复离线续核)。这些仍是本机 synthetic/loopback 测试，不证明真实 API route 或资格。
- `PR 状态` PR #72 为 ready/open，HEAD `c85bc74`，`mergeable=CLEAN`；CI run `51621671445` 的 Ubuntu/Windows Python 3.14 任务均通过。GitHub 尚无正式 review decision。当前 PAT 提交正式批准、请求 Copilot review 和合并均返回 `403 Resource not accessible by personal access token`，因此当前未合并。AI 评审结论不能代替正式审批。
- `依赖/安全审计限制` 当前 Windows venv `pip check` 通过；经代理使用临时 `uvx` 环境运行 `pip-audit --path .venv\Lib\site-packages` 返回 `No known vulnerabilities found`。50 个 distribution 均至少提供 SPDX expression、传统 License 字段或 License classifier 之一，但这些元数据不等于许可证全文/分发义务已核验。仓库无 lockfile，完整许可证审查仍未完成。范围与命令见[开发验证记录](development.md#2026-12-24-当前-venv-漏洞与许可证元数据复核)。
- `qualification config` credential-free builder 已在 ignored scratch 创建并冻结 schema v3 route/profile snapshot，strict dry-run 通过；本机 proxy TCP/TLS 对两条 configured origins 成功。profile schema v14、JYQF approximate tokenizer、JOJO unknown tokenizer 及实际 API behavior/quality 未验证；digest 与完整限制见[API L2 样本计划](evaluation/api-l2-qualification-sample-plan-v1.md#verification-and-remaining-gates)。这不是 qualification receipt 或新批次发送批准。
- `API L2` v4 calibration 已完成 generation、whole-packet audit 和 blind key；4 个 reviewer case 中 3 个 sidecar 通过严格校验，1 个 response 被拒且未保存。具体不匹配字段未知。9 个 run2 intents 均已消耗且不得重放；没有完整 reviewer aggregate、qualification score 或 route receipt。
- `仍未完成` 足量独立 held-out materials、完整 reviewer results、AI-blind one-shot qualification、production workflow issuer caller、bundle-bound reviewed full-book Knowledge、真实翻译与 AI/reader/EPUB 验收。qualification config v3 本地 artifact 已冻结，但不证明 route 已 qualified；新批次仍需单独授权。生产 content/reviewer/qualification/publication gates 保持 fail-closed。
- `部署与能力` 仓库是本地 Python CLI，并有 Windows/Ubuntu CI；没有已验证的应用打包或线上部署配置。CI、合成测试和 loopback 不证明真实 route、账户额度、模型身份、质量或生产部署可用。
- `route inventory` 新 HEAD 首次全量回归发现 `api_l2_held_out_runner.py` 的一处 Chat Completions 发送未列入静态 route manifest；已登记并通过覆盖所有 tracked call sites 的合同测试。reviewer/qualification/production gate 状态未改变。
- `约束（发送前基线）` 编辑本段基线记录时只执行本地测试、no-send config preflight 与文档核对；当时没有加载凭据或发送 API。之后一次性 synthetic calibration 授权与结果见本页上一节。该授权现已用完；后续新 batch 需重新明确授权并使用 fresh packet/output/intents。用户曾表示暂不设预算上限，但真实价格、用量及总费用仍未知，均须如实记录。

阶段定位、差距成因、阶段任务与停止条件见[2026-12-24 API L2 资格路线差距审计](audits/2026-12-24-api-l2-qualification-roadmap-review.md)。

## 2026-12-24 mixed-diff 验证快照（基线 d418ec7）

- `已验证（synthetic/loopback）` `.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 2,012 项、11 项跳过、0 失败，284.804 秒；`.venv\Scripts\python.exe tests\run_tests.py` 运行 8 项 loopback E2E，281.860 秒通过。请求仅到本机 mock，未调用真实 Provider 或本地模型。
- `已验证（静态）` 25 个改动/新增 Python 文件 `py_compile` 通过，`pip check` 无依赖冲突，23 份改动 Markdown 的本地链接目标无缺失，`git diff --check` 退出 0（Git 提示既有 CRLF/LF 规范化）。
- `已复核（范围）` 当前基线 `d418ec745130e46c523dcc2f94b546b071ba5c3e`；审阅开始时有 32 个已修改 tracked 文件与 18 个未跟踪路径。核心 permit/qualification/runner/pipeline 调用边界已复核，并行只读审阅未发现可证实的发送门禁绕过或 permit 重用缺陷。未暂存、提交或清理既有工作。
- `仍未完成` qualification-specific frozen config、足量且独立的 held-out materials、完整 reviewer results、one-shot route qualification、production workflow issuer caller、bundle-bound reviewed full-book Knowledge、真实翻译和 AI/reader/EPUB 验收。run2 的 9 个 intents 已消耗且不可重放；任何新 API batch 仍需单独明确授权。production gates 保持 fail-closed。
- `边界` 未读取 profile/credentials、未调用 API、未运行本地 AI、未改 ignored artifacts。CI 是 Windows/Ubuntu Python 3.14 unit + loopback E2E；本地通过不等于线上部署或 route 可用。仓库没有独立应用打包/部署配置；依赖未锁定，未做无依据升级或删除。

该 mixed-diff 记录的审阅路径和限制见[2026-12-24 自检续审](audits/2026-12-24-project-self-check-continuation.md)；它不是 `9a6f4f3` 的重跑结果。

## 2026-12-23 最新全量回归

- `已验证（synthetic/loopback）` `.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 2,008 项、242.569 秒、exit 0；runner 设置 synthetic/loopback 标记，无真实 API 请求。摘要仅保留 `Ran ...` 行，skipped 子计数未捕获。
- `已验证（定向）` 十模块 API L2/permit/protocol/safety/pipeline/workflow regression 391 项通过，41.835 秒；只访问本机 `provider.invalid` mock。
- `仍未完成` 这些本地测试不构成 route qualification。资格材料、完整 reviewer results、qualification-specific frozen config、one-shot qualification、production issuer 调用、bundle-bound reviewed full-book Knowledge 和真实翻译/质量验收未完成；production gates fail-closed。

## 2026-12-23 API L2 mixed-diff continuation review

- `已复核（核心交界）` 继续检查 config/packet/key/result contracts、route-bound API caller、permit/intent ledger、transport gate、pipeline call IDs、retry/fallback 和 local-run reservation；未确认新的可复现缺陷。该结论不覆盖所有非核心文档差异。
- `已验证（synthetic/loopback）` 同一十模块定向回归 391 项通过，39.961 秒；只使用 `provider.invalid` loopback mock，未读凭据、未发真实 API、未运行本地 AI。受影响 Python modules `py_compile` 和 `git diff --check` 通过。
- `仍未完成` 资格材料、完整 reviewer results、qualification-specific frozen config、one-shot qualification、production issuer 调用、bundle-bound reviewed full-book Knowledge，以及真实作品与 AI/reader/EPUB 验收未完成。生产门禁 fail-closed；run2 的 9 个 intent 已消耗且不得重放。

## 2026-12-23 workflow boundary review

- `已验证（synthetic/loopback）` 当前 checkout 的十模块 S2/S3 与 workflow 回归 391 项通过（57.435 秒）；请求均由本机 `provider.invalid` mock 响应。
- `已复核（范围有限）` permit/replay、pipeline logical-call ID、local-run reservation、held-out scorer 和 route/config contracts 的选定交界未发现新的已确认缺陷。仓库没有 `design/` 或 CLI 专用 `design/cli.md`，审查依据为现存架构、工作流、安全文档和测试。
- `未完成` 完整 mixed-diff 审查、qualification artifact/materials/reviewer/one-shot qualification、production issuer、bundle-bound reviewed full-book Knowledge、真实作品及 AI/reader/EPUB 验收仍待完成。生产 gates fail-closed；新 API batch 需单独授权且不得复用已消费 intents。

## 2026-12-23 adjudicator key 并发恢复

- `已修复` 最终 key create-only 冲突恢复补齐 config/request-set digest，避免已存在有效 key 在并发创建窗口被错误调用 `_load_existing_key()` 后抛 `TypeError`。
- `已验证（synthetic/loopback）` 新增 race-recovery regression；runner 41 项通过，十模块回归 391 项通过。测试断言已有 key 被严格重验并恢复，且无新增或重发 API 请求。
- `当前门禁` receipt/report schema v3；production workflow issuer 仍无调用点。未运行全量测试；真实 qualification、作品翻译与质量验收未完成，生产 gate 继续 fail-closed。

## 2026-12-23 centralized API L2 evaluation config

- `已实现/已验证（assignment summary）` `summarize_held_out_assignments()` 严格重验 packet/key 后汇总真实 key findings、lineage、context presence 和 severity/code overlap；不读 reviewer results 或 generation targets，不发 qualification/permit/gate token。held-out 38 项、十模块 synthetic/loopback 390 项通过；首次十模块尝试的 5 个 Git ownership 子进程错误已通过仅进程级 safe.directory 重跑消除。
- `全量单测限制（最新续验）` 2,007 项：1,994 passed、11 skipped、2 errors，仍为两个 Windows Credential Manager synthetic round-trip 用例写入错误码 1312；命令 exit 1。没有改权限或凭据设置。
- `已核对（sample allocation）` 配置/报告阈值与 sample plan 的 zero-error 59/29/9/59、118-156 unit 范围一致。runner 调用粒度给出 `2U+C+1` logical request count；它不是费用估算，实际 per-case token 与 route tariff 未知。
- `已修复/已验证（duplicate premise preflight）` generation preflight 与 packet loader 共用 NFKC + Unicode whitespace collapse + casefold premise identity。TDD 两条测试先复现漏检，再修复；四模块 97 项（19.771 秒）、十模块 synthetic/loopback 384 项（42.189 秒）通过，mock 零真实 API。
- `全量验证限制（本次续验）` 2,001 项：1,988 passed、11 skipped、2 errors，均为两个 Windows Credential Manager synthetic round-trip 写入错误码 1312；命令 exit 1。未提升权限或更改凭据服务设置。
- `补充验证（2026-12-23 calibration）` 一次 packet v3 synthetic API calibration 未形成有效 key，reviewer 未运行；五个 intent markers 不得重放。没有真实作品内容或本地 AI。随后本地修复 adjudication request/result v4：动态 schema 只允许该 unit 中出现的位置 tokens，sidecar 保存前与恢复时按 case 严格校验。
- `已修复/已验证（sample minima 与 context matrix，2026-12-23）` scorer 按 config 强制 severe/major/minor/clean minima；qualification generation 在创建 intent/请求前拒绝 underfilled plan。边界测试分别覆盖 severity、clean、code 独立 unit 计数与 strata overlap；五种 context-dependent code 的缺失拒绝/字段绑定均通过。四模块 95 项、十模块 synthetic/loopback 382 项通过（40.079 秒）；mock 请求只访问 loopback。
- `全量验证限制` 全量单测 1,999 项：1,986 通过、11 跳过、2 个 Windows Credential Manager 错误码 1312；这两个 synthetic round-trip 测试在沙箱外定向复跑通过。全量命令仍记录为 exit 1，不称为完整 suite pass。
- `已修复/已验证（reviewer 恢复，2026-12-23）` TDD 发现 reviewer partial-sidecar 恢复把 packet case map 传给完整-packet validator，致使先前已保存的有效 sidecar 被误判无效；已修复为传入 packet。新增回归覆盖前序 sidecar 字节不变、错误 digest case 不落盘、无 aggregate 且恢复不重放。
- `已实现` `translatorai.api-l2-evaluation-config.v3` 严格校验四阶段 route、prompt、request/result schema、parameters、severity/clean sample plan、taxonomy v1 全 finding-code 最低覆盖数和 exact-bound qualification rules。`build_frozen_evaluation_config()` 从当前非秘密 `INITIAL_MODEL` 与 `FINAL_REVIEW_MODEL` API Pool route metadata 生成完整配置；不读取或输出凭据，不发 API 请求。
- `已验证` builder 绑定 `INITIAL_MODEL` 到 generation/independence audit/adjudication，绑定独立 `FINAL_REVIEW_MODEL` 到 reviewer；duplicate-premise 修复后四模块 97 项通过，assignment-summary 后续十模块 synthetic/loopback 回归 390 项通过。route drift、prompt drift、非法 parameter drift 和资格样本不足均在发送前拒绝；受影响 Python 文件 `py_compile` 通过。
- `历史快照（当前不兼容）` `scratch/api-l2/api-l2-evaluation-config-v4-20261223.json` 的已记录 SHA-256 与本地文件一致，但顶层实际 schema 为 v2；当前 config v3 strict validator 拒绝它。文件名 v4 指 adjudication contract，不代表顶层 config schema。较新的 `api-l2-qualification-plan-v1-20261223.json` 为 schema v3 且通过当前 validator，但仍只是 planning snapshot，未确认为 qualification-specific frozen artifact。此次只核验本地文件，没有读取 profile/凭据或联网。
- `仍未冻结资格 artifact` builder 已实现并生成 config 快照，但尚未确认 qualification-specific frozen artifact。获批 run2 的 v4 contract 已在 generation/audit/adjudication/key 和 reviewer 阶段运行；reviewer 仅 3/4 sidecars 有效，故无完整 reviewer results 或 qualification evidence。足量独立 packet v3、一次性 exact-bounds qualification、production workflow issuer、bundle-bound reviewed full-book Knowledge、真实翻译及 AI/reader/EPUB 验收仍未完成。
- `已验证（新校准请求前置）` v4 config dry-run 通过。一次 fresh-ID calibration 在读取 API Pool 凭据时以错误码 1168 停止；空 `.generated-units` 目录之外没有 packet、intent ledger 或 `sent_unknown` marker，未发送请求。沙箱外凭据读取/外发重试被权限审查拒绝；继续操作须先取得对这次具体动作的明确批准。
- `补充执行（获批 v4 synthetic calibration）` 新 packet `api-l2-calibration-v4-20261223-run2` 完成 2/2 unit generation、整包 independence audit 和 2/2 blind adjudication/key v4 strict validation。Reviewer 四请求中前三个结果通过并保存，最后 `calibration_tide_major` 结果不匹配 request validator，未保存。9 个 `sent_unknown` intents 全部消耗且不得重放；无完整 reviewer results、summary、评分或 qualification。失败 response 未持久化，具体不匹配字段未知。
- `补充验证（qualification sample plan）` config v3 锁定 one-sided exact 95% binomial 阈值；zero-error planning references 为 severe 59、major 29、minor 9、clean 59 个独立 story units。样本计划新增 118-unit symbolic overlap template；十个 taxonomy code 各需至少一个有证据且经 adjudication 确认的正例 unit。route-bound planning snapshot 已 create-only 生成并严格重验。材料尚未生成，template/sample plan/config 均不构成资格结果。
- `已实现（finding-code 覆盖）` one-shot scorer 要求 taxonomy v1 十个 code 各至少有 config 指定数量的独立 positive units；route report v3 报告各 code eligible/detected units 与描述性 recall。逐 code recall 不参与 qualification pass/fail，现有 exact-binomial severity/clean gates 不变。合同测试和边界见[coverage decision](decisions/2026-12-23-api-l2-finding-code-coverage.md)。
- `已规划（样本计划 v1）` 独立 story premise cluster 按 severe/major/minor/clean 的 59/29/9/59 zero-error planning references 计数，严重度 strata 允许重叠；全部十类 finding code 各至少覆盖一个独立正例 unit。样本生成、整包独立性审计、blind key、完整 reviewer results 与一次性资格评分仍未完成，详见[样本计划](evaluation/api-l2-qualification-sample-plan-v1.md)。
- `门禁` 只使用 API，不使用本地 AI；沿用已批准 grants `source_text`、`translation_text`、`book_knowledge`；AI adjudicate taxonomy、labels、thresholds 和质量。API 发送/reviewer 方向已批准不等于资格通过，production content/reviewer/qualification/publication gates 继续 fail-closed。此前五个 `sent_unknown` intent 不重放，不调查中转内部上游或历史账务。

## 2026-12-14 context-bound held-out packet v3

- `已实现` provenance 方案 A 为 packet 内嵌 API generation manifest、key 绑定整包 AI independence audit receipt。当前资格 packet v3 额外绑定每个 case 的版本化 review context；generation manifest v2 绑定 route/prompt/config/request 与生成内容摘要，key v4 和 evaluation/report/receipt 绑定 audit digest。packet v2 只用于旧 contract smoke，不能进入 qualification lock 或评分。
- `已实现（盲态边界）` positive/clean `case_targets` 只进入 generator 的摘要绑定请求；不进入 packet 标签、整包审计或 blind adjudicator 请求。Reviewer 请求不接收 key。Evaluation config 的 policy digest 必须等于 canonical review policy；v3 qualification 要求 context 存在且与 target 需要的类别匹配。
- `已验证（本机 mock）` 十模块 synthetic/loopback regression 357 项通过，覆盖拒绝、schema/context/policy 漂移、重放、并发、普通进程崩溃恢复及 fail-closed gate。`py_compile`、8 份活动 Markdown 的相对链接目标检查、`git diff --check` 通过；未验证链接锚点。全部请求仅访问 `provider.invalid` loopback mock；本轮无真实 API 请求或本地 AI。
- `决策已确认` 复用现有 API Pool grants；不使用本地 AI；由 AI adjudicate taxonomy、labels、thresholds 与质量。API 发送和 reviewer gate 的实施方向已批准，但资格前置未满足，生产门禁仍关闭。
- `当前状态` 此前单 unit live smoke 使用 packet v2，不验证当前 v3 review-context 合同，也不构成 qualification。route-specific evaluation config、足量独立 story units、held-out key/reviewer results、qualification receipt、production workflow issuer、bundle-bound reviewed full-book Knowledge、真实翻译与 AI/reader 验收仍未完成。生产门禁继续 fail-closed。
- `下一步` 用当前 API Pool profile 生成并确认 qualification-specific frozen config，然后以全新 intent 执行 v3 API generation、整包独立性 audit、AI-blind key、reviewer 与一次性评分。当前 builder 只是实现入口，尚未产生可作为资格证据的真实冻结 artifact；不重放旧 `sent_unknown` intents。

## 历史实现记录：2026-12-14 held-out packet v2

- `已实现（API-only）` packet v2 generator 使用现有 API Pool grants/route 与 S2 one-shot permit；manifest 绑定 route、prompt/config/request、story-unit case 覆盖和生成内容摘要。
- `已实现（部分资格链）` 独立性 audit caller 对全 packet 执行不含 reviewer 结果的审计；key/evaluation/report/receipt v2 严格绑定 audit receipt digest。API Pool caller、拒绝/重放/并发/恢复 synthetic tests 通过。
- `已验证（本地 mock）` held-out、runner、route report、receipt 定向套件 63 项通过；本轮十模块合并回归最新 352 项通过。最终 checkout 全量单测 1,967 项中 1,954 通过、11 跳过，2 项 Windows Credential Manager 测试在沙箱报错码 1312，随后宿主权限复跑通过。2026-12-14 当前 profile/grant 与 HTTPS route 分离检查通过；更早一次 live smoke 的临时 ledger 已清理，按可能已发送处理且不重放。
- `早期 live smoke 失败尝试（2026-12-14）` 用户确认复用 API Pool 授权、由 AI adjudicate，并批准 API 发送/reviewer 门禁方向。正式 action loader 下，现有 `INITIAL_MODEL`/`FINAL_REVIEW_MODEL` routes 分离，grants 校验通过。该次新请求在 generation 阶段返回 `HeldOutRunnerError`；持久 ledger 有 1 条 `api_l2_held_out_generation` / `sent_unknown`，没有生成 unit/packet/key，后续 stage 均未调用。该 intent 不重放；后续成功 smoke 及当前资格缺口见下方最新记录。
- `最新 live protocol smoke（2026-12-14）` chat-compatible API 不消费 `response_schema` 参数，项目已将 generation、audit、adjudication 的精确结果 schema 嵌入摘要绑定请求；相关 61 项定向回归通过。随后一组全新 synthetic API Pool 请求完成 generation、whole-packet independence audit、blind key adjudication 与 reviewer。落盘 packet v2 为 1 unit/1 case，audit 判定 independent，key v3 有 1 unit/case，reviewer result 1 项；packet validator 和 key validator 离线复验通过。临时汇总器在四阶段完成后因字段名错误（取 `key["units"]`，实际字段为 `unit_adjudications`）退出码 1，已存在 artifacts 不受影响。此 smoke 只证明单 unit 协议链可用，不是资格评测；route-specific config、足量 held-out 数据和资格 receipt 仍未完成。证据目录与完整边界见[开发记录](development.md#历史实现记录2026-12-14-packet-v2-generation-与-independence-audit)。
- `未完成` 独立且足量的 held-out units、frozen route config、有效 key/reviewer results、qualification receipt、production workflow issuer、bundle-bound reviewed full-book Knowledge、真实翻译与 AI/reader 质量验收。
- `风险边界` JSON digest 可被有本地写权限者与内容一起改写；AI independence audit 不等于数学证明。单 unit route smoke 通过不等于质量资格；held-out 材料不足，route config 未冻结。Production content/reviewer/qualification/publication gates 继续 fail-closed。

## 2026-12-14 seeded target generation contract

- `已实现（loopback 验证）` generator 接受逐 case 的 taxonomy finding/severity targets；`findings: []` 表示 clean candidate。未知 finding code、severity、目标字段或 case 覆盖在发送前拒绝。
- `已验证（摘要绑定与盲态边界）` targets 和对应 taxonomy guidance 进入仅 generator 可见的 request，完整 request 由 packet generation manifest 的 request digest 绑定。目标不保存在 packet manifest；independence audit 与 blind adjudicator 从 packet 无法读取生成目标。目标是生成指令，不是金标准；实际 key 由 AI adjudicator 基于 source/candidate 独立给出。
- `已验证（定向回归）` 两个新增合同用例通过；十模块 synthetic/loopback regression 352 项通过。第一次未注入进程级 Git safe.directory 的回归有 5 项子进程 Git ownership error；使用仅针对测试进程及子进程的临时配置后全部通过，未改全局 Git 配置。
- `已实现` generation request 使用 v2 schema，避免在旧 request version 下改变输入合同。另有测试将生成后的 packet 传入 loopback whole-packet audit 和 blind adjudication，并确认这些请求没有 `case_targets`。
- `未验证` 本轮没有真实 API 请求，不能确认模型会按 target 生成可审定缺陷或 clean 样本。Route-specific sample plan/config、足量 independent stories、qualification results/receipt、真实作品翻译及 AI/reader 验收仍未完成；生产门禁继续 fail-closed。详见[开发记录](development.md#2026-12-14-api-l2-seeded-target-generation-contract)。

## 2026-12-13 API adjudicator 协议冒烟

- `已验证（本机配置）` 当前 API Pool reviewer/adjudicator roles 解析为不同 route；协议分别为 `openai-responses` 与 `openai-compatible-chat`，两者均含已批准的三类 grants。
- `未通过（单次 synthetic 请求）` 新 ID 的单 unit 合成 adjudication 请求未通过严格 caller 校验，返回 `HeldOutRunnerError`，未生成 unit result/key。命令只保留异常类型，具体失败分支未确认；adjudicator route 仍未验证成功。
- `已验证（本地恢复记录）` 临时 ledger 留有 `sent_unknown` intent；不可重放，也不能据此推断服务端终态或 usage。不调查中转内部上游/旧账务。
- `未完成` route-specific config、held-out key/results、qualification 与生产 workflow issuer 未完成；content/reviewer/qualification/publication gates 均继续 fail-closed。本轮没有作品文本外发或本地 AI 推理。
- `已验证（非秘密 API Pool 角色盘点，2026-12-13）` 多个业务 role 归并为 2 个不同 route slots：`INITIAL_MODEL` 与处理角色共用一个 slot；`FINAL_REVIEW_MODEL` 与知识审核角色共用另一个。按已选现有 routes，`INITIAL_MODEL` 可供 held-out 生成/adjudication 共用，reviewer 使用独立 `FINAL_REVIEW_MODEL`，无需新增第三 route。诊断未读取凭据、不联网。
- `已验证（本地连接状态，2026-12-13）` 本机代理 `127.0.0.1:7897` 未监听；本轮没有 API 调用或材料生成。用户确认 held-out source/candidate 可通过已批准 API Pool API 生成，不使用本地 AI。packet/key 来源回执与全体 unit 独立性审计合同待选择；现有 contract-smoke fixture 不是 qualification data。

## 2026-12-12 API 中转配置与连接

- `已确认（用户决策）` 通过现有 API Pool 调用中转 API；不要求核查中转服务内部上游或历史请求账务。只验证本机配置及到配置 endpoint 的连接，不读取或输出凭据、不发送作品内容。既有类别授权不变。
- `已验证（本地配置）` 非秘密 `diagnose_api_pool()` 返回 25 项，profile v14 结构有效但旧于代码 v15；生成/审核职责均已分配，协议为 `openai-compatible-chat` / `openai-responses`，未配置 fallback。
- `已验证（本机连接，2026-12-12）` 本机代理 `127.0.0.1:7897` TCP 可达；通过 API Pool 非秘密 route 元数据识别 2 个 HTTPS origin，并经代理完成 2/2 TLS 握手。此项只验证本机到配置 host 的 TCP/TLS，不调查中转内部上游。历史 JOJO 502/JYQF timeout 不作为当前上游调查或账务对账前置。
- `部分验证（合成 API capability，2026-12-12）` 使用现有 API Pool grants 与无自动重试的 payload-bound one-shot permit，分别对 reviewer/adjudicator route 尝试 1 个固定合成请求。JOJO `openai-responses` reviewer 返回并通过结构校验；JYQF `openai-compatible-chat` adjudicator 返回 `ApiProtocolResponseError`，未取得协议有效结果，且不重试。请求结果及未决 intent 的本机路径和边界见[开发记录](development.md#2026-12-12-synthetic-api-route-capability-check)。
- `边界` capability 请求只使用固定合成样本；不表示 route 质量合格、held-out 盲测完成或 production gate 开放。API Pool 密钥由运行时读取但未输出；未发送作品内容或运行本地 AI。未调查中转内部上游或历史账务。
- `部分实现` 用户选择 route qualification receipt A；当前 v3 strict loader、prerequisite-checking permit issuer、route-bound report v3 builder/validator、held-out scorer，以及 route-specific API Pool reviewer/adjudicator caller 已实现。Adjudication request/result 与 key v2 contract 绑定 prompt/config/route/request digests。生产 workflow permit issuer 尚无 caller，run/approval/profile 值须来自现有 validators。
- `已验证（2026-12-12 held-out 夹具盘点）` Gemini calibration development 与 held-out 各有 2 cases，声明的 story IDs 分别为 `synthetic-blue-envelope`、`synthetic-red-ledger`；held-out 只有 1 个 story/unit。通用 key 混有 development 与 held-out case IDs 且无 split 字段。`local_l2` 有 12 个 development cases，但未声明 story/unit IDs，独立性未知；旧 Gemini/local packets 均由 validator 按预期拒绝。新增 schema-valid contract-smoke fixture 有 2 个 chapter cases、1 个 story unit，不带 context/key/labels，不能作资格样本。
- `未完成` qualification-ready 且足量的独立 API L2 held-out packet/key/results、route-specific evaluation config freeze、真实 API reviewer/adjudication execution 与 qualification、bundle-bound reviewed full-book Knowledge、真实翻译及 AI 日中/reader 质量验收仍未完成。当前 fixtures 不提供足够且可确认独立的 held-out units。代码级 request separation 已实现并有 loopback 测试；OS-level ACL 未验证。Production content/reviewer/qualification/publication gates 保持 fail-closed。仅 JOJO reviewer route 获得一次协议有效合成响应；JYQF adjudicator route 尚无协议有效响应。

## 2026-12-12 Route Qualification Receipt

- `已确认（用户决策）` 选择 A：版本化 JSON + 严格重验。它与已选 S2 permit A 独立；允许本地未签名 receipt 信任，不能抵抗本地文件/同用户进程篡改，也不提供 rollback protection。
- `已实现` receipt schema 为 `translatorai.api-route-qualification-receipt.v1`，loader 严格检查字段、receipt/report schema、摘要格式、qualification state、UTC expiry 和当前 route/profile/grants/policy。
- `已实现（部分 issuer）` `issue_production_api_outbound_permit()` 在写入 intent 前核对 run/bundle、approval、policy、active profile/grants 和 route receipt。它依赖调用方传入现有 workflow validators 的结果；尚未接入生产 workflow。
- `已验证（合成测试，2026-12-12）` 六模块 S2 runner 275 项通过（18.944 秒），覆盖拒绝、重放、并发、崩溃恢复、retry/fallback 及新增 9 项 receipt/issuer 测试。receipt fixture 是合成数据，不能证明任何实际 route 已资格通过。
- `部分实现` `api_l2_evaluation.py` 仍只生成 development report v4，固定禁止 qualification claim；`api_l2_held_out.py` 可从严格绑定的 held-out reviewer results/key 生成 versioned aggregate，`api_l2_held_out_runner.py` 提供 API Pool route-bound reviewer/adjudicator caller。该 caller 有 loopback mock 验证及一次 reviewer route 的 synthetic API capability 成功；尚无真实 held-out data、盲态隔离材料或 route qualification，因此没有可用于真实生产的 qualified receipt。真实内容、reviewer 与 publication 仍 fail-closed。

## 2026-12-11 S2 permit 与生产门禁状态

- `已验证` 当前 checkout 为分支 `codex/translation-workflow-audit-20261117`、HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`。工作区有未提交的混合用户/本轮修改；本轮保留所有既有更改，未暂存、提交、重置或清理。
- `已确认（用户决策）` 仅使用 API，不使用本地 AI；复用现有 API Pool grants `source_text`、`translation_text`、`book_knowledge`；采用 taxonomy B，由 AI adjudicate taxonomy、quality labels、thresholds 与译文质量验收。生产发送和 API reviewer gate 方向已批准，但这不等于当前可发送。
- `部分实现` S2 A 的进程内单次 permit、request binding、发送前 `sent_unknown` ledger 和共享 network gate 已实现。翻译 pipeline 的 annotation、translation、proofreading、reflection、polishing 已接入稳定 run/episode/stage/attempt ID；primary 与 fallback 共用 ID，permit consumer 在消费前核对 ID。local-bundle scope 的新 run reservation 也已加入跨进程锁。
- `已验证` 五模块定向合成 runner 最新 266 项通过，覆盖请求拒绝、binding 变化、intent 重放、线程与 8 进程并发 permit 签发、单次消费、OpenAI SDK/adapter retry、fallback 拒绝、进程退出恢复、local-bundle reservation，以及 sync/async synthetic-content 标记不能授权非 loopback 外发。命令和限制见[2026-12-11 synthetic marker isolation](development.md#2026-12-11-synthetic-content-marker-isolation)。
- `未完成` 仓库没有生产 `issue_api_outbound_permit()` 调用点，也没有 API L2 Provider reviewer 调用入口。verified run/approval/grants 与合格 route 的 issuer 组合、route-specific API L2 development/AI-blind held-out qualification、bundle-bound reviewed full-book Knowledge、真实翻译及 AI 日中/reader 质量验收仍未完成。生产内容、reviewer、qualification 与 publication gates 均 fail-closed。
- `未知` JOJO saved path/protocol/最终接收方及 JYQF 未知 timeout 的服务端终态/usage 尚未核实。用户确认 API 上游服务本身正常；这不证明特定 route/path、接收方或请求状态。历史 JOJO 502 的具体原因仍未知，不归因于上游；不重复 JOJO probe，不重发未知 JYQF 请求。
- `已验证（2026-12-11 非秘密复核）` API Pool diagnostics 返回 25 条；profile 仍为 v14（当前代码支持 v15），JYQF/JOJO 角色分配、无 fallback 和已批准三类 grants 未变。对应诊断测试 41 项通过。输出只暴露 endpoint origin，不能验证 saved path、最终接收方、实际协议能力或 route 可用性；[复核证据](development.md#2026-12-11-api-pool-metadata-recheck)。
- `已验证（本轮）` 未发 Provider 请求、未运行本地 AI、未发布或部署。最新五模块 S2 定向 runner 266 项通过；8 项 loopback E2E 是较早的独立验证（282.212 秒，请求仅访问本机 mock）。全量 runner 的较早结果为 1,899 项，1,886 通过、11 跳过、2 个 Windows Credential Manager 合成往返用例因错误码 1312 报错；沙箱外重跑被拒绝，因为会写入/删除宿主凭据项，因此这 2 项保持未验证。新增回归后未重跑全量单测/E2E。真实 Provider、route qualification 与译文质量仍未验证。
- `更正（2026-12-12）` 上一条历史性状态已被本轮结果覆盖：8 个相关模块合并定向回归 307 项通过；全量单测 1,924 项中 1,911 项成功、11 项跳过、2 项因 Windows Credential Manager 错误码 1312 报错；loopback E2E 8 项通过（285.912 秒，仅访问本机 mock）。

## 2026-12-10 API L2 taxonomy 续办

- `已验证` 本次以本地基线 `d418ec745130e46c523dcc2f94b546b071ba5c3e` 续办；工作区含本轮前已有的文档改动，均保留。最新文件级状态见[交接记录](../.ai/HANDOFF.md)。
- `部分实现` 用户批准复用现有 API Pool grants、taxonomy 由 AI 审定、并批准 API-only 发送与审核 gate 方向。Taxonomy v1、AI-adjudicated development labels/verdicts、result schema v4、answer-key schema v3、report v4 和开发版评分器已经落地；packet/key 与 case/request/result 内容摘要绑定，不代表独立 gold、route identity 或 API qualification。
- `已实现` 当前资格阈值、taxonomy 边界和 12-case development 合成标签见[API L2 taxonomy v1](evaluation/api-l2-finding-taxonomy-v1.md)；最初六例只是历史 seed，另六例后来加入。它们是 AI-adjudicated development labels，不是独立双语 gold 或资格证据。正式 API L2 入口改用 API reviewer gate 名称；无资格记录时拒绝行为不变。
- `已验证` secret-free API Pool diagnostics 于 2026-12-10 读取到 2 条 Provider grant 记录，均包含 `source_text`、`translation_text`、`book_knowledge`；诊断不读取凭据、不联网。后续只允许使用这些当前类别，不隐式增加 grant。
- `已验证（配置声明）` 当前有效但旧版 schema v14 profile 将生成/知识 route 指向 JYQF `gemini-3.6-flash`/`openai-compatible-chat`，将终审与知识审核指向 JOJO `gpt-6.1-terra`/`openai-responses`；fallback 未配置。能力登记的来源均为 unknown，JYQF tokenizer 为 approximate、JOJO tokenizer 为 unknown；JOJO 的来源核验日期 2026-12-12 晚于当前 2026-12-10，不能作为有效证据。
- `部分实现` 用户选择 S2 permit A：新增进程内一次性 permit、request binding、发送前 create-only `sent_unknown` intent、fsync 和共享 network gate 消费；拒绝/重放/并发/恢复回归已增加。workflow 没有签发调用点，生产内容预检仍拒绝真实内容；API L2 qualification 与发布门禁独立 fail-closed。
- `未实现` verified run/approval/current grants 到 permit issuer 的生产整合、真实 API development、隔离 held-out 评测和 route-bound qualification。当前 Provider 发送、reviewer、发布和真实内容处理仍 fail-closed。
- `未知` JYQF 上次固定请求是否服务端执行/计费；JOJO 最近一次固定 synthetic probe（2026-12-10）返回 HTTP 502、未报告 usage，2026-12-09 历史 probe 曾返回 HTTP 404。用户说明 API 上游服务正常，但本工作区未独立验证；现有 502 不归因上游。JOJO 实际 protocol/path、route 接收方及两条 route 的可用性仍未核实；这些技术项不改变用户已授予的 API Pool 类别范围，也不触发重试。完整诊断见[开发记录](development.md#2026-12-10-current-api-pool-snapshot)。

## 2026-12-10 local pilot Knowledge scope

- `已验证` `projects/synthetic-lantern` is the current short-story pilot. Its saved local v2 plan revalidated as `ready_for_review` for 4 episodes and 4 sources with the repository's provider-free `--plan-only` command; no network request, Provider call, filesystem write, or source text in the report.
- `已验证` The matching `machine_structural` review record has 4/4 mapping decisions passed, while all 4 AI-edition and all 4 human-edition decisions remain `pending`; no approval receipt or run directory exists. These source-edition review fields are separate from API L2 qualification and final translation-quality acceptance.
- `已验证` The pilot's `Knowledge/` directory is absent. A separate ignored project, `projects/祝福のネトラレラ/Knowledge/`, contains reviewed-summary and glossary filenames, but those files were not read or checked against the pilot's bundle and do not satisfy its knowledge gate.
- `未知` Current-pilot reviewed full-book Knowledge remains unverified. Exact command and plan hash are recorded in [development and verification](development.md#2026-12-10-local-pilot-knowledge-scope).

## 2026-12-10 API 路线文档复核

- `已验证` 本次只读复核的源码 HEAD 为 `d418ec745130e46c523dcc2f94b546b071ba5c3e`；起始工作树干净，领先本地远端跟踪引用 6 个提交，未核验远端。现有实现与历史验证的边界见[路线差距复核](audits/2026-12-10-project-self-check.md#api-only-路线差距复核)。
- `部分实现（本节复核时）` S1 合成 route 探测未取得完整成功响应；该时点 S2 permit 和正式 API reviewer qualification 未完成。之后 permit A 核心已实现、workflow issuer 与 API qualification 仍未完成；S3a taxonomy 与 AI-adjudicated labels/scorer 仅限 development，不能声明 qualification；S4 local v2 受限续跑已有合成和 Windows TTY 证据；S5/S6 真实试点与 AI 质量交付验收仍为计划。
- `未验证` 本次文档复核未重跑测试、调用 Provider、读取作品/凭据或部署。已记录的 1,867 项全量单测（1,856 通过、11 跳过）及 8 项 loopback E2E 属于[2026-12-09 local v2 续验](development.md#2026-12-09-local-v2-已发布话目续跑)，不自动验证后续 `d418ec7` 的改动。

## 2026-12-10 项目自检

- `已验证` 复核基线为分支 `codex/translation-workflow-audit-20261117`、HEAD `dfedf765a260e9e43727d91c444668989cd169fd`；开始时工作区有 26 个已修改跟踪文件和 12 个未跟踪路径，均纳入本次审阅并保留。相对本地远端跟踪引用领先 5 个提交；本轮未 fetch。
- `已验证` 本轮只做源码、配置、文档与静态检查；按用户要求未新增或运行测试。未调用 Provider、未运行本地模型、未读取作品正文、profile 或凭据，也未部署。
- `已修复` API L2 本地 JSON loader 拒绝 `NaN`、`Infinity` 及超出有限浮点范围的 JSON 数值，避免无效输入在评分序列化时逸出统一错误处理；已保存 API 探针确认提示现在展示脱敏目标 origin。
- `已验证` 当前 Windows `.venv` 的依赖元数据检查 `pip check` 通过；这不验证其他平台或未来依赖解析。`未验证` 远端 CI、真实 Provider 状态、授权效力、API L2 资格和生产部署均未由本轮检查。细节见[项目自检报告](audits/2026-12-10-project-self-check.md)。

## 2026-12-09 路线复核基线

- `部分实现` 本次文档复核的源码基线为 `dfedf765a260e9e43727d91c444668989cd169fd`；开始时工作树干净，分支相对于本地远端跟踪引用领先 5 个提交。未联网核验远端。
- `部分实现` local v2 的来源、计划、审批、loopback 翻译和已有发布时的受限续跑已通过本地结构检查与合成验证，含确认后的 Windows 行模式执行。L0/L1/L3 有相应历史验证，L2/L4 部分实现，L5/L6 尚未完成。细分证据与下一阶段见[路线图](roadmap.md)和[本地来源方案](local-source-bundle-plan.md)。
- `部分实现` [安全屏障](../outbound_content_safety.py)在缺少合格分类器或 L2 reviewer 时拒绝。负责人于 2026-12-09 改用 API 调用。API route、首次外发前审核、合格评测及绑定回执待确认或实现。当前执行顺序见[路线图](roadmap.md#下一步小批次推进)。
- `已验证（2026-12-09 API 续办）` 当前固定合成探针仅尝试已有 JYQF 与 JOJO route：JYQF 有截断和客户端超时，JOJO Responses 返回 HTTP 404；没有成功响应或 usage。不得在服务端状态未核对时重试 JYQF。配置/协议待核实；实际接收方未确认。
- `已验证（2026-12-09 API 续办）` API 探针/门禁/profile 定向测试 95 项、全量单测 1,856 项（1,845 通过、11 跳过）及 local v2 loopback E2E 1 项通过。它们不证明真实翻译、API L2 资格或授权，命令见[开发与验证](development.md#2026-12-09-api-路线复验)。
- `未知` 真实 Provider 的最终接收方、计费与实际能力、API L2 资格及目标阅读器验收待验证。历史路线差距见[复核记录](audits/2026-12-09-roadmap-gap-assessment.md)。

## 2026-12-09 local v2 工作流续办

- `已实现` verified local bundle 计划入口绑定 bundle set 与 AI bundle 身份；review/approval 和执行预检复核当前 bundle/edition lineage。`local-bundle-translation-run` 及会话中的 local 计划分流已接入现有执行器，并在单独确认后才加载 profile/启动 Provider。
- `已验证` local v2 bundle 的来源正文改变、AI bundle 缺话和 AI 派生 edition 文件过期均由专属负向测试覆盖；本地 loopback E2E 覆盖计划、review、approval 至 mock pipeline。
- `已验证` 两话 E2E 通过 `TranslationPipeline` 连接 loopback，覆盖缺全书知识拒绝、只写所选话目的草稿和 TM、同范围恢复，以及第一话验证发布后复用原审批续跑第二话。CLI 和 runner 拒绝选中已发布话目和篡改过的发布文件。Windows 行模式 TTY 已分别验证取消和确认执行。真实 API 执行和独立日中格式验收仍待完成。[开发与验证](development.md#2026-12-09-local-v2-windows-确认后续跑)
- `未验证` AI 已对四话原文及双版本作探索性检查，并做过非秘密 profile 元数据诊断；这不验证授权效力、凭据、连通性、实际模型、配额、价格、中文质量或读者呈现。AI 阅读过 reviewer-only 指南，因此不属于盲审。用户决定金额预算上限暂不设置；其他门禁继续适用。
- `未验证` 真实 Provider 翻译。当前专项 E2E 请求全部访问本机 mock，知识及审核数据均为合成夹具。此前调用对账按用户要求不在范围内。
- `TTY smoke 边界` 使用忽略区计划和临时 synthetic review/receipt/config；review pass 值仅供流程冒烟，不能作为内容审核或审批证据。取消后 CLI 报告 Provider 未被调用。
- `试点知识门禁` 当前忽略区作品尚无已审核知识。runner 在全书摘要缺失或失效时返回 `full_book_knowledge_required`。已审核 glossary 与所选话的 chapter knowledge 由流水线验证。试点输入与负责人见[本地来源方案](local-source-bundle-plan.md#试点验收输入)。
- `配置诊断` 当前 profile schema v14 结构有效但代码已支持 v15；JYQF generation tokenizer 标为 approximate，JOJO review tokenizer 兼容性 unknown，精确 tokenizer selector 没有匹配项。显式允许 approximate 后，知识职责绑定登记并完成本地预算预检；此结果不验证服务端能力。两个 active pool 均声明三类书籍数据 grants；其效力、服务端映射、费用和 quota 未验证。用户已明确金额预算上限暂不设置。
- `外部 route 风险` Google 官方将 Gemini API Free Tier 标为内容可用于产品改进，Paid Tier 标为不用于产品改进；Google Cloud Gemini Platform 的 Gemini 3.6 Flash 对新/不活跃项目已于 2026-11-19 阻断、既有活跃项目将于 2027-01-28 停用，但 Gemini API 可能另行继续。JYQF slot 的 `Gemini-Free` 名称不能证明接收方、上游或计费层；配置所有者必须确认该 route 实际适用条款与生命周期，未确认前不得将其当作可接受的外发路径。官方材料及 OpenAI 对照见[模型与 API 配置](model-provider-configuration-plan.md#2026-12-09-官方资料交叉核对)。
- `本地 endpoint 分类` 2026-12-09 secret-free diagnostics 将 `KNOWLEDGE_MODEL`、`KNOWLEDGE_REVIEW_MODEL`、`FINAL_REVIEW_MODEL` 归类为自定义/中转 host，而非 Google/OpenAI 官方 host；没有打印 host、URL 或凭据，也未联网。只能据此确认本机配置目标类别，实际最终接收方仍未知。
- `知识预算预检` 2026-12-09 本地只读计划覆盖 4 话/169 段，按近似 tokenizer 估计 29,895 input tokens、1 批次、最低 1 次 Provider call；没有调用、写文件或价格数据。安全余量、message overhead 等参数是规划输入，不是远端保证。详见[本地来源方案](local-source-bundle-plan.md#试点操作边界与待确认)。
- `已验证` 当时的项目自检续验单测为 1,835 项，其中 1,824 通过、11 跳过；当时的 loopback E2E 8 项通过。四话试点的双版本校验和只读计划预检当时通过，试点知识仍缺失。较新的安全屏障续验见本页顶部；命令及范围见[开发与验证](development.md#2026-12-09-项目自检续验)。

## 2026-12-08 文档复核

- `部分实现` 该历史复核的工作区 HEAD 为 `744d5dd`；当时开始时工作区无未提交的非忽略项。检查范围和阶段差距见[路线图复核](audits/2026-12-08-workflow-gap-assessment.md)。
- `已实现` 全书综合请求使用逐项候选与 evidence 关联；AI edition 计划审批校验当前完整内容审核摘要；终审配置检查与生成职责的 endpoint/model 区分，终审调用关闭 fallback。这些是代码契约，不证明候选语义正确、审核者身份或真实服务独立性。
- `部分实现` 现有路线图中 K5-1 至 K5-4 的代码路径已建立，K5-4 有截至 2026-12-02 的作品级历史验证；K5-5 的当前作品数据与审批状态未在本轮读取，不能据此判定试点完成。
- `未验证` 本轮未运行单元测试、mock E2E、真实 Provider、作品级检查或部署；此前测试和 CI 结果均为对应日期及提交的历史证据。

## 产品与交付

- `已实现` 项目以本地 Python CLI 为入口：`run_translator.py` 将交互路由交给 `translator_cli.py`；旧式脚本入口仍用于批处理、采集、审核和发布。
- `已实现` 仓库包含来源版本化、AI/人读版检查、翻译计划与哈希绑定审批、翻译流水线、TM/知识治理，以及离线评测工具。
- `未验证` 当前没有发现 Web 应用、应用安装包、容器编排或云平台部署清单。仓库 CI 在 Ubuntu 与 Windows 上运行 Python 3.14 测试；这不构成生产部署。
- `未知` 真实 Provider endpoint、上游模型映射、账号额度、费用、真实作品质量和线上可用性均未由本轮验证；API 上游健康状态为用户提供信息。

## 代码与配置基线

- `依赖` Python 直接依赖列于 `requirements.txt`。当前没有 `pyproject.toml`、安装包配置或依赖锁文件；无版本约束的依赖可能在不同安装时间解析为不同版本。
- `运行时` 本次工作区使用 Python 3.14.7。Windows 本地 `.venv` 中 `pip check` 通过；实际包版本和完整验证写入[开发与验证](development.md)。
- `CI` `.github/workflows/tests.yml` 在 `ubuntu-latest` 与 `windows-latest`、Python 3.14 上安装 requirements、执行 `pip check`、单元测试和本机 loopback mock E2E。
- `数据` `projects/`、个人 profile、凭据、书籍原文和译文不属于可提交的通用代码基线。仓库测试使用合成数据或 loopback mock。

## 作品级工作流状态

- `已验证（截至 2026-12-02）` 历史记录显示 K5-4 reviewed 知识发布通过 create-only 发布门禁，并通过来源 bundle 绑定的只读运行时加载。
- `未知（最后记录于 2026-12-02）` 当时的 K5-5 全书内容审阅因一项阻断决定停止；AI 与人读版审阅各有一项 `fail`，现有审批回执绑定较早的 review 摘要。该状态没有在本轮读取作品目录或重新核验，不能据此断言数据仍相同。
- `未验证` 本轮没有读取章节正文、重跑作品级 review、生成审批回执、启动翻译 run 或发送 Provider 请求。
- `需要人类决策` 若继续该作品工作流，先在本地审核当前 review 和审批摘要；处理阻断项并完成内容审阅后，再由负责人员确认是否启动新的外部请求。

## 2026-12-08 本地来源适配

- `已验证` 新增 local catalog schema v2 读取和验证，保留本地 v1 导入及 Kakuyomu v3 目录验证。忽略区样本在新 `SourceArchive-v3` 导入 4/4 话目；目录副本 SHA-256 为 `0aad64ca485a2338c7f8e9b5c2377d375a0ad37aa482849a07d729bbefa8f2ab`。
- `已验证` 四话 `normalized_source` 物化后生成 2 章/4 话 AI 与人读版本；只读 edition validator 返回 `verified`。来源 manifest 13/13 文件摘要通过。全书 bundle loader 返回 `verified`、`source_type=local`、4 话，完整性范围为冻结的本地目录。
- `部分实现` 当时 local v2 bundle loader 和知识规划的合成 tokenizer 结构测试通过；本地 mock E2E 尚未覆盖 local v2 bundle-backed plan/approval。
- `未验证` 当时人工日中审校、ruby/旁点与排版人工抽查、真实 Provider 和发布验收未完成。原始试点文件和 v3 派生产物留在 `.gitignore` 覆盖的 `projects/`。
- `需要人类决策` 当时 L4 入口形态尚待选择；用户于 2026-12-09 选择 B，最新实现状态见本页顶部和[本地来源方案](local-source-bundle-plan.md)。
- `已验证` 本轮最终 64 项定向测试通过；完整测试和 loopback E2E 的最新结果见[开发与验证](development.md)。

## 当前可靠性边界

- 结构校验、SHA-256 绑定、来源 lineage 和合成测试能验证本地数据契约，不能证明语义正确、审阅者身份或外部服务行为。
- Provider 可用性与数据类别授权分别检查；具体 route、endpoint、来源和数据类别必须按[模型与 API 配置](model-provider-configuration-plan.md)核对。
- `部分实现` `api_outbound_permit.py` 提供进程内单次 permit 与持久化 pre-send intent；`outbound_content_safety.py` 共享 network gate 可校验并消费当前 permit。生产 workflow 尚无签发调用点；内容预检、API L2 reviewer 和七类本地发布入口继续 fail-closed。旧本地 intent 状态回滚不在用户选定的威胁范围内。
- `未验证` API 模型与策略资格、真实内容首次外发审核及与请求绑定的许可待实现或验证。AI reviewer 入口在非合成测试运行中拒绝启动。当前验收顺序见[路线图](roadmap.md#下一步小批次推进)。
- 依赖版本未锁定。Windows 本地通过不代表 Ubuntu Secret Service、终端差异或所有依赖解析组合均通过。

## 权威信息源

| 信息 | 来源 |
| --- | --- |
| 模块与数据流 | [架构与边界](architecture.md)、当前 Python 源码 |
| 翻译阶段和审核门禁 | [翻译流程](translation-workflow.md)、相关测试 |
| 知识 evidence 与发布 | [知识库治理](knowledge-governance.md)、`knowledge_evidence_scope.py`、`story_summary_review.py` |
| 环境与验证 | [开发与验证](development.md)、`.github/workflows/tests.yml` |
| 阶段和验收 | [路线图](roadmap.md) |
| 历史断点 | [历史文档索引](history/README.md)；历史内容不是当前状态证明 |
| 本次项目自检 | [2026-12-07 项目自检](audits/2026-12-07-project-self-check.md) |
| 本次差距分析 | [2026-12-08 路线图复核](audits/2026-12-08-workflow-gap-assessment.md) |
| 最新差距与阶段方案 | [2026-12-09 路线差距复核](audits/2026-12-09-roadmap-gap-assessment.md) |
| 本次项目自检 | [2026-12-09 项目自检](audits/2026-12-09-project-self-check.md) |
| 最新项目自检 | [2026-12-10 项目自检](audits/2026-12-10-project-self-check.md) |
