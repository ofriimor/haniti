"""Environment-based configuration. All secrets come from the environment / secrets manager."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PARKTRACE_", env_file=".env", extra="ignore")

    env: str = "development"
    database_url: str = "sqlite:///./parktrace.db"
    enable_postgis: bool = False

    # Demo mode enables clearly-labelled synthetic providers. Never on in production.
    demo_mode: bool = False

    region: str = "IL"

    # Rate limiting (token bucket per credential / IP)
    rate_limit_per_minute: int = 120
    rate_limit_burst: int = 40

    # Retention
    session_retention_days: int = 90
    observation_retention_days: int = 30
    audit_retention_days: int = 365

    # Providers
    tel_aviv_base_url: str = "https://gisn.tel-aviv.gov.il/ArcGIS/rest/services/IView2/MapServer"
    tel_aviv_cache_ttl_s: int = 300
    overpass_url: str = "https://overpass-api.de/api/interpreter"
    provider_timeout_s: float = 8.0

    # Commercial provider credentials (adapters stay disabled unless ALL required values exist
    # AND the provider is explicitly enabled after contract review).
    quercus_enabled: bool = False
    parkassist_enabled: bool = False
    parkhelp_enabled: bool = False
    parkapp_enabled: bool = False

    admin_api_token_sha256: str | None = Field(default=None, description="SHA-256 of the admin bearer token")

    otel_enabled: bool = False
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
