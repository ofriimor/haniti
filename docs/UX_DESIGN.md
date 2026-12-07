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

### Brand update (2026-12-07, evening)
Typography taken from real Israeli garage signage (user-supplied reference sign "B2 / מעליות Lifts / יציאה לרחוב Exit"). The exact commercial face was not identified; the closest free (OFL) matches were chosen by rendering candidates side by side on the sign colours:
- **Rubik** (variable) for all Hebrew UI: wide, geometric, rounded corners, closest to the sign's Hebrew among Hebrew-capable free fonts tested (Secular One, Fredoka, Varela Round, Heebo).
- **Orbitron 800/900** for floor / zone / spot codes, distance and floor chips: the heavy extended "B2" look. (Michroma matched the thin "Lifts / Exit" best but has a single light weight.)
Palette: Ivory Buff #EBD3A2, English Red #D96629, Black #111314. Red is a fill colour and always carries black text (5.2:1, as on real signs; white on red is only 3.6:1). Red as text uses #A8481A on ivory (5.4:1) / #EE8A52 on black. The floor tile renders as a miniature red sign plate. Supersedes the Assistant font and blue tint from earlier the same day.

### Typeface update (2026-12-07, late)
User asked for a face like **Telem FL** (heavy, wide, squared Hebrew + wide grotesque Latin). No open-licensed copy was found, so it is not bundled. Closest free (OFL) match after a side-by-side render on the specimen colours: **Rubik 800** for Hebrew headings (Rubik variable for body) and **Unbounded 700/800** for Latin and codes (floor / zone / spot, distance, chips, icon). Replaces Orbitron. To use Telem itself: buy a webfont licence, add the .woff2 files under `apps/admin/public/fonts/`, and point `--font` / `--font-sign` at it.

### Final pass (2026-12-07, night) — supersedes the typeface notes above
- Font: **Assistant** only (self-hosted, `@fontsource-variable/assistant`). Rubik / Orbitron / Unbounded removed at the user's request.
- Palette, four colours, each with one job: Ivory Buff #EBD3A2 (light ground; text in dark mode), English Red #D96629 (actions, floor tile, logo pin; always black text on it), Black #111314 (text; dark ground), Sage #A2B0AD (secondary buttons, floor chips, status chips; black text 8.3:1).
- Logo: wordmark "חנית" with a red map pin as the final yod (`components/Logo.tsx`). Replaces the text title and the "P" tile. Home-screen icon = the pin on Ivory Buff.
- Less text: no history list (user request), no footer, short status chips (מהשלט / אושר / לבדוק; nothing when unknown), floor chips only while the floor is unknown. "Delete all data" moved to Settings (two taps). "From gallery" moved into the scanner.
- iPhone: safe-area insets on all sides, no double-tap zoom on buttons, no text-size inflation, no overscroll bounce on the page.
