"""Structured JSON logging with location redaction.

Vehicle location is sensitive personal data (Israeli PPL Amendment 13 treats location data as
Data of Special Sensitivity). Nothing that looks like a coordinate may reach the logs.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import UTC, datetime
from typing import Any

SENSITIVE_KEYS = {
    "lat", "lon", "lng", "latitude", "longitude", "coordinates", "coords", "location",
    "geometry", "plate", "license_plate", "vehicle_plate", "photo", "image", "token",
    "authorization", "address",
}

# Decimal coordinate pairs such as "32.0853, 34.7818" or "(32.08,34.78)".
_COORD_PAIR = re.compile(r"-?\d{1,3}\.\d{3,}\s*[,;/ ]\s*-?\d{1,3}\.\d{3,}")
_IL_PLATE = re.compile(r"\b\d{2,3}-\d{2,3}-\d{2,3}\b")

REDACTED = "[REDACTED]"


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: (REDACTED if str(k).lower() in SENSITIVE_KEYS else redact(v)) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return _IL_PLATE.sub(REDACTED, _COORD_PAIR.sub(REDACTED, value))
    return value


class RedactingJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": redact(record.getMessage()),
        }
        extra = getattr(record, "fields", None)
        if isinstance(extra, dict):
            payload["fields"] = redact(extra)
        if record.exc_info:
            payload["exc"] = redact(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(RedactingJsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)


def log_event(logger: logging.Logger, msg: str, **fields: Any) -> None:
    logger.info(msg, extra={"fields": fields})
