"""Tel Aviv-Yafo municipal GIS (ArcGIS MapServer) parking layers.

Verified 2026-12-07 (docs/ISRAEL_DATA_SOURCES.md):
  970 Ahuzot HaHof lots (occupancy status + tariffs), 556 public lots, 555 private lots.
Native SR is EPSG:2039; we request outSR=4326. maxRecordCount=2000 -> paginate with resultOffset.
Occupancy status is facility-level ONLY. Nothing here identifies a vehicle.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

import httpx

from app.domain.geo import bbox, haversine_m
from app.providers.base import (
    FacilityRecord,
    ParkingProvider,
    ProviderCapabilities,
    ProviderError,
    ProviderHealth,
)

ATTRIBUTION = "מקור: עיריית תל אביב-יפו (Tel Aviv-Yafo Municipality open data)"
LICENCE_URL = "https://opendatasource.tel-aviv.gov.il/en/Pages/faq.aspx"

LAYER_AHUZOT = 970
LAYER_PUBLIC = 556
LAYER_PRIVATE = 555

_STATUS_MAP = (
    (("פנוי", "free", "available"), "free"),
    (("מעט", "few", "limited"), "few"),
    (("מלא", "full"), "full"),
    (("סגור", "closed"), "closed"),
)


def normalise_status(raw: str | None) -> str:
    if not raw:
        return "unknown"
    low = raw.strip().lower()
    for keys, val in _STATUS_MAP:
        if any(k in low for k in keys):
            return val
    return "unknown"


class TelAvivOpenDataProvider(ParkingProvider):
    provider_id = "tel_aviv_open_data"
    display_name = "Tel Aviv-Yafo Municipality GIS"

    def __init__(self, base_url: str, timeout_s: float = 8.0, cache_ttl_s: int = 300,
                 transport: httpx.BaseTransport | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.client = httpx.Client(timeout=timeout_s, transport=transport,
                                   headers={"User-Agent": "ParkTrace/0.1 (+contact: see README)"})
        self.cache_ttl_s = cache_ttl_s
        self._cache: dict[int, tuple[float, list[dict[str, Any]]]] = {}

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(facility_discovery=True, facility_metadata=True, occupancy=True)

    # -------------------------------------------------------------- fetching
    def _query_layer(self, layer: int, out_fields: str = "*") -> list[dict[str, Any]]:
        now = time.monotonic()
        cached = self._cache.get(layer)
        if cached and now - cached[0] < self.cache_ttl_s:
            return cached[1]
        features: list[dict[str, Any]] = []
        offset, page = 0, 1000
        while True:
            params = {
                "where": "1=1", "outFields": out_fields, "returnGeometry": "true", "outSR": "4326",
                "resultOffset": str(offset), "resultRecordCount": str(page), "f": "json",
            }
            try:
                r = self.client.get(f"{self.base_url}/{layer}/query", params=params)
                r.raise_for_status()
                body = r.json()
            except (httpx.HTTPError, ValueError) as exc:
                raise ProviderError(f"tel aviv layer {layer}: {exc}") from exc
            if "error" in body:
                raise ProviderError(f"tel aviv layer {layer}: {body['error']}")
            batch = body.get("features", [])
            features.extend(batch)
            if not body.get("exceededTransferLimit") or not batch or offset > 20000:
                break
            offset += len(batch)
        self._cache[layer] = (now, features)
        return features

    def _to_record(self, layer: int, feat: dict[str, Any]) -> FacilityRecord | None:
        a = feat.get("attributes", {})
        g = feat.get("geometry") or {}
        lat = a.get("lat") if layer == LAYER_AHUZOT else None
        lon = a.get("lon") if layer == LAYER_AHUZOT else None
        if lat is None or lon is None:
            lon, lat = g.get("x"), g.get("y")
        if lat is None or lon is None or not (29 < float(lat) < 34 and 34 < float(lon) < 36):
            return None  # outside Israel bbox => wrong SR or bad row; drop rather than guess
        prov = self._prov(ATTRIBUTION, LICENCE_URL)
        if layer == LAYER_AHUZOT:
            cap = a.get("mispar_mekomot_bchenyon")
            ts = a.get("tr_status_chenyon")
            return FacilityRecord(
                external_ref=f"970:{a.get('code_achoza') or a.get('oid_hof')}",
                name=a.get("shem_chenyon") or "חניון", address=a.get("ktovet"),
                lat=float(lat), lon=float(lon), provenance=prov, kind="unknown",
                capacity=cap if cap else None,  # observed: 0 means "not provided"
                occupancy_status=normalise_status(a.get("status_chenyon")),  # type: ignore[arg-type]
                occupancy_at=datetime.fromtimestamp(ts / 1000, UTC) if isinstance(ts, int | float) else None,
                raw={"status_raw": a.get("status_chenyon"), "tariff_note": a.get("hearot_taarif")},
            )
        if layer == LAYER_PUBLIC:
            covered = (a.get("covered") or "").strip()
            return FacilityRecord(
                external_ref=f"556:{a.get('oid')}", name=a.get("name") or "חניון ציבורי",
                address=a.get("address"), lat=float(lat), lon=float(lon), provenance=prov,
                kind="covered" if covered in ("כן", "מקורה", "yes") else "unknown",
                capacity=int(a["num_vehicles"]) if a.get("num_vehicles") else None,
                raw={"covered_raw": covered},
            )
        street = a.get("shem_rechov") or ""
        num = a.get("ms_bait")
        floor_hint = [int(a["ms_koma"])] if isinstance(a.get("ms_koma"), int) else []
        return FacilityRecord(
            external_ref=f"555:{a.get('oid_han')}", name=f"חניון פרטי {street} {num or ''}".strip(),
            address=f"{street} {num or ''}".strip() or None, lat=float(lat), lon=float(lon), provenance=prov,
            kind="unknown", capacity=a.get("num_cley_rechev") or None, floors_hint=floor_hint,
            raw={"usage": a.get("t_shimush")},
        )

    # -------------------------------------------------------------- contract
    def discover_facilities(self, lat: float, lon: float, radius_m: float) -> list[FacilityRecord]:
        s, w, n, e = bbox(lat, lon, radius_m)
        out: list[FacilityRecord] = []
        for layer in (LAYER_AHUZOT, LAYER_PUBLIC, LAYER_PRIVATE):
            for f in self._query_layer(layer):
                rec = self._to_record(layer, f)
                if rec and s <= rec.lat <= n and w <= rec.lon <= e and haversine_m(lat, lon, rec.lat, rec.lon) <= radius_m:
                    out.append(rec)
        return sorted(out, key=lambda r: haversine_m(lat, lon, r.lat, r.lon))

    def facility_metadata(self, facility_ref: str) -> FacilityRecord | None:
        layer_s, _, _ = facility_ref.partition(":")
        layer = int(layer_s)
        for f in self._query_layer(layer):
            rec = self._to_record(layer, f)
            if rec and rec.external_ref == facility_ref:
                return rec
        return None

    def occupancy(self, facility_ref: str) -> FacilityRecord | None:
        if not facility_ref.startswith("970:"):
            return None  # only layer 970 publishes status
        return self.facility_metadata(facility_ref)

    def health(self) -> ProviderHealth:
        t0 = time.perf_counter()
        try:
            r = self.client.get(f"{self.base_url}/{LAYER_AHUZOT}", params={"f": "json"})
            r.raise_for_status()
            ok = "fields" in r.json()
            return ProviderHealth(self.provider_id, "ok" if ok else "degraded", datetime.now(UTC),
                                  round((time.perf_counter() - t0) * 1000, 1),
                                  None if ok else "schema missing 'fields'")
        except Exception as exc:  # noqa: BLE001 - health must never raise
            return ProviderHealth(self.provider_id, "down", datetime.now(UTC), None, type(exc).__name__)
