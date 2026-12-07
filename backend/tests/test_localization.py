"""OCR parser, barometric floor, fusion, engine, navigation — deterministic SYNTHETIC inputs."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

from app.domain.models import EvidenceSource, SessionState, VerificationStatus
from app.localization.engine import build_view, observations_from_ocr, to_contract
from app.localization.floor import (
    AltitudeSample,
    GarageProfile,
    Level,
    calibrate_profile_from_confirmation,
    detect_transitions,
    estimate_vehicle_floor,
)
from app.localization.fusion import Observation, fuse_field
from app.localization.navigation import (
    Edge,
    IndoorGraph,
    Node,
    PdrStep,
    RouteError,
    a_star,
    choose_level,
    reverse_recorded_route,
    validate_graph,
)
from app.localization.ocr_parser import OcrLine, SignageParser
from tests.conftest import REPO

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
PARSER = SignageParser()


# ----------------------------------------------------------------------------- OCR
CASES = json.loads((REPO / "packages/contracts/test_vectors/ocr_cases.json").read_text())["cases"]


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_ocr_shared_vectors(case):
    r = PARSER.parse([OcrLine(**ln) for ln in case["lines"]])
    s = r.summary()
    exp = case["expect"]
    if "floor_label" in exp:
        assert (s["floor"] or {}).get("label") == exp["floor_label"]
    if "floor_level" in exp:
        assert (s["floor"] or {}).get("level") == exp["floor_level"]
    for k in ("zone", "spot", "colour"):
        if k in exp:
            assert s[k] == exp[k], k
    if "elevators_count" in exp:
        assert len(s["elevators"]) == exp["elevators_count"]
    if "rejected_reason" in exp:
        assert exp["rejected_reason"] in [x["reason"] for x in s["rejected"]]
    if "conflicts" in exp:
        assert s["conflicts"] == exp["conflicts"]


def test_plate_never_becomes_spot_even_with_high_confidence():
    r = PARSER.parse([OcrLine("קומה 2-", 0.9), OcrLine("7654321", 0.99)])
    assert r.best("spot") is None
    assert r.rejected[0]["reason"] == "licence_plate_format"


# ----------------------------------------------------------------------------- floor
def descent(depth: float, entry: float = 100.0, ramp_s: float = 60.0, noise=None):
    out = []
    for t in range(0, 400, 2):
        if t < entry:
            alt = 0.0
        elif t < entry + ramp_s:
            alt = depth * (t - entry) / ramp_s
        elif t < 220:
            alt = depth
        else:  # person walks up stairs after leaving the car — must be ignored
            alt = min(0.0, depth - (t - 220) * 0.3)
        out.append(AltitudeSample(t, alt + (noise[t % len(noise)] if noise else 0.0)))
    return out


PROFILE = GarageProfile("g1", "0", (Level("0", 0, 0.0), Level("-1", -1, -3.4), Level("-2", -2, -6.6), Level("-3", -3, -9.9)))


def test_floor_calibrated_profile_picks_level_and_ignores_walking_climb():
    est = estimate_vehicle_floor(descent(-6.6, noise=[0.2, -0.2, 0.1]), entry_t=100, stop_t=170, walk_start_t=200,
                                 profile=PROFILE)
    assert est.calibrated and est.level_label == "-2" and est.probability > 0.8


def test_floor_uncalibrated_reports_displacement_range_but_no_label():
    est = estimate_vehicle_floor(descent(-6.6), entry_t=100, stop_t=170, walk_start_t=200)
    assert est.level_label is None and not est.calibrated
    assert est.displacement_m < -5 and est.levels_range[0] <= -2 <= est.levels_range[1]


def test_floor_does_not_assume_three_metre_floors():
    tall = GarageProfile("g2", "0", (Level("0", 0, 0.0), Level("-1", -1, -4.5), Level("-2", -2, -9.0)))
    est = estimate_vehicle_floor(descent(-4.5), entry_t=100, stop_t=170, walk_start_t=200, profile=tall)
    assert est.level_label == "-1"


def test_split_level_profile():
    split = GarageProfile("s", "0", (Level("0", 0, 0.0), Level("-0.5", None, -1.6), Level("-1", -1, -3.2)))
    est = estimate_vehicle_floor(descent(-1.6), entry_t=100, stop_t=170, walk_start_t=200, profile=split)
    assert est.level_label == "-0.5" and est.level is None


def test_no_barometer_or_no_reference():
    assert not estimate_vehicle_floor(None, entry_t=0, stop_t=1, walk_start_t=2).available
    assert not estimate_vehicle_floor([AltitudeSample(500, 0)], entry_t=10, stop_t=20, walk_start_t=30).available


def test_drift_grows_uncertainty_with_time_in_garage():
    s = descent(-6.6)
    short = estimate_vehicle_floor(s, entry_t=100, stop_t=170, walk_start_t=200)
    long = estimate_vehicle_floor(s + [AltitudeSample(t, -6.6) for t in range(400, 3000, 10)],
                                  entry_t=100, stop_t=2900, walk_start_t=2950)
    assert long.sigma_m > short.sigma_m * 3


def test_transition_classification_elevator_vs_ramp():
    elev = [AltitudeSample(t, 0 if t < 10 else max(-9, -(t - 10) * 1.5)) for t in range(0, 40)]
    kinds = [tr.kind for tr in detect_transitions(elev)]
    assert "elevator" in kinds
    ramp = [AltitudeSample(t, 0 if t < 10 else max(-6, -(t - 10) * 0.2)) for t in range(0, 60)]
    kinds = [tr.kind for tr in detect_transitions(ramp, activity_at={0.0: "automotive"})]
    assert kinds and all(k == "vehicle_ramp" for k in kinds)


def test_garage_learning_from_confirmations():
    prof = calibrate_profile_from_confirmation("g", "0", [("-1", -1, -3.3), ("-1", -1, -3.5), ("-2", -2, -6.8)])
    lv = {x.label: x.height_m for x in prof.levels}
    assert lv["-1"] == pytest.approx(-3.4) and lv["0"] == 0.0


# ----------------------------------------------------------------------------- fusion / engine
def obs(field, value, src, conf=1.0, minutes=0, eid=None):
    return Observation(field, value, src, NOW - timedelta(minutes=minutes), conf, evidence_id=eid)


def test_unknown_stays_null():
    f = fuse_field("spot", [], NOW)
    assert f.value is None and f.verification_status == VerificationStatus.UNKNOWN


def test_user_correction_wins_and_keeps_alternative():
    f = fuse_field("floor", [obs("floor", {"label": "-2", "level": -2}, EvidenceSource.OCR, 0.95),
                             obs("floor", {"label": "-3", "level": -3}, EvidenceSource.USER)], NOW)
    assert f.value["label"] == "-3" and f.verification_status == VerificationStatus.VERIFIED
    assert f.alternatives[0].value["label"] == "-2"


def test_two_independent_photos_agreeing_are_verified():
    f = fuse_field("zone", [obs("zone", "C", EvidenceSource.OCR, 0.9, eid="p1"),
                            obs("zone", "C", EvidenceSource.OCR, 0.8, eid="p2")], NOW)
    assert f.verification_status == VerificationStatus.VERIFIED


def test_single_photo_is_observed_not_verified():
    f = fuse_field("zone", [obs("zone", "C", EvidenceSource.OCR, 0.9, eid="p1")], NOW)
    assert f.verification_status == VerificationStatus.OBSERVED and f.confidence_kind == "heuristic"


def test_conflict_is_flagged_and_downgraded():
    f = fuse_field("floor", [obs("floor", {"label": "-2", "level": -2}, EvidenceSource.OCR, 0.8),
                             obs("floor", {"label": "-3", "level": -3}, EvidenceSource.BAROMETER_CALIBRATED, 0.95)], NOW)
    assert f.conflicting and f.verification_status == VerificationStatus.ESTIMATED and f.alternatives


def test_provider_not_blindly_trusted_newer_user_value_wins():
    f = fuse_field("spot", [obs("spot", "B17", EvidenceSource.PROVIDER_LPR, 1.0),
                            obs("spot", "B71", EvidenceSource.USER, minutes=-1)], NOW)
    assert f.value == "B71"


def test_engine_never_infers_spot_from_non_direct_sources():
    view = build_view(session_id="s", state=SessionState.PARKED, parked_at=NOW, lat=32.07, lon=34.79, h_acc=10,
                      location_source="gps", observations=[obs("spot", "C124", EvidenceSource.PDR),
                                                           obs("spot", "C125", EvidenceSource.BAROMETER)])
    assert view.spot.value is None


def test_engine_uncalibrated_barometer_keeps_floor_null_with_explanation():
    est = estimate_vehicle_floor(descent(-6.6), entry_t=100, stop_t=170, walk_start_t=200)
    view = build_view(session_id="s", state=SessionState.PARKED, parked_at=NOW, lat=32.07, lon=34.79, h_acc=10,
                      location_source="gps", observations=[], floor_estimate=est)
    assert view.floor.value is None and view.floor.verification_status == VerificationStatus.ESTIMATED
    assert "not verified" in view.floor.explanation


def test_engine_ocr_end_to_end_contract_shape():
    parsed = PARSER.parse([OcrLine("קומה מינוס 3", 0.95), OcrLine("אזור C", 0.9)])
    view = build_view(session_id="abc", state=SessionState.PARKED, parked_at=NOW, lat=None, lon=None, h_acc=None,
                      location_source="none", observations=observations_from_ocr(parsed, NOW, "p1"), has_photo=True)
    c = to_contract(view)
    assert c["floor"]["value"] == {"label": "-3", "level": -3} and c["floor"]["source"] == "ocr"
    assert c["zone"]["verification_status"] == "observed"
    assert c["spot"] == {"value": None, "source": None, "verification_status": "unknown", "confidence": None,
                         "confidence_kind": "heuristic", "conflicting": False}
    assert c["navigation"] == {"outdoor_available": False, "indoor_available": False, "level": "C_landmarks"}
    assert view.location.value is None


def test_gps_lost_location_explains_entrance_caveat():
    view = build_view(session_id="s", state=SessionState.PARKED, parked_at=NOW, lat=32.07, lon=34.79, h_acc=300,
                      location_source="gps_last_reliable", observations=[])
    assert "entrance" in view.location.explanation and view.location.uncertainty["horizontal_m"] == 300


# ----------------------------------------------------------------------------- navigation
def graph(verified=True):
    n = {
        "car": Node("car", -2, 0, 0, "parking_space"), "c1": Node("c1", -2, 20, 0), "lane": Node("lane", -2, 10, 5),
        "stairs-2": Node("stairs-2", -2, 30, 0, "stairs"), "lift-2": Node("lift-2", -2, 25, 10, "elevator"),
        "stairs0": Node("stairs0", 0, 30, 0, "stairs"), "lift0": Node("lift0", 0, 25, 10, "elevator"),
        "exit": Node("exit", 0, 40, 0, "entrance"),
    }
    e = [Edge("exit", "stairs0", "corridor"), Edge("stairs0", "stairs-2", "stairs"), Edge("stairs-2", "c1", "corridor"),
         Edge("c1", "car", "corridor"), Edge("exit", "lift0", "corridor"), Edge("lift0", "lift-2", "elevator"),
         Edge("lift-2", "c1", "corridor"), Edge("exit", "lane", "vehicle_lane"), Edge("lane", "car", "vehicle_lane")]
    return IndoorGraph("f", "v1", verified, n, e)


def test_astar_never_uses_vehicle_lanes():
    r = a_star(graph(), "exit", "car")
    assert "vehicle_lane" not in r.edge_kinds and r.node_ids[0] == "exit" and r.node_ids[-1] == "car"


def test_accessible_route_uses_elevator_not_stairs():
    r = a_star(graph(), "exit", "car", accessible_only=True)
    assert "elevator" in r.edge_kinds and "stairs" not in r.edge_kinds


def test_unverified_map_refused_and_broken_graph_detected():
    with pytest.raises(RouteError):
        a_star(graph(verified=False), "exit", "car")
    g = graph()
    g.edges.append(Edge("c1", "ghost", "corridor"))
    assert validate_graph(g)
    with pytest.raises(RouteError):
        a_star(g, "exit", "car")


def test_reverse_pdr_route_points_back_with_uncertainty():
    g = reverse_recorded_route([PdrStep(0, 10), PdrStep(10, 0), PdrStep(0, 0, 3.0)])
    assert g.distance_m == pytest.approx(14.1, 0.1) and 220 < g.bearing_deg < 230
    assert g.vertical_m == -3.0 and g.uncertainty_m >= 3 and "not turn-by-turn" in g.note


def test_capability_levels():
    assert choose_level(verified_graph=False, localisation_reference=False, recorded_route=False, has_landmarks=True)[0] == "C_landmarks"
    assert choose_level(verified_graph=True, localisation_reference=False, recorded_route=True, has_landmarks=True)[0] == "B_recorded_route"
    assert choose_level(verified_graph=False, localisation_reference=False, recorded_route=False, has_landmarks=False)[0] == "none"
