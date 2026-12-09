# 2026-12-09 项目自检

> **历史快照，部分决策已被后续决策取代。** 本文记录自检时的本地 AI 分类/L2 方案和当时待批状态。负责人随后选择 API-only；当前代码仍有本地 AI 专用 L2 gate，API gate 尚未迁移。本文中的本地 AI 实施建议不再是当前路线。

## 基线与范围

- 当前 checkout：`codex/translation-workflow-audit-20261117`，基线 HEAD `744d5dd`，与本地 `origin/codex/translation-workflow-audit-20261117` 一致。
- 检查开始时保留了工作区内 28 个已修改跟踪文件和 6 个未跟踪项目文件；本轮没有重置、清理或覆盖这些既有改动。
- 读取并对照三个引用 chat、项目 `AGENTS.md`、Serena 恢复 Skill、Claude-Mem 工作状态、CLI/翻译/知识/来源文档、依赖清单、CI 配置及对应入口代码。旧 chat 只作为历史决策线索。
- 范围包括 local v2 导入、edition/bundle、计划与审批、CLI 分流、runner、pipeline、对应测试及状态/路线文档；没有读取作品正文、译文、私有 profile 或凭据。
- 项目是本地 Python CLI。仓库 CI 配置 Windows/Ubuntu 与 Python 3.14；未发现应用安装包、容器或线上部署配置。CI 不证明生产部署能力。

## 发现与处理

| 发现 | 影响 | 处理与状态 |
| --- | --- | --- |
| 会话上下文引用的翻译计划文件若已删除，执行入口可能继续走通用翻译计划路径。 | 当前会话已绑定的来源/审批范围可能被隐式替换。 | 已改为明确拒绝并提示未启动 Provider；`tests/test_translator_cli.py` 增加缺失计划且不调用 runner 的回归。 |
| local bundle CLI 只接受 `ready_for_review`。一话已有目标译文后，重建计划会因 `translation_target_exists` 变为 `blocked`，CLI 因此不允许继续其他未完成话目。 | 分话运行无法经该入口续跑；通用 Kakuyomu runner 和 approval verifier 的目标冲突恢复规则没有接到此入口。 | 保留当前拒绝执行并记录限制。该路径会启动 Provider，暂不放宽，待安全架构与设计批准后再决定如何接通和验收。 |
| 全入口的本地语义安全拒绝门禁尚未实现。Provider 返回的内容拦截只能处理请求发出后的拒绝。 | 当前文档的“不发送真实内容”是操作约束，不是代码强制的外发边界；不能把它视作已实现的安全控制。 | 已在安全记录、项目现状、本地来源方案、路线图及交接中明确。安全架构 A/B 待负责人选择，之后仍需设计批准、实现和跨入口/重试/fallback 验收。未发起真实 Provider 请求。 |
| 依赖清单无锁文件，且没有安装包或部署配置。 | 跨时间安装解析可能变化；仓库证据不足以确认可部署运行环境。 | 未做无关的依赖升级或删除；保留现有依赖边界并记录部署未知。 |
| `.ai/PLAN.md` 使用了非规范状态词 `done`/`todo`。 | 阶段状态与仓库文档约定不一致。 | 已统一为项目规定的中文状态标签。 |
| 当前虚拟环境中的 `google-genai` 和 `openai` 低于 PyPI 当前索引版本。 | 本地环境与未锁定依赖的下一次安装可能使用不同 SDK 版本。 | `pip check` 与漏洞扫描通过；本轮不升级，因为没有已知兼容故障，SDK 更新后的真实 Provider 兼容性未验证。记录当前版本及索引版本于[开发与验证](../development.md#2026-12-09-项目自检续验)。 |

## 远端 PR

GitHub API 于本次自检期间返回 PR #71 `merged=true`、`state=closed`，合并时间为 `2026-12-07T16:29:20Z`，合并提交 `27967b790e5ef42fb7fa4dd22556b116249797df`。因此不需要对该 PR 再提交审批或执行合并。该合并早于本轮自检提交，本轮本地提交未推送到远端。

## 验证

- 缺失计划 CLI 回归：1 项通过；`pip check`、`run_translator.py --help`、全部变更 Python 文件编译和 `git diff --check` 通过。
- 单元测试：1,835 项，1,824 通过、11 跳过、0 失败，退出码 0。第一次全套执行出现 Gemini Decision loopback 连接重置；单项和全量复跑均通过，首轮错误未复现。
- loopback E2E：8 项通过，退出码 0；请求由本地 mock server 响应。
- `pip-audit` 当前 `.venv`：未发现已知漏洞。18 份变更 Markdown 的 227 个相对链接目标无缺失。
- SDK 版本检查经本机 Clash 代理访问 PyPI：`google-genai` 3.7.0 / 索引 3.8.0，`openai` 3.50.0 / 索引 3.66.0；本轮没有升级。

完整命令和限制见[开发与验证](../development.md#2026-12-09-项目自检续验)。loopback/mock 结果不是真实 Provider 验收。

## 未解决与边界

- 真实内容事前安全架构待负责人选择；选择后需另行批准设计。现有代码还没有全入口拒绝门禁。
- local bundle 对已发布目标后的其余话目续跑尚未接通。
- L2 仍需未看过 reviewer-only 参考的日中评审和目标阅读器显示验收。
- Provider 接收方、数据类别授权效力、凭据、模型映射、费用/额度及真实译文质量未验证；本轮未调用 Provider。
- 没有发现可验证的生产部署目标，未执行部署、数据库迁移或外部服务操作。

## 2026-12-09 续验：授权、依赖与 AI 评审

本节续接基线 `c2445aa`（`codex/translation-workflow-audit-20261117`；续验开始时工作区干净、领先远端 3 个提交）。本节修订初次自检之后新增的用户决策和验证，不改写上文以 `744d5dd` 为基线的历史结论。

| 新发现/决策 | 影响 | 处理与当前状态 |
| --- | --- | --- |
| Decision trial 只有在没有预载 key 时才执行数据类别授权检查。 | 虽然正式 `_active_decision_binding` 使用 `include_credential=False`，但带 key 的 binding 路径和测试夹具可绕过该函数级检查。 | 将授权检查移到凭据读取条件之前；增加缺 grant 但已带合成 key 的拒绝回归，确认不创建 intent、不调用 rerank。 |
| Serena 恢复 helper 直接导入 `yaml`，但 `requirements.txt` 未声明 PyYAML。 | 新环境可能因其他包依赖图变化而无法执行项目恢复验证。 | 加入显式版本范围，并用合成配置验证 helper 的 YAML 读取和写回。 |
| 负责人选择本地 AI 安全分类；不确定时升级人工，并选择 AI 首审日中 L2 以减少常规人工。 | 原路线图仍将安全架构决策和全量人工日中审核描述为待选/默认流程。 | 更新状态、决策、路线、交接和试点文档；新增本地 AI 安全/L2 设计稿。稿件仍待负责人批准，模型/运行时和分类/L2验收阈值尚未选择或验证；门禁代码仍未实现。 |
| Builder check 指出隔离和准入状态需更具体。 | 未定义阈值、实际请求摘要覆盖范围、系统级离线/文件隔离、人工恢复或 L2 模型资格时，不足以安全签发许可。 | 设计稿要求这些项目先有合成评测和系统隔离证据；未达成前禁止签发 `allow`/`ai_l2_pass`。 |

### 续验结果

- Decision trial 定向测试：26 项通过。
- 全量单测：1,835 项运行，1,824 通过、11 跳过、0 失败，207.576 秒。
- `pip check`、受影响 Python 文件 `py_compile`、`git diff --check` 通过；合成 PyYAML helper 运行通过。
- 本续验未重跑 loopback E2E；基线此前的 8 项结果不用于声称验证了本次 Decision 授权改动。
- 未读取作品正文/译文、ReviewerOnly、profile 或凭据；未调用 Provider、发布或部署。由于没有可信已安装的本地 AI reviewer 模型和 runtime，未执行真实样本 L2。

### 仍待处理

- 负责人批准本地安全分类与 AI L2 设计稿；之后再定本地模型/运行时、类别策略、量化门槛和 Windows/Ubuntu 隔离证据。
- 实现和验证覆盖所有 Provider、重试/fallback、batch resume 及发布入口的 fail-closed 门禁；完成前不得处理或发送真实作品内容。
- AI L2 仅在隔离合成评测达到批准标准后才可签发 `ai_l2_pass`。真实译文质量、target reader 显示、外发接收方和授权效力仍未验证。
- 当前没有已验证的生产部署目标；续验没有部署或调用真实服务。

## 2026-12-09 内容安全门禁续办

本节续接本地提交 `aaebb941f713647874e96873429c671cc5811bf6`。本次开始时工作区干净，分支 `codex/translation-workflow-audit-20261117` 已领先远端 4 个提交；本节记录其后的安全门禁实现、文档修订和验证，不改写前述历史快照。

| 发现或决定 | 影响 | 处理与状态 |
| --- | --- | --- |
| 负责人于 2026-12-09 批准方案 B：本地 AI 内容分类，低置信/冲突升级人工；日中 L2 采用 AI 首审以减少常规人工。 | 旧状态仍写设计待批；本地模型、系统隔离、分类器及 L2 资格没有就绪。 | 批准记录和设计状态已同步到安全设计、项目现状、路线图、工作流、架构、HANDOFF 与本审计。AI 分类和 L2 仍未实现或运行。 |
| Provider 请求和本地发布之前缺少统一代码拒绝边界。 | 仅依靠操作要求不能阻止误发或未审内容发布。 | 新增 `outbound_content_safety.py`，在登记的发送调用、HTTPX2/OpenAI/Google/custom protocol 传输及七类发布入口前拒绝；AI L2 公共入口在读取 run/candidate 前拒绝。静态 AST manifest 与当前调用点核对。 |
| 本地分类器、bundle/payload 绑定许可、OS 网络/文件隔离和合格模型缺失。 | 无法依据 AI 结论签发生产 `allow` 或 `ai_l2_pass`。 | 当前代码只实施拒绝屏障。真实内容 Provider 请求与发布继续 fail-closed；没有发起 Provider 请求、读取作品正文或执行发布。AI L2 与真实试点保持未启动。 |
| 单测中的 `patch.dict(..., clear=True)` 会清掉 runner 注入的合成测试变量。 | 首轮全量测试在预期的拒绝门禁处提前失败，且一处 client mock 仍断言旧构造参数。 | 加入仅由仓库测试启动器设置的进程内 synthetic-test 标记；显式空环境值仍覆盖并强制拒绝。更新 transport 注入断言。定向 35 项已通过；全量复跑结果待补。 |
| 先前 PowerShell 临时夹具误用了只读自动变量 `$HOME`，使目标指向用户目录。 | 需核实是否覆盖既有 Serena 配置。 | 本次仅查元数据：`C:\Users\AscAed\serena_config.yml` 当前不存在；仓库 `.codex\serena-home\serena_config.yml` 存在，大小 14,863 字节，未读取或写入。先前恢复记录确认该根目录目标是本次合成夹具且已移除；没有证据表明原先存在需恢复的用户配置。 |

### 本节验证

- 定向回归：安全门禁、Gemini embedding/RAG transport 和 API pool 相关 35 项通过；另有 1 项确认安全拒绝不会触发 Gemini fallback。
- 全量单测：1,845 项运行，1,834 项通过、11 项跳过、0 失败，238.067 秒，退出码 0。首轮失败发现 env 清理使 synthetic 标记丢失，以及两个旧 Gemini mock 断言未覆盖新 transport 参数；修复 runner 和断言后通过。
- Loopback E2E：8 项通过，248.802 秒，退出码 0。仓库 runner 启动本机 mock server；负向故障输出是预期断言，不是 E2E 失败。
- 依赖一致性：`pip check` 为 `No broken requirements found.`；临时 `uvx` 环境运行 `pip-audit --path .venv\Lib\site-packages` 返回 `No known vulnerabilities found`，未改写项目依赖。本机 `httpx2 2.18.0`、`openai 3.50.0`、`google-genai 3.7.0` 符合声明范围。`run_translator.py --help` 正常，所有变更 Python 文件编译通过，15 份变更 Markdown 的相对链接目标均存在，`git diff --check` 通过。
- 未调用真实 Provider、未发布、未部署；测试仅使用仓库合成数据和本机 mock。

### 当前剩余事项

- 实现本地 AI 分类器、固定版本策略、bundle 与最终 payload 摘要绑定许可，并提供离线评测及 Windows/Ubuntu 隔离资格证据。
- 实现并资格验证隔离的本地 AI 日中 L2；低置信、冲突和无法自动检查项升级人工。
- 在安全与 L2 前置条件完成后，才运行真实模型试点和质量验收。仍需分别核实 Provider 接收方、数据授权、模型映射、tokenizer、用量/价格和目标阅读器。
- 该分支已有的 4 个领先提交未由本次创建或修改；本次只提交新增审计续办与安全门禁改动，不推送远端。PR #71 已在 2026-12-07 合并，不能事后补记正式审批；本次无需新建 PR。
