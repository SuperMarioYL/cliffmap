"""cliffmap — per-CN-model context-cliff profiler.

Public surface re-exported here for convenience; the CLI is the primary entry
point (``cliffmap`` console script, see :mod:`cliffmap.cli`).
"""

from __future__ import annotations

__version__ = "0.1.0"

from .metrics import (
    CliffCurve,
    CliffCurvePoint,
    CliffPoint,
    CliffReport,
    ProbeResult,
    compute_curve,
    detect_cliff,
)
from .tasks import Task, grade_task, list_tasks, TASKS

__all__ = [
    "__version__",
    "ProbeResult",
    "CliffCurve",
    "CliffCurvePoint",
    "CliffPoint",
    "CliffReport",
    "Task",
    "TASKS",
    "compute_curve",
    "detect_cliff",
    "grade_task",
    "list_tasks",
]
