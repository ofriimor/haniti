// TypeScript port of backend/app/localization/ocr_parser.py (Israeli parking-sign parser).
// Pinned by packages/contracts/test_vectors/ocr_cases.json — run `npm run test:parser`.
// Deterministic: ambiguous tokens become low-confidence candidates, never facts.
// Licence-plate shaped strings are rejected so a neighbouring car's plate never becomes a spot.

export type FloorValue = { label: string; level: number | null };
export type Candidate = { field: string; value: string | FloorValue; confidence: number; raw: string; rule: string };
export type OcrLine = { text: string; confidence: number };
export type Parsed = {
  floor: Candidate[]; zone: Candidate[]; spot: Candidate[]; colour: Candidate[];
  elevator: Candidate[]; landmarks: Candidate[];
  rejected: { text: string; reason: string }[]; conflicts: string[];
};

const FLOOR_WORDS = ["קומה", "קומת", "מפלס", "floor", "level"];
const MINUS_WORDS = ["מינוס", "minus"];
const ZONE_WORDS = ["אזור", "איזור", "zone", "area", "section"];
const SPOT_WORDS = ["חניה", "חנייה", "מקום", "spot", "space", "bay"];
const ELEVATOR_WORDS = ["מעלית", "מעליות", "elevator", "elevators", "lift", "lifts"];
const STAIRS_WORDS = ["מדרגות", "חדר מדרגות", "stairs", "staircase"];
const EXIT_WORDS = ["יציאה", "exit"];
export const COLOURS: Record<string, string> = {
  "כחול": "blue", "אדום": "red", "ירוק": "green", "צהוב": "yellow", "כתום": "orange", "סגול": "purple",
  "ורוד": "pink", "לבן": "white", "שחור": "black", "אפור": "gray", "תכלת": "light_blue", "חום": "brown",
  "טורקיז": "turquoise", blue: "blue", red: "red", green: "green", yellow: "yellow", orange: "orange",
  purple: "purple", pink: "pink", white: "white", black: "black", gray: "gray", grey: "gray", brown: "brown",
  turquoise: "turquoise",
};
const PLATES = [/^\d{2}[-\s.]?\d{3}[-\s.]?\d{2}$/, /^\d{3}[-\s.]?\d{2}[-\s.]?\d{3}$/];

const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const alt = (w: string[]) => w.map((x) => esc(x.toUpperCase())).join("|");
const H = "א-ת";
const FW = alt(FLOOR_WORDS), MW = alt(MINUS_WORDS), ZW = alt(ZONE_WORDS), SW = alt(SPOT_WORDS), EW = alt(ELEVATOR_WORDS);

const re = (s: string) => new RegExp(s, "gu");
const P = {
  floorWordMinus: re(`(?:${FW})\\s*(?:${MW})\\s*(\\d{1,2})(?!\\d)`),
  floorWordSigned: re(`(?:${FW})\\s*(-)?(\\d{1,2}(?:[.,]5)?)(-)?(?![\\d.,])`),
  floorReversed: re(`(?<![\\p{L}\\p{N}_.,])(-)?(\\d{1,2}(?:[.,]5)?)(-)?\\s*(?:${FW})`),
  minusWord: re(`(?:^|\\s)(?:${MW})\\s*(\\d{1,2})(?!\\d)`),
  basement: re(`(?<![A-Z0-9])([B])\\s?-?\\s?(\\d)(?!\\d)`),
  labelFloor: re(`(?<![A-Z0-9])([PL])\\s?(-)?\\s?(\\d)(?!\\d)`),
  bareSigned: /^(-)\s?(\d{1,2})$|^(\d{1,2})\s?(-)$/u,
  zoneWord: re(`(?:${ZW})\\s*([A-Z]|[${H}])(?![A-Z${H}0-9])`),
  zoneColour: new RegExp(`(?:${ZW})\\s*([${H}A-Z]{3,})`, "u"),
  spotWord: re(`(?:${SW})\\s*(?:מס['׳]?|NO\\.?|#)?\\s*([A-Z]?-?\\d{1,4})(?!\\d)`),
  letterNumber: re(`(?<![A-Z0-9])([A-Z])-?(\\d{2,4})(?!\\d)`),
  bareNumber: /^(\d{2,4})$/u,
  singleLetter: /^([A-Z])$/u,
  elevator: re(`(?:${EW})(?:\\s*([A-Z0-9${H}]{1,2}))?(?![A-Z${H}])`),
  longDigits: re(`\\d[\\d\\-\\s.]{5,}\\d`),
  sevenEight: re(`(?<![\\p{L}\\p{N}])\\d{7,8}(?![\\p{L}\\p{N}])`),
  hebrew: /[֐-׿]/u,
};

export function normalise(text: string): string {
  return text.normalize("NFKC")
    .replace(/[‎‏‪-‮⁦-⁩]/g, "")
    .replace(/[−–—‐‑־]/g, "-")
    .replace(/\s+/g, " ").trim().toUpperCase();
}

const round3 = (x: number) => Math.round(x * 1000) / 1000;
type Span = [number, number];
const overlaps = (a: Span, spans: Span[]) => spans.some(([c, d]) => a[0] < d && c < a[1]);
const span = (m: RegExpExecArray): Span => [m.index, m.index + m[0].length];

function signed(num: string, negative: boolean): FloorValue {
  const n = num.replace(",", ".");
  if (n.includes(".")) return { label: `${negative ? "-" : ""}${Number(n)}`, level: null };
  const i = parseInt(n, 10);
  return negative ? { label: `-${i}`, level: -i } : { label: `${i}`, level: i };
}

const FINALS: Record<string, string> = { "ך": "כ", "ם": "מ", "ן": "נ", "ף": "פ", "ץ": "צ" };
const unfinal = (w: string) => w.replace(/[ךםןףץ]/g, (c) => FINALS[c]);
const HEB_LEX = new Set([...FLOOR_WORDS, ...MINUS_WORDS, ...ZONE_WORDS, ...SPOT_WORDS, ...ELEVATOR_WORDS, ...Object.keys(COLOURS)]
  .filter((w) => /[\u05D0-\u05EA]/.test(w)).map(unfinal));
/** OCR sometimes returns Hebrew in visual (reversed) order: flip a token only if its reverse is a known keyword. */
export function fixReversedHebrew(t: string): string {
  return t.replace(/[\u05D0-\u05EA]{2,}/g, (tok) => {
    if (HEB_LEX.has(unfinal(tok))) return tok;
    const rev = [...tok].reverse().join("");
    return HEB_LEX.has(unfinal(rev)) ? rev : tok;
  });
}

function isPlate(tok: string) { return PLATES.some((p) => p.test(tok.trim())); }

export function parseSignage(lines: OcrLine[], minConf = 0.4): Parsed {
  const out: Parsed = { floor: [], zone: [], spot: [], colour: [], elevator: [], landmarks: [], rejected: [], conflicts: [] };
  for (const line of lines) {
    if (line.confidence < minConf || !line.text.trim()) {
      if (line.text.trim()) out.rejected.push({ text: line.text, reason: "low_ocr_confidence" });
      continue;
    }
    let t = fixReversedHebrew(normalise(line.text));
    for (const m of [...t.matchAll(P.longDigits)].reverse()) {
      const tok = m[0];
      if ([...tok].filter((c) => /\d/.test(c)).length < 7) continue;
      out.rejected.push({ text: tok, reason: isPlate(tok) ? "licence_plate_format" : "long_number_not_a_spot" });
      t = t.slice(0, m.index!) + " " + t.slice(m.index! + tok.length);
    }
    for (const m of [...t.matchAll(P.sevenEight)].reverse()) {
      out.rejected.push({ text: m[0], reason: isPlate(m[0]) ? "licence_plate_format" : "long_number_not_a_spot" });
      t = t.slice(0, m.index!) + " " + t.slice(m.index! + m[0].length);
    }
    t = t.replace(/\s+/g, " ").trim();
    if (t) parseLine(t, line.confidence, out);
  }
  detectConflicts(out);
  return out;
}

function add(list: Candidate[], field: string, value: string | FloorValue, c: number, raw: string, rule: string) {
  list.push({ field, value, confidence: round3(c), raw, rule });
}

function each(rx: RegExp, t: string) { rx.lastIndex = 0; return [...t.matchAll(rx)] as RegExpExecArray[]; }

function parseLine(t: string, conf: number, out: Parsed) {
  const used: Span[] = [];
  const hasHebrew = P.hebrew.test(t);

  for (const m of each(P.floorWordMinus, t)) {
    const n = parseInt(m[1], 10);
    add(out.floor, "floor", { label: `-${n}`, level: -n }, conf * 0.98, m[0], "floor_word_minus"); used.push(span(m));
  }
  for (const m of each(P.floorWordSigned, t)) {
    if (overlaps(span(m), used)) continue;
    add(out.floor, "floor", signed(m[2], !!m[1] || (!!m[3] && hasHebrew)), conf * 0.95, m[0], "floor_word"); used.push(span(m));
  }
  for (const m of each(P.floorReversed, t)) {
    if (overlaps(span(m), used)) continue;
    add(out.floor, "floor", signed(m[2], !!(m[1] || m[3])), conf * 0.9, m[0], "floor_reversed_bidi"); used.push(span(m));
  }
  for (const m of each(P.minusWord, t)) {
    if (overlaps(span(m), used)) continue;
    const n = parseInt(m[1], 10);
    add(out.floor, "floor", { label: `-${n}`, level: -n }, conf * 0.85, m[0].trim(), "minus_word"); used.push(span(m));
  }
  for (const m of each(P.basement, t)) {
    if (overlaps(span(m), used)) continue;
    const n = parseInt(m[2], 10);
    add(out.floor, "floor", { label: `${m[1]}${n}`, level: -n }, conf * 0.9, m[0], "basement_prefix"); used.push(span(m));
  }
  for (const m of each(P.labelFloor, t)) {
    if (overlaps(span(m), used)) continue;
    const n = parseInt(m[3], 10);
    if (m[2]) add(out.floor, "floor", { label: `${m[1]}-${n}`, level: -n }, conf * 0.85, m[0], "label_prefix_signed");
    else add(out.floor, "floor", { label: `${m[1]}${n}`, level: null }, conf * 0.8, m[0], "label_prefix");
    used.push(span(m));
  }
  const bs = P.bareSigned.exec(t);
  if (bs && !overlaps([bs.index, bs.index + bs[0].length], used)) {
    const n = parseInt(bs[2] ?? bs[3], 10);
    add(out.floor, "floor", { label: `-${n}`, level: -n }, conf * 0.6, bs[0], "bare_signed_number");
    used.push([bs.index, bs.index + bs[0].length]);
  }
  for (const m of each(P.elevator, t)) {
    const whole = m[0].trim();
    add(out.elevator, "elevator", m[1] ? `${whole.split(" ")[0]} ${m[1]}` : whole, conf * 0.9, whole, "elevator_word");
    used.push(span(m));
  }
  for (const m of each(P.zoneWord, t)) {
    if (overlaps(span(m), used)) continue;
    add(out.zone, "zone", m[1], conf * 0.95, m[0], "zone_word"); used.push(span(m));
  }
  for (const [word, colour] of Object.entries(COLOURS)) {
    const rx = new RegExp(`(?<![${H}A-Z])${esc(word.toUpperCase())}(?![${H}A-Z])`, "gu");
    for (const m of each(rx, t)) {
      add(out.colour, "colour", colour, conf * 0.9, m[0], "colour_word");
      const zm = P.zoneColour.exec(t);
      if (zm && zm[0].includes(word.toUpperCase()) && !out.zone.some((c) => c.rule === "zone_colour")) {
        add(out.zone, "zone", colour, conf * 0.9, zm[0], "zone_colour");
        used.push([zm.index, zm.index + zm[0].length]);
      }
      used.push(span(m));
    }
  }
  for (const m of each(P.spotWord, t)) {
    if (overlaps(span(m), used)) continue;
    add(out.spot, "spot", m[1].replace("-", ""), conf * 0.95, m[0], "spot_word"); used.push(span(m));
  }
  for (const m of each(P.letterNumber, t)) {
    if (overlaps(span(m), used)) continue;
    add(out.spot, "spot", `${m[1]}${m[2]}`, conf * 0.8, m[0], "letter_number");
    add(out.zone, "zone", m[1], conf * 0.55, m[0], "implied_by_spot");
    used.push(span(m));
  }
  const bn = P.bareNumber.exec(t);
  if (bn && !overlaps([0, bn[0].length], used)) { add(out.spot, "spot", bn[1], conf * 0.5, bn[0], "bare_number"); used.push([0, bn[0].length]); }
  const sl = P.singleLetter.exec(t);
  if (sl && !overlaps([0, sl[0].length], used)) { add(out.zone, "zone", sl[1], conf * 0.7, sl[0], "single_letter"); used.push([0, sl[0].length]); }

  let rest = t;
  for (const [a, b] of [...used].sort((x, y) => y[0] - x[0])) rest = rest.slice(0, a) + " " + rest.slice(b);
  rest = rest.replace(/\s+/g, " ").replace(/^[\s\-.,:]+|[\s\-.,:]+$/g, "");
  const words = rest.split(" ").filter((w) => [...w].length >= 3 && !/^\d+$/.test(w));
  if (words.length && conf >= 0.6 && out.landmarks.length < 5) {
    const rule = STAIRS_WORDS.some((w) => rest.includes(w.toUpperCase())) ? "stairs"
      : EXIT_WORDS.some((w) => rest.includes(w.toUpperCase())) ? "exit" : "free_text";
    add(out.landmarks, "landmark", rest, conf * 0.6, rest, rule);
  }
}

function detectConflicts(out: Parsed) {
  for (const name of ["floor", "zone", "spot"] as const) {
    const best = new Map<string, number>();
    for (const c of out[name]) {
      const k = typeof c.value === "string" ? c.value : c.value.label;
      best.set(k, Math.max(best.get(k) ?? 0, c.confidence));
    }
    const ranked = [...best.values()].sort((a, b) => b - a);
    if (ranked.length >= 2 && ranked[1] >= 0.6 * ranked[0]) out.conflicts.push(name);
  }
}

export function best(list: Candidate[]): Candidate | null {
  return list.length ? list.reduce((a, b) => (b.confidence > a.confidence ? b : a)) : null;
}
