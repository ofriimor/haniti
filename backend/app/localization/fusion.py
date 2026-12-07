"""Evidence fusion -> field-level estimates.

Rules (see docs/ARCHITECTURE.md §Engine):
* Observations of the same normalised value accumulate support; different values compete.
* Support = source prior x observation confidence x recency decay.
* A newer USER observation always wins (explicit correction), but the replaced values remain
  visible as alternatives.
* Close competitors => `conflicting=True`, status downgraded to ESTIMATED, explanation added.
* Verification: VERIFIED only for user confirmation or >=2 independent direct sources agreeing.
* Scores are heuristic until calibrated (confidence_kind="heuristic").
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.domain.models import (
    DIRECT_SOURCES,
    Alternative,
    EvidenceSource,
    FieldEstimate,
    VerificationStatus,
)

SOURCE_PRIOR: dict[EvidenceSource, float] = {
    EvidenceSource.USER: 0.98,
    EvidenceSource.MANUAL_SAVE: 0.9,
    EvidenceSource.PROVIDER_LPR: 0.95,
    EvidenceSource.OCR: 0.9,
    EvidenceSource.BAROMETER_CALIBRATED: 0.7,
    EvidenceSource.BAROMETER: 0.4,
    EvidenceSource.GPS: 0.8,
    EvidenceSource.SHORTCUT: 0.85,
    EvidenceSource.FACILITY_MATCH: 0.6,
    EvidenceSource.PDR: 0.35,
    EvidenceSource.MOTION: 0.5,
}

# Half-life of an observation's influence, by source (seconds). User input does not decay.
HALF_LIFE_S: dict[EvidenceSource, float] = {
    EvidenceSource.PROVIDER_LPR: 6 * 3600,
    EvidenceSource.FACILITY_MATCH: 24 * 3600,
}
DEFAULT_HALF_LIFE_S = 72 * 3600
CONFLICT_RATIO = 0.6  # runner-up support / winner support above this => conflict


@dataclass
class Observation:
    field: str
    value: Any
    source: EvidenceSource
    observed_at: datetime
    confidence: float = 1.0
    uncertainty: dict[str, Any] | None = None
    provider_id: str | None = None   # independence: two OCR reads of one photo are not independent
    evidence_id: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)


def normalise_value(v: Any) -> Any:
    if isinstance(v, dict) and "label" in v:
        return ("floor", v.get("level"), str(v["label"]).strip().upper())
    if isinstance(v, str):
        return v.strip().upper()
    return v


def _decay(obs: Observation, now: datetime) -> float:
    if obs.source == EvidenceSource.USER:
        return 1.0
    hl = HALF_LIFE_S.get(obs.source, DEFAULT_HALF_LIFE_S)
    age = max(0.0, (now - obs.observed_at).total_seconds())
    return 0.5 ** (age / hl)


def fuse_field(field_name: str, observations: list[Observation], now: datetime) -> FieldEstimate:
    obs = [o for o in observations if o.field == field_name and o.value is not None]
    if not obs:
        return FieldEstimate.unknown(f"no evidence for {field_name}")

    # Explicit user correction: newest user observation wins outright.
    user_obs = sorted((o for o in obs if o.source == EvidenceSource.USER), key=lambda o: o.observed_at)
    if user_obs:
        winner = user_obs[-1]
        others = [o for o in obs if normalise_value(o.value) != normalise_value(winner.value)]
        return FieldEstimate(
            value=winner.value, source=winner.source, observed_at=winner.observed_at,
            uncertainty=winner.uncertainty, verification_status=VerificationStatus.VERIFIED,
            confidence=SOURCE_PRIOR[EvidenceSource.USER],
            alternatives=_alts(others, now),
            explanation="confirmed or corrected by you",
        )

    support: dict[Any, float] = defaultdict(float)
    groups: dict[Any, list[Observation]] = defaultdict(list)
    for o in obs:
        key = normalise_value(o.value)
        s = SOURCE_PRIOR.get(o.source, 0.3) * max(0.0, min(1.0, o.confidence)) * _decay(o, now)
        support[key] += s
        groups[key].append(o)

    ranked = sorted(support.items(), key=lambda kv: kv[1], reverse=True)
    win_key, win_support = ranked[0]
    runner_support = ranked[1][1] if len(ranked) > 1 else 0.0
    best = max(groups[win_key], key=lambda o: (SOURCE_PRIOR.get(o.source, 0), o.observed_at))

    direct_independent = {
        (o.source, o.provider_id or o.evidence_id or o.observed_at.isoformat())
        for o in groups[win_key] if o.source in DIRECT_SOURCES
    }
    if len({src for src, _ in direct_independent}) >= 2 or len(direct_independent) >= 2 and _distinct_evidence(groups[win_key]):
        status = VerificationStatus.VERIFIED
    elif any(o.source in DIRECT_SOURCES for o in groups[win_key]):
        status = VerificationStatus.OBSERVED
    else:
        status = VerificationStatus.ESTIMATED

    conflicting = runner_support > 0 and runner_support / win_support >= CONFLICT_RATIO
    explanation = _explain(best.source, status)
    if conflicting:
        status = VerificationStatus.ESTIMATED if status != VerificationStatus.UNKNOWN else status
        explanation = "sources disagree — showing the best-supported value; please check"

    # Heuristic confidence: noisy-OR of supporting evidence, penalised by competitor share.
    p_support = 1.0 - math.prod(
        1.0 - min(0.99, SOURCE_PRIOR.get(o.source, 0.3) * o.confidence * _decay(o, now)) for o in groups[win_key]
    )
    total = sum(support.values())
    conf = p_support * (win_support / total if total else 0.0)

    losers = [o for k, g in groups.items() if k != win_key for o in g]
    return FieldEstimate(
        value=best.value, source=best.source, observed_at=max(o.observed_at for o in groups[win_key]),
        uncertainty=best.uncertainty, verification_status=status, confidence=round(conf, 3),
        conflicting=conflicting, alternatives=_alts(losers, now), explanation=explanation,
    )


def _distinct_evidence(group: list[Observation]) -> bool:
    ids = {o.evidence_id for o in group if o.source in DIRECT_SOURCES and o.evidence_id}
    return len(ids) >= 2


def _alts(obs: list[Observation], now: datetime) -> list[Alternative]:
    seen: dict[Any, Alternative] = {}
    for o in obs:
        k = normalise_value(o.value)
        sc = SOURCE_PRIOR.get(o.source, 0.3) * o.confidence * _decay(o, now)
        if k not in seen or seen[k].score < sc:
            seen[k] = Alternative(value=o.value, source=o.source, score=round(sc, 3))
    return sorted(seen.values(), key=lambda a: a.score, reverse=True)[:3]


def _explain(source: EvidenceSource, status: VerificationStatus) -> str:
    return {
        EvidenceSource.OCR: "read from your parking-sign photo",
        EvidenceSource.PROVIDER_LPR: "reported by the parking operator's system",
        EvidenceSource.BAROMETER: "estimated from altitude change (experimental)",
        EvidenceSource.BAROMETER_CALIBRATED: "estimated from altitude using this garage's floor heights",
        EvidenceSource.GPS: "last reliable GPS position",
        EvidenceSource.FACILITY_MATCH: "nearest known parking facility",
        EvidenceSource.MANUAL_SAVE: "saved by you",
        EvidenceSource.SHORTCUT: "saved by your car-disconnect Shortcut",
        EvidenceSource.PDR: "estimated from your walking route",
        EvidenceSource.MOTION: "inferred from motion",
    }.get(source, "estimated") + ("" if status != VerificationStatus.VERIFIED else " (confirmed by multiple sources)")
