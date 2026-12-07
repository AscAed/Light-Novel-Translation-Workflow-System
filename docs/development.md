# 开发与验证

开发环境、命令和可复现验证以本页为准。CI 定义见 `.github/workflows/tests.yml`；阶段或作品数据状态见[项目现状](project-status.md)和[路线图](roadmap.md)。

## 环境

- 支持矩阵：仓库 CI 当前配置 Windows/Ubuntu 与 Python 3.14。
- 当前本机验证环境：Windows、Python 3.14.7、项目 `.venv`。
- 直接依赖：`requirements.txt`。项目没有 lock 文件；其中多项依赖未设版本上限，跨时间安装不保证得到相同解析结果。
- Windows 的 Linux 条件依赖 `keyring` 不适用；它未安装不表示 Windows 环境不完整。

新建环境：

```powershell
py -3.14 -m venv .venv
```

依赖安装访问外网时，按仓库代理约定在同一个 PowerShell 进程中设置代理后运行：

```powershell
$env:HTTP_PROXY = 'http://127.0.0.1:7897'
$env:HTTPS_PROXY = 'http://127.0.0.1:7897'
$env:ALL_PROXY = 'socks5://127.0.0.1:7897'
$env:NO_PROXY = 'localhost,127.0.0.1,::1,192.168.0.0/16,10.0.0.0/8,.gitee.com'
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

不要把用户 profile、API Key 或 `.env` 内容放进命令记录、测试输出或 Git。

## 常用命令

```powershell
# 检查依赖元数据与 CLI 入口
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe run_translator.py --help

# 全量单元测试，不含依赖 mock server 的 E2E 模块
.\.venv\Scripts\python.exe scripts\run_unit_tests.py

# 启动 loopback mock server 并运行 E2E
.\.venv\Scripts\python.exe tests\run_tests.py

# 变更复核
git diff --check
```

`tests/test_e2e.py` 需要 runner 创建本机 mock server；不要直接把该模块当作自包含测试。测试日志中的负向响应和故障注入不代表测试失败，最终以 unittest 汇总及进程退出码为准。

## 本轮验证

- `依赖` 当前 Windows 环境 `pip check` 通过。已检查版本：`aiohttp 3.14.5`、`google-genai 3.7.0`、`numpy 2.5.5`、`openai 3.50.0`、`tokenizers 0.23.3`、`prompt_toolkit 3.0.53`、`hf-xet 1.8.0`。
- `平台` `keyring` 按 `sys_platform == "linux"` 条件安装，本次 Windows 环境未安装；Linux 条件依赖未在本机核验。
- `范围` 本轮不调用真实 Provider，不读取作品正文，不运行部署或线上服务。
- `单元测试` `scripts/run_unit_tests.py`：1,808 项，11 项跳过，0 失败，退出码 0。
- `E2E` `tests/run_tests.py`：7 项 loopback mock 测试通过，退出码 0，用时 266.683 秒。
- `定向测试` `tests.test_story_summary_review` 29 项通过；`tests.test_translation_plan_content_review` 8 项、1 项跳过；`tests.test_recover_legacy_synthesis_checkpoint` 10 项、1 项跳过。跳过项由当前 Windows 符号链接能力限制。
- `静态检查` 44 个变更 Python 文件编译通过；`pip check`、`run_translator.py --help`、`git diff --check` 通过。
- `文档` 全仓 Markdown 本地链接目标检查覆盖 482 个文件、1,426 个链接，0 个失效目标。
- 发现、修复和验证边界汇总于[2026-12-07 项目自检](audits/2026-12-07-project-self-check.md)。

## 配置与数据

- API profile、授权和 route 设置见[模型与 API 配置](model-provider-configuration-plan.md)及 `.env.example`。
- Provider 请求需要明确的数据类别授权；测试里的随机 key 仅用于本机 mock。
- 作品数据位于本地项目目录。改变来源、episode 或 review artifact 前先核对哈希与 lineage，避免用旧回执覆盖新数据。
- 历史验证记录保存在[历史文档区](history/README.md)，其依赖版本和测试数量只代表各自记录日期。
