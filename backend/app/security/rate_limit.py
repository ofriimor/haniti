"""In-process token-bucket rate limiter (per bearer-token hash, else per client IP).

Adequate for a single-instance modular monolith. For multiple instances, swap the store for a
shared one (documented in docs/DEPLOYMENT.md) — the interface stays the same.
"""

from __future__ import annotations

import hashlib
import threading
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

EXEMPT_PATHS = ("/v1/health", "/docs", "/openapi.json", "/redoc")


class TokenBucket:
    def __init__(self, rate_per_minute: int, burst: int) -> None:
        self.rate = rate_per_minute / 60.0
        self.burst = burst
        self._state: dict[str, tuple[float, float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> tuple[bool, float]:
        now = time.monotonic() if now is None else now
        with self._lock:
            tokens, last = self._state.get(key, (float(self.burst), now))
            tokens = min(self.burst, tokens + (now - last) * self.rate)
            if tokens >= 1.0:
                self._state[key] = (tokens - 1.0, now)
                return True, 0.0
            self._state[key] = (tokens, now)
            return False, (1.0 - tokens) / self.rate


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, bucket: TokenBucket) -> None:  # noqa: ANN001
        super().__init__(app)
        self.bucket = bucket

    async def dispatch(self, request: Request, call_next):  # noqa: ANN201
        if request.url.path.startswith(EXEMPT_PATHS):
            return await call_next(request)
        auth = request.headers.get("authorization", "")
        key = "t:" + hashlib.sha256(auth.encode()).hexdigest()[:16] if auth else \
            "ip:" + (request.client.host if request.client else "unknown")
        ok, retry = self.bucket.allow(key)
        if not ok:
            return JSONResponse(
                status_code=429,
                content={"error": {"code": "rate_limited", "message": "Too many requests", "details": {}}},
                headers={"Retry-After": str(max(1, int(retry + 0.999)))},
            )
        return await call_next(request)
