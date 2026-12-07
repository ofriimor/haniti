#!/bin/sh
# Encrypted-at-rest storage of backups is the hosting platform's job (volume/bucket encryption).
# Backups contain location data (Data of Special Sensitivity under PPL Amendment 13): restrict access.
set -eu
export PGPASSWORD="$(cat "$PGPASSWORD_FILE")"
ts=$(date -u +%Y%m%dT%H%M%SZ)
pg_dump --format=custom --no-owner --file="/backups/haniti_${ts}.dump"
find /backups -name 'haniti_*.dump' -mtime +"${BACKUP_RETENTION_DAYS:-14}" -delete
echo "backup ok: haniti_${ts}.dump"
