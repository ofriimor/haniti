"""Core domain types shared by the engine, API and evaluation harness.

Mirrors packages/contracts/parking_session.schema.json and the Swift ParkTraceCore types.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class SessionState(StrEnum):
    IDLE = "IDLE"
    DRIVING = "DRIVING"
    PARKING_CANDIDATE = "PARKING_CANDIDATE"
    PARKED = "PARKED"
    WALKING_AWAY = "WALKING_AWAY"
    RETURNING = "RETURNING"
    VEHICLE_RETRIEVED = "VEHICLE_RETRIEVED"
    UNKNOWN = "UNKNOWN"


class VerificationStatus(StrEnum):
    UNKNOWN = "unknown"        # no usable evidence
    ESTIMATED = "estimated"    # inferred (barometer, GPS-derived match, dead reckoning, motion)
    OBSERVED = "observed"      # directly observed by one source (OCR, provider, manual entry)
    VERIFIED = "verified"      # user-confirmed, or >=2 independent direct sources agree


class EvidenceSource(StrEnum):
    GPS = "gps"
    MOTION = "motion"
    BAROMETER = "barometer"
    BAROMETER_CALIBRATED = "barometer_calibrated"
    OCR = "ocr"
    USER = "user"
    MANUAL_SAVE = "manual_save"
    SHORTCUT = "shortcut"
    PROVIDER_LPR = "provider_lpr"
    FACILITY_MATCH = "facility_match"
    PDR = "pdr"


DIRECT_SOURCES = {EvidenceSource.OCR, EvidenceSource.USER, EvidenceSource.PROVIDER_LPR, EvidenceSource.MANUAL_SAVE}
INFERRED_SOURCES = {
    EvidenceSource.GPS, EvidenceSource.MOTION, EvidenceSource.BAROMETER, EvidenceSource.BAROMETER_CALIBRATED,
    EvidenceSource.FACILITY_MATCH, EvidenceSource.PDR, EvidenceSource.SHORTCUT,
}

ConfidenceKind = Literal["heuristic", "calibrated"]


class Alternative(BaseModel):
    value: Any
    source: EvidenceSource
    score: float


class FieldEstimate(BaseModel):
    """One field of the parking location (facility, location, floor, zone, spot, ...)."""

    value: Any | None = None
    source: EvidenceSource | None = None
    observed_at: datetime | None = None
    uncertainty: dict[str, Any] | None = None
    verification_status: VerificationStatus = VerificationStatus.UNKNOWN
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    confidence_kind: ConfidenceKind = "heuristic"
    conflicting: bool = False
    alternatives: list[Alternative] = Field(default_factory=list)
    explanation: str | None = None

    @classmethod
    def unknown(cls, explanation: str | None = None) -> FieldEstimate:
        return cls(explanation=explanation)


class GeoPoint(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    horizontal_accuracy_m: float | None = Field(default=None, ge=0)


class FloorValue(BaseModel):
    """A floor as shown on signs plus, when known, a numeric level (negative = below ground)."""

    label: str
    level: int | None = None


class NavigationCapability(BaseModel):
    outdoor_available: bool = False
    indoor_available: bool = False
    level: Literal["A_verified_map", "B_recorded_route", "C_landmarks", "none"] = "none"
    reasons: list[str] = Field(default_factory=list)


class ParkingSessionView(BaseModel):
    parking_session_id: str
    status: SessionState
    vehicle_id: str | None = None
    parked_at: datetime | None = None
    facility: FieldEstimate = Field(default_factory=FieldEstimate)
    location: FieldEstimate = Field(default_factory=FieldEstimate)
    floor: FieldEstimate = Field(default_factory=FieldEstimate)
    zone: FieldEstimate = Field(default_factory=FieldEstimate)
    spot: FieldEstimate = Field(default_factory=FieldEstimate)
    indoor_route: FieldEstimate = Field(default_factory=FieldEstimate)
    navigation: NavigationCapability = Field(default_factory=NavigationCapability)
    parking_probability: float | None = None
    is_synthetic: bool = False
