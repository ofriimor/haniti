# Replay trace format (real-world pilot traces go here)

One JSON file: `{"data_kind": "real_world" | "laboratory" | "synthetic", "scenarios": [Scenario, ...]}`.
The harness refuses to mix data kinds in one report.

```jsonc
Scenario = {
  "id": "tlv-azrieli-2027-01-14-01",
  "kind": "underground",                 // free text used for segmentation
  "environment": "underground",          // open_air | underground | multi_storey | split_level
  "data_kind": "real_world",
  "events": [                            // time-ordered, epoch seconds
    {"kind": "motion", "t": 0, "activity": "automotive", "confidence": "high"},
    {"kind": "location", "t": 0, "lat": 32.07, "lon": 34.79, "h_acc": 8.0, "speed": 11.2},
    {"kind": "shortcut", "t": 900, "trigger": "carplay_disconnect"}
  ],
  "baro": [{"t": 0, "rel_alt_m": 0.0}],  // CMAltimeter relative altitude, if recorded
  "barometer_available": true,
  "ocr_lines": [{"text": "קומה מינוס 2", "confidence": 0.93}],   // from the tester's sign photo
  "garage_profile": null,                 // or calibrated floor heights
  "ground_truth": {
    "parking_events": [{"t": 905, "lat": 32.071, "lon": 34.791, "floor_label": "-2", "zone": "C", "spot": "C124",
                         "entry_t": 840, "walk_t": 930}],
    "non_parking_stops": [300],          // labelled stops that were NOT parking (traffic, refuel, drop-off)
    "final_current_event_index": 0        // optional: which event must be the current session at the end
  }
}
```
Run: `python scripts/run_evaluation.py datasets/replay/<file>.json <run_id>`.
Location traces are sensitive: store pilot files outside the repo or encrypted; never commit them.
