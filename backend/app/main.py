from __future__ import annotations

import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import install_error_handlers
from app.api.v1 import routes_admin, routes_public, routes_user
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.repositories.db import init_engine
from app.security.rate_limit import RateLimitMiddleware, TokenBucket
from app.telemetry.otel import setup_tracing


def create_app(database_url: str | None = None) -> FastAPI:
    s = get_settings()
    configure_logging(s.log_level)
    init_engine(database_url or s.database_url)
    app = FastAPI(
        title="ParkTrace API",
        version="0.1.0",
        description=(
            "Parking intelligence backend. Local-first: the iOS app works without it. "
            "Vehicle location is treated as sensitive personal data. "
            "There is intentionally no endpoint that returns a vehicle location from a licence plate."
        ),
    )
    install_error_handlers(app)
    app.add_middleware(RateLimitMiddleware, bucket=TokenBucket(s.rate_limit_per_minute, s.rate_limit_burst))
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_methods=["GET", "POST"],
                       allow_headers=["authorization", "content-type"])
    app.include_router(routes_public.router)
    app.include_router(routes_user.router)
    app.include_router(routes_admin.router)
    access = logging.getLogger("parktrace.access")

    @app.middleware("http")
    async def access_log(request: Request, call_next):  # noqa: ANN001, ANN202
        """Replaces uvicorn's access log (run with --no-access-log): logs the ROUTE TEMPLATE only,
        never the raw path or query string, because those can contain coordinates or ids."""
        t0 = time.perf_counter()
        response = await call_next(request)
        route = request.scope.get("route")
        access.info("request", extra={"fields": {
            "method": request.method, "route": getattr(route, "path", "unmatched"),
            "status": response.status_code, "ms": round((time.perf_counter() - t0) * 1000, 1)}})
        return response

    setup_tracing(app, s.otel_enabled)
    return app


app = create_app()
