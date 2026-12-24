# 项目维护计划

## 当前规划快照（2026-12-25）

- `Git 基线` 当前代码基线为 `ed4417f4642f1cce60692606ff7f822d87bbbc44`，文档提交前工作树干净并与 origin tracking ref 对齐。PR #72 仍为 ready/open，`mergeable=CLEAN`，最新 CI run `51636278482` 的 Ubuntu/Windows Python 3.14 任务成功，GitHub `reviewDecision` 为空。
- `当前收尾` 活动文档已同步当前 HEAD、CI 与 PR 状态。正式 GitHub review、Copilot review 请求和合并仍受当前 PAT 的 `403 Resource not accessible by personal access token` 阻塞；AI adjudication 不能替代正式审批或读者/发布验收。
- `当前验证` 当前 checkout 的整仓单测为 2,020 项运行、11 项跳过、0 失败，loopback E2E 为 8 项通过；结果只证明 synthetic/loopback 行为。
- `下一步` 在获得具备权限的 GitHub 账号完成正式审批前，不把 PR 记录为已批准或已合并。API L2 qualification、production issuer、bundle-bound reviewed full-book Knowledge 和真实内容质量验收仍按路线图保持未完成，生产门禁 fail-closed。

## 2026-12-24 规划快照（历史）

- `Git 基线` 当前 HEAD `a6c36b791d067dbf7dc5ad327e452510af585fba`；代码提交 `ae9cd9cb7392cb2cdd409b950842368d6ceca35a`，之后两笔只改文档。当前工作树干净、相对本地 tracking ref ahead 10（未 fetch）；route-manifest inventory 修正及 calibration CLI preflight 均已提交并在当前 HEAD 重验。
- `阶段判断` local v2 S4 的本地合成续跑已验证；API-only S3 qualification 尚未完成。下一里程碑是 route qualification evidence，不是扩大真实内容试点。
- `当前阻塞` 本地 qualification config v3 已绑定当前保存的 profile/routes、严格校验并冻结；本机 proxy TCP/TLS 两条已配置 origin 通过。profile schema v14 旧于当前 v15，JYQF tokenizer approximate、JOJO tokenizer unknown；实际 API 能力/质量和 usage/价格未验证。新批次 held-out materials、完整 reviewer results、AI-blind one-shot qualification、production issuer caller 和 bundle-bound reviewed full-book Knowledge 均缺失；任何新的 API batch 仍需单独授权。
- `校准边界` v4 run2 的 9 个旧 intents 已消耗且不得重放。另一次用户明确批准的 synthetic run 已完成 generation/audit/adjudication/key，但 reviewer 1/4 sidecars 有效、下一响应被拒且具体字段未知；该 run 的 7 个 intents 也已消耗且不得重放。当前 run 与前次 run 分开记录于[交接](HANDOFF.md)和[开发验证](../docs/development.md#2026-12-24-一次性-api-synthetic-calibration)。
- `回归证据` 新 HEAD 上首次全量发现 route manifest 漏列 `api_l2_held_out_runner.py` 调用；补齐并增加 calibration CLI fresh/resume preflight 后，全量单测 2,016 项（11 skip、0 fail）及 loopback E2E 8 项通过。详见[开发记录](../docs/development.md#2026-12-23-calibration-cli-preflight-与全量单测续验)。
- `权威计划` P0 当前工作树回归已通过；P1 已冻结 config v3 route/profile snapshot，strict dry-run 与本机 proxy/TLS 通过，未知 tokenizer/服务能力已记录。最新 calibration 的拒绝、不落盘、不重放、并发 at-most-once 和 partial-sidecar 恢复回归本轮通过；没有证据支持推断失败字段或放宽 validator。离线 mixed-diff、活动文档、MCP 元数据和本地链接终验已完成。继续 P2 S3 qualification 前须另行明确授权新 held-out batch；样本计划为 118–156 个独立 story units，约 355–469 个逻辑请求（不代表 token/费用），并须使用全新 packet/output/intents。既有 7 与 9 个 intents 均消耗且不重放。无新授权时不发送 API，生产门禁 fail-closed。阶段依赖、交付物和停止条件以[路线图](../docs/roadmap.md#2026-12-24-当前路线图判断)、[样本计划](../docs/evaluation/api-l2-qualification-sample-plan-v1.md)及[差距审计](../docs/audits/2026-12-24-api-l2-qualification-roadmap-review.md)为准。本文件后续旧计数和旧 checkout 状态均为历史快照。

## 长期目标

- `已实现` 以来源 lineage、review、approval 和 create-only 边界维持可追溯翻译流程。
- `部分实现` 支持 local v2 原创材料进入与正式 bundle 绑定的计划、审核、审批和翻译执行。runner loopback 已验证，真实 Provider 和独立质量验收仍待完成。
- `未知` 真实 Provider 的服务能力、作品质量和部署目标须以当次验证为准。

## 阶段与验收

| 阶段 | 状态 | 任务和依赖 | 可检查验收 |
| --- | --- | --- | --- |
| 基线与工具 | `已验证` | 恢复工作区、交接、规则、源码和可用 AI 工具；不读密钥 | Git 状态已记录；只把会话/工具记录当线索，当前代码与测试作事实 |
| L1 来源目录 | `已验证` | local v2 schema、导入、来源 lineage | local catalog、归档摘要和 Kakuyomu 兼容测试通过 |
| L2 双版本 | `部分实现` | 从冻结来源生成 AI/人读版；依赖 L1 | validator 与 manifest 验证；待 API 日中评审资格、格式与渲染检查；低置信或冲突先由 AI adjudicator 复核，仍无法判定时停止并保留人工介入点 |
| L3 bundle | `已验证` | raw/AI/human bundles 与 loader freshness；依赖 L2 | local catalog/正文变化、缺话、派生产物过期均被拒绝 |
| L4 计划审批 | `部分实现` | 从 bundle 派生计划，复用 review/approval 并用合成知识跑通选话、草稿和恢复。依赖 L3 | 真实流水线连接 loopback，双话中只写所选一话，缺知识不启动，同一 run 恢复不重译。Windows 行模式 TTY 已分别实测取消与确认执行 |
| L5 真实试点 | `计划` | route 通过技术复核、API Pool 已有类别 grants 与 S2 permit workflow 接线及 qualification 后执行 | 来源、审批、usage、费用、失败与 AI review 证据；金额上限按用户决定不设置 |
| L6 质量交付 | `计划` | AI 执行日中质量、知识一致性、返工与阅读器/格式验收；依赖 route qualification 和试点结果 | 绑定来源与配置的分项质量报告、失败升级记录和可检查的交付验收 |

## 当前迭代

- `已决定` 只使用 API，不用本地 AI；复用现有 API Pool grants；AI adjudicate taxonomy、labels、thresholds 与质量。API 发送与 reviewer gate 的实施方向已批准，资格通过前 production gates 仍 fail-closed。
- `已实现/已验证` provenance 方案 A（packet 内嵌 generation manifest、key 绑定整包 independence audit receipt）已扩展为 packet v3，绑定版本化 review context；generation request v2 的 targets 不进入 packet 标签、audit 或 blind adjudicator。finding-code coverage 方案 A 已纳入 config/evaluation/report/receipt v3。最终 key create-only 冲突恢复已补齐 config/request digest 严格重验。已记录的十模块 synthetic/loopback 回归为 391 项通过；workflow/permit/held-out 交界已做有限复核。详见 `docs/development.md`。此前单 unit live smoke 是 packet v2，不构成当前资格证据。
- `已验证（本轮全量单测）` `.venv\Scripts\python.exe scripts\run_unit_tests.py` 收集并运行 2,008 项，242.569 秒，exit 0。wrapper 只保留了 `Ran ...` 摘要行，skipped 子计数未留存；测试使用 synthetic/loopback runner，无真实 API 请求。
- `历史验证（config-builder checkpoint）` `api-l2-evaluation-config.v3` 已集中绑定四阶段 route、prompt、request/result contract、parameters、policy/taxonomy、severity/clean sample plan、全 code coverage minima 和 exact-bound rules；`build_frozen_evaluation_config()` 从当前非秘密 API Pool metadata 生成并调用严格 validator。早期 runner 25 项、四模块回归 89 项通过，覆盖 route/prompt/参数漂移发送前拒绝；不是当前回归计数。该 builder 不是 qualification receipt，也没有替代真实 route 执行。
- `历史快照（当前不兼容）` `scratch/api-l2/api-l2-evaluation-config-v4-20261223.json` 文件摘要仍为 `6161cb64593ab1c9b317b476571256d4d38e9d73a9c199b0ec4787a50f089ba6`，但实际顶层 schema 为 `translatorai.api-l2-evaluation-config.v2`；当前代码要求 v3，严格 validator 拒绝该文件。文件名的 v4 指其 adjudication request/result contract，不是 config schema 版本；保留原文件，不将其作为当前配置。
- `未完成` 本地 qualification config v3 artifact 已冻结，但不等于 route qualification。尚无足量独立 packet v3/key/reviewer results 和一次性 exact-bounds qualification；builder 参数与 digest 已固定在 artifact。production issuer、真实作品翻译与 AI/reader/EPUB 验收未开始。
- `历史阶段验证（v3 anchor 缺陷，已由 v4 合同取代）` 2026-12-23 packet v3 synthetic API calibration 未形成有效 key，reviewer 未运行；五个 intent 不得重放。随后 adjudication contract 升为 v4，case ID 与各自 position-anchor enum 的 schema binding、sidecar 保存/恢复 strict validation 已实现。该阶段拒绝、合法位置、case 间越界、sidecar 恢复和畸形类型回归 59 项通过；十模块 synthetic/loopback regression 368 项通过；无真实 API 请求。证据见 `docs/development.md#2026-12-23-adjudication-anchor-contract-v4`。
- `已完成` v4 anchor 代码路径复审通过；59 项定向测试、受影响文件编译和 `git diff --check` 续验通过。详见 `docs/development.md#2026-12-23-adjudication-anchor-contract-v4`。
- `历史验证（2026-12-23 较早续验）` 7 份活动 Markdown 的 173 个本地链接目标无缺失；当时全量单测 1,985 项中 1,972 通过、11 跳过、2 个 Windows Credential Manager 错误码 1312。后续已记录的全量结果为 2,007 项、1,994 通过、11 跳过、2 errors；全量仍 exit 1。Git 子进程的 safe.directory 仅按测试进程配置。
- `已解决的前置阻塞（后由获批 run2 继续）` v4 config dry-run 通过。一次 fresh-ID calibration 在 Credential Manager 读取阶段因错误码 1168 停止；新目录仅有空 `.generated-units`，没有 packet 或 intent marker。此事件不是 run2；后续获批 run2 的结果见下一项。不得重放旧 intent。
- `已执行（获批 v4 synthetic calibration）` packet `api-l2-calibration-v4-20261223-run2` generation 2 units、whole-packet audit、blind key v4 strict validation 成功；reviewer 3/4 通过并写 sidecar，`calibration_tide_major` 结果拒绝且未保存。9 个 intent markers 全部 `sent_unknown`、不得重放；无 aggregate results/summary/qualification。
- `已修复/已验证` loopback reviewer 拒绝/恢复回归覆盖 partial sidecar 字节稳定、无效 case 不落盘且重用 intent 被拒绝；最终 key create-only 冲突恢复另有回归，已存在 key 按 packet/route/config/request digest 重验后返回且不重发。runner 41 项、最新十模块 synthetic/loopback 391 项通过。
- `已验证（route-bound planning snapshot）` `scratch/api-l2/api-l2-qualification-plan-v1-20261223.json` 的 SHA-256 为 `780281fdfde3e2037a3dffcc5280bbce48664a51653eec5c999f96dd340d7b7a`，顶层 schema v3 且通过当前严格 validator。它仍是规划快照，不是已确认的 qualification-specific frozen artifact 或 qualification receipt。
- `下一步原子任务` 若继续 S3 qualification，先获得对新 held-out qualification batch 的明确 API 授权；再按 sample plan v1 生成全新 packet/output/intents，并按约 355–469 个逻辑请求的计划执行完整 generation、independence audit、adjudication 与 reviewer。该数量不估算 token 或费用。两次旧 calibration 的失败 response 均未保存、字段未知；9 与 7 个 intents 均消耗且不重放。未经新授权不加载凭据、不发 API；production gates 保持 fail-closed。
- `已验证` local bundle-backed 计划审批入口：实现、相关定向测试、loopback E2E 及文档/交接已完成。
- `已验证` `local-bundle-translation-run` 与会话 `translation-run` 分流、预检和独立确认已接通。续办发现流水线用所选话目复验全书摘要，已修正为验证完整 bundle 来源并检查选话一致性。runner E2E 用合成知识、真实流水线和 loopback 验证缺失拦截、单话草稿、TM provenance 及同范围恢复。
- `已验证` local lifecycle 回归已覆盖 knowledge gate 拒绝、同 run 恢复；截至 2026-12-09，bundle/approval/CLI/Kakuyomu 定向回归为 223 项通过、1 项因 Windows symlink 能力跳过。CLI 另覆盖确认取消不加载 profile。
- `已验证` 2026-12-09 项目自检续验：单测 1,835 项，1,824 通过、11 跳过、0 失败；loopback E2E 8 项通过；依赖、CLI 帮助、Python 编译、Markdown 链接和 diff 检查通过。首轮一次 loopback 连接重置在隔离与全量复跑中未复现。详见 `docs/development.md`。
- `已验证` local bundle Windows TTY 取消 smoke：本地计划预检通过后拒绝 Provider 确认，CLI 报告未调用 Provider 并正常返回菜单。
- `已验证` 执行范围显式选择：用户按 episode ID 选择本次运行话目，空输入取消；完整计划审批和全书知识摘要仍按全 bundle 校验，run scope 不能在恢复时更改。
- `计划` API L2 reviewer 的验收材料和格式；TTY smoke 使用 synthetic review/receipt 通过值，仅检验交互门禁，不是内容审核或审批证据。
- `已决定/已验证` 使用当前 API Pool grants 作数据类别授权，不增加类别；2026-12-10 secret-free diagnostics 观察到两条 Provider grants 均为 `source_text`、`translation_text`、`book_knowledge`。2026-12-12 用户澄清调用已配置的中转 API，不要求调查中转内部上游、最终转发商或历史请求账务。profile v14 结构有效但旧于代码 v15；本机代理 TCP 与 2 个配置 HTTPS origin 的 TLS 握手通过。2026-12-12 另以现有 role 和 one-shot permit 各尝试一次 synthetic API call：JOJO reviewer 结构校验通过 1 case，JYQF adjudicator 返回 `ApiProtocolResponseError`，未重试。详见 `docs/development.md`。
- `已验证（非秘密 profile 快照）` 历史 profile schema v14 有效但旧于代码 v15；生成/知识 route 指向 JYQF chat，终审/知识审核指向 JOJO Responses，未配置 fallback。JOJO 来源记录声明的核验日期为 2026-12-12；该能力来源和当前 profile 最新状态未在本轮重新核验。profile 元数据不能替代协议可用性验证。
- `未完成` 试点仍需 bundle 绑定且已审核的全书 summary、chapter knowledge 和 glossary。2026-12-10 曾观察到 `projects/synthetic-lantern/Knowledge/` 不存在；该路径本轮未重新检查，因此此观察不代表当前文件状态。Runner 的合成回归已确认缺知识会拒绝。
- `部分实现` 用户选择 S2 permit A，旧本地状态回滚不在威胁范围。permit binding、进程内单次消费、durable pre-send `sent_unknown` intent 和共享 network gate 已实现。翻译 pipeline 已把稳定 run/episode/stage/attempt ID 接入 annotation、translation、proofreading、reflection、polishing，并在 primary/fallback 期间保持同一 ID；消费器拒绝缺失或不匹配的活动 ID。local-bundle run 的重叠 scope 检查和跨进程 reservation 也已实现。生产 workflow 仍无 permit issuer 调用点；独立 API L2 route-bound reviewer/adjudicator caller 已通过 loopback mock 回归，另有一次 JOJO 合成 reviewer 响应通过结构校验、一次 JYQF adjudicator 响应未通过协议校验，均不构成 route qualification。内容、reviewer、qualification 与 publication gates 继续 fail-closed。类别授权、API-only 与 AI adjudication 决策见[开发记录](../docs/development.md#2026-12-11-s2-logical-call-id-integration)。
- `已验证（2026-12-12 S2 与 route report 续验）` S2/route 合并 synthetic runner 8 个模块 307 项通过、18.936 秒，覆盖拒绝、重放、线程/进程并发、普通进程恢复、retry/fallback、receipt/report 严格重验与 route/evidence drift。全量单测运行 1,924 项：1,911 项成功、11 项跳过、2 项因 Windows Credential Manager 错误码 1312 报错；详见 `docs/development.md`。Loopback E2E 和静态/链接检查结果以本交接记录为准。
- `已验证` local bundle CLI 和 runner 可在已有发布的情况下续跑显式选中的未发布话目。两话合成流程覆盖原审批复用、第一话保持字节一致、已发布话目和篡改拒绝，以及跨选话范围的 run 恢复拒绝。证据见[路线图 S4](../docs/roadmap.md#下一步小批次推进)。
- `已验证（历史连接观察）` 截至 2026-12-12 曾完成本机 TCP/TLS 检查；此前固定探测包含 JOJO HTTP 502 和 JYQF 客户端 timeout。2026-12-13 的一次检查发现代理未监听，仅代表该时点；2026-12-14 代理 TCP 检查通过。两者均不证明 API protocol 或 qualification。遵循用户范围，不调查中转服务内部上游或历史账务，也不重发旧请求；synthetic capability/adjudication 结果见 `docs/development.md`。
- `已验证（夹具与资格缺口）` Gemini 通用 answer key 含仓库可见 held-out 标签，且标签未经独立 reviewer 验证；local L2 仅有 development 数据。packet v3 API generation manifest、packet-bound review context、whole-packet independence audit 与 positive/clean target request contract 已实现；v2 仅保留 contract smoke 兼容，不能进入 qualification lock/score。本地测试不能证明 API 模型生成效果。正式材料仍缺冻结 route config、足量独立 units 和 qualification 结果。
- `部分实现` S3a 当前 result schema 为 `translatorai.api-l2-reviewer-result.v4`，answer-key schema 为 development v3，报告为 development v4。Taxonomy v1 与当前 12-case development 合成 labels/stage/check verdict 由 Codex AI 按用户指示裁定；最初六例是历史 seed，另六例后来加入。Answer key 绑定 canonical packet digest，result 绑定 case 与完整 reviewer-request digest；摘要不验证 route/model 身份。Scorer 比较 findings 与 verdict accuracy、缺失、弃权及 clean-case FPR。报告强制 `qualification_claim_allowed=false`。
- `已实现（API-held-out 数据链；历史验证）` packet v3 `generate_held_out_api_packet()` 经现有 API Pool grants/S2 one-shot permit 生成 source/candidate 与版本化 review context，并写入 route/prompt/config/request/content manifest；adjudicator caller 在逐 unit key adjudication 前执行不含 reviewer results/seed targets 的全 packet independence audit。Key v4 与 evaluation/report/receipt 绑定 audit digest；evaluation config 绑定 canonical review policy digest。v2 不能进入 qualification lock/score。2026-12-14 十模块 synthetic/loopback 的 357 项通过是当时阶段结果，不是当前验证计数；最新定向回归见本计划顶部及[当前开发记录](../docs/development.md#2026-12-23-api-l2-mixed-diff-continuation-review)。该历史阶段无真实 API 调用或正式 held-out 材料。
- `已验证（2026-12-12 夹具契约审计）` Gemini held-out 是 2-case legacy translation-review packet，缺 API L2 `unit_id`；通用 key 混有 dev/held-out IDs 且未声明 split；local L2 的 12-case packet/key 是 development。两个旧 packet 均被 held-out validator 按预期拒绝。新增 `api_l2_held_out_contract_smoke/held-out.packet.json` 满足 packet schema，但 2 个 case 只组成 1 个 unit、没有 key/labels/results；只用于 contract smoke，不是 qualification 材料。没有 qualification-ready held-out dataset。
- `历史快照（已被当前配置冻结取代）` Taxonomy/rubric/thresholds v1 当时已冻结，route-specific evaluation config 当时尚未冻结；JOJO reviewer 一次固定 synthetic API 请求结构有效，JYQF adjudicator 一次请求为 `ApiProtocolResponseError` 且未重试。此处不能代表当前 route 状态；当前 schema v3 config freeze 见本计划顶部与[样本计划](../docs/evaluation/api-l2-qualification-sample-plan-v1.md)。
- `已验证（历史 metadata-only fixture/route inventory）` 2026-12-12 Gemini development 与 held-out 各含 2 cases，声明 story IDs 分别是 `synthetic-blue-envelope` 与 `synthetic-red-ledger`；held-out 只有 1 个 story/unit。`local_l2` 的 12 个 development cases 未声明 story/unit IDs，独立性未知。contract-smoke fixture 的 2 个 case 共用 1 unit。该 inventory 说明这些材料不够资格评测。2026-12-13 的 API Pool 角色盘点曾观察到两个 route slots；本轮未重新读取当前 profile，此信息不作为当前配置事实。
- `未完成（API 生成与 held-out qualification）` 用户已选择 provenance 方案 A：packet 内含 API generation manifest，key 绑定整包 AI independence audit receipt。当前 qualification packet v3 另绑定版本化 review context；generation request v2 的 positive/clean targets 只进入 generator 请求，不进入 packet 标签、audit 或 blind adjudicator；config/evaluation/report/receipt 为 v3。获批 v4 run2 已完成 2-unit generation、整包 audit、blind key 和 3/4 reviewer sidecars；第 4 个 reviewer 响应被拒且未保存，9 个 intent 均已消耗且不得重放。样本计划 v1 与本地 qualification config v3 已冻结，但没有足量独立材料、完整 reviewer results 或 one-shot exact-bounds qualification。最新十模块 synthetic/loopback regression 为 391 项通过，属于本地定向验证，不代表真实 route qualification。后续任何新 API batch 均需另行明确授权及全新 packet/output/intents；生产门禁继续 fail-closed。详见[样本计划](../docs/evaluation/api-l2-qualification-sample-plan-v1.md)、[校准记录](../docs/development.md#2026-12-23-api-l2-calibration)。
- `已实现（本地 development 范围）` [API L2 taxonomy v1](../docs/evaluation/api-l2-finding-taxonomy-v1.md)记录代码定义、边界案例和 95% exact-binomial thresholds；历史草案已标为废弃。development labels 不是独立双语 gold。
- `已验证（代码拒绝行为）` 正式 L2 entry 使用 `require_qualified_api_l2`，在没有合格 API reviewer 时继续拒绝；当前 workflow 没有 permit 签发调用点，生产内容预检与 publication gate 继续拒绝。

## 续办顺序

**2026-12-24 当前推进状态**：route-manifest 与 calibration CLI preflight 已提交于 `ae9cd9c`；该代码基线全量单测 2,016 项（11 skipped）、loopback E2E 8 项、定向测试 100 项通过，相关 `py_compile` 与 `pip check` 均通过。P1 已冻结 config v3 route/profile snapshot（canonical config digest `399ec9a6c5588588bee2886bf0c611aac0a18140f7d197340971967fe6190cff`），strict dry-run 返回 `validated_only`；本机 proxy TCP/TLS 连接成功。profile schema v14、JYQF approximate tokenizer、JOJO unknown tokenizer 和实际 API 能力作为限制记录。下一步 P2 held-out generation 需单独批次授权；不重放旧 intents，不读凭据或本地跑 AI。长期路线和停止条件见下文路线图引用。

当前执行顺序以[路线图 S0–S6](../docs/roadmap.md#下一步小批次推进)及[API L2 评测契约](../docs/model-provider-configuration-plan.md#api-l2-资格评测契约计划)为准。S3a taxonomy/development evaluator、packet v3 API generator、packet-bound review context、whole-packet independence audit、held-out scorer 与 route report/receipt 已实现；development report 仍禁止资格声明。S2 permit A、Receipt A 与 provenance 合同 A 均已选择。2026-12-23 当前十模块 synthetic/loopback regression 为 391 项通过（39.961 秒）；这是定向回归，不是完整 mixed-diff 或全量测试。用户已批准沿用 API Pool 授权、AI adjudication 与 API 发送/reviewer 门禁方向。v4 run2 的 9 个 `sent_unknown` intents 不重放。route-bound sample-plan v1 与 credential-free planning snapshot 已创建；足量 held-out 数据、完整 reviewer results 与一次性 qualification 尚不存在。真实模型执行 seeded targets 的效果未验证。沿用现有 routes，不扩大 grants、不使用本地 AI、不调查中转内部上游或旧账务。真实 held-out 资格完成前不接 production caller、不签发真实 receipt；所有 production gates fail-closed。旧本地状态 rollback 不在 S2 A 威胁范围内。

### L0–L6 工作流背景

1. **基线对照**。读取引用会话的结论和当前 Git、CLI、测试及部署文件。以本地对象库和当前运行结果验证可见事实，远端事件保留原记录时点。
2. **L4 运行验收**。先用两话输入复现运行范围与全书知识范围冲突，再复用合成知识夹具跑通现有 runner。验收以定向红绿回归、单话草稿及 TM 绑定、同范围恢复和全量测试为准。
3. **L2 与 L5 前置**。现有 API Pool 数据类别范围已获批准；不重复征求类别授权或扩展 grants。先核验本机中转 endpoint 配置与连通性，再按现有 grants 使用 API 完成合成日中与格式评审及盲态 AI adjudication；不调查中转内部上游。低置信或冲突先由 AI adjudicator 复核；无法判断或无法自动检查的呈现问题则停止并保留人工介入点。满足 permit 与 route qualification 前置后，准备全书知识与选中话知识，按当前 bundle 和计划摘要复验。见[本地试点验收输入](../docs/local-source-bundle-plan.md#试点验收输入)。
4. **L5 与 L6**。知识与审批就绪且 route/permit/qualification 前置通过后，按 episode ID 运行首话，记录实际 usage、价格可得性、错误和 AI 审核结果。AI adjudicator 复核冲突或低置信项；仍无法判定时停止并保留人工介入点。先验收首话，再决定其余范围，并记录目标阅读器检查。部署方式在有明确交付目标后决定。

```mermaid
flowchart TD
    A[local v2 catalog 与来源归档] --> B[AI / 人读双版本]
    B --> C[verified book bundle]
    C --> D[bundle-backed translation plan]
    D --> E[内容 review]
    E --> F[approval receipt]
    F --> G[local bundle translation-run]
    G --> H[恢复与门禁回归]
    H --> I[API route 与合成评测]
    I --> J[首次外发审核与已批准类别 grants 执行核验]
    J --> K[受控 Provider 试点]
    K --> L[独立质量与交付验收]
```

路线图和阶段证据以[项目现状](../docs/project-status.md)、[路线图](../docs/roadmap.md)、[本地来源方案](../docs/local-source-bundle-plan.md)及[开发与验证](../docs/development.md)为准。
