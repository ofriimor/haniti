"""Anonymous device credentials (ADR D-010) and admin token check.

* Device token: 256-bit random, returned once; server stores SHA-256 only.
* Every data access is scoped by owner_device_id (object-level authorization).
* Admin token: compared against a configured SHA-256 using constant-time comparison.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime

from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.core.config import get_settings
from app.repositories.db import get_db
from app.repositories.orm import Device


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def new_device_token() -> str:
    return "ptd_" + secrets.token_urlsafe(32)


def _bearer(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ApiError(401, "unauthenticated", "Missing bearer token")
    return authorization.split(" ", 1)[1].strip()


def current_device(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> Device:
    token = _bearer(authorization)
    dev = db.scalar(select(Device).where(Device.token_sha256 == sha256_hex(token)))
    if dev is None or dev.revoked:
        raise ApiError(401, "unauthenticated", "Invalid or revoked token")
    dev.last_seen_at = datetime.now(UTC)
    db.commit()
    return dev


def require_admin(authorization: str | None = Header(default=None)) -> None:
    expected = get_settings().admin_api_token_sha256
    if not expected:
        raise ApiError(403, "admin_disabled", "Admin API is not configured")
    token = _bearer(authorization)
    if not hmac.compare_digest(sha256_hex(token), expected):
        raise ApiError(403, "forbidden", "Admin token required")
