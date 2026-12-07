# Market Research

Status: **desk research only, retrieved 2026-12-07.** No interviews, surveys or usage data have been collected. No TAM/SAM/SOM is stated because none could be evidenced.

## 1. Problem

Drivers lose their car most often where GPS is weakest: underground and multi-storey garages (malls, hospitals, airports, office towers). Israel's urban garages are typically underground with signed levels (‎-1, -2, -3 / קומה מינוס 2) and lettered/colored zones.

Evidence quality on prevalence is weak. The only figure found is a vendor-cited 2014 Insurance.com survey (52% of parkers had forgotten where they parked) quoted by TKH Security [C4]. It is old, US-based and vendor-selected; treat it as motivation, not evidence.

## 2. What already exists (summary — full detail in COMPETITOR_MATRIX.md)

1. **Free, built-in, zero-touch outdoor solutions.** Apple Maps drops a parked-car marker on car Bluetooth/CarPlay disconnect [A1]. Google Maps on iOS saves parking automatically (Bluetooth/CarPlay/USB or motion) since late 2025 [C1–C3]. Neither records floor, zone or spot. This sets the baseline: ParkTrace must beat *free and automatic* on the indoor part, or it has no reason to exist.
2. **Manual photo/note apps.** Many small iOS apps save a photo and a typed floor. They solve the indoor case only if the user remembers to act.
3. **Facility-side exact-space systems.** Park Assist (TKH) and Quercus provide per-space LPR "Find Your Car", but only inside equipped garages and through kiosks or facility apps [C4–C10]. In Israel, AFCON integrates Quercus systems (Mobileye, Amdocs Ra'anana) [C9, C10].
4. **Israeli payment apps.** Pango and Cello dominate parking payment; Cello advertises a "Where did I park?" reminder [C16]. No floor/spot capability was documented.

## 3. Gap

No verified product combines (a) zero-touch capture, (b) floor/zone/spot from signage OCR, (c) honest per-field confidence, and (d) optional operator exact-space data, in Hebrew-first RTL.

This gap is a hypothesis about *product fit*, not proof of demand.

## 4. Customer segments (hypotheses to validate)

| Segment | Hypothesized pain | How to validate |
|---|---|---|
| Frequent mall/hospital/airport drivers (B2C) | Forgetting level/zone in large underground garages | Pilot time-to-locate vs. Apple Maps baseline (EVALUATION_PLAN) |
| Hospital visitors | Stress + large garages, repeat visits | Interviews with hospital parking managers |
| Garage operators (B2B2C) | "Lost car" staff time, complaints | Interview operators; ask for incident counts |
| Payment apps (Pango/Cello) | Want sticky features | Partnership discovery — **no commitments exist** |

See `BUSINESS_VALIDATION.md` for the interview plan and kill criteria.

## 5. Pricing landscape (verified only)

Apple Maps and Google Maps: free. Consumer utilities: free to ~$6.99 one-time [C19, SOURCES]. Parkopedia does not publish pricing [C15]. TKH/Quercus pricing: not public.

ParkTrace principle #11 (no mandatory subscription for basic MVP) is therefore also a competitive necessity.
