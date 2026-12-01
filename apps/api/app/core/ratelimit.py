from __future__ import annotations

import time
from collections import defaultdict

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.errors import AppError

_BUCKETS: dict[str, list[float]] = defaultdict(list)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Fixed-window-per-minute limiter, in-process. Good enough for the single-node MVP.

    Behind nginx, `--proxy-headers` makes `request.client.host` the real visitor,
    so the per-IP bucket is per visitor rather than per proxy.
    """

    async def dispatch(self, request: Request, call_next):  # noqa: ANN001
        path = request.url.path
        if path.endswith("/health"):
            return await call_next(request)
        limit = (
            settings.rate_limit_login_per_minute
            if path.endswith("/admin/auth/login")
            else settings.rate_limit_public_per_minute
        )
        client = request.client.host if request.client else "unknown"
        # Anonymous page renders fan out to several endpoints at once, so the
        # budget is per route family rather than one shared bucket.
        family = path.split("/")[3] if path.count("/") > 3 else "root"
        key = f"{client}:{limit}:{'login' if 'login' in path else family}"
        now = time.monotonic()
        bucket = [t for t in _BUCKETS[key] if now - t < 60]
        if len(bucket) >= limit:
            raise AppError("RATE_LIMITED", "请求过于频繁，请稍后再试", status_code=429)
        bucket.append(now)
        _BUCKETS[key] = bucket
        return await call_next(request)
