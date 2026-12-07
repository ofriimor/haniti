"""State machine tests on SYNTHETIC traces (logic coverage, not accuracy evidence)."""

from __future__ import annotations

import json

from app.domain.models import SessionState
from app.domain.state_machine import (
    LocationEvent,
    ManualSaveEvent,
    MotionEvent,
    NavigationStartedEvent,
    ParkingStateMachine,
    PermissionEvent,
    ShortcutEvent,
    UserCorrectionEvent,
)
from app.services import synthetic
from app.services.replay import _event
from tests.conftest import REPO

LAT, LON = 32.0720, 34.7930


def drive(m: ParkingStateMachine, t0: float, secs: float, lat: float = LAT, lon: float = LON, step: float = 1e-4):
    t = t0
    while t < t0 + secs:
        m.handle(MotionEvent(t, "automotive", "high"))
        m.handle(LocationEvent(t, lat, lon, 8, 11.0))
        lat += step
        t += 5
    return t, lat, lon


def stop_and_walk(m: ParkingStateMachine, t: float, lat: float, lon: float, stop_s: float = 20, walk_s: float = 90):
    for i in range(0, int(stop_s), 5):
        m.handle(MotionEvent(t + i, "stationary", "high"))
        m.handle(LocationEvent(t + i, lat, lon, 6, 0.0))
    t += stop_s
    for i in range(0, int(walk_s), 5):
        m.handle(MotionEvent(t + i, "walking", "high"))
        m.handle(LocationEvent(t + i, lat + (i + 5) * 1.2e-5, lon, 8, 1.3))
    return t + walk_s


def run(sc):
    m = ParkingStateMachine()
    for e in sc["events"]:
        m.handle(_event(e))
    return m


def test_drive_park_walk_commits_session_at_stop_location():
    m = ParkingStateMachine()
    t, lat, lon = drive(m, 0, 600)
    stop_and_walk(m, t, lat, lon)
    s = m.current_session
    assert s is not None and s.trigger == "motion" and s.status == "active"
    assert abs(s.lat - lat) < 1e-4 and s.location_source == "gps"
    assert m.state in (SessionState.PARKED, SessionState.WALKING_AWAY)
    assert 0 < s.probability < 1


def test_traffic_light_stop_does_not_create_candidate():
    m = ParkingStateMachine()
    t, lat, lon = drive(m, 0, 300)
    for i in range(0, 35, 5):
        m.handle(MotionEvent(t + i, "stationary", "high"))
    drive(m, t + 35, 120, lat, lon)
    assert m.sessions == []
    assert SessionState.PARKING_CANDIDATE not in [tr.to_state for tr in m.transitions]


def test_refuel_temporary_stop_is_cancelled():
    m = run(synthetic.refuel(5))
    statuses = [s.status for s in m.sessions]
    assert statuses.count("cancelled") == 1
    assert m.current_session is not None and m.current_session.status == "active"


def test_passenger_trip_never_replaces_own_parked_car():
    sc = synthetic.passenger_after_parking(5)
    m = run(sc)
    first = sc["ground_truth"]["parking_events"][0]
    assert abs(m.current_session.parked_t - first["t"]) < 120
    assert any(s.status == "low_confidence" for s in m.sessions)


def test_shortcut_carplay_commits_without_motion_permission():
    m = run(synthetic.shortcut_carplay(5))
    s = m.current_session
    assert s.trigger == "shortcut:carplay_disconnect" and s.probability >= 0.9


def test_manual_save_is_user_confirmed_and_beats_weak_candidate():
    m = ParkingStateMachine()
    m.handle(ManualSaveEvent(10, LAT, LON, 10))
    manual = m.current_session
    assert manual.user_confirmed and manual.probability == 1.0
    m.handle(PermissionEvent(11, location=True, motion=True))
    t, lat, lon = drive(m, 4000, 200, LAT + 0.05, LON)  # starts far away => passenger-like
    stop_and_walk(m, t, lat, lon)
    assert m.current_session.id == manual.id


def test_gps_loss_uses_last_reliable_fix_with_growing_uncertainty():
    m = ParkingStateMachine()
    t, lat, lon = drive(m, 0, 400)
    for i in range(0, 120, 5):  # in garage: motion only, no GPS
        m.handle(MotionEvent(t + i, "automotive", "high"))
    t += 120
    for i in range(0, 20, 5):
        m.handle(MotionEvent(t + i, "stationary", "high"))
    for i in range(0, 60, 5):
        m.handle(MotionEvent(t + 20 + i, "walking", "high"))
    s = m.current_session
    assert s.gps_lost_before_stop and s.location_source == "gps_last_reliable"
    assert s.h_acc > 300  # 8 m + 120 s * 3 m/s, capped at 400
    assert any("GPS lost" in r for r in s.reasons)


def test_persistence_roundtrip_mid_trip_gives_identical_outcome():
    sc = synthetic.open_air(9)
    ref = run(sc)
    half = len(sc["events"]) // 2
    m = ParkingStateMachine()
    for e in sc["events"][:half]:
        m.handle(_event(e))
    restored = ParkingStateMachine.from_dict(json.loads(json.dumps(m.to_dict())))  # app killed + relaunched
    for e in sc["events"][half:]:
        restored.handle(_event(e))
    assert restored.state == ref.state
    assert [(s.parked_t, s.status) for s in restored.sessions] == [(s.parked_t, s.status) for s in ref.sessions]


def test_permissions_denied_goes_unknown_and_recovers():
    m = ParkingStateMachine()
    m.handle(ManualSaveEvent(1, LAT, LON, 5))
    m.handle(PermissionEvent(2, location=False, motion=False))
    assert m.state == SessionState.UNKNOWN
    m.handle(PermissionEvent(3, location=True, motion=True))
    assert m.state == SessionState.PARKED


def test_out_of_order_events_are_dropped():
    m = ParkingStateMachine()
    m.handle(MotionEvent(100, "automotive", "high"))
    assert m.handle(MotionEvent(50, "walking", "high")) == []
    assert m.dropped_events == 1


def test_low_confidence_motion_never_starts_a_run():
    m = ParkingStateMachine()
    for t in range(0, 400, 5):
        m.handle(MotionEvent(t, "automotive", "low"))
    assert m.state == SessionState.IDLE


def test_user_not_parked_restores_previous_session():
    m = ParkingStateMachine()
    m.handle(ManualSaveEvent(1, LAT, LON, 5))
    first = m.current_session
    m.handle(ShortcutEvent(5000, "carplay_disconnect"))
    second = m.current_session
    assert second.id != first.id
    m.handle(UserCorrectionEvent(5001, second.id, "not_parked"))
    assert m.current_session.id == first.id


def test_return_then_drive_marks_retrieved_and_next_park_replaces():
    m = run(synthetic.consecutive(3))
    statuses = [s.status for s in m.sessions]
    assert statuses == ["retrieved", "active"]
    assert SessionState.VEHICLE_RETRIEVED in [tr.to_state for tr in m.transitions]


def test_navigation_started_enters_returning():
    m = ParkingStateMachine()
    m.handle(ManualSaveEvent(1, LAT, LON, 5))
    m.handle(NavigationStartedEvent(10))
    assert m.state == SessionState.RETURNING


def test_shared_state_machine_vectors():
    """Same vectors run in Swift (ParkTraceCoreTests) — keeps both implementations in step."""
    vectors = json.loads((REPO / "packages/contracts/test_vectors/state_machine_cases.json").read_text())
    for case in vectors["cases"]:
        m = ParkingStateMachine()
        for e in case["events"]:
            m.handle(_event(e))
        exp = case["expect"]
        assert m.state.value == exp["final_state"], case["id"]
        assert [s.status for s in m.sessions] == exp["session_statuses"], case["id"]
