# API (v1)

Full machine-readable spec: `packages/schemas/openapi.json` (generated from the running app; also served at `/docs` and `/openapi.json`).

Auth: `Authorization: Bearer <device token>` from `POST /v1/devices`. Admin routes use a separate admin token (SHA-256 configured server-side). Errors: `{"error": {"code", "message", "details"}}`. Validation errors never echo submitted values.

| Method | Path | Purpose | Notes |
|---|---|---|---|
| GET | `/v1/health`, `/v1/health/ready` | Liveness / readiness (DB ping) | No auth, not rate-limited |
| POST | `/v1/devices` | Anonymous device registration | Token shown once; server stores SHA-256 |
| GET | `/v1/providers` | Capability discovery | Disabled adapters list `missing_requirements` |
| GET | `/v1/providers/health` | Provider health | Never raises |
| GET | `/v1/facilities?lat&lon&radius_m&page&page_size` | Facility discovery (Israel bbox enforced) | Paginated; `degraded_providers` reported; attribution included |
| GET | `/v1/facilities/{id}` | Facility metadata | |
| GET | `/v1/facilities/{id}/indoor-map` | Verified indoor map | 404 `no_verified_map` + fallback hint |
| POST | `/v1/navigation/route` | A* on a verified map | Refuses vehicle lanes / restricted / unverified |
| POST | `/v1/ocr/parse` | Parse OCR *text* | Images are never accepted |
| POST | `/v1/sessions` | Sync upsert (client UUID) | `Idempotency-Key`; `client_version` stale → 409 |
| GET | `/v1/sessions` | History (paginated) | Owner-scoped |
| GET | `/v1/sessions/current` | Parking location retrieval | Full field-level view |
| GET | `/v1/sessions/{id}?compact=true` | Spec data-contract shape | |
| POST | `/v1/sessions/{id}/observations` | Add evidence | Spot only from ocr/user/provider_lpr/manual_save |
| POST | `/v1/sessions/{id}/corrections` | User corrections / not parked / confirm / retrieved | |
| DELETE | `/v1/sessions/{id}` | Delete one session | |
| POST/GET/DELETE | `/v1/vehicles…` | Optional vehicles | Plate never stored in plaintext; no plate API |
| POST | `/v1/vehicles/{id}/provider-lookup` | Authorised operator lookup | Requires own vehicle + consent + operator token |
| POST/GET | `/v1/consents` | Consent records | Purposes: sync, analytics, ground_truth, provider_lookup:<id> |
| DELETE | `/v1/account` | Delete all server data, revoke token | |
| POST/GET | `/v1/admin/evaluation/runs…` | Evaluation metrics | `data_kind` ∈ synthetic/laboratory/real_world |
| GET | `/v1/admin/providers/health`, `/v1/admin/sessions/aggregate` | Ops | Aggregates; buckets < 5 suppressed |

Cross-user access returns the same 404 as a missing object (no existence oracle).
