# 2026-12-10 项目自检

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
