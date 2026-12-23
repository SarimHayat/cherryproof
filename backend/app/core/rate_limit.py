"""Slows down password guessing."""

import math
import time
from collections import defaultdict, deque
from collections.abc import Callable
from threading import Lock


class RateLimiter:
    """Counts recent events per key, in memory.

    Counts reset when the server restarts and are not shared between server processes. That is
    enough for one process; several would need a shared store.
    """

    MAX_KEYS = 10_000

    def __init__(self, window_seconds: float, clock: Callable[[], float] = time.monotonic):
        self._window = window_seconds
        self._clock = clock
        self._events: defaultdict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def retry_after(self, key: str, limit: int) -> int:
        """Seconds to wait before another attempt, or 0 if one is allowed now."""
        with self._lock:
            events = self._recent(key)
            if len(events) < limit:
                return 0
            return max(1, math.ceil(events[-limit] + self._window - self._clock()))

    def record(self, key: str) -> None:
        with self._lock:
            if len(self._events) >= self.MAX_KEYS:
                for known in list(self._events):
                    self._recent(known)
            self._recent(key)
            self._events[key].append(self._clock())

    def clear(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)

    def _recent(self, key: str) -> deque[float]:
        """Drop expired events, and the key itself once it has none."""
        events = self._events.get(key, deque())
        while events and events[0] <= self._clock() - self._window:
            events.popleft()
        if not events:
            self._events.pop(key, None)
        return events
