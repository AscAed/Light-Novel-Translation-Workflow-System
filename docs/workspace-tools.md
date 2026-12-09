# 工作区与工具

本页记录仓库内的工具入口与本机已观察状态。MCP 名称、Skill 清单或本地安装不等于每个会话都已连接；重新配置后应在新会话中核验实际工具调用。

## 仓库目录

| 路径 | 用途与边界 |
| --- | --- |
| `.agents/skills/` | 仓库专用 Agent 指引；其他 `.agents/` 内容属于历史记录 |
| `.ai/` | 当前交接、计划、简短经验和本地清理审计 |
| `.codex/config.toml` | 项目范围 Codex MCP 启动配置 |
| `.serena/project.yml` | 项目范围 Serena 行为配置 |
| `scripts/start_*_project.ps1` | 启动 MCP 时注入项目范围的本地环境 |
| `.codex/`、`.serena/cache/` | 本机工具安装、缓存和私有配置；按忽略规则排除，不复制或提交 |
| `projects/`、`scratch/`、`temp_*` | 本地项目数据或临时材料；按路径和 Git 状态逐项检查，不因目录名推断为可删除 |

## Serena

- `已验证（2026-12-07）` 新建的只读 Codex CLI 会话通过 `serena_project.find_symbol` 定位到合成 Python 函数；隔离恢复脚本也在最小源码 overlay 中完成离线索引和 MCP 查询。
- `.codex/config.toml` 中旧 `[mcp_servers.serena]` 为 `enabled=false`；`[mcp_servers.serena_project]` 配置调用 `scripts/start_serena_project.ps1`。本文件不读取或记录该脚本启动的私有 home 内容。
- `已验证（2026-12-09）` 使用 Python `tomllib` 只读解析 `.codex/config.toml` 的 MCP server 名称、启用标志和命令：`serena` 禁用，`serena_project` 与 `claude_mem_project` 启用，二者命令均为 PowerShell。未读取启动参数或凭据值；配置启用不等于当前 chat 暴露了对应 MCP 工具。
- `已验证（2026-12-09 S0 续办）` 本会话调用 `serena_project.initial_instructions`，确认当前项目已激活并连接 Python 语言服务。
- `已验证（2026-12-09 API 路线续办）` 当前 Codex app `read_thread` 可读取本 chat 的 API 路线决策与最近断点；Serena `get_current_config` 报告 Serena 2.1.0、项目 `translatorai-workflow` 已激活且 Python LSP ready。此项证明本会话可用这些工具，不证明仓库启动脚本或其他会话的工具状态。
- 项目配置使用 `scripts/start_serena_project.ps1` 启动本机 Serena，并使用独立项目 home。Python 语言服务依赖保存在忽略的 `.codex/serena-tools/`。
- `SERENA_HOME`、MCP 忽略规则和索引缓存不是数据访问隔离。不要把作品正文或凭据交给符号查询。
- 配置或故障恢复前先读 [Serena 恢复 Skill](../.agents/skills/serena-project-recovery/SKILL.md)；可运行 `scripts/validate_serena_recovery.ps1` 做离线合成验证。

## Claude-Mem 与其他工具

- `已验证（2026-12-07）` 项目级 `claude_mem_project.smart_outline` 在新 CLI 会话中定位到合成函数；本机插件原有符号入口曾对同一合成文件解析失败。
- 项目脚本为 Claude-Mem 设置本地 tree-sitter 依赖目录；实际工具只用合成文件验证。其他语言、插件版本和工具能力仍需单独验证。
- `已验证（2026-12-08 本次任务）` Claude-Mem work-state 与 `smart_outline`/`smart_search` 用于恢复项目断点、定位代码并记录阶段状态；Codex app 用于读取两份相关历史聊天。其记录用于确定搜索方向，代码和当前工作区提供实施事实。
- `已验证（2026-12-09 会话记录复核）` Codex app 可读取当前 chat 及同项目历史 chat 的最近一轮摘要。`梳理项目进展并完善文档` 记录 local bundle 接入最初为文档方案；`全面检查并整理翻译工作流项目` 记录 PR #71 于 2026-12-08 合并到 `main`，合并提交 `27967b7`；`整理项目与 AI 工具配置` 记录 2026-12-07 的 Serena/Claude-Mem 合成验证。早期文档体系/计划/实施 chats 也已读取最近一轮；更早的引用记录未完整回放。历史 chat 的结论仅代表各自记录时点；当前分支、工作区和实现以本地 Git、源码及测试复核为准。`翻译工作流开发实施（旧2）` 还包含一条要求将涉及未成年人的性内容纳入翻译/出版链的历史消息；该消息不是安全或合规授权，仓库安全缺口见[安全记录](security-notes.md#内容安全策略缺口2026-12-09)。
- `未知（2026-12-08 历史记录）` 该会话的工具发现未提供 Serena namespace。每个新会话需验证工具配置和实际连接状态。
- `.codex/config.toml` 的 `claude_mem_project` 通过 `scripts/start_claude_mem_project.ps1` 启动，本项目显式允许 `smart_search`、`smart_outline`、`smart_unfold` 三项工具；本轮另使用工作状态读写接口跟踪任务。
- `已验证（2026-12-08 本次任务）` 本轮未读取私有 Serena home、API 凭据或模型 profile 值；未使用外部搜索或把项目数据发送给第三方工具。
- `已验证（2026-12-09 本地审阅）` 通过项目 API-pool diagnostics 读取非秘密 route/capability/tokenizer 元数据；该检查无网络请求，不显示凭据。当前 profile v14 结构有效但低于代码 v15；JYQF tokenizer compatibility 为 `approximate`，JOJO 为 `unknown`，精确 tokenizer selector 无匹配项；知识预算预检在显式允许 approximate 后通过。两个 active pool 都声明三类书籍数据 grants；这不证明外部授权效力。安全诊断将知识生成、审核与终审目标分类为自定义/中转 host，实际 endpoint 最终接收方及上游仍未知。官方资料核对显示 JYQF 模型公开规格吻合，但 Google Free/Paid 数据使用层和 Gemini Cloud 平台生命周期不同；计费层未知。诊断不验证凭据、接收方、模型身份、连通性、额度或价格；JOJO profile 来源日期 2026-12-12 晚于检查日，需配置所有者确认。详见[模型与 API 配置](model-provider-configuration-plan.md#2026-12-09-官方资料交叉核对)。
- `已验证（2026-12-09 历史审阅）` 既有探索性检查曾查看 reviewer-only 指南，检查本地样本的 ruby、强调点、标题/段落呈现及故事线索；不构成独立 L2 结果。此前批准的隔离本地 AI 首审设计已被 API-only 路线取代，仅保留作历史记录。当前 Provider/发布入口仍 fail-closed；API L2 development-only evaluator 不调用 API，正式 reviewer、发送许可和资格均未实现。本轮未把作品内容发送到外部工具。
- `已验证（2026-12-09 PowerShell 路径事故复核）` `C:\Users\AscAed\serena_config.yml` 当前不存在；仓库内 `.codex/serena-home/serena_config.yml` 只核对文件元数据，未读取内容或改写。本次没有证据支持恢复某个先前用户级配置；前序续验记录表明误建的合成夹具已移除。详见[经验记录](../.ai/memory/lessons.md)。
- `已验证（2026-12-09 续办）` 本次工具发现没有提供 Codex app 历史接口。通过本地会话索引定位并补读引用会话的结论，旧计划的压缩记录使用 Python 3.14 的 Zstandard 支持读取。旧计划强调沿用现有阶段体系、按来源和验收边界分步推进。GitHub API 于 2026-12-09 复核 PR #71 为 `closed`/已合并，合并时间 `2026-12-07T16:29:20Z`，merge SHA `27967b790e5ef42fb7fa4dd22556b116249797df`；PR 作者自批被 GitHub 拒绝，合并时没有正式审批。本地 `main` 与 `origin/main` 仍指向 `e2fe611`，本地对象库不含 merge commit。
- 续办时再次读取非秘密启用标记。旧 `serena` 禁用，`serena_project` 与 `claude_mem_project` 启用。工具发现未提供这两个项目入口的运行时调用证据。
- Context7、GitHub、Playwright、搜索连接器等服务按具体任务使用。连接器权限标志不证明账户身份、分支保护或部署权限。
- `已验证（2026-12-09 S0 续办）` Context7 返回 Docker 网络与挂载参考资料。本机 Docker CLI 可用。Docker Desktop 启动等待超时，随后 engine 明确返回无法启动。运行时、模型制品与实际隔离资格见[本地 AI 资源与资格评估](audits/2026-12-09-local-ai-qualification.md)。
- 项目和书籍数据默认只在本地处理。外部查询只发送完成任务所必需的公开信息；不要把原文、译文、知识库或凭据发往外部工具。

历史启动排查与逐会话验证结果见[历史文档区](history/README.md)下的 `workspace-tools.md`。
