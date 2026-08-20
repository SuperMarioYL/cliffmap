"""Data containers + curve/cliff math for the cliffmap probe.

The primitive introduced by cliffmap is the *cliff curve*: a measured
``accuracy(context_length)`` function for a given model x quant x hardware
config, plus a detected cliff point. The task is held constant and the context
length is varied (see :mod:`cliffmap.context_padder`); the delta in graded
accuracy across lengths is the cliff signal.

This module owns the four data containers from the plan (ProbeResult,
CliffCurve, CliffPoint, CliffReport) and the two pure functions that turn raw
probe results into a curve and a cliff point. It depends on nothing but the
stdlib, so :mod:`cliffmap.report` and :mod:`cliffmap.probe` can both import it
without cycles.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional


# --- task classes ------------------------------------------------------------

TOOL_CALL = "tool_call"
CODE_EDIT = "code_edit"
TASK_CLASSES = (TOOL_CALL, CODE_EDIT)


# --- raw probe datapoint -----------------------------------------------------

@dataclass
class ProbeResult:
    """A single probe datapoint: one task, one context length, one grade."""

    model_id: str
    quant: str
    task_id: str
    task_class: str
    context_length: int
    prompt_token_count: int
    response: str
    grade: str  # "Pass" | "Fail"
    grader: str  # "tool_call_match" | "patch_passes_tests"


# --- aggregated curve --------------------------------------------------------

@dataclass
class CliffCurvePoint:
    context_length: int
    n_tasks: int
    pass_rate: float
    baseline_pass_rate: float


@dataclass
class CliffCurve:
    task_class: str
    points: list[CliffCurvePoint] = field(default_factory=list)


# --- detected cliff ----------------------------------------------------------

@dataclass
class CliffPoint:
    task_class: str
    cliff_length: int
    threshold_used: float
    baseline_pass_rate: float
    pass_rate_at_cliff: float


# --- full report = curve(s) + cliff(s) + meta + raw results -------------------

@dataclass
class CliffReport:
    model_id: str
    quant: str
    hardware_note: str
    server_endpoint: str
    generated_at: str
    threshold_used: float
    # Human-friendly name for the report headline; falls back to model_id.
    display_name: str = ""
    curves: dict[str, CliffCurve] = field(default_factory=dict)
    cliffs: dict[str, CliffPoint] = field(default_factory=dict)
    results: list[ProbeResult] = field(default_factory=list)

    @property
    def headline_name(self) -> str:
        return self.display_name or self.model_id

    # -- serialization -------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "model_id": self.model_id,
            "display_name": self.display_name,
            "quant": self.quant,
            "hardware_note": self.hardware_note,
            "server_endpoint": self.server_endpoint,
            "generated_at": self.generated_at,
            "threshold_used": self.threshold_used,
            "curves": {
                cls: {"task_class": c.task_class, "points": [asdict(p) for p in c.points]}
                for cls, c in self.curves.items()
            },
            "cliffs": {cls: asdict(cp) for cls, cp in self.cliffs.items()},
            "results": [asdict(r) for r in self.results],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CliffReport":
        curves: dict[str, CliffCurve] = {}
        for cdata in (data.get("curves") or {}).values():
            points = [
                CliffCurvePoint(
                    context_length=p["context_length"],
                    n_tasks=p["n_tasks"],
                    pass_rate=p["pass_rate"],
                    baseline_pass_rate=p["baseline_pass_rate"],
                )
                for p in cdata.get("points", [])
            ]
            curve = CliffCurve(task_class=cdata.get("task_class", ""), points=points)
            curves[curve.task_class] = curve

        results = [
            ProbeResult(
                model_id=r["model_id"],
                quant=r["quant"],
                task_id=r["task_id"],
                task_class=r["task_class"],
                context_length=r["context_length"],
                prompt_token_count=r["prompt_token_count"],
                response=r.get("response", ""),
                grade=r["grade"],
                grader=r["grader"],
            )
            for r in (data.get("results") or [])
        ]

        return cls(
            model_id=data.get("model_id", ""),
            display_name=data.get("display_name", ""),
            quant=data.get("quant", ""),
            hardware_note=data.get("hardware_note", ""),
            server_endpoint=data.get("server_endpoint", ""),
            generated_at=data.get("generated_at", ""),
            threshold_used=float(data.get("threshold_used", 0.70)),
            curves=curves,
            cliffs={},  # recomputed below from curves
            results=results,
        )


# --- math --------------------------------------------------------------------

def compute_curve(results: list[ProbeResult], task_class: str) -> CliffCurve:
    """Aggregate pass@1 per context length for one task class.

    The smallest context length in the data is treated as the baseline; every
    point carries ``baseline_pass_rate`` so a downstream cliff detector (and a
    rendered curve) can draw the threshold relative to it.
    """
    by_length: dict[int, list[ProbeResult]] = {}
    for r in results:
        if r.task_class != task_class:
            continue
        by_length.setdefault(r.context_length, []).append(r)

    if not by_length:
        return CliffCurve(task_class=task_class, points=[])

    lengths_sorted = sorted(by_length)
    baseline_rate = _pass_rate(by_length[lengths_sorted[0]])

    points: list[CliffCurvePoint] = []
    for length in lengths_sorted:
        bucket = by_length[length]
        points.append(
            CliffCurvePoint(
                context_length=length,
                n_tasks=len(bucket),
                pass_rate=_pass_rate(bucket),
                baseline_pass_rate=baseline_rate,
            )
        )
    return CliffCurve(task_class=task_class, points=points)


def detect_cliff(curve: CliffCurve, threshold: float = 0.70) -> Optional[CliffPoint]:
    """Find the first length where pass_rate drops below ``threshold`` of baseline.

    Returns ``None`` if the curve is empty or never drops below the threshold
    (a smooth-decay-with-no-breakpoint curve yields ``None``; the caller reports
    the full curve instead of a single number).
    """
    if not curve.points:
        return None

    baseline = curve.points[0].pass_rate
    cutoff = threshold * baseline
    for pt in curve.points:
        if pt.pass_rate < cutoff:
            return CliffPoint(
                task_class=curve.task_class,
                cliff_length=pt.context_length,
                threshold_used=threshold,
                baseline_pass_rate=baseline,
                pass_rate_at_cliff=pt.pass_rate,
            )
    return None


def build_report(
    *,
    model_id: str,
    quant: str,
    hardware_note: str,
    server_endpoint: str,
    generated_at: str,
    threshold: float,
    results: list[ProbeResult],
    display_name: str = "",
) -> CliffReport:
    """Build a full CliffReport from raw probe results (used by probe.py)."""
    curves: dict[str, CliffCurve] = {}
    cliffs: dict[str, CliffPoint] = {}
    for task_class in TASK_CLASSES:
        curve = compute_curve(results, task_class)
        curves[task_class] = curve
        cliff = detect_cliff(curve, threshold)
        if cliff is not None:
            cliffs[task_class] = cliff
    return CliffReport(
        model_id=model_id,
        display_name=display_name or model_id,
        quant=quant,
        hardware_note=hardware_note,
        server_endpoint=server_endpoint,
        generated_at=generated_at,
        threshold_used=threshold,
        curves=curves,
        cliffs=cliffs,
        results=results,
    )


def recompute_cliffs(report: CliffReport, threshold: Optional[float] = None) -> CliffReport:
    """Re-apply detect_cliff to a report's curves (used by the report command
    so a ``--threshold`` override is honored without re-running the probe)."""
    thr = threshold if threshold is not None else report.threshold_used
    report.threshold_used = thr
    report.cliffs = {}
    for task_class, curve in report.curves.items():
        cliff = detect_cliff(curve, thr)
        if cliff is not None:
            report.cliffs[task_class] = cliff
    return report


# --- helpers -----------------------------------------------------------------

def _pass_rate(bucket: list[ProbeResult]) -> float:
    if not bucket:
        return 0.0
    passed = sum(1 for r in bucket if r.grade == "Pass")
    return passed / len(bucket)


def humanize_length(tokens: int) -> str:
    """98304 -> '~96k', 143360 -> '~140k', 1048576 -> '~1M'."""
    if tokens <= 0:
        return "0"
    kb = tokens / 1024
    if kb >= 1024:
        return f"~{round(kb / 1024)}M"
    return f"~{round(kb)}k"
