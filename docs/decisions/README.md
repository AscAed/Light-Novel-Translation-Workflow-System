# 决策记录

## 待决评测合同

- `AI 已审定并实现方案 A` API L2 qualification finding-code coverage：config v3 绑定 taxonomy 全部 finding codes 的独立正例 unit 最低覆盖；scorer 按 story unit 校验，route report v3 输出逐 code 描述统计。逐 code recall 不增加资格 pass/fail 门槛，既有 severity/clean exact-bound gates 不变。取舍与验收证据见[2026-12-23 finding-code coverage decision](2026-12-23-api-l2-finding-code-coverage.md)。

## API-only 发送门禁与 L2 reviewer

- `已确认` 用户于 2026-12-09 决定仅用 API，不使用本地 AI；2026-12-10 决定复用现有 API 池授权，taxonomy 由 AI 审定，并批准 API-only 的生产发送与审核门禁方向。
- `已确认` 现有 API 池的逐 Provider、逐数据类别 grant 是外发授权范围。2026-12-10 secret-free diagnostics 观察到 2 条 Provider grant 记录，二者均为 `source_text`、`translation_text`、`book_knowledge`。执行时只使用当前已授予类别，不隐式增加授权；凭据不进入评测材料、文档或报告。此决定不说明某一 route 当前可用。
- `已确认` 先建设只读 API L2 资格评测，再把合格的固定 API reviewer 接入正式审核。Taxonomy、development/held-out labels、质量裁定及质量验收由 AI 完成；held-out adjudicator 对被测 reviewer 输出保持盲态。资格评测不得写正式审核决策或调用发布器；正式发送与发布须检查精确 route、已授予类别、bundle/payload 绑定回执和该 route 的有效资格。
- `已实现（部分）` `api_l2_evaluation.py` 只校验和评分 development 结果。Taxonomy v1 与当前 12-case development 标签由 Codex AI 按用户指示裁定；它们不是独立双语金标，报告仍固定 `qualification_claim_allowed=false`。最初六例是历史 seed，另六例后来加入。见[API L2 taxonomy v1](../evaluation/api-l2-finding-taxonomy-v1.md)。
- `当前代码事实` `ai_translation_review.review_translation_candidate` 使用 `FINAL_REVIEW_MODEL` 作两次结构化评审，写入正式审核链并可继续发布；入口先执行 API L2 资格拒绝门禁。两次评审复用同一 route，不是独立 reviewer。
- `未验证（历史 route 观察）` JYQF 固定探针曾客户端超时，JOJO 探针曾返回 HTTP 404/502；此前没有报告 usage。2026-12-12 用户澄清使用已配置的 API Pool 中转 API，不要求调查中转服务的内部上游、最终转发商或旧请求账务。这些历史状态不再是当前 S1 阻塞项，也不授权重发旧请求。本机代理 `127.0.0.1:7897` 可达，两个配置 HTTPS origin 均完成 TLS 握手。之后各有一次 payload-bound synthetic-only API 请求：JOJO reviewer 通过响应结构校验，JYQF adjudicator 未取得协议有效结果且未重试。真实 held-out 评测、route 资格和生产 permit 工作流接线尚未完成。

### 选定方案与验收

| 方案 | 做法 | 取舍 | 状态 |
| --- | --- | --- | --- |
| A：独立 API L2 资格器 | 只读评测使用固定 API route；评测和正式审核/发布隔离。Route 通过独立 held-out 资格后才接入生产 gate。 | 多一个评测入口，但不会让资格请求写发布状态。 | `已批准；逐阶段实施` |
| B：直接迁移正式 reviewer | 先将现有发布入口接到 API reviewer，再补独立资格。 | 接通较快，但把未资格 reviewer 直接耦合到正式决策和发布。 | `未选择` |
| C：首轮人工 L2 | API 负责生成，人工承担首轮审核。 | 可建立人工基线，但不符合用户选择由 AI 完成资格审核的方向。 | `未选择` |

- `已批准方向` 使用已存在的 API 池类别授权；不新增数据类别、不默认扩展至其他服务。
- `验收门槛` 资格测试必须读取无标签 packet，API 请求构造路径不得接触答案键；评分要求 packet、taxonomy、prompt、模型参数和 route 身份一致；正式发布路径与资格评测隔离。
- `验收门槛` Taxonomy v1 的 severe/major/minor、stage/check mapping、development 标签及隔离 held-out 协议见[评测合同](../evaluation/api-l2-finding-taxonomy-v1.md)。Held-out 资格报告只适用于同一冻结 route/config。
- `剩余技术条件（2026-12-12 更新）` 本机 API Pool 配置及到两个 HTTPS origin 的代理 TLS 连通性已验证。一次 JOJO reviewer 合成请求通过响应结构校验；一次 JYQF adjudicator 请求未取得协议有效响应且不重试。仅为 route/caller capability 观察，不是质量或资格验证。用户不要求核查中转服务上游、最终转发商或历史 timeout 账务；不重发已消耗 intent。
- `当前执行状态` 作品内容发送、正式 API reviewer 和发布依然 fail-closed。S2 permit 核心、route qualification receipt v3 loader、prerequisite-checking issuer、route report v3 offline aggregate builder/strict validator、held-out scorer、packet v3 API generator/context contract、whole-packet independence audit 与 API Pool route-bound reviewer/adjudicator caller 已实现。Workflow 尚无 production issuer 调用点，也没有资格-ready key/results 或真实资格证据。
- `S2 许可方案已选` 用户于 2026-12-11 选择 A：进程内短期 permit，持久化 pre-send intent，普通进程崩溃后阻止未知请求自动重发；旧本地状态回滚不在威胁范围内。现有 API Pool grants 的类别授权决定已确认，不在此重复征求。

### API-Generated Held-Out Provenance Contract

状态：`已选择 A；packet provenance 合同已实现，当前 qualification packet v3；API caller 经 loopback mock 验证`

**现状（2026-12-14 代码核对）**：用户选择的 A 仍是 packet 内嵌 generation manifest、key 绑定全体 unit audit receipt。为绑定各 case 的 review context，qualification 合同随后升为 packet v3；manifest v2 绑定 premise、API generation route/prompt/config/request 摘要、case 覆盖及 source/candidate/context 摘要。`generate_held_out_api_packet()` 经现有 API Pool grants 和 S2 one-shot permit 生成材料。`run_held_out_api_adjudication()` 先向完整 packet 发送不含 reviewer results/seed targets 的独立性审计，再逐 unit 盲态 adjudicate；审计回执写入 key v4，并由 held-out evaluation、route report 和 receipt 绑定。packet v2 仅保留旧 contract-smoke 兼容，不能进入 qualification lock/score。严格合同与 loopback mock 通过不代表真实 route 已验证，也不证明未签名 JSON 的本地防篡改或 AI 判断绝对正确。

| 方案 | 做法 | 优点 | 缺点与适用场景 |
| --- | --- | --- | --- |
| A：packet 内嵌 manifest，key 绑定全体审计回执（提案时称 packet v2） | Packet 保存每个 unit 的 API generation route/request 摘要和 source/candidate 内容摘要；AI 对完整 unit 集做重复性/独立性审计，不接收 reviewer 结果。把 packet-bound audit receipt 纳入严格校验的 key，并由 qualification report/receipt 通过 key digest 传递绑定。 | Packet 的 canonical digest 原子覆盖样本和来源；读取、锁定及恢复以一个 packet 身份为准；审计回执覆盖完整 unit 集。适合正式 qualification 与长期追溯。 | 需升 packet schema 并更新 validator、request/hash binding、runner、key builder/validator、report contract、fixtures 和拒绝/恢复测试；审计调用会增加 API 请求。 |
| B：保留 packet v1，另用 digest-bound sidecar | Packet v1 不变；独立 sidecar 保存同等生成 manifest 与全体 unit 审计回执。Sidecar digest 必须进入 key、qualification report/receipt 和恢复校验。 | 保持现有 packet v1 输入格式；适合已有 packet producer 暂时不能迁移的场景。 | Packet 和 sidecar 要共同锁定、创建、恢复及检查漂移；需要处理缺文件、替换和部分写入。Key/report 仍要改，跨文件一致性比 A 难审计。 |
| C：保留逐 unit 声明 | 仅沿用当前 key 中的 `independent=true` 与 basis。 | 不迁移 schema，也不新增 API 审计调用；只适合本地 scorer/runner 的开发 smoke。 | 无生成来源证据和全体 unit 重复性审计，不足以支持 held-out qualification。 |

**用户决策（2026-12-13）**：选择 A。Canonical packet digest 统一绑定样本与 generation manifest；key/report/receipt 继续传递全体 unit audit digest。独立性回执是 AI 审计证据，不是数学证明。

**剩余边界**：packet v3 context-bound code 和整组 audit caller 目前只由 synthetic/loopback 测试验证；此前单 unit live smoke 使用 packet v2，不验证当前 context contract，也不是资格证据。Manifest digest 可被本地文件编辑者连同内容一起重写，不能作为密码学来源认证。单元测试 fixture 与 contract-smoke 不能用于资格声明。

**信任与执行边界**：只用 API，不使用本地 AI；复用已批准的 API Pool grants 与现有 routes。生成/adjudicator 可复用 `INITIAL_MODEL`，被测 reviewer 使用独立的 `FINAL_REVIEW_MODEL`。审计和 adjudication 请求不得接收 reviewer results。不得重放已消耗的 `sent_unknown` intent；生产门禁维持 fail-closed。此选择独立于 S2 permit A 与 route qualification receipt A。

### Route-Bound Qualification Receipt

状态：`已选择 A；receipt loader 与 route report v3 aggregate builder/validator 已实现`

此选择与 S2 permit A 相互独立。Receipt 要绑定本机 API Pool 中的 endpoint、protocol、model alias、profile digest 及冻结的资格评测配置；不声称识别或核验中转服务内部上游。

| 方案 | 机制 | 优点 | 缺点与信任边界 | 适用场景 | 状态 |
| --- | --- | --- | --- | --- | --- |
| A：版本化 JSON + 严格重验 | 保存 schema version、route/profile 摘要、评测配置摘要、结果摘要、资格结论和有效期；加载时严格检查字段、版本、期限及当前 route/config 匹配。 | 实现和排查简单；无需密钥；可拒绝损坏、过期、字段不全或配置已变化的文件。 | JSON 与未签名摘要可由本地用户或同用户进程一并改写；严格重验保证格式和新鲜度，不证明签发者身份或评测结果未被伪造。 | 单用户可信工作区；关注意外损坏、旧文件和配置漂移，且主动本地篡改不在威胁范围时。 | `已选择；当前 receipt v3 loader 已实现` |
| B：HMAC 签名 receipt | 对规范化 receipt 内容生成 HMAC；加载时用独立密钥验签，再执行与 A 相同的 schema、期限和 route/config 重验。 | 能检测签发后对 receipt 的修改，前提是签名密钥未泄露。 | 需要密钥生成、OS 保管、轮换、备份与恢复策略；若同用户进程可调用签名能力，就不能抵御该进程伪造新 receipt；也不证明上游模型身份或评分本身正确，且不提供旧状态回滚保护。 | 本地文件被意外或未授权编辑需要可检测，且可把签名密钥访问与普通文件写入明确隔离时。 | `未选择` |
| C：从冻结评测证据重算 | 不信任独立的 pass receipt；issuer 重新加载冻结 packet、key、reviewer result、report、scorer/config 与 route 摘要，重算资格后再决定。 | 无签名密钥；资格结论可重复计算和审计；避免只凭一个可编辑的 `qualified=true` 字段放行。 | 需保存并逐次读取完整评测制品，issuer 更复杂且耗时；若证据文件可同时被改写，重算不能提供密码学来源认证，也不证明结果来自声明的中转 route。 | 更看重可复现审计、能够保全冻结证据，且愿意承担重算与存储成本时。 | `未选择` |

**用户决策（2026-12-12）**：选择 A。permit A 与 receipt A 是两个独立选择。当前 v3 loader 严格检查 JSON 字段集合、版本、receipt/report schema、SHA-256 格式、UTC 有效期，以及 provider/endpoint/protocol/model/profile/grants/policy 与当前 binding 的一致性；production issuer 对 run、bundle、approval、policy、active profile/grants 和 route receipt 缺失或不匹配时，在写入 intent 前拒绝。

**信任边界**：A 不使用签名密钥。能改本地 receipt 的用户或同用户进程也能重写其中资格结论和摘要；严格重验不证明签发者身份，不重算报告结果，也不提供旧状态回滚保护。选择 A 表示接受该本地信任边界；此决策不扩大 S2 permit A 已定义的进程崩溃威胁范围。

**当前状态**：`api_route_qualification.py` 定义 receipt v3 loader 和 route-bound report v3 aggregate builder/strict JSON validator；report/receipt 均绑定 whole-packet independence audit digest，S3 development report 被拒绝。route-bound caller、packet v3 API generator/context contract 与 held-out scorer 已实现。此前单 unit packet v2 live smoke 不是当前 packet v3 context 合同的验证，也不是 held-out 证据。正式 held-out 数据、AI-blind key/reviewer results、route-specific frozen config 与 qualification 尚未完成。Production issuer 尚无 workflow 调用点；内容、reviewer、qualification 和 publication gates 继续 fail-closed。测试 aggregate counts 是 synthetic/loopback 数据，不构成 route evidence。

  | 选项 | 机制 | 优点 / 代价 | 状态 |
  | --- | --- | --- | --- |
| A：进程内短期 permit | 从 verified run/bundle、有效审批、当前 route/grants 和单次显式确认生成；按精确请求摘要逐次消费，permit 对象仅驻留内存且随进程退出失效。持久化 pre-send intent，恢复时将未决 intent 视为 `sent_unknown` 并拒绝自动重发。 | 不增加签名密钥或独立 permit 账本；需覆盖所有 Provider 发送入口、维护未知请求状态。按用户确认，普通进程崩溃属于威胁范围，旧本地状态回滚不属于威胁范围。 | `已选择；permit 核心部分实现` |
| B：持久化单次回执 | 将 permit 写入本地受限状态目录，绑定 run/bundle/policy/profile/route/grants/payload，带签名并以原子状态转移消费。 | 跨进程恢复和审计较好；需新增签名密钥保管、并发消费及未知结果恢复协议。本地账本回滚与同用户进程访问仍需界定或另行防护。 | `未选择` |
  | C：仅用现有 grants 与 CLI 确认 | 不新增 permit receipt，由现有 per-route policy 与流程级确认负责放行。 | 改动最小；不能兑现已批准方向中的 payload 绑定、变更失效和单次防重放要求。 | `不推荐` |

用户已选择 A，并明确旧本地状态回滚不在威胁范围；因此实现不宣称具备 rollback resistance。C 不满足已批准的 payload 绑定与单次防重放方向。不论 permit 方案如何，S1 route 状态核实、当前类别 grants 校验和 route-specific API L2 qualification 都是 production gate 的独立前置；合成 development 评测应使用单独、仅限合成数据的调用范围，不得借此打开真实作品流量。工作流 permit 签发接线完成前现有生产内容 gate 保持 fail-closed。

### 2026-12-10 S2 permit feasibility audit

- `已验证（源码）` `credential_store.py` delegates to Windows Credential Manager or Linux Secret Service. `api_pool_store.py` stores non-secret credential references and verifies credentials against the current API profile digest. Neither module implements permit signatures, key rotation, or one-time consumption.
- `已验证（本机）` Python `hmac`, `hashlib`, and `sqlite3` are available in the project venv; no third-party cryptography package is declared in `requirements.txt`. Their availability does not select an algorithm or authorize a new key.
- `已验证（源码）` `pipeline.py` rejects its structured request payload before API-key resolution. The HTTPX request hook separately sees the outgoing URL and exact body. `api_protocol_client.py` sends through `aiohttp` and has an independent retry loop. A transport-hook-only implementation would therefore be incomplete; the permit contract must cover both paths and account for SDK retries.
- `已验证（源码）` Provider sending, API L2 qualification, and local publication each have separate fail-closed checks. A Provider-send permit cannot bypass route qualification or publication checks.
- `B 方案候选实现` Use a permit-specific signing secret stored through the OS credential-store interface, separate from Provider API keys. Bind each receipt to run/bundle identity, approval digest, policy and profile digests, exact route, granted categories, serialized request-body digest, nonce, and expiry. Atomically mark it consumed before network I/O; an unknown result stays consumed, and retries/fallback require distinct permits.
- `B 方案待核实风险` The current credential-store interface protects key storage through the OS service, but does not protect against malicious code running as the same user. A local consumption database also needs a rollback threat decision: restoring an older database could restore an unconsumed permit. Signature validation alone does not prevent this.
- `审计快照状态` 形成 feasibility audit 时 S2 permit 尚未选择；用户随后选择 A。此前的 B 选择 API L2 taxonomy，不是 permit。该审计不改变已批准的 API Pool category grants 或 production fail-closed gates。

### 2026-12-11 S2 permit A implementation

- `已实现（permit 核心）` `api_outbound_permit.py` 提供不可变 request binding、进程内一次性 permit、ContextVar transport context 和 create-only intent ledger。binding 覆盖 run、bundle、approval、policy/profile、Provider/endpoint/protocol/model、grant categories、operation、精确 body digest 和 expiry。
- `已实现（durable intent）` 签发前以稳定 intent ID 原子创建 `sent_unknown` 记录并 flush/fsync；记录仅存摘要与枚举元数据，不存正文或 permit。已存在、无法创建或无法 flush 的 intent 都拒绝签发。进程重启后同一 intent 拒绝自动重发。
- `已验证（合成测试）` 定向 permit/gate/API protocol 测试覆盖缺许可、payload/route/grant/expiry 变化、重复 intent、同 permit 并发仅一次消费、重试拒绝及子进程退出后的恢复拒绝。无真实 Provider 请求。
- `未完成` workflow 尚无 permit 签发调用点；生产内容预检、API L2 qualification、发布门禁独立 fail-closed。route-specific qualification、run/approval/grant 验证与各 workflow 的 permit 生命周期尚未接通。
- `威胁边界` 普通进程崩溃需防止未知请求自动重发；按用户明确选择，恢复旧本地状态导致 intent marker 回滚不纳入威胁范围。该设计不宣称抵抗本地账本回滚。

### 2026-12-11 logical-call ID 接线

- `已实现` 翻译 pipeline 为 annotation、translation、每次 proofreading/reflection 与 polishing 生成稳定 ID；`UnifiedAgent.call()` 在 primary/fallback 生命周期中绑定同一 ID。共享 permit consumer 要求活动 ID 与 permit intent 一致。
- `已验证` 五模块合成定向回归 263 项通过，覆盖缺失/错误绑定拒绝、intent 重放、线程与 8 进程 permit 竞签、单次消费、adapter retry、fallback 复用已消费 intent 时拒绝、普通进程退出后的恢复拒绝，以及 local-bundle 显式新 run ID 拒绝和跨进程重叠 reservation。完整命令见[开发记录](../development.md#2026-12-11-local-bundle-run-reservation)。
- `未完成` 当前只有翻译 call-site identity；production workflow 仍无 `issue_api_outbound_permit()` 调用点，离线 API L2 evaluator 也没有 Provider reviewer sender。verified run、approval、当前 grants/profile 和 route qualification 的生产 issuer 必须先建立并保持 fail-closed。Provider、reviewer、qualification 与 publication 门禁仍关闭。
- `范围` 未调用真实 Provider、未运行本地 AI；本地账本回滚仍在已选威胁范围之外。

## 2026-12-09 本地 AI 安全分类与 L2 reviewer（已由 API-only 路线取代）

- `历史决策` 负责人于 2026-12-09 曾批准本地 AI 分类及隔离 AI L2 设计；当时设计稿与验证条件见[历史设计稿](../superpowers/specs/2026-12-09-local-ai-content-safety-and-l2-review-design.md)。
- `已被取代` 后续负责人明确改为 API 调用、不使用本地 AI。因此本节的本地分类器、本地推理运行时及本地 L2 不再是当前实施目标；旧设计保留为决策历史，不构成 API 内容外发授权。
- `仍有效的实现事实` Provider 传输、发送前与本地发布入口已有 fail-closed 拒绝检查；API L2 entry 当前按 route qualification 语义拒绝未合格 reviewer。发送 permit 和生产 reviewer/发布路径的 API 接入尚未完成，生产内容仍不能处理或发布。
- `当前 API 前置` 采用 API reviewer 前，须完成本机中转 endpoint/protocol 配置与连通性核验、S2 permit workflow 接线及 S3 API reviewer qualification 与生产门禁隔离。TCP/TLS 已验证；单次合成 capability 请求仅 JOJO reviewer 获得结构有效响应，JYQF adjudicator 尚未获得协议有效响应。qualification 绑定本机配置的中转 endpoint、protocol、model alias 和 profile digest；不声称核验中转服务内部上游。现有 API Pool categories 已获用户授权，不增加类别；资格未完成前不得签发 `ai_l2_pass`。

## 2026-11-20 用户确认的自动化方向

- 试点审批覆盖全书当前 88 话；这是范围选择，不代表审批已完成。
- 目标是 AI 审核通过后自动发布。`scripts/review_translation_candidate.py` 提供单轮双次终审；`scripts/run_ai_translation_workflow.py` 进一步显式运行有限的审核/返工/复审/发布循环。策略、来源、候选、报告和路由摘要均绑定；返工只修改 blocking findings 指向的段落，候选与内容无关 sidecar 均 create-only。通过后复用既有发布门禁。该路径只经合成验证；模型自报检查及定向修改均不证明语义正确，真实质量与责任边界仍需验收。
- 自动返工默认 2 次，用户可配置；耗尽后暂停并展示各次返工理由，允许用户增加次数并从断点继续。用户可选择保留当前成果并继续：这是用户主动判定该成果可通过并允许写入正式 `熟肉`，后续不再因同类情况暂停。2026-11-20 已实现当前候选的独立人工 `approve_current` 仲裁回执，以及只增不减的预算扩展和候选版本续接；人工放行与失败 verdict 分开记录，仍须完成绑定候选的 schema v3 人工 checklist。schema v2 决策可显式记录分阶段 `issue_codes_by_stage`；可选的内容寻址策略登记表将新决策升级为 schema v3，并验证 code 定义、允许阶段和策略摘要。旧 v1/v2 可读；不提供策略文件时仍保留不校验语义的 v2 兼容路径。尚无项目默认质量 taxonomy 或跨话目豁免；重复 code 不会自动放行或跳过人工暂停。
- 用户定义的质量审核方向：AI 连续两次认为成果无法再优化或继续优化的边际效益显著降低时，可基本认为通过；审核标准应自我调节以减少人工兜底。当前将同一不可变候选的两次评估、各自 `none`/`low` 优化潜力作为定性收敛代理，不计算实际边际收益或动态调整阈值；需兼顾既定“信 > 达 > 雅”原则。该代理是当前代码行为，但不证明译文忠实、知识正确或评估独立。
- 配置入口要求支持多个 API，并解释职责与最低条件；API 池及系统凭据存储见[模型与 API 配置方案](../history/2026-12-07-pre-refactor/model-provider-configuration-plan.md#2026-11-20-api-池配置)。
- 用户同意 AI 模型在履行职能时接收所需数据，并要求细化职责、在统一向导配置独立嵌入端点/模型/Key 和逐 Provider 授权；包括 Gemini 嵌入在其职责内所需的原文片段。向导应展示实际接收方与类别并按职责范围设置，不将用户授权当作服务商内容政策许可，也不扩展为 Notion 等非 AI 服务授权。现有运行时默认拒绝及当前实际配置行为未因本决定自动改变。详见[职责细分与统一嵌入规划](../history/2026-12-07-pre-refactor/model-provider-configuration-plan.md#2026-11-20-职责细分与统一嵌入规划)。
- 用户授权 AI 自主完成其能够完成的审批事项；此为工作方式决定，不等于已有 88 话审批完成或审核结果必然正确。现有审核回执、来源和质量门禁仍按实际实现执行，自动审核能力须另行实现和验证。

## 已确认约束

| ID | 决策/约束 | 状态 | 来源 |
| --- | --- | --- | --- |
| C-01 | 当前交付重点为日语轻小说译为中文 | 已确认 | 项目目标与当前仓库源码 |
| C-02 | 翻译质量按“信 > 达 > 雅”排序 | 已确认原则 | 用户项目要求 |
| C-03 | 工作流应模块化；通用多语言/文本类型是长期目标 | 已确认目标；实现未完成 | 用户项目要求 |
| C-04 | 知识写入需要治理，避免未经审核信息污染正式参考库 | 已确认原则；流程未实现 | 用户项目要求 |
| C-05 | Provider 明确返回内容拦截时停止该请求；连接/超时、408/429 和 5xx 仅在显式启用时可回退；鉴权、请求/schema 错误不回退；不通过关闭 Provider 安全设置绕过拦截 | 当前源码与回归测试确认；真实 Provider 行为未验证 | `pipeline.py`、`tests/test_pipeline_contracts.py`、`tests/test_e2e.py` |
| C-06 | 外部 Provider 对书籍数据默认拒绝；只有按 Provider 和数据类别配置授权后才可发送所需类别；本地 loopback 与测试 mock 不视为外发 | 代码默认 allowlist 为空，当前实际运行时配置本轮未核验；用户 2026-11-20 同意 AI 模型履行职责所需数据授权，真实端点未验证 | `utils.py`、`pipeline.py`、`rag_engine.py`、`scripts/align_chapters.py`、测试 |

## 决策方向与待确认事项

以下表格保留 2026-11-14 起的决策和实现快照；`计划` 表示目标而非实现完成。用户 2026-11-20 关于 AI 职责所需数据的进一步授权以上方记录为准，历史快照不推翻该决定；实际运行时配置与服务商政策仍须分别核实。

2026-11-15 静态复核起点为 `d7e2afd`；代码现状基线推进到任务提交 `c6f7176`。本索引保留用户已确认的作品授权及各项方向，具体接收方/数据类别、第一话映射和平台访问方式的证据仍按各条独立核定。本次未读取凭据、调用真实服务或验证实际凭据配置。

| ID | 问题 | 状态 | 当前行为/建议及所需输入 | 决策影响 |
| --- | --- | --- | --- | --- |
| D-01 | TM 和知识的风险分层审核 | 计划 | 专门审核 AI 审核并制定升级规则；术语候选先审核，高风险人物/剧情事实逐条批准，低风险 TM 经门禁和抽查；规则、抽样与效果待设计验证 | 知识治理和翻译吞吐 |
| D-02 | Provider 数据类别逐项授权 | 部分实现 | 用户 2026-11-20 同意 AI 模型履行职责所需数据，包括嵌入所需原文；向导须展示接收方与类别。当前标注/初译上下文含 TM 原译对，故 runtime/preflight 声明 `source_text`、`translation_text`、`book_knowledge`；schema v14 按此要求最低 grant。v1–v13 仍按旧授权读取，不静默添加类别；缺少 grant 的请求在取 Key 前拒绝。`PROVIDER_DATA_POLICY` 代码默认仍为空，非 AI 服务不因该决定自动获授权；详见[统一配置方案](../history/2026-12-07-pre-refactor/model-provider-configuration-plan.md#2026-11-20-职责细分与统一嵌入规划) | 数据外发与真实验收 |
| D-03 | 主要 Provider 方向 | 部分实现 | 用户指定 JOJO Code 的 `gpt-6-Luna` 为主、JYQF AI 的 `deepseek-v4.1-flash` 为备用，代码已增加显式路由别名、独立 Key/URL 配置及可选的 JOJO→JYQF 回退；调用 ID、接入、账户与可用性未验证，不推断 Sakura 已卸载或永久不支持 | 初译接口与部署说明 |
| D-04 | 交互与部署范围 | 计划 | 先稳定配置契约与 CLI/JSON 诊断；桌面、Web、队列和云部署暂不预选 | 产品架构、成本和运维范围 |
| D-05 | 书籍知识 schema、兼容和审核责任 | 计划 | 专门审核 AI 负责审核及制定升级规则；schema、兼容、风险阈值和效果验证待设计 | 知识迁移与访问控制 |
| D-06 | Provider 拦截或章节失败的恢复 | 计划 | 增加显式续跑/恢复并保留失败状态，不绕过内容拦截；当前 CLI 仍在错误处停止 | 失败状态与任务恢复 |
| D-07 | Gemini embedding 模型 ID 是否应使用 `gemini-embedding-2` 或历史需求中的 `text-embedding-004` | 未验证 | 当前代码使用 `gemini-embedding-2`；真实端点验收前需要核实账号与模型兼容性 | 向量兼容性与既有 TM |
| D-08 | 模型配置产品入口 | 计划 | 先稳定配置契约和 CLI/JSON 诊断；后续 UI 视需求决定，见[模型与 API 配置方案](../model-provider-configuration-plan.md) | 配置体验与维护成本 |
| D-09 | JOJO 到 JYQF 的跨 Provider 回退 | 部分实现 | 默认关闭；显式设置 `ENABLE_JYQF_FALLBACK=true` 后，仅 JOJO 路由的阶段可在连接错误、HTTP 408/429/5xx 时调用固定模型 `deepseek-v4.1-flash`。备用客户端关闭 SDK 自动重试（`max_retries=0`）。回退前及请求时均检查 JYQF 对同一阶段数据类别的授权；Gemini 预检只覆盖运行时可达 Gemini 的阶段。鉴权、请求/schema 错误和内容拦截不回退。JYQF 失败后停止，不级联到 Gemini。每个主请求最多触发一次备用请求；可能产生重复计费，真实渠道行为仍未验证 | 数据外发与计费 |
| D-10 | `CODING_PLAN_BASE_URL`/`CODING_PLAN_API_KEY` | 计划 | 暂不作为独立 Provider 支持，保留现有未接入配置；不改变当前路由 | 配置兼容性 |
| D-11 | 译文已落盘但 TM 写入失败时的恢复 | 部分实现 | `chapter_transaction.py` 先排他创建逐章日志，再写输出和原子更新 TM；重跑时核验映射、哈希、门禁、输出及 TM 基线后恢复。冲突时停止且保留日志供人工处理。日志含本地明文译文（上限 64 MiB）；支持单写入者的进程中断恢复，不保证多进程并发、断电持久性、日志认证或自动冲突合并 | 一致性与恢复责任 |
| D-12 | 真实书籍章节映射 | 部分实现 | 用户提供第 1 话 URL，表示本地没有原文和译文，期望系统先采集后翻译；获取后人工核定路径与新 TM 键，再扩展完整清单，同名旧文件计划归档后人工判定 | 漏译、覆盖和来源路径 |
| D-13 | 首个采集平台及许可 | 部分实现 | 首个候选为 Kakuyomu；用户于 2026-11-14、2026-11-15 明确确认指定作品已获授权，并明确表示无需再向平台请求澄清，要求按普通公开作品页发现目录、再访问普通 episode URL。2026-11-15 已发现并归档主页声明的 88/88 公开话目；运行时检查 robots，不登录、不访问 `/read`。平台条款观察继续作为风险记录，不表述为平台背书或法律结论，也不再作为本试点的官方答复前置门槛；公开目录不含草稿/私有话，Provider/Notion 边界仍分别按 D-02/D-14 核定；见[专题方案](../source-ingestion-and-publication-plan.md#kakuyomu-live-access-review-and-user-decision-2026-11-15) | 来源采集范围与访问规则 |
| D-14 | Notion 备份与受控双向同步 | 计划 | 默认关闭；用户显式启用后默认自动备份，也可选手动。默认纳入完整正式产物，排除草稿/缓存/日志/凭据；Notion 更改须用户逐批批准后导入。冲突先将远端版本保存为本地历史，再对比并三方合并非重叠更改；重叠/不确定冲突暂停，合并后的本地版本再推回 Notion。复用 `Light-Novel-Bookcase`，另建“轻小说索引”。这是产品方案，不代表当前 Notion OAuth、页面权限或数据同步已配置；详细结构与验收见[专题方案](../source-ingestion-and-publication-plan.md#notion-作为备份副本) | 备份覆盖、用户控制、双向冲突与恢复 |
| D-15 | EPUB 目标与授权 | 计划 | 首批目标为 Calibre 阅读器、Apple Books、Thorium Reader；当前个人阅读，未来可能在小众论坛交流，版本/设备及分发权利仍待核实 | 兼容性与权利 |
| D-16 | 原始、规范化、译文与远端副本生命周期 | 计划 | 保留至用户显式删除；Notion 删除可提出本地删除请求，逐次显式确认并记录目标、结果和失败；保留义务待核实 | 追溯、恢复与删除责任 |
| D-17 | 试点原文的 AI/人类双版本、翻译输入与路径 | 部分实现 | 两版都从采集器产出的同一完整可见原文版本独立清洗；AI 版以识别效率为目标，人读版以阅读呈现为目标。翻译系统默认直接从 `RAWs_AI` 读取 AI 清洗正文：Kakuyomu 编排器和通用 `pipeline.py --project` 均核验 catalog 摘要与 episode 全覆盖、索引/清单、镜像字节哈希和归档 lineage 元数据；`source_input_file`/`source_sha256` 指定实际镜像输入，`raw_file`/`source_version_id` 只作归档溯源。运行时不打开归档章节正文，失败时不回退到归档正文或人读版；归档实字节由显式来源/双版本 validator 核验。`SourceArchive` 仅存来源/派生版本、manifest、采集状态和不可变校验快照；计划与审批流程文件分别存项目 `Workflow/Plans`、`Workflow/Approvals`。AI 版位于 `projects/祝福のネトラレラ/RAWs_AI`，本书人读版使用用户指定外部 `生肉`，译文使用同书外部 `熟肉`；本地忽略的项目 `workflow_paths.json` 仅覆盖输出根，不能覆盖 AI 输入映射。显式 JSON 输入配置仍由调用者负责。细则、profile 和验收边界见[专题方案](../source-ingestion-and-publication-plan.md#2026-11-17-双版本清洗实施)及[开发与验证](../history/2026-12-07-pre-refactor/development.md#2026-11-17-raws-ai-作为默认翻译输入) | 来源一致性、内容保真和阅读呈现 |

| D-18 | 默认项目翻译的术语表来源审核 | 部分实现 | 默认 `pipeline.py --project` 固定读取 `Knowledge/Glossary_reviewed.json`，并在 RAG 初始化时核对 bundle schema、批准词条和来源版本；缺失、旧式、损坏或过期时失败关闭。显式 JSON 配置仍由调用者选择兼容术语表。该门禁避免默认项目流程把无审核状态/来源 lineage 的 `Glossary.json` 当作已批准知识；它不认证审核者身份或术语语义。见[知识治理](../knowledge-governance.md)及[开发与验证](../history/2026-12-07-pre-refactor/development.md#2026-11-17-项目模式已审核术语表门禁) | 未审核或过期术语进入正式检索 |
| D-19 | R18 内容暴露与模型来源资格策略 | 用户已确认策略方向；实现计划 | 任务内容暴露度与复杂度分开判断；R18 高暴露请求只能使用显式标记为 `overseas` 的模型，国内模型标记为高审查、海外为低审查；低暴露任务可使用任一来源。资格按模型生产方/来源判断，不按中转渠道或 endpoint 地域判断；来源未知的模型不得用于高暴露任务。标签是用户指定的保守路由假设，不是拒答率实测。用户另确认所选渠道可信、传输安全，作为运行前提；实际 endpoint/TLS/网络路径未由本轮独立核验。详见[联合路由计划](../history/2026-12-07-pre-refactor/model-provider-configuration-plan.md#2026-11-22-r18-暴露度与复杂度联合路由计划) | R18 内容外发资格与回退边界 |
| D-20 | 双模型职责与 Google 专用能力配置方向 | 部分实现 | Gemini Embedding 2 与 Decision 1 已有独立 adapter、API pool binding 和向导管理；Embedding binding 可在已保存 API 池中配置/轮换/停用，停用不影响 Decision 或普通生成 route。Decision 1 当前使用 Google AI Studio Gemini API，对 reviewed TM 候选分别评估相关性/译文忠实度，再按保守门槛重排。真实端点、效果与费用仍未验证；Vertex/Google Cloud adapter、知识 triage、译文 rubric 分流及常规/复杂双模型职责仍按评测路线推进。详见[当前 Google 能力状态](../history/2026-12-07-pre-refactor/model-provider-configuration-plan.md#2026-11-25-gemini-decision-1-与-embedding-2-接入状态) | 职责粒度、成本控制、专用接口适用范围 |

截至 2026-11-14，D-12 的建议方案已有通用实现：显式 JSON `CHAPTER_MAP` 逐项记录原文相对路径、译文相对路径和 TM 键，各命令共用且不自动猜测对应关系。用户已选择缺译文与同名旧文件的处理方向；第 1 话的实际配对、旧文件状态和 TM 键仍需人工核验，归档尚未实施。

原文采集、规范化、Notion 和 EPUB 的状态与 I0–I6 工作包见[专题方案](../source-ingestion-and-publication-plan.md)。方向已选不代表来源可访问性、Notion 外发或字体许可已批准。

价格与配额清单、暂定阶段模型分配及其证据等级见[模型与 API 配置方案](../model-provider-configuration-plan.md)。其中候选配置不是已确认决策或质量排名；需按本索引的决策记录规则，在有账户和样本证据后再决定默认模型。

2026-11-14 用户选择 M6 按职责分别制定质量门槛；具体门槛、预算与默认模型仍待获准样本评测。阶段 4 暂缓第二场景，继续聚焦日译中轻小说，长期通用化目标保留。以上选择的替代方案包括统一评分或立即扩展第二场景；选择分职责和暂缓有助于先验证当前场景质量，不构成实测结果。

## 当前分支实现选择（待人类验收）

| ID | 实现选择 | 状态 | 理由与限制 |
| --- | --- | --- | --- |
| I-01 | Kakuyomu 编排入口正式翻译前，要求人工检查当前章节映射并提交绑定计划摘要的本地审批回执；来源版本或映射变化后必须重新批准 | 部分实现 | 避免未经核对的章节、译文路径或 TM 键进入该入口的 Provider 流程。回执为可编辑、未签名的本地 JSON；审核者标签未认证，不构成身份或质量证明。该门禁未覆盖直接调用通用 `TranslationPipeline` 的其他路径。是否需要签名、身份认证或审批撤销能力，须在真实 Provider 试用前由人类验收决定。实现与验证见[翻译计划审批门禁](../history/2026-12-07-pre-refactor/development.md#2026-11-16-翻译计划审批门禁pr-62-已合并)。 |
| I-02 | Kakuyomu 目录更新采用保留旧快照的纯追加续采：只接受旧话及已有章节映射保持前缀不变、目录尾部新增话目的新快照；用新 catalog/checkpoint 继承已验证的 raw 版本，只请求新增话 | 部分实现 | 合成测试覆盖完整基线校验、旧话/章节变化拒绝、只抓新增 URL、暂停后续传及不覆盖旧 checkpoint。2026-11-17 真实复查无变化场景，发现/复用 88 话、追加 0；没有新增话正文请求，因此新增话 fetch 仍未 live 验证。纯追加模式本身不检测目录未变时的正文修订；显式刷新另见 I-03。见[开发与验证](../history/2026-12-07-pre-refactor/development.md#2026-11-17-kakuyomu-追加无变化复查与-ai-默认输入)。 |
| I-03 | Kakuyomu 正文刷新须由操作者显式发起，绑定完整基线 catalog/checkpoint/manifest 与新 checkpoint；仅在目录完全一致时逐话重取，按内容哈希复用或追加不可变 raw 版本 | 部分实现 | 合成测试覆盖不变/变化正文、版本历史保留、目录兼容性、暂停续传和基线不覆盖。2026-11-16 真实全量刷新 88/88 话、正文 hash 均未变化；刷新报告提示下游复核但不传播过期状态。见[开发与验证](../history/2026-12-07-pre-refactor/development.md#2026-11-16-kakuyomu-显式正文全量刷新)。 |
| I-04 | 默认 TM 检索只读取来源核验过的显式审核快照；未配置快照时不检索 TM 候选；`ALLOW_UNREVIEWED_TM=true` 仅作为显式兼容覆盖，审核快照优先 | 部分实现 | 候选仍写入完整可写 TM；没有审核 AI、审核者认证、风险分层/抽查或旧 TM 自动批准。无快照时跳过查询 embedding。实现与验证见[TM 默认审核门禁](../history/2026-12-07-pre-refactor/development.md#2026-11-16-tm-默认审核门禁)。 |
| I-05 | 首个 Kakuyomu 试点在第 1 话正式翻译前先预读全书并整理术语、人物、世界观与叙述视角/第一人称习惯候选；正式编排须先有来源与当前章节映射相符的 approved 全书概要 | 部分实现 | `scripts/auto_extract_knowledge.py --full-book` 按显式字符上限及本地 tokenizer/context/output/safety/message 参数将全部配置章节按段落分批处理，并对批次候选进行 token-budgeted 分层综合；provenance 记录段落覆盖、候选 lineage 与证据。Kakuyomu 编排入口在创建翻译管线前校验已审核全书概要 bundle 的覆盖及有序文件名/来源版本。该门禁不约束直接调用通用 `TranslationPipeline`。配置章节集与公开目录的一致性仍须人工/工作流核对；tokenizer/template、真实端点容量、候选语义和回执身份可信度未验收。见[全书跨批候选综合](../history/2026-12-07-pre-refactor/development.md#2026-11-18-全书跨批候选综合)。 |

## 历史需求差异

- [`ORIGINAL_REQUEST.md`](../../ORIGINAL_REQUEST.md) 记录 2026-06-08 的原始需求，要求在 Provider 拦截时切换 Gemini 并设置 `BLOCK_NONE`。现行源码和测试把内容拦截作为终止状态；本次自检移除了明确放宽安全类别的 Gemini 设置，并将任务指令改为要求遵守服务适用政策。历史条目不视为当前行为或待实施任务。
- 原始需求指定 `text-embedding-004`，当前 RAG 和对齐代码请求 `gemini-embedding-2`。真实端点不可达，尚无证据确认哪一模型 ID 可用于当前账号或数据集。

## 记录规则

- 新决策使用 `D-NN`；决策完成后记录日期、决定、理由、影响和替代方案，并链接相关实现/测试。
- 用户目标、源码默认值和 Agent 建议属于不同证据类型，不得混写为决策。
- 被替代决策保留记录并标记 `已废弃`，注明替代 ID；不静默删除历史。

## 历史文档

- `PROJECT.md`、`DEVELOPMENT_PLAN.md`、`TEST_INFRA.md`、`TEST_READY.md` 是先前规划/测试阶段记录；它们的状态声明不作为当前实现证据。当前事实以[项目现状](../project-status.md)和[开发与验证](../development.md)为准。
