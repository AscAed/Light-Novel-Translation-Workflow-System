# 统一交互 CLI/TUI

## 当前实现

- `run_translator.py` 启动 `translator_cli.py`。交互终端使用菜单；显式 `--line-mode` 或非 TTY 使用逐行模式。
- 菜单与 slash 命令共享路由。路径上下文只存在于当前 CLI 进程，不写入项目配置。
- 本地动作包括 API profile 管理、来源/双版本检查、翻译计划预览与保存、计划模板/full-content review/审批、知识预算与候选审核、TM 检查，以及若干已有工作流脚本入口。
- 底层业务脚本通过固定 executable/argv 子进程调用，并以退出码处理失败；不通过 shell 拼接用户输入。
- full-content review 会在终端显示经哈希验证的本地 raw/AI/human 章节，并把逐项决定写入可恢复文件。它不发起 Provider 请求或创建审批回执。
- Provider 操作先做本地参数、route 和数据类别检查，再要求该动作规定的显式确认。测试使用 mock/synthetic 输入，不证明真实服务或人工内容审核。

## 数据与审批边界

- 计划、review template 和 approval receipt 绑定当前输入摘要；审批时重新验证计划、review 和 edition index。
- 中断的内容 review 可以续接；并发写入通过跨进程锁串行化。锁冲突会停止当前写入，调用方可在另一个会话完成后重新打开 review。
- 输出文件按底层契约 create-only 或原子更新。SourceArchive 保持来源数据边界，审核工作文件不得覆盖来源输入。
- reviewer 标签是调用方声明，不是身份认证。

## 剩余验收

- `未验证` Ubuntu TTY、Linux Secret Service 和其他终端模拟器。
- `未验证` 真实 Provider endpoint、真实账户、费用、作品数据和翻译质量。
- `计划` 完成跨平台交互验收后，再评估是否需要可安装分发包；当前仓库没有 GUI 或云端服务。

详细历史增量见[统一 CLI 交接归档](history/2026-12-07-pre-refactor/2026-11-22-unified-cli.md)。
