from __future__ import annotations

import pytest

from app.providers.base import ProviderNotAuthorized
from app.providers.commercial import ParkappProvider, ParkAssistProvider, ParkHelpProvider, QuercusProvider
from app.providers.mock_lpr import MockLPRProvider
from app.providers.osm import OpenStreetMapProvider, build_query
from app.providers.tel_aviv import TelAvivOpenDataProvider, normalise_status
from tests.conftest import fixture_transport


def test_tel_aviv_paginates_requests_wgs84_and_drops_bad_rows():
    seen = []
    base = fixture_transport()

    import httpx

    def spy(req):
        seen.append(dict(req.url.params))
        return base.handle_request(req)

    p = TelAvivOpenDataProvider("https://gis.test/MapServer", transport=httpx.MockTransport(spy))
    recs = p.discover_facilities(32.0900, 34.7801, 500)
    assert all(q["outSR"] == "4326" for q in seen)
    assert any(q.get("resultOffset") not in (None, "0") for q in seen)  # followed exceededTransferLimit
    refs = {r.external_ref for r in recs}
    assert {"970:11", "970:13", "556:7", "555:9"} <= refs
    assert "970:14" not in refs  # null lat/lon + ITM geometry => dropped, never guessed
    a = next(r for r in recs if r.external_ref == "970:11")
    assert a.capacity is None  # 0 in source means "not provided"
    assert a.occupancy_status == "free" and a.provenance.attribution.startswith("מקור")
    assert next(r for r in recs if r.external_ref == "555:9").floors_hint == [-2]


def test_status_normalisation():
    assert normalise_status("פנוי") == "free"
    assert normalise_status("מעט מקומות") == "few"
    assert normalise_status("מלא") == "full"
    assert normalise_status("סגור") == "closed"
    assert normalise_status("אין מידע") == "unknown"
    assert normalise_status(None) == "unknown"


def test_tel_aviv_occupancy_only_for_layer_970():
    p = TelAvivOpenDataProvider("https://gis.test/MapServer", transport=fixture_transport())
    assert p.occupancy("556:7") is None
    assert p.occupancy("970:12").occupancy_status == "full"
    assert p.capabilities().authorized_vehicle_lookup is False


def test_osm_parses_levels_and_attribution():
    p = OpenStreetMapProvider("https://overpass.test/api/interpreter", transport=fixture_transport())
    recs = p.discover_facilities(32.0745, 34.7920, 500)
    mall = recs[0]
    assert mall.name == "חניון קניון בדיקה" and mall.kind == "underground" and mall.floors_hint == [-1, -2, -3]
    assert mall.provenance.attribution == "© OpenStreetMap contributors"
    assert recs[1].floors_hint == []  # non-numeric levels tag tolerated
    assert 'parking"~"underground|multi-storey' in build_query(1, 2, 300)


def test_health_never_raises():
    import httpx

    def boom(req):
        raise httpx.ConnectError("down")

    h = TelAvivOpenDataProvider("https://x", transport=httpx.MockTransport(boom)).health()
    assert h.status == "down"


@pytest.mark.parametrize("cls", [QuercusProvider, ParkAssistProvider, ParkHelpProvider, ParkappProvider])
def test_commercial_adapters_are_disabled(cls):
    p = cls()
    assert p.enabled is False and p.health().status == "disabled"
    assert p.capabilities().authorized_vehicle_lookup is False
    with pytest.raises(ProviderNotAuthorized):
        p.authorized_vehicle_lookup("x", "token", "consent")


def test_mock_lpr_requires_token_and_consent_and_is_labelled():
    p = MockLPRProvider(enabled=True)
    assert p.authorized_vehicle_lookup("mock:garage-1", "", "c") is None
    assert p.authorized_vehicle_lookup("mock:garage-1", "tok-123456", "") is None
    r = p.authorized_vehicle_lookup("mock:garage-1", "tok-123456", "c1")
    assert r.provenance.is_synthetic and r.spot.startswith(r.zone)
    assert p.discover_facilities(0, 0, 1)[0].name.startswith("[SYNTHETIC]")
    assert MockLPRProvider(enabled=False).discover_facilities(0, 0, 1) == []
