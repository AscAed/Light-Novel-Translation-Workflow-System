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
- 项目配置使用 `scripts/start_serena_project.ps1` 启动本机 Serena，并使用独立项目 home。Python 语言服务依赖保存在忽略的 `.codex/serena-tools/`。
- `SERENA_HOME`、MCP 忽略规则和索引缓存不是数据访问隔离。不要把作品正文或凭据交给符号查询。
- 配置或故障恢复前先读 [Serena 恢复 Skill](../.agents/skills/serena-project-recovery/SKILL.md)；可运行 `scripts/validate_serena_recovery.ps1` 做离线合成验证。

## Claude-Mem 与其他工具

- `已验证（2026-12-07）` 项目级 `claude_mem_project.smart_outline` 在新 CLI 会话中定位到合成函数；本机插件原有符号入口曾对同一合成文件解析失败。
- 项目脚本为 Claude-Mem 设置本地 tree-sitter 依赖目录；实际工具只用合成文件验证。其他语言、插件版本和工具能力仍需单独验证。
- Context7、GitHub、Playwright、搜索连接器等服务按具体任务使用。连接器权限标志不证明账户身份、分支保护或部署权限。
- 项目和书籍数据默认只在本地处理。外部查询只发送完成任务所必需的公开信息；不要把原文、译文、知识库或凭据发往外部工具。

历史启动排查与逐会话验证结果见[历史文档区](history/README.md)下的 `workspace-tools.md`。
