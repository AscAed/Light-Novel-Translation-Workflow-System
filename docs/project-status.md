# 项目现状

本页只记录当前代码、仓库配置和明确标注日期的数据状态。历史验证明细见[历史文档索引](history/README.md)。

## 产品与交付

- `已实现` 项目以本地 Python CLI 为入口：`run_translator.py` 将交互路由交给 `translator_cli.py`；旧式脚本入口仍用于批处理、采集、审核和发布。
- `已实现` 仓库包含来源版本化、AI/人读版检查、翻译计划与哈希绑定审批、翻译流水线、TM/知识治理，以及离线评测工具。
- `未验证` 当前没有发现 Web 应用、应用安装包、容器编排或云平台部署清单。仓库 CI 在 Ubuntu 与 Windows 上运行 Python 3.14 测试；这不构成生产部署。
- `未知` 真实 Provider endpoint、上游模型映射、账号额度、费用、真实作品质量和线上可用性均未由本轮验证。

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

## 当前可靠性边界

- 结构校验、SHA-256 绑定、来源 lineage 和合成测试能验证本地数据契约，不能证明语义正确、审阅者身份或外部服务行为。
- Provider 可用性与数据类别授权分别检查；具体 route、endpoint、来源和数据类别必须按[模型与 API 配置](model-provider-configuration-plan.md)核对。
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
