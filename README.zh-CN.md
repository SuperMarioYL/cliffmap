<div align="right"><sub><a href="./README.md">EN</a>&nbsp;&nbsp;⇄&nbsp;&nbsp;<b>中文</b></sub></div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="./assets/hero-light.svg">
  <img src="./assets/hero-light.svg" width="880" alt="cliffmap — 测出你的本地模型上下文到底在哪里崩">
</picture>

<p align="center"><sub>cliffmap 是为 CN 模型开发者定位本地 coding agent 在哪里崩的分析器。</sub></p>

<p align="center">
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="license"></a>
  <a href="https://github.com/SuperMarioYL/cliffmap/releases"><img src="https://img.shields.io/github/v/release/SuperMarioYL/cliffmap" alt="latest release"></a>
  <a href="https://github.com/SuperMarioYL/cliffmap/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/SuperMarioYL/cliffmap/ci.yml?label=CI" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white" alt="python">
  <img src="https://img.shields.io/badge/Coding%20Agent-ready-5E5CE6" alt="Coding Agent">
  <img src="https://img.shields.io/badge/Agent-capability-8985FF" alt="Agent">
</p>

**DeepSeek 标称 360k 上下文，GLM 标称 1M —— 但你的 agent 早就悄悄崩了。cliffmap 测出它具体崩在哪个 token 数。**

<h2><img src="https://api.iconify.design/tabler:topology-star-3.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> 架构</h2>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/atlas-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="./assets/atlas-light.svg">
  <img src="./assets/atlas-light.svg" width="880" alt="架构：llama.cpp server -> probe（tasks × lengths，padder）-> metrics + report">
</picture>

新的原语是**悬崖曲线（cliff curve）**：针对某个 model × quant × 硬件配置，测出 `accuracy(context_length)` 函数，并定位悬崖点。任务保持*不变*，上下文长度*变化* —— 同一个 agentic 编码任务在 8k、16k、32k…… 被提问，外围用真实干扰代码填充。如果模型在 8k 还答对、到 96k 就错了，这个落差就是悬崖信号。整个系统只有两个进程：`cliffmap` CLI 与你已经在跑的 llama.cpp server。

<details>
<summary>目录</summary>

- [为什么做这个](#为什么做这个)
- [安装](#安装)
- [快速开始](#快速开始)
- [用法](#用法)
- [Demo](#demo)
- [配置](#配置)
- [对比 esengine/DeepSeek-Reasonix](#对比-esenginedeepseek-reasonix)
- [路线图](#路线图)
- [许可证](#许可证)
- [分享](#分享)

</details>

## 为什么做这个

在消费级 GPU 上跑 DeepSeek、Qwen、GLM 做 agentic 编码的本地 LLM 开发者，都撞同一堵墙：标称上下文上限是可用上限的 5–50 倍，而今天要找到真实悬崖点，只能靠试错手调 `n_ctx` —— 跑项目、看 agent 悄悄劣化、往回调、再跑。35k star 的 [esengine/DeepSeek-Reasonix](https://github.com/esengine/DeepSeek-Reasonix) 工程目标是让长跑的 Coding Agent *别崩*（prefix-cache 稳定，"leave it running"）；cliffmap 正好是它的互补反面 —— 它告诉你那条长跑在哪一段悄悄丢了准确率。它是 [affaan-m/ECC](https://github.com/affaan-m/ECC) 这类 Agent 构建者会引用而非重复实现的 Agent 能力测量层：一条命令把几周的猜测换成一个可证伪的数字 —— *"你的 DeepSeek-V4-Flash Q4_K_XL 在 4×RTX 3060 上：tool-call 悬崖约在 96k，code-edit 悬崖约在 140k。"*

<h2><img src="https://api.iconify.design/tabler:rocket.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> 安装</h2>

```bash
pip install cliffmap
```

<h2><img src="https://api.iconify.design/tabler:terminal-2.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> 快速开始</h2>

从冷克隆到首个可见结果 —— 无需 GPU（这里渲染的是预烤好的悬崖曲线）：

```bash
pip install -e .
cliffmap tasks list
cliffmap report examples/deepseek-v4-flash_results.json
```

<details>
<summary>示例输出</summary>

```
  tool call  (baseline 0.857, threshold 70% -> cutoff 0.600)
┌────────┬───────────┬──────────────────────────┬────────────┐
│ length │   pass@1  │ bar                      │ status     │
├────────┼───────────┼──────────────────────────┼────────────┤
│   ~8k  │ 0.857 (7) │ █████████████████████░░░ │ ✓ baseline │
│  ~64k  │ 0.714 (7) │ █████████████████░░░░░░░ │ ok         │
│  ~96k  │ 0.571 (7) │ ██████████████░░░░░░░░░░ │ ✗ CLIFF    │
│ ~256k  │ 0.143 (7) │ ███░░░░░░░░░░░░░░░░░░░░░ │ ✗ below    │
└────────┴───────────┴──────────────────────────┴────────────┘
╭───────────────────────────────────────────────────────────────────╮
│ DeepSeek-V4-Flash Q4_K_XL: tool-call cliff at ~96k; code-edit cliff at ~140k │
╰───────────────────────────────────────────────────────────────────╯
```

</details>

<h2><img src="https://api.iconify.design/tabler:terminal-2.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> 用法</h2>

五个最常见的工作流。配上你自己的 server，完整路径用一条命令替代几周手调 `n_ctx`。

```bash
# 1. 列出 agentic 编码题库（约 15 个任务：tool-call + code-edit 评分）
cliffmap tasks list

# 2. 对单个模型回复按题库 fixture 评分
cliffmap tasks grade ce-add --response '```python
def add(a, b):
    return a + b
```'

# 3. 从 results JSON 渲染悬崖曲线 + 标题（无需 GPU）
cliffmap report examples/deepseek-v4-flash_results.json --markdown cliff_report.md

# 4. 覆盖悬崖阈值（默认 < 8k 基线的 70%）
cliffmap report examples/deepseek-v4-flash_results.json --threshold 0.60

# 5. 探测本地 server（用 -c >= 最大长度 启动 llama-server）
#    llama-server -m DeepSeek-V4-Flash-Q4_K_XL.gguf --port 8080 -c 262144
cliffmap probe --preset examples/deepseek-v4-flash.yaml \
               --server http://localhost:8080 \
               --lengths 8k,16k,32k,64k,96k,128k,140k,192k,256k
cliffmap report results.json
```

<h2><img src="https://api.iconify.design/tabler:photo.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Demo</h2>

![demo](assets/demo.gif)

`cliffmap tasks list` → `cliffmap report examples/deepseek-v4-flash_results.json`：为 DeepSeek-V4-Flash 预设渲染 agentic 编码的悬崖曲线与定位到的悬崖 token 数（可在 CI 渲染，无需 GPU）。tape 见 [`docs/demo.tape`](./docs/demo.tape)。

<h2><img src="https://api.iconify.design/tabler:adjustments.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> 配置</h2>

一个 preset 是一小段 YAML，描述某个 model × quant × 硬件配置。见 [`examples/deepseek-v4-flash.yaml`](./examples/deepseek-v4-flash.yaml)。

| 键 | 类型 | 默认 | 含义 |
|---|---|---|---|
| `model_id` | string | — | 规范模型 id（如 `deepseek-v4-flash-q4_k_xl`） |
| `display_name` | string | = `model_id` | 标题用名（如 `DeepSeek-V4-Flash`） |
| `quant` | string | — | 量化标签（如 `Q4_K_XL`） |
| `hardware_note` | string | — | 报告里的硬件说明（如 `4x RTX 3060 12GB`） |
| `server` | string | `http://localhost:8080` | OpenAI 兼容的 llama.cpp server 基址 |
| `lengths` | list | `[8192]` | 目标上下文长度；接受 `8k`/`1M` 等人写串或原始 token 数 |
| `threshold` | float | `0.70` | 悬崖 = 首个 pass-rate < 阈值 × 8k 基线的长度 |
| `max_tokens` | int | `512` | 每次探测补全上限 |
| `temperature` | float | `0.0` | 采样温度 |
| `task_ids` | list\|null | `null`（全题库） | 只探测题库的子集 |

## 对比 esengine/DeepSeek-Reasonix

定位，不是自夸 —— 这个相邻领跑者在它自己的目标上确实更强。

| 维度 | cliffmap | [esengine/DeepSeek-Reasonix](https://github.com/esengine/DeepSeek-Reasonix) |
|---|---|---|
| 目标 | 找出上下文在哪*崩* | 让长跑*别崩* |
| 测量轴 | 准确率 vs 上下文长度 | prefix-cache 稳定性 / 在线时长 |
| 各 CN 模型（DeepSeek/Qwen/GLM）悬崖 | ✓ | —（正交设计哲学） |
| 标题输出 | 一个悬崖 token 数 | "leave it running" |
| 生产级 agent 在线时长 / prefix-cache 稳定性 | — | ✓ |
| 开放权重，可跑在消费级 GPU | ✓ | ✓ |

<h2><img src="https://api.iconify.design/tabler:map-2.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> 路线图</h2>

- [x] **m1 — 题库**：15 个可自动评分的 agentic 编码任务（tool-call 精确匹配 + patch-passes-tests）；`cliffmap tasks list` / `cliffmap tasks grade` 可用；评分已用 fixture 验证。
- [x] **m2 — 探测曲线**：在递增的填充上下文长度上对本地 llama.cpp server 跑题库；`context_padder` 在容差内命中目标 token 数；`cliffmap probe` 写出 `results.json`。*（实跑需要你的 server；代码已交付。）*
- [x] **m3 — 报告 + 悬崖**：rich 终端悬崖曲线 + `cliff_report.md` + 自动定位悬崖阈值；预烤的 `examples/deepseek-v4-flash_results.json` 可在 CI 渲染。
- [ ] **v0.2** — 社区贡献任务；众包的 per-(model × quant × hardware) 悬崖曲线库。
- [ ] **v0.3** — 托管式 cliff-as-a-service（给有模型但没闲置 GPU 的用户）；多轮 agent 会话模拟；更多后端（vLLM/Ollama/TGI）。

v0.1 范围外：Web UI、鉴权/云托管、训练/微调、llama.cpp OpenAI 兼容 server 以外的后端、生产实时探测、VRAM 优化、付费档。

<h2><img src="https://api.iconify.design/tabler:license.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> 许可证</h2>

MIT —— 见 [LICENSE](./LICENSE)。v0.1 仅免费 + 开源，无付费墙。提 issue 或 PR：[github.com/SuperMarioYL/cliffmap/issues](https://github.com/SuperMarioYL/cliffmap/issues)。

## 分享

```
cliffmap — 测出你的本地 coding agent 的上下文到底在哪崩的分析器。一条命令替代几周手调 n_ctx。 https://github.com/SuperMarioYL/cliffmap
```

推送后设置 GitHub topics：`gh repo edit --add-topic llm --add-topic long-context --add-topic coding-agent --add-topic agent --add-topic eval --add-topic llama-cpp`。

<p align="center"><sub><a href="./LICENSE">MIT</a> © 2026 SuperMarioYL</sub></p>
