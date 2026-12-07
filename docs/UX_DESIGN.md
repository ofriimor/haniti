# UX & Design System

**Tone:** calm, minimal, Hebrew-first. The current parking screen is the app.

| Token | Light | Dark |
|---|---|---|
| Primary | #203B2D | #9CCFB3 |
| Secondary | #438566 | #6FB08F |
| Background | #F7F7F2 | #111613 |
| Surface | #FFFFFF | #1B221E |
| Text | #17231C | #EEF2EF |
| Muted | #7A857E (iOS) / #5F6A63 (web, for AA contrast on white) | #A3ADA6 |
| Warning | #8A5A00 | #F0C060 |

Rounded 20 pt cards, large rounded numerals for floor/zone, native controls, subtle motion only.

**Honesty patterns:** every field shows a status chip (מאומת / נקרא מהשלט / הערכה / לא ידוע / מקורות סותרים) and a one-line source explanation. Unknown is written out ("לא ידוע"), never blank or guessed. Codes like `-2`, `C124` are forced LTR inside RTL layout.

**Screens:** 1 Onboarding (4 steps, skippable) · 2 Current parking (root) · 3 Return guidance (map + walking directions outdoors; landmarks indoors; explicit "no fake routes" note) · 4 Photo capture → OCR → editable fields · 5 History · 6 Settings (vehicles, privacy, permissions, Shortcut guide) · 7 Diagnostics (testers).

**States covered:** empty, offline (all local), permission-denied (explains what still works), low-confidence/estimated, conflicting sources, GPS-lost caveat, loading/error.

**Notifications:** none when confident; at most one, passive, per session when details are missing (exact spec copy).

**Accessibility (to verify on device):** VoiceOver combined field labels, Dynamic Type, 44-pt targets, contrast ≥ 4.5:1.

## Web app visual system (2026-12-07)
Apple-ecosystem grammar: large title, grouped background (#F2F2F7 / #000), inset rounded sections, system-style tint, iOS switches, sheets with grabber, top capsule toast with blur material. Font: Assistant (self-hosted via `@fontsource-variable/assistant`; no external font CDN, CSP unchanged). All colours are tokens at the top of `apps/admin/app/app.css` so a brand palette can be swapped in one place.
Floor quick-pick chips (‎-4…2) let the user set the floor with one tap, no photo. Values from the chips are `verified / source=user`; chips hide when OCR supplied the floor (the tile is still editable).
