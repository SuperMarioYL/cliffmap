"""Cliff curve rendering — rich terminal sparkline + markdown + headline.

``cliffmap report <results.json>`` loads a :class:`~cliffmap.metrics.CliffReport`
(either a freshly-run probe output or the shipped pre-baked
``examples/deepseek-v4-flash_results.json``), recomputes cliff points from the
curves (so a ``--threshold`` override is honored), and renders:

* a rich terminal bar chart of pass@1 per context length with the threshold
  cutoff marked and the detected cliff point flagged;
* the headline cliff token-count per task class;
* an optional ``cliff_report.md`` file with the same data in markdown.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from .metrics import (
    CODE_EDIT,
    TASK_CLASSES,
    CliffReport,
    humanize_length,
    recompute_cliffs,
)

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text
except ImportError:  # pragma: no cover - rich is a hard dep
    Console = None  # type: ignore[assignment]

_BAR_WIDTH = 24


def headline(report: CliffReport) -> str:
    """One-line cliff headline, e.g.

    'DeepSeek-V4-Flash Q4_K_XL: tool-call cliff at ~96k; code-edit cliff at ~140k'

    A task class with no detected cliff is reported as 'no cliff (<class>)'.
    """
    parts: list[str] = []
    for task_class in TASK_CLASSES:
        cliff = report.cliffs.get(task_class)
        if cliff is not None:
            parts.append(f"{task_class.replace('_', '-')} cliff at {humanize_length(cliff.cliff_length)}")
        else:
            parts.append(f"no cliff ({task_class.replace('_', '-')})")
    name = report.headline_name
    quant = f" {report.quant}" if report.quant else ""
    return f"{name}{quant}: " + "; ".join(parts)


def render_terminal(report: CliffReport, console: "Console | None" = None) -> str:
    """Render the cliff curve + headline to a rich console. Returns headline."""
    if Console is None:
        return _render_plain(report)
    con = console or Console()
    name = report.headline_name
    quant = f" {report.quant}" if report.quant else ""
    con.print(Panel(
        Text(f"{name}{quant}  |  {report.hardware_note}", style="bold"),
        title="cliffmap report",
        border_style="cyan",
    ))

    for task_class in TASK_CLASSES:
        curve = report.curves.get(task_class)
        if curve is None or not curve.points:
            continue
        cliff = report.cliffs.get(task_class)
        cliff_len = cliff.cliff_length if cliff else None
        baseline = curve.points[0].pass_rate
        cutoff = report.threshold_used * baseline

        table = Table(
            title=f"{task_class.replace('_', ' ')}  (baseline {baseline:.3f}, "
                  f"threshold {report.threshold_used:.0%} -> cutoff {cutoff:.3f})",
            title_style="bold cyan",
        )
        table.add_column("length", justify="right", style="dim")
        table.add_column("pass@1", justify="right")
        table.add_column("bar", justify="left", no_wrap=True)
        table.add_column("status")

        for pt in curve.points:
            bar = _bar(pt.pass_rate, cutoff)
            status = _status(pt, cliff_len, baseline, cutoff)
            table.add_row(
                humanize_length(pt.context_length),
                f"{pt.pass_rate:.3f} ({pt.n_tasks})",
                bar,
                status,
            )
        con.print(table)
        con.print()

    hl = headline(report)
    con.print(Panel(Text(hl, style="bold yellow"), title="cliff", border_style="yellow"))
    return hl


def _bar(rate: float, cutoff: float) -> str:
    filled = round(rate * _BAR_WIDTH)
    blocks = "█" * filled + "░" * (_BAR_WIDTH - filled)
    return blocks


def _status(pt, cliff_len, baseline, cutoff) -> str:
    if cliff_len is not None and pt.context_length == cliff_len:
        return "✗ CLIFF"
    if pt.pass_rate == baseline:
        return "✓ baseline"
    return "ok" if pt.pass_rate >= cutoff else "✗ below"


def _render_plain(report: CliffReport) -> str:
    """Fallback when rich is unavailable (CI without rich)."""
    lines = [f"cliffmap report — {report.headline_name} {report.quant}".strip()]
    for task_class in TASK_CLASSES:
        curve = report.curves.get(task_class)
        if curve is None or not curve.points:
            continue
        cliff = report.cliffs.get(task_class)
        lines.append(f"\n{task_class}:")
        for pt in curve.points:
            mark = " <- CLIFF" if (cliff and pt.context_length == cliff.cliff_length) else ""
            lines.append(
                f"  {humanize_length(pt.context_length):>6}  pass@1={pt.pass_rate:.3f} ({pt.n_tasks}){mark}"
            )
    hl = headline(report)
    lines.append("\n" + hl)
    print("\n".join(lines))
    return hl


def write_markdown(report: CliffReport, path: str | Path) -> str:
    """Write a markdown cliff_report.md; returns the headline."""
    md: list[str] = []
    md.append(f"# cliff report — {report.headline_name}".rstrip())
    if report.quant:
        md[0] += f" {report.quant}"
    md.append("")
    md.append(f"- hardware: {report.hardware_note}")
    md.append(f"- server: `{report.server_endpoint}`")
    md.append(f"- threshold: {report.threshold_used:.0%} of 8k baseline")
    md.append(f"- generated: {report.generated_at}")
    md.append("")
    md.append("## " + headline(report))
    md.append("")
    for task_class in TASK_CLASSES:
        curve = report.curves.get(task_class)
        if curve is None or not curve.points:
            continue
        cliff = report.cliffs.get(task_class)
        md.append(f"### {task_class}")
        md.append("| length | pass@1 | n | status |")
        md.append("|---|---|---|---|")
        for pt in curve.points:
            status = "cliff" if (cliff and pt.context_length == cliff.cliff_length) else (
                "baseline" if pt.pass_rate == curve.points[0].pass_rate else "ok"
            )
            md.append(
                f"| {humanize_length(pt.context_length)} | {pt.pass_rate:.3f} | "
                f"{pt.n_tasks} | {status} |"
            )
        md.append("")

    text = "\n".join(md)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
        fh.write("\n")
    return headline(report)


def render_report_file(
    results_path: str | Path,
    *,
    threshold: Optional[float] = None,
    markdown_path: str | Path | None = None,
    console: "Console | None" = None,
) -> str:
    """Load a results JSON, recompute cliffs, render, return headline.

    This is the function the ``cliffmap report`` CLI command calls.
    """
    import json

    with open(results_path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    report = CliffReport.from_dict(data)
    recompute_cliffs(report, threshold=threshold)
    hl = render_terminal(report, console=console)
    if markdown_path is not None:
        write_markdown(report, markdown_path)
    return hl
