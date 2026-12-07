# Progress Log (persistent)

Environment: Linux workspace, 2026-12-07. Python 3.13, Node 22, PostgreSQL 16 (no PostGIS), no Docker daemon, no Swift/Xcode, shell egress limited to package registries.

| Phase | Result | Evidence (actually executed) |
|---|---|---|
| 0 Discovery | ✅ | Web research with sources (`SOURCES.md`); Tel Aviv layers 970/556/555 schemas verified via fetch tool; ADRs D-001…D-015 |
| 1 Foundation | ✅ | Monorepo; Alembic `upgrade→downgrade→upgrade` passed on SQLite **and PostgreSQL 16**; OpenAPI exported (24 paths) |
| 2 Core experience | ✅ backend / ⚠️ iOS unverified | State machine + sessions API tested; iOS screens written, not compiled |
| 3 Automation | ⚠️ | Detection logic tested via replay; App Intents, widget, notifications, battery logger written, not compiled |
| 4 Intelligence | ✅ (Python) | OCR parser (20 shared vectors), fusion, barometric floor, engine view — tested |
| 5 Data | ✅ fixtures / ⚠️ live | Tel Aviv + OSM adapters tested on schema-faithful fixtures; commercial adapters disabled; mock LPR labelled |
| 6 Evaluation | ✅ synthetic only | 144 synthetic scenarios replayed; report generated; Next.js dashboard built and served against a live local API |
| 7 Hardening | ✅ docs + tests | Threat model, privacy design, retention, access-log redaction; 98 backend tests passing; ruff clean |

## Bugs found by the replay harness and fixed during the build
1. Refuel stops created false parking sessions → parked position now taken from the stationary window; drive-start position taken at the start of the automotive run.
2. Half-level signs (`קומה 1.5-`) parsed as floor "1" → decimal half-levels supported as labels.
3. "Bidi minus" over-matched `קומה 2 - חניה 147` as floor −2 → trailing minus must be adjacent.
4. Elevator vs ramp classification failed due to EMA lag → transition detector rewritten (median filter + direction runs).
5. Uvicorn access log would have written coordinates from query strings → replaced by route-template access log.

## Synthetic replay headline (NOT real-world evidence)
Detection precision 156/156, recall 156/156; 0/180 non-parking stops presented; floor end-to-end 48/72 (0.67), conditional 48/60 (0.80), unsupported floor claims 0/60, wrong-but-flagged 12/60 (all wrong-sign traps); current-session checks 24/24; detection-score ECE 0.29 (heuristic scores, uncalibrated).

## Outstanding (needs hardware, network, credentials or people)
iOS compile + device QA; Docker/PostGIS run; live Tel Aviv smoke test; pilot data collection; competitor benchmark; legal review; any commercial integration.
- 2026-12-07: Web app redesigned in Apple style with Assistant font; floor quick-pick chips (no photo).
- 2026-12-07: Brand: Ivory Buff / English Red / Black palette; Rubik + Orbitron (garage-sign style); new icons.
- 2026-12-07: Type: Telem-like pairing (Rubik 800 + Unbounded), icons regenerated.
- 2026-12-07: Final UI pass: Assistant, 4-colour palette (+Sage #A2B0AD), pin-yod logo, history removed, copy trimmed.
- 2026-12-07: Settings sheet fits iPhone Safari viewport (dvh, sticky header with 'סיום'), shorter copy, dev-only API notice hidden.
