from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class DeviceCreate(BaseModel):
    platform: Literal["ios", "android", "web"] = "ios"


class DeviceCreated(BaseModel):
    device_id: str
    token: str = Field(description="Shown once. Store in the Keychain.")


class Page(BaseModel):
    items: list[Any]
    page: int
    page_size: int
    total: int


class FacilityOut(BaseModel):
    id: str
    provider_id: str
    name: str
    address: str | None
    lat: float
    lon: float
    distance_m: float | None = None
    kind: str | None
    capacity: int | None
    occupancy_status: str | None
    occupancy_at: datetime | None
    attribution: str | None
    is_synthetic: bool
    fetched_at: datetime


class FacilityPage(BaseModel):
    items: list[FacilityOut]
    page: int
    page_size: int
    total: int
    degraded_providers: list[str] = []


class VehicleIn(BaseModel):
    nickname: str = Field(min_length=1, max_length=64)


class VehicleOut(BaseModel):
    id: str
    nickname: str
    plate_registered: bool
    created_at: datetime


class ObservationIn(BaseModel):
    field: Literal["facility", "floor", "zone", "spot"]
    value: Any
    source: Literal["ocr", "user", "barometer", "barometer_calibrated", "provider_lpr", "manual_save", "pdr"]
    confidence: float = Field(default=1.0, ge=0, le=1)
    observed_at: datetime
    evidence_id: str | None = Field(default=None, max_length=64)

    @field_validator("value")
    @classmethod
    def _small(cls, v: Any) -> Any:
        if isinstance(v, str) and len(v) > 64:
            raise ValueError("value too long")
        return v


class SessionUpsert(BaseModel):
    id: str = Field(pattern=r"^[0-9a-fA-F-]{36}$", description="Client-generated UUID (offline-first)")
    vehicle_id: str | None = None
    state: Literal["PARKED", "WALKING_AWAY", "RETURNING", "VEHICLE_RETRIEVED", "UNKNOWN"] = "PARKED"
    status: Literal["active", "low_confidence", "cancelled", "retrieved", "superseded"] = "active"
    trigger: str = Field(max_length=64)
    parked_at: datetime
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    h_acc_m: float | None = Field(default=None, ge=0, le=5000)
    location_source: Literal["gps", "gps_last_reliable", "manual", "none"] = "none"
    parking_probability: float | None = Field(default=None, ge=0, le=1)
    has_photo: bool = False
    client_version: int = Field(default=1, ge=1)
    observations: list[ObservationIn] = Field(default_factory=list, max_length=50)


class CorrectionIn(BaseModel):
    field: Literal["floor", "zone", "spot", "facility"] | None = None
    value: Any = None
    action: Literal["set_value", "not_parked", "confirm", "retrieved"] = "set_value"


class ConsentIn(BaseModel):
    purpose: str = Field(pattern=r"^(sync|analytics|ground_truth|provider_lookup:[a-z0-9_]+)$")
    granted: bool
    policy_version: str = Field(max_length=16)


class OcrLineIn(BaseModel):
    text: str = Field(max_length=200)
    confidence: float = Field(ge=0, le=1)


class OcrParseIn(BaseModel):
    lines: list[OcrLineIn] = Field(max_length=100)


class RouteRequest(BaseModel):
    facility_id: str
    from_node: str
    to_node: str
    accessible_only: bool = False


class ProviderLookupIn(BaseModel):
    provider_id: str
    facility_ref: str
    vehicle_token: str = Field(min_length=8, max_length=256, description="Operator-issued token; never a plate")
