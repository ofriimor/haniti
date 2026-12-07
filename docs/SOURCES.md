# Sources

All sources retrieved **2026-12-07** unless noted. "Verified" in other docs means: confirmed against the source listed here on that date. Anything not listed here is marked *unverified* where it is used.

## Apple platform (official documentation)

| ID | Source | URL |
|---|---|---|
| A1 | Apple Support — Find your parked car in Maps (HT 101587) | https://support.apple.com/en-il/101587 |
| A2 | iPhone User Guide — Find your car (notes on frequent-location exclusion) | https://support.apple.com/bn-in/guide/iphone/ipha13ef1c2e/15.0 |
| A3 | Shortcuts User Guide — Enable or disable a personal automation | https://support.apple.com/guide/shortcuts/apd602971e63/ios |
| A4 | Shortcuts User Guide — Intro to personal automation | https://support.apple.com/en-ca/guide/shortcuts/apd690170742/9.0/ios/26 |
| A5 | Core Motion — CMMotionActivity | https://developer.apple.com/documentation/coremotion/cmmotionactivity |
| A6 | Core Motion — CMMotionActivityManager (NSMotionUsageDescription) | https://developer.apple.com/documentation/coremotion/cmmotionactivitymanager |
| A7 | Core Motion — CMAltimeter | https://developer.apple.com/documentation/coremotion/cmaltimeter |
| A8 | Core Motion — CMAltitudeData (relativeAltitude, pressure in kPa) | https://developer.apple.com/documentation/coremotion/cmaltitudedata |
| A9 | Core Location — CLLocationUpdate / liveUpdates / isStationary | https://developer.apple.com/documentation/corelocation/cllocationupdate |
| A10 | Core Location overview (CLMonitor, CLBackgroundActivitySession) | https://developer.apple.com/documentation/corelocation |
| A11 | Accessing the device's location efficiently | https://developer.apple.com/documentation/xcode/accessing-the-device-s-location-efficiently |
| A12 | WWDC23 "Discover streamlined location updates" | https://developer.apple.com/videos/play/wwdc2023/10180 |
| A13 | WidgetKit — Keeping a widget up to date | https://developer.apple.com/documentation/widgetkit/keeping-a-widget-up-to-date |
| A14 | WidgetKit — TimelineProvider | https://developer.apple.com/documentation/widgetkit/timelineprovider |
| A15 | Apple Developer Forums thread 771915 — developer reports of low-confidence `automotive` | https://developer.apple.com/forums/thread/771915 (anecdotal, not documentation) |

## Competitors and providers

| ID | Source | URL |
|---|---|---|
| C1 | Google Maps Help — Find & save parking locations | https://support.google.com/maps/answer/7257797 |
| C2 | 9to5Google — automatic parking save on iOS, 48-hour retention | https://9to5google.com/?p=698196 |
| C3 | MacRumors (2025-12-10) — Google Maps auto-save iOS-only | https://www.macrumors.com/2025/12/10/google-maps-latest-automatic-driving-feature/ |
| C4 | TKH Security — Park Assist Park Finder | https://tkhsecurity.com/us/park-assist-parking-guidance-system-inx-standard-park-finder/ |
| C5 | Park Assist (TKH) — Find Your Car (kiosk/app/pay station, ≥3 plate chars) | https://www.parkassist.com/?p=28 |
| C6 | Park Assist iOS app listing | https://apps.apple.com/us/app/park-assist/id596545399 |
| C7 | Quercus — Information Kiosk / Find Your Vehicle | https://quercus-technologies.com/solutions/kiosk |
| C8 | Quercus — SC Indoor (per-space LPR) | https://quercus-technologies.com/products/sc-indoor |
| C9 | Quercus — Mobileye project with AFCON (665 SC Indoor sensors) | https://quercus-technologies.com/news/a-comprehensive-parking-solution-for-israeli-company-mobileye |
| C10 | Quercus — Amdocs Ra'anana, operated by AFCON | https://www.parking.net/parking-news/quercus-technologies/israeli-company-amdocs-installs-parking-guidance-system |
| C11 | ParkHelp — company profile (Bluetooth sensors for Find Your Car) | https://www.parking.net/parking-industry/parkhelp |
| C12 | ParkHelp & Innova — camera PGS, 99.7% claimed detection accuracy | https://www.parking-net.com/parking-news/innova-systems-group-and-parkhelp/provide-camera-based-pgs-with-99-7-accuracy |
| C13 | Carrow — Google Play listing | https://play.google.com/store/apps/details?id=fr.carrow.app |
| C14 | Parkopedia — Parking Data | https://business.parkopedia.com/data |
| C15 | Datarade — Parkopedia pricing not published | https://datarade.ai/data-providers/parkopedia/profile |
| C16 | Cello (formerly Cellopark) — App Store IL | https://apps.apple.com/il/app/cello-formerly-cellopark/id499993633 |
| C17 | Pango — App Store | https://apps.apple.com/app/id434818173 |
| C18 | "Where's My Car??" — App Store listing (barometer floor estimate claim) | https://apps.apple.com/ms/app/id6755907889 |
| C19 | "Parking Spot - Find My Car" — App Store (Shortcut-based automation) | https://apps.apple.com/app/id6739258414 |
| C20 | Carvia — App Store (automatic detection, requires Always location) | https://apps.apple.com/app/id6763328150 |
| C21 | AFCON airport parking presentation 2025 (TIBA) | https://airportaar.ro/wp-content/uploads/2025/05/15-Shay-Rozenlblat-Afcon-parking-presentation-2025-airport-1.pdf |
| C22 | TomTom Parking Availability API (10-minute refresh) | https://developer.tomtom.com/parking-availability-api/documentation/product-information/introduction |

## Israeli public data

| ID | Source | URL |
|---|---|---|
| D1 | Tel Aviv GIS layer 970 — Ahuzot HaHof lots (schema JSON) | https://gisn.tel-aviv.gov.il/ArcGIS/rest/services/IView2/MapServer/970?f=json |
| D2 | Tel Aviv GIS layer 556 — public parking lots | https://gisn.tel-aviv.gov.il/ArcGIS/rest/services/IView2/MapServer/556?f=json |
| D3 | Tel Aviv GIS layer 555 — private parking lots | https://gisn.tel-aviv.gov.il/ArcGIS/rest/services/IView2/MapServer/555?f=json |
| D4 | Layer 970 sample query (wkid 2039, exceededTransferLimit) | https://gisn.tel-aviv.gov.il/ArcGIS/rest/services/IView2/MapServer/970/query?where=1%3D1&outFields=*&resultRecordCount=3&f=json |
| D5 | TLV OpenData portal — FAQ / Terms of use ("AS IS") | https://opendatasource.tel-aviv.gov.il/en/Pages/faq.aspx |
| D6 | Tel Aviv municipal open-data procedure 911 (2023) | https://www.tel-aviv.gov.il/Transparency/DocLib12/ (PDF "חשיפת מידע לציבור ממאגרי מידע עירוניים") |
| D7 | OSM community thread quoting Tel Aviv attribution clause | https://community-cdn.openstreetmap.org/t/new-gov-data-source/61963/6 |

## Research papers

| ID | Citation | DOI / URL |
|---|---|---|
| R1 | Zhao, Gao, Zhu, Ye, Ye, Wang, Bian, Luo, Zhang. *VeLoc: Finding Your Car in the Parking Lot* (poster). ACM SenSys 2014, pp. 346–347 | https://people.csail.mit.edu/mingmin/papers/veloc-poster.pdf |
| R2 | Zhao, Ye, Gao, Ye, Wang, Luo. *VeTrack: Real Time Vehicle Tracking in Uninstrumented Indoor Environments*. ACM SenSys 2015 | https://www.cis.upenn.edu/~mingminz/papers/vetrack-paper.pdf |
| R3 | Gao, Zhao, Ye, Ye, Wang, Luo. *Smartphone-Based Real Time Vehicle Tracking in Indoor Parking Structures*. IEEE TMC, 2017 | 10.1109/TMC.2017.2684167 |
| R4 | Gao, He, Li. *VeLoc: Finding Your Car in Indoor Parking Structures*. Sensors 18(5):1403, 2018 | 10.3390/s18051403 |
| R5 | Ye, Gu, Tao, Lu. *B-Loc: Scalable Floor Localization Using Barometer on Smartphone*. IEEE MASS 2014; journal version WCMC 16(16):2557–2571, 2016 | 10.1002/wcm.2706 |
| R6 | Muralidharan, Khan, Misra, Balan, Agarwal. *Barometric Phone Sensors – More Hype Than Hope!* HotMobile 2014 | https://microsoft.com/en-us/research/wp-content/uploads/2016/02/hotmobile14b.pdf |
| R7 | Shen et al. *BarFi: Barometer-aided Wi-Fi floor localization using crowdsourcing*. IEEE MASS 2015 | https://experts.umn.edu/en/publications/barfi-barometer-aided-wi-fi-floor-localization-using-crowdsourcin/ |
| R8 | Fetzer, Ebner, Deinzer, Grzegorzek. *Using Barometer for Floor Assignation within Statistical Indoor Localization*. Sensors 23(1):80, 2022 | 10.3390/s23010080 |
| R9 | Using Multiple Barometers to Detect the Floor Location of Smart Phones. Sensors 15(4):7857, 2015 | https://mdpi.com/1424-8220/15/4/7857 |
| R10 | Ye, Gu, Tao, Lu. *Infrastructure-Free Floor Localization Through Crowdsourcing*. JCST 30(6), 2015 | 10.1007/s11390-015-1597-z |

## Israeli privacy law

| ID | Source | URL |
|---|---|---|
| L1 | Library of Congress Global Legal Monitor — Amendment 13 in effect 2025-08-14 | https://www.loc.gov/item/global-legal-monitor/2025-11-17/israel-amendment-to-privacy-protection-law-goes-into-effect/ |
| L2 | Baker McKenzie — Israel key definitions (location data as Data of Special Sensitivity) | https://resourcehub.bakermckenzie.com/en/resources/global-data-and-cyber-handbook/emea/israel/topics/key-definitions |
| L3 | Pearl Cohen — Amendment 13 summary (100,000-person reporting threshold) | https://www.pearlcohen.com/?p=15538 |
| L4 | DLA Piper — Data Protection in Israel | https://www.dlapiperdataprotection.com/?c=IL |

## Not found / not verified

The following were requested but **could not be verified** during research; they are listed so nobody mistakes silence for a finding:

- **ParkShot, ParkOn, My Car Here** — no App Store or Play listing with these exact names was found in the searches performed. Similar photo-reminder apps exist (see COMPETITOR_MATRIX).
- **Parkapp (Israel)** — no official site or API documentation found.
- **YSB Group** — no parking API or developer documentation found. (A "SpotPark" app by Y.S. Jakobi Brothers exists for corporate lots; relationship to "YSB Group" is unconfirmed.)
- **Azrieli Group** — no public parking data API found; Azrieli malls appear as payment partners in Cello's listing only.
- **Ahuzot HaHof** — no direct public API found; its lot statuses are published via Tel Aviv GIS layer 970.
