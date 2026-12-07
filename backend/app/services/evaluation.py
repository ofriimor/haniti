"""Evaluation metrics (spec §22-§24).

Every metric reports numerator, denominator, coverage and a 95 % interval. Conditional accuracy
(on sessions where the field was produced) and end-to-end success (over ALL ground-truth
sessions, failures and unsupported cases included) are always reported side by side.
"""

from __future__ import annotations

import math
import random
import statistics
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from typing import Any

Z95 = 1.959963984540054


def wilson(k: int, n: int, z: float = Z95) -> tuple[float | None, float | None]:
    if n == 0:
        return None, None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)


@dataclass
class Proportion:
    name: str
    numerator: int
    denominator: int
    definition: str
    value: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    segment: str = "all"

    def __post_init__(self) -> None:
        self.value = round(self.numerator / self.denominator, 4) if self.denominator else None
        self.ci_low, self.ci_high = wilson(self.numerator, self.denominator)


def percentile(xs: Sequence[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    pos = (len(s) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return round(s[lo] + (s[hi] - s[lo]) * (pos - lo), 3)


def bootstrap_ci(xs: Sequence[float], stat: Callable[[Sequence[float]], float], n_boot: int = 2000,
                 seed: int = 7) -> tuple[float | None, float | None]:
    if len(xs) < 2:
        return None, None
    rng = random.Random(seed)
    vals = sorted(stat([rng.choice(xs) for _ in xs]) for _ in range(n_boot))
    return round(vals[int(0.025 * n_boot)], 3), round(vals[int(0.975 * n_boot) - 1], 3)


@dataclass
class DetectionCounts:
    tp: int = 0
    fp: int = 0
    fn: int = 0
    tn: int = 0


def detection_metrics(c: DetectionCounts, segment: str = "all") -> list[Proportion]:
    return [
        Proportion("parking_detection_precision", c.tp, c.tp + c.fp,
                   "detected parking events that were real / all detected parking events", segment=segment),
        Proportion("parking_detection_recall", c.tp, c.tp + c.fn,
                   "real parking events detected / all real parking events", segment=segment),
        Proportion("false_positive_rate", c.fp, c.fp + c.tn,
                   "non-parking stops reported as parking / all non-parking stops", segment=segment),
        Proportion("false_negative_rate", c.fn, c.tp + c.fn,
                   "real parking events missed / all real parking events", segment=segment),
    ]


def field_metrics(name: str, pairs: list[tuple[Any, ...]], segment: str = "all") -> list[Proportion]:
    """pairs = (predicted or None, truth or None[, conflict_flagged]) over ALL ground-truth sessions.

    A wrong value shown WITH a visible "sources disagree" flag is reported separately from a wrong
    value shown as if it were reliable (the latter is an unsupported claim; target = 0).
    """
    norm = [(p[0], p[1], bool(p[2]) if len(p) > 2 else False) for p in pairs]
    with_truth = [x for x in norm if x[1] is not None]
    produced = [x for x in with_truth if x[0] is not None]
    correct = sum(1 for p, t, _ in produced if _eq(p, t))
    wrong_unflagged = sum(1 for p, t, f in produced if not _eq(p, t) and not f)
    wrong_flagged = sum(1 for p, t, f in produced if not _eq(p, t) and f)
    return [
        Proportion(f"{name}_accuracy_conditional", correct, len(produced),
                   f"correct {name} / sessions where a {name} value was shown", segment=segment),
        Proportion(f"{name}_success_end_to_end", correct, len(with_truth),
                   f"correct {name} / all sessions with ground-truth {name} (missing counts as failure)", segment=segment),
        Proportion(f"{name}_coverage", len(produced), len(with_truth),
                   f"sessions where a {name} value was shown / all sessions with ground truth", segment=segment),
        Proportion(f"{name}_unsupported_claims", wrong_unflagged, len(produced),
                   f"wrong {name} shown WITHOUT a disagreement warning / all {name} values shown", segment=segment),
        Proportion(f"{name}_wrong_but_flagged", wrong_flagged, len(produced),
                   f"wrong {name} shown WITH a 'sources disagree' warning / all {name} values shown", segment=segment),
    ]


def _eq(p: Any, t: Any) -> bool:
    if isinstance(p, dict):
        p = p.get("label")
    if isinstance(t, dict):
        t = t.get("label")
    return str(p).strip().upper() == str(t).strip().upper()


@dataclass
class Distribution:
    name: str
    n: int
    median: float | None
    p90: float | None
    median_ci: tuple[float | None, float | None]
    unit: str


def distribution(name: str, xs: list[float], unit: str) -> Distribution:
    return Distribution(name, len(xs), percentile(xs, 0.5), percentile(xs, 0.9),
                        bootstrap_ci(xs, statistics.median), unit)


@dataclass
class CalibrationBin:
    lo: float
    hi: float
    n: int
    mean_confidence: float | None
    accuracy: float | None


@dataclass
class Calibration:
    ece: float | None
    bins: list[CalibrationBin] = field(default_factory=list)
    n: int = 0
    note: str = "Scores are heuristic until this ECE is computed on real-world ground truth."


def calibration(conf_correct: list[tuple[float, bool]], n_bins: int = 10) -> Calibration:
    if not conf_correct:
        return Calibration(ece=None)
    bins, ece, n = [], 0.0, len(conf_correct)
    for i in range(n_bins):
        lo, hi = i / n_bins, (i + 1) / n_bins
        members = [(c, ok) for c, ok in conf_correct if lo <= c < hi or (i == n_bins - 1 and c == 1.0)]
        if members:
            mc = statistics.fmean(c for c, _ in members)
            acc = sum(ok for _, ok in members) / len(members)
            ece += len(members) / n * abs(mc - acc)
            bins.append(CalibrationBin(lo, hi, len(members), round(mc, 3), round(acc, 3)))
        else:
            bins.append(CalibrationBin(lo, hi, 0, None, None))
    return Calibration(ece=round(ece, 4), bins=bins, n=n)


@dataclass
class BenchmarkComparison:
    metric: str
    baseline_name: str
    baseline: float | None
    parktrace: float | None
    absolute_difference: float | None
    relative_improvement: float | None
    n_baseline: int
    n_parktrace: int
    note: str


def compare(metric: str, baseline_name: str, baseline_vals: list[float], pt_vals: list[float],
            lower_is_better: bool = True) -> BenchmarkComparison:
    """Only call with data collected under identical conditions (EVALUATION_PLAN §Benchmark)."""
    if not baseline_vals or not pt_vals:
        return BenchmarkComparison(metric, baseline_name, None, None, None, None, len(baseline_vals), len(pt_vals),
                                   "insufficient comparable data — no improvement claimed")
    b, p = statistics.median(baseline_vals), statistics.median(pt_vals)
    diff = p - b
    rel = (b - p) / b if lower_is_better and b else ((p - b) / b if b else None)
    return BenchmarkComparison(metric, baseline_name, round(b, 3), round(p, 3), round(diff, 3),
                               round(rel, 4) if rel is not None else None, len(baseline_vals), len(pt_vals),
                               "medians; relative improvement positive = ParkTrace better")


def to_jsonable(x: Any) -> Any:
    if hasattr(x, "__dataclass_fields__"):
        return asdict(x)
    if isinstance(x, list):
        return [to_jsonable(i) for i in x]
    return x
