"""Facility discovery: refresh from enabled providers (best effort), serve from the local cache."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.geo import bbox, haversine_m
from app.providers.base import CapabilityNotSupported, FacilityRecord, ProviderError
from app.providers.registry import ProviderRegistry
from app.repositories.orm import FacilityProvider, ParkingFacility

log = logging.getLogger(__name__)


def ensure_provider_rows(db: Session, registry: ProviderRegistry) -> None:
    for p in registry.all():
        row = db.get(FacilityProvider, p.provider_id)
        if row is None:
            db.add(FacilityProvider(id=p.provider_id, display_name=p.display_name, is_synthetic=p.is_synthetic,
                                    enabled=p.enabled))
        else:
            row.enabled, row.is_synthetic = p.enabled, p.is_synthetic
    db.commit()


def _upsert(db: Session, pid: str, rec: FacilityRecord) -> None:
    row = db.scalar(select(ParkingFacility).where(ParkingFacility.provider_id == pid,
                                                  ParkingFacility.external_ref == rec.external_ref))
    if row is None:
        row = ParkingFacility(provider_id=pid, external_ref=rec.external_ref)
        db.add(row)
    row.name, row.address, row.lat, row.lon = rec.name, rec.address, rec.lat, rec.lon
    row.kind, row.capacity = rec.kind, rec.capacity
    row.occupancy_status, row.occupancy_at = rec.occupancy_status, rec.occupancy_at
    row.attribution, row.is_synthetic = rec.provenance.attribution, rec.provenance.is_synthetic
    row.fetched_at = rec.provenance.fetched_at


def refresh(db: Session, registry: ProviderRegistry, lat: float, lon: float, radius_m: float) -> list[str]:
    degraded = []
    ensure_provider_rows(db, registry)
    for p in registry.enabled():
        if not p.capabilities().facility_discovery:
            continue
        try:
            for rec in p.discover_facilities(lat, lon, radius_m):
                _upsert(db, p.provider_id, rec)
        except (ProviderError, CapabilityNotSupported) as exc:
            log.warning("provider refresh failed", extra={"fields": {"provider": p.provider_id, "error": type(exc).__name__}})
            degraded.append(p.provider_id)
    db.commit()
    return degraded


def nearby(db: Session, lat: float, lon: float, radius_m: float, page: int, size: int,
           include_synthetic: bool) -> tuple[list[tuple[ParkingFacility, float]], int]:
    s, w, n, e = bbox(lat, lon, radius_m)
    q = select(ParkingFacility).where(ParkingFacility.lat.between(s, n), ParkingFacility.lon.between(w, e))
    if not include_synthetic:
        q = q.where(ParkingFacility.is_synthetic.is_(False))
    rows = [(f, haversine_m(lat, lon, f.lat, f.lon)) for f in db.scalars(q).all()]
    rows = sorted((r for r in rows if r[1] <= radius_m), key=lambda r: r[1])
    return rows[(page - 1) * size: page * size], len(rows)


def is_stale(f: ParkingFacility, ttl_s: int) -> bool:
    fa = f.fetched_at if f.fetched_at.tzinfo else f.fetched_at.replace(tzinfo=UTC)
    return (datetime.now(UTC) - fa).total_seconds() > ttl_s
