# iOS Build — outstanding macOS/Xcode steps

Status: **source complete, never compiled.** Toolchain: Xcode 16+ (Swift 5.10+), iOS 17.0 minimum (ADR D-004).

1. `cd apps/ios/ParkTraceCore && swift test` — runs `SharedVectorTests` (same OCR and state-machine vectors as the Python suite) and `CoreLogicTests`. Fix any drift *in Swift* until both suites agree.
2. `brew install xcodegen && cd apps/ios && xcodegen generate`.
3. Set `DEVELOPMENT_TEAM`, create App Group `group.com.parktrace.shared` for app + widget.
4. Build & run on a device (motion/altimeter don't work in Simulator). Expect first-build compile fixes; areas most likely to need attention: Swift 6 strict-concurrency warnings in `SensorServices.swift`, `@Observable` + `@Bindable` usage in `RootView`, `Map` content builder in `ReturnGuidanceView`.
5. Verify on device:
   - Onboarding < 60 s; each permission skippable; app usable with all denied.
   - Manual save offline (airplane mode) → kill app → relaunch → session present.
   - Shortcuts: create "When CarPlay disconnects → Save Parking" (needs CarPlay); confirm it runs without prompt.
   - Drive → park → walk with Always location: session created, at most one notification if details missing.
   - Sign photo: Hebrew + English OCR, plate in frame rejected.
   - Widget: shows last session; hidden details by default; deep link opens guidance.
   - VoiceOver labels, Dynamic Type XXL, Hebrew RTL and English LTR, dark mode.
6. `xcodebuild test -scheme ParkTrace` for UI smoke tests.

CI job `ios-core` in `.github/workflows/ci.yml` runs steps 1–2 and a simulator build on `macos-15` (not yet run).
