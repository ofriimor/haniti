# Known Limitations (honest list)

## Not executed in the build environment
- **iOS app was not compiled, run, or tested.** No Swift toolchain/Xcode; Swift sources (app, widget, intents, ParkTraceCore tests) are unverified. Expect compile fixes on first Xcode build. Steps: `IOS_BUILD.md`.
- **Docker Compose / PostGIS** not run (no Docker daemon; no PostGIS package). Migrations were run on SQLite and plain PostgreSQL 16 (PostGIS step is a no-op there).
- **Live provider calls** not made from code: the workspace shell cannot reach `gisn.tel-aviv.gov.il` or Overpass. Schemas were verified via a separate fetch tool; adapters are tested on fixtures. Run `scripts/smoke_tel_aviv.py` on a networked machine.

## Platform limits (verified)
- Third-party apps can't observe car Bluetooth/CarPlay disconnect; zero-touch relies on a user-created CarPlay Shortcut automation or motion heuristics.
- Bluetooth-device Shortcut triggers may require confirmation.
- `CMAltimeter` has no history; floor estimation needs the app active (background location session) during the descent.
- Widgets refresh on an OS budget; they show the last saved state.
- Vision Hebrew text recognition availability not verified on device (runtime check + English fallback).

## Product / algorithm limits
- Motion heuristics confuse heavy traffic jams with bus trips (−0.25 penalty) and can't tell driver from passenger without context.
- Underground location = garage entrance ± tens to hundreds of metres; inside-garage position comes only from signage/photo.
- Wrong-sign photos (e.g., lift-lobby sign) yield wrong floors, flagged as conflicting when barometer disagrees; with no barometer they would be shown as "observed".
- Barometric floor needs calibrated garage profiles; none exist yet. Uncalibrated output is a range, not a floor.
- No verified indoor maps in Israel → Level A routing is implemented but unused. PDR (Level B) is math only; no on-device step/heading recorder yet.
- Confidence scores are heuristic; synthetic ECE (~0.29 detection, ~0.22 floor) shows they are not calibrated.
- Rate limiter and caches are per-process.
- Multiple vehicles: supported in data model; motion heuristics assume one vehicle (`single_vehicle=True`).
- Apple Watch companion not built (P1, not justified yet).
