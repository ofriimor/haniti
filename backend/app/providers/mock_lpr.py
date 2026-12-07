"""SYNTHETIC licence-plate-recognition provider for demos and tests.

Implements the same contract a real per-space LPR integration must honour: lookup requires an
owner-issued vehicle token AND a consent record id; plate-only lookup is impossible by design.
Every record is flagged is_synthetic=True and every name starts with "[SYNTHETIC]".
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta

from app.providers.base import (
    FacilityRecord,
    ParkingProvider,
    ProviderCapabilities,
    ProviderHealth,
    VehicleLocationRecord,
)

SYNTHETIC_FACILITY = {
    "external_ref": "mock:garage-1",
    "name": "[SYNTHETIC] Demo Mall Garage",
    "lat": 32.0700, "lon": 34.7940,  # fictional placement in Tel Aviv for demo maps
}


class MockLPRProvider(ParkingProvider):
    provider_id = "mock_lpr"
    display_name = "[SYNTHETIC] Mock LPR provider"
    is_synthetic = True

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(facility_discovery=True, floors=True, zones=True, spots=True,
                                    authorized_vehicle_lookup=True)

    def discover_facilities(self, lat: float, lon: float, radius_m: float) -> list[FacilityRecord]:
        if not self.enabled:
            return []
        f = SYNTHETIC_FACILITY
        return [FacilityRecord(external_ref=f["external_ref"], name=f["name"], lat=f["lat"], lon=f["lon"],
                               provenance=self._prov("SYNTHETIC DATA — not a real facility"), kind="underground",
                               floors_hint=[-1, -2, -3])]

    def authorized_vehicle_lookup(self, facility_ref: str, vehicle_token: str, consent_id: str) -> VehicleLocationRecord | None:
        if not self.enabled or not vehicle_token or not consent_id:
            return None
        h = int(hashlib.sha256(vehicle_token.encode()).hexdigest(), 16)
        floor = -(1 + h % 3)
        zone = "ABCD"[h % 4]
        return VehicleLocationRecord(
            facility_ref=facility_ref, floor_label=str(floor), zone=zone, spot=f"{zone}{100 + h % 60}",
            observed_at=datetime.now(UTC) - timedelta(minutes=h % 30), provenance=self._prov("SYNTHETIC DATA"),
            confidence=0.95,
        )

    def health(self) -> ProviderHealth:
        return ProviderHealth(self.provider_id, "ok" if self.enabled else "disabled", datetime.now(UTC), 0.1,
                              "synthetic")
