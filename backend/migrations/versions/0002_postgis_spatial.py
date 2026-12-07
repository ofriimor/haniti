"""PostGIS geography columns + GiST indexes (PostgreSQL only, opt-in).

Runs only when the dialect is PostgreSQL AND PARKTRACE_ENABLE_POSTGIS=true. On SQLite and on
PostgreSQL without PostGIS this is a no-op, so tests and plain-Postgres dev setups still work.
NOTE: not executed in the build workspace (no PostGIS there) — see docs/KNOWN_LIMITATIONS.md.

Revision ID: 0002
Revises: 0001
"""
from alembic import op

from app.core.config import get_settings

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _enabled() -> bool:
    return op.get_bind().dialect.name == "postgresql" and get_settings().enable_postgis


def upgrade() -> None:
    if not _enabled():
        return
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    for table in ("parking_facilities", "parking_sessions"):
        op.execute(
            f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS geog geography(Point, 4326) "
            f"GENERATED ALWAYS AS (CASE WHEN lat IS NULL OR lon IS NULL THEN NULL "
            f"ELSE ST_SetSRID(ST_MakePoint(lon, lat), 4326)::geography END) STORED"
        )
        op.execute(f"CREATE INDEX IF NOT EXISTS ix_{table}_geog ON {table} USING GIST (geog)")


def downgrade() -> None:
    if not _enabled():
        return
    for table in ("parking_facilities", "parking_sessions"):
        op.execute(f"DROP INDEX IF EXISTS ix_{table}_geog")
        op.execute(f"ALTER TABLE {table} DROP COLUMN IF EXISTS geog")
