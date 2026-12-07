# Architecture

## Shape

```mermaid
flowchart LR
  subgraph iPhone [iPhone — source of truth, works offline]
    S[Sensors<br/>CoreMotion · CoreLocation · CMAltimeter] --> D[ParkingDetector]
    I[App Intents<br/>SaveParkingIntent ← CarPlay Shortcut] --> D
    D --> SM[ParkTraceCore<br/>StateMachine]
    SM --> ST[(SwiftData<br/>App Group)]
    CAM[Sign photo] --> OCR[Vision OCR] --> P[SignageParser] --> F[Fusion]
    ST --> F --> UI[SwiftUI: Current parking · Guidance]
    ST --> W[WidgetKit snapshot]
  end
  subgraph Backend [Backend — optional, modular monolith]
    API[FastAPI /v1] --> SV[services] --> R[(PostgreSQL + PostGIS)]
    SV --> PR[providers: Tel Aviv GIS · OSM · Mock LPR · disabled commercial]
    SV --> LOC[localization engine<br/>Python reference]
    H[replay harness] --> LOC
  end
  ADM[Next.js admin<br/>aggregates only] --> API
  ST -. opt-in sync, idempotent .-> API
```

## Principles → mechanisms

| Principle | Mechanism |
|---|---|
| Zero-touch first | CarPlay-disconnect Shortcut → `SaveParkingIntent`; motion history replay after background wakes |
| One-tap retrieval | `CurrentParkingView` is the root screen; widget deep-links to guidance |
| Offline-first | SwiftData in App Group; backend never required |
| Honest uncertainty | Field-level `FieldEstimate` with source/status/conflict; unknown = `null` |
| Never fabricate | Spot only from OCR/user/authorised LPR (ADR D-007); uncalibrated barometer never becomes a floor label (D-006); no indoor route without a verified graph |
| Battery | High-accuracy location + altimeter only during a detected drive; passive significant-change otherwise |
| Provider independence | `ParkingProvider` interface + capability discovery |
| Privacy | Local-first, no photo upload, no coordinates in logs, no plate lookup endpoint |

## Engine (identical rules in Python and Swift)

1. **State machine** (`domain/state_machine.py`, `StateMachine.swift`): `IDLE → DRIVING → PARKING_CANDIDATE → PARKED → WALKING_AWAY → RETURNING → VEHICLE_RETRIEVED`, plus `UNKNOWN` when sensing is denied. Debounced on sustained runs of ≥medium-confidence activity; low-confidence samples never start or break a run.
   - Traffic lights: stops ≤ 45 s never open a candidate.
   - Refuel / drop-off: driving resumes within 10 min and 150 m → session cancelled as temporary stop.
   - Passenger / taxi: a trip starting > 300 m from your active parked car gets −0.35; it cannot displace the car's session (stored as `low_confidence`).
   - Bus-like trips (≥1.5 short stops/km over ≥2 km): −0.25. *Known limitation:* heavy traffic jams look similar.
   - GPS loss: last reliable fix + uncertainty growing at 3 m/s of elapsed time (capped 400 m), explained to the user.
   - Persistence: the whole machine is JSON-serialisable; restart resumes mid-trip (tested).
2. **Signage parser**: deterministic regexes over normalised OCR text; plate-shaped tokens rejected; Hebrew bidi-trailing minus handled; half-levels (`1.5-`) kept as labels without integer level.
3. **Fusion**: per-field support = source prior × confidence × recency; newest user value wins; close competitors → `conflicting`.
4. **Floor (experimental)**: relative altitude from a pre-entry reference to the stationary window before walking; calibrated garage profile → probability mass per level; otherwise displacement + level range only.
5. **Guidance**: Level A only with a *verified* graph and a known indoor position; B reverses a recorded PDR path with ±5 %-of-distance uncertainty; C shows floor/zone/spot/photo/landmarks and lists what is unavailable.

## Backend modules

`api/` (versioned routers, schemas, structured errors) · `core/` (settings, region profiles, logging with redaction) · `domain/` (state machine, models, geo) · `localization/` (parser, fusion, floor, navigation, view builder) · `providers/` · `repositories/` (ORM, DB) · `security/` (device auth, rate limit, idempotency) · `services/` (sessions, facilities, audit, evaluation, replay, synthetic, retention) · `telemetry/` (optional OpenTelemetry).

## Data model (ER summary)

`devices` 1—* `vehicles`, `parking_sessions` (owner-scoped) 1—* `location_observations`, `sensor_summaries`; `facility_providers` 1—* `parking_facilities` 1—* `parking_floors` 1—* `parking_zones` 1—* `parking_spots`; `parking_facilities` 1—* `indoor_map_versions`; plus `consent_records`, `audit_events`, `accuracy_evaluations`, `idempotency_keys`, optional `users`. Spatial: lat/lon B-tree indexes everywhere; PostGIS `geography(Point,4326)` generated column + GiST index via migration 0002 when enabled.

No raw sensor streams are stored server-side. Retention: `services/retention.py` (sessions 90 d unless active, observations 30 d, audit 365 d — configurable).
