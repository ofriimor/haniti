#!/usr/bin/env python3
"""LIVE smoke test of the Tel Aviv GIS layers (run on a machine with internet access).

Verifies the fields the adapter depends on still exist and records what was actually returned.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import httpx  # noqa: E402

from app.providers.tel_aviv import TelAvivOpenDataProvider  # noqa: E402

BASE = "https://gisn.tel-aviv.gov.il/ArcGIS/rest/services/IView2/MapServer"
REQUIRED = {970: {"code_achoza", "shem_chenyon", "ktovet", "lat", "lon", "status_chenyon", "tr_status_chenyon"},
            556: {"oid", "name", "address", "num_vehicles", "covered"},
            555: {"oid_han", "shem_rechov", "ms_bait", "ms_koma", "num_cley_rechev"}}

ok = True
for layer, need in REQUIRED.items():
    meta = httpx.get(f"{BASE}/{layer}", params={"f": "json"}, timeout=15).json()
    have = {f["name"] for f in meta.get("fields", [])}
    missing = need - have
    print(f"layer {layer}: {meta.get('name')!r} sr={meta.get('extent', {}).get('spatialReference')} missing={sorted(missing) or 'none'}")
    ok &= not missing
p = TelAvivOpenDataProvider(BASE)
recs = p.discover_facilities(32.0853, 34.7818, 1500)
print(f"facilities within 1.5 km of central TLV: {len(recs)}")
print("statuses seen:", sorted({(r.raw.get('status_raw'), r.occupancy_status) for r in recs if r.external_ref.startswith('970')}, key=str))
sys.exit(0 if ok else 1)
