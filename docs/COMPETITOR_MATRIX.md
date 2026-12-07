# Competitor Matrix

Retrieved 2026-12-07. Source IDs refer to `SOURCES.md`.

**Legend.** ✅ verified in an official/primary source · 📣 vendor marketing claim only · ❓ not documented / unknown · ❌ verified absent.
No market share, downloads, revenue or user counts are reported here because none were verified.

## Consumer apps

| Product | Audience / platforms | Auto parking detection | Underground / floor | Spot | Indoor nav | Hardware | Pricing | User interaction | Public accuracy | Verified limitations | Src |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **Apple Maps – Parked Car** | iPhone 6+ / iOS 10+ users | ✅ Drops marker on car Bluetooth or CarPlay disconnect + exit | ❌ No floor field; user can add note/photo | ❌ | ❌ | Car Bluetooth or CarPlay required | Free (built-in) | Zero-touch when car link exists | ❓ none published | ✅ Not marked at frequently-parked places (home/work); needs Significant Locations on | A1, A2 |
| **Google Maps – Saved parking** | iOS & Android | ✅ iOS: auto-save via Bluetooth/CarPlay/USB or motion; Android: manual (per press, Dec 2025) | ❌ Free-text notes only | ❌ | ❌ | Optional car connection | Free | Zero-touch on iOS; Always location needed | ❓ | ✅ Saved for 48 h or until next drive (C2) | C1, C2, C3 |
| **Carrow** | Android (Play) | ✅ via car Bluetooth disconnect (optional) | ❓ | ❌ | ❌ (walking directions to GPS point) | Car Bluetooth optional | ❓ | One tap or Bluetooth-auto | ❓ | GPS/network only | C13 |
| **"Where's My Car??"** | iOS | 📣 "may have just parked" prompt, single-tap confirm | 📣 barometer floor estimate, learns from corrections | ❌ | ❌ | None | Free + one-time Pro | 1 tap | ❓ | Requires confirmation tap | C18 |
| **Parking Spot – Find My Car** | iOS, $1.99 | ✅ only through user-built Shortcut on CarPlay/Bluetooth disconnect | ❌ notes | ❌ | ❌ | CarPlay/Bluetooth | $1.99 | Shortcut setup once | ❓ | Depends on Shortcuts automation | C19 |
| **Carvia** | iOS 18+ | 📣 detects drive end; "Indoor & Garage Assist" uses last reliable location + heading | ❓ | ❌ | ❌ | None | Free | Zero-touch claimed | ❓ | Requires Always location | C20 |
| Photo-reminder apps (Parking Camera, ParkHere, overthere, carrem, SpotSave, etc.) | iOS | ❌ manual | Manual floor entry / photo | Photo only | ❌ | None | Free / IAP | 2–3 taps | n/a | Manual capture only | SOURCES "Consumer" searches |
| **ParkShot / ParkOn / My Car Here** | — | — | — | — | — | — | — | — | — | **Not found** — see SOURCES "Not found" | — |

## Facility-side (B2B) systems with "Find Your Car"

| Product | Audience | Mechanism | Floor / spot | Indoor nav | Hardware | Integration | Public accuracy | Verified limitations | Src |
|---|---|---|---|---|---|---|---|---|---|
| **TKH Security – Park Assist / Park Finder** | Garage operators, airports, campuses | ✅ Per-space camera sensors (M5 covers up to 6 spaces) + integrated LPR; driver enters ≥3 plate characters at kiosk / app / pay station | ✅ Space-level where installed | 📣 wayfinding signage; app map | Ceiling cameras per space group | INX platform; Park Assist app is facility-specific | 📣 36–63% park-search-time reduction (Brisbane study, vendor-run) — about *finding a space*, not finding the car | ✅ App works only at Park Assist-equipped sites (C6); ✅ app review notes no "I parked" function | C4, C5, C6 |
| **Quercus – SC Indoor + BirdWatch + Kiosk** | Garage operators | ✅ LPR at each parking space; kiosk "Find Your Vehicle" by plate | ✅ Space + map | Kiosk map | Per-space LPR units | BirdWatch, third-party integration stated | ❓ | Only where installed; sold through integrators (AFCON in Israel) | C7, C8, C9, C10 |
| **ParkHelp** | Garage operators | 📣 Camera PGS + Bluetooth sensors for Find Your Car | 📣 | ❓ | Sensors / cameras | ParkManager | 📣 99.7% **occupancy-detection** accuracy (partner claim) — not a car-finding metric | Only where installed | C11, C12 |
| **Parkopedia** | Automakers, navigation | Parking *facility* data, occupancy predictions | ❌ no vehicle location | ❌ | None | Commercial feed/API | ❓ | ✅ pricing not published (C15) | C14, C15 |

## Israeli apps

| Product | What it is | Find-my-car feature | Floor/spot | Src |
|---|---|---|---|---|
| **Pango** | Payment for blue-white street parking, car parks (gate reads plate), tolls, transit | ❓ not documented in listing reviewed | ❓ | C17 |
| **Cello (Cellopark)** | Payment app; lots incl. Ahuzot HaHof, Azrieli, Melisron listed as payment partners | 📣 "Where did I park?" reminder + navigate back | ❓ not described | C16 |
| **SpotPark (Y.S. Jakobi Brothers)** | Corporate lot booking | ❌ | ❌ | SOURCES "Not found" note |

## Key distinction (do not conflate)

- **Entrance LPR** (Pango/Cello gate payment, AFCON/TIBA Fast Park) knows a car *entered the facility*. It does **not** know where inside.
- **Per-space LPR / camera** (Park Assist, Quercus SC Indoor) knows the *space*. Only these can support exact-space retrieval, and only through an authorized operator integration.
- **Occupancy data** (Tel Aviv layer 970, Parkopedia, TomTom) knows *how full* a facility is. It never identifies a vehicle.
