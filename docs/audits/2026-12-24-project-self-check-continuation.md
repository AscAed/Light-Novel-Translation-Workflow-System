# 2026-12-24 项目自检续审

## 范围与基线

- Checkout：`codex/translation-workflow-audit-20261117`，HEAD `d418ec745130e46c523dcc2f94b546b071ba5c3e`，相对本地远端跟踪引用 ahead 6。未 fetch，因此该 ahead 数只描述本地跟踪引用。
- 审阅开始时：32 个已修改 tracked 文件、18 个未跟踪路径。先核对状态，保留整批 mixed changes；没有暂存、提交、重置或清理。
- 入口与事实来源：`AGENTS.md`、`.ai/HANDOFF.md`、README、架构/状态/开发/路线图/决策/安全/API 配置文档、源码、测试、`.github/workflows/tests.yml` 和 `requirements.txt`。
- 架构审阅范围：API L2 taxonomy/evaluator/held-out runner/config/qualification receipt、单次 permit 与 intent ledger、pipeline logical-call binding、HTTP protocol、安全 gate、local-bundle run reservation，以及相关测试。
- 工具环境：采用 `docs/workspace-tools.md` 已记录的 2026-12-23 本地工具盘点和 Claude-Mem/Serena 恢复证据。本轮没有更改项目或用户级工具配置。

## 发现与处理

- 两个独立只读审查 slice 未发现可由当前差异支持的可复现发送门禁绕过、permit 重用、intent 越界绑定或恢复后重复发送缺陷。审查不能证明真实 Provider 行为或获批 permit 下的生产端到端调用。
- 调用关系复核确认 `issue_production_api_outbound_permit()` 尚无生产翻译 workflow caller；内容预检、API reviewer qualification 和 publication gates 继续 fail-closed。不能把 permit 核心或 loopback 成功称为生产发送路径已接通。
- route receipt、manifest 和审计材料是未签名本地 JSON，严格绑定可发现结构/摘要漂移，但不防同一用户篡改或回滚本地状态。该限制已由模型/API 配置计划记录；旧本地状态回滚不在已选 permit A 威胁模型。
- 复核未找到可安全删除的当前依赖或模块。旧本地 AI evaluator/fixtures 仍是离线历史证据；没有运行时 Provider 或生产调用者，保留可避免丢失既有校准材料。`requirements.txt` 没有锁文件，仓库也没有独立应用打包或线上部署清单；本轮没有无依据升级依赖。
- 修正文档入口的验证日期：README、项目现状、开发记录和 handoff 增加 2026-12-24 快照；既有 12 月 23 日及更早数字保留为各自历史运行记录，没有被覆盖或冒充本轮结果。

## 验证

- `.venv\Scripts\python.exe scripts\run_unit_tests.py`：2,012 项运行，11 项跳过，0 失败，284.804 秒，exit 0。
- `.venv\Scripts\python.exe tests\run_tests.py`：8 项 loopback E2E 通过，281.860 秒，exit 0。测试请求访问本机临时 mock server；其中 content-filter 拒绝日志属于预期的负向用例。
- `.\.venv\Scripts\python.exe -m py_compile <25 个从 diff/未跟踪文件枚举的 Python 路径>`：通过。
- `.\.venv\Scripts\python.exe -m pip check`：`No broken requirements found.`
- Markdown 检查：23 份修改/新增 Markdown 的相对本地链接目标均存在；该检查只验证目标存在，不验证 heading anchors。
- `git diff --check`：exit 0；Git 对少数既有 CRLF 文件提示后续可能规范化为 LF，没有 whitespace error。

## 限制与剩余工作

- 没有读取 profile/credentials、真实作品内容或 ignored run response；没有真实 API/Provider 请求、没有本地 AI 推理、没有部署或 reader/EPUB 验收。
- v4 synthetic calibration 仍只有 3/4 reviewer sidecars 通过严格校验；第 4 个 response 未保存，具体字段未知。9 个 run2 intents 均已消耗且不得重放；新 API batch 需要另行明确授权及 fresh packet/output/intents。
- qualification-specific frozen config、足量独立 held-out materials、完整 reviewer results、AI-blind one-shot route qualification、production issuer caller、bundle-bound reviewed full-book Knowledge，以及真实翻译和 AI/reader/EPUB 验收尚未完成。生产 content/reviewer/qualification/publication gates 继续 fail-closed。
- `.github/workflows/tests.yml` 在 Windows/Ubuntu Python 3.14 跑单测和 loopback E2E；这不是应用部署证据。未运行 CI 云端 workflow，也未核验远端分支/PR。
