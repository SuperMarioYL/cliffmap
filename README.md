<div align="right"><sub><b>EN</b>&nbsp;&nbsp;⇄&nbsp;&nbsp;<a href="./README.zh-CN.md">中文</a></sub></div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="./assets/hero-light.svg">
  <img src="./assets/hero-light.svg" width="880" alt="cliffmap — find where your local model's context actually cliffs">
</picture>

<p align="center"><sub>cliffmap is the profiler that finds where your local coding agent breaks for CN-model devs.</sub></p>

<p align="center">
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="license"></a>
  <a href="https://github.com/SuperMarioYL/cliffmap/releases"><img src="https://img.shields.io/github/v/release/SuperMarioYL/cliffmap" alt="latest release"></a>
  <a href="https://github.com/SuperMarioYL/cliffmap/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/SuperMarioYL/cliffmap/ci.yml?label=CI" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white" alt="python">
  <img src="https://img.shields.io/badge/Coding%20Agent-ready-5E5CE6" alt="Coding Agent">
  <img src="https://img.shields.io/badge/Agent-capability-8985FF" alt="Agent">
</p>

**DeepSeek advertises 360k context, GLM advertises 1M — but your agent silently breaks far sooner. cliffmap finds the exact token count where it collapses.**

<h2><img src="https://api.iconify.design/tabler:topology-star-3.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Architecture</h2>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/atlas-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="./assets/atlas-light.svg">
  <img src="./assets/atlas-light.svg" width="880" alt="Architecture: llama.cpp server -> probe (tasks x lengths, padder) -> metrics + report">
</picture>

The new primitive is the **cliff curve**: a measured `accuracy(context_length)` function for a given model × quant × hardware config, plus a detected cliff point. The task is held *constant* and the context length is *varied* — the same agentic-coding task is asked at 8k, 16k, 32k… with realistic distractor code padded around it. If the model answers correctly at 8k but fails at 96k, that delta is the cliff signal. Two processes only: the `cliffmap` CLI and the llama.cpp server you already run.

<details>
<summary>Table of contents</summary>

- [Why this exists](#why-this-exists)
- [Install](#install)
- [Quickstart](#quickstart)
- [Usage](#usage)
- [Demo](#demo)
- [Configuration](#configuration)
- [vs esengine/DeepSeek-Reasonix](#vs-esenginedeepseek-reasonix)
- [Roadmap](#roadmap)
- [License](#license)
- [Share this](#share-this)

</details>

## Why this exists

Local-LLM devs running DeepSeek, Qwen, and GLM for agentic coding on consumer GPUs hit the same wall: the advertised context max is 5–50× the reliable max, and today the only way to find the real cliff is hand-tuning `n_ctx` by trial and error — running a project, watching the agent silently degrade, dialing back, retrying. The 35k-star [esengine/DeepSeek-Reasonix](https://github.com/esengine/DeepSeek-Reasonix) is engineered to keep a long Coding Agent run *alive* (prefix-cache stability, "leave it running"); cliffmap is the complementary inverse — it tells you the exact context length where that run quietly loses accuracy. It is the Agent-capability measurement layer that [affaan-m/ECC](https://github.com/affaan-m/ECC)-style builders would cite rather than re-implement: one command replaces weeks of guesswork with a falsifiable number — *"your DeepSeek-V4-Flash Q4_K_XL on 4×RTX 3060 cliffs at ~96k for tool-calls, ~140k for code-edits."*

<h2><img src="https://api.iconify.design/tabler:rocket.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Install</h2>

```bash
pip install cliffmap
```

<h2><img src="https://api.iconify.design/tabler:terminal-2.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Quickstart</h2>

Cold clone to first visible result — no GPU required (this renders the pre-baked cliff curve):

```bash
pip install -e .
cliffmap tasks list
cliffmap report examples/deepseek-v4-flash_results.json
```

<details>
<summary>sample output</summary>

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

<h2><img src="https://api.iconify.design/tabler:terminal-2.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Usage</h2>

The five most common workflows. The full path (with your server) replaces weeks of hand-tuning `n_ctx` with one command.

```bash
# 1. list the agentic-coding battery (~15 tasks: tool-call + code-edit grading)
cliffmap tasks list

# 2. grade a single model response against a task fixture
cliffmap tasks grade ce-add --response '```python
def add(a, b):
    return a + b
```'

# 3. render the cliff curve + headline from a results JSON (no GPU needed)
cliffmap report examples/deepseek-v4-flash_results.json --markdown cliff_report.md

# 4. override the cliff threshold (default <70% of the 8k baseline)
cliffmap report examples/deepseek-v4-flash_results.json --threshold 0.60

# 5. probe a live local server (start llama-server with -c >= the largest length)
#    llama-server -m DeepSeek-V4-Flash-Q4_K_XL.gguf --port 8080 -c 262144
cliffmap probe --preset examples/deepseek-v4-flash.yaml \
               --server http://localhost:8080 \
               --lengths 8k,16k,32k,64k,96k,128k,140k,192k,256k
cliffmap report results.json
```

<h2><img src="https://api.iconify.design/tabler:photo.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Demo</h2>

![demo](assets/demo.gif)

`cliffmap tasks list` → `cliffmap report examples/deepseek-v4-flash_results.json`: renders the agentic-coding cliff curve and the detected cliff token-count for a DeepSeek-V4-Flash preset (CI-renderable, no GPU required). The tape lives at [`docs/demo.tape`](./docs/demo.tape).

<h2><img src="https://api.iconify.design/tabler:adjustments.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Configuration</h2>

A preset is a small YAML capturing one model × quant × hardware config. See [`examples/deepseek-v4-flash.yaml`](./examples/deepseek-v4-flash.yaml).

| key | type | default | meaning |
|---|---|---|---|
| `model_id` | string | — | canonical model id (e.g. `deepseek-v4-flash-q4_k_xl`) |
| `display_name` | string | = `model_id` | headline-friendly name (e.g. `DeepSeek-V4-Flash`) |
| `quant` | string | — | quantization label (e.g. `Q4_K_XL`) |
| `hardware_note` | string | — | hardware footprint for the report (e.g. `4x RTX 3060 12GB`) |
| `server` | string | `http://localhost:8080` | OpenAI-compatible llama.cpp server base URL |
| `lengths` | list | `[8192]` | target context lengths; accepts `8k`/`1M` human strings or raw token counts |
| `threshold` | float | `0.70` | cliff = first length where pass-rate < threshold × 8k baseline |
| `max_tokens` | int | `512` | per-probe completion cap |
| `temperature` | float | `0.0` | sampling temperature |
| `task_ids` | list\|null | `null` (whole battery) | probe a subset of the battery |

## vs esengine/DeepSeek-Reasonix

Positioning, not bragging — the adjacent leader is genuinely better at its own goal.

| axis | cliffmap | [esengine/DeepSeek-Reasonix](https://github.com/esengine/DeepSeek-Reasonix) |
|---|---|---|
| goal | find where context *breaks* | keep the run *alive* |
| axis measured | accuracy vs context length | prefix-cache stability / uptime |
| per-CN-model (DeepSeek/Qwen/GLM) cliffs | ✓ | — (orthogonal design philosophy) |
| headline output | a cliff token-count | "leave it running" |
| production agent uptime / prefix-cache stability | — | ✓ |
| open-weight, runs on consumer GPU | ✓ | ✓ |

<h2><img src="https://api.iconify.design/tabler:map-2.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Roadmap</h2>

- [x] **m1 — eval battery**: 15 auto-gradable agentic-coding tasks (tool-call exact-match + patch-passes-tests); `cliffmap tasks list` / `cliffmap tasks grade` work; grading validated against fixtures.
- [x] **m2 — probe curve**: run the battery at increasing padded context lengths against a local llama.cpp server; `context_padder` hits target token length within tolerance; `cliffmap probe` writes `results.json`. *(Live run needs your server; code shipped.)*
- [x] **m3 — report + cliff**: rich terminal cliff curve + `cliff_report.md` + auto-detected cliff threshold; pre-baked `examples/deepseek-v4-flash_results.json` renders in CI.
- [ ] **v0.2** — community-contributed tasks; crowdsourced per-(model × quant × hardware) cliff-curve database.
- [ ] **v0.3** — hosted cliff-as-a-service (for users who own the model but not the idle GPU); multi-turn agent-session simulation; more backends (vLLM/Ollama/TGI).

Out of scope for v0.1: web UI, auth/cloud hosting, training/fine-tuning, backends other than llama.cpp OpenAI-compatible server, real-time in-production detection, VRAM optimization, paid tier.

<h2><img src="https://api.iconify.design/tabler:license.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> License</h2>

MIT — see [LICENSE](./LICENSE). Free + OSS only at v0.1, no paywall. File issues or PRs at [github.com/SuperMarioYL/cliffmap/issues](https://github.com/SuperMarioYL/cliffmap/issues).

## Share this

```
cliffmap — the profiler that finds where your local coding agent's context actually cliffs. One command replaces weeks of hand-tuning n_ctx. https://github.com/SuperMarioYL/cliffmap
```

After pushing, set GitHub topics: `gh repo edit --add-topic llm --add-topic long-context --add-topic coding-agent --add-topic agent --add-topic eval --add-topic llama-cpp`.

<p align="center"><sub><a href="./LICENSE">MIT</a> © 2026 SuperMarioYL</sub></p>
