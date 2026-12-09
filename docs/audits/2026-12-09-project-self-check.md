# 2026-12-09 项目自检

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
