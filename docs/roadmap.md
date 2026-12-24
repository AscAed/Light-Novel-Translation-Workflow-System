# 路线图

本页维护当前阶段、前置依赖和验收条件。具体代码行为见[架构与边界](architecture.md)；已发生的阶段证据见[历史文档区](history/README.md)。

## 2026-12-25 当前路线图判断

- `当前 checkout` 代码基线为 `ed4417f4642f1cce60692606ff7f822d87bbbc44`，文档提交前工作树干净并与 origin tracking ref 对齐。当前本地整仓单测为 2,020 项运行、11 项跳过、0 失败，loopback E2E 为 8 项通过；PR #72 的 CI run `51636278482` 在 Ubuntu/Windows Python 3.14 均成功。
- `PR 状态` PR #72 为 ready/open，`mergeable=CLEAN`，GitHub `reviewDecision` 为空。当前 PAT 无法完成正式审批、Copilot review 请求或合并，返回 `403 Resource not accessible by personal access token`。AI adjudication 不替代正式 GitHub 审批、读者验收或发布验收。
- `当前阶段` local v2 S4 的受限续跑已有合成/loopback 验证；API-only 质量路线尚未通过 S3 route qualification。项目级下一门槛是 **S3 资格证据闭环**，不是扩大真实作品试点。

- `S0` 本页状态同步前的代码基线为 HEAD `ae9cd9cb7392cb2cdd409b950842368d6ceca35a`，相对未 fetch 的本地 tracking ref ahead 8。route-manifest 修正及 calibration CLI preflight 均已提交；全量单测 2,016 项、11 skip、0 fail，loopback E2E 8 项通过，结果针对该代码基线。此后仅同步活动文档状态；此前 `d418ec7` 结果仍是独立历史快照。
- `S1–S2` 现有 API Pool route/grants 和 permit/receipt 核心已有实现；非秘密能力声明不证明实际 route、模型身份、账户额度或服务质量。production workflow issuer 无 caller，生产发送仍 fail-closed。
- `S3` packet/config/scorer/reviewer/adjudicator 工具链及 synthetic/loopback 回归已实现；获批 v4 calibration 只有 3/4 reviewer sidecars 通过，最后一个 response 被拒且具体字段未知。9 个 intents 已消耗，不重放；没有完整 reviewer aggregate、one-shot qualification 或 route receipt。
- `2026-12-24 synthetic calibration` 用户随后另行批准一次小型 synthetic API run。新 run 完成 generation 2 units、whole-packet independence audit、2-unit adjudication/key；reviewer 1/4 sidecars 有效，第二个 reviewer response 被拒，剩余 2 cases 未发送。7 个新 intents 均为 `sent_unknown` 并消耗，不重放；无 aggregate、score 或 qualification receipt。见[开发记录](development.md#2026-12-24-一次性-api-synthetic-calibration)。
- `下一步` 离线 reviewer contract、CLI 发送前置、route inventory 与活动文档审计已完成；拒绝/不落盘/不重放/并发/恢复回归通过。最新失败 response 未保存，不能推断具体字段或放宽 validator；该批 7 个 intents 与 run2 的 9 个 intents 均不恢复、不重放。若继续 S3 qualification，先取得新的 held-out qualification batch API 授权，再按[样本计划](evaluation/api-l2-qualification-sample-plan-v1.md)准备 118–156 个独立 story units；当前 runner 粒度约 355–469 个逻辑请求，不是 token/费用估算。新批次必须使用全新 packet/output/intents；未获新授权前不发 API，生产门禁 fail-closed。
- `P1 config` 已冻结 schema v3 route/profile snapshot，strict dry-run 通过；通过本机代理对两配置 origins 做 TCP CONNECT/TLS 1.2 检查。profile schema v14，JYQF tokenizer approximate、JOJO unknown，实际 API protocol/模型能力未验证。冻结配置不是 qualification 或新批次发送批准。[样本计划与 digest](evaluation/api-l2-qualification-sample-plan-v1.md#verification-and-remaining-gates)。
- `S4` local bundle 合成受限续跑已验证；这不证明真实来源平台采集已可用，也不等于真实模型质量验收。
- `S5–S6` bundle-bound reviewed full-book Knowledge、真实作品翻译、AI 质量复核、reader/EPUB 验收均未开始。计划需先通过 S3，再另行实施 production issuer 与本地来源样本试点。
- `最新代码复验` 首次新 HEAD 全量单测发现 Provider route inventory 漏列 `api_l2_held_out_runner.py` 的一个 Chat Completions call site；补登记后原静态合同测试通过。随后 calibration CLI 增加显式 packet/output 与 fresh/resume preflight，后续又修复 Gemini synthetic probe 的确认放行边界和 held-out runner 的 `localhost` loopback 识别；当前工作树全量单测 2,020 项（11 skip、0 fail）、loopback E2E 8 项通过。route inventory 修正只完善审计清单，CLI 改动只收紧发送前置。[详细结果](development.md#2026-12-25-当前-checkout)
- 逐阶段交付、依赖、停止条件及方案取舍见[当前路线差距审计](audits/2026-12-24-api-l2-qualification-roadmap-review.md)；历史验证记录按其原始基线保留，不由本页覆盖。

## 2026-12-23 workflow boundary review

- `已验证` 当前 checkout 的十模块 synthetic/loopback regression 为 391 项通过、57.435 秒；本次有范围的 permit、workflow 和 held-out scorer 交界复核未确认新的 fail-closed 缺陷。
- `后续复验（2026-12-23）` 十模块回归再次通过 391 项、41.835 秒；全量单测运行 2,008 项、242.569 秒、exit 0。摘要包装器未保留 skipped 子计数。上述均为本机 synthetic/loopback tests，不是 route qualification。
- `审查限制` 仓库没有 `design/` 或 `design/cli.md`；使用现存架构、工作流、安全文档及测试作为合同依据。完整 mixed diff 审阅仍未完成。
- `下一步及依赖` 继续复核 API L2 route/config/result contracts 和剩余活动文档；正式资格材料须使用全新 packet/output/intents，并另行取得 API batch 授权。完整 reviewer results 与 one-shot qualification 之前不接通 production issuer；真实试点和 AI/reader/EPUB 验收继续依赖此前门禁。

## 2026-12-23 API L2 config checkpoint

- `已实现/已验证（assignment audit helper 与 key recovery）` `summarize_held_out_assignments()` 仅从严格绑定的 packet manifest 与 blind key 重建 lineage、context presence 和实际 gold strata/overlap；无 reviewer-results 读取，无资格结论或生产授权产物。最终 key create-only 冲突恢复现已传入 config/request digest 并严格重验。runner 41 项、十模块 synthetic/loopback 391 项通过；另有 8 项 loopback E2E 通过，详见开发记录。较早全量 2,007 项运行中 1,994 项通过、11 项跳过，另有 2 个 Windows Credential Manager error 1312；之后完整单测运行 2,012 项、11 项跳过且 0 失败，详见最新开发记录。production gates 保持 fail-closed。
- `已核对（qualification allocation）` scorer thresholds 与 builder minima一致：零错误参考数 severe/major/minor/clean=`59/29/9/59`，独立 unit 计划范围 `118-156`。按当前 runner 调用粒度，一次新批逻辑请求下界 `2U+C+1`（unit数 U、case数 C≥U），即 118-unit/one-case-per-unit 时 355；这是请求数而非 token/费用预算，实际 usage 和 relay/account tariff 未知。
- `已实现` `api-l2-evaluation-config.v3` 和 `build_frozen_evaluation_config()` 已把四阶段 route、prompt/request/result contract、parameters、severity/clean sample plan、全 taxonomy finding-code 最低覆盖数与 exact-bound rules 汇总并严格重验。当前非秘密 API Pool route 由 `INITIAL_MODEL`/`FINAL_REVIEW_MODEL` 运行时解析；builder 不读凭据、不发请求。
- `已验证` held-out/runner/route-report/receipt 四模块最新 97 项、十模块 synthetic/loopback 最新 391 项通过；generation route drift、prompt drift、非法 parameters、underfilled qualification plan 均在请求前拒绝；severity/clean/code independent-unit minima 与五个 context-dependent code 的输出约束有边界回归。该回归没有真实 API 请求或本地 AI。
- `已修复/已验证（2026-12-23）` generation preflight 与 packet loader 使用一致的 NFKC/whitespace/casefold premise identity；四模块 97 项（19.771 秒）、十模块 384 项（42.189 秒）均通过。assignment artifact join 已在样本计划定义；实际 packet/key/reviewer materials 仍不存在。全量 2,001 项中 1,988 通过、11 跳过、2 个 Credential Manager error 1312，exit 1；资格与生产门禁保持关闭。
- `已规划` sample plan v1 增加 118-unit symbolic minimum-overlap allocation 和逐 code positive-unit coverage 规则；它不是 generated packet 或 qualification evidence。真实输出须经整包 independence audit、blind adjudication 和 actual overlap recount。
- `历史快照（当前不兼容）` `scratch/api-l2/api-l2-evaluation-config-v4-20261223.json` 的文件摘要与历史记录一致，但实际顶层 schema 为 v2；当前 config v3 validator 拒绝。名称 v4 指 adjudication contract，不是 config schema。未改写或删除 ignored scratch 文件。
- `已验证（route-bound planning snapshot）` 本地 `scratch/api-l2/api-l2-qualification-plan-v1-20261223.json` 的摘要为 `780281fdfde3e2037a3dffcc5280bbce48664a51653eec5c999f96dd340d7b7a`，schema v3 且通过当前严格 validator。该文件绑定 route/sample/rule 规划，但尚未确认成 qualification-specific frozen artifact，也不是资格结果。
- `未完成` builder 尚未替代 qualification-specific frozen artifact：仍需由当前 profile 生成并确认实际 config，随后生成足量独立 story units，完成整包 independence audit、AI-blind key、reviewer results 和一次性 exact-bounds qualification。生产 workflow issuer、真实翻译和质量验收继续等待这些前置。
- `已实现（finding-code coverage A）` config v3 锁定 taxonomy v1 全部 code 的最低独立 positive-unit 数；scorer 按 story unit 计算 code-level eligible/detected counts，report v3 输出描述性 recall；它不增加 per-code inferential gate。缺 code coverage 时 one-shot scoring 拒绝。旧 config/evaluation/report/receipt versions fail-closed。

## 2026-12-23 API L2 calibration checkpoint

- `历史 v3 calibration` 默认 dry-run 后使用全新 packet ID/intent 对两个独立 synthetic story units 执行 API-only calibration；未发送真实作品内容、未使用本地 AI。Generation、整包 independence audit 和两项 blind adjudication 均完成，但 key 因 anchor 合同问题被拒；五个 intent 不可重放。细节见开发记录。
- `已确认（实现缺陷）` 两条非空 adjudication finding 的 anchor 返回引用文本。严格 scorer/key contract 只接受 `source.title`、`candidate.title`、`source.paragraphs.N`、`candidate.paragraphs.N`，导致 key 在本地 strict validation 被拒绝。该证据说明本地 adjudicator prompt/result contract 需要修复，不支持推断 API route 故障。
- `已验证（安全恢复状态）` intent ledger 共 5 个 marker：2 generation、1 whole-packet audit、2 adjudication。均已消耗且不可重放；不覆盖或修补本次 packet/key sidecars，不以其作 qualification evidence。敏感 payload 留在本地 ignored scratch，不复制到 tracked 文档。
- `未完成` calibration 未产出有效 key 或 reviewer results，不构成 held-out score、route qualification 或生产授权。API-only、现有 grants 和 production fail-closed 决策不变。
- `下一步及依赖` v4 anchor、reviewer partial-sidecar recovery 和 finding-code coverage A 已实现并通过本地合同回归；route-bound planning snapshot 已生成。run2 reviewer 的 3/4 个 sidecar 有效，第 4 个响应被拒；9 个 intents 全消耗且不得重放。失败字段未知，不据此推断 route 根因。下一步按样本计划 v1 准备独立 held-out packet，并核实十类 code coverage；API 生成须另行授权、使用全新 packet/output/intents。完整 reviewer results 与一次性 exact-bounds score 尚未完成。

2026-12-08 历史判断见[路线图复核](audits/2026-12-08-workflow-gap-assessment.md)；2026-12-09 本地 AI 路线为[历史快照](audits/2026-12-09-roadmap-gap-assessment.md)，当前 API-only 缺口与方案取舍见[2026-12-10 路线差距复核](audits/2026-12-10-project-self-check.md#api-only-路线差距复核)。local v2 具体实施结果以[本地来源方案](local-source-bundle-plan.md)及[开发与验证](development.md)为准；历史作品状态不自动续用。

## R0：仓库可靠性与维护入口

- `部分实现` 本地 CLI、Windows/Ubuntu Python 3.14 CI、单元测试和 loopback mock E2E 已建立。
- `已验证` 本轮修复摘要合成 provenance 与审核器 schema 不匹配，并为可续审 review 文件增加跨进程写锁。
- `部分实现` 历史全量验证结果见[开发与验证](development.md)；依赖锁定与打包策略尚未决定。
- 完成条件：本轮改动的单元和 E2E 通过；文档链接可解析；工作区差异经审查后提交。

## K5：全书知识工作流

| 阶段 | 状态 | 完成条件 |
| --- | --- | --- |
| K5-1 预算与来源预检 | `已实现` | bundle、tokenizer、来源版本及预算约束在生成前通过验证 |
| K5-2 抽取与综合契约 | `已实现` | 请求、候选 lineage、evidence、checkpoint 和恢复契约一致 |
| K5-3 候选审核 | `已实现` | glossary/summary 决定绑定当前候选摘要和 evidence |
| K5-4 reviewed 发布 | `已验证（截至 2026-12-02）` | create-only 发布及 bundle 绑定的运行时加载通过 |
| K5-5 实际翻译与 AI 质量验收 | `未知（最后记录于 2026-12-02 为阻断）` | 当前计划完成内容审阅、有效审批；再做受控翻译、API AI 质量复核和目标 reader/EPUB 检查 |

K5-5 的作品级状态本轮未从本地作品数据重新验证。不得把历史 `pass` 项、旧审批回执或合成测试当作当前完整批准。继续前需本地核对阻断项与当前 review 摘要，并由负责人决定后续材料和请求是否获准。

## 本地来源与原创试点

`部分实现` 首轮原创四话已通过 local v2 导入、双版本只读校验、全书 bundle 导出和 loader 验证。来源变更、缺话和派生产物过期的拒绝回归已完成。L4 方案 B 接通了计划、review/approval 和执行入口。两话合成 E2E 通过本机 mock 验证缺全书摘要拒绝、单话草稿和 TM、同范围恢复，以及第一话发布后续跑第二话。Windows 行模式 TTY 实测到确认取消。Provider 和发布路径已接入拒绝式门禁。2026-12-12 已验证到现有配置 HTTPS endpoint 的 TCP/TLS，并对 reviewer/adjudicator 两条 API role 各完成一次 synthetic capability check（一条返回结构有效结果，一条无协议有效结果）。这不构成质量或 route qualification。production workflow permit 接线与 bundle-bound reviewed full-book Knowledge 尚待完成。设计和验收证据见[本地来源接入正式 Bundle 方案](local-source-bundle-plan.md)和[开发与验证](development.md)。

阶段顺序与当前状态为：L0 基线 `已验证` → L1 本地目录契约 `已验证` → L2 双版本 `部分实现` → L3 bundle `已验证` → L4 下游闭环 `部分实现` → L5 API 试点 `计划` → L6 AI 质量与交付验收 `计划`。既有 AI 探索性审阅曾接触参考答案，不是 L2 验收。API taxonomy、development labels、阈值和 finding-code coverage policy 已由 AI adjudicate；API reviewer/adjudicator、packet v3 generator 与 whole-packet independence audit 已实现并经 loopback mock 验证。此前单 unit v2 live protocol smoke 曾完成四阶段并严格复验 artifacts；它不验证 packet v3 review-context 合同，也不构成资格。route-bound sample-plan snapshot 已生成，但独立 held-out 材料、完整 reviewer 结果、资格评测和 production workflow permit 接线尚未完成。用户确认只用 API、沿用已批准的 API Pool grants，由 AI adjudicate taxonomy/labels/thresholds/质量，并批准 API 发送与 reviewer gate 的实施方向。`INITIAL_MODEL` 用于生成/adjudication，`FINAL_REVIEW_MODEL` 用于 reviewer。Manifest 和 key/report/receipt digest bindings 已实现。JSON 摘要不防本地同步篡改，AI 独立性审计也不是数学证明。API route 未取得 qualification，生产门禁 fail-closed。不调查中转内部上游或历史账务，也不重放未知状态 intent。金额预算上限暂不设置；来源、已审核知识和请求门禁仍按当前流程验证。

## 统一 CLI/TUI

- `部分实现` 统一入口支持菜单/行模式、命令路由、本地来源和 edition 检查、知识/TM 预检、翻译计划审阅与 API profile 配置。
- `已实现` full-content review 能续审并保存逐项决定；审批入口校验当前 review 和计划摘要。
- `未验证` Linux TTY、Secret Service 和真实 Provider 路径没有由本轮验证。
- 完成条件：跨平台交互验收、无意外数据覆盖、实际调用仍按来源与类别授权门禁执行。

## 发布与质量评测

- `部分实现` 离线评测工具、来源归档和 EPUB candidate 原型存在。
- `计划` 完成 API reviewer 的 development/held-out 质量门槛、实际 consumer 验收和格式检查；不确定/冲突项交由 AI adjudicator 复核，仍无法判定时停止并保留人工介入点。
- 完成条件：route 与现有 API Pool 类别 grants 经运行时核验、成本/质量记录可追溯、AI reviewer 通过限定范围的质量门槛验证，失败与升级路径可检查。

## 部署

- `未知` 仓库没有应用打包或线上部署描述。
- 若目标转为可安装产品或服务，先单独决定打包方式、配置/凭据管理、数据存储和运行支持矩阵；不要从 CI 通过推断部署就绪。

## 下一步：小批次推进

2026-12-09 负责人决定使用 API 调用。下表记录当前路线。原本地推理设计和本机盘点作为历史记录保留。

2026-12-14 至 2026-12-24 续办：用户选择 packet provenance 方案 A，即 packet 内嵌 API generation manifest、key 绑定整包 AI independence audit receipt。generation request v2 支持逐 case positive/clean targets；资格 packet v3 增加版本化 review context。evaluation config、held-out evaluation、route report、receipt 当前为 v3；finding-code coverage 方案 A 已实现。adjudicator 最终 key 并发恢复已修复并通过 runner 41 项、十模块 synthetic/loopback 391 项。本地 qualification config v3 已严格校验并冻结；足量独立 held-out 数据、完整 reviewer 结果和资格评测仍未完成。两次 calibration 分别只有 3/4 和 1/4 reviewer sidecars 有效；9 与 7 个 intents 均已消耗、不重放，失败字段未知。最新完整单测 2,016 项通过、11 项跳过；较早 2,007 项运行的 Credential Manager error 1312 仍保留为历史失败证据。生产门禁继续 fail-closed。

| 阶段 | 任务与依赖 | 交付物与验收标准 | 验证方法与主要风险 |
| --- | --- | --- |
| S0 工作区基线 | `已验证` 核对当前 checkout、目录、计划、工具与 route，不读取密钥。 | 项目现状及非秘密配置报告与 HEAD/工作树一致。 | `git status`、本地 diagnostics、定向源码检查。profile grant 不代表接收方或合同授权。 |
| S1 API 中转连接 | `部分验证` 2026-12-14 packet v2 单 unit protocol smoke 为历史证据；2026-12-23 v4 calibration 与 2026-12-24 一次性 synthetic calibration 均经现有 API Pool routes/grants 到 reviewer 阶段，但不构成完整 route qualification。用户要求不调查中转内部上游或历史账务。[v4 证据](development.md#2026-12-23-api-l2-calibration)、[本次证据](development.md#2026-12-24-一次性-api-synthetic-calibration)。 | 保持既有 API 类别 grants；本地 reject/recovery tests 通过。任何再次外发须重新获批，以全新 packet/intents 验证完整 reviewer 链，不发作品内容。 | v4 3/4 reviewer sidecars 有效；新 run 1/4 有效 sidecar，第二个 response 严格拒绝，后两 case 未发。run2 的 9 intents 与新 run 的 7 intents 均消耗、不得重放；具体失败字段未知。 |
| S2 API Pool 授权与 permit | `部分实现` 用户批准复用现有 grants；per-route policy 检查数据类别。用户选择 permit A：短期内存 permit + 持久化 `sent_unknown` marker；旧本地状态回滚不在威胁范围。用户另选 receipt A：版本化 JSON + strict revalidation。Permit core、稳定 logical-call ID、翻译阶段 ID、ContextVar、崩溃恢复拒绝、local-bundle reservation、receipt v3 loader 与 prerequisite-checking issuer 已实现；production workflow issuer 尚无调用点。 | binding 覆盖 run/bundle-or-evaluation-packet/approval-or-frozen-evaluation-policy/profile/Provider route/protocol/model/grants/body digest/expiry。Receipt loader 严格检查字段/schema、摘要格式、UTC 有效期和当前 provider/endpoint/protocol/model/profile/grants/policy。Issuer 在 intent 写入前要求已验证的 run/bundle、approval、policy、active profile/grants 与 route receipt 匹配；隔离 API L2 caller 使用独立 packet scope，不写 reviewer decision、不发布。publication 保持独立门禁。 | 十模块 synthetic/loopback 回归与生产门禁边界见[开发记录](development.md#2026-12-23-api-l2-calibration)；真实 API route qualification 尚未完成。 |
| S3 API L2 资格 | `部分实现` S3a taxonomy/development evaluator 与 held-out scorer 已实现；packet v3 generator、independence audit runner、key v4 和 evaluation/report/receipt digest binding 已接通 API Pool/S2 permit。Adjudication request/result v4 已修复位置 anchor 合同；最终 key create-only 冲突恢复也已修复。config/evaluation/report/receipt v3 已加入全 finding-code 结构覆盖与描述性 per-code recall；本地 qualification config v3 已冻结。qualification run 尚未形成足量 held-out 或完整 reviewer results。 | v4 anchor 代码已复审；两次小批次 calibration 均在 reviewer contract 阶段未完成。2026-12-24 新 run 的 7 intents 已消耗，1/4 sidecars 有效，第二个 response 被拒、其余 2 cases 未发送；失败响应未保存。现有 loopback tests 覆盖坏响应拒绝、不落盘、不重放、并发和先前 sidecar 恢复，本轮 held-out/runner 79 项通过。不能从未保存响应推断具体字段或修改 validator。新的 live run 需单独获批与 fresh artifacts。随后才生成足量独立 story units、AI-blind 建 key、锁定完整 reviewer results 并按 exact bounds 一次性评分；任何绑定漂移或超阈值均不得 qualified。 | run2 2 units/4 cases、9 intents；新 run 2 units/4 cases、7 intents。两次均无 aggregate reviewer result/qualification；新 run generation/audit/adjudication/key 完成。十模块 synthetic/loopback 391 项是既有证据；本轮两模块 79 项通过。生产门禁 fail-closed。 |
| S4 local v2 续跑 | `已验证` 合成验收已通过。CLI 和 runner 依赖同一 bundle、有效审批和全书知识。 | 既有发布字节不变，篡改被拒绝，只有显式选中的未发布话目进入草稿。 | 两话 loopback E2E 覆盖上述条件。Windows `--line-mode` 交互终端实际输入 `yes` 后，第二话进入 `review_pending`。[S4 验收证据](local-source-bundle-plan.md#s4-受限续跑验收) |
| S5 真实试点 | `计划` S1 route 状态、S2 permit、S3 route qualification 完成后，准备 bundle 绑定且已审核的全书知识。 | 分话记录来源、审批、usage、费用、错误与 AI quality review；金额 cap 按用户决定不设置。 | 先 plan-only/TTY 验证，再单话执行；未知请求状态不自动重发，真实 route/费用仍须按运行记录确认。 |
| S6 AI 质量交付验收 | `计划` S5 候选由 AI 执行日中质量、知识一致性、格式与目标阅读器验收；冲突和低置信项由 AI adjudicator 复核。 | 记录忠实、漏译、增译、术语、连续性、版式及不确定项；样本不足时限定结论并停止扩大范围。 | 使用冻结 rubric、来源绑定样本和实际 reader/render 检查；mock 与源码检查不能证明真实呈现。 |

> `历史验证计数更正` 上表 S3 行中的 `95/382`、四模块 97 项/十模块 384 项及 assignment-summary 的 390 项均为较早阶段快照；后续十模块 synthetic/loopback 回归为 391 项通过（多次运行耗时不同），无真实 API 请求。较早全量 2,007 项运行曾因 2 个 Windows Credential Manager error 1312 失败；当前工作树最新完整单测为 2,016 项、0 失败、11 跳过，详见[最新开发记录](development.md#2026-12-23-calibration-cli-preflight-与全量单测续验)。另有 8 项 loopback E2E 通过。上述测试不代表 API qualification 或真实内容验收。

S3 依赖关系：taxonomy/development evaluator/thresholds `已实现` → API Pool grants 与 S2 permit contract `已实现` → packet v3 API generator、packet-bound review context、whole-set independence audit、held-out scorer、route report/receipt `已实现（synthetic/loopback 验证）` → seeded positive/clean request contract `已实现（loopback 验证，模型效果未验证）` → adjudication v4 position-anchor contract + reviewer reject/recovery regression `已验证（synthetic/loopback）` → duplicate normalized-premise preflight `已验证（四模块 97 项、十模块 384 项）` → code-path review `已完成` → v4 calibration run2 `部分完成（3/4 reviewer sidecars 有效；9 intents 已消耗）` → 2026-12-24 calibration `部分完成（1/4 sidecars 有效；7 intents 已消耗）` → qualification sample plan v1 `已建立` → 本地 qualification config v3 strict freeze `已验证（no-send preflight）` → 新批次明确授权及全新 packet/output/intents `待完成` → 足量 held-out results、完整 reviewer results、AI-blind one-shot qualification `未完成`。这些 calibration 均无完整 reviewer aggregate 或资格证据；失败响应未保存、具体字段未知，不得重放或据此放宽 validator。production workflow caller 尚无；不得签发真实 route receipt。生产 content/reviewer/qualification/publication gates 继续 fail-closed。实现与验证见[开发记录](development.md#2026-12-24-calibration-拒绝恢复离线续核)。

本节早期验证计数和 run2 状态均为历史记录；当前 S3 状态、最新 calibration 结果及验证边界以本页顶部的 `2026-12-24 当前路线图判断`、[最新开发记录](development.md#2026-12-24-calibration-拒绝恢复离线续核)和[资格差距审计](audits/2026-12-24-api-l2-qualification-roadmap-review.md)为准。用户选择 API-only、AI adjudication、taxonomy B、S2 permit A、route qualification receipt A 与 packet provenance A；这些决策不替代足量 held-out 资格、完整 reviewer results、production issuer 或真实内容质量验收。真实翻译执行仍要求当前绑定的完整内容审阅与人类审批回执；AI 资格评测不替代该门槛。
