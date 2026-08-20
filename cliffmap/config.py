"""Model + server preset loading (YAML).

A preset captures everything cliffmap needs to probe one model x quant x
hardware config: identity (for the report headline), the server endpoint,
the padded context lengths to sweep, and grading/sampling knobs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Preset:
    model_id: str
    quant: str
    display_name: str
    hardware_note: str
    server: str
    lengths: list[int] = field(default_factory=list)
    threshold: float = 0.70
    max_tokens: int = 512
    temperature: float = 0.0
    task_ids: list[str] | None = None  # None = whole battery

    def human_lengths(self) -> list[str]:
        from .metrics import humanize_length
        return [humanize_length(n) for n in self.lengths]


def _parse_lengths(raw: list[int | str]) -> list[int]:
    """Accept either ints (raw token counts) or human strings like '96k' / '1M'."""
    out: list[int] = []
    for item in raw:
        if isinstance(item, int):
            out.append(item)
            continue
        s = str(item).strip().lower()
        mult = 1
        if s.endswith("k"):
            mult = 1024
            s = s[:-1]
        elif s.endswith("m"):
            mult = 1024 * 1024
            s = s[:-1]
        out.append(int(float(s) * mult))
    return sorted(set(out))


def load_preset(path: str | Path) -> Preset:
    with open(path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}

    model = data.get("model_id") or data.get("model")
    if not model:
        raise ValueError("preset missing required 'model_id'")

    display = data.get("display_name") or model
    quant = data.get("quant", "")
    hardware = data.get("hardware_note", "")
    server = data.get("server", "http://localhost:8080")
    lengths = _parse_lengths(data.get("lengths", [8192]))
    threshold = float(data.get("threshold", 0.70))
    max_tokens = int(data.get("max_tokens", 512))
    temperature = float(data.get("temperature", 0.0))
    task_ids = data.get("task_ids")
    if task_ids is not None:
        task_ids = [str(t) for t in task_ids]

    return Preset(
        model_id=model,
        quant=quant,
        display_name=display,
        hardware_note=hardware,
        server=server,
        lengths=lengths,
        threshold=threshold,
        max_tokens=max_tokens,
        temperature=temperature,
        task_ids=task_ids,
    )
