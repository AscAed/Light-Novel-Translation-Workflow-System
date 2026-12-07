# 2026-11-27 当前工作树自检

## 范围与基线

- checkout：`codex/translation-workflow-audit-20261117`，HEAD `634e83b76cc4e04db19f3a0590cbcaca5a9e7749`；开始检查时相对 `origin/codex/translation-workflow-audit-20261117` 领先 2 个提交。
- 开始检查时工作区有 52 个已修改跟踪文件和 64 个非忽略未跟踪路径。它们覆盖 API 池/协议、CLI、知识与翻译执行、测试和文档；本次按现有项目任务范围检查并保留。
- 未读取 `.env`、API profile、系统密钥库、受保护的 `downstream_freshness_ai_index_refreshed_2026-11-17.json`、忽略的书籍项目目录及临时测试目录。受保护 JSON 不在本次审计或提交范围内。
- 依据：当前源码、测试、`requirements.txt`、GitHub Actions、`README.md`、`docs/project-status.md`、`docs/architecture.md`、`docs/model-provider-configuration-plan.md`、`docs/roadmap.md`、`docs/development.md` 及两份模型/翻译工作流对话。对话用于定位需求；能力结论以当前源码、测试和运行结果为准。
- 本文是与上述 HEAD 及审计开始时工作区绑定的审计快照，不是 Provider 可用性、语义质量或生产部署证明。

## 有效需求与决策

- 长期目标是可扩展的多语言、多文本类型 AI 翻译工作流；当前范围仍聚焦日译中轻小说。代码与阶段状态必须区分事实、计划、未知和验证证据。
- API 向导的目标是只要求 API 名称、Base URL、协议、API Key、模型 ID 等必要输入；系统可可靠派生的值应自动处理。职责绑定应从已配置 API 列表中键盘选择，避免重复输入名称。现有 CLI 已有方向键 selector 和协议感知 API 池，但方案不能被视为真实端点、模型身份或能力已验证。
- 当前实施续接点是 R8b-1：逐个外发入口核对实际 payload、数据类别 grant、来源、协议、fallback 和读取凭据顺序。已通过的局部回归不代表整张矩阵完成。
- 用户明确允许产品让用户显式同意 HTTP。当前实现对将进入 Provider 子进程环境的公网 HTTP endpoint 逐项确认；用户输入 `yes` 允许本次运行使用。生成环境包含全部已分配职责和 fallback routes，所以确认不一定只对应单个阶段的实际请求。该同意不扩大 Provider 类别授权、模型来源资格、接收方授权或项目数据使用范围。
- Gemini Decision/Embedding 的生产收益仍须通过获准样本、独立标签与仲裁、用途授权、预算及预设 held-out 门槛验证。mock 结果不能替代真实服务或质量验收。

## 项目与部署现状

| 范围 | 当前证据 | 状态与边界 |
| --- | --- | --- |
| 交付形态 | `run_translator.py` 启动 `translator_cli.py`；当前产品是本地 Python CLI。 | `已实现`。没有 Web 服务、后台 worker 或已定义的生产服务部署目标。 |
| API | `api_protocols.py` / `api_protocol_client.py` 适配四种文本生成协议；`api_pool_store.py`、`api_pool_runtime.py` 和 `credential_store.py` 保存非秘密配置、系统密钥库引用和按 action 解析凭据。 | `已实现` 本地配置、路由、门禁和 loopback contract；实际用户 profile、Windows Credential Manager、Linux Secret Service/D-Bus 和真实 Provider 均未在本次检查中访问。 |
| 工作流 | `pipeline.py`、K5 知识候选与审核、逐话审校/发布、TM、metadata 和 EPUB candidate 入口已分阶段接入 CLI。 | `部分实现`。本地结构、权限、恢复和 mock 路径可测；当前试点仍缺 bundle-bound reviewed 全书知识、真实单话翻译和语义质量验收。 |
| 持续集成 | `.github/workflows/tests.yml` 在 Ubuntu 与 Windows 上使用 Python 3.14，运行依赖检查、单测与 loopback mock E2E。 | `已实现` 自动回归配置；这不是应用发布或生产部署流水线。 |
| 构建与打包 | 仓库没有 `pyproject.toml`、`setup.py`、Docker/Compose、Procfile 或服务部署清单。 | `未知` 安装分发与生产运维目标；不要据 CI runner 推断已部署。 |
| Python 依赖 | `requirements.txt` 包含 aiohttp、google-genai、numpy、openai、tokenizers、prompt_toolkit，以及 Linux keyring 条件依赖；只有部分直接依赖设有版本范围。 | 当前 `.venv` 为 Python 3.14.7，`pip check` 通过。仓库无锁文件；`pip-audit` 本机命令不可用，本次未安装工具或运行在线漏洞数据库检查。 |

## 本次验证

- `.venv\Scripts\python.exe -m pip check`：通过，`No broken requirements found`。
- `.venv\Scripts\python.exe scripts\run_unit_tests.py`：本次完整 runner 退出码 0。仓库同一工作树的当前开发记录包含可计数的最近结果：1,515 项运行、9 项 Windows 能力跳过、0 失败；本次运行没有保留 unittest 汇总行，因此不将该历史计数伪称为本次重新读出的计数。
- `.venv\Scripts\python.exe tests\run_tests.py`：本次 loopback mock runner 退出码 0；当前开发记录对应 7 项 E2E 通过。runner 仅启动本机 mock server，没有真实 Provider 流量。
- `.venv\Scripts\python.exe -m unittest tests.test_api_pool_runtime -k http -q`：4 项 HTTP runtime 用例通过，覆盖明确同意、拒绝先于凭据读取、未分配公网 HTTP route 与未加载 Embedding route。
- 对仓库中非临时目录 Python 文件运行 `py_compile`：通过。
- `.venv\Scripts\python.exe run_translator.py --help`：通过，入口公开 TUI 与 `--line-mode` 选项。
- `git diff --check` 与 34 份 Markdown 的仓库内相对文件链接检查：通过。
- GitHub Actions 当前工作树 hosted run、真实端点/账户、付费、配额、延迟、翻译质量、Notion、EPUB 阅读器和生产安装/部署均未在本次验证。

## 安全审阅范围与限制

- `已验证` 本地核对了 `api_pool_runtime.py`、`api_pool_store.py`、`api_protocol_client.py`、`pipeline.py`、`credential_store.py` 及 API/runtime 回归：公网 HTTP 默认拒绝；配置和 profile 不保存一次性同意；Provider 子进程只包含已分配职责/fallback routes；不加载的专用 Embedding route 不询问同意或读取其凭据；保存的 key 延迟到单 route 读取；URL 不接受 userinfo/query/fragment；统一 HTTP adapters 禁止重定向。
- profile 激活时生成子进程会包含所有已分配职责 routes；因此单次 HTTP 确认可能覆盖多个阶段可用的 route，不表示精确到单请求的授权。同意不替代数据类别 grant 和来源校验。
- `未验证` Codex Security 精确 diff 扫描未完成：扫描器要求工作树摘要覆盖完整未提交变更；其中包含用户明确排除、不可读取或哈希的 `downstream_freshness_ai_index_refreshed_2026-11-17.json`，本次提供排除后的摘要也被扫描器拒绝为与所选快照不符。未构造替代摘要或伪称完成扫描。以上是围绕 Provider 配置、HTTP、凭据和重定向的人工定向审阅，不是对其余 116 个变更文件的完整安全扫描；全职责授权矩阵仍待补齐。

## 清理与保留

- 根目录 `PROJECT.md`、`DEVELOPMENT_PLAN.md`、`TEST_INFRA.md`、`TEST_READY.md` 已说明自身为旧阶段或兼容入口，并链接到当前权威文档；`docs/decisions/README.md` 还引用历史需求以解释安全策略变化。它们仍有导航或历史依据，不删除。
- `.env`、`.venv`、`scratch/`、`temp_test/`、`temp_test_out/`、`temp_cli_workspace/` 和忽略的 `projects/` 内容均保留。它们可能包含凭据、测试状态或用户书籍数据，本次无清理需要。
- 没有发现可由当前代码引用、测试和文档共同证明已废弃且可安全删除的生产模块或依赖；不做依赖升级或仓库外数据清理。

## 未闭合风险与后续

| 事项 | 状态 | 影响与下一步 |
| --- | --- | --- |
| R8b-1 外发调用矩阵 | `部分实现` | 已覆盖终审、知识、metadata、D1、Embedding 等若干拒绝顺序；仍需逐入口核对 payload × grant × source/protocol × fallback，未确认前不扩大授权。 |
| K5 真实运行 | `未验证` | 需要当前 bundle 的知识候选、审核和发布证据及匹配 tokenizer/context/预算预检；真实 Provider 调用前须确认接收方和该 action 的授权。 |
| Gemini G3 | `计划` | 需要仓库外获准 development/held-out 样本、独立标注/仲裁、接收用途授权、预算和事前门槛；未通过前不改 D1 生产门槛或切换 Embedding snapshot。 |
| HTTP 传输 | `已实现` | 明文公网 HTTP 仅允许用户对当前活动 endpoint 明确确认后在本次 action 使用；这不提供 TLS 保护，也不能证明 endpoint 或网络路径可信。 |
| 跨平台与部署 | `未验证` | Windows CI/本地结果不验证 Linux Secret Service 会话、安装分发或生产部署。先确认新的交付目标，再设计相应验证。 |
| 依赖复现 | `部分实现` | 当前环境依赖一致，但无锁文件且依赖漏洞扫描工具不可用；如要求可重复安装/安全公告验证，需另定受支持平台和锁定策略。 |

## 结论

当前可确认的是本地 CLI 代码、自动化测试以及若干本地/loopback 工作流契约。没有证据支持宣称真实 Provider 试译、语义质量、Linux 用户密钥环或生产部署已验收。此次未删除模块、依赖或用户数据；提交时应纳入本任务相关的已修改源代码、测试和文档，并排除受保护 freshness JSON、忽略文件及项目运行数据。
