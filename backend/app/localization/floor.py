"""Experimental barometric floor estimation (P1).

Design constraints (docs/TECHNICAL_RESEARCH.md, R6/R8/R9):
* Absolute pressure differs between phones by more than a floor -> only RELATIVE altitude is used.
* Reference = median relative altitude in a window before garage entry.
* Vehicle altitude = median over the stationary window right before the user starts walking.
  Data after walking begins is the PERSON's altitude (stairs/elevators) and is excluded.
* Atmospheric drift grows uncertainty with elapsed time; it is never silently ignored.
* Without a calibrated GarageProfile we report displacement + a level RANGE, never "-2".
* No assumption that floors are 3 m: default band 2.6-3.8 m is used only for the range text.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from typing import Literal

DEFAULT_FLOOR_HEIGHT_BAND_M = (2.6, 3.8)
SENSOR_NOISE_M = 0.6            # 1-sigma after smoothing (conservative; phone dependent)
DRIFT_M_PER_MIN = 0.15          # 1-sigma weather drift allowance (~9 m/h worst-case-ish)


@dataclass(frozen=True)
class AltitudeSample:
    t: float
    rel_alt_m: float  # CMAltitudeData.relativeAltitude (metres since updates started)


@dataclass(frozen=True)
class Level:
    label: str           # as printed on signs, e.g. "-2", "B2", "P3", "2.5"
    level: int | None    # numeric level if meaningful
    height_m: float      # height relative to the entry level, metres (negative = below)


@dataclass(frozen=True)
class GarageProfile:
    facility_id: str
    entry_level_label: str
    levels: tuple[Level, ...]
    source: Literal["operator", "user_calibrated", "crowd"] = "user_calibrated"


@dataclass
class VerticalTransition:
    start_t: float
    end_t: float
    delta_m: float
    rate_mps: float
    kind: Literal["vehicle_ramp", "elevator", "stairs_or_escalator", "unknown"]


@dataclass
class FloorEstimate:
    available: bool
    displacement_m: float | None = None
    sigma_m: float | None = None
    level_label: str | None = None
    level: int | None = None
    probability: float | None = None          # heuristic mass on chosen level (profile only)
    levels_range: tuple[int, int] | None = None
    calibrated: bool = False
    reason: str = ""
    transitions: list[VerticalTransition] = field(default_factory=list)


def smooth(samples: list[AltitudeSample], window: int = 5) -> list[AltitudeSample]:
    """Median filter (spike removal) followed by EMA."""
    if not samples:
        return []
    half = window // 2
    med = []
    for i in range(len(samples)):
        w = [s.rel_alt_m for s in samples[max(0, i - half): i + half + 1]]
        med.append(AltitudeSample(samples[i].t, statistics.median(w)))
    out, ema = [], med[0].rel_alt_m
    for s in med:
        ema = 0.4 * s.rel_alt_m + 0.6 * ema
        out.append(AltitudeSample(s.t, ema))
    return out


def _window_median(samples: list[AltitudeSample], t0: float, t1: float) -> float | None:
    vals = [s.rel_alt_m for s in samples if t0 <= s.t <= t1]
    return statistics.median(vals) if vals else None


def detect_transitions(samples: list[AltitudeSample], activity_at: dict[float, str] | None = None,
                       min_delta_m: float = 1.5, min_rate_mps: float = 0.08) -> list[VerticalTransition]:
    """Group consecutive same-direction vertical movement (above drift-level speed) and classify by rate.

    Vehicle ramps happen while driving (~0.1-0.5 m/s); elevators are fast (>0.8 m/s);
    stairs/escalators 0.15-0.6 m/s while walking. Activity, when known, takes precedence.
    """
    pts = sorted(samples, key=lambda x: x.t)
    if len(pts) < 3:
        return []
    med = []
    for i in range(len(pts)):  # 3-point median: removes spikes without EMA lag
        w = [p.rel_alt_m for p in pts[max(0, i - 1): i + 2]]
        med.append(AltitudeSample(pts[i].t, statistics.median(w)))
    out: list[VerticalTransition] = []
    seg: list[tuple[float, float, float]] = []  # (t0, t1, dz)

    def flush() -> None:
        if not seg:
            return
        delta = sum(d for _, _, d in seg)
        dur = max(1e-6, seg[-1][1] - seg[0][0])
        if abs(delta) >= min_delta_m:
            rate = abs(delta) / dur
            act = activity_at.get(_nearest_key(activity_at, seg[0][0])) if activity_at else None
            if act == "automotive":
                kind = "vehicle_ramp"
            elif rate > 0.8:
                kind = "elevator"
            elif act in ("walking", "running") or 0.15 <= rate <= 0.6:
                kind = "stairs_or_escalator"
            else:
                kind = "unknown"
            out.append(VerticalTransition(seg[0][0], seg[-1][1], round(delta, 2), round(rate, 3), kind))
        seg.clear()

    for a, b in zip(med, med[1:], strict=False):
        dt = b.t - a.t
        if dt <= 0:
            continue
        dz = b.rel_alt_m - a.rel_alt_m
        moving = abs(dz) / dt >= min_rate_mps
        if moving and (not seg or (seg[-1][2] > 0) == (dz > 0)):
            seg.append((a.t, b.t, dz))
        else:
            flush()
            if moving:
                seg.append((a.t, b.t, dz))
    flush()
    return out


def _nearest_key(d: dict[float, str] | None, t: float) -> float | None:
    if not d:
        return None
    keys = [k for k in d if k <= t]
    return max(keys) if keys else min(d)


def estimate_vehicle_floor(
    samples: list[AltitudeSample] | None,
    *,
    entry_t: float,
    stop_t: float,
    walk_start_t: float,
    profile: GarageProfile | None = None,
    reference_window_s: float = 20.0,
) -> FloorEstimate:
    if not samples:
        return FloorEstimate(available=False, reason="barometer unavailable or not running during the drive")
    if walk_start_t < stop_t:
        walk_start_t = stop_t
    s = smooth(sorted(samples, key=lambda x: x.t))
    ref = _window_median(s, entry_t - reference_window_s, entry_t)
    if ref is None:
        return FloorEstimate(available=False, reason="no altitude reference before garage entry")
    veh = _window_median(s, stop_t, walk_start_t) if walk_start_t > stop_t else None
    if veh is None:
        veh = _window_median(s, stop_t - 10, stop_t)
    if veh is None:
        return FloorEstimate(available=False, reason="no altitude samples at the parking stop")

    displacement = veh - ref
    minutes = max(0.0, (stop_t - entry_t) / 60.0)
    sigma = math.sqrt(SENSOR_NOISE_M ** 2 + (DRIFT_M_PER_MIN * minutes) ** 2)
    transitions = detect_transitions([x for x in samples if entry_t - reference_window_s <= x.t <= walk_start_t])

    if profile is None:
        lo_h, hi_h = DEFAULT_FLOOR_HEIGHT_BAND_M
        if abs(displacement) < max(1.2, 2 * sigma):
            rng = (0, 0)
        else:
            a = displacement / hi_h
            b = displacement / lo_h
            rng = (int(round(min(a, b))), int(round(max(a, b))))
        return FloorEstimate(available=True, displacement_m=round(displacement, 2), sigma_m=round(sigma, 2),
                             levels_range=rng, calibrated=False, transitions=transitions,
                             reason="relative displacement only — no calibrated floor heights for this garage")

    # Calibrated: probability mass of N(displacement, sigma) assigned to nearest-level bins.
    levels = sorted(profile.levels, key=lambda lv: lv.height_m)
    bounds = []
    for i, lv in enumerate(levels):
        lo = -math.inf if i == 0 else (levels[i - 1].height_m + lv.height_m) / 2
        hi = math.inf if i == len(levels) - 1 else (lv.height_m + levels[i + 1].height_m) / 2
        bounds.append((lv, _norm_cdf((hi - displacement) / sigma) - _norm_cdf((lo - displacement) / sigma)))
    best, p = max(bounds, key=lambda x: x[1])
    return FloorEstimate(available=True, displacement_m=round(displacement, 2), sigma_m=round(sigma, 2),
                         level_label=best.label, level=best.level, probability=round(p, 3), calibrated=True,
                         transitions=transitions,
                         reason=f"matched to {profile.source} floor heights of this garage")


def _norm_cdf(x: float) -> float:
    if x == math.inf:
        return 1.0
    if x == -math.inf:
        return 0.0
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def calibrate_profile_from_confirmation(facility_id: str, entry_level_label: str,
                                        confirmations: list[tuple[str, int | None, float]]) -> GarageProfile:
    """Build a user-calibrated profile from (label, level, measured displacement) confirmations.

    Multiple confirmations of the same label are averaged (garage-specific learning, P1).
    """
    by_label: dict[str, list[tuple[int | None, float]]] = {}
    for label, level, disp in confirmations:
        by_label.setdefault(label, []).append((level, disp))
    levels = [Level(label=lb, level=v[0][0], height_m=statistics.fmean(d for _, d in v)) for lb, v in by_label.items()]
    if entry_level_label not in by_label:
        levels.append(Level(label=entry_level_label, level=0, height_m=0.0))
    return GarageProfile(facility_id=facility_id, entry_level_label=entry_level_label, levels=tuple(levels))
