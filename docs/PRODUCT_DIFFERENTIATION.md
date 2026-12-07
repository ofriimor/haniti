# Product Differentiation

Baseline to beat: **Apple Maps / Google Maps parked car** — free, automatic, outdoor-accurate, no floor/zone/spot [A1, C1].

| Dimension | Maps apps | Photo apps | Facility LPR (Park Assist/Quercus) | **ParkTrace MVP** |
|---|---|---|---|---|
| Capture effort | Zero (with car link) | 2–3 taps | Zero (in equipped garages) | Zero via CarPlay Shortcut or motion; 1 tap manual |
| Floor | ❌ | Manual | ✅ | OCR from one photo; barometer *estimate* (experimental) |
| Zone / spot | ❌ | Photo only | ✅ | OCR-parsed, editable, never inferred |
| Works in any garage | ✅ (GPS only) | ✅ | ❌ equipped only | ✅ (degrades honestly) |
| Uncertainty shown | ❌ | ❌ | n/a | Per-field source + status |
| Offline | Partial | ✅ | ❌ kiosk | ✅ local-first |
| Hebrew RTL | ✅ | Varies | Varies | ✅ Hebrew-first |
| Account required | Apple/Google | Usually no | No | **No** for local features |

## The single bet

"One photo of the pillar sign, taken when prompted at most once, turns a GPS pin into *‎-2 · C · 147*." Everything else (barometer, operator LPR, indoor routing) is additive.

## What we explicitly do NOT claim

- Faster than Apple Maps outdoors.
- Exact spot without OCR, user input, or authorized operator data.
- Indoor turn-by-turn without a verified map.
- Any accuracy figure until the pilot in `EVALUATION_PLAN.md` is run.
