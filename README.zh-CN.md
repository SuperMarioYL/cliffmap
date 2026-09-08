[English](./README.md) · [Website](https://cliffmap.lei6393.com) · [GitHub](https://github.com/SuperMarioYL/cliffmap)

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/presentation/hero-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="./assets/presentation/hero-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./assets/presentation/hero-dark.svg">
  <img src="./assets/presentation/hero-light.svg" width="960" alt="Hero diagram">
</picture>

# cliffmap

**找出值得进一步验证的上下文长度。**

cliffmap 在不同目标上下文长度重复编码任务集，将评分结果分别汇总为工具调用与代码编辑曲线。

## 为什么需要它

配置中的上下文上限无法说明任务成功率。保持任务不变、增加干扰文本，可以观察结果如何变化；保存 JSON 后无需再次推理即可调整阈值。

- **分别看任务类别** — 工具调用与代码编辑曲线分别保留。
- **调整阈值** — 保存的曲线无需推理即可重新生成报告。
- **保留原始响应** — probe JSON 保留任务、评分与 prompt 计数。

## 架构

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/presentation/architecture-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="./assets/presentation/architecture-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./assets/presentation/architecture-dark.svg">
  <img src="./assets/presentation/architecture-light.svg" width="960" alt="Architecture diagram">
</picture>

预设选择任务和长度；按词数估算的填充器构造 prompt，OpenAI 兼容客户端请求响应，任务评分器判定 Pass 或 Fail。metrics 按采样长度汇总通过率，把首个低于阈值乘以最短长度基线的点报告为 cliff。

| 组件 | 职责 |
| --- | --- |
| `Preset + task battery` | cliffmap/config.py; tasks.py |
| `Prompt padding` | cliffmap/context_padder.py |
| `Server + grading` | cliffmap/probe.py |
| `Curves + report` | cliffmap/metrics.py; report.py |

## 安装与快速上手

使用仓库清单声明的运行时版本。以下源码安装步骤可复现随仓示例。

```bash
git clone https://github.com/SuperMarioYL/cliffmap.git
cd cliffmap
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

需要 Python 3.12+；示例评分完整手写响应，并渲染已有 fixture 曲线。

```bash
python3 examples/presentation_demo.py
```

## 实际运行示例

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/presentation/process-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="./assets/presentation/process-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./assets/presentation/process-dark.svg">
  <img src="./assets/presentation/process-light.svg" width="960" alt="Process diagram">
</picture>

The addition response passes; fixture curves render with their configured 70% baseline threshold.

```text
ce-add	patch_passes_tests	Pass
╭────────────────────────────── cliffmap report ───────────────────────────────╮
│ DeepSeek-V4-Flash Q4_K_XL  |  4x RTX 3060 12GB                               │
╰──────────────────────────────────────────────────────────────────────────────╯
  tool call  (baseline 0.857, threshold 70% -> cutoff 0.600)
┏━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━┓
┃ length ┃    pass@1 ┃ bar                      ┃ status     ┃
┡━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━┩
│    ~8k │ 0.857 (7) │ █████████████████████░░░ │ ✓ baseline │
│   ~16k │ 0.857 (7) │ █████████████████████░░░ │ ✓ baseline │
│   ~32k │ 0.857 (7) │ █████████████████████░░░ │ ✓ baseline │
│   ~64k │ 0.714 (7) │ █████████████████░░░░░░░ │ ok         │
│   ~96k │ 0.571 (7) │ ██████████████░░░░░░░░░░ │ ✗ CLIFF    │
│  ~128k │ 0.429 (7) │ ██████████░░░░░░░░░░░░░░ │ ✗ below    │
│  ~140k │ 0.429 (7) │ ██████████░░░░░░░░░░░░░░ │ ✗ below    │
│  ~192k │ 0.286 (7) │ ███████░░░░░░░░░░░░░░░░░ │ ✗ below    │
│  ~256k │ 0.143 (7) │ ███░░░░░░░░░░░░░░░░░░░░░ │ ✗ below    │
└────────┴───────────┴──────────────────────────┴────────────┘

  code edit  (baseline 0.875, threshold 70% -> cutoff 0.612)
┏━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━┓
┃ length ┃    pass@1 ┃ bar                      ┃ status     ┃
┡━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━┩
│    ~8k │ 0.875 (8) │ █████████████████████░░░ │ ✓ baseline │
│   ~16k │ 0.875 (8) │ █████████████████████░░░ │ ✓ baseline │
│   ~32k │ 0.875 (8) │ █████████████████████░░░ │ ✓ baseline │
│   ~64k │ 0.750 (8) │ ██████████████████░░░░░░ │ ok         │
│   ~96k │ 0.750 (8) │ ██████████████████░░░░░░ │ ok         │
│  ~128k │ 0.625 (8) │ ███████████████░░░░░░░░░ │ ok         │
│  ~140k │ 0.500 (8) │ ████████████░░░░░░░░░░░░ │ ✗ CLIFF    │
│  ~192k │ 0.375 (8) │ █████████░░░░░░░░░░░░░░░ │ ✗ below    │
│  ~256k │ 0.250 (8) │ ██████░░░░░░░░░░░░░░░░░░ │ ✗ below    │
└────────┴───────────┴──────────────────────────┴────────────┘

╭─────────────────────────────────── cliff ────────────────────────────────────╮
│ DeepSeek-V4-Flash Q4_K_XL: tool-call cliff at ~96k; code-edit cliff at ~140k │
╰──────────────────────────────────────────────────────────────────────────────╯
DeepSeek-V4-Flash Q4_K_XL: tool-call cliff at ~96k; code-edit cliff at ~140k
```

完整命令与输出保存在 [docs/demo-results.json](./docs/demo-results.json). 输入和复现代码均随仓提供。

![已有终端录制](./assets/demo.gif)

保留已有录制供参考；上方文字示例给出当前可复现的操作。

## 用法

安装后在仓库根目录运行以下命令；处理自己的数据时替换相应路径。

```bash
cliffmap tasks list
cliffmap report examples/deepseek-v4-flash_results.json --threshold 0.60 --markdown cliff_report.md
# With your own running inference server:
cliffmap probe --preset examples/deepseek-v4-flash.yaml --server http://localhost:8080 --lengths 8k,16k,32k -o results.json
cliffmap report results.json
```

## 配置

预设定义 model_id、display_name、quant、hardware_note、server、lengths、threshold、max_tokens、temperature 与可选 task_ids。阈值默认 0.70，max_tokens 默认 512；服务器容量须覆盖所选 prompt。预设标签用于描述实验，不会自动核实部署。

## 集成与职责分工

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/presentation/integrations-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="./assets/presentation/integrations-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./assets/presentation/integrations-dark.svg">
  <img src="./assets/presentation/integrations-light.svg" width="960" alt="Integrations diagram">
</picture>

根据工作流选择输入与输出路径。本文本地示例验证其中明确说明的子流程。

| 路径 | 已实现职责 |
| --- | --- |
| YAML presets | Model labels, tasks and lengths |
| Chat completions | Configured inference server |
| Task responses | Tool-call matching or Python grading |
| JSON curves | Saved results and threshold re-evaluation |
| Markdown / terminal | Rendered report |

## 限制与后续方向

- 随仓曲线属于示例数据，不是对其中模型或硬件的已验证基准。
- 填充以词数近似 token。cliff 是采样点的阈值越界，不是精确通用上限；基线取最短采样长度。
- 代码编辑评分会在进程内执行提供的 Python，不是安全沙箱；应检查响应或在隔离环境运行。服务错误也会被判为失败，归因到模型质量前须检查。

更多任务集、多轮会话模拟与独立验证的服务适配器属于后续方向。

## 许可与贡献

许可见 [LICENSE](./LICENSE). 反馈问题时请提供最小输入、执行命令和实际输出。
