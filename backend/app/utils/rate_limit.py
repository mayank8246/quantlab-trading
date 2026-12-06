"""In-process sliding-window rate limiter (swap for Redis when running multiple workers)."""

from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Request

from app.config import get_settings
from app.utils.errors import AppError

_hits: dict[tuple[str, str], deque] = defaultdict(deque)


def reset() -> None:
    _hits.clear()


def rate_limit(name: str, max_calls: int, per_seconds: int):
    async def dep(request: Request) -> None:
        if not get_settings().rate_limit_enabled:
            return
        ip = request.client.host if request.client else "unknown"
        q = _hits[(name, ip)]
        now = time.monotonic()
        while q and now - q[0] > per_seconds:
            q.popleft()
        if len(q) >= max_calls:
            raise AppError(429, "rate_limited", "Too many requests. Please try again later.")
        q.append(now)

    return dep
