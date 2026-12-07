"""Provider adapter contract.

Every provider declares its capabilities; callers must check them. Every returned record
carries provenance (provider id, synthetic flag, fetch time, attribution). Providers are
evidence sources, never ground truth.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal


class ProviderError(Exception):
    pass


class ProviderNotAuthorized(ProviderError):
    """Raised by commercial adapters until documentation, contract and credentials exist."""


class CapabilityNotSupported(ProviderError):
    pass


@dataclass(frozen=True)
class ProviderCapabilities:
    facility_discovery: bool = False
    facility_metadata: bool = False
    floors: bool = False
    zones: bool = False
    spots: bool = False
    indoor_maps: bool = False
    occupancy: bool = False
    authorized_vehicle_lookup: bool = False
    health: bool = True

    def as_dict(self) -> dict[str, bool]:
        return dict(self.__dict__)


@dataclass
class Provenance:
    provider_id: str
    is_synthetic: bool
    fetched_at: datetime
    attribution: str | None = None
    licence_url: str | None = None


@dataclass
class FacilityRecord:
    external_ref: str
    name: str
    lat: float
    lon: float
    provenance: Provenance
    address: str | None = None
    kind: str | None = None
    capacity: int | None = None
    occupancy_status: Literal["free", "few", "full", "closed", "unknown"] | None = None
    occupancy_at: datetime | None = None
    floors_hint: list[int] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class VehicleLocationRecord:
    """Result of an AUTHORIZED vehicle lookup at a facility. Never from plate alone."""

    facility_ref: str
    floor_label: str | None
    zone: str | None
    spot: str | None
    observed_at: datetime
    provenance: Provenance
    confidence: float = 0.9


@dataclass
class ProviderHealth:
    provider_id: str
    status: Literal["ok", "degraded", "down", "disabled"]
    checked_at: datetime
    latency_ms: float | None = None
    detail: str | None = None


class ParkingProvider(ABC):
    provider_id: str = "abstract"
    display_name: str = "Abstract provider"
    is_synthetic: bool = False
    enabled: bool = True

    @abstractmethod
    def capabilities(self) -> ProviderCapabilities: ...

    def discover_facilities(self, lat: float, lon: float, radius_m: float) -> list[FacilityRecord]:
        raise CapabilityNotSupported(f"{self.provider_id}: facility discovery")

    def facility_metadata(self, facility_ref: str) -> FacilityRecord | None:
        raise CapabilityNotSupported(f"{self.provider_id}: facility metadata")

    def floors(self, facility_ref: str) -> list[dict[str, Any]]:
        raise CapabilityNotSupported(f"{self.provider_id}: floors")

    def zones(self, facility_ref: str) -> list[dict[str, Any]]:
        raise CapabilityNotSupported(f"{self.provider_id}: zones")

    def spots(self, facility_ref: str) -> list[dict[str, Any]]:
        raise CapabilityNotSupported(f"{self.provider_id}: spots")

    def indoor_map(self, facility_ref: str) -> dict[str, Any] | None:
        raise CapabilityNotSupported(f"{self.provider_id}: indoor maps")

    def occupancy(self, facility_ref: str) -> FacilityRecord | None:
        raise CapabilityNotSupported(f"{self.provider_id}: occupancy")

    def authorized_vehicle_lookup(self, facility_ref: str, vehicle_token: str, consent_id: str) -> VehicleLocationRecord | None:
        raise CapabilityNotSupported(f"{self.provider_id}: vehicle lookup")

    @abstractmethod
    def health(self) -> ProviderHealth: ...

    def _prov(self, attribution: str | None = None, licence_url: str | None = None) -> Provenance:
        return Provenance(self.provider_id, self.is_synthetic, datetime.now(UTC), attribution, licence_url)
