#!/usr/bin/env python3
"""Run the replay harness on a dataset and write JSON + Markdown reports.

usage: run_evaluation.py [dataset.json] [run_id]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.replay import evaluate  # noqa: E402

src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "datasets/synthetic/replay_suite_v1.json"
run_id = sys.argv[2] if len(sys.argv) > 2 else src.stem
data = json.loads(src.read_text())
report = evaluate(data["scenarios"], run_id)
outdir = ROOT / "reports"
outdir.mkdir(exist_ok=True)
(outdir / f"evaluation_{run_id}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str))

lines = [f"# Evaluation report — {run_id}", "", f"> **{report['banner']}**", "",
         f"Scenarios: {report['scenario_count']} · ground-truth parking events: {report['ground_truth_parking_events']} · "
         f"suppressed low-confidence candidates: {report['suppressed_low_confidence_candidates']}", "",
         "| Metric | Segment | Numerator | Denominator | Value | 95% CI | Definition |", "|---|---|---|---|---|---|---|"]
for m in report["metrics"]:
    ci = f"{m['ci_low']}–{m['ci_high']}" if m["ci_low"] is not None else "n/a"
    lines.append(f"| {m['name']} | {m['segment']} | {m['numerator']} | {m['denominator']} | {m['value']} | {ci} | {m['definition']} |")
lines += ["", "| Distribution | n | median | p90 | median 95% CI (bootstrap) | unit |", "|---|---|---|---|---|---|"]
for d in report["distributions"]:
    lines.append(f"| {d['name']} | {d['n']} | {d['median']} | {d['p90']} | {d['median_ci'][0]}–{d['median_ci'][1]} | {d['unit']} |")
c = report["calibration"]
lines += ["", f"Detection-score ECE: {c['detection']['ece']} (n={c['detection']['n']}) · Floor-confidence ECE: {c['floor']['ece']} (n={c['floor']['n']})",
          "", f"Current-session checks passed: {report['current_session_checks']['passed']}/{report['current_session_checks']['total']}",
          "", "Not measurable on this data: " + (", ".join(report["not_measurable_on_this_data"]) or "—"),
          "", f"## Failure cases ({len(report['failures'])})", ""]
lines += [f"- `{f['scenario']}` — {f['type']}" + (f" (shown {f.get('shown')}, truth {f.get('truth')})" if f["type"] == "wrong_floor" else "")
          for f in report["failures"]] or ["- none in this run"]
(outdir / f"evaluation_{run_id}.md").write_text("\n".join(lines) + "\n")
print(f"reports/evaluation_{run_id}.json and .md written — {report['banner']}")
