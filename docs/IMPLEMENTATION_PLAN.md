# Implementation Plan

Environment (inspected 2026-12-07): Linux x86_64, Python 3.13, Node 22, PostgreSQL 16 client/server binaries **without PostGIS**, Docker CLI **without daemon**, **no Swift/Xcode**, shell egress limited to package registries.

Consequences:
- Backend, engine, evaluation harness, admin dashboard: implemented **and executed** here.
- iOS: source written; **not compiled or run**. Outstanding macOS steps are listed in `docs/IOS_BUILD.md`.
- Docker Compose / PostGIS: written; **not run** here.
- Live provider calls: not possible from this shell; fixtures + a smoke script for networked machines.

| Phase | Scope | Status | Evidence |
|---|---|---|---|
| 0 Discovery | Research docs, platform verification, data-source verification, ADRs | Done | `docs/*RESEARCH*`, `COMPETITOR_MATRIX`, `ISRAEL_DATA_SOURCES`, `DECISIONS` |
| 1 Foundation | Monorepo, backend skeleton, DB + migrations, contracts, CI | Done | see PROGRESS.md |
| 2 Core experience | State machine, sessions API, local persistence (iOS), current-parking screen, manual fallback, offline | Done (iOS unverified) | tests |
| 3 Automation | Motion detection, App Intents, widget, notifications policy, battery instrumentation | Source done (iOS unverified); logic tested via replay | replay tests |
| 4 Intelligence | OCR parser, barometric estimator, evidence fusion, field confidence, facility matching | Done (Python tested; Swift unverified) | tests + shared vectors |
| 5 Data | Tel Aviv + OSM providers, disabled commercial adapters, mock LPR | Done (fixtures; live unverified) | provider tests |
| 6 Evaluation | Synthetic replay datasets, metrics with CIs, benchmark template, pilot workflow, admin dashboard | Done (synthetic only) | `datasets/`, `reports/` |
| 7 Hardening | Threat model, privacy design, failure handling, docs, release checklist | Done (docs); security tests in suite | `docs/THREAT_MODEL.md` |

Next real-world steps (require hardware/people): see `docs/KNOWN_LIMITATIONS.md` and `docs/EVALUATION_PLAN.md`.
