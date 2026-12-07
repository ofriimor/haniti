from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import redact
from app.repositories.orm import AuditEvent


def record(db: Session, actor: str | None, action: str, object_type: str | None = None,
           object_id: str | None = None, outcome: str = "ok", detail: dict[str, Any] | None = None) -> None:
    db.add(AuditEvent(actor_device_id=actor, action=action, object_type=object_type, object_id=object_id,
                      outcome=outcome, detail=redact(detail) if detail else None))
