"""Tiered LRU cache (distractor corpus — inert, unrelated to probe tasks)."""

from __future__ import annotations

import time
from collections import OrderedDict
from typing import Any, Callable


class TieredCache:
    """Two-level cache (hot / warm) with time-to-live and LRU eviction."""

    def __init__(
        self,
        hot_capacity: int = 128,
        warm_capacity: int = 1024,
        ttl_seconds: float = 300.0,
    ) -> None:
        self._hot: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._warm: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self.hot_capacity = hot_capacity
        self.warm_capacity = warm_capacity
        self.ttl_seconds = ttl_seconds
        self._hits = 0
        self._misses = 0
        self._evictions = 0

    def _now(self) -> float:
        return time.monotonic()

    def _expired(self, stamped: tuple[float, Any]) -> bool:
        return (self._now() - stamped[0]) > self.ttl_seconds

    def get(self, key: str) -> Any:
        if key in self._hot:
            value = self._hot.pop(key)
            if self._expired(value):
                self._misses += 1
                return None
            self._hot[key] = value  # refresh recency
            self._hits += 1
            return value[1]
        if key in self._warm:
            value = self._warm.pop(key)
            if self._expired(value):
                self._misses += 1
                return None
            self._promote(key, value)
            self._hits += 1
            return value[1]
        self._misses += 1
        return None

    def put(self, key: str, value: Any) -> None:
        stamped = (self._now(), value)
        if key in self._hot:
            self._hot[key] = stamped
            self._hot.move_to_end(key)
            return
        if key in self._warm:
            self._warm.pop(key)
        self._warm[key] = stamped
        if len(self._warm) > self.warm_capacity:
            self._warm.popitem(last=False)
            self._evictions += 1

    def _promote(self, key: str, value: tuple[float, Any]) -> None:
        self._hot[key] = value
        if len(self._hot) > self.hot_capacity:
            demoted_key, demoted_value = self._hot.popitem(last=False)
            self._warm[demoted_key] = demoted_value
            if len(self._warm) > self.warm_capacity:
                self._warm.popitem(last=False)
                self._evictions += 1

    def invalidate(self, key: str) -> bool:
        removed = False
        if key in self._hot:
            self._hot.pop(key)
            removed = True
        if key in self._warm:
            self._warm.pop(key)
            removed = True
        return removed

    def clear(self) -> None:
        self._hot.clear()
        self._warm.clear()

    def stats(self) -> dict[str, int | float]:
        total = self._hits + self._misses
        return {
            "hits": self._hits,
            "misses": self._misses,
            "evictions": self._evictions,
            "hit_rate": (self._hits / total) if total else 0.0,
            "hot_size": len(self._hot),
            "warm_size": len(self._warm),
        }


def memoize(cache: TieredCache, fn: Callable[..., Any], key_fn: Callable[..., str]):
    def wrapper(*args, **kwargs):
        key = key_fn(*args, **kwargs)
        cached = cache.get(key)
        if cached is not None:
            return cached
        result = fn(*args, **kwargs)
        cache.put(key, result)
        return result

    return wrapper
