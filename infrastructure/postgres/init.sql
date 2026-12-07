-- Runs once on first container start. Spatial columns/indexes are created by Alembic migration 0002.
CREATE EXTENSION IF NOT EXISTS postgis;
-- Least privilege: the application role cannot create extensions or roles.
ALTER DATABASE parktrace SET timezone TO 'UTC';
