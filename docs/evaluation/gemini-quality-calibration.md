# Gemini 质量评审者校准材料

## 状态与边界

- `已实现` 当前有一套原创日译中合成材料，分为 development 与 held-out 两个故事组；每组各含连续两话的日文源文、中文候选译文和必要的上一话上下文。
- `部分实现` split-only development 答案键标记错误及控制项；通用 `answer-key.json` 还混有 held-out 标签，不是独立、split-aligned 的 held-out key。空白 CSV 可记录匿名评审者的错误定位、严重度、信心及“信、达、雅”相关分项。
- `已实现` development 有独立 split-only 答案键 `tests/fixtures/gemini_quality_calibration/development.answer-key.json` 和离线评审分析器；分析工具不读取 held-out packet 或答案键。
- `未验证` 没有独立双语评审者完成盲评，未验证其能否检出植入的严重错误，也没有分歧仲裁或校准阈值。因此这只是可复跑的 E1 材料，不是人工金标、Gemini 模型质量结果或翻译质量证据。
- `边界` development/held-out 是**评审者校准**分组，不是 Gemini 模型训练、调参或泛化 split；两组都完全合成。它不验证真实轻小说分布，不调用 Google，不证明 D1/Embedding 2 效果。
- `边界` packet 与答案键都在同一 Git 工作树。盲评不由文件权限强制；只有当评审者拿到 packet 副本且不能访问仓库、答案键或其他评审结果时，才可称独立盲评。若不能确保隔离，应将流程记录为非盲探索。

## 材料位置

- `tests/fixtures/gemini_quality_calibration/development.packet.json`：development 两话，适合先校准 rubric。
- `tests/fixtures/gemini_quality_calibration/held-out.packet.json`：旧版 synthetic translation-review packet，含 2 个 case；它不是 API L2 packet，且缺少 `unit_id`。
- `tests/fixtures/gemini_quality_calibration/answer-key.json`：通用 key 的 items 包含 `dev-a-01`、`dev-a-02`、`held-b-02`，controls 包含 development 与 held-out case；它未声明 split，不能与 held-out packet 配对用于确认性评分。
- `tests/fixtures/gemini_quality_calibration/reviewer-form.csv`：空白评分表模板。每个错误发现一行；每个 case 至少有一行 `no_error` 或明确弃权记录。请在仓库外分别复制并填写。

`api_l2_held_out.validate_held_out_packet()` 要求不同的版本化 API L2 schema、held-out split、unit definition 和逐 case `unit_id`。2026-12-12 离线核验确认上述 Gemini held-out packet 与 `local_l2/development.packet.json` 均不符合 API L2 held-out contract；当前仓库没有可用于该 route 的合规 held-out packet/key。不要将旧 Gemini fixtures 改名或复制后称为 API L2 gold。

材料只使用本项目原创合成内容，没有从试点、公开作品、出版译文或模型输出复制文本。JSON 不含 API 配置、路由、模型身份、真实 endpoint、个人身份或作品数据。

## Windows 操作

在仓库根目录运行结构校验：

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_gemini_quality_calibration_fixture -v
.\.venv\Scripts\python.exe tests\run_windows_gemini_quality_calibration_tui_smoke.py
```

1. 在统一入口菜单选择“导出 Gemini development 盲评包”，或输入 `/gemini-quality-review-export`；提供仓库外的新建目录绝对路径并确认。命令只导出 development packet、空白 CSV 和 hash manifest；拒绝已存在目录，manifest 最后写入作为导出完成标记。不要把仓库本身或含答案键的路径交给评审者。
2. 评测负责人从导出目录分发 packet 和空白表给至少两名互不查看对方结果的日中双语评审者。此命令不导出 held-out 或答案键，但不能验证评审者是否可访问工作树、答案键或其他评审结果；若不能保证隔离，应记录为非盲探索。
3. 每位评审者各自复制空白表，使用不透明 reviewer ID；逐话记录错误/偏好/疑问/无错误、源文与译文位置、严重度和理由，并分开评价忠实、通顺与人物声音。不得用“雅”分抵销严重忠实错误。
4. 收齐并冻结独立表后，先用统一入口 `/gemini-quality-review-analyze` 或 `python scripts/evaluate_gemini_quality_calibration.py --review-form <CSV> --review-form <CSV> --output <新报告路径>`。输入 2-10 份已冻结的仓库外 CSV 路径，确认后再输入 `ANALYZE DEVELOPMENT CALIBRATION`。报告汇总植入严重错误检出率、所有植入项检出率、控制项误报、严重度/类别匹配、弃权、未匹配/多义发现、分项评分均值和判断一致度；报告不含源文/候选译文、理由、anchor 或原始 reviewer ID，且输出路径必须在仓库外并不存在。
5. 检查报告中未匹配/多义项并由独立仲裁者对照原始表、答案键和 packet 完成人工逐项仲裁；程序的锚点包含匹配仅作保守自动对齐，不能代替语义审阅。自动汇总不判定校准通过，不把均值当作正确金标，也不应覆盖原始评分表。
6. 将实际裁决与理由写入仓库外执行记录；不得改写原始评审表。
7. 若 development 的错误类型或 rubric 需要修改，保留旧版本并另建新 packet/key ID；不得根据 held-out 结果回头调 rubric。规则冻结后，评测负责人可将 held-out packet 单独交给未接触过答案键和 development 讨论的评审者。当前导出和分析命令均不提供 held-out 操作入口。

分析器只接受 `finding_type` 为 `error`、`no_error`、`abstain`、`preference`、`question` 的表格行；每个 development case 至少须有一个 `error`、`no_error` 或 `abstain` disposition。多个错误发现可逐行填写；同一 case 的三个维度评分须保持一致。只有规范化后的源文和候选锚点能唯一对齐到答案键锚点时才自动计为命中/控制项误报；其他错误以未匹配或多义计数保留。报告以评审者输入表 hash 做去标识化关联，但 hash 不是匿名性、身份或独立性的证明。

## 成本、验收与恢复

| 成本项 | 本地校验 | 人工校准 |
| --- | --- | --- |
| Provider/API 调用 | 0 | 0 |
| API 费用与数据外发 | 0 | 0 |
| 评审工作量 | 不适用 | 至少两名独立双语评审者；工时和费用待实测 |
| 仲裁 | 不适用 | 有分歧时由独立仲裁者处理；资源/费用待确认 |

E1 的材料交付验收是 schema、case/split、答案锚点与严重项契约测试通过。E1 的工具交付另要求 split-only 答案键、输入校验、匿名聚合、未匹配保留与排他输出测试通过。E1 的人工验收仍要求至少两份彼此独立的 development 表、严重项逐一核对、分歧仲裁和冻结后的评分说明；当前没有独立评审者提交的表单或人工结果，不能标记整项 E1 完成。

这些文件为只读评测材料，不改变运行时配置或正式产物。若发现材料错误，保留已分发版本和原始表，新增修订版并更新 hash/版本记录；不可静默覆盖已用于评审的 packet 或 key。
