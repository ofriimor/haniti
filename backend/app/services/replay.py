"""Sensor replay harness: runs recorded (or synthetic) traces through the full engine and scores
them against ground truth. Real pilot traces use the same JSON format (docs/EVALUATION_PLAN.md).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from app.domain.geo import haversine_m
from app.domain.models import SessionState
from app.domain.state_machine import (
    LocationEvent,
    MotionEvent,
    ParkingStateMachine,
    ShortcutEvent,
)
from app.localization.engine import build_view, observations_from_ocr
from app.localization.floor import AltitudeSample, GarageProfile, Level, estimate_vehicle_floor
from app.localization.ocr_parser import OcrLine, SignageParser
from app.services.evaluation import (
    DetectionCounts,
    calibration,
    detection_metrics,
    distribution,
    field_metrics,
    to_jsonable,
)

MATCH_WINDOW_S = 120.0
BANNER = {
    "synthetic": "SYNTHETIC DATA — exercises logic only. Not evidence of real-world accuracy.",
    "laboratory": "LABORATORY DATA — controlled conditions. Not nationwide performance.",
    "real_world": "REAL-WORLD PILOT DATA — preliminary; see sample sizes and intervals.",
}


def _event(e: dict[str, Any]):  # noqa: ANN202
    k = e["kind"]
    if k == "motion":
        return MotionEvent(e["t"], e["activity"], e.get("confidence", "medium"))
    if k == "location":
        return LocationEvent(e["t"], e["lat"], e["lon"], e["h_acc"], e.get("speed"))
    if k == "shortcut":
        return ShortcutEvent(e["t"], e["trigger"])
    raise ValueError(k)


def _profile(d: dict[str, Any] | None) -> GarageProfile | None:
    if not d:
        return None
    return GarageProfile(d["facility_id"], d["entry_level_label"],
                         tuple(Level(lv["label"], lv["level"], lv["height_m"]) for lv in d["levels"]))


def run_scenario(sc: dict[str, Any], parser: SignageParser, use_profile: bool = True) -> dict[str, Any]:
    m = ParkingStateMachine()
    for e in sc["events"]:
        m.handle(_event(e))
    truth = sc["ground_truth"]
    # A detection is a session the user would be SHOWN. Weak candidates kept in the background
    # ("low_confidence") are reported separately as suppressed, never silently dropped.
    detected = [s for s in m.sessions if s.status not in ("cancelled", "low_confidence")]
    suppressed = [s for s in m.sessions if s.status == "low_confidence"]
    used, matches, fps = set(), [], []
    for s in detected:
        best = None
        for i, te in enumerate(truth["parking_events"]):
            if i not in used and abs(s.parked_t - te["t"]) <= MATCH_WINDOW_S:
                best = i
                break
        if best is None:
            fps.append(s)
        else:
            used.add(best)
            matches.append((s, truth["parking_events"][best]))
    fns = [te for i, te in enumerate(truth["parking_events"]) if i not in used]
    counts = DetectionCounts(tp=len(matches), fp=len(fps), fn=len(fns),
                             tn=max(0, len(truth.get("non_parking_stops", [])) - len(fps)))

    results = []
    for s, te in matches:
        err = haversine_m(s.lat, s.lon, te["lat"], te["lon"]) if s.lat is not None else None
        floor_est = None
        if sc.get("barometer_available") and sc.get("baro") and "entry_t" in te:
            locs = [e for e in sc["events"] if e["kind"] == "location" and e["t"] <= s.parked_t]
            entry_t = locs[-1]["t"] if locs else s.parked_t
            walks = [e["t"] for e in sc["events"] if e["kind"] == "motion" and e["activity"] == "walking" and e["t"] >= s.parked_t]
            walk_t = walks[0] if walks else s.parked_t + 30
            samples = [AltitudeSample(b["t"], b["rel_alt_m"]) for b in sc["baro"]]
            floor_est = estimate_vehicle_floor(samples, entry_t=entry_t, stop_t=s.parked_t, walk_start_t=walk_t,
                                               profile=_profile(sc.get("garage_profile")) if use_profile else None)
        obs = []
        if sc.get("ocr_lines"):
            parsed = parser.parse([OcrLine(**ln) for ln in sc["ocr_lines"]])
            obs = observations_from_ocr(parsed, datetime.fromtimestamp(s.parked_t + 60, UTC), photo_id=f"{sc['id']}-p1")
        view = build_view(session_id=s.id, state=SessionState.PARKED, parked_at=datetime.fromtimestamp(s.parked_t, UTC),
                          lat=s.lat, lon=s.lon, h_acc=s.h_acc, location_source=s.location_source, observations=obs,
                          floor_estimate=floor_est, parking_probability=s.probability,
                          now=datetime.fromtimestamp(s.parked_t + 120, UTC))
        results.append({"truth": te, "session": s, "view": view, "h_err": err, "floor_est": floor_est})

    final_ok = None
    if "final_current_event_index" in truth:
        idx = truth["final_current_event_index"]
        want = truth["parking_events"][idx]
        cur = m.current_session
        final_ok = bool(cur and abs(cur.parked_t - want["t"]) <= MATCH_WINDOW_S)
    return {"id": sc["id"], "kind": sc["kind"], "environment": sc.get("environment", "unknown"), "counts": counts,
            "results": results, "false_positives": fps, "false_negatives": fns, "final_current_ok": final_ok,
            "suppressed_candidates": len(suppressed),
            "dropped_events": m.dropped_events}


def evaluate(scenarios: list[dict[str, Any]], run_id: str) -> dict[str, Any]:
    kinds = {sc.get("data_kind", "synthetic") for sc in scenarios}
    if len(kinds) != 1:
        raise ValueError("never mix synthetic, laboratory and real-world data in one report")
    data_kind = kinds.pop()
    parser = SignageParser()
    per = [run_scenario(sc, parser) for sc in scenarios]

    total = DetectionCounts()
    by_env: dict[str, DetectionCounts] = defaultdict(DetectionCounts)
    for r in per:
        for k in ("tp", "fp", "fn", "tn"):
            setattr(total, k, getattr(total, k) + getattr(r["counts"], k))
            setattr(by_env[r["environment"]], k, getattr(by_env[r["environment"]], k) + getattr(r["counts"], k))

    metrics = detection_metrics(total)
    for env, c in sorted(by_env.items()):
        metrics += detection_metrics(c, segment=f"environment={env}")

    all_truth_events = [(r, te) for r in per for te in r["results"]]
    missed = [te for r in per for te in r["false_negatives"]]

    def pairs(field: str, truth_key: str, kinds_filter: set[str] | None = None) -> list[tuple[Any, Any]]:
        out = []
        for r in per:
            if kinds_filter and r["kind"] not in kinds_filter:
                continue
            for x in r["results"]:
                fe = getattr(x["view"], field)
                out.append((fe.value, x["truth"].get(truth_key), fe.conflicting))
            out += [(None, te.get(truth_key)) for te in r["false_negatives"]]
        return out

    metrics += field_metrics("floor", pairs("floor", "floor_label"))
    metrics += field_metrics("zone", pairs("zone", "zone"))
    metrics += field_metrics("spot", pairs("spot", "spot"))
    for k in ("underground", "underground_no_photo", "underground_wrong_sign", "underground_split"):
        metrics += field_metrics("floor", pairs("floor", "floor_label", {k}), segment=f"kind={k}")

    # Barometer-only floor (no OCR fused) to isolate the experimental module
    baro_pairs = []
    for r in per:
        for x in r["results"]:
            fe = x["floor_est"]
            if x["truth"].get("floor_label") is not None:
                baro_pairs.append((fe.level_label if fe and fe.calibrated else None, x["truth"]["floor_label"]))
    metrics += field_metrics("floor_barometer_only", baro_pairs, segment="calibrated_profile")

    h_errs = [x["h_err"] for r in per for x in r["results"] if x["h_err"] is not None]
    dists = [distribution("horizontal_error_all", h_errs, "m"),
             distribution("horizontal_error_open_air",
                          [x["h_err"] for r in per if r["environment"] == "open_air" for x in r["results"] if x["h_err"] is not None], "m"),
             distribution("horizontal_error_underground",
                          [x["h_err"] for r in per if r["environment"] == "underground" for x in r["results"] if x["h_err"] is not None], "m")]

    det_cal = calibration([(x["session"].probability, True) for r in per for x in r["results"]] +
                          [(s.probability, False) for r in per for s in r["false_positives"]])
    floor_cal = calibration([(x["view"].floor.confidence, _same(x["view"].floor.value, x["truth"].get("floor_label")))
                             for r in per for x in r["results"]
                             if x["view"].floor.confidence is not None and x["truth"].get("floor_label") is not None])

    final_checks = [r for r in per if r["final_current_ok"] is not None]
    failures = []
    for r in per:
        for s in r["false_positives"]:
            failures.append({"scenario": r["id"], "type": "false_positive", "trigger": s.trigger, "reasons": s.reasons})
        for _te in r["false_negatives"]:
            failures.append({"scenario": r["id"], "type": "missed_parking"})
        if r["final_current_ok"] is False:
            failures.append({"scenario": r["id"], "type": "wrong_current_session"})
        for x in r["results"]:
            fv, tv = x["view"].floor.value, x["truth"].get("floor_label")
            if fv is not None and tv is not None and not _same(fv, tv):
                failures.append({"scenario": r["id"], "type": "wrong_floor", "shown": fv, "truth": tv,
                                 "source": x["view"].floor.source})

    return {
        "run_id": run_id, "data_kind": data_kind, "banner": BANNER[data_kind],
        "generated_at": datetime.now(UTC).isoformat(),
        "scenario_count": len(scenarios), "ground_truth_parking_events": len(all_truth_events) + len(missed),
        "metrics": to_jsonable(metrics), "distributions": to_jsonable(dists),
        "calibration": {"detection": to_jsonable(det_cal), "floor": to_jsonable(floor_cal)},
        "suppressed_low_confidence_candidates": sum(r["suppressed_candidates"] for r in per),
        "current_session_checks": {"passed": sum(1 for r in final_checks if r["final_current_ok"]), "total": len(final_checks)},
        "not_measurable_on_this_data": ["battery_consumption", "time_to_locate_vehicle", "number_of_user_interactions",
                                        "route_completion_rate", "provider_latency"] if data_kind == "synthetic" else [],
        "failures": failures,
    }


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, dict):
        a = a.get("label")
    return a is not None and b is not None and str(a).upper() == str(b).upper()
