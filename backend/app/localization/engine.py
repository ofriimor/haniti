"""Builds the user-facing ParkingSessionView from an engine session + observations.

This is the single place where evidence turns into what the user sees, so the honesty rules
live here: unknown stays null, estimates are labelled, spot is never inferred.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.domain.geo import haversine_m
from app.domain.models import (
    EvidenceSource,
    FieldEstimate,
    NavigationCapability,
    ParkingSessionView,
    SessionState,
    VerificationStatus,
)
from app.localization.floor import FloorEstimate
from app.localization.fusion import Observation, fuse_field
from app.localization.navigation import choose_level
from app.localization.ocr_parser import ParsedSignage

# Spot may ONLY come from these sources (ADR D-007).
SPOT_ALLOWED_SOURCES = {EvidenceSource.OCR, EvidenceSource.USER, EvidenceSource.PROVIDER_LPR, EvidenceSource.MANUAL_SAVE}


@dataclass
class FacilityCandidate:
    facility_id: str
    name: str
    lat: float
    lon: float
    radius_m: float = 60.0
    provider_id: str = ""
    is_synthetic: bool = False


def observations_from_ocr(parsed: ParsedSignage, observed_at: datetime, photo_id: str) -> list[Observation]:
    obs: list[Observation] = []
    for name in ("floor", "zone", "spot"):
        for c in getattr(parsed, name):
            obs.append(Observation(field=name, value=c.value, source=EvidenceSource.OCR, observed_at=observed_at,
                                   confidence=c.confidence, evidence_id=photo_id, meta={"rule": c.rule, "raw": c.raw}))
    return obs


def observation_from_floor_estimate(est: FloorEstimate, observed_at: datetime) -> Observation | None:
    if not est.available or not est.calibrated or est.level_label is None:
        return None  # uncalibrated displacement is shown as an estimate, never fused as a floor label
    return Observation(field="floor", value={"label": est.level_label, "level": est.level},
                       source=EvidenceSource.BAROMETER_CALIBRATED, observed_at=observed_at,
                       confidence=est.probability or 0.5,
                       uncertainty={"sigma_m": est.sigma_m, "displacement_m": est.displacement_m})


def match_facility(lat: float | None, lon: float | None, acc_m: float | None,
                   facilities: list[FacilityCandidate]) -> tuple[FacilityCandidate | None, float]:
    if lat is None or lon is None or not facilities:
        return None, 0.0
    best, best_score = None, 0.0
    for f in facilities:
        d = haversine_m(lat, lon, f.lat, f.lon)
        reach = f.radius_m + (acc_m or 0.0)
        if d <= reach:
            score = 1.0 - d / (reach + 1e-6) * 0.5
            if score > best_score:
                best, best_score = f, score
    return best, best_score


def build_view(
    *,
    session_id: str,
    state: SessionState,
    parked_at: datetime | None,
    lat: float | None,
    lon: float | None,
    h_acc: float | None,
    location_source: str,
    observations: list[Observation],
    floor_estimate: FloorEstimate | None = None,
    facilities: list[FacilityCandidate] | None = None,
    has_photo: bool = False,
    recorded_route: bool = False,
    verified_indoor_graph: bool = False,
    indoor_position_known: bool = False,
    parking_probability: float | None = None,
    vehicle_id: str | None = None,
    now: datetime | None = None,
) -> ParkingSessionView:
    now = now or datetime.now(UTC)
    obs = list(observations)

    # Location ---------------------------------------------------------------
    if lat is not None and lon is not None:
        src = EvidenceSource.GPS
        status = VerificationStatus.ESTIMATED
        expl = "last reliable GPS position" if location_source == "gps" else \
            "GPS was lost before you parked; this is the last reliable position and may be the garage entrance"
        if location_source == "manual":
            src, status, expl = EvidenceSource.MANUAL_SAVE, VerificationStatus.OBSERVED, "saved by you"
        location = FieldEstimate(value={"lat": lat, "lon": lon}, source=src, observed_at=parked_at,
                                 uncertainty={"horizontal_m": h_acc}, verification_status=status,
                                 confidence=None, explanation=expl)
    else:
        location = FieldEstimate.unknown("no reliable location was available")

    # Facility ---------------------------------------------------------------
    fac, score = match_facility(lat, lon, h_acc, facilities or [])
    if fac:
        obs.append(Observation(field="facility", value={"id": fac.facility_id, "name": fac.name},
                               source=EvidenceSource.FACILITY_MATCH, observed_at=parked_at or now,
                               confidence=score, provider_id=fac.provider_id))
    facility = fuse_field("facility", [o for o in obs if o.field == "facility"], now) if any(
        o.field == "facility" for o in obs) else FieldEstimate.unknown("no known facility near this position")

    # Floor --------------------------------------------------------------------
    if floor_estimate is not None:
        o = observation_from_floor_estimate(floor_estimate, parked_at or now)
        if o:
            obs.append(o)
    floor = fuse_field("floor", obs, now)
    if floor.verification_status == VerificationStatus.UNKNOWN and floor_estimate and floor_estimate.available:
        # Uncalibrated barometer: show displacement, keep value null (spec §11).
        lo, hi = floor_estimate.levels_range or (None, None)
        floor = FieldEstimate(
            value=None, source=EvidenceSource.BAROMETER, observed_at=parked_at,
            uncertainty={"displacement_m": floor_estimate.displacement_m, "sigma_m": floor_estimate.sigma_m,
                         "levels_range": [lo, hi]},
            verification_status=VerificationStatus.ESTIMATED,
            explanation=f"about {abs(floor_estimate.displacement_m or 0):.0f} m "
                        f"{'below' if (floor_estimate.displacement_m or 0) < 0 else 'above'} the entrance "
                        "(experimental estimate; floor number not verified)",
        )

    zone = fuse_field("zone", obs, now)
    spot_obs = [o for o in obs if o.field == "spot" and o.source in SPOT_ALLOWED_SOURCES]
    spot = fuse_field("spot", spot_obs, now)

    has_landmarks = any(f.value is not None for f in (floor, zone, spot)) or has_photo
    level, reasons = choose_level(verified_graph=verified_indoor_graph, localisation_reference=indoor_position_known,
                                  recorded_route=recorded_route, has_landmarks=has_landmarks)
    nav = NavigationCapability(outdoor_available=location.value is not None,
                               indoor_available=level in ("A_verified_map", "B_recorded_route"),
                               level=level, reasons=reasons)
    indoor_route = FieldEstimate(value=level if nav.indoor_available else None,
                                 verification_status=VerificationStatus.VERIFIED if level == "A_verified_map"
                                 else VerificationStatus.ESTIMATED if level == "B_recorded_route"
                                 else VerificationStatus.UNKNOWN,
                                 explanation="; ".join(reasons) or None)

    return ParkingSessionView(
        parking_session_id=session_id, status=state, vehicle_id=vehicle_id, parked_at=parked_at,
        facility=facility, location=location, floor=floor, zone=zone, spot=spot, indoor_route=indoor_route,
        navigation=nav, parking_probability=parking_probability,
        is_synthetic=any(o.meta.get("synthetic") for o in obs) or bool(fac and fac.is_synthetic),
    )


def to_contract(view: ParkingSessionView) -> dict[str, Any]:
    """Compact JSON matching the spec's example data contract."""
    def f(e: FieldEstimate) -> dict[str, Any]:
        return {"value": e.value, "source": e.source.value if e.source else None,
                "verification_status": e.verification_status.value, "confidence": e.confidence,
                "confidence_kind": e.confidence_kind, "conflicting": e.conflicting}
    return {
        "parking_session_id": view.parking_session_id,
        "status": view.status.value.lower(),
        "facility": f(view.facility), "location": f(view.location), "floor": f(view.floor),
        "zone": f(view.zone), "spot": f(view.spot),
        "navigation": {"outdoor_available": view.navigation.outdoor_available,
                       "indoor_available": view.navigation.indoor_available, "level": view.navigation.level},
    }
