# Release Checklist (MVP / TestFlight pilot)

- [ ] iOS builds on Xcode; `swift test` passes shared vectors (IOS_BUILD.md)
- [ ] Device QA list in IOS_BUILD.md §5 complete on ≥3 iPhone models
- [ ] Backend CI green (lint, 98 tests, PostGIS migrations up/down/up)
- [ ] Live Tel Aviv smoke test passes; attribution visible in app
- [ ] `PARKTRACE_DEMO_MODE=false`; no synthetic provider reachable in prod
- [ ] Privacy manifest matches real data flows; App Store privacy labels reviewed
- [ ] Counsel answered PRIVACY.md ⚖️1–3, 5 before enabling server sync for non-testers
- [ ] Threat-model residuals accepted or fixed (T14, T15, T17)
- [ ] Pilot protocol pre-registered (EVALUATION_PLAN §4) and ground-truth consent text approved
- [ ] Accessibility review (VoiceOver, Dynamic Type, contrast) done
- [ ] Known limitations communicated to testers
