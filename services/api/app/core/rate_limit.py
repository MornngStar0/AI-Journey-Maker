import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import status

from app.core.exceptions import AppError


class SlidingWindowRateLimiter:
    """In-memory sliding window rate limiter with Redis-ready interface."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                raise AppError(
                    code="RATE_LIMITED",
                    message="Too many requests. Please wait before retrying.",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()
