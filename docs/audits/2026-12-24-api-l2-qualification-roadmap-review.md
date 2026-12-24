# 2026-12-24 API L2 资格路线差距审计

## 结论

项目已有 API-only reviewer、held-out packet、permit、route receipt 和本地来源工作流的关键实现，但尚无合格 route。当前应定位为：**local v2 的 S4 合成续跑已验证；API-only 路线处于 S3 qualification evidence 闭环前；真实内容 S5 和质量交付 S6 尚未开始。**

近期目标不是直接翻译真实作品，而是先用 API-only 资格流程取得完整、绑定准确 route 的 held-out 结果，并通过一次性 qualification。任何真实翻译仍需 production issuer、bundle-bound reviewed full-book Knowledge 和单独的内容/运行验收。

## 基线与证据等级

- `已验证（Git 基线）` 2026-12-24 文档编辑开始前的本地 checkout 为分支 `codex/translation-workflow-audit-20261117`、HEAD `9a6f4f3a65a47a0bd666ae3d1381a6163e18f805`，工作树干净，相对本地远端跟踪引用 ahead 7。没有 fetch，不能据此断言远端分支状态；当前差异只涉及本次文档。
- `最近测试证据（非当前 HEAD 复验）` 2,012 项单测、11 项跳过、0 失败和 8 项 loopback E2E 通过，记录对应 `d418ec745130e46c523dcc2f94b546b071ba5c3e` 的 mixed-worktree 审计。其后提交至 `9a6f4f3`，本次未重跑测试。详见[自检续审](2026-12-24-project-self-check-continuation.md)及[开发记录](../development.md)。
- `已验证（实现边界）` 路线图、架构与开发记录描述 packet v3、adjudication v4、config/evaluation/report/receipt 绑定、finding-code coverage、permit core 和严格门禁已有实现及合成/loopback 回归。
- `已验证（外发校准记录）` 获批 v4 calibration 完成 2-unit generation、whole-packet independence audit 和 blind key；4 个 reviewer case 中 3 个 sidecar 严格校验通过，1 个 response 被拒且未保存。9 个 intents 已全部消耗，没有完整 reviewer aggregate、资格评分或 route receipt。
- `未知` 被拒 response 的确切不匹配字段、外部服务实际模型身份、可用额度、当前计费、实际 tokenizer 适配性和端到端生产发送能力。本审计没有读取 API 凭据/profile、作品正文或 ignored response，也没有联网或发起 API 请求。
- `用户提供但未重新核验` 先前粘贴的 API diagnostics 显示 profile schema v14、部分能力/tokenizer 不完整、端点与凭据/账户状态未验证。该快照不是当前运行诊断，不能替代后续非秘密能力复核。

历史审计和开发记录保留各自时点，不应将其测试数、工作树状态或 route 观察合并成一个当前事实。

## 后续复验（2026-12-24）

- 在 HEAD `9a6f4f3a65a47a0bd666ae3d1381a6163e18f805` 复验时，route-manifest contract test 发现 `api_l2_held_out_runner.py` 的一个 Chat Completions call site 未登记。该 route-bound call 在源码中使用 payload-bound one-shot permit 和 shared network-safety gate；修复只补充静态 inventory，不改变授权或门禁。
- 登记后 full unit suite 为 2,012 项、11 skip、0 fail；loopback E2E 为 8 项通过。无真实 API、凭据读取或本地 AI；具体命令与耗时见[开发记录](../development.md#2026-12-24-提交后复验与-route-manifest-修正)。
- 此复验不改变审计结论：API L2 route qualification、production workflow issuer、真实作品处理和质量交付仍未完成，production gates fail-closed。
- 随后以 credential-free builder 生成 route-bound config v3
  `scratch/api-l2/api-l2-qualification-config-v1-20261224.json`，digest
  `399ec9a6c5588588bee2886bf0c611aac0a18140f7d197340971967fe6190cff`。
  无 `--send` strict dry-run 为 `validated_only`。实际 route 能力和
  tokenizer/限制没有独立证据；该配置只冻结本地 route/profile 与评测
  digest，不证明 route quality。经本机代理完成到两配置 origin 的
  TCP CONNECT/TLS 1.2 握手（无 HTTP/API 请求），P1 本地配置冻结已完成；
  P2 新 API batch 仍未授权或启动。

## 后续一次性 synthetic calibration（2026-12-24）

- 本节补充本审计成稿后的新事件，不改写上方审计基线。用户另行批准一次合成 calibration，沿用现有 API Pool grants，经本机代理发送；该授权只覆盖这一批 synthetic inputs，现已用完。没有使用本地 AI 或真实作品内容。
- 新批次生成 2 个 units、完成整包 independence audit 和 2-unit adjudication/key；reviewer 仅 1/4 case sidecar 有效，第二个 response 被严格拒绝，后 2 cases 未发送。CLI exit 1；没有 aggregate、qualification score 或 route receipt。失败 response 未保存，确切不匹配字段未知。
- 7 个该批次 intents 均为 `sent_unknown`，按已消耗处理且不得恢复或重放。此前 run2 的 9 个 intents 同样独立消耗、不重放。拒绝/恢复测试、当前验证和具体命令以[开发记录](../development.md#2026-12-24-一次性-api-synthetic-calibration)为准。
- 该事件未改变路线图门槛：route qualification、production issuer、bundle-bound reviewed full-book Knowledge、真实作品翻译和质量交付仍未完成；生产 gates fail-closed。新的 live batch 必须另行明确授权并使用 fresh artifacts。

## 路线图映射

| 阶段 | 当前状态 | 依据与剩余门槛 |
| --- | --- | --- |
| S0 基线与资料 | `已验证（本轮文档基线）` | 当前 HEAD/工作树已核对；文档历史里旧 d418 基线已标注为历史测试基线。 |
| S1 API route | `部分验证` | 过去一次 calibration 能通过 generation、audit、adjudication/key 等若干 route；这不证明每个职责 route 的身份、稳定性、账户能力或资格。须核验 exact route/协议/模型绑定。 |
| S2 permit 与授权 | `部分实现` | permit、intent、receipt 和 fail-closed core 有合成证据；生产 workflow issuer 尚无 caller，真实内容路径未接通。 |
| S3 API L2 qualification | `工具链部分实现，资格未取得` | 本地 qualification config v3 已严格校验并冻结；v4 run2 reviewer 3/4 sidecars 有效，另 1 个 case 被拒。无完整 aggregate、足量独立 held-out 或 one-shot result。 |
| S4 local v2 bundle | `合成/loopback 已验证` | 本地来源归档、bundle 绑定、审批及受限选话执行有合成证据；不能证明公开平台实时采集或真实 Provider 翻译可用。 |
| S5 真实试点 | `未开始` | 没有 route qualification、production issuer caller、当前绑定的 reviewed full-book Knowledge 与真实翻译运行证据。 |
| S6 质量交付 | `未开始` | 没有本轮真实候选的 AI/双语质量报告、目标阅读器呈现或 EPUB 验收。 |

S3/S4 是两条并行能力线：S4 的本地 bundle 测试通过不能替代 S3 route 资格；S3 资格也不自动批准真实作品内容外发。

## 差距、成因与方案

1. **本地 qualification config 已冻结，但不等于 route 已 qualified。** credential-free builder 创建的 schema v3 artifact 绑定四阶段 route/profile、prompt、parameters、policy/taxonomy、sample minima 与 qualification rules，并通过 strict no-send preflight；artifact path、digest 和限制见[样本计划](../evaluation/api-l2-qualification-sample-plan-v1.md#verification-and-remaining-gates)。Profile schema v14、JYQF tokenizer approximate、JOJO tokenizer unknown，以及实际 API 能力、usage/价格仍未验证；这些未知项不得被配置摘要或 TCP/TLS 检查抹平。任何配置变更都必须创建并验证新 digest，既有 create-only artifact 不覆盖。
2. **Held-out 材料尚未满足完整性。** 既有 development labels、旧 Gemini held-out 和 smoke packet 不构成资格材料。样本计划要求独立 story units、严重度分层、clean controls 及 taxonomy 每个 finding code 的正例覆盖。参考计划为 118–156 独立 units，positive strata 可重叠、clean 与 positive 不重叠；这是规划值，不是已生成材料。
3. **Reviewer 批次不完整且有 at-most-once 消耗。** 部分 sidecar 通过不能推导整包结果；被拒响应没有保存，错误字段未知。旧 9 个 intents 不得重放。方案：完成离线恢复回归后，为新批次使用新 packet/output/intents，并在评分前锁定完整 reviewer results；任何 case 失败则停止并记录，不能自动补发。
4. **生产授权链尚未接通。** permit issuer core 已实现但没有 production workflow caller。方案：qualification 成功后另立实现任务，将批准、route receipt、bundle/run、现有 API Pool grants 和 permit 绑定接入；实现前生产 gate 继续关闭。
5. **真实作品与用户质量证据缺失。** 当前选定的第一轮端到端样本是 AI 生成的原创日语短篇（两章四话），不是新增公开作品。公开来源采集只由 mock 覆盖；真实平台抓取、版权用途和平台授权不能从本地 bundle 测试推出。方案：qualification 与 production issuer 完成后，复核现有本地原创 sample 的版本/审批与独立评审材料；先试译第 1 话，再决定第 2 话和后续范围。
6. **成本与部署能力只能部分规划。** 用户表示当前 API 测试不设预算上限，但不是价格或账单已知。sample plan 的 118-unit 最小分配按当前调用粒度至少约 355 次逻辑请求（公式 `2U+C+1`，取 `U=118, C=118`）；这不是 token、实际 HTTP 重试或费用估算。项目仓库有 Windows/Ubuntu Python CI，未发现打包或线上部署清单。方案必须按本地 CLI 执行，逐阶段记录 usage、失败和账单；未知项继续标未知。

## 后续实施阶段

| 阶段 | 目标与任务 | 前置条件 | 交付物与验收 | 停止条件 |
| --- | --- | --- | --- | --- |
| P0 当前 checkout 回归基线 | 在 HEAD `9a6f4f3` 加本轮已记录的 route-manifest 修改上运行仓库单测、loopback E2E、文档链接、静态检查；无外发。 | 执行前记录 branch/HEAD/dirty diff；不得把 dirty working tree 结果标成 commit-only 结果。 | 首次暴露 manifest 漏项并补齐后：2,012 unit tests（11 skipped）与 8 E2E 通过；定向 13 tests、py_compile、pip check、本地链接及 diff check 通过。详见开发记录。 | 任一失败不得宣称验证通过；新 code diff 必须进入准确基线描述。 |
| P1 冻结 qualification 配置 | `已完成（本地配置冻结）`。只读绑定当前非秘密 route/profile、协议、模型 ID、grants、reviewer/adjudicator prompts、parameters、rubric、sample minima、阈值与 digest；保留 tokenizer/实际能力未知项。 | P0 通过；不读取或复制密钥。配置来自当前保存的 API Pool route metadata。 | create-only schema v3 config 通过 strict no-send preflight；记录完整 artifact digest 和未知项。artifact 不是资格 receipt，也不证明服务端模型身份或质量。 | 发现本地 binding 漂移时必须新建 digest；不得覆盖原 artifact。 |
| P2 资格运行授权与 held-out 构建 | 对新批次单独确认合成材料用途、既有 API Pool grant categories、fresh packet/output/intents 和调用范围；生成足量独立 units、整包 audit、blind key，并检查独立性与全 code coverage。 | P1 本地配置冻结完成；新批次明确授权。预算 cap 目前不设，但实际费用须记录且可能未知。 | 新 packet/key 与 lineage/audit digest 绑定；按 v1 sample plan 验证 118–156 independent units、分层和每 code 正例覆盖；请求/usage/账单记录。 | 不重放旧 intents；未获本批次授权、独立性或覆盖不足、费用/usage异常、结果未知时停止且不自动重发。 |
| P3 完整 reviewer 与一次性资格判定 | 对锁定 packet 完成全部 reviewer cases，严格校验并持久化每个 result；再按 frozen config 执行 one-shot exact-bounds qualification。 | P2 材料通过；route 与 digest 不漂移；完整结果均可验证。 | 完整 reviewer aggregate、资格评分报告和 route receipt；所有阈值/coverage 达标且引用完全匹配。 | 任一 reviewer response 被拒、缺失或 binding 改变时不得评分为通过；字段未知要原样保留未知。 |
| P4 生产 issuer 接线 | 单独实施 API permit issuer workflow caller，将资格 receipt、批准、run/bundle、profile/grants、route 与 payload digest 严格绑定；增加失败停止与恢复验证。 | P3 qualification 成功；代码变更另立授权，不属于本次文档范围。 | production caller 的定向测试、loopback E2E、recovery/at-most-once 验证；未满足任一条件仍 fail-closed。 | issuer 无法验证任一输入或现有审批过期时禁止真实调用。 |
| P5 本地短篇样本与全书知识 | 复核[原创短篇试点方案](../translation-system-evaluation-plan.md#2026-12-08-原创短篇试点准备)所选两章四话来源版本、edition 映射和独立评审材料；全书知识抽取、逐条审查及 bundle 绑定。 | P4 通过；确认作品材料及目标 route 用途；fresh run 计划与运行日志可用。 | 已冻结的 source/bundle manifest、approved full-book Knowledge、审查记录；不得把审核答案键放进抽取输入。 | 来源/审批/知识 evidence 漂移、未知费用或知识审核不完整时，不运行真实翻译。 |
| P6 分话试译及交付验收 | 先翻译并 AI 复核第 1 话；通过后执行第 2 话并比较知识/TM 影响；双语质量复核，检查返工、审批失效、发布产物和 EPUB candidate/reader。 | P5 通过；完成接收方/用途确认、每阶段调用记录与独立质量评审准备。 | 记录忠实、漏译、无依据增译、术语、连续性、文风、版式、usage/费用/人工耗时；第 1 话过门后才扩至第 2 话。 | 严重忠实问题、漏译、门禁失效或评审资源不足时停止扩面；结果标为探索性，不外推到全书/一般模型能力。 |

若必须比较多个模型，先完成一个 route 的资格链，再单独冻结对照实验；不要在首轮同时扩张 route、作品和调用规模。

## 决策与维护约束

- API-only；不切换到本地 AI，不通过换渠道绕开拒绝或低置信门禁。
- 复用已有 API Pool grants，不扩大数据类别；profile grant 不是对某一用途、接收方或批次的万能授权。
- run2 9 个 intents 是 consumed/sent_unknown，不重放；旧失败 response 字段未知，不能归因给 relay 上游或 route。
- AI adjudication 是项目选择的裁定主体，但 development labels 不等于独立 bilingual gold；blindness、样本独立性、答案键隔离和 frozen thresholds 仍须逐项成立。
- 合成、loopback、结构校验、route qualification、真实内容质量、读者体验、EPUB 和部署属于不同证据层，不能互相代替。
- 用户暂不设预算上限；仍记录预估调用数量、实际 usage、已知价目与账单。无法核对时写“未知”，不能称免费。
- 本审计引用路线图、样本计划、评测方案、架构与开发记录；历史细节继续由其原始记录维护，避免重复维护同一事实。
