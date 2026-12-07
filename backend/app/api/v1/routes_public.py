from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.api.v1.schemas import (
    DeviceCreate,
    DeviceCreated,
    FacilityOut,
    FacilityPage,
    OcrParseIn,
    RouteRequest,
)
from app.core.config import get_settings
from app.localization.navigation import Edge, IndoorGraph, Node, RouteError, a_star
from app.localization.ocr_parser import OcrLine, SignageParser
from app.providers.registry import ProviderRegistry, get_registry
from app.repositories.db import get_db
from app.repositories.orm import Device, IndoorMapVersion, ParkingFacility
from app.security.auth import current_device, new_device_token, sha256_hex
from app.services import audit
from app.services import facilities as fac_svc

router = APIRouter(prefix="/v1")
_parser = SignageParser()


@router.get("/health", tags=["ops"])
def health() -> dict:
    return {"status": "ok"}


@router.get("/health/ready", tags=["ops"])
def ready(db: Session = Depends(get_db)) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ready", "demo_mode": get_settings().demo_mode}


@router.post("/devices", response_model=DeviceCreated, status_code=201, tags=["auth"])
def register_device(body: DeviceCreate, db: Session = Depends(get_db)) -> DeviceCreated:
    token = new_device_token()
    dev = Device(token_sha256=sha256_hex(token), platform=body.platform)
    db.add(dev)
    db.flush()
    audit.record(db, dev.id, "device.register", "device", dev.id)
    db.commit()
    return DeviceCreated(device_id=dev.id, token=token)


@router.get("/providers", tags=["providers"])
def providers(registry: ProviderRegistry = Depends(get_registry), _: Device = Depends(current_device)) -> list[dict]:
    out = []
    for p in registry.all():
        item = {"id": p.provider_id, "name": p.display_name, "enabled": p.enabled, "is_synthetic": p.is_synthetic,
                "capabilities": p.capabilities().as_dict()}
        if hasattr(p, "requirements") and not p.enabled:
            item["missing_requirements"] = list(p.requirements)  # type: ignore[attr-defined]
        out.append(item)
    return out


@router.get("/providers/health", tags=["providers"])
def providers_health(registry: ProviderRegistry = Depends(get_registry), _: Device = Depends(current_device)) -> list[dict]:
    return [h.__dict__ for h in (p.health() for p in registry.all())]


@router.get("/facilities", response_model=FacilityPage, tags=["facilities"])
def discover(
    lat: float = Query(ge=29.0, le=34.0), lon: float = Query(ge=34.0, le=36.0),
    radius_m: float = Query(500, ge=10, le=3000), page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    refresh: bool = True, db: Session = Depends(get_db), registry: ProviderRegistry = Depends(get_registry),
    _: Device = Depends(current_device),
) -> FacilityPage:
    degraded = fac_svc.refresh(db, registry, lat, lon, radius_m) if refresh else []
    rows, total = fac_svc.nearby(db, lat, lon, radius_m, page, page_size, include_synthetic=get_settings().demo_mode)
    items = [FacilityOut(id=f.id, provider_id=f.provider_id, name=f.name, address=f.address, lat=f.lat, lon=f.lon,
                         distance_m=round(d, 1), kind=f.kind, capacity=f.capacity, occupancy_status=f.occupancy_status,
                         occupancy_at=f.occupancy_at, attribution=f.attribution, is_synthetic=f.is_synthetic,
                         fetched_at=f.fetched_at) for f, d in rows]
    return FacilityPage(items=items, page=page, page_size=page_size, total=total, degraded_providers=degraded)


@router.get("/facilities/{facility_id}", response_model=FacilityOut, tags=["facilities"])
def facility(facility_id: str, db: Session = Depends(get_db), _: Device = Depends(current_device)) -> FacilityOut:
    f = db.get(ParkingFacility, facility_id)
    if f is None:
        raise ApiError(404, "not_found", "Facility not found")
    return FacilityOut(id=f.id, provider_id=f.provider_id, name=f.name, address=f.address, lat=f.lat, lon=f.lon,
                       kind=f.kind, capacity=f.capacity, occupancy_status=f.occupancy_status, occupancy_at=f.occupancy_at,
                       attribution=f.attribution, is_synthetic=f.is_synthetic, fetched_at=f.fetched_at)


@router.get("/facilities/{facility_id}/indoor-map", tags=["navigation"])
def indoor_map(facility_id: str, db: Session = Depends(get_db), _: Device = Depends(current_device)) -> dict:
    m = db.scalar(select(IndoorMapVersion).where(IndoorMapVersion.facility_id == facility_id,
                                                 IndoorMapVersion.verified.is_(True))
                  .order_by(IndoorMapVersion.created_at.desc()))
    if m is None:
        raise ApiError(404, "no_verified_map", "No verified indoor map exists for this facility",
                       {"fallback": "landmark guidance (level C)"})
    return {"facility_id": facility_id, "version": m.version, "verified_by": m.verified_by, "graph": m.graph}


@router.post("/navigation/route", tags=["navigation"])
def route(body: RouteRequest, db: Session = Depends(get_db), _: Device = Depends(current_device)) -> dict:
    m = db.scalar(select(IndoorMapVersion).where(IndoorMapVersion.facility_id == body.facility_id,
                                                 IndoorMapVersion.verified.is_(True))
                  .order_by(IndoorMapVersion.created_at.desc()))
    if m is None:
        raise ApiError(404, "no_verified_map", "Indoor routing unavailable: no verified map",
                       {"fallback": "landmark guidance (level C)"})
    g = IndoorGraph(body.facility_id, m.version, True,
                    {n["id"]: Node(**n) for n in m.graph.get("nodes", [])},
                    [Edge(**e) for e in m.graph.get("edges", [])])
    try:
        r = a_star(g, body.from_node, body.to_node, body.accessible_only)
    except RouteError as exc:
        raise ApiError(422, "no_route", str(exc)) from exc
    return {"nodes": r.node_ids, "length_m": r.length_m, "edge_kinds": r.edge_kinds, "map_version": m.version}


@router.post("/ocr/parse", tags=["ocr"])
def ocr_parse(body: OcrParseIn, _: Device = Depends(current_device)) -> dict:
    """Parses OCR *text* only. Images are never uploaded; recognition happens on device."""
    return _parser.parse([OcrLine(line.text, line.confidence) for line in body.lines]).summary()
