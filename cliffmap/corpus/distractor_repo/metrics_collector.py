"""Rolling-window metrics collector (distractor corpus — inert)."""

from __future__ import annotations

import math
from collections import deque
from typing import Iterable


class RollingWindow:
    def __init__(self, window: int = 60) -> None:
        if window <= 0:
            raise ValueError("window must be positive")
        self._samples: deque[tuple[float, float]] = deque()
        self.window = float(window)

    def observe(self, ts: float, value: float) -> None:
        self._samples.append((ts, value))
        self._evict(ts)

    def _evict(self, now: float) -> None:
        cutoff = now - self.window
        while self._samples and self._samples[0][0] < cutoff:
            self._samples.popleft()

    def values(self, now: float) -> list[float]:
        self._evict(now)
        return [v for _, v in self._samples]

    def count(self, now: float) -> int:
        return len(self.values(now))

    def sum(self, now: float) -> float:
        return math.fsum(self.values(now))

    def mean(self, now: float) -> float:
        vals = self.values(now)
        return math.fsum(vals) / len(vals) if vals else 0.0

    def quantile(self, now: float, q: float) -> float:
        vals = sorted(self.values(now))
        if not vals:
            return 0.0
        if q <= 0:
            return vals[0]
        if q >= 1:
            return vals[-1]
        pos = (len(vals) - 1) * q
        lo = int(math.floor(pos))
        hi = int(math.ceil(pos))
        if lo == hi:
            return vals[lo]
        frac = pos - lo
        return vals[lo] * (1 - frac) + vals[hi] * frac


class MetricsRegistry:
    def __init__(self) -> None:
        self._counters: dict[str, float] = {}
        self._gauges: dict[str, float] = {}
        self._histograms: dict[str, RollingWindow] = {}

    def inc(self, name: str, by: float = 1.0) -> None:
        self._counters[name] = self._counters.get(name, 0.0) + by

    def set_gauge(self, name: str, value: float) -> None:
        self._gauges[name] = float(value)

    def observe(self, name: str, ts: float, value: float) -> None:
        if name not in self._histograms:
            self._histograms[name] = RollingWindow()
        self._histograms[name].observe(ts, value)

    def snapshot(self, now: float) -> dict:
        return {
            "counters": dict(self._counters),
            "gauges": dict(self._gauges),
            "histograms": {
                name: {
                    "count": win.count(now),
                    "mean": win.mean(now),
                    "p50": win.quantile(now, 0.5),
                    "p95": win.quantile(now, 0.95),
                    "p99": win.quantile(now, 0.99),
                }
                for name, win in self._histograms.items()
            },
        }


def summarize(samples: Iterable[float]) -> dict[str, float]:
    vals = list(samples)
    if not vals:
        return {"count": 0, "mean": 0.0, "min": 0.0, "max": 0.0}
    return {
        "count": len(vals),
        "mean": math.fsum(vals) / len(vals),
        "min": min(vals),
        "max": max(vals),
    }
