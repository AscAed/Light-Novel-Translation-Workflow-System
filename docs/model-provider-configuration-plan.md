# 模型与 API 配置

本页描述本地配置边界，不证明任何外部 endpoint 当前可用。profile schema 和请求行为以 `api_pool.py`、`api_pool_store.py`、`api_pool_runtime.py`、`credential_store.py` 及测试为准。

## 配置路径

- `scripts/configure_api_pool.py` 管理本地 API profile；profile 数据结构和兼容迁移由 `api_pool.py` 校验。
- `api_pool_store.py` 负责本地 profile 持久化；`credential_store.py` 通过操作系统凭据设施处理密钥。不要把密钥写入 profile、仓库或 `.env.example`。
- `api_pool_runtime.py` 根据明确的职责 binding、endpoint、协议和能力记录构造运行时 route。
- `.env.example` 仅说明变量名和默认关闭的授权策略。`PROVIDER_DATA_POLICY` 默认 `{}`，表示不授权外发数据。
- `TRANSLATORAI_API_PROFILE_PATH` 可用于指定 profile 路径；不要把指向真实私有 profile 的值写入 tracked 配置。

## 请求门禁

一次外部请求至少要核对：

1. 当前工作流、route、请求模型、endpoint 和协议与 profile binding 一致。
2. 模型来源/能力证据满足该职责要求；未知来源按运行时规则处理。
3. 本次将发送的数据类别已由 `PROVIDER_DATA_POLICY` 明确授权。
4. 传输方式、项目数据范围、预算和用户对该请求的单独授权均已确认。

传输同意不能替代数据授权。模型目录匹配不证明中转服务实际使用该上游模型。未知请求状态不得自动重发；先按对应工作流的 intent/checkpoint 流程对账。

## 当前限制

- `已实现` profile 支持按职责配置 endpoint、协议、来源和数据类别；请求适配覆盖 Chat Completions、Responses、Anthropic Messages 与 Google Interactions 文本/结构化 JSON 路径。
- `未实现` 当前适配器不覆盖 streaming、tools、多模态生成和事件流。
- `未验证` 本轮未连接或请求任何真实 Provider；账户、模型映射、限额、费用和质量均未知。
- `未验证` 真实凭据与用户 profile 不属于本次审计读取范围。
- profile 配置向导、官方模型目录和离线 capability 记录是不同证据层；只有实际 route 和运行时合同测试能说明本地适配行为，不能据此声称外部服务兼容。

详细审核策略见[安全记录](security-notes.md)、[知识库治理](knowledge-governance.md)和[翻译流程](translation-workflow.md)。
