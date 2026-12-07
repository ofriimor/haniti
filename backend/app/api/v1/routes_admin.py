"""Admin (authorised operational use only). Aggregates only — no per-user locations (ADR D-013)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.providers.registry import ProviderRegistry, get_registry
from app.repositories.db import get_db
from app.repositories.orm import AccuracyEvaluation, ParkingSession
from app.security.auth import require_admin
from app.services import audit

router = APIRouter(prefix="/v1/admin", dependencies=[Depends(require_admin)], tags=["admin"])


class MetricIn(BaseModel):
    name: str
    numerator: int | None = None
    denominator: int | None = None
    value: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    segment: str = "all"
    definition: str | None = None


class EvaluationRunIn(BaseModel):
    run_id: str = Field(max_length=64)
    data_kind: str = Field(pattern="^(synthetic|laboratory|real_world)$")
    metrics: list[MetricIn]
    details: dict[str, Any] | None = None


@router.post("/evaluation/runs", status_code=201)
def ingest_run(body: EvaluationRunIn, db: Session = Depends(get_db)) -> dict:
    for m in body.metrics:
        db.add(AccuracyEvaluation(run_id=body.run_id, data_kind=body.data_kind, metric=m.name, numerator=m.numerator,
                                  denominator=m.denominator, value=m.value, ci_low=m.ci_low, ci_high=m.ci_high,
                                  segment=m.segment, details={"definition": m.definition}))
    audit.record(db, None, "admin.evaluation.ingest", "evaluation_run", body.run_id,
                 detail={"data_kind": body.data_kind, "metrics": len(body.metrics)})
    db.commit()
    return {"run_id": body.run_id, "metrics": len(body.metrics)}


@router.get("/evaluation/runs")
def list_runs(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.execute(select(AccuracyEvaluation.run_id, AccuracyEvaluation.data_kind,
                             func.max(AccuracyEvaluation.created_at), func.count())
                      .group_by(AccuracyEvaluation.run_id, AccuracyEvaluation.data_kind)).all()
    return [{"run_id": r[0], "data_kind": r[1], "created_at": r[2], "metric_count": r[3]} for r in rows]


@router.get("/evaluation/runs/{run_id}")
def get_run(run_id: str, db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(AccuracyEvaluation).where(AccuracyEvaluation.run_id == run_id)).all()
    return {"run_id": run_id, "data_kind": rows[0].data_kind if rows else None,
            "metrics": [{"name": r.metric, "segment": r.segment, "numerator": r.numerator, "denominator": r.denominator,
                         "value": r.value, "ci_low": r.ci_low, "ci_high": r.ci_high,
                         "definition": (r.details or {}).get("definition")} for r in rows]}


@router.get("/providers/health")
def provider_health(registry: ProviderRegistry = Depends(get_registry)) -> list[dict]:
    return [{**h.__dict__, "is_synthetic": p.is_synthetic, "enabled": p.enabled}
            for p in registry.all() for h in [p.health()]]


@router.get("/sessions/aggregate")
def session_aggregate(db: Session = Depends(get_db)) -> dict:
    """Counts by trigger/status only. k-anonymity: buckets under 5 are suppressed."""
    rows = db.execute(select(ParkingSession.trigger, ParkingSession.status, func.count())
                      .group_by(ParkingSession.trigger, ParkingSession.status)).all()
    return {"buckets": [{"trigger": t, "status": s, "count": c if c >= 5 else None} for t, s, c in rows],
            "suppression": "counts below 5 are hidden"}
