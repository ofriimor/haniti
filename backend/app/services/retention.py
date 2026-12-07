"""Retention enforcement (run daily: `python -m app.services.retention`)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.repositories.orm import AuditEvent, IdempotencyKey, LocationObservation, ParkingSession


def purge(db: Session, s: Settings, now: datetime | None = None) -> dict[str, int]:
    now = now or datetime.now(UTC)
    out = {}
    out["sessions"] = db.execute(delete(ParkingSession).where(
        ParkingSession.parked_at < now - timedelta(days=s.session_retention_days),
        ParkingSession.status != "active")).rowcount
    out["observations"] = db.execute(delete(LocationObservation).where(
        LocationObservation.observed_at < now - timedelta(days=s.observation_retention_days))).rowcount
    out["audit_events"] = db.execute(delete(AuditEvent).where(
        AuditEvent.at < now - timedelta(days=s.audit_retention_days))).rowcount
    out["idempotency_keys"] = db.execute(delete(IdempotencyKey).where(
        IdempotencyKey.created_at < now - timedelta(days=1))).rowcount
    db.commit()
    return out


if __name__ == "__main__":  # pragma: no cover
    from app.repositories.db import get_db

    db = next(get_db())
    print(purge(db, get_settings()))
