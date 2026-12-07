from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.api.v1.schemas import (
    ConsentIn,
    CorrectionIn,
    ObservationIn,
    ProviderLookupIn,
    SessionUpsert,
    VehicleIn,
    VehicleOut,
)
from app.localization.engine import to_contract
from app.providers.base import CapabilityNotSupported, ProviderNotAuthorized
from app.providers.registry import ProviderRegistry, get_registry
from app.repositories.db import get_db
from app.repositories.orm import ConsentRecord, Device, IdempotencyKey, ParkingSession, Vehicle
from app.security import idempotency
from app.security.auth import current_device
from app.services import audit
from app.services import sessions as svc

router = APIRouter(prefix="/v1")


# ------------------------------------------------------------------ vehicles
@router.post("/vehicles", response_model=VehicleOut, status_code=201, tags=["vehicles"])
def create_vehicle(body: VehicleIn, dev: Device = Depends(current_device), db: Session = Depends(get_db)) -> VehicleOut:
    v = Vehicle(owner_device_id=dev.id, nickname=body.nickname)
    db.add(v)
    db.flush()
    audit.record(db, dev.id, "vehicle.create", "vehicle", v.id)
    db.commit()
    return VehicleOut(id=v.id, nickname=v.nickname, plate_registered=v.plate_hmac is not None, created_at=v.created_at)


@router.get("/vehicles", response_model=list[VehicleOut], tags=["vehicles"])
def list_vehicles(dev: Device = Depends(current_device), db: Session = Depends(get_db)) -> list[VehicleOut]:
    rows = db.scalars(select(Vehicle).where(Vehicle.owner_device_id == dev.id)).all()
    return [VehicleOut(id=v.id, nickname=v.nickname, plate_registered=v.plate_hmac is not None, created_at=v.created_at)
            for v in rows]


@router.delete("/vehicles/{vehicle_id}", status_code=204, tags=["vehicles"])
def delete_vehicle(vehicle_id: str, dev: Device = Depends(current_device), db: Session = Depends(get_db)) -> Response:
    v = db.get(Vehicle, vehicle_id)
    if v is None or v.owner_device_id != dev.id:
        raise ApiError(404, "not_found", "Vehicle not found")
    db.delete(v)
    audit.record(db, dev.id, "vehicle.delete", "vehicle", vehicle_id)
    db.commit()
    return Response(status_code=204)


@router.post("/vehicles/{vehicle_id}/provider-lookup", tags=["vehicles"])
def provider_lookup(vehicle_id: str, body: ProviderLookupIn, dev: Device = Depends(current_device),
                    db: Session = Depends(get_db), registry: ProviderRegistry = Depends(get_registry)) -> dict:
    """Authorised lookup at an operator. Requires: own vehicle + recorded consent + operator token.
    There is deliberately NO endpoint that accepts a licence plate."""
    v = db.get(Vehicle, vehicle_id)
    if v is None or v.owner_device_id != dev.id:
        raise ApiError(404, "not_found", "Vehicle not found")
    consent = db.scalar(select(ConsentRecord).where(
        ConsentRecord.device_id == dev.id, ConsentRecord.purpose == f"provider_lookup:{body.provider_id}")
        .order_by(ConsentRecord.recorded_at.desc()))
    if consent is None or not consent.granted:
        audit.record(db, dev.id, "provider.lookup", "vehicle", vehicle_id, "denied", {"reason": "no_consent"})
        db.commit()
        raise ApiError(403, "consent_required", "Consent for this provider is required first")
    p = registry.get(body.provider_id)
    if p is None:
        raise ApiError(404, "not_found", "Provider not found")
    try:
        rec = p.authorized_vehicle_lookup(body.facility_ref, body.vehicle_token, consent.id)
    except (ProviderNotAuthorized, CapabilityNotSupported) as exc:
        audit.record(db, dev.id, "provider.lookup", "vehicle", vehicle_id, "denied", {"provider": body.provider_id})
        db.commit()
        raise ApiError(409, "provider_unavailable", str(exc)) from exc
    audit.record(db, dev.id, "provider.lookup", "vehicle", vehicle_id, "ok" if rec else "empty",
                 {"provider": body.provider_id})
    db.commit()
    if rec is None:
        return {"found": False}
    return {"found": True, "is_synthetic": rec.provenance.is_synthetic, "floor_label": rec.floor_label,
            "zone": rec.zone, "spot": rec.spot, "observed_at": rec.observed_at, "confidence": rec.confidence,
            "provider_id": rec.provenance.provider_id}


# ------------------------------------------------------------------ sessions
@router.post("/sessions", status_code=200, tags=["sessions"])
def upsert_session(body: SessionUpsert, response: Response, idempotency_key: str | None = Header(default=None),
                   dev: Device = Depends(current_device), db: Session = Depends(get_db)) -> dict:
    payload = body.model_dump(mode="json")
    cached = idempotency.lookup(db, idempotency_key, dev.id, payload)
    if cached:
        response.status_code = cached[0]
        response.headers["Idempotent-Replay"] = "true"
        return cached[1]
    s, created = svc.upsert(db, dev, body)
    out = {"id": s.id, "created": created, "client_version": s.client_version}
    response.status_code = 201 if created else 200
    idempotency.store(db, idempotency_key, dev.id, payload, response.status_code, out)
    return out


@router.get("/sessions", tags=["sessions"])
def list_sessions(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                  dev: Device = Depends(current_device), db: Session = Depends(get_db)) -> dict:
    rows, total = svc.list_sessions(db, dev, page, page_size)
    return {"items": [{"id": s.id, "status": s.status, "state": s.state, "parked_at": s.parked_at,
                       "trigger": s.trigger, "has_photo": s.has_photo} for s in rows],
            "page": page, "page_size": page_size, "total": total}


@router.get("/sessions/current", tags=["sessions"])
def current_session(dev: Device = Depends(current_device), db: Session = Depends(get_db)) -> dict:
    s = svc.current(db, dev)
    if s is None:
        raise ApiError(404, "no_active_session", "No active parking session")
    return svc.view(db, s).model_dump(mode="json")


@router.get("/sessions/{session_id}", tags=["sessions"])
def get_session(session_id: str, compact: bool = False, dev: Device = Depends(current_device),
                db: Session = Depends(get_db)) -> dict:
    s = svc._owned(db, dev, session_id)
    v = svc.view(db, s)
    return to_contract(v) if compact else v.model_dump(mode="json")


@router.post("/sessions/{session_id}/observations", tags=["sessions"])
def add_observations(session_id: str, body: list[ObservationIn], dev: Device = Depends(current_device),
                     db: Session = Depends(get_db)) -> dict:
    s = svc.add_observations(db, dev, session_id, body)
    return svc.view(db, s).model_dump(mode="json")


@router.post("/sessions/{session_id}/corrections", tags=["sessions"])
def correct(session_id: str, body: CorrectionIn, dev: Device = Depends(current_device),
            db: Session = Depends(get_db)) -> dict:
    s = svc.correct(db, dev, session_id, body)
    return svc.view(db, s).model_dump(mode="json")


@router.delete("/sessions/{session_id}", status_code=204, tags=["sessions"])
def delete_session(session_id: str, dev: Device = Depends(current_device), db: Session = Depends(get_db)) -> Response:
    svc.delete(db, dev, session_id)
    return Response(status_code=204)


# ------------------------------------------------------------------ consent & account
@router.post("/consents", status_code=201, tags=["privacy"])
def record_consent(body: ConsentIn, dev: Device = Depends(current_device), db: Session = Depends(get_db)) -> dict:
    c = ConsentRecord(device_id=dev.id, purpose=body.purpose, granted=body.granted, policy_version=body.policy_version)
    db.add(c)
    db.flush()
    audit.record(db, dev.id, "consent." + ("grant" if body.granted else "withdraw"), "consent", c.id,
                 detail={"purpose": body.purpose})
    db.commit()
    return {"id": c.id, "purpose": c.purpose, "granted": c.granted, "recorded_at": c.recorded_at}


@router.get("/consents", tags=["privacy"])
def list_consents(dev: Device = Depends(current_device), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(ConsentRecord).where(ConsentRecord.device_id == dev.id)
                      .order_by(ConsentRecord.recorded_at.desc())).all()
    return [{"id": c.id, "purpose": c.purpose, "granted": c.granted, "policy_version": c.policy_version,
             "recorded_at": c.recorded_at} for c in rows]


@router.delete("/account", status_code=204, tags=["privacy"])
def delete_account(dev: Device = Depends(current_device), db: Session = Depends(get_db)) -> Response:
    """Deletes all server-side data for this device and revokes its token. Audit keeps only the action."""
    db.execute(delete(ParkingSession).where(ParkingSession.owner_device_id == dev.id))
    db.execute(delete(Vehicle).where(Vehicle.owner_device_id == dev.id))
    db.execute(delete(ConsentRecord).where(ConsentRecord.device_id == dev.id))
    db.execute(delete(IdempotencyKey).where(IdempotencyKey.owner_device_id == dev.id))
    dev.revoked = True
    audit.record(db, dev.id, "account.delete", "device", dev.id)
    db.commit()
    return Response(status_code=204)
