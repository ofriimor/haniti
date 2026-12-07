from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("PARKTRACE_DATABASE_URL", "sqlite:///:memory:")
REPO = ROOT.parent
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture()
def app_client(tmp_path, monkeypatch):
    """Fresh app + SQLite DB per test (schema via ORM metadata; migrations tested separately)."""
    import hashlib

    from fastapi.testclient import TestClient

    from app.core import config
    from app.providers import registry as reg

    monkeypatch.setenv("PARKTRACE_DATABASE_URL", f"sqlite:///{tmp_path}/t.db")
    monkeypatch.setenv("PARKTRACE_ADMIN_API_TOKEN_SHA256", hashlib.sha256(b"admin-secret").hexdigest())
    monkeypatch.setenv("PARKTRACE_DEMO_MODE", "true")
    monkeypatch.setenv("PARKTRACE_RATE_LIMIT_PER_MINUTE", "6000")
    monkeypatch.setenv("PARKTRACE_RATE_LIMIT_BURST", "1000")
    config.get_settings.cache_clear()
    reg.get_registry.cache_clear()

    from app.main import create_app
    from app.repositories.db import get_engine
    from app.repositories.orm import Base

    app = create_app()
    Base.metadata.create_all(get_engine())
    # Offline tests: replace network providers with fixture-backed instances.
    app.dependency_overrides[reg.get_registry] = lambda: fixture_registry()
    with TestClient(app) as c:
        yield c
    config.get_settings.cache_clear()
    reg.get_registry.cache_clear()


def fixture_transport():
    import json

    import httpx

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if "overpass" in str(request.url) or path.endswith("/interpreter"):
            return httpx.Response(200, json=json.loads((FIXTURES / "overpass.json").read_text()))
        if path.endswith("/970/query"):
            page = 2 if request.url.params.get("resultOffset") not in (None, "0") else 1
            return httpx.Response(200, json=json.loads((FIXTURES / f"tel_aviv_970_page{page}.json").read_text()))
        if path.endswith("/556/query"):
            return httpx.Response(200, json=json.loads((FIXTURES / "tel_aviv_556.json").read_text()))
        if path.endswith("/555/query"):
            return httpx.Response(200, json=json.loads((FIXTURES / "tel_aviv_555.json").read_text()))
        if path.endswith("/970"):
            return httpx.Response(200, json={"fields": []})
        return httpx.Response(404)

    return httpx.MockTransport(handler)


def fixture_registry():
    from app.providers.commercial import (
        ParkappProvider,
        ParkAssistProvider,
        ParkHelpProvider,
        QuercusProvider,
    )
    from app.providers.mock_lpr import MockLPRProvider
    from app.providers.osm import OpenStreetMapProvider
    from app.providers.registry import ProviderRegistry
    from app.providers.tel_aviv import TelAvivOpenDataProvider

    t = fixture_transport()
    return ProviderRegistry([
        TelAvivOpenDataProvider("https://gis.test/MapServer", transport=t),
        OpenStreetMapProvider("https://overpass.test/api/interpreter", transport=t),
        MockLPRProvider(enabled=True), QuercusProvider(), ParkAssistProvider(), ParkHelpProvider(), ParkappProvider(),
    ])


@pytest.fixture()
def device(app_client):
    r = app_client.post("/v1/devices", json={"platform": "ios"})
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture()
def other_device(app_client):
    r = app_client.post("/v1/devices", json={"platform": "ios"})
    return {"Authorization": f"Bearer {r.json()['token']}"}
