"""Commercial provider interfaces — DISABLED until authorised.

No endpoints, payloads or auth schemes are invented here. Each adapter documents the
prerequisites (docs/PROVIDER_INTEGRATIONS.md) and raises ProviderNotAuthorized for every call.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.providers.base import (
    ParkingProvider,
    ProviderCapabilities,
    ProviderHealth,
    ProviderNotAuthorized,
)


class _DisabledCommercialProvider(ParkingProvider):
    enabled = False
    requirements: tuple[str, ...] = (
        "official API documentation from the vendor",
        "data-processing agreement with each facility operator",
        "credentials in the secrets manager",
        "vehicle-ownership verification flow (never plate-only lookup)",
        "contract tests against a vendor sandbox",
    )
    #: What the public material says the vendor's *system* can do (not what we can access).
    vendor_capabilities = ProviderCapabilities()

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(health=True)  # nothing usable until authorised

    def _deny(self) -> None:
        raise ProviderNotAuthorized(f"{self.provider_id} is disabled: missing " + "; ".join(self.requirements))

    def discover_facilities(self, lat, lon, radius_m):  # noqa: ANN001
        self._deny()

    def authorized_vehicle_lookup(self, facility_ref, vehicle_token, consent_id):  # noqa: ANN001
        self._deny()

    def health(self) -> ProviderHealth:
        return ProviderHealth(self.provider_id, "disabled", datetime.now(UTC), None, "not authorised")


class QuercusProvider(_DisabledCommercialProvider):
    provider_id = "quercus_birdwatch"
    display_name = "Quercus BirdWatch (via operator / AFCON)"
    vendor_capabilities = ProviderCapabilities(floors=True, zones=True, spots=True, occupancy=True,
                                               authorized_vehicle_lookup=True)


class ParkAssistProvider(_DisabledCommercialProvider):
    provider_id = "tkh_park_assist"
    display_name = "TKH Security Park Assist / Park Finder"
    vendor_capabilities = ProviderCapabilities(floors=True, zones=True, spots=True, occupancy=True,
                                               authorized_vehicle_lookup=True)


class ParkHelpProvider(_DisabledCommercialProvider):
    provider_id = "parkhelp"
    display_name = "ParkHelp ParkManager"
    vendor_capabilities = ProviderCapabilities(spots=True, occupancy=True)


class ParkappProvider(_DisabledCommercialProvider):
    provider_id = "parkapp"
    display_name = "Parkapp (unverified)"
    requirements = ("vendor identity and API existence could not be verified (docs/SOURCES.md)",
                    *_DisabledCommercialProvider.requirements)
