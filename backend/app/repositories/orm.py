"""SQLAlchemy ORM schema.

Portable across PostgreSQL (production, + PostGIS geography columns added by migration) and
SQLite (tests). lat/lon are stored as plain floats with composite B-tree indexes for bbox
pre-filtering; on PostGIS a generated geography column + GiST index is added (migration 0002).
No raw sensor streams are stored: only per-session summaries.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class User(Base):
    """Optional account (P1). Local-only usage never creates one."""

    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    locale: Mapped[str] = mapped_column(String(16), default="he-IL")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Device(Base):
    """Anonymous device credential. Only the SHA-256 of the bearer token is stored."""

    __tablename__ = "devices"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    token_sha256: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    platform: Mapped[str] = mapped_column(String(16), default="ios")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class Vehicle(Base):
    __tablename__ = "vehicles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    owner_device_id: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    nickname: Mapped[str] = mapped_column(String(64))
    # Plate is OPTIONAL and stored only as a keyed hash for provider matching; never plaintext.
    plate_hmac: Mapped[str | None] = mapped_column(String(64))
    plate_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class FacilityProvider(Base):
    __tablename__ = "facility_providers"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # e.g. "tel_aviv_open_data"
    display_name: Mapped[str] = mapped_column(String(128))
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    licence: Mapped[str | None] = mapped_column(Text)
    attribution: Mapped[str | None] = mapped_column(Text)


class ProviderIntegration(Base):
    """Operational state of an integration (credentials live in the secrets manager, not here)."""

    __tablename__ = "provider_integrations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    provider_id: Mapped[str] = mapped_column(ForeignKey("facility_providers.id"), index=True)
    status: Mapped[str] = mapped_column(String(32), default="disabled")  # disabled|active|degraded|down
    last_health_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_latency_ms: Mapped[float | None] = mapped_column(Float)
    last_error: Mapped[str | None] = mapped_column(Text)
    contract_ref: Mapped[str | None] = mapped_column(String(128))


class ParkingFacility(Base):
    __tablename__ = "parking_facilities"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    provider_id: Mapped[str] = mapped_column(ForeignKey("facility_providers.id"), index=True)
    external_ref: Mapped[str] = mapped_column(String(128))
    name: Mapped[str] = mapped_column(String(256))
    address: Mapped[str | None] = mapped_column(String(256))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    radius_m: Mapped[float] = mapped_column(Float, default=60.0)
    kind: Mapped[str | None] = mapped_column(String(32))  # underground | multi_storey | surface | unknown
    capacity: Mapped[int | None] = mapped_column(Integer)
    occupancy_status: Mapped[str | None] = mapped_column(String(32))
    occupancy_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attribution: Mapped[str | None] = mapped_column(Text)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    floors: Mapped[list[ParkingFloor]] = relationship(back_populates="facility", cascade="all, delete-orphan")
    __table_args__ = (
        UniqueConstraint("provider_id", "external_ref", name="uq_facility_provider_ref"),
        Index("ix_facility_lat_lon", "lat", "lon"),
    )


class ParkingFloor(Base):
    __tablename__ = "parking_floors"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    facility_id: Mapped[str] = mapped_column(ForeignKey("parking_facilities.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(16))
    level: Mapped[int | None] = mapped_column(Integer)
    height_m: Mapped[float | None] = mapped_column(Float)  # relative to entry, for barometric calibration
    height_source: Mapped[str | None] = mapped_column(String(32))
    facility: Mapped[ParkingFacility] = relationship(back_populates="floors")


class ParkingZone(Base):
    __tablename__ = "parking_zones"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    floor_id: Mapped[str] = mapped_column(ForeignKey("parking_floors.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(32))
    colour: Mapped[str | None] = mapped_column(String(32))


class ParkingSpot(Base):
    __tablename__ = "parking_spots"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    zone_id: Mapped[str] = mapped_column(ForeignKey("parking_zones.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(16))
    graph_node_id: Mapped[str | None] = mapped_column(String(64))


class IndoorMapVersion(Base):
    __tablename__ = "indoor_map_versions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    facility_id: Mapped[str] = mapped_column(ForeignKey("parking_facilities.id", ondelete="CASCADE"), index=True)
    version: Mapped[str] = mapped_column(String(32))
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_by: Mapped[str | None] = mapped_column(String(128))
    graph: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ParkingSession(Base):
    __tablename__ = "parking_sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)  # client-generated UUID (offline-first)
    owner_device_id: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    vehicle_id: Mapped[str | None] = mapped_column(ForeignKey("vehicles.id", ondelete="SET NULL"))
    state: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(32), default="active")
    trigger: Mapped[str] = mapped_column(String(64))
    parked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    h_acc_m: Mapped[float | None] = mapped_column(Float)
    location_source: Mapped[str] = mapped_column(String(32), default="none")
    parking_probability: Mapped[float | None] = mapped_column(Float)
    facility_id: Mapped[str | None] = mapped_column(ForeignKey("parking_facilities.id", ondelete="SET NULL"))
    has_photo: Mapped[bool] = mapped_column(Boolean, default=False)  # photo itself stays on device
    client_version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)
    observations: Mapped[list[LocationObservation]] = relationship(back_populates="session", cascade="all, delete-orphan")
    __table_args__ = (Index("ix_session_owner_parked", "owner_device_id", "parked_at"),)


class LocationObservation(Base):
    __tablename__ = "location_observations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("parking_sessions.id", ondelete="CASCADE"), index=True)
    field: Mapped[str] = mapped_column(String(16))   # facility|location|floor|zone|spot
    value: Mapped[dict | str | int | float | None] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(32))
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    evidence_id: Mapped[str | None] = mapped_column(String(64))
    provider_id: Mapped[str | None] = mapped_column(String(64))
    meta: Mapped[dict | None] = mapped_column(JSON)
    session: Mapped[ParkingSession] = relationship(back_populates="observations")


class SensorSummary(Base):
    """Per-session derived summary (no raw streams in production)."""

    __tablename__ = "sensor_summaries"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("parking_sessions.id", ondelete="CASCADE"), index=True)
    barometer_available: Mapped[bool] = mapped_column(Boolean, default=False)
    displacement_m: Mapped[float | None] = mapped_column(Float)
    displacement_sigma_m: Mapped[float | None] = mapped_column(Float)
    gps_lost_before_stop: Mapped[bool] = mapped_column(Boolean, default=False)
    drive_duration_s: Mapped[float | None] = mapped_column(Float)
    walk_steps: Mapped[int | None] = mapped_column(Integer)
    phone_placement: Mapped[str | None] = mapped_column(String(32))


class ConsentRecord(Base):
    __tablename__ = "consent_records"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(64))  # sync | provider_lookup:<id> | analytics | ground_truth
    granted: Mapped[bool] = mapped_column(Boolean)
    policy_version: Mapped[str] = mapped_column(String(16))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class AuditEvent(Base):
    """Security audit trail. Never contains coordinates, plates or photos."""

    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    actor_device_id: Mapped[str | None] = mapped_column(String(36), index=True)
    action: Mapped[str] = mapped_column(String(64))
    object_type: Mapped[str | None] = mapped_column(String(32))
    object_id: Mapped[str | None] = mapped_column(String(64))
    outcome: Mapped[str] = mapped_column(String(16), default="ok")
    detail: Mapped[dict | None] = mapped_column(JSON)


class AccuracyEvaluation(Base):
    __tablename__ = "accuracy_evaluations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    data_kind: Mapped[str] = mapped_column(String(16))  # synthetic | laboratory | real_world
    metric: Mapped[str] = mapped_column(String(64))
    numerator: Mapped[int | None] = mapped_column(Integer)
    denominator: Mapped[int | None] = mapped_column(Integer)
    value: Mapped[float | None] = mapped_column(Float)
    ci_low: Mapped[float | None] = mapped_column(Float)
    ci_high: Mapped[float | None] = mapped_column(Float)
    segment: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    details: Mapped[dict | None] = mapped_column(JSON)


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    owner_device_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    request_sha256: Mapped[str] = mapped_column(String(64))
    status_code: Mapped[int] = mapped_column(Integer)
    response: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
