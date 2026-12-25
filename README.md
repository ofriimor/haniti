# חניתי · Haniti — איפה חניתי? כאן.

*Formerly "ParkTrace".* Autonomous parking-location memory for Israel, Hebrew-first. It remembers where you left the car — including the underground floor, zone and spot when it can *observe* them — and is honest when it can't.

> **Status (2026-12-07):** backend, engine, providers, evaluation harness and admin dashboard are implemented and tested on Linux (98 tests). The **iOS app source is complete but has not been compiled** (no Xcode in the build environment) — see `docs/IOS_BUILD.md`. All accuracy numbers in this repo are from **synthetic** replays and are not evidence of real-world performance.

## Try it now
**https://haniti.vercel.app**: the mobile web app (Hebrew, add it to your home screen). Save parking in one tap, photograph the floor sign (read on the phone, never uploaded), get walked back to the car. The internal evaluation dashboard is at `/admin`.

<table>
<tr>
<td width="50%"><img src="docs/screens/save.png" alt="Haniti's first screen, with one button that saves the parking spot" width="100%" /></td>
<td width="50%"><img src="docs/screens/parked.png" alt="A saved spot: floor -2, zone C, number 147, and a button that leads back to the car" width="100%" /></td>
</tr>
<tr>
<td align="center">One tap when you leave the car</td>
<td align="center">Floor, zone and spot, and the way back (sample data)</td>
</tr>
</table>

## What it does
- **Zero-touch capture** via a CarPlay-disconnect Shortcut (`SaveParkingIntent`) or motion heuristics (drive → stop → walk), with one-tap manual save as fallback.
- **One photo of the sign → floor/zone/spot** via on-device OCR + a deterministic Hebrew/English signage parser that rejects licence plates.
- **Field-level honesty:** every field carries value, source, status (verified / observed / estimated / unknown) and conflict flag. Unknown stays null. Spot numbers are never inferred.
- **Experimental barometric floor** estimate — shown as a range unless the garage's floor heights are calibrated.
- **Return guidance:** outdoor walking directions; indoors, landmarks only — no invented indoor maps.
- **Local-first privacy:** no account, photos never uploaded, server sync opt-in, coordinates never logged.

## Repo map
```
apps/ios/            SwiftUI app, widget, App Intents, HanitiCore (pure-Swift engine + tests)   [unverified build]
apps/admin/          Next.js: consumer PWA at / + evaluation dashboard at /admin                  [deployed on Vercel]
backend/             FastAPI modular monolith: engine, providers, API, migrations, tests           [98 tests pass]
packages/contracts/  JSON schema + shared test vectors used by BOTH Python and Swift tests
packages/schemas/    Generated OpenAPI
datasets/            synthetic replay suite (+ format for real pilot traces)
reports/             generated evaluation reports (synthetic)
scripts/             generate_synthetic, run_evaluation, build_contract_vectors, smoke_tel_aviv, analyze_battery
docs/                research, ADRs, architecture, privacy, threat model, evaluation & business plans
```

## Quick start
```bash
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev,telemetry]"
pytest -q                                            # 98 tests
python ../scripts/run_evaluation.py                  # SYNTHETIC replay report → reports/
alembic upgrade head && uvicorn app.main:app --no-access-log
cd ../apps/admin && npm ci && npm run build && npm start   # http://localhost:3000
```
Docker Compose (PostGIS) and production notes: `docs/DEPLOYMENT.md`.

## Key docs
`docs/IMPLEMENTATION_PLAN.md` · `docs/PROGRESS.md` · `docs/DECISIONS.md` · `docs/ARCHITECTURE.md` · `docs/TECHNICAL_RESEARCH.md` · `docs/COMPETITOR_MATRIX.md` · `docs/ISRAEL_DATA_SOURCES.md` · `docs/PRIVACY.md` · `docs/THREAT_MODEL.md` · `docs/EVALUATION_PLAN.md` · `docs/KNOWN_LIMITATIONS.md`

## Data attribution
Tel Aviv-Yafo Municipality open GIS data (layers 970/556/555). © OpenStreetMap contributors (ODbL).
