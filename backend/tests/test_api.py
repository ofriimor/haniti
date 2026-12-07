"""API, authorization, privacy and security tests."""

from __future__ import annotations

import logging
import uuid

SID = lambda: str(uuid.uuid4())  # noqa: E731


def session_body(sid=None, **kw):
    b = {"id": sid or SID(), "trigger": "motion", "parked_at": "2026-12-07T10:00:00+02:00", "lat": 32.0900,
         "lon": 34.7801, "h_acc_m": 12, "location_source": "gps", "parking_probability": 0.7}
    b.update(kw)
    return b


def test_health_and_openapi(app_client):
    assert app_client.get("/v1/health").json() == {"status": "ok"}
    spec = app_client.get("/openapi.json").json()
    assert "/v1/sessions" in spec["paths"]


def test_no_endpoint_accepts_a_licence_plate(app_client):
    spec = app_client.get("/openapi.json").json()
    text = str(spec).lower()
    assert "plate" not in "".join(spec["paths"].keys())
    assert "license_plate" not in text and '"plate"' not in text


def test_auth_required(app_client):
    assert app_client.get("/v1/sessions").status_code == 401
    r = app_client.get("/v1/sessions", headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "unauthenticated"


def test_session_lifecycle_and_current_view(app_client, device):
    sid = SID()
    r = app_client.post("/v1/sessions", json=session_body(sid, observations=[
        {"field": "floor", "value": {"label": "-2", "level": -2}, "source": "ocr", "confidence": 0.9,
         "observed_at": "2026-12-07T10:01:00+02:00", "evidence_id": "p1"}]), headers=device)
    assert r.status_code == 201 and r.json()["created"]
    cur = app_client.get("/v1/sessions/current", headers=device).json()
    assert cur["parking_session_id"] == sid and cur["floor"]["value"]["label"] == "-2"
    assert cur["spot"]["value"] is None and cur["spot"]["verification_status"] == "unknown"
    compact = app_client.get(f"/v1/sessions/{sid}?compact=true", headers=device).json()
    assert compact["status"] == "parked" and compact["floor"]["source"] == "ocr"
    lst = app_client.get("/v1/sessions?page=1&page_size=1", headers=device).json()
    assert lst["total"] == 1 and len(lst["items"]) == 1


def test_cross_user_access_is_indistinguishable_from_missing(app_client, device, other_device):
    sid = SID()
    app_client.post("/v1/sessions", json=session_body(sid), headers=device)
    for method, path in [("get", f"/v1/sessions/{sid}"), ("delete", f"/v1/sessions/{sid}")]:
        r = getattr(app_client, method)(path, headers=other_device)
        assert r.status_code == 404
    r = app_client.post(f"/v1/sessions/{sid}/corrections", json={"action": "not_parked"}, headers=other_device)
    assert r.status_code == 404
    # overwriting someone else's session id is also refused
    r = app_client.post("/v1/sessions", json=session_body(sid, client_version=9), headers=other_device)
    assert r.status_code == 404
    assert app_client.get("/v1/sessions/current", headers=other_device).status_code == 404


def test_idempotency_replay_and_conflict(app_client, device):
    body = session_body()
    h = {**device, "Idempotency-Key": "k-1"}
    a = app_client.post("/v1/sessions", json=body, headers=h)
    b = app_client.post("/v1/sessions", json=body, headers=h)
    assert a.status_code == 201 and b.status_code == 201 and b.headers.get("Idempotent-Replay") == "true"
    c = app_client.post("/v1/sessions", json={**body, "lat": 32.1}, headers=h)
    assert c.status_code == 409 and c.json()["error"]["code"] == "idempotency_conflict"


def test_stale_version_rejected(app_client, device):
    sid = SID()
    app_client.post("/v1/sessions", json=session_body(sid, client_version=3), headers=device)
    r = app_client.post("/v1/sessions", json=session_body(sid, client_version=2), headers=device)
    assert r.status_code == 409 and r.json()["error"]["details"]["server_version"] == 3


def test_spot_only_from_allowed_sources(app_client, device):
    sid = SID()
    app_client.post("/v1/sessions", json=session_body(sid), headers=device)
    bad = [{"field": "spot", "value": "C1", "source": "pdr", "observed_at": "2026-12-07T10:00:00Z"}]
    r = app_client.post(f"/v1/sessions/{sid}/observations", json=bad, headers=device)
    assert r.status_code == 422 and r.json()["error"]["code"] == "spot_source_not_allowed"


def test_user_correction_flow(app_client, device):
    sid = SID()
    app_client.post("/v1/sessions", json=session_body(sid), headers=device)
    v = app_client.post(f"/v1/sessions/{sid}/corrections", json={"field": "spot", "value": "D44"}, headers=device).json()
    assert v["spot"]["value"] == "D44" and v["spot"]["verification_status"] == "verified"
    app_client.post(f"/v1/sessions/{sid}/corrections", json={"action": "not_parked"}, headers=device)
    assert app_client.get("/v1/sessions/current", headers=device).status_code == 404


def test_validation_errors_do_not_echo_coordinates(app_client, device):
    r = app_client.post("/v1/sessions", json=session_body(lat=123.456789), headers=device)
    assert r.status_code == 422 and "123.456789" not in r.text


def test_facility_discovery_with_attribution_and_pagination(app_client, device):
    r = app_client.get("/v1/facilities?lat=32.0900&lon=34.7801&radius_m=500&page_size=2", headers=device).json()
    assert r["total"] >= 4 and len(r["items"]) == 2
    assert r["items"][0]["distance_m"] <= r["items"][1]["distance_m"]
    tlv = [i for i in r["items"] if i["provider_id"] == "tel_aviv_open_data"]
    assert tlv and tlv[0]["attribution"]


def test_indoor_map_absent_gives_honest_fallback(app_client, device):
    r = app_client.get("/v1/facilities?lat=32.0900&lon=34.7801&radius_m=300", headers=device).json()
    fid = r["items"][0]["id"]
    m = app_client.get(f"/v1/facilities/{fid}/indoor-map", headers=device)
    assert m.status_code == 404 and m.json()["error"]["details"]["fallback"].startswith("landmark")
    route = app_client.post("/v1/navigation/route", json={"facility_id": fid, "from_node": "a", "to_node": "b"}, headers=device)
    assert route.status_code == 404


def test_providers_list_shows_disabled_commercial_requirements(app_client, device):
    ps = {p["id"]: p for p in app_client.get("/v1/providers", headers=device).json()}
    assert ps["quercus_birdwatch"]["enabled"] is False and ps["quercus_birdwatch"]["missing_requirements"]
    assert ps["mock_lpr"]["is_synthetic"] is True


def test_provider_lookup_requires_consent_and_owner(app_client, device, other_device):
    v = app_client.post("/v1/vehicles", json={"nickname": "רכב משפחתי"}, headers=device).json()
    body = {"provider_id": "mock_lpr", "facility_ref": "mock:garage-1", "vehicle_token": "operator-token-1"}
    r = app_client.post(f"/v1/vehicles/{v['id']}/provider-lookup", json=body, headers=device)
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_required"
    app_client.post("/v1/consents", json={"purpose": "provider_lookup:mock_lpr", "granted": True, "policy_version": "1"}, headers=device)
    r = app_client.post(f"/v1/vehicles/{v['id']}/provider-lookup", json=body, headers=device).json()
    assert r["found"] and r["is_synthetic"] is True
    assert app_client.post(f"/v1/vehicles/{v['id']}/provider-lookup", json=body, headers=other_device).status_code == 404
    q = app_client.post("/v1/consents", json={"purpose": "provider_lookup:quercus_birdwatch", "granted": True,
                                              "policy_version": "1"}, headers=device)
    assert q.status_code == 201
    r = app_client.post(f"/v1/vehicles/{v['id']}/provider-lookup",
                        json={**body, "provider_id": "quercus_birdwatch"}, headers=device)
    assert r.status_code == 409 and r.json()["error"]["code"] == "provider_unavailable"


def test_account_deletion_removes_data_and_revokes_token(app_client, device):
    app_client.post("/v1/sessions", json=session_body(), headers=device)
    app_client.post("/v1/vehicles", json={"nickname": "x"}, headers=device)
    assert app_client.delete("/v1/account", headers=device).status_code == 204
    assert app_client.get("/v1/sessions", headers=device).status_code == 401


def test_ocr_parse_endpoint_text_only(app_client, device):
    r = app_client.post("/v1/ocr/parse", json={"lines": [{"text": "קומה מינוס 2", "confidence": 0.9},
                                                       {"text": "12-345-67", "confidence": 0.9}]}, headers=device).json()
    assert r["floor"]["level"] == -2 and r["spot"] is None


def test_admin_requires_token_and_returns_aggregates_only(app_client, device):
    assert app_client.get("/v1/admin/evaluation/runs", headers=device).status_code == 403
    admin = {"Authorization": "Bearer admin-secret"}
    run = {"run_id": "r1", "data_kind": "synthetic", "metrics": [{"name": "recall", "numerator": 9, "denominator": 10, "value": 0.9}]}
    assert app_client.post("/v1/admin/evaluation/runs", json=run, headers=admin).status_code == 201
    assert app_client.get("/v1/admin/evaluation/runs/r1", headers=admin).json()["data_kind"] == "synthetic"
    agg = app_client.get("/v1/admin/sessions/aggregate", headers=admin).json()
    assert "lat" not in str(agg)
    bad = {**run, "data_kind": "real"}
    assert app_client.post("/v1/admin/evaluation/runs", json=bad, headers=admin).status_code == 422


def test_rate_limit_returns_429(monkeypatch):
    from app.security.rate_limit import TokenBucket

    b = TokenBucket(rate_per_minute=60, burst=2)
    assert b.allow("k", now=0)[0] and b.allow("k", now=0)[0]
    ok, retry = b.allow("k", now=0)
    assert not ok and retry > 0
    assert b.allow("k", now=1.5)[0]


def test_logs_redact_coordinates_and_plates(caplog):
    import io
    import json as _json

    from app.core.logging import RedactingJsonFormatter

    stream = io.StringIO()
    h = logging.StreamHandler(stream)
    h.setFormatter(RedactingJsonFormatter())
    log = logging.getLogger("t")
    log.addHandler(h)
    log.warning("user at 32.0853, 34.7818 plate 12-345-67", extra={"fields": {"lat": 32.08, "nested": {"lon": 34.7}}})
    out = _json.loads(stream.getvalue())
    assert "32.0853" not in stream.getvalue() and "12-345-67" not in stream.getvalue()
    assert out["fields"]["lat"] == "[REDACTED]" and out["fields"]["nested"]["lon"] == "[REDACTED]"


def test_access_log_has_route_template_not_query(app_client, device, caplog):
    import logging as _l

    caplog.set_level(_l.INFO, logger="parktrace.access")
    app_client.get("/v1/facilities?lat=32.0900&lon=34.7801&radius_m=300", headers=device)
    recs = [r for r in caplog.records if r.name == "parktrace.access"]
    assert recs and recs[-1].fields["route"] == "/v1/facilities"
    assert "32.09" not in str([r.__dict__ for r in recs])


def test_retention_purges_old_inactive_sessions_only(app_client, device):
    from datetime import UTC, datetime, timedelta

    from app.core.config import get_settings
    from app.repositories.db import get_db
    from app.repositories.orm import ParkingSession
    from app.services.retention import purge

    old_done, old_active = SID(), SID()
    app_client.post("/v1/sessions", json=session_body(old_done, parked_at="2025-01-01T10:00:00Z", status="retrieved"), headers=device)
    app_client.post("/v1/sessions", json=session_body(old_active, parked_at="2025-01-01T10:00:00Z"), headers=device)
    db = next(get_db())
    res = purge(db, get_settings(), now=datetime.now(UTC) + timedelta(days=1))
    assert res["sessions"] == 1
    assert db.get(ParkingSession, old_done) is None and db.get(ParkingSession, old_active) is not None
