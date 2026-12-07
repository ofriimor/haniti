# Business Validation Plan

No TAM/SAM/SOM, revenue projections or partnerships are claimed. This is a plan to *earn* evidence.

## Hypotheses
| ID | Hypothesis | Evidence that would confirm | Kill / pivot signal |
|---|---|---|---|
| H1 | Drivers in large Israeli garages lose meaningful time finding their car | ≥30 % of intercepted mall/hospital drivers report a search >5 min in the last 3 months | <10 % |
| H2 | Free built-ins (Apple/Google Maps) don't solve the indoor part | In pilot, baseline floor capture ≈ 0 and median search time materially above ParkTrace | Parity with built-ins |
| H3 | One photo prompt is acceptable | ≥50 % photo completion when prompted, ≤10 % notification disable | Most users disable prompts |
| H4 | Operators value fewer "lost car" incidents | Operators can quote incident counts/staff time and agree to a pilot | No measurable incident data |
| H5 | Payment apps (Pango/Cello) would integrate a floor/spot layer | Product leads agree to a discovery call and data-sharing NDA | No interest |

## B2C / B2B2C options
- **B2C free core** (required by principle #11) + optional paid extras (multi-vehicle family sharing, long-term airport parking reminders). Willingness to pay: unknown — measure with fake-door tests in the pilot build (clearly labelled).
- **B2B2C**: SDK or white-label for payment apps / mall apps; operator integration fee where LPR data exists.
- **B2B**: anonymised, aggregated "search time" analytics for operators — only with privacy review and k-anonymity.

## Customer discovery (next 8 weeks)
1. 30 driver intercept interviews at 3 malls + 1 hospital (Hebrew script, no recording of plates/locations).
2. 8 operator interviews: Ahuzot HaHof, mall management (e.g., Azrieli/Melisron/Big), hospital facilities, AFCON as integrator.
3. 2 payment-app conversations (Pango, Cello).
Record: pain frequency, current workaround, incident data, procurement path (tender? IT security review?), integration cost tolerance, privacy concerns.

## Known barriers
Operator procurement cycles and security reviews; data-controller questions for LPR (PRIVACY.md ⚖️3); hardware-dependent exact-space data exists only where Park Assist/Quercus-type systems are installed.
