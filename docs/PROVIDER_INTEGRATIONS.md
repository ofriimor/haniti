# Provider Integrations

## Interface
`backend/app/providers/base.py` defines `ParkingProvider` with capability discovery:

```
capabilities() -> ProviderCapabilities   # which of the 10 functions are supported
discover_facilities(lat, lon, radius_m)
facility_metadata(facility_ref)
floors(facility_ref) / zones(...) / spots(...)
indoor_map(facility_ref)
occupancy(facility_ref)
authorized_vehicle_lookup(facility_ref, vehicle_token, consent)   # never plate-only
health() -> ProviderHealth
```
Every result carries `provenance`: provider id, `is_synthetic`, `fetched_at`, attribution, licence.

## Adapters

| Adapter | State | Notes |
|---|---|---|
| `TelAvivOpenDataProvider` | **Enabled** | Layers 970/556/555, `outSR=4326`, pagination via `resultOffset`, status normalization (Hebrew → enum). Fixtures in `backend/tests/fixtures/tel_aviv_*.json` built from the verified schema (values synthetic, labeled). |
| `OpenStreetMapProvider` | **Enabled** | Overpass QL for `amenity=parking` with `parking=underground|multi-storey`, reads `levels`, `name`, `name:he`. Endpoint configurable. |
| `MockLPRProvider` | **Enabled only when `PARKTRACE_DEMO_MODE=true`** | Returns `is_synthetic=true`, facility names prefixed "[SYNTHETIC]". Requires a vehicle token *and* consent record — same contract as a real LPR provider. |
| `QuercusProvider`, `ParkAssistProvider`, `ParkHelpProvider`, `ParkappProvider` | **Disabled** | Raise `ProviderNotAuthorized`. No endpoints invented. Each documents what is needed below. |

## What each commercial integration needs before enabling
1. Written API documentation from the vendor (no reverse engineering).
2. Signed data-processing agreement with the *operator* of each facility (the operator, not the vendor, is usually the data controller).
3. Credentials stored in the secrets manager (`PARKTRACE_<PROVIDER>_*`), never in the repo.
4. A vehicle-ownership verification flow (e.g., operator-issued token or registered-plate confirmation) so lookup is never "plate alone".
5. Contract tests against a vendor sandbox.

## Trust policy
Provider data is evidence, not truth: an LPR result enters fusion with its own reliability prior (0.95 default, configurable) and is overridden by a *newer contradicting* observation (e.g., user correction). See `localization/fusion.py`.
