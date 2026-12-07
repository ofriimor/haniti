"""OpenStreetMap parking facilities via Overpass API (ODbL; attribution required)."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

import httpx

from app.domain.geo import haversine_m
from app.providers.base import (
    FacilityRecord,
    ParkingProvider,
    ProviderCapabilities,
    ProviderError,
    ProviderHealth,
)

ATTRIBUTION = "© OpenStreetMap contributors"
LICENCE_URL = "https://www.openstreetmap.org/copyright"


def build_query(lat: float, lon: float, radius_m: float) -> str:
    r = int(radius_m)
    return (
        "[out:json][timeout:20];("
        f'nwr(around:{r},{lat},{lon})["amenity"="parking"]["parking"~"underground|multi-storey"];'
        f'nwr(around:{r},{lat},{lon})["amenity"="parking"]["location"="underground"];'
        ");out center tags;"
    )


class OpenStreetMapProvider(ParkingProvider):
    provider_id = "openstreetmap"
    display_name = "OpenStreetMap (Overpass)"

    def __init__(self, overpass_url: str, timeout_s: float = 8.0, transport: httpx.BaseTransport | None = None) -> None:
        self.url = overpass_url
        self.client = httpx.Client(timeout=timeout_s, transport=transport,
                                   headers={"User-Agent": "ParkTrace/0.1"})

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(facility_discovery=True, facility_metadata=True, floors=True)

    def discover_facilities(self, lat: float, lon: float, radius_m: float) -> list[FacilityRecord]:
        try:
            r = self.client.post(self.url, data={"data": build_query(lat, lon, radius_m)})
            r.raise_for_status()
            elements = r.json().get("elements", [])
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderError(f"overpass: {exc}") from exc
        out = []
        for el in elements:
            rec = self._to_record(el)
            if rec:
                out.append(rec)
        return sorted(out, key=lambda x: haversine_m(lat, lon, x.lat, x.lon))

    def _to_record(self, el: dict[str, Any]) -> FacilityRecord | None:
        tags = el.get("tags", {})
        c = el.get("center") or {"lat": el.get("lat"), "lon": el.get("lon")}
        if c.get("lat") is None:
            return None
        floors: list[int] = []
        levels = tags.get("levels") or tags.get("building:levels")
        underground = tags.get("parking") == "underground" or tags.get("location") == "underground"
        try:
            n = int(levels) if levels else 0
            floors = [-(i + 1) for i in range(n)] if underground else list(range(n))
        except ValueError:
            floors = []
        return FacilityRecord(
            external_ref=f"{el.get('type', 'x')}/{el.get('id')}",
            name=tags.get("name:he") or tags.get("name") or tags.get("name:en") or "חניון",
            address=" ".join(filter(None, [tags.get("addr:street"), tags.get("addr:housenumber")])) or None,
            lat=float(c["lat"]), lon=float(c["lon"]), provenance=self._prov(ATTRIBUTION, LICENCE_URL),
            kind="underground" if underground else tags.get("parking", "unknown").replace("-", "_"),
            capacity=int(tags["capacity"]) if str(tags.get("capacity", "")).isdigit() else None,
            floors_hint=floors, raw={"levels_tag": levels},
        )

    def health(self) -> ProviderHealth:
        t0 = time.perf_counter()
        try:
            r = self.client.post(self.url, data={"data": "[out:json];node(1);out;"})
            r.raise_for_status()
            return ProviderHealth(self.provider_id, "ok", datetime.now(UTC), round((time.perf_counter() - t0) * 1000, 1))
        except Exception as exc:  # noqa: BLE001
            return ProviderHealth(self.provider_id, "down", datetime.now(UTC), None, type(exc).__name__)
