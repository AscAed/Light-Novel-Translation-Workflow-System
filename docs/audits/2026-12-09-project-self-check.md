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
