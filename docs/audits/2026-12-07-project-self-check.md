# 2026-12-07 项目自检

## 范围与基线

- 工作树：`codex/translation-workflow-audit-20261117`；开始整理时 HEAD 为 `b0978ff`，本地领先跟踪分支 4 个提交。最终本地提交由 Git 历史确认。
- 依据：三段引用对话、当前源码与测试、`.github/workflows/tests.yml`、`requirements.txt`、运行时命令及仓库文档。
- 检查了核心翻译、知识提取/审核、恢复脚本、CLI 和数据授权代码；依赖、运行时、CI、文档链接及变更范围也纳入复核。
- 未读取 `projects/`、小说正文、译文、个人 API profile 或凭据；未调用真实 Provider，也未启动部署服务。

## 发现与处理

| 优先级 | 问题与影响 | 处理 | 状态 |
| --- | --- | --- | --- |
| `P1` | 全书摘要合成记录新增批次策略字段，但摘要来源校验拒绝这些字段，导致合成结果无法进入摘要审核模板。 | 校验器接受并验证 `candidate-cap-v1` 与 1–32 候选上限；增加从合成记录到审核模板的合成回归。 | `已验证` |
| `P2` | 内容审核先检查文件哈希、后原子替换；并发进程可能同时通过检查并覆盖另一审核者的决定。 | 使用稳定侧车锁串行化跨进程审核写入，并增加 multiprocessing 竞争测试。 | `已验证` |
| `P2` | 恢复脚本先解析候选目录再检查重解析点，符号链接或目录联接会变成目标路径，失去对用户输入链接的检查。 | 解析前拒绝输入目录重解析点；解析后仍验证目标目录及运行身份绑定。增加链接回归测试。 | `已验证` |
| `P2` | 多份状态、开发与计划文档不断累积逐日记录，当前事实与旧快照难以区分。 | 新建短版权威文档，将 8 份旧长文档归档到日期目录，更新 632 个相对链接，保留原历史记录。 | `已实现` |

## 环境与交付检查

- 当前环境：Windows、Python 3.14.7、项目 `.venv`；`pip check` 通过，`run_translator.py --help` 通过。
- CI 配置覆盖 `ubuntu-latest`、`windows-latest` 和 Python 3.14。仓库没有 `pyproject.toml`、打包配置、依赖锁文件或已发现的应用/云端部署清单。
- `requirements.txt` 仍未锁版本。本轮未升级依赖：本机依赖检查无冲突，也没有确认过时或不兼容依赖的证据；Linux 条件依赖未在本机验证。
- 工作区有多个既有功能、环境和文档修改；提交前按完整状态和暂存差异复核。忽略的 `.venv`、Serena 缓存和本机私有配置未纳入版本控制。

## 验证结果

- 初始自检快照：完整单元测试 1,808 项、11 项跳过、0 失败；loopback mock E2E 7 项通过，约 267 秒。
- 定向测试：`story_summary_review` 29 项通过；`translation_plan_content_review` 8 项、1 项跳过；恢复脚本 10 项、1 项跳过。
- 44 个变更 Python 文件编译通过；依赖检查、CLI 帮助、`git diff --check` 通过。
- Markdown 本地链接目标检查结果见[开发与验证](../development.md)。
- 测试使用合成数据和本机 mock。测试通过不证明真实 Provider 可用、作品语义质量合格或生产部署可运行。

## PR #71 review 跟进

- 复核基线：分支 `codex/translation-workflow-audit-20261117`，HEAD `8f9f51b5ffe0a2eae05850ab96a1fdad0ef3aa17`。Codex review 的 3 条活动意见均对应当前代码问题。
- `已修复` `api_protocol_client.py`：按网络块读完响应后再解析 JSON，并持续执行 16 MiB 总量限制，避免一次 `read(n)` 只收到首块时误判为完整响应。新增分块 loopback HTTP 回归。
- `已修复` `scripts/generate_metadata_translation_candidate.py`：适配没有 `close` 方法、同步关闭及异步关闭的客户端；关闭也失败时保留原始生成异常。新增对应回归。
- `已修复` `scripts/review_knowledge_candidates.py`：将超预算候选按实际 tokenizer 和请求预算拆成完整覆盖的证据包，逐包校验并保存 checkpoint，再保守汇总候选决定。报告校验会重建并核对分片决定；恢复测试确认无需重复调用 Provider。
- 同轮保留 7 个跨平台测试修正，针对 Windows/Unix 临时路径和 profile 配置差异。
- 跟进验证：完整单元测试 1,811 项、11 项跳过、0 失败；loopback mock E2E 7 项通过，用时 236.547 秒；上述 3 个修复模块共 82 项定向测试通过。负向 E2E 子进程失败是被测试断言的预期场景，不计作 unittest 失败。
- 仅使用合成数据和本机 mock；没有调用真实 Provider、读取作品正文或验证生产环境。当前提交的 hosted CI 结果应以 GitHub 对应 commit 的工作流记录为准。

## 未验证与后续边界

- 未发现仓库内有 Web、应用安装包、容器编排或云平台部署配置；实际目标环境及生产运行未知。
- Provider endpoint、账号额度、凭据、模型映射、外发授权和真实翻译质量未验证。
- 作品级 K5-5 状态只知截至 2026-12-02 的历史记录；本轮未访问作品目录，当前状态未知。
- 初始自检没有触发 hosted CI；本轮后续提交的 CI 状态按推送后的精确 commit 查询。Windows 本机验证不覆盖 Linux Secret Service 和未锁定依赖的未来解析组合。
- 上述 PR 状态描述只记录各自查询时点；审批、CI 和合并状态以 GitHub 当前记录为准。
- 先前对 `b0978ff` 的 Codex Security 扫描因审查 artifact 不可用而未完成（0/40 receipts）；该失败不代表扫描通过，本轮变更也没有独立安全扫描结论。
