"""Probe orchestration — run the battery at each padded context length.

For each length, for each task: pad the task's minimal prompt to the target
token count (distractor corpus), send it to the server, grade the response,
and record a :class:`~cliffmap.metrics.ProbeResult`. The aggregated results are
turned into per-task-class curves + cliff points by
:mod:`cliffmap.metrics.build_report`.
"""

from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Callable, Optional

from .config import Preset
from .context_padder import count_tokens, load_corpus, pad_to_tokens
from .metrics import ProbeResult, build_report
from .server_client import ServerClient, ServerClientError
from .tasks import TASKS, Task, get_task, grade_task

# A progress callback receives (current_step, total_steps, label) so the CLI
# can render a live progress line without probe.py depending on rich.
ProgressFn = Callable[[int, int, str], None]


def select_tasks(preset: Preset) -> list[Task]:
    if preset.task_ids:
        picked: list[Task] = []
        for tid in preset.task_ids:
            t = get_task(tid)
            if t is None:
                raise KeyError(f"unknown task id in preset: {tid}")
            picked.append(t)
        return picked
    return list(TASKS)


def run_probe(
    preset: Preset,
    server_url: str | None = None,
    lengths: list[int] | None = None,
    threshold: float | None = None,
    corpus_dir: str | Path | None = None,
    progress: ProgressFn | None = None,
) -> "object":  # returns CliffReport (annotation below to avoid cycle at import)
    from .metrics import CliffReport  # local import keeps metrics the single owner

    endpoint = server_url or preset.server
    target_lengths = lengths or preset.lengths
    thr = threshold if threshold is not None else preset.threshold

    corpus = load_corpus(corpus_dir)
    tasks = select_tasks(preset)

    total = len(target_lengths) * len(tasks)
    step = 0

    results: list[ProbeResult] = []
    client = ServerClient(endpoint)
    try:
        for length in target_lengths:
            for task in tasks:
                step += 1
                if progress is not None:
                    progress(step, total, f"length={length} task={task.id}")
                padded = pad_to_tokens(
                    task.prompt, target_tokens=length, corpus=corpus
                )
                messages = [{"role": "user", "content": padded}]
                try:
                    resp = client.chat(
                        messages,
                        max_tokens=preset.max_tokens,
                        temperature=preset.temperature,
                    )
                    content = resp.get("content", "")
                    server_tokens = resp.get("prompt_tokens", 0) or count_tokens(padded)
                except ServerClientError as exc:
                    content = f"[cliffmap] server error: {exc}"
                    server_tokens = count_tokens(padded)

                grade = grade_task(task, content)
                results.append(
                    ProbeResult(
                        model_id=preset.model_id,
                        quant=preset.quant,
                        task_id=task.id,
                        task_class=task.task_class,
                        context_length=length,
                        prompt_token_count=server_tokens,
                        response=content,
                        grade=grade,
                        grader=task.grader,
                    )
                )
    finally:
        client.close()

    return build_report(
        model_id=preset.model_id,
        display_name=preset.display_name,
        quant=preset.quant,
        hardware_note=preset.hardware_note,
        server_endpoint=endpoint,
        generated_at=_dt.datetime.now(_dt.timezone.utc).isoformat(),
        threshold=thr,
        results=results,
    )


def save_report(report, path: str | Path) -> None:
    """Write a CliffReport to JSON (loadable by ``cliffmap report``)."""
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report.to_dict(), fh, indent=2, ensure_ascii=False)
        fh.write("\n")
