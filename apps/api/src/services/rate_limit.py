"""A small in-memory rate limit per key: enough for one uvicorn worker, which is what runs."""

from collections import deque
from collections.abc import Callable


class RateLimiter:
    """At most `limit` hits per key in any `window_s` seconds."""

    def __init__(self, limit: int, window_s: float, clock: Callable[[], float]) -> None:
        self._limit = limit
        self._window = window_s
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        """Count a hit, unless the key is over its limit."""
        now = self._clock()
        hits = self._hits.setdefault(key, deque())
        while hits and now - hits[0] >= self._window:
            hits.popleft()
        if len(hits) >= self._limit:
            return False
        hits.append(now)
        if len(self._hits) > 10_000:  # Forget idle keys, so memory stays bounded.
            self._hits = {k: v for k, v in self._hits.items() if v and now - v[-1] < self._window}
        return True
