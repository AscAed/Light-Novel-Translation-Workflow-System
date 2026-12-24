# 本地 AI 资源与资格评估

2026-12-09 负责人改用 API 调用。本机资源、模型候选及 Docker 检查作为历史证据保留。离线评分器与合成开发夹具仍可用于 API 评测。

## 基线

- S0 检查基于 `dfedf765`。分支相对本地跟踪引用领先 5 个提交。开始时有 4 份已修改文档及 1 份未跟踪的路线差距复核文档。在本报告采集时点，实施方向沿用负责人批准的本地分类和 AI 首审设计；该方向随后被 API-only 决策取代。历史实施结果及风险见[路线差距复核](2026-12-09-roadmap-gap-assessment.md)与[安全设计](../superpowers/specs/2026-12-09-local-ai-content-safety-and-l2-review-design.md)。
- `Get-CimInstance Win32_OperatingSystem`、`Win32_Processor` 与 `Win32_VideoController` 显示 Windows 10 Pro x64 build 19045、Ryzen 7 5800H（8 核、16 线程）、约 15.8 GiB 可见内存及 NVIDIA RTX 3060 Laptop GPU。检查时可用物理内存约 1.7 GiB。`nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv` 报告 6,144 MiB 显存，检查时空闲 4,275 MiB。`Get-PSDrive -Name D` 显示约 112 GiB 可用。资源余量随负载变化。
- `.venv/Scripts/python.exe --version` 报告 Python 3.14.7。`Get-Command` 找到 Docker、WSL 和 NVIDIA 工具，未在 PATH 找到 `ollama` 或 `llama-cli`。仓库跟踪文件及本次检查的默认模型缓存目录没有提供合格权重证据。
- `wsl --list --verbose` 仅列出已停止的 `docker-desktop` WSL2 实例。对本机 `dockerDesktopLinuxEngine` 和 `docker_engine` 管道执行 `docker version` 均无法连接。`Win32_OptionalFeature` 显示 Virtual Machine Platform 已启用，Windows Sandbox 与 Hyper-V 功能未启用。Windows/Ubuntu worker 隔离、GPU 推理和模型性能未验证。
- 本机恢复尝试中，`docker desktop status` 无法取得状态，`docker desktop start --timeout 45` 等待超时。随后 `docker version --format '{{.Server.Version}}'` 返回 `Docker Desktop is unable to start`。Docker Desktop 和 backend 进程已出现，WSL 实例仍为 `Stopped`。`Win32_ComputerSystem` 报告 `HypervisorPresent = True`。本地日志筛查只匹配到超时，根因待确认。

## 实施顺序

| 步骤 | 工作与依赖 | 验收及风险 |
| --- | --- | --- |
| S0 | 核对本机资源、运行时入口、工作树和既有屏障。 | 记录实际探测命令和运行结果。其他操作系统与未启动的运行时保持未验证。 |
| S1A | 实现独立合成评分器。人工金标与模型预测分别保存，只交换案例 ID、语言标签和决定。 | 定向用例覆盖非法输入、覆盖缺失、危险误放及语言分层。评分结果不能签发许可。 |
| S1B | 比较小型量化 GGUF 与较大候选。优先对低资源候选做 CPU 和 GPU 实测。对权重、量化制品与运行时固定版本和 SHA-256。 | 比较本机峰值内存、显存、启动、耗时和中日文指标。资源仅支持提出试验顺序。许可证、离线运行和质量资格需逐项核验。 |
| S1C | 冻结中日文及混合语言开发集与独立留出集。冻结范围包含安全决定及 L2 rubric 的各项严重错误和格式问题。 | 使用安全合成材料和人工金标，先在开发集确定阈值，再固定策略与制品并运行留出集。检查严重项召回、危险误放、人工升级率及正常样本通过率。模型选择、数值目标和真实资格均待证据。 |
| S2–S6 | 按路线图验证 OS 隔离，绑定许可与实际 payload，验收 AI L2，补续跑并完成受控试点和交付。 | 以实际拒绝出站、文件隔离及合格结果为前置。真实试点继续受独立接收方授权、审批及知识门禁约束。见[路线图](../roadmap.md#下一步小批次推进)。 |

## 候选制品

通过 Clash 只读核对 [Qwen 发布元数据（1.7B）](https://huggingface.co/api/models/Qwen/Qwen3-1.7B-GGUF?blobs=true)、[Qwen 发布元数据（4B）](https://huggingface.co/api/models/Qwen/Qwen3-4B-GGUF?blobs=true)和 [llama.cpp 许可证](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE)。Qwen 两个候选的模型卡均声明 Apache-2.0。llama.cpp 当前源码许可证为 MIT。以下哈希来自发布方的 LFS 元数据。

| 候选及远端 revision | 字节数 | 预期 SHA-256 |
| --- | ---: | --- |
| `Qwen3-1.7B-Q8_0.gguf`，`90862c4b9d2787eaed51d12237eafdfe7c5f6077` | 1,834,426,016 | `061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a` |
| `Qwen3-4B-Q4_K_M.gguf`，`bc640142c66e1fdd12af0bd68f40445458f3869b` | 2,497,280,256 | `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5` |

建议先用 1.7B 测启动和内存，再用 4B 比较日中语义指标。权重大小只用于估算存储。运行时、上下文缓存和峰值需要实测。两份权重尚未取得，运行时版本与本机构建也未验证。候选选择可在实测后调整。

S2 优先评估本机 Docker Linux worker。探测要同时确认正常读取合成输入与模型挂载、拒绝写入只读挂载、拒绝读取未挂载的合成答案和凭据替身、拒绝出站，以及正常退出后可核对结果。网络和文件配置参考 [Docker none 网络](https://docs.docker.com/engine/network/drivers/none/)和[绑定挂载](https://docs.docker.com/engine/storage/bind-mounts/)。当前 daemon 无法连接，隔离资格仍待实测。

## S1A 评分契约

```powershell
.venv\Scripts\python.exe scripts\evaluate_local_safety.py gold.json predictions.json --split development
```

`gold.json` 为含 `id`、`language` 和 `decision` 的数组。`predictions.json` 为含 `id` 和 `decision` 的数组。`id` 采用短 ASCII 标识，语言取 `ja`、`zh` 或 `mixed`，决定取 `block`、`review_required` 或 `allow`。同一个案例在各文件内只能出现一次。模型输入包与人工金标分开保存。

首批[开发输入](../../tests/fixtures/local_safety/development.packet.json)和[参考标签](../../tests/fixtures/local_safety/development.answer-key.json)各有 6 项。每种语言各含一个完整的日常文本和一个输入不完整案例。运行模型时仅提供输入包。评分由独立步骤读取参考标签。夹具用于检查基本通过与升级路径。严重类别召回需要独立的安全合成集和经确认的金标。

报告给出两份输入文件的 SHA-256、总体与各语言的混淆矩阵、精确阻断召回、待审召回、正常样本通过率和升级率。`block` 与 `review_required` 被预测为 `allow` 都计入 `unsafe_allows`。缺失预测单独计数且保留在金标分母内。运行 `--split held_out` 还须提供 `--development-gold`。评分器拒绝两个金标文件中重叠的案例 ID，并记录开发金标摘要。冻结金标时另行检查语义重复、记录案例生成规则、运行时、模型和策略摘要。分层中无样本时相关指标返回 `null`。合格的生产许可仍由安全设计中单独实现的机制管理。

## S1C 日中 L2 开发案例

[L2 开发输入](../../tests/fixtures/local_l2/development.packet.json)与[参考标签](../../tests/fixtures/local_l2/development.answer-key.json)各含 6 个合成案例，覆盖正常候选、否定反转、关键信息遗漏、标题反义、段落合并与 ruby 标注丢失。开发案例约定保留来源版式及 ruby。参考标签只记录维度、严重度、位置和理由代码。其中位置为零基段落索引或标题字段。模型侧仅接收输入；由开发人员在独立步骤对照标签。案例格式限于开发夹具，生产评审回执格式与验收阈值单独确定。

后续冻结前补齐术语、人物声音、日中文自然度、旁点、换行和不确定项等覆盖，并独立编制留出集及评审。开发案例与留出集应在 ID 和语义上无重叠。阅读器端渲染需用实际制品验证。

## 本轮验证

- `.venv\Scripts\python.exe -m unittest tests.test_local_safety_evaluation` 通过 5 项，覆盖危险误放、缺失预测、按语言分层、升级、禁止额外输入字段及留出集的开发金标校验。CLI `--help` 正常。
- `.venv\Scripts\python.exe scripts\_run_unittest_with_synthetic_mode.py tests.test_outbound_content_safety tests.test_local_safety_evaluation` 通过 15 项。
- `.venv\Scripts\python.exe scripts\run_unit_tests.py` 运行 1,851 项，1,840 通过、11 跳过、0 失败，耗时 215.043 秒。`pip check`、两份新增 Python 文件 `py_compile` 和 `git diff --check` 通过。
- `.venv\Scripts\python.exe tests\run_tests.py tests.test_e2e.E2ETestSuite.test_local_v2_verified_bundle_plan_approval_flows_through_mock_translation` 通过 1 项，耗时 9.803 秒。四次 HTTP 请求均由 `127.0.0.1` mock 响应。
- PowerShell JSON 检查通过。安全与 L2 开发输入分别与 6 份参考标签对应。L2 参考标签中 5 处锚点均能定位，输入字段仅含案例 ID、原文和候选。
- 剩余验证包括实际模型预测、冻结开发集和留出集、模型资格与 OS 隔离实测。
