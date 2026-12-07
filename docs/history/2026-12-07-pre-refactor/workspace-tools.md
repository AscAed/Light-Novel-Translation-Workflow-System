# 工作区与工具配置

## 工作区入口

| 路径 | 用途 |
| --- | --- |
| `*.py`、`scripts/` | Python 模块与命令入口；调整布局前需检查导入、脚本和测试引用。 |
| `tests/` | 自动化测试及测试运行入口。 |
| `docs/` | 项目事实、设计、历史审计和验证文档；导航见 [README](../../../README.md)。 |
| `.ai/` | 整理计划、交接及简短经验；不替代项目状态和验证文档。 |
| `.agents/` | 历史子任务记录，不是当前状态或活动指令。 |
| `.agents/skills/` | 可发现的项目专用 Codex Skills；当前 Serena 恢复指引见 [serena-project-recovery](../../../.agents/skills/serena-project-recovery/SKILL.md)。 |
| `prompts/` | 翻译流程提示词，不等同于 Codex 可发现的 Skills。 |
| `projects/` | 项目数据与示例；不要将真实作品内容发送至外部工具。 |
| `scratch/`、`temp_*` | 本地临时或测试用途；可能含重要数据或 Git 跟踪文件，需逐项核对。 |
| `.windsurf/` | 本地 Windsurf 相关内容；当前为未跟踪文件，保留。 |

## MCP 与连接器

2026-12-07 盘点发现本机配置中有 `context7`、`github`、`serena`、`playwright`、`claude-mem`、`basic-memory`、`tavily-mcp`、`Exa` 和 `firecrawl` 等服务。配置名称不证明启动或连接成功；下表区分已观察到的能力与尚未验证的范围。

| 工具 | 最新检查 | 项目使用边界 |
| --- | --- | --- |
| Context7 | `已验证` 此前会话的公开文档查询成功。 | 仅发送公开库文档查询，不发送作品或凭据；每次会话的工具暴露可能不同。 |
| GitHub | `已验证` 2026-12-07 GitHub 连接器成功读取当前 `origin` 对应仓库的元数据，并返回读取、推送等权限标志；此前通过代理只读查询的 `origin/HEAD` 与当时本地记录一致。 | 仓库元数据和权限标志不证明实际推送、分支保护许可或账户身份；远端状态可能变化。 |
| Serena | `已验证` 新只读 Codex CLI 会话通过项目级 `serena_project.find_symbol` 找到合成 Python 函数；隔离 MCP 离线符号查询也通过。 | 配置、恢复步骤和边界见下节；已有会话需重新加载。 |
| Claude-Mem | `部分实现` 新 Codex CLI 会话通过项目级 `claude_mem_project.smart_outline` 找到合成 Python 函数；原插件 `mcp-search.smart_outline` 在同一安装状态下解析失败。 | 优先使用项目级符号入口；已有会话需重新加载。通用 `memory` MCP 与 Claude-Mem 是不同服务。 |
| Playwright | `已验证` 此前会话的隔离标签成功读取合成页面快照。 | 尚未验证项目 UI；按需在实际前端工作中使用。 |

较早的同日检查中，Context7 公开 Python 文档查询和通用 `memory` MCP 只读查询成功；不同会话的工具发现结果并不互相替代。项目级 Serena 配置修正了此前用户级命令将程序和子命令写在一起的问题；未改写用户级配置。项目级 Codex 配置需要工作区受信任，现有聊天可能需要重新加载。

2026-12-07 较早复核中，`codex mcp list --json` 显示 `serena`、Context7、GitHub、Claude-Mem 和 Playwright 均为启用配置。后续项目配置已将继承的 `serena` 设为禁用，改用 `serena_project`；配置状态不证明当前会话已连接或具有账户权限。

涉及外部服务的选择、账户连接、权限和费用需要针对具体服务确定；不要将书籍正文、译文、知识库或凭据用于连通性探测。不要把全局服务列表视作本项目必须启用的清单。

2026-12-07 的补充检查中，Context7 查询了公开的 Serena 配置说明；Playwright 隔离标签使用合成 `data:` 页面，标签及快照已清理。未对 Claude-Mem 执行全局修复或安装。

### 2026-12-07 Serena 项目级配置与验证

- 项目配置位于 [.codex/config.toml](../../../.codex/config.toml) 和 [.serena/project.yml](../../../.serena/project.yml)。项目内禁用继承的 `serena` 名称，使用独立的 `serena_project` 入口；不修改用户级配置。[启动脚本](../../../scripts/start_serena_project.ps1)优先使用用户目录下的 Serena 可执行文件，设置项目内 `SERENA_HOME`，并从项目根目录启动服务。项目内 Serena 数据目录、npm 缓存、语言服务器及符号缓存由各自 `.gitignore` 排除，不是可移植的安装包。
- 本机通过代理将 `pyright@1.1.403` 单独安装到 `.codex/serena-tools`，未修改 Python 项目依赖。项目内 Serena 用户配置的 `ls_specific_settings.python.ls_base_cmd` 指向 `["node", ".codex/serena-tools/node_modules/pyright/langserver.index.js"]`；该配置文件可能包含生成的密钥，不应复制、打印或提交。
- Serena 配置了 `projects/**`、`temp_test/**` 和 `.codex/**` 的忽略规则。对实际存在的 `projects/example/Knowledge`、`temp_test` 检查返回已忽略，`api_pool.py` 返回未忽略。Serena 对不存在的路径直接返回未忽略；其源码也表明显式扫描已忽略目录时可能不应用忽略规则，因此这些规则不构成安全隔离，也不证明语言服务器的所有文件访问行为。无需将作品内容或凭据发送到外部服务。
- `已验证` 使用工作树中尚未跟踪的 [隔离恢复验证脚本](../../../scripts/validate_serena_recovery.ps1)，在独立 overlay 中新建临时 Serena home 并执行 `serena init`。overlay 仅复制 `api_pool.py`、`.gitignore` 和 `.serena/project.yml`；三份副本在测试前分别与源文件 SHA-256 一致。全程 `UV_OFFLINE=1`，CLI 在 overlay 自己的 `.serena/cache` 内索引 51 个符号，MCP `find_symbol` 找到 `resolve_pool_route`。验证后 overlay 和临时 Serena home 均清理；主工作树 `.serena/cache` 不作为测试输入。清理前验证脚本的临时状态版本复用了主工作树缓存，结果已由此次隔离验证取代。
- 2026-12-07 使用当前项目配置和项目根目录直接连接 MCP 服务，`list_tools` 返回 23 个工具，包含 `find_symbol`。另行启动的两个只读 Codex CLI 会话的工具发现均未返回 Serena；第二个会话被明确要求只查询合成文件，但未能发现工具，因此没有执行查询。这些结果将缺口定位到会话发现或加载，具体原因尚未确认。
- 后续以一次性 `mcp_servers.serena.startup_timeout_sec=60` 覆盖启动新只读 CLI 会话，工具发现仍未返回 Serena；仅说明本次延长超时未解决问题。独立 app-server 状态探测在 45 秒内未返回，不作为服务器状态证据。
- 后续通过绑定项目的临时 Codex app-server 线程检查到 Serena 启动失败，原因是 `program not found`。改用项目启动脚本后，桌面附带的 `0.174.0-alpha.17` 和本机 CLI `0.174.0` 各自的 app-server 项目线程均显示 `connected`，列出 23 个工具，包括 `find_symbol`；使用全新临时 home 和 overlay 的独立恢复脚本再次索引 51 个符号并查询成功。另一个新只读 CLI 会话仍未通过工具发现找到 Serena，因此尚无该聊天实际调用成功的证据。启动脚本解决的是本机观察到的程序解析失败，不证明所有客户端的发现问题均已解决。
- 2026-12-07 随后改用 `serena_project` 项目入口，并在新建的只读 Codex CLI `0.174.0` 会话中实际调用 `serena_project.find_symbol`，成功找到项目根目录临时合成文件中的 `synthetic_workspace_probe`；该文件在验证后移除。此前单次只暴露 `serena` 的两个工具仍未解决发现问题，因此本次结果只证明新入口在该会话可用，未确定旧入口不可发现的根因。
- 以上证明独立 Serena home、项目配置、Python 语言服务器和本地 MCP 查询可从当前机器的已安装 Serena/Node/Pyright 环境恢复；不证明 Serena/Node/Pyright 的首次安装过程可离线完成，也不证明当前聊天会话暴露 Serena 工具。

首次配置本机 Serena、Node.js 后，从项目根目录通过代理安装固定版本 Pyright：

```powershell
$env:SERENA_HOME = Join-Path (Get-Location).Path '.codex\serena-home'
serena init
$env:HTTP_PROXY = 'http://127.0.0.1:7897'
$env:HTTPS_PROXY = 'http://127.0.0.1:7897'
$env:ALL_PROXY = 'socks5://127.0.0.1:7897'
$env:NO_PROXY = 'localhost,127.0.0.1,::1,192.168.0.0/16,10.0.0.0/8,.gitee.com'
npm.cmd install --prefix '.codex/serena-tools' --cache '.codex/npm-cache' --no-save --no-package-lock --ignore-scripts --no-audit --no-fund pyright@1.1.403
```

项目 Serena 配置 `.codex/serena-home/serena_config.yml` 需设置以下语言服务器入口。`SERENA_HOME` 不存在时，先以项目根目录为当前目录运行 `serena init`；已有配置先检查，勿覆盖：

```yaml
ls_specific_settings:
  python:
    ls_base_cmd: ["node", ".codex/serena-tools/node_modules/pyright/langserver.index.js"]
```

单文件检查可运行 `$env:UV_OFFLINE = '1'; serena project index-file api_pool.py .`。独立恢复验收运行 `.\scripts\validate_serena_recovery.ps1`，要求本机 Serena CLI、Node.js 与项目内 Pyright 已安装。脚本会生成并哈希核对最小源码 overlay，创建全新临时 Serena home，直接启动 Serena 进行索引和 MCP 查询，再清理这两个临时目录；它不测试 Codex 启动脚本。哈希清单留在忽略的 `.codex/serena-tools/recovery-manifest.json`。当前聊天的工具接入仍须实际确认。

### 2026-12-07 Claude-Mem 项目级符号提取

- 本机会话中的 Claude-Mem `smart_search` 曾报告缺少 tree-sitter CLI。检查插件 `17.2.4` 的 MCP 进程发现，CLI 从该进程的 `PATH` 查找，Python 语法包通过 Node 模块解析；插件自身的两个包均无法解析。
- 已在忽略的 `.codex/claude-mem-tools/` 安装 `tree-sitter-cli@0.26.9` 和 `tree-sitter-python@0.25.0`。在注入该目录的 `PATH` 与 `NODE_PATH` 后，[独立验证脚本](../../../scripts/validate_claude_mem_symbols.py)对临时合成 Python 文件执行 MCP `smart_outline` 和 `smart_search`，两者均找到预期函数。测试使用本机 Serena 工具环境中的 MCP 客户端，并未使用作品内容。
- 项目配置额外提供 `claude_mem_project` MCP 入口，由 [启动脚本](../../../scripts/start_claude_mem_project.ps1)在服务进程中设置项目内依赖路径，只暴露 `smart_search`、`smart_outline`、`smart_unfold`。2026-12-07 使用下面的 Codex 启动脚本创建临时只读 CLI 会话后，实际调用 `claude_mem_project.smart_outline` 成功找到合成函数；此前另一个新会话的原插件 `mcp-search.smart_outline` 对同一合成文件返回无法解析。该结果不证明原插件入口已修复，也不证明项目入口的其他两个工具已在 Codex 会话内调用成功。
- 从项目根目录运行 `.\scripts\start_codex_project.ps1`，可向新启动的 Codex 及其子进程传入上述环境；脚本结束时恢复调用方环境和工作目录。已验证 `--version` 和 `-c` 参数转发，其中 `mcp get` 能读到传入的临时超时值。已有 Codex 聊天或独立后台进程不会因此改变；新 CLI 会话已验证 `serena_project` 符号查询。当前 Claude-Mem 安装和测试针对 Windows、Python 语法及本机 Claude-Mem 17.2.4，并不证明其他语言或插件版本可用。
- 如需重新安装，在项目根目录使用下列命令。安装脚本下载对应 GitHub release 并在其当前目录写入 `tree-sitter.exe`；不要在其他目录运行该安装脚本。安装过程使用代理并不修改全局 PATH：

```powershell
$env:HTTP_PROXY = 'http://127.0.0.1:7897'
$env:HTTPS_PROXY = 'http://127.0.0.1:7897'
$env:ALL_PROXY = 'socks5://127.0.0.1:7897'
$env:NO_PROXY = 'localhost,127.0.0.1,::1,192.168.0.0/16,10.0.0.0/8,.gitee.com'
npm.cmd install --prefix '.codex/claude-mem-tools' --cache '.codex/npm-cache' --no-save --no-package-lock --ignore-scripts --no-audit --no-fund tree-sitter-cli@0.26.9 tree-sitter-python@0.25.0
Push-Location '.codex/claude-mem-tools/node_modules/tree-sitter-cli'
try { node install.js } finally { Pop-Location }
```

独立验收：`& (Join-Path $env:APPDATA 'uv\tools\serena-agent\Scripts\python.exe') scripts\validate_claude_mem_symbols.py`。脚本依赖该 Serena 环境中的 MCP 客户端和上述固定插件路径；插件升级后需重新核对，不能将本结果外推到新版本。安装包或可执行文件更新可能替换既有文件，应先确认本地工具目录用途。

## Skills

- 本会话提供多种全局及插件 Skills；实际调用前读取对应 `SKILL.md` 并遵守更高优先级指令。
- 项目专用 Skill 有明确、重复且稳定的工作流时再建立；避免复制全局 Skill 或与仓库现有约束冲突。
- `.agents/skills/` 是 Codex 项目 Skill 的发现位置；`.ai/` 用于计划、交接和记忆，不承担 Skill 发现功能。
- 2026-12-07，本机 CLI `0.174.0` 的 `skills/list` 对本项目返回 216 个启用 Skill，其中 `serena-project-recovery` 为启用的仓库级 Skill；`codex debug prompt-input` 的模型可见清单包含该 Skill，但其描述被压缩到 `Con`。新 CLI 会话还报告 Skills 上下文预算超限；清单发现并不保证完整描述或所有 Skill 都会被模型看到。未修改其他项目共用的全局 Skills；需要本项目 Serena 指引时可直接读取 [SKILL.md](../../../.agents/skills/serena-project-recovery/SKILL.md)。

## 文档与整理规则

- 当前事实、计划和历史记录分别由 [项目现状](project-status.md)、[路线图](roadmap.md)、[开发与验证](development.md) 和 `docs/handoffs/` 维护。
- 根目录 `PROJECT.md`、`DEVELOPMENT_PLAN.md`、`TEST_INFRA.md`、`TEST_READY.md` 是旧版兼容入口；移动或删除前须检查引用及用户需求。
- 清理前核对文件用途、跟踪状态、引用和数据归属；保留已有未提交改动。需要批量删除或移动时先形成可审查的明确清单。
- 清理与保留清单见 [2026-12-07 整理记录](../../../.ai/cleanup-2026-12-07.md)。
