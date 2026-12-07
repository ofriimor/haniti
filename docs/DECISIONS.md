# Architecture Decision Records

Format: ID · decision · why · reversibility.

**D-001 Modular monolith (FastAPI) + local-first iOS.** The phone is the source of truth for a user's parking session; the backend is optional (facility data, opt-in sync, evaluation). Why: offline-first + privacy + "no account for local features". Reversible.

**D-002 Deterministic engine, no LLM.** State machine + weighted evidence fusion + deterministic OCR parsing. Why: spec §9; auditability. Reversible only by policy change.

**D-003 Dual implementation of core logic (Python reference + Swift on device), shared test vectors.** Python reference runs the replay/evaluation harness and server-side validation; Swift runs on device. `packages/contracts/test_vectors/*.json` are consumed by both test suites so they cannot silently drift. Why: evaluation must run on Linux CI; device must work offline. Cost: two implementations to maintain.

**D-004 Minimum iOS 17.0.** Needed for `CLLocationUpdate.liveUpdates`, `CLMonitor`, `CLBackgroundActivitySession`, SwiftData, interactive widgets [A9–A12]. Reversible (raising is easy, lowering costly).

**D-005 Zero-touch strategy = CarPlay Shortcut automation + motion heuristics, never claimed Bluetooth detection.** Third-party apps cannot observe car Bluetooth/CarPlay disconnect; Shortcuts can run CarPlay automations without asking [A3]. The app ships `SaveParkingIntent`; onboarding offers a one-time guided Shortcut setup. Motion-based detection (CMMotionActivity history: automotive → walking, + stationary GPS) is the fallback and is labeled "auto-detected (estimated)".

**D-006 Floor = OCR > user > authorized provider > barometer.** Barometer gives relative displacement; it becomes a floor label only with a calibrated garage profile (floor heights + entry level). Without a profile the UI says "≈ 2 levels below entrance (estimate)" — never "‎-2". Spec §11, R6, R8.

**D-007 Spot is never inferred.** Spot only from OCR, user, or authorized LPR. VeTrack's best map-based result is 2–4 spaces at P80 (R2), so inertial spot inference is excluded.

**D-008 Heuristic confidence scores are labeled heuristic.** `confidence_kind: "heuristic"` until calibrated against pilot ground truth (spec §9). The evaluation harness includes a reliability-diagram/ECE computation for when real data exists.

**D-009 Storage.** iOS: SwiftData (local). Backend: PostgreSQL + PostGIS in Docker; SQLite for unit tests. Spatial column added only on PostgreSQL via Alembic when `HANITI_ENABLE_POSTGIS=true`. Why: workspace has no PostGIS; keeps tests hermetic. PostGIS path is unverified in this environment.

**D-010 Auth = anonymous device credentials.** `POST /v1/devices` returns a random 256-bit token; server stores only SHA-256. No email/password in MVP (no account recovery problem). Accounts are a P1 decision.

**D-011 No plate-based lookup endpoint.** Vehicle lookup requires authenticated owner + consent record + provider-issued vehicle token. Spec §18.

**D-012 Coordinates never logged.** A logging filter redacts lat/lon-like keys and coordinate pairs; tests assert it.

**D-013 Admin dashboard reads aggregates only.** Evaluation metrics and provider health; no per-user location views. Spec §14.

**D-014 Tel Aviv GIS queried with `outSR=4326`.** Avoids shipping an ITM (EPSG:2039) transform; layers natively use 2039 (D4).

**D-015 Hebrew-first i18n via platform catalogs, geography via `RegionProfile`.** Israel-specific facts (plate formats, floor conventions, timezone, providers) live in `RegionProfile("IL")`, not the localization engine (spec §3).

**D-016 Product renamed ParkTrace → חניתי (Haniti)** (2026-12-07). Hebrew display name "חניתי", Latin "Haniti"; tagline "איפה חניתי? כאן." Identifiers renamed (bundle id prefix `com.haniti`, App Group `group.com.haniti.shared`, URL scheme `haniti://`, env prefix `HANITI_`, Swift package `HanitiCore`). A web search found no app with this name; App Store, trademark and domain availability still to be confirmed before launch.

**D-017 Mobile web app (PWA) ships first** (2026-12-07). Until the iOS app can be built on a Mac, `haniti.vercel.app` serves a working Hebrew PWA: one-tap GPS save, on-device sign OCR (Tesseract.js, heb+eng, self-hosted, sparse-text mode), editable floor/zone/spot with status chips, return guidance (distance, compass, map, Waze/Google/Apple Maps walking links), history, IndexedDB storage, offline service worker. No automatic detection and no barometer on the web (browser limits). The internal evaluation dashboard moved to `/admin` (Basic auth when `DASHBOARD_USER`/`DASHBOARD_PASSWORD` are set). The signage parser now has a third implementation (TypeScript) pinned by the same shared vectors (`npm run test:parser`).

**D-018 "Smarter" web app** (2026-12-07). (1) Zero-touch on the web via a user-created Shortcuts automation that opens `/?save=1` on CarPlay/Bluetooth disconnect; the app saves on open. (2) Opt-in smart sign reading: `/api/read-sign` sends the photo to a vision model that only TRANSCRIBES sign text; the deterministic parser decides floor/zone/spot (spec §9). Off by default, needs `ANTHROPIC_API_KEY`; falls back to on-device OCR. (3) Place awareness: `/api/place` (POST, coordinates in body, not stored) returns the nearest named parking facility (OSM/Overpass) and address (Nominatim). (4) Garage memory: when saving within 80 m of a previous session, offer one-tap reuse of its floor/zone (user-confirmed → verified). (5) Context-aware home: distance banner when away, "found it?" when near (only if location permission is already granted; never prompts). (6) Live sign scan: camera frames are read continuously until a floor (or zone + spot) is found, then captured automatically.
