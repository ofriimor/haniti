# Deployment

## Local (verified in the build workspace without Docker)
```bash
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev,telemetry]"
export PARKTRACE_DATABASE_URL=sqlite:///./dev.db PARKTRACE_DEMO_MODE=true
export PARKTRACE_ADMIN_API_TOKEN_SHA256=$(printf 'local-admin' | sha256sum | cut -d' ' -f1)
alembic upgrade head
uvicorn app.main:app --port 8000 --no-access-log
pytest -q
python ../scripts/generate_synthetic.py && python ../scripts/run_evaluation.py
cd ../apps/admin && npm ci && PARKTRACE_API_URL=http://127.0.0.1:8000 PARKTRACE_ADMIN_TOKEN=local-admin npm run build && npm start
```

## Docker Compose (written, not executed here)
```bash
cp .env.example .env                      # fill DB URL password + admin token/hash
mkdir -p infrastructure/secrets && printf '%s' "$DB_PASSWORD" > infrastructure/secrets/db_password.txt
docker compose up --build                 # db (PostGIS) → migrate → api → admin
docker compose --profile ops run --rm backup
```
Health: `GET /v1/health` (liveness), `GET /v1/health/ready` (DB). All ports bind to 127.0.0.1; put a TLS-terminating reverse proxy in front.

## Production checklist
- TLS everywhere (HSTS), secrets from a manager (not `.env`), `PARKTRACE_DEMO_MODE=false`.
- Single instance OK for pilot. For >1 instance: move rate-limit buckets and provider caches to a shared store.
- Encrypted volumes for DB and backups; restricted backup access; test restore monthly.
- Daily `python -m app.services.retention`.
- `PARKTRACE_OTEL_ENABLED=true` with an exporter that receives route templates only.
- Run `scripts/smoke_tel_aviv.py` in a scheduled job and alert on schema drift.
- Region: confirm hosting location with counsel (PRIVACY.md ⚖️5).
