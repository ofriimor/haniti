# Israeli Parking Data Sources

Retrieved 2026-12-07. **Network note:** the build workspace's shell could not reach `gisn.tel-aviv.gov.il` (egress allowlist). Schemas below were verified through a separate web-fetch tool; adapter tests run against fixtures built from those verified field names. A live smoke test is in `scripts/smoke_tel_aviv.py` for a networked machine.

## Tel Aviv ArcGIS (verified)

All three layers: point geometry, `maxRecordCount` 2000, query formats JSON / geoJSON / PBF, native spatial reference **EPSG:2039 (Israeli TM Grid)**. We request `outSR=4326`.

### Layer 970 — חניוני אחוזות החוף (Ahuzot HaHof lots) [D1, D4]
Occupancy-status layer. Description (paraphrased): lots shown by status — free, few spaces, full, closed, no information — with tariffs.

| Field | Type | Meaning |
|---|---|---|
| `oid_hof` | OID | object id |
| `code_achoza` | int | Ahuzot HaHof lot code |
| `shem_chenyon` | string | lot name |
| `ktovet` | string | address |
| `lat`, `lon` | double | WGS84 coordinates (also present as attributes) |
| `status_chenyon` | string | occupancy status |
| `tr_status_chenyon` | date | status timestamp |
| `mispar_mekomot_bchenyon` | int | capacity (sample rows returned 0 → treat 0 as unknown) |
| tariff fields (`taarif_*`, `chalon_*`, `hearot_taarif`) | string | free-text tariffs |
| `UniqueId`, `date_import`, `x`, `y`, `Shape` | — | system |

Sample query observations: results paginate (`exceededTransferLimit: true`); `date_import` was null.

### Layer 556 — חניונים ציבוריים (public lots) [D2]
Fields: `oid`, `address`, `lot_num`, `ms_rishui`, `name`, `rishui_address`, `description`, `num_vehicles`, `num_disabled`, `expiry_date`, `lot_area`, `license_date`, `achuzot`, `covered` (מקורה), `UniqueId`, `date_import`, `Shape`.
No occupancy. Useful for facility discovery; `covered` hints at roofed/underground.

### Layer 555 — חניונים פרטיים (private lots) [D3]
Fields: `oid_han`, `k_rechov`, `shem_rechov`, `ms_bait`, `shem_rechov_rev`, `k_shimush`, `t_shimush`, **`ms_koma` (floor number, smallint)**, `shetach_arnona`, `num_cley_rechev`, `x_coord`, `y_coord`, `UniqueId`, `date_import`, `Shape`.
`ms_koma` is a municipal-tax floor attribute of the record, **not** a vehicle floor; useful only as a hint that a facility spans floors.

## What none of these layers contain

No indoor maps, no zone definitions, no individual spaces, no vehicle-to-space association, no vehicle lookup. **Occupancy ≠ vehicle location.**

## Provider capability matrix

| Provider | Access | Auth | Licence | Freshness | Coverage | Coords | Occupancy | Indoor map | Floors | Zones | Spaces | Vehicle→space | Status in repo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tel Aviv GIS 970 | Public REST | None | TLV open-data terms (attribution; "as is") — see DATA_LICENSING | Status timestamp per lot (cadence unverified) | Ahuzot HaHof lots, TLV | ✅ | ✅ status | ❌ | ❌ | ❌ | ❌ | ❌ | **Implemented** `TelAvivOpenDataProvider` |
| Tel Aviv GIS 556 | Public REST | None | same | `date_import` | TLV public lots | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | **Implemented** |
| Tel Aviv GIS 555 | Public REST | None | same | `date_import` | TLV private lots | ✅ (ITM attrs + Shape) | ❌ | ❌ | hint | ❌ | ❌ | ❌ | **Implemented** (facility discovery only) |
| OpenStreetMap (Overpass) | Public | None | ODbL 1.0, attribution + share-alike on DB | Community | Israel-wide, uneven | ✅ | ❌ | rare | `levels` tag sometimes | ❌ | rare `parking_space` | ❌ | **Implemented** `OpenStreetMapProvider` (fixtures; live endpoint configurable) |
| Ahuzot HaHof direct | Unknown | Unknown | Unknown | — | — | — | via layer 970 | ❓ | ❓ | ❓ | ❓ | ❓ | Not integrated |
| AFCON / TIBA | Commercial | Contract | Contract | — | Integrator of Quercus in Israel [C9, C10] | — | — | ❓ | — | — | Quercus SC Indoor sites | Via BirdWatch, by contract | Disabled interface |
| Quercus BirdWatch | Commercial | Contract | Contract | Real-time (vendor) | Installed sites only | — | ✅ | kiosk maps | ✅ | ✅ | ✅ | ✅ per-space LPR | **Disabled** `QuercusProvider` |
| TKH Park Assist | Commercial | Contract | Contract | Real-time (vendor) | Installed sites only | — | ✅ | app maps | ✅ | ✅ | ✅ | ✅ LPR | **Disabled** `ParkAssistProvider` |
| ParkHelp | Commercial | Contract | Contract | — | Installed sites only | — | ✅ | ❓ | ❓ | ❓ | ✅ | 📣 Bluetooth find-your-car | **Disabled** `ParkHelpProvider` |
| Parkapp | **Not verified** | — | — | — | — | — | — | — | — | — | — | — | **Disabled** `ParkappProvider` |
| Parkopedia | Commercial | Contract | Contract | Dynamic predictions | 90 countries (vendor) | ✅ | 📣 predictions | ❌ | ❌ | ❌ | ❌ | ❌ | Not integrated (no need in P0) |
| YSB Group, Azrieli | **Not verified** | — | — | — | — | — | — | — | — | — | — | — | Not integrated |

## Contact points (public only)
- Tel Aviv-Yafo Municipality open data: via www.tel-aviv.gov.il (per portal FAQ [D5]).
- TKH Security: Amsterdam office listed on parking.net [C-profile].
- Quercus: marketing@quercus-technologies.com (from Quercus news page).
- AFCON: via AFCON Holdings (presentation [C21]).
No contact has been made.
