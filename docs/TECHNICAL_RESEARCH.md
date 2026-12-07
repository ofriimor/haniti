# Technical Research

Retrieved 2026-12-07. Source IDs refer to `SOURCES.md`. Lab results below are **not** generalized to Israeli garages; they set expectations and design choices only.

## 1. iOS platform capabilities that decide the architecture

| Capability | What is verified | Consequence for ParkTrace |
|---|---|---|
| Car Bluetooth/CarPlay disconnect | Apple Maps uses it [A1]. No public API lets a third-party app observe arbitrary car Bluetooth or CarPlay disconnect. | We do **not** claim to detect it directly. |
| Shortcuts personal automation | CarPlay triggers can run without asking; Bluetooth triggers are on Apple's "cannot run automatically" list in the guide versions we read [A3]; iOS 17 added an "Ask Before Running" step users must disable [A3]. | Ship an App Intent `SaveParkingIntent`. Guide users to a **CarPlay-disconnect** automation (zero-touch). Bluetooth automation is offered but documented as "may prompt". |
| CMMotionActivity | Reports automotive/walking/stationary with confidence; a red light can produce automotive+stationary [A5]. Requires `NSMotionUsageDescription` [A6]. History can be queried after the fact. Developers report low-confidence automotive in practice [A15, anecdotal]. | Motion is *evidence*, debounced; never sole proof. Retroactive history query lets us find the drive→walk transition after a background wake. |
| CLLocationUpdate.liveUpdates + CLBackgroundActivitySession | iOS 17+ async stream; `isStationary`; background session keeps updates flowing with a visible indicator [A9–A12]. | Use during a detected drive only; stop when stationary to save battery [A11]. |
| CLMonitor / significant change / visits | Wake app on movement; CLMonitor replaces region monitoring [A10, A11]. | Low-power "drive may have started" wake. |
| CMAltimeter | `relativeAltitude` (m since first event) and `pressure` (kPa) [A8]; absolute altitude has availability check [A7]. **No historical query** — data only while updates run. | Floor estimation only works if altimeter updates were running during the descent. P1 experimental, explicitly labeled. |
| WidgetKit | Widgets are not continuously active; reloads are budgeted per 24 h; `reloadTimelines` is a request [A13, A14]. | Widget shows *last saved* session; we call reload on save only and never promise live updates. |

**Minimum OS decision:** iOS 17.0 (CLLocationUpdate/CLMonitor, SwiftData, interactive widgets, App Intents). Documented in DECISIONS.md D-004.

## 2. Papers

### R1 VeLoc (SenSys 2014 poster) / R4 VeLoc (Sensors 2018)
- **Authors:** Zhao, Gao, Zhu, Ye, Ye, Wang, Bian, Luo, Zhang (2014); Gao, He, Li (2018).
- **Method:** smartphone accelerometer + gyroscope only; pose estimation; landmarks (speed bumps, turns, slopes); Bayesian/particle filtering against a garage **floor map**.
- **Environment:** three underground lots (poster gives sizes such as 250 m × 90 m).
- **Reported accuracy:** poster states vehicle located within 10 m.
- **Participants/samples:** not stated in the abstract text reviewed.
- **Infrastructure required:** a floor map of each garage with landmark positions.
- **Limitations:** needs per-garage maps; China-campus lots; small sample.
- **Relevance:** supports P1 vehicle dead-reckoning + map matching **only for garages we have maps for**. Not usable at launch for unmapped Israeli garages.

### R2 VeTrack (SenSys 2015) / R3 TMC 2017
- **Authors:** Zhao, Ye, Gao, Ye, Wang, Luo.
- **Method:** inertial "shadow" trajectory tracing robust to arbitrary phone pose; probabilistic framework constrained by garage map + robust landmark detection.
- **Reported accuracy:** 2–4 parking spaces error at the 80th percentile; ~10° pose error.
- **Environment:** multiple parking structures, multiple vehicles and drivers (exact counts not in abstract reviewed).
- **Infrastructure:** garage map; no RF infrastructure.
- **Limitation:** user starts app before entering garage (per paper's usage description); map required.
- **Relevance:** sets a realistic ceiling: even with a map, *2–4 spaces* at P80 → we must **never** infer a spot number from inertial data. Spot comes from OCR, user, or authorized LPR only.

### R5 B-Loc (MASS 2014 / WCMC 2016)
- **Authors:** Ye, Gu, Tao, Lu (Nanjing Univ.).
- **Method:** crowdsourced barometer fingerprint map per floor; no Wi-Fi, no war-driving.
- **Reported accuracy:** >98% in a 10-floor building field study.
- **Infrastructure:** crowdsourced per-building pressure map.
- **Limitations:** office building, not garages with ramps; needs crowd data per building.
- **Relevance:** motivates P1 "garage-specific learning" from user-confirmed floors.

### R6 "Barometric Phone Sensors – More Hype Than Hope!" (HotMobile 2014)
- **Environment:** 3 devices, 7 buildings, Singapore.
- **Findings:** absolute readings differ across phones by more than a floor; sensor drift exists; **relative** pressure changes are usable; stairs/escalator/elevator distinguishable by rate.
- **Relevance:** we use **relative** altitude from a reference taken at garage entry, never absolute pressure to name a floor.

### R8 Fetzer et al. (Sensors 2022)
- Identically constructed devices produce different absolute readings; method detects floor *changes* given known ceiling height.
- **Relevance:** reinforces "relative displacement ≠ verified absolute floor" (spec §11).

### R9 Multiple barometers (Sensors 2015)
- Notes that floor determination requires height accuracy better than ~3 m and that many methods assume known floor heights.
- **Relevance:** we require per-garage floor heights or calibration before asserting a floor label.

### R7 BarFi, R10 crowdsourcing
- Crowdsourced barometer + Wi-Fi improves floor accuracy (BarFi reports 96.3% with 12% barometer-equipped phones).
- **Relevance:** P2 crowdsourced mapping; requires privacy review (location is Data of Special Sensitivity, L2).

## 3. Techniques considered

| Technique | Use in ParkTrace | Status |
|---|---|---|
| Rule-based HMM-like state machine with debouncing | Parking session lifecycle | **P0, implemented** |
| Evidence fusion with source-priority + contradiction detection | Field-level estimates | **P0, implemented** |
| Signage OCR (Apple Vision) + deterministic parser | Floor/zone/spot | **P0, implemented** (parser tested on Linux; Vision wrapper untested) |
| Relative barometric floor estimation with drift compensation | Floor | **P1, implemented as experimental**, labeled estimated |
| Pedestrian dead reckoning (steps + heading) | Level B guidance | P1 — interface + reverse-route math implemented, not field-validated |
| Particle filter / map matching (VeLoc/VeTrack) | Vehicle trajectory | P1/P2 — **not implemented**; requires garage maps |
| Wi-Fi/BLE/LTE fingerprinting | — | Not used: iOS restricts Wi-Fi scanning; garages often lack coverage (R4 notes poor Wi-Fi in lots) |
| Magnetometer fingerprinting | — | P2 research only |
| Visual localization | — | P2; privacy cost of continuous camera |
| A* on verified indoor graph | Level A navigation | **P0 engine implemented**; no verified Israeli garage maps exist yet → Level A unused in practice |

## 4. Technical blockers identified

1. No third-party car-disconnect signal → zero-touch depends on CarPlay Shortcut or motion heuristics.
2. No altimeter history → floor estimation needs the app running through the descent (background location session during drive).
3. No public Israeli indoor garage maps → Level A navigation has no data.
4. No public exact-space vehicle APIs → exact spot only via OCR, user, or future authorized operator integration.
5. iOS build cannot be executed in this Linux workspace.
