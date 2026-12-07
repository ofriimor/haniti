from __future__ import annotations

from functools import lru_cache

from app.core.config import Settings, get_settings
from app.providers.base import ParkingProvider
from app.providers.commercial import ParkappProvider, ParkAssistProvider, ParkHelpProvider, QuercusProvider
from app.providers.mock_lpr import MockLPRProvider
from app.providers.osm import OpenStreetMapProvider
from app.providers.tel_aviv import TelAvivOpenDataProvider


class ProviderRegistry:
    def __init__(self, providers: list[ParkingProvider]) -> None:
        self._p = {p.provider_id: p for p in providers}

    def all(self) -> list[ParkingProvider]:
        return list(self._p.values())

    def enabled(self) -> list[ParkingProvider]:
        return [p for p in self._p.values() if p.enabled]

    def get(self, pid: str) -> ParkingProvider | None:
        return self._p.get(pid)


def build_registry(s: Settings) -> ProviderRegistry:
    return ProviderRegistry([
        TelAvivOpenDataProvider(s.tel_aviv_base_url, s.provider_timeout_s, s.tel_aviv_cache_ttl_s),
        OpenStreetMapProvider(s.overpass_url, s.provider_timeout_s),
        MockLPRProvider(enabled=s.demo_mode),
        QuercusProvider(), ParkAssistProvider(), ParkHelpProvider(), ParkappProvider(),
    ])


@lru_cache
def get_registry() -> ProviderRegistry:
    return build_registry(get_settings())
