# Evaluation Plan

Targets in the spec (§22) are **engineering targets, not results**. Nothing below claims they were met.

## 1. What exists now
- **Replay harness** (`backend/app/services/replay.py`) — runs any trace in the replay JSON format through the same engine as production and scores it.
- **Synthetic suite** (`datasets/synthetic/replay_suite_v1.json`, 144 scenarios, seeded) — logic coverage only. Report: `reports/evaluation_replay_suite_v1.{json,md}`, banner "SYNTHETIC DATA". The harness refuses to mix data kinds in one report.
- **Tester tooling (iOS, unverified build)** — Diagnostics screen: engine transitions, battery CSV export, ground-truth form exported as JSONL.

### What the synthetic run shows (and does not)
It confirms rule behaviour on idealised traces: refuel stops cancelled, passenger trips not displacing the parked car (24/24 current-session checks), plate strings never becoming spots. It also exposes designed failure modes: a photo of the *wrong level's* sign produces a wrong floor in 12/12 trap cases — always shown with a "sources disagree" warning, so the "unsupported claims" count stays 0 but conditional floor accuracy drops to 0.80. **None of these numbers predict real-world accuracy**: synthetic motion is clean, the generator and engine share assumptions, and GPS loss is modelled crudely (median underground horizontal error ≈ 65 m is an artefact of the generator).

## 2. Metric definitions (all reported with numerator, denominator, 95 % Wilson CI)
| Metric | Numerator | Denominator |
|---|---|---|
| Detection precision | presented sessions matched to a real parking event (±120 s) | all presented sessions |
| Detection recall | real parking events matched | all real parking events |
| False-positive rate | non-parking stops presented as parking | all labelled non-parking stops |
| Field conditional accuracy | correct values shown | sessions where a value was shown |
| Field end-to-end success | correct values shown | **all** sessions with ground truth (missing = failure) |
| Field coverage | sessions with a value shown | all sessions with ground truth |
| Unsupported claims | wrong values shown **without** a disagreement warning | values shown (target 0) |
| Wrong-but-flagged | wrong values shown **with** a warning | values shown |
| Horizontal error | median / p90 distance to true position (bootstrap CI) | matched sessions |
| Calibration | ECE over 10 bins | scored items |
| Time to locate | seconds from "take me" tap (or app open) to tester at car | pilot sessions |
| User interactions | taps required to see location | pilot sessions |
| Battery | ON-minus-OFF median drain, pp/day (`scripts/analyze_battery.py`) | discharging segments |

"Presented" excludes weak candidates the engine stored but never surfaced; those are reported separately (`suppressed_low_confidence_candidates`). Failed and unsupported sessions are never excluded.

## 3. Ground truth (tester workflow)
For every pilot session record: facility, floor, zone, spot, parking time, device model, iOS version, phone placement (pocket/bag/mount/hand), sensor availability, network availability, walking route where feasible (tester holds a second phone recording GPS/PDR), and time to reach the car. Export JSONL + raw sensor trace → convert to the replay format with `data_kind: "real_world"`.

## 4. Initial pilot (preliminary evidence, not nationwide proof)
- ≥10 Israeli facilities: ≥3 underground malls (e.g., Tel Aviv/Ramat Gan), ≥2 hospital garages, ≥2 multi-storey, ≥1 split-level, ≥1 open-air, ≥1 airport/rail long-stay.
- ≥100 real sessions, stratified: ≥40 underground; ≥20 with phone in bag; ≥10 passenger journeys; ≥10 with no internet; ≥10 mounted phone; entrances ≠ exits in ≥20.
- ≥4 iPhone models (incl. one without recent hardware), ≥2 iOS versions.
- Pre-register metrics and stop rules before collection; report per-segment results with CIs; publish failure cases.
- Sample-size note: with 100 sessions, a 95 % observed rate has a CI roughly ±4–5 pp; segment-level claims (n≈20) will be wide.

## 5. Competitor benchmark protocol (§24)
Same garage, same day, same phones side by side (or alternating sessions), same placement. Arms: Apple Maps Parked Car, Google Maps saved parking (iOS auto-save), one photo-reminder app, ParkTrace. Measure capture success, floor correctness, time to locate, interactions, notifications, setup steps, battery, offline. Use `services/evaluation.compare()`; it refuses to compute an improvement without comparable data. **No competitor numbers have been collected.**

## 6. Battery protocol
Same device, alternating ON/OFF days (≥5 each), similar usage pattern, Low Power Mode off; log via Diagnostics; analyse with `scripts/analyze_battery.py`. Report confounders.
