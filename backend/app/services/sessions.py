"""Parking session sync + retrieval. All queries are owner-scoped (object-level authorization)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.api.v1.schemas import CorrectionIn, ObservationIn, SessionUpsert
from app.domain.models import EvidenceSource, ParkingSessionView, SessionState
from app.localization.engine import FacilityCandidate, build_view
from app.localization.fusion import Observation
from app.repositories.orm import Device, LocationObservation, ParkingFacility, ParkingSession, Vehicle
from app.services import audit


def _owned(db: Session, dev: Device, sid: str) -> ParkingSession:
    s = db.get(ParkingSession, sid)
    # Same 404 for "missing" and "not yours": never leak existence of another user's session.
    if s is None or s.owner_device_id != dev.id:
        raise ApiError(404, "not_found", "Parking session not found")
    return s


def upsert(db: Session, dev: Device, body: SessionUpsert) -> tuple[ParkingSession, bool]:
    if body.vehicle_id:
        v = db.get(Vehicle, body.vehicle_id)
        if v is None or v.owner_device_id != dev.id:
            raise ApiError(404, "not_found", "Vehicle not found")
    s = db.get(ParkingSession, body.id)
    created = s is None
    if s is not None and s.owner_device_id != dev.id:
        raise ApiError(404, "not_found", "Parking session not found")
    if s is not None and body.client_version < s.client_version:
        raise ApiError(409, "stale_version", "A newer version of this session is already stored",
                       {"server_version": s.client_version})
    if s is None:
        s = ParkingSession(id=body.id, owner_device_id=dev.id)
        db.add(s)
    for k in ("vehicle_id", "state", "status", "trigger", "parked_at", "lat", "lon", "h_acc_m",
              "location_source", "parking_probability", "has_photo", "client_version"):
        setattr(s, k, getattr(body, k))
    for o in body.observations:
        _add_obs(s, o)
    audit.record(db, dev.id, "session.create" if created else "session.update", "parking_session", s.id)
    db.commit()
    return s, created


def _add_obs(s: ParkingSession, o: ObservationIn) -> None:
    s.observations.append(LocationObservation(field=o.field, value=o.value, source=o.source,
                                              confidence=o.confidence, observed_at=o.observed_at,
                                              evidence_id=o.evidence_id))


def add_observations(db: Session, dev: Device, sid: str, obs: list[ObservationIn]) -> ParkingSession:
    s = _owned(db, dev, sid)
    for o in obs:
        if o.field == "spot" and o.source not in ("ocr", "user", "provider_lpr", "manual_save"):
            raise ApiError(422, "spot_source_not_allowed",
                           "Spot numbers are only accepted from OCR, the user, or an authorised provider")
        _add_obs(s, o)
    audit.record(db, dev.id, "session.observations", "parking_session", s.id, detail={"count": len(obs)})
    db.commit()
    return s


def correct(db: Session, dev: Device, sid: str, c: CorrectionIn) -> ParkingSession:
    s = _owned(db, dev, sid)
    now = datetime.now(UTC)
    if c.action == "set_value":
        if c.field is None:
            raise ApiError(422, "field_required", "field is required for set_value")
        s.observations.append(LocationObservation(field=c.field, value=c.value, source=EvidenceSource.USER.value,
                                                  confidence=1.0, observed_at=now))
    elif c.action == "not_parked":
        s.status = "cancelled"
    elif c.action == "confirm":
        s.parking_probability = max(s.parking_probability or 0, 0.99)
        if s.status == "low_confidence":
            s.status = "active"
    elif c.action == "retrieved":
        s.status, s.state = "retrieved", SessionState.VEHICLE_RETRIEVED.value
    audit.record(db, dev.id, f"session.correction.{c.action}", "parking_session", s.id,
                 detail={"field": c.field})
    db.commit()
    return s


def list_sessions(db: Session, dev: Device, page: int, size: int) -> tuple[list[ParkingSession], int]:
    q = select(ParkingSession).where(ParkingSession.owner_device_id == dev.id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(ParkingSession.parked_at.desc()).offset((page - 1) * size).limit(size)).all()
    return list(rows), total


def current(db: Session, dev: Device) -> ParkingSession | None:
    return db.scalar(
        select(ParkingSession)
        .where(ParkingSession.owner_device_id == dev.id, ParkingSession.status == "active")
        .order_by(ParkingSession.parked_at.desc()).limit(1)
    )


def delete(db: Session, dev: Device, sid: str) -> None:
    s = _owned(db, dev, sid)
    db.delete(s)
    audit.record(db, dev.id, "session.delete", "parking_session", sid)
    db.commit()


def view(db: Session, s: ParkingSession) -> ParkingSessionView:
    obs = [Observation(field=o.field, value=o.value, source=EvidenceSource(o.source), observed_at=_aware(o.observed_at),
                       confidence=o.confidence, evidence_id=o.evidence_id, provider_id=o.provider_id,
                       meta=o.meta or {}) for o in s.observations]
    facilities = []
    if s.lat is not None and s.lon is not None:
        d = 0.003
        rows = db.scalars(select(ParkingFacility).where(
            ParkingFacility.lat.between(s.lat - d, s.lat + d), ParkingFacility.lon.between(s.lon - d, s.lon + d)
        )).all()
        facilities = [FacilityCandidate(f.id, f.name, f.lat, f.lon, f.radius_m, f.provider_id, f.is_synthetic) for f in rows]
    return build_view(
        session_id=s.id, state=SessionState(s.state), parked_at=_aware(s.parked_at), lat=s.lat, lon=s.lon,
        h_acc=s.h_acc_m, location_source=s.location_source, observations=obs, facilities=facilities,
        has_photo=s.has_photo, parking_probability=s.parking_probability, vehicle_id=s.vehicle_id,
    )


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
