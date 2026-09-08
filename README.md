[简体中文](./README.zh-CN.md) · [Website](https://cliffmap.lei6393.com) · [GitHub](https://github.com/SuperMarioYL/cliffmap)

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/presentation/hero-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="./assets/presentation/hero-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./assets/presentation/hero-dark.svg">
  <img src="./assets/presentation/hero-light.svg" width="960" alt="Hero diagram">
</picture>

# cliffmap

**Find the context lengths worth testing more closely.**

cliffmap repeats a coding-task battery across target context lengths and turns graded responses into separate tool-call and code-edit curves.

## Why use it

A configured context limit says little about task success. Holding tasks constant while adding distractor text helps expose where results change, and saved JSON lets you revisit the threshold without another inference run.

- **Keep task classes separate** — Tool-call and code-edit curves remain distinct.
- **Revisit a threshold** — Saved curves can be reported again without inference.
- **Keep raw responses** — Probe JSON includes task, grade and prompt counts.

## Architecture

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/presentation/architecture-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="./assets/presentation/architecture-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./assets/presentation/architecture-dark.svg">
  <img src="./assets/presentation/architecture-light.svg" width="960" alt="Architecture diagram">
</picture>

The preset selects tasks and lengths. A word-count padder builds each prompt; the OpenAI-compatible client requests a response, task graders assign Pass or Fail, and metrics aggregate rates at each sampled length. The first rate below threshold times the smallest-length baseline is reported as the cliff.

| Component | Responsibility |
| --- | --- |
| `Preset + task battery` | cliffmap/config.py; tasks.py |
| `Prompt padding` | cliffmap/context_padder.py |
| `Server + grading` | cliffmap/probe.py |
| `Curves + report` | cliffmap/metrics.py; report.py |

## Install and quickstart

Use the runtime version declared in the repository manifest. The source installation below makes the included example reproducible.

```bash
git clone https://github.com/SuperMarioYL/cliffmap.git
cd cliffmap
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

Python 3.12+; the demo grades a complete handwritten response and renders the existing fixture curve.

```bash
python3 examples/presentation_demo.py
```

## Recorded demo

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

The complete command and output are recorded in [docs/demo-results.json](./docs/demo-results.json). Inputs and reproduction code are included in the repository.

![Existing terminal recording](./assets/demo.gif)

The existing recording is retained for context; the text example above documents the reproducible scenario.

## Usage

Run these commands from the repository root after installation. Replace paths for your own data.

```bash
cliffmap tasks list
cliffmap report examples/deepseek-v4-flash_results.json --threshold 0.60 --markdown cliff_report.md
# With your own running inference server:
cliffmap probe --preset examples/deepseek-v4-flash.yaml --server http://localhost:8080 --lengths 8k,16k,32k -o results.json
cliffmap report results.json
```

## Configuration

The preset owns model_id, display_name, quant, hardware_note, server, lengths, threshold, max_tokens, temperature and optional task_ids. Default threshold is 0.70; max_tokens is 512. Server context capacity must cover the selected prompts. Labels in the preset describe your run rather than verifying the deployment automatically.

## Integrations and responsibilities

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/presentation/integrations-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="./assets/presentation/integrations-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./assets/presentation/integrations-dark.svg">
  <img src="./assets/presentation/integrations-light.svg" width="960" alt="Integrations diagram">
</picture>

Choose the input and output route that matches your workflow. The local example below exercises the stated subset.

| Route | Implemented role |
| --- | --- |
| YAML presets | Model labels, tasks and lengths |
| Chat completions | Configured inference server |
| Task responses | Tool-call matching or Python grading |
| JSON curves | Saved results and threshold re-evaluation |
| Markdown / terminal | Rendered report |

## Limits and next steps

- Bundled curves are illustrative data, not a verified benchmark of the named model or hardware.
- Padding counts words as approximate tokens. The cliff is a sampled threshold crossing, not an exact universal context limit; the baseline is the smallest sampled length.
- Code-edit grading executes supplied Python in-process and is not a security sandbox. Review responses or run in an isolated environment. Server errors are graded as failures and must be inspected before attributing a drop to model quality.

Additional task batteries, multi-turn simulation and separately validated server adapters remain future work.

## License and contributions

See [LICENSE](./LICENSE). When reporting an issue, include a minimal input, the command, and the observed output.
