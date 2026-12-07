#!/usr/bin/env python3
"""Regenerate packages/contracts/test_vectors/state_machine_cases.json (golden outputs of the
Python reference). The Swift ParkTraceCore tests replay the same events and must match."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.domain.state_machine import ParkingStateMachine  # noqa: E402
from app.services import synthetic  # noqa: E402
from app.services.replay import _event  # noqa: E402

cases = []
for name, sc in [("open_air", synthetic.open_air(1)), ("refuel", synthetic.refuel(1)),
                 ("passenger", synthetic.passenger_after_parking(1)), ("shortcut", synthetic.shortcut_carplay(1)),
                 ("consecutive", synthetic.consecutive(1)), ("traffic_jam", synthetic.traffic_jam(1)),
                 ("underground_gps_loss", synthetic.underground(1, level=-2))]:
    m = ParkingStateMachine()
    for e in sc["events"]:
        m.handle(_event(e))
    cases.append({"id": name, "events": sc["events"],
                  "expect": {"final_state": m.state.value, "session_statuses": [s.status for s in m.sessions],
                             "current_probability": m.current_session.probability if m.current_session else None}})
out = ROOT / "packages/contracts/test_vectors/state_machine_cases.json"
out.write_text(json.dumps({"description": "SYNTHETIC golden traces from the Python reference state machine (default config).",
                           "cases": cases}))
print("wrote", len(cases), "cases", out.stat().st_size // 1024, "KiB")
