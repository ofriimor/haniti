from __future__ import annotations

import subprocess
import sys

import pytest

from app.services import synthetic
from app.services.evaluation import calibration, compare, field_metrics, wilson
from app.services.replay import evaluate
from tests.conftest import ROOT


def test_wilson_interval_known_values():
    lo, hi = wilson(95, 100)
    assert lo == pytest.approx(0.8882, abs=1e-3) and hi == pytest.approx(0.9785, abs=1e-3)
    assert wilson(0, 0) == (None, None)


def test_conditional_vs_end_to_end_are_not_conflated():
    # 99% accurate on 10% coverage is NOT 99% overall (spec §22)
    pairs = [("-2", "-2")] * 10 + [(None, "-2")] * 90
    m = {x.name: x for x in field_metrics("floor", pairs)}
    assert m["floor_accuracy_conditional"].value == 1.0
    assert m["floor_success_end_to_end"].value == 0.1
    assert m["floor_coverage"].denominator == 100


def test_flagged_conflicts_are_separate_from_unsupported_claims():
    m = {x.name: x for x in field_metrics("floor", [("-3", "-2", True), ("-4", "-2", False), ("-2", "-2", False)])}
    assert m["floor_wrong_but_flagged"].numerator == 1 and m["floor_unsupported_claims"].numerator == 1


def test_calibration_ece():
    perfect = calibration([(0.9, True)] * 9 + [(0.9, False)])
    assert perfect.ece == pytest.approx(0.0, abs=1e-9)
    bad = calibration([(0.95, False)] * 10)
    assert bad.ece == pytest.approx(0.95, abs=1e-6)


def test_benchmark_refuses_without_comparable_data():
    c = compare("time_to_locate_s", "Apple Maps", [], [30.0])
    assert c.relative_improvement is None and "no improvement claimed" in c.note
    c = compare("time_to_locate_s", "Apple Maps", [100, 120, 80], [40, 50, 60])
    assert c.relative_improvement == pytest.approx(0.5)


def test_replay_report_is_labelled_and_reports_failures():
    suite = [synthetic.underground(1), synthetic.underground(2, wrong_sign=True, level=-3),
             synthetic.passenger_after_parking(1), synthetic.refuel(1)]
    rep = evaluate(suite, "t")
    assert rep["data_kind"] == "synthetic" and "SYNTHETIC" in rep["banner"]
    assert "battery_consumption" in rep["not_measurable_on_this_data"]
    assert any(f["type"] == "wrong_floor" for f in rep["failures"])  # the trap case is surfaced, not hidden
    names = {m["name"] for m in rep["metrics"]}
    assert {"parking_detection_precision", "floor_success_end_to_end", "floor_unsupported_claims"} <= names


def test_mixed_data_kinds_refused():
    a = synthetic.open_air(1)
    b = dict(synthetic.open_air(2), data_kind="real_world")
    with pytest.raises(ValueError):
        evaluate([a, b], "mixed")


def test_alembic_upgrade_downgrade_sqlite(tmp_path):
    env = {"PARKTRACE_DATABASE_URL": f"sqlite:///{tmp_path}/m.db", "PATH": "/usr/bin:/bin"}
    alembic = [sys.executable, "-m", "alembic"]
    for args in (["upgrade", "head"], ["downgrade", "base"], ["upgrade", "head"]):
        r = subprocess.run(alembic + args, cwd=ROOT, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
