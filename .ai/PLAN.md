# 项目维护计划

## 长期目标

- `已实现` 以来源 lineage、review、approval 和 create-only 边界维持可追溯翻译流程。
- `部分实现` 支持 local v2 原创材料进入与正式 bundle 绑定的计划、审核、审批和翻译执行。runner loopback 已验证，真实 Provider 和独立质量验收仍待完成。
- `未知` 真实 Provider 的服务能力、作品质量和部署目标须以当次验证为准。

## 阶段与验收

| 阶段 | 状态 | 任务和依赖 | 可检查验收 |
| --- | --- | --- | --- |
| 基线与工具 | `已验证` | 恢复工作区、交接、规则、源码和可用 AI 工具；不读密钥 | Git 状态已记录；只把会话/工具记录当线索，当前代码与测试作事实 |
| L1 来源目录 | `已验证` | local v2 schema、导入、来源 lineage | local catalog、归档摘要和 Kakuyomu 兼容测试通过 |
| L2 双版本 | `部分实现` | 从冻结来源生成 AI/人读版；依赖 L1 | validator 与 manifest 验证；待 API 日中评审资格、格式与渲染检查；低置信或冲突时升级人工 |
| L3 bundle | `已验证` | raw/AI/human bundles 与 loader freshness；依赖 L2 | local catalog/正文变化、缺话、派生产物过期均被拒绝 |
| L4 计划审批 | `部分实现` | 从 bundle 派生计划，复用 review/approval 并用合成知识跑通选话、草稿和恢复。依赖 L3 | 真实流水线连接 loopback，双话中只写所选一话，缺知识不启动，同一 run 恢复不重译。Windows 行模式 TTY 已分别实测取消与确认执行 |
| L5 真实试点 | `计划` | 人工与配置所有者完成必要确认后，按现有门禁执行 | 可得的来源、审批、usage、费用、失败与 review 证据；金额上限按用户决定不设置 |
| L6 质量交付 | `计划` | 独立双语评估、返工和阅读器/格式验证；依赖试点结果 | 盲评/仲裁记录、分项质量和交付产物验收 |

## 当前迭代

- `已验证` local bundle-backed 计划审批入口：实现、相关定向测试、loopback E2E 及文档/交接已完成。
- `已验证` `local-bundle-translation-run` 与会话 `translation-run` 分流、预检和独立确认已接通。续办发现流水线用所选话目复验全书摘要，已修正为验证完整 bundle 来源并检查选话一致性。runner E2E 用合成知识、真实流水线和 loopback 验证缺失拦截、单话草稿、TM provenance 及同范围恢复。
- `已验证` local lifecycle 回归已覆盖 knowledge gate 拒绝、同 run 恢复；截至 2026-12-09，bundle/approval/CLI/Kakuyomu 定向回归为 223 项通过、1 项因 Windows symlink 能力跳过。CLI 另覆盖确认取消不加载 profile。
- `已验证` 2026-12-09 项目自检续验：单测 1,835 项，1,824 通过、11 跳过、0 失败；loopback E2E 8 项通过；依赖、CLI 帮助、Python 编译、Markdown 链接和 diff 检查通过。首轮一次 loopback 连接重置在隔离与全量复跑中未复现。详见 `docs/development.md`。
- `已验证` local bundle Windows TTY 取消 smoke：本地计划预检通过后拒绝 Provider 确认，CLI 报告未调用 Provider 并正常返回菜单。
- `已验证` 执行范围显式选择：用户按 episode ID 选择本次运行话目，空输入取消；完整计划审批和全书知识摘要仍按全 bundle 校验，run scope 不能在恢复时更改。
- `计划` API L2 reviewer 的验收材料和格式；TTY smoke 使用 synthetic review/receipt 通过值，仅检验交互门禁，不是内容审核或审批证据。
- `计划` 配置所有者确认接收方、类别授权和 profile 日期异常；不读取密钥、不发送 Provider 请求。
- `计划` 为试点准备 bundle 绑定且已审核的全书 summary、chapter knowledge 和 glossary；当前忽略区没有 `Knowledge/`，runner 的合成回归已确认缺知识会拒绝。
- `部分实现` 负责人于 2026-12-09 将当前模型路线切换为 API。Provider 与七类发布入口已接入 fail-closed 门禁，API route、首次外发前审核与 L2 资格待确认。
- `已验证` local bundle CLI 和 runner 可在已有发布的情况下续跑显式选中的未发布话目。两话合成流程覆盖原审批复用、第一话保持字节一致、已发布话目和篡改拒绝，以及跨选话范围的 run 恢复拒绝。证据见[路线图 S4](../docs/roadmap.md#下一步小批次推进)。
- `已验证` 已按负责人“用现有的”选择对 JYQF/JOJO 固定合成探测；六次均未成功取得完整响应或 usage。S1 当前等待超时对账和 JOJO 路径核实，不自动重试。
- `已验证` S3 夹具盘点确认 Gemini 通用 answer key 含仓库可见 held-out 标签，且标签未经独立 reviewer 验证；local L2 仅有 development 数据。缺少隔离、独立核验的 held-out 金标。
- `部分实现` S3a request/result contract 与 development-only scorer 已落地：版本化 result schema `translatorai.api-l2-reviewer-result.development.v1` 校验正式 reviewer 的 3 个 stages、8 个 publication checks、optimization potential 与临时 finding 维度；report v2 提供 verdict 计数，不推算无金标准支持的准确率。clean-case FPR 只按已审 clean case 计算，缺失/弃权另列。10 项定向测试、py_compile、CLI split 限制、7 份文档 101 个相对链接和 diff check 通过。无 API 结果，不能称作 API reviewer qualification。
- `已决定（方案 B）` 负责人选择建立版本化 API L2 finding taxonomy；待核准草案见[API L2 taxonomy v1](../docs/evaluation/api-l2-finding-taxonomy-v1-draft.md)。草案未接入 evaluator。生产 review policy 的 issue codes 仍是 run-scoped、运行方定义，不构成跨 route 统一 taxonomy。具体 taxonomy 定义、严重度、stage/check mapping、development 标签核验和评测阈值仍待质量验收。
- `已验证` 当前 L2 入口代码要求合格本地 AI reviewer，与负责人 API-only 决定不相容；先完成独立 API L2 资格器和 API-only 发送许可契约，再迁移正式 gate。该 gate 继续拒绝真实内容。

## 续办顺序

当前执行顺序以[路线图 S0–S6](../docs/roadmap.md#下一步小批次推进)及[API L2 评测契约](../docs/model-provider-configuration-plan.md#api-l2-资格评测契约计划)为准。S3a 的版本化 reviewer result contract 与描述性 scorer 已通过定向验证；负责人已选择 finding taxonomy 方案 B，待核准提案见[API L2 taxonomy v1](../docs/evaluation/api-l2-finding-taxonomy-v1-draft.md)。下一步由质量负责人审定 code 定义、严重度边界、stage/check 映射和冲突处理；通过后才扩展 evaluator/schema 并独立审核 development labels，在任何 held-out 前冻结 rubric/schema/threshold。独立保管与核验 held-out 尚无负责人。并行等待 S1 服务端状态/usage 对账和 JOJO 路径核实；未知超时状态未厘清前不得重试。S2 接收方、类别授权和合成评测许可未确认前不得发 API 评测请求。现有 Gemini 校准包仍是人工 reviewer 材料，不代表 API 模型资格。

### L0–L6 工作流背景

1. **基线对照**。读取引用会话的结论和当前 Git、CLI、测试及部署文件。以本地对象库和当前运行结果验证可见事实，远端事件保留原记录时点。
2. **L4 运行验收**。先用两话输入复现运行范围与全书知识范围冲突，再复用合成知识夹具跑通现有 runner。验收以定向红绿回归、单话草稿及 TM 绑定、同范围恢复和全量测试为准。
3. **L2 与 L5 前置**。核实接收方、类别授权及能力来源，用合成集验证 API 日中与格式评审。低置信、冲突及无法自动检查的呈现问题升级人工。满足首次外发审核后，准备全书知识与选中话知识，按当前 bundle 和计划摘要复验。见[本地试点验收输入](../docs/local-source-bundle-plan.md#试点验收输入)。
4. **L5 与 L6**。知识与审批就绪后按 episode ID 运行首话，记录实际 usage、价格可得性、错误和审核结果。先验收首话，再决定其余范围。双语评审和目标阅读器分别出具结果。部署方式在有明确交付目标后决定。

```mermaid
flowchart TD
    A[local v2 catalog 与来源归档] --> B[AI / 人读双版本]
    B --> C[verified book bundle]
    C --> D[bundle-backed translation plan]
    D --> E[内容 review]
    E --> F[approval receipt]
    F --> G[local bundle translation-run]
    G --> H[恢复与门禁回归]
    H --> I[API route 与合成评测]
    I --> J[首次外发审核与类别授权]
    J --> K[受控 Provider 试点]
    K --> L[独立质量与交付验收]
```

路线图和阶段证据以[项目现状](../docs/project-status.md)、[路线图](../docs/roadmap.md)、[本地来源方案](../docs/local-source-bundle-plan.md)及[开发与验证](../docs/development.md)为准。
