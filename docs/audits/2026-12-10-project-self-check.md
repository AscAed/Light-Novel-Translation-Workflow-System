# 2026-12-10 项目自检

> 当前状态说明：本报告记录的是其审计基线上的决策快照。之后用户已批准沿用现有 API Pool grants 的类别范围、由 AI adjudicate taxonomy/labels/阈值与质量验收，并批准 API-only 发送和 reviewer gate 方向；taxonomy v1 与 development scorer 随后已实现。类别授权不证明具体 route、接收方或上游可用。后续状态以[决策记录](../decisions/README.md)、[项目现状](../project-status.md)及[当前交接](../../.ai/HANDOFF.md)为准。

## 基线与范围

- Checkout：`codex/translation-workflow-audit-20261117`，HEAD `dfedf765a260e9e43727d91c444668989cd169fd`。开始时相对本地远端跟踪引用领先 5 个提交；未 fetch，故不代表远端当前状态。
- 工作区开始时有 26 个已修改跟踪文件和 12 个未跟踪路径。按本任务授权完整审阅并保留；不清理忽略目录或项目数据。
- 读取三段引用 chat、当前 chat 的批准记录、项目 `AGENTS.md`、恢复与工具规则、当前源码、CI/依赖配置、维护计划及活动文档。旧 chat 仅作为决策时间线；以当前源码和仓库配置判断实现状态。
- 检查 Python CLI 入口、API probe/profile 诊断、local bundle 续跑、API L2 离线 evaluator、fail-closed 请求/发布路径、依赖、CI、部署清单、文档入口和现有差异。
- 未读取 `.env`、API profile/凭据、作品正文/译文或 reviewer-only 材料；未调用 Provider、运行本地模型、发布或部署。

## 决策与证据

- API-only 是当前路线；此前本地 AI 分类与 AI-first L2 设计于 2026-12-09 获批，之后被 API-only 决策取代。批准记录保留为历史事实，不能视为 API 发送许可或 API reviewer 集成批准。
- API L2 finding taxonomy 方案 B 已选择，但具体 code、severity、stage/check mapping、rubric、development 标签审核和资格门槛仍待质量负责人确认；开发评分器明确禁止资格声明。
- PR #71 已于 2026-12-07T16:29:20Z 合并。现有 review 记录没有正式 `APPROVED` 审批，GitHub 曾拒绝作者自批；合并后无法补录审批，本任务不创建重复 PR。
- 仓库是本地 Python CLI。CI workflow 配置 Windows/Ubuntu 与 Python 3.14；未发现应用打包或生产部署配置。`requirements.txt` 没有 lock 文件，多个依赖未限定版本。本轮没有兼容性故障证据支持升级或删除依赖。

## 发现与修复

| 发现 | 影响 | 处理 |
| --- | --- | --- |
| API L2 evaluator 的 JSON loader 接受 `NaN`、`Infinity` 和解析为无穷大的指数浮点数。 | 非标准/溢出输入可绕过 JSON 数据边界，并在结果序列化时触发未归类的 `ValueError`。 | loader 增加有限浮点解析与非标准常量拒绝；直接调用评分器时，结果 JSON 序列化错误也统一包装为 `ApiL2EvaluationError`。 |
| 已保存 API route 的固定探针在用户确认前只显示 slot、model 和 protocol。 | 操作者不能从确认提示核对脱敏后的目标主机。 | 提示增加 `_api_endpoint_label` 输出的 scheme/host/port；不显示路径、查询或凭据。 |
| `.ai/HANDOFF.md` 顶部仍把旧工作区数量作为当前快照；README、项目状态未指向本次自检。 | 恢复时容易把历史数量和路线误认为当前事实。 | 新增 2026-12-10 快照、审计入口与验证边界；保留并标明旧记录的历史属性。 |

复核 local bundle 受限续跑、API probe 的固定请求构造、route/profile 摘要绑定和 fail-closed 路径时，未发现本轮可以在不运行测试、不触碰私有数据或真实服务的条件下确认的其他修复项。该判断只覆盖上述源码和配置范围。

`scripts/evaluate_local_safety.py` 及其合成夹具只有离线评估和历史文档引用，没有 Provider 或生产调用点。它们作为本地 AI 路线的历史离线证据保留，不属于当前 API 评测或运行路径。

## 环境与验证

- 按用户要求，本轮没有新增或运行测试，也没有连接外部服务。
- `git diff --check` 通过。
- 9 个受影响生产 Python 文件经 `py_compile` 通过；未编译或运行测试文件。
- `.venv\Scripts\python.exe -m pip check` 返回 `No broken requirements found.`；这只检查当前 Windows 虚拟环境的依赖元数据一致性。
- 20 份更新/新增 Markdown 检查 262 个相对链接目标，均存在。
- 未检查服务端账单/请求日志、GitHub 最新分支状态、真实 Provider、生产环境或作品级审批状态。
- `$HOME` 误用事件：当前 `C:\Users\AscAed\serena_config.yml` 与已记录临时夹具目录均不存在。早期元数据记录对“文件是否曾被命令创建”相互矛盾；本轮未读取或修改配置内容，没有已知备份可用于恢复，故不重建未知配置。

## 未解决事项

- JYQF 客户端超时的服务端执行状态和 usage 未对账；JOJO Responses 路径及实际 endpoint 接收方/上游未核实。不得据此重试或推断模型可用。
- 接收方、数据类别授权和合成评测请求许可仍待配置所有者确认；API-only 发送许可和正式 API L2 gate 尚未迁移，真实内容请求与发布继续 fail-closed。
- taxonomy/rubric、development seed labels、隔离 held-out 金标、API reviewer 资格、全书知识审核及目标阅读器质量验收均未完成。
- 无锁文件和未限定版本依赖使跨时间安装解析可能变化；本轮没有仅为锁定而改动依赖。
- 没有生产部署清单，因此无法核验线上部署、服务账户或生产运行状态。

## API-only 路线差距复核

> 历史快照：本节只反映 HEAD `d418ec7` 的只读审计状态，形成于用户随后批准 API Pool grants、AI adjudication 与 API-only production gate 方向之前。当前进展见文末“API L2 taxonomy 续办”。

`已验证` 本次文档复核以本地 HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e` 为源码基线，开始时工作树干净，相对本地远端跟踪引用领先 6 个提交；未 fetch。本节对照[路线图](../roadmap.md)、[开发与验证](../development.md)、[决策记录](../decisions/README.md)和当前源码；没有重跑测试、读取作品或凭据、调用 Provider、发布或部署。上文仍为此前 `dfedf765` 基线的历史自检。

| 环节 | 状态及依据 | 目标差距与原因 |
| --- | --- | --- |
| 来源与续跑 | `部分实现` local v2 的归档、bundle、审批、选话及受限续跑有结构和合成证据；Windows TTY 已在 mock 下确认执行。S4 验收见[本地来源方案](../local-source-bundle-plan.md#s4-受限续跑验收)。 | 原创样本的独立质量及真实 Provider 运行仍未验收；mock 成果不能证明真实翻译或授权。 |
| S1 API route | `部分实现` 固定合成探测中 JYQF 出现截断及客户端超时，JOJO Responses 返回 404，没有成功完整响应。 | 超时的服务端执行与 usage、JOJO 路径及实际上游/接收方待配置所有者核实；未知状态不自动重试。 |
| S2 发送许可 | `计划` API-only 为当前方向，现有发送/发布路径仍 fail-closed；正式审核入口仍调用本地 reviewer 资格拒绝函数。 | API-only 首次外发的审查、route/类别授权、最终 payload 绑定许可及正式 gate 迁移方案尚待决策与实施。预筛本身也可能外发内容，不能作为本地隐私屏障。 |
| S3 API L2 | `部分实现` development-only 评分器存在且固定 `qualification_claim_allowed=false`；taxonomy 版本化方向已选，草案尚待质量负责人核准。 | 当前没有合格 API reviewer；rubric、严重度、development 标签、独立 held-out 金标及阈值未完成，仓库可见的通用答案键不能充当隔离金标。 |
| S5/S6 试点与交付 | `计划` 真实试点仍未启动，目标包括已审核全书知识、分话翻译、质量评审与 EPUB/阅读器验收。 | 依赖 S1–S3、适用授权、bundle 绑定的知识审核、可用模型与 tokenizer；费用、配额及实际质量未知。 |
| 环境与部署 | `部分实现` 当前仓库有本地 Python CLI 与 Windows/Ubuntu CI 配置；最近自检的 Windows `pip check` 通过。 | 没有核实的产品安装包或线上部署；依赖未完全锁定，不能把一次本机检查推断为其他机器、CI 或生产可用。 |

### 方案与阶段依赖

当时的 API-only 发送与 L2 选项比较见[决策记录](../decisions/README.md#api-only-发送门禁与-l2-reviewer)；以下“推荐不是批准”和待决项只描述本节形成时的状态，已被文末的用户决策更新取代。

后续按[路线图 S0–S6](../roadmap.md#下一步小批次推进)小步推进：只读核对基线；核实 S1 route 和合成评测许可；完善 S2 内容许可设计与决策；先独立审核 S3 taxonomy/标签，再在授权和 route 可用后做 development 和隔离 held-out 评测；S4 既有合成成果按变更复验；满足全部前置后才进入 S5/S6。任一来源、route、授权或 payload 绑定不成立时保持拒绝；候选内容不得因为 API 预筛而在授权前发送。

金额预算上限按用户决定暂不设置，实际使用量和费用未知时如实记录，调用次数、token、授权及审批门禁继续适用。过去作品调用记录对账按用户要求不纳入；S1 这次固定合成探针的超时状态核对是避免不明状态重复请求的单独前置。

## API L2 taxonomy 续办

`已验证` 2026-12-10 在分支 `codex/translation-workflow-audit-20261117`、HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e` 上续办。续办开始前工作树已有 `.ai/memory/lessons.md`、`README.md`、本报告、`docs/project-status.md`、`docs/roadmap.md` 五个用户修改；均已保留并在必要位置增补。未提交、fetch、重置或清理。

### 用户决定与现状

- 用户决定使用现有 API Pool grants 作发送授权；taxonomy、development labels 与质量阈值由 AI adjudicate；API-only 生产发送与审核 gate 方向获批，AI 执行质量验收。
- `diagnose_api_pool()` secret-free 诊断读取 2 条当前 Provider grant 记录，均包含 `source_text`、`translation_text`、`book_knowledge`。该读取不碰凭据、不联网；本任务不扩展类别。
- JYQF 上次固定探针 timeout 的服务端执行/usage、JOJO Responses 实际 protocol/path、两条 route 的 upstream 仍为 `未知`。未重试。

### 实施

- 新增版本化 taxonomy v1，列明 10 个 finding codes、severity、stage/check 映射和边界规则；将旧 proposal 文档标为 superseded。
- `tests/fixtures/local_l2/development.answer-key.json` 改为 taxonomy-bound v2，记录 Codex AI 对六个 synthetic cases 的 findings、stage/check adjudication 与理由：一个 severe、两个 major、三个 clean。开发标签不是独立双语 gold。
- `api_l2_evaluation.py` 更新为 result v2/report v3；比较 finding recall、clean false-positive、stage/check verdict accuracy、弃权与缺失；旧标签、taxonomy mismatch 和 mapped verdict mismatch 均拒绝，qualification claim 永久关闭。
- 将正式 L2 拒绝入口由 local AI 命名切换为 API reviewer 语义；无 route-bound qualification/permit 时仍 fail-closed。同步更新决策、路线图、状态、AI 计划、工作区工具和交接文档。

### 验证

- `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_api_l2_evaluation tests.test_outbound_content_safety tests.test_pipeline_contracts -q`：214 项通过。
- `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_translation_review tests.test_translation_review_state -q`：127 项运行，126 项通过、1 项跳过、0 失败。
- `.venv\Scripts\python.exe -m unittest tests.test_api_l2_evaluation -q`：15 项通过。
- `py_compile` 覆盖 taxonomy/evaluator、安全 gate、review entry、CLI 和三份相关测试，通过；`scripts/evaluate_api_l2_synthetic.py --help` 仅开放 `development` split；`pip check` 报 `No broken requirements found.`；`git diff --check` 通过。
- 未调用 Provider/API、未运行本地模型、未读取作品正文或凭据、未发布/部署。

### 剩余项与恢复

- S1：先核实 JYQF timeout 服务端状态与 usage、JOJO protocol/path；不自动重试。
- S2：现有 per-route data grant checks 已存在；待实现 bundle/policy/route/payload 绑定的单次 permit，并贯穿所有 Provider/发布入口。
- S3：route 可用后运行 API development；随后建立 AI blind、API client 不可读的 held-out labels 与一次性 route-bound evaluation。当前报告只证明本地 parser/scorer 和 AI seed adjudication，不能证明 API reviewer 质量。
- 真实试点还需有效的 bundle-bound reviewed full-book knowledge、route-specific reviewer qualification、AI 质量验收和 EPUB/目标 reader 检查。
- 下一次恢复先运行 `git status --short --branch`，再从[路线图 S1/S2/S3](../roadmap.md#下一步小批次推进)继续；优先实现 S2 one-time permit 及拒绝/重放回归，不重做已完成的 taxonomy/seed work。

## 2026-12-10 API-only 决策续记

- 用户确认沿用 API Pool 现有 grants 的 `source_text`、`translation_text`、`book_knowledge` 类别；taxonomy、development/held-out labels、阈值与质量验收由 AI adjudicate；API-only 生产发送与审核 gate 方向获批。这里记录的是类别范围和架构方向，不声称某 route 已验证。
- 当前文档已同步 taxonomy v1、AI adjudication、质量验收角色与 route 技术未知。代码核对确认 per-route grant policy 已检查类别；生产 Provider、正式 review 和发布路径仍 fail-closed。
- S2 permit 的一次性签发/消费机制尚未确定。决策记录列出进程内短期 permit、持久化单次签名回执、沿用 grants+CLI 确认三种路径，并推荐 A；在用户选择前不迁移生产 gate。
- 本次文档更新后执行 Markdown 路径检查及 `git diff --check`；S3a、安全门禁与 review/pipeline 相关测试结果见本交接顶部快照。没有 API 请求或本地模型推理。
- 审计时下一步：当时等待 S2 permit 机制选择；用户随后于 2026-12-11 选择 A 并明确排除旧本地状态回滚威胁，permit 核心与拒绝/重放/并发/恢复验证状态见[后续开发记录](../development.md#2026-12-11-s2-permit-a-implementation-checkpoint)。本审计结论仍绑定原审计时的 HEAD/工作区，不代表后续状态。未提交，现有工作区改动全部保留。
