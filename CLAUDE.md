# CLAUDE.md — working agreements for this repo

## Non-negotiables (from the product spec)
- Never fabricate an exact location. Unknown values stay `null`. Spot numbers only from OCR, the user, or an authorised provider (ADR D-007).
- Uncalibrated barometer output is never a floor label (D-006). No indoor route without a *verified* map.
- Never add an endpoint that resolves a licence plate to a location. Never log coordinates, plates or tokens.
- Synthetic / mock data is always labelled (`is_synthetic`, `[SYNTHETIC]`, report banners) and never reported as real-world accuracy.
- Commercial adapters stay disabled until documentation + contract + credentials exist. Do not invent vendor endpoints.

## Two implementations of the engine
Python (`backend/app/domain`, `backend/app/localization`) is the reference; Swift (`apps/ios/ParkTraceCore`) runs on device.
When you change rules: update both, then `python scripts/build_contract_vectors.py` and keep `packages/contracts/test_vectors/*` green in **both** `pytest` and `swift test`.

## Commands
- Backend: `cd backend && pytest -q && ruff check app tests`
- Migrations: `alembic upgrade head` (PostGIS only when `PARKTRACE_ENABLE_POSTGIS=true` on PostgreSQL)
- Evaluation: `python scripts/generate_synthetic.py && python scripts/run_evaluation.py`
- Admin: `cd apps/admin && npm run typecheck && npm run build`
- iOS: `cd apps/ios/ParkTraceCore && swift test`; `cd apps/ios && xcodegen generate`

## Conventions
Hebrew-first copy (he.lproj is primary; keep en.lproj keys identical). Region-specific rules go in `RegionProfile`, not the engine. Record decisions in `docs/DECISIONS.md` and progress in `docs/PROGRESS.md`.
