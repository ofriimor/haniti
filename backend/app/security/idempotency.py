"""Idempotency-Key support for mutating sync endpoints (offline clients retry)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.repositories.orm import IdempotencyKey


def request_hash(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def lookup(db: Session, key: str | None, owner: str, payload: Any) -> tuple[int, dict] | None:
    if not key:
        return None
    if len(key) > 128:
        raise ApiError(400, "bad_idempotency_key", "Idempotency-Key too long")
    row = db.scalar(select(IdempotencyKey).where(IdempotencyKey.key == key, IdempotencyKey.owner_device_id == owner))
    if row is None:
        return None
    if row.request_sha256 != request_hash(payload):
        raise ApiError(409, "idempotency_conflict", "Idempotency-Key reused with a different request body")
    return row.status_code, row.response


def store(db: Session, key: str | None, owner: str, payload: Any, status: int, response: dict) -> None:
    if not key:
        return
    db.add(IdempotencyKey(key=key, owner_device_id=owner, request_sha256=request_hash(payload),
                          status_code=status, response=response))
    db.commit()
