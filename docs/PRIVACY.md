# Privacy Design

*Not legal advice. Implementing controls is not the same as being compliant (spec §19). Items marked ⚖️ require an Israeli privacy lawyer.*

## Legal context (researched 2026-12-07)
- Israel's Privacy Protection Law Amendment 13 took effect on 14 Aug 2025 [L1].
- Location data falls within "Data of Special Sensitivity" in the amended law's definitions [L2].
- Per a law-firm summary, databases holding highly sensitive information on more than 100,000 people must be reported to the Privacy Protection Authority [L3].

## Design decisions
| Area | Decision |
|---|---|
| Default storage | On device only (SwiftData, App Group, iOS data protection). No account. |
| Photos | Never uploaded. Stored with `.completeFileProtection`. Deletable per session and in bulk. |
| Server sync | Off by default; explicit toggle + `consent_records` row (`purpose=sync`). |
| Collected server-side when sync is on | Session time, coarse status, lat/lon + accuracy, field observations (floor/zone/spot text). No raw sensor streams, no photos, no plates. |
| Vehicle plate | Not needed for any MVP feature. If an operator integration requires it: keyed HMAC only, never plaintext, never searchable. |
| Logs | Coordinates, plates, tokens, addresses redacted; route templates only. |
| Analytics | Aggregates only (`/admin/sessions/aggregate`, k≥5). No location histories for analytics. |
| Retention | Sessions 90 d (unless active), observations 30 d, audit 365 d; device-side retention helper (`DataDeletion.applyRetention`). |
| Deletion | In-app "Delete all data" (local) + `DELETE /v1/account` (server) revokes the token. |
| Lock screen | Widget hides floor/spot by default. |
| Permissions | Progressive; app remains useful with every permission denied (manual save, photo, Shortcut). |
| Ground truth | Tester-only, separate consent purpose `ground_truth`. |

## ⚖️ Questions for counsel
1. Does an opt-in, user-initiated parking-location backup make ParkTrace a "database owner/controller" requiring registration or a DPO at expected scale? What thresholds apply?
2. Is explicit consent at the sync toggle sufficient for Data of Special Sensitivity, and what wording/record is required?
3. For operator LPR integrations: who is controller vs. holder (processor)? Required contract clauses? Can an operator disclose a car's space to an app user who proves ownership — and what proof is adequate?
4. Are Tel Aviv GIS layer terms equivalent to the TLV open-data portal licence (attribution, redistribution)?
5. Cross-border transfer: is hosting outside Israel (e.g., EU region) permitted for this data, and under which conditions?
6. Data-subject rights response timelines and logging obligations under Amendment 13.
7. Breach-notification obligations and timelines.
8. Store-listing privacy labels vs. actual data flows (App Store privacy manifest drafted in `apps/ios/ParkTrace/Resources/PrivacyInfo.xcprivacy`).
