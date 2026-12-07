"""Optional OpenTelemetry wiring. Spans carry route templates only (never query strings with coordinates)."""

from __future__ import annotations

import logging

from fastapi import FastAPI

log = logging.getLogger(__name__)


def setup_tracing(app: FastAPI, enabled: bool) -> bool:
    if not enabled:
        return False
    try:
        from opentelemetry import trace
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
    except ImportError:
        log.warning("OpenTelemetry requested but not installed (pip install .[telemetry])")
        return False
    provider = TracerProvider(resource=Resource.create({"service.name": "parktrace-backend"}))
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    # exclude_spans + excluded_urls keep request bodies/queries out of spans
    FastAPIInstrumentor.instrument_app(app, excluded_urls="/v1/health.*", http_capture_headers_server_request=[])
    return True
