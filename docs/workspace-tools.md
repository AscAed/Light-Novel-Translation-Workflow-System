# 工作区与工具

本页记录仓库内的工具入口与本机已观察状态。MCP 名称、Skill 清单或本地安装不等于每个会话都已连接；重新配置后应在新会话中核验实际工具调用。

## 2026-12-24 当前续办工具核对

- `已验证（项目配置元数据）` 使用 Python `tomllib` 只读取 `.codex/config.toml` 的 MCP section 名称与 `enabled` 字段：`serena=false`；`serena_project` 与 `claude_mem_project` 未设置 `enabled` 字段。未读取命令参数、环境变量、凭据或私有 Serena home；配置存在不证明进程已启动或当前会话可调用。
- `已验证（本次会话范围）` Claude-Mem `work_state_read`/`work_state_write` 可调用并用于续接项目进度。读取项目 `serena-project-recovery` Skill；本轮没有调用 Serena、没有使用本地模型，也没有调用 Provider API。
- `边界` 本轮只做配置元数据读取、项目源码/文档审查和本地测试；没有修改 MCP、插件或用户级配置。API L2 config preflight 是本地 no-send 校验，不是 route qualification 或新批次授权。

## 2026-12-23 当前 Codex 工具盘点

- `已验证（Codex CLI 注册清单）` `codex mcp list --json` 返回 46 个 MCP 注册项；其中 `serena` 与 `codex_app` 为 disabled，其余 44 项为 enabled。清单仅筛选名称、enabled 与 transport；未读取或输出认证状态、token、环境变量值或启动参数。CLI 的全局注册状态不等于当前会话已连接。
- `安全注意` 本轮最初一次未筛选的文本格式 MCP 列表回显了一项疑似认证材料；没有将其写入仓库或文档，后续均改用只筛选非秘密字段的 JSON 查询。由于无法从字段呈现确认它是否为有效 bearer secret，建议配置所有者检查对应连接器凭据；若该值是有效 token，应撤销并轮换。
- `已验证（项目配置）` `.codex/config.toml` 有 `serena`、`serena_project`、`claude_mem_project` 三个项目 section；旧 `serena` 明确禁用，两个项目入口在 Codex CLI 清单中均为 enabled。`claude_mem_project` 仅允许 `smart_search`、`smart_outline`、`smart_unfold`；启动脚本要求本地 Claude-Mem 17.2.4 MCP server 与项目 tree-sitter 依赖。此处只核对配置结构与非秘密字段，未启动脚本或读取私有配置。
- `已验证（Codex 插件配置）` 只用 Python `tomllib` 解析用户级 `~/.codex/config.toml` 的 `[plugins]` 名称和 `enabled` 布尔值：67 个插件配置项均为 `true`。这是配置开关，不等于已安装数量。
- `已验证（当前会话工具）` Claude-Mem `work_state_read` 成功。此前 `smart_search` 报告 tree-sitter CLI 缺失；本次已对 Codex 缓存中的精确 Claude-Mem 17.2.4 插件目录运行 `bun install --frozen-lockfile`，恢复其锁定依赖。之后当前会话 `smart_search` 在项目源码成功找到 `api_pool.py::resolve_pool_route`（并返回相关测试符号），错误已解除。Serena 本轮也已可调用：`initial_instructions` 报告项目 `translatorai-workflow` 已激活、Python LSP active，`find_declaration` 在 `api_pool.py` 成功定位同一符号。
- `已验证（项目 Skills）` 当前会话注入了通用与多个插件来源 Skills；仓库 `.agents/skills/` 递归发现 1 个项目 Skill：`.agents/skills/serena-project-recovery/SKILL.md`。Skill 可发现不证明目标 MCP 在聊天中暴露。
- `已验证（Serena 本机及当前会话）` 项目 recovery script 成功：Serena 2.1.0 在隔离临时 home 初始化 LSP、索引 `api_pool.py`（51 symbols），并通过隔离 MCP 查询到 `resolve_pool_route`；其创建的 overlay/home 已清理。本轮当前会话另通过 `serena_project.initial_instructions` 与 `find_declaration` 确认项目已激活、Python LSP active 且符号查询成功。前者验证隔离本机链，后者验证当前会话 callable。
- `已验证（Claude-Mem 项目入口）` 使用 Serena 工具环境中的 Python 运行 `scripts/validate_claude_mem_symbols.py` 成功；隔离启动项目锁定的 Claude-Mem 17.2.4 MCP server，`smart_outline` 与 `smart_search` 均在临时合成 `sample.py` 找到 `synthetic_workspace_probe`。未读取项目内容或凭据。项目启动器的本地 CLI/MCP/符号解析链可用；不代表当前会话暴露的 Claude-Mem 代码搜索工具使用同一进程环境。
- `已验证（插件安装枚举）` 从 `[plugins]` 键名解析出 28 个 marketplace，并逐个只读调用 `codex plugin list --marketplace <name> --json`，只汇总 installed/enabled 数量：27 个 marketplace 查询成功；其中 6 个报告合计 26 个插件 `installed=true, enabled=true`，另外 21 个均报告 0 个已安装项。成功的 6 个来源为 `claude-mem-local`、`exa`、`openai-api-curated`、`openai-bundled`、`openai-primary-runtime`、`superpowers-dev`。全局未过滤枚举仍失败；剩余 1 个 `codex-plus-plugin-market-b1eea744eba7` 的 snapshot 路径不存在。本次 Claude-Mem 修复未修改该 marketplace 配置或其他插件的安装状态。
- `已验证（已安装插件明细）` 只列 name/version：`claude-mem-local`: claude-mem 17.2.4；`exa`: exa 3.7.0；`superpowers-dev`: superpowers 7.1.0；`openai-api-curated`（9）: superpowers、build-web-apps、coderabbit、plugin-eval、temporal、codex-security、figma、notion、github（均报告版本标识 `5fd93af4`）；`openai-bundled`（9）: codex-app-tools、browser、unified-computer-use、chrome、computer-use（均 `26.1215.71434`）、latex 0.2.10、plan 0.45.2、deep-research 0.1.1、visualize 1.1.0；`openai-primary-runtime`（5）: documents、pdf、spreadsheets、presentations、template-creator（均 `26.1123.11515`）。这些是插件 CLI 的 installed/enabled 元数据，不代表每个插件或连接器在当前会话均已调用验证。
- `已观察（插件与连接器）` Codex CLI 注册清单里存在 Claude-Mem、Exa、GitHub、Playwright、Context7、MarkItDown 等不同 MCP 注册项；其中有重复/不同传输的名称。当前会话成功读取 Claude-Mem 工作状态，但其代码搜索受 tree-sitter 依赖影响；Serena 本机隔离链成功但 Serena callable 未暴露。其他连接器未逐一握手或调用。MCP enabled 标志不是插件包启用、认证成功、权限完备或服务健康证明。
- `边界` 本轮只做本机只读盘点并更新本页；未改项目或用户级 MCP/插件配置，未安装/卸载工具，未读取凭据，未发送项目内容到 AI/外部服务。当前 Git 工作区含既有混合改动，全部保留。

## 2026-12-23 较早项目 MCP 配置快照

- `已验证（配置元数据）` 只读取 `.codex/config.toml` 的 MCP section 名称与字段名：旧 `[mcp_servers.serena]` 明确 `enabled=false`；`serena_project` 与 `claude_mem_project` section 存在，含 `command`/`args` 字段，但没有显式 `enabled` 字段。本次未读取或输出 command/args 的值、环境变量、私有 Serena home 或凭据；不据配置推断 server 已启动。
- `已验证（当前会话工具发现）` 本次 tool discovery 未返回 Serena MCP callable；返回了 Claude-Mem `smart_search`、`smart_outline`、`smart_unfold` 工具。本轮没有执行 MCP handshake、Serena LSP 查询或本机 recovery script；工具发现结果不证明项目配置不可启动，也不证明其他会话状态。
- `边界` 未修改项目或用户级工具配置；没有通过本地或云端 AI 处理小说、译文、知识材料或凭据。

## 2026-12-14 live protocol 完成续记

- `已验证（项目工具配置）` 只读解析 `.codex/config.toml` 的 MCP server 名称与 enabled 标记：`serena_project`、`claude_mem_project` 已启用，旧 `serena` 禁用。未读取启动参数、环境变量、私有 Serena home 或凭据；未修改项目/用户配置。
- `已验证（本会话工具）` Serena `initial_instructions` 返回项目 `translatorai-workflow` 已激活、Python LSP 可用；读取 `.agents/skills/serena-project-recovery/SKILL.md`。Claude-Mem `work_state_read` / `work_state_write` 均可用，已读取并更新项目待办。工具清单只证明本会话调用能力。
- `已验证（API-only live smoke）` 通过现有 API Pool routes/grants 完成 synthetic packet generation、whole-packet audit、blind adjudication 和 reviewer 四阶段；单 unit packet/key 结构复验通过，非 qualification。未使用本地 AI；失败尝试的 `sent_unknown` intent 不重放。详情见[开发记录](development.md#历史实现记录2026-12-14-packet-v2-generation-与-independence-audit)。
- `已验证（当前回归与文档）` held-out/scorer/runner 61 项通过；受影响 Python 文件 `py_compile` 通过；本轮 5 份 Markdown 的相对链接目标检查通过；`git diff --check` 通过，仅有既存 CRLF/LF 提示。

## 2026-12-14 API runner handoff

- `已实现` API Pool-backed packet generator 与 whole-packet independence audit 使用现有 roles/grants 和 S2 one-shot permit；实现与信任边界见[开发记录](development.md#历史实现记录2026-12-14-packet-v2-generation-与-independence-audit)。
- `已验证` loopback synthetic contract tests 63 项；十模块合并回归本轮通过 350 项、31.903 秒（此前同命令 32.140 秒）。最终 checkout 全量单测 1,967 项中 1,954 通过、11 跳过；2 项 Credential Manager 用例在沙箱报错码 1312，宿主权限复跑通过。2026-12-14 只读 profile 检查确认当前 reviewer/adjudicator 为不同 HTTPS routes 且声明现有 grants；代理 TCP 可连接。以上不证明真实 API 协议可用。
- `已验证（本会话工具，当时快照）` Serena project 已激活、Python LSP ready；当时 Claude-Mem `work_state_read` 和 memory search 可用，未找到 `work_state_write`，所以只把状态写入仓库 HANDOFF/PLAN。该能力状态随后变化；见上方 2026-12-14 live protocol 完成续记。
- `续验（live smoke，2026-12-14）` 前次宿主 smoke 的临时目录自动删除，ledger 不可复核；该旧 intent 按可能已发送处理且不重放。本次先因临时 route config 错误在本地拒绝，修正后又在沙箱读取 API Pool 凭据时返回 `CredentialStoreError`，两者均未发送请求。检查确认新 smoke 临时目录没有 packet/key/intent ledger；宿主凭据与网络执行申请被自动审批拒绝，理由是旧发送状态未知时再次外发可能重复计费。用户批准 API Pool grants 与生产门禁方向、由 AI 执行质量 adjudication；这不构成该次 live smoke 风险提示后的专项批准。没有真实 API 请求或本地 AI 推理。
- `已验证（静态回归）` 63 项与 350 项均为 synthetic/loopback，覆盖拒绝、重放、并发与普通进程崩溃恢复；不证明 route qualification。已对最终 checkout 的 18 份已修改 Markdown 执行相对链接目标检查，0 失效；`git diff --check` 通过，仅有既存 CRLF/LF 提示。无作品内容外发或本地 AI 推理。

## 2026-12-13 API adjudicator 冒烟

- `已验证（本机配置）` 从 saved API Pool profile 解析出不同的 reviewer/adjudicator routes：`openai-responses` 与 `openai-compatible-chat`；两者均声明现有三类 grants。输出未包含 endpoint、凭据或 profile 私有值。
- `已执行（一次 API 请求）` 新单 unit synthetic request 经现有 API Pool role、S2 A permit 和 Clash 代理发送，`max_retries=0`。结果为 `HeldOutRunnerError`，没有有效 adjudication key；具体错误分支未保留，不能据此确认协议或资格。
- `已验证（恢复状态）` 本地临时 ledger 存在 `sent_unknown` marker；该 intent 不得重放。没有作品内容外发或本地 AI 推理。
- `已验证（2026-12-13 历史连接与角色快照）` 当日检查时本机代理 `127.0.0.1:7897` 无监听；这只代表该时点。无凭据诊断显示现有 API Pool roles 映射到 2 个 route slots：`INITIAL_MODEL` 可供 generation/adjudication 共用，reviewer 使用 `FINAL_REVIEW_MODEL`，无需新增第三条 route。当时 held-out generation provenance contract 尚待选择；用户随后选择方案 A，packet v2 generator 与 whole-packet audit 已于 2026-12-14 实现，详见本页最新 handoff。
- `已验证（本轮续办工具与回归）` 读取仓库 `AGENTS.md`、HANDOFF 与路线图；Serena project tool 可用并用于检查 API L2 caller、strict JSON/result validation 和 protocol parser 的符号实现。Claude-Mem `work_state_read` 可用；`RULES-AND-TOOLS.md` 已读取。Git ownership 仅通过单次命令级 `-c safe.directory` 处理。十模块 synthetic/loopback suite 复验 341 项通过（29.766 秒）；未调用 Provider、未运行本地 AI、未修改工具配置。
- `已复核（本轮非秘密 API Pool 配置）` `diagnose_api_pool()` 返回 25 项；两组 route-role bindings 与既有 `source_text`、`translation_text`、`book_knowledge` grant 声明一致。只汇总 role 分组、类别和数量，没有读取凭据或输出 endpoint/model。代理 `127.0.0.1:7897` 未监听，本轮没有 API 请求。

## 2026-12-12 本会话工具与项目配置复核

- `已验证（项目配置元数据）` `.codex/config.toml` 中 `claude_mem_project`、`serena_project` 为 enabled，旧 `serena` 为 disabled；只读取名称/启用状态，没有读取启动参数、环境变量、凭据或私有 Serena home。未修改项目级或用户级工具配置。
- `已验证（本会话）` `serena_project.initial_instructions` 确认 `translatorai-workflow` 已激活且 Python LSP 可用；本次用 Serena symbols overview 定位 API L2/route qualification 模块。Claude-Mem `work_state_read` 成功读取当前项目清单。读取了 Serena recovery 与 TDD Skills；Claude-Mem observer 本轮报告不可用。
- `已验证（2026-12-12 本次续办）` 读取 Claude-Mem 规则并通过其 search/timeline/get_observations 检索 held-out、Receipt A 与当前进度；Serena 查阅 `api_l2_held_out.py` 与 runner 的符号和关键函数。Codex app 项目配置未修改；本轮测试只使用本机 synthetic fixtures 与 loopback mock，没有调用 Provider API 或运行本地 AI。
- `已验证（API-only）` 本轮按用户指示通过现有 API Pool role 尝试两次固定 synthetic-only 请求：JOJO reviewer 结果通过结构校验，JYQF adjudicator 结果为 `ApiProtocolResponseError`，未重试。运行时未输出凭据；未发送作品文本或使用本地 AI。无项目级或用户级工具配置改动。
- `已验证（本次收尾复验）` Serena `initial_instructions` 与 Claude-Mem `work_state_read`、`search`、`timeline` 均可用，用于恢复项目断点并核对近期记录；项目配置仍未改动。本次本地定向测试只使用 synthetic fixtures 和 loopback mock，没有 API/network 请求或本地 AI 推理。
- `已验证（本次 held-out contract 续办）` Serena 确认项目已激活且 Python LSP 可用，并用于定位 validator、fixture 和测试符号；Claude-Mem 用于读取完整工作状态及相关 timeline。读取了项目 Serena recovery 和 TDD Skills。`.codex/config.toml` 只读检查后未修改；本轮测试仅使用本地 synthetic fixtures/loopback mock，没有 Provider API 请求或本地 AI 推理。

## 2026-12-11 本会话工具与项目配置复核

- `已验证（仓库配置元数据）` 使用 Python `tomllib` 仅读取 `.codex/config.toml` 的 MCP server 名称和启用标志：`claude_mem_project=true`、`serena=false`、`serena_project=true`。未读取命令参数、环境变量或凭据值，未修改配置。
- `已验证（本会话）` Codex app 的运行摘要工具与 Claude-Mem work-state/memory 工具可用。当前工具目录未暴露 Serena namespace；一次工具发现也未返回 Serena 工具。此结果只描述本会话，不证明已启用的 `serena_project` 启动失败或其他会话不可用。
- `已验证（项目 Skill）` `.agents/skills/` 当前列出 `serena-project-recovery`。本次未配置或排查 Serena，也未修改项目或用户级 AI 工具配置。
- `范围` 本轮未运行本地模型、未调用 Provider API、未向外部工具发送项目正文或凭据。

## 2026-12-10 API 与会话工具续验

- `已验证` 已读取 Serena recovery 与 checkpoint handoff Skills；当前 chat 可调用 Serena，项目 `translatorai-workflow` 已激活，Python language server 可用，并成功读取 Serena Instructions Manual。本地 `.codex/config.toml` 未修改。
- `已验证` 运行 `& .\.venv\Scripts\python.exe -c "import re; from api_pool_diagnostics import diagnose_api_pool; rows = [m.group(1) for item in diagnose_api_pool() if item.code == 'API_DIAG_PROVIDER' for m in [re.search(r'grants=([^;]*)', item.message)] if m]; print('profile_provider_grant_sets=' + repr(sorted(set(rows)))); print('provider_grant_records=' + str(len(rows)))"` 检查非秘密本地 API Pool 状态：2 条 Provider grant 记录均声明 `source_text`、`translation_text`、`book_knowledge`。诊断不加载凭据、不联网；不证明 route 可用或实际 upstream。
- `已验证（2026-12-10）` 当前 25 条非秘密诊断显示 profile schema v14 结构有效但旧于代码 v15；生成 route 使用 JYQF `openai-compatible-chat`，终审/知识审核使用 JOJO `openai-responses`，无 fallback。JOJO 来源声明日期为未来的 2026-12-12；两条 route 的能力来源均未验证。细节、model/tokenizer 状态及未重试边界见[开发记录](development.md#2026-12-10-current-api-pool-snapshot)。
- `已复验（2026-12-11）` 同一只读诊断仍返回 25 条；schema、角色 route、无 fallback 及三类已批准 grants 未变。`tests.test_api_pool_diagnostics` 41 项通过；诊断路径测试禁止凭据读取、DNS 和网络调用。它只显示 endpoint origin，不能确认 saved path、最终接收方、上游或可用性。详见[当日复核](development.md#2026-12-11-api-pool-metadata-recheck)。
- `已确认` 翻译工作流继续 API-only；本次没有使用本地推理或发送作品内容。唯一 API 请求是已授权现有 JOJO route 的固定 synthetic probe，结果为 HTTP 502 且未报告 usage。用户批准的类别授权范围已同步至[决策记录](decisions/README.md)与[项目现状](project-status.md)。
- `已验证（此前会话）` 曾读取 Claude-Mem 两个相关工作清单（含已关闭项目），并通过 `work_state_read`、`work_state_write` 维护续办状态；这是此前会话的工具状态。仓库 `.ai/HANDOFF.md`、`.ai/PLAN.md` 和路线图仍作为项目内交接依据。
- `已验证（本次续办）` Serena 2.1.0 的项目 `translatorai-workflow` 处于 active 状态、Python LSP ready；本次 `find_declaration` 定位 `api_protocols.generation_endpoint`，未改 Serena/Codex 用户级配置。Claude-Mem 本次 `work_state_read` 与 `work_state_write` 均成功；已同步 JOJO synthetic probe 的 502 结果、未确认的 route/JYQF 状态和后续门槛。Codex app `list_threads/read_thread` 可用；本次续办读取当前 chat、`梳理项目进展并完善文档`，以及其明确引用的 `翻译工作流文档体系（旧2）`、`翻译工作流计划方案（旧）`、`翻译工作流开发实施（旧2）` 的最近窗口，未回放完整历史。历史信息仅用于定位决策与风险，当前事实以代码、配置和验证结果为准。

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
- `环境异常（2026-12-10 本次续办）` 当前 chat 的 Claude-Mem `smart_search` 搜索 `api_l2_evaluation.py` 时报告 tree-sitter CLI 缺失，返回 0 个匹配；该结果不能解释为代码中不存在目标符号。本次用本地 `rg` 完成定位。`work_state_read`/`work_state_write` 正常；未运行插件修复、安装或网络命令。
- `已验证（2026-12-09 会话记录复核）` Codex app 可读取当前 chat 及同项目历史 chat 的最近一轮摘要。`梳理项目进展并完善文档` 记录 local bundle 接入最初为文档方案；`全面检查并整理翻译工作流项目` 记录 PR #71 于 2026-12-08 合并到 `main`，合并提交 `27967b7`；`整理项目与 AI 工具配置` 记录 2026-12-07 的 Serena/Claude-Mem 合成验证。早期文档体系/计划/实施 chats 也已读取最近一轮；更早的引用记录未完整回放。历史 chat 的结论仅代表各自记录时点；当前分支、工作区和实现以本地 Git、源码及测试复核为准。`翻译工作流开发实施（旧2）` 还包含一条要求将涉及未成年人的性内容纳入翻译/出版链的历史消息；该消息不是安全或合规授权，仓库安全缺口见[安全记录](security-notes.md#内容安全拒绝屏障与-api-only-路线2026-12-09)。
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
