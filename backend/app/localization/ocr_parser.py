"""Deterministic parking-signage parser for on-device OCR output (Apple Vision on iOS).

Input: OCR text lines with recognition confidence. Output: candidate floor / zone / spot /
colour / elevator / landmark values, plus rejected strings (e.g. licence plates) and conflicts.

Never guesses: an ambiguous token becomes a lower-confidence candidate, not a fact. Licence-plate
shaped strings are rejected so a neighbouring car's plate can never become a "spot number".
The same rules are implemented in Swift (SignageParser.swift) and checked against
packages/contracts/test_vectors/ocr_cases.json by both test suites.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from app.core.region import ISRAEL, RegionProfile

BIDI_CONTROLS = re.compile("[‎‏‪-‮⁦-⁩]")
DASHES = str.maketrans({"−": "-", "–": "-", "—": "-", "‐": "-", "‑": "-", "־": "-"})
HEBREW = re.compile(r"[֐-׿]")


@dataclass(frozen=True)
class OcrLine:
    text: str
    confidence: float = 1.0


@dataclass
class Candidate:
    field: str
    value: Any
    confidence: float
    raw: str
    rule: str


@dataclass
class ParsedSignage:
    floor: list[Candidate] = field(default_factory=list)
    zone: list[Candidate] = field(default_factory=list)
    spot: list[Candidate] = field(default_factory=list)
    colour: list[Candidate] = field(default_factory=list)
    elevator: list[Candidate] = field(default_factory=list)
    landmarks: list[Candidate] = field(default_factory=list)
    rejected: list[dict[str, str]] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)

    def best(self, name: str) -> Candidate | None:
        cands: list[Candidate] = getattr(self, name)
        return max(cands, key=lambda c: c.confidence) if cands else None

    def summary(self) -> dict[str, Any]:
        def v(name: str) -> Any:
            b = self.best(name)
            return b.value if b else None
        return {
            "floor": v("floor"), "zone": v("zone"), "spot": v("spot"), "colour": v("colour"),
            "elevators": [c.value for c in self.elevator], "landmarks": [c.value for c in self.landmarks],
            "rejected": self.rejected, "conflicts": self.conflicts,
        }


def normalise(text: str) -> str:
    t = unicodedata.normalize("NFKC", text)
    t = BIDI_CONTROLS.sub("", t).translate(DASHES)
    t = re.sub(r"\s+", " ", t).strip()
    return t.upper()


class SignageParser:
    def __init__(self, region: RegionProfile = ISRAEL, min_line_confidence: float = 0.4) -> None:
        self.r = region
        self.min_conf = min_line_confidence
        fw = "|".join(map(re.escape, (w.upper() for w in region.floor_words)))
        mw = "|".join(map(re.escape, (w.upper() for w in region.minus_words)))
        zw = "|".join(map(re.escape, (w.upper() for w in region.zone_words)))
        sw = "|".join(map(re.escape, (w.upper() for w in region.spot_words)))
        ew = "|".join(map(re.escape, (w.upper() for w in region.elevator_words)))
        bp = "".join(region.basement_prefixes)
        lp = "".join(region.label_only_floor_prefixes)
        self.p_floor_word_minus = re.compile(rf"(?:{fw})\s*(?:{mw})\s*(\d{{1,2}})(?!\d)")
        self.p_floor_word_signed = re.compile(rf"(?:{fw})\s*(-)?(\d{{1,2}}(?:[.,]5)?)(-)?(?![\d.,])")
        self.p_floor_reversed = re.compile(rf"(?<![\w.,])(-)?(\d{{1,2}}(?:[.,]5)?)(-)?\s*(?:{fw})")
        self.p_minus_word = re.compile(rf"(?:^|\s)(?:{mw})\s*(\d{{1,2}})(?!\d)")
        self.p_basement = re.compile(rf"(?<![A-Z0-9])([{bp}])\s?-?\s?(\d)(?![\d])") if bp else None
        self.p_label_floor = re.compile(rf"(?<![A-Z0-9])([{lp}])\s?(-)?\s?(\d)(?![\d])") if lp else None
        self.p_bare_signed = re.compile(r"^(-)\s?(\d{1,2})$|^(\d{1,2})\s?(-)$")
        self.p_zone_word = re.compile(rf"(?:{zw})\s*([A-Z]|[א-ת])(?![A-Zא-ת0-9])")
        self.p_zone_colour = re.compile(rf"(?:{zw})\s*([א-תA-Z]{{3,}})")
        self.p_spot_word = re.compile(rf"(?:{sw})\s*(?:מס['׳]?|NO\.?|#)?\s*([A-Z]?-?\d{{1,4}})(?!\d)")
        self.p_letter_number = re.compile(r"(?<![A-Z0-9])([A-Z])-?(\d{2,4})(?![\d])")
        self.p_bare_number = re.compile(r"^(\d{2,4})$")
        self.p_single_letter = re.compile(r"^([A-Z])$")
        self.p_elevator = re.compile(rf"(?:{ew})(?:\s*([A-Z0-9א-ת]{{1,2}}))?(?![A-Zא-ת])")
        self.p_long_digits = re.compile(r"\d[\d\-\s.]{5,}\d")

    # ------------------------------------------------------------------ public
    def parse(self, lines: list[OcrLine]) -> ParsedSignage:
        out = ParsedSignage()
        for line in lines:
            if line.confidence < self.min_conf or not line.text.strip():
                if line.text.strip():
                    out.rejected.append({"text": line.text, "reason": "low_ocr_confidence"})
                continue
            text = self._strip_plates(self._fix_reversed_hebrew(normalise(line.text)), line.text, out)
            if not text:
                continue
            self._parse_line(text, line.confidence, out)
        self._detect_conflicts(out)
        return out

    # ------------------------------------------------------------------ internals
    def _fix_reversed_hebrew(self, text: str) -> str:
        """Some OCR engines emit Hebrew words in visual (reversed) order, e.g. 'המוק' for 'קומה'.
        A Hebrew token is flipped only when its reverse is a known signage keyword and it is not one itself."""
        finals = str.maketrans("ךםןףץ", "כמנפצ")
        lex = {w.translate(finals) for w in (*self.r.floor_words, *self.r.minus_words, *self.r.zone_words,
                                              *self.r.spot_words, *self.r.elevator_words, *self.r.colour_words)
               if HEBREW.search(w)}

        def fix(m: re.Match[str]) -> str:
            tok = m.group(0)
            if tok.translate(finals) in lex:
                return tok
            rev = tok[::-1]
            return rev if rev.translate(finals) in lex else tok

        return re.sub(r"[\u05d0-\u05ea]{2,}", fix, text)

    def _strip_plates(self, text: str, raw: str, out: ParsedSignage) -> str:
        def is_plate(tok: str) -> bool:
            compact = tok.strip()
            return any(p.match(compact) for p in self.r.plate_patterns)

        for m in list(self.p_long_digits.finditer(text)):
            tok = m.group(0)
            if sum(ch.isdigit() for ch in tok) < 7:
                continue
            reason = "licence_plate_format" if is_plate(tok) else "long_number_not_a_spot"
            out.rejected.append({"text": tok, "reason": reason})
            text = text.replace(tok, " ")
        for tok in re.findall(r"\b\d{7,8}\b", text):
            out.rejected.append({"text": tok, "reason": "licence_plate_format" if is_plate(tok) else "long_number_not_a_spot"})
            text = text.replace(tok, " ")
        return re.sub(r"\s+", " ", text).strip()

    def _add(self, lst: list[Candidate], fld: str, value: Any, conf: float, raw: str, rule: str) -> None:
        lst.append(Candidate(fld, value, round(conf, 3), raw, rule))

    def _floor(self, label: str, level: int | None) -> dict[str, Any]:
        return {"label": label, "level": level}

    def _parse_line(self, t: str, conf: float, out: ParsedSignage) -> None:
        consumed: list[tuple[int, int]] = []
        has_hebrew = bool(HEBREW.search(t))

        # --- floors
        for m in self.p_floor_word_minus.finditer(t):
            n = int(m.group(1))
            self._add(out.floor, "floor", self._floor(f"-{n}", -n), conf * 0.98, m.group(0), "floor_word_minus")
            consumed.append(m.span())
        for m in self.p_floor_word_signed.finditer(t):
            if _overlaps(m.span(), consumed):
                continue
            label, lvl = _signed_level(m.group(2), bool(m.group(1)) or (bool(m.group(3)) and has_hebrew))
            self._add(out.floor, "floor", self._floor(label, lvl), conf * 0.95, m.group(0), "floor_word")
            consumed.append(m.span())
        for m in self.p_floor_reversed.finditer(t):
            if _overlaps(m.span(), consumed):
                continue
            label, lvl = _signed_level(m.group(2), bool(m.group(1) or m.group(3)))
            self._add(out.floor, "floor", self._floor(label, lvl), conf * 0.9, m.group(0), "floor_reversed_bidi")
            consumed.append(m.span())
        for m in self.p_minus_word.finditer(t):
            if _overlaps(m.span(), consumed):
                continue
            n = int(m.group(1))
            self._add(out.floor, "floor", self._floor(f"-{n}", -n), conf * 0.85, m.group(0).strip(), "minus_word")
            consumed.append(m.span())
        if self.p_basement:
            for m in self.p_basement.finditer(t):
                if _overlaps(m.span(), consumed):
                    continue
                n = int(m.group(2))
                self._add(out.floor, "floor", self._floor(f"{m.group(1)}{n}", -n), conf * 0.9, m.group(0), "basement_prefix")
                consumed.append(m.span())
        if self.p_label_floor:
            for m in self.p_label_floor.finditer(t):
                if _overlaps(m.span(), consumed):
                    continue
                n = int(m.group(3))
                if m.group(2):
                    self._add(out.floor, "floor", self._floor(f"{m.group(1)}-{n}", -n), conf * 0.85, m.group(0), "label_prefix_signed")
                else:  # e.g. "P2": numeric meaning varies by garage -> label only
                    self._add(out.floor, "floor", self._floor(f"{m.group(1)}{n}", None), conf * 0.8, m.group(0), "label_prefix")
                consumed.append(m.span())
        m = self.p_bare_signed.match(t)
        if m and not _overlaps(m.span(), consumed):
            n = int(m.group(2) or m.group(3))
            self._add(out.floor, "floor", self._floor(f"-{n}", -n), conf * 0.6, m.group(0), "bare_signed_number")
            consumed.append(m.span())

        # --- elevators (before zones so "מעלית B" is not a zone)
        for m in self.p_elevator.finditer(t):
            ident = m.group(1)
            self._add(out.elevator, "elevator", f"{m.group(0).split()[0]} {ident}".strip() if ident else m.group(0).strip(),
                      conf * 0.9, m.group(0), "elevator_word")
            consumed.append(m.span())

        # --- zones & colours
        for m in self.p_zone_word.finditer(t):
            if _overlaps(m.span(), consumed):
                continue
            self._add(out.zone, "zone", m.group(1), conf * 0.95, m.group(0), "zone_word")
            consumed.append(m.span())
        for word, colour in self.r.colour_words.items():
            for m in re.finditer(rf"(?<![א-תA-Z]){re.escape(word.upper())}(?![א-תA-Z])", t):
                self._add(out.colour, "colour", colour, conf * 0.9, m.group(0), "colour_word")
                zm = self.p_zone_colour.search(t)
                if zm and word.upper() in zm.group(0) and not any(c.rule == "zone_colour" for c in out.zone):
                    self._add(out.zone, "zone", colour, conf * 0.9, zm.group(0), "zone_colour")
                    consumed.append(zm.span())
                consumed.append(m.span())

        # --- spots
        for m in self.p_spot_word.finditer(t):
            if _overlaps(m.span(), consumed):
                continue
            self._add(out.spot, "spot", m.group(1).replace("-", ""), conf * 0.95, m.group(0), "spot_word")
            consumed.append(m.span())
        for m in self.p_letter_number.finditer(t):
            if _overlaps(m.span(), consumed):
                continue
            letter, num = m.group(1), m.group(2)
            self._add(out.spot, "spot", f"{letter}{num}", conf * 0.8, m.group(0), "letter_number")
            self._add(out.zone, "zone", letter, conf * 0.55, m.group(0), "implied_by_spot")
            consumed.append(m.span())
        m = self.p_bare_number.match(t)
        if m and not _overlaps(m.span(), consumed):
            self._add(out.spot, "spot", m.group(1), conf * 0.5, m.group(0), "bare_number")
            consumed.append(m.span())
        m = self.p_single_letter.match(t)
        if m and not _overlaps(m.span(), consumed):
            self._add(out.zone, "zone", m.group(1), conf * 0.7, m.group(0), "single_letter")
            consumed.append(m.span())

        # --- landmarks: leftover meaningful words
        rest = t
        for a, b in sorted(consumed, reverse=True):
            rest = rest[:a] + " " + rest[b:]
        rest = re.sub(r"\s+", " ", rest).strip(" -.,:")
        words = [w for w in rest.split() if len(w) >= 3 and not w.isdigit()]
        if words and conf >= 0.6 and len(out.landmarks) < 5:
            stairs = any(w.upper() in rest for w in self.r.stairs_words)
            exits = any(w.upper() in rest for w in self.r.exit_words)
            rule = "stairs" if stairs else "exit" if exits else "free_text"
            self._add(out.landmarks, "landmark", rest, conf * 0.6, rest, rule)

    def _detect_conflicts(self, out: ParsedSignage) -> None:
        for name in ("floor", "zone", "spot"):
            cands: list[Candidate] = getattr(out, name)
            best_by_val: dict[str, float] = {}
            for c in cands:
                key = str(c.value["label"] if isinstance(c.value, dict) else c.value)
                best_by_val[key] = max(best_by_val.get(key, 0.0), c.confidence)
            ranked = sorted(best_by_val.values(), reverse=True)
            if len(ranked) >= 2 and ranked[1] >= 0.6 * ranked[0]:
                out.conflicts.append(name)


def _signed_level(num: str, negative: bool) -> tuple[str, int | None]:
    """'2' -> ('2', 2); '1.5' negative -> ('-1.5', None): half-levels keep a label but no integer level."""
    num = num.replace(",", ".")
    if "." in num:
        val = float(num)
        label = f"{'-' if negative else ''}{val:g}"
        return label, None
    n = int(num)
    return (str(-n), -n) if negative else (str(n), n)


def _overlaps(span: tuple[int, int], spans: list[tuple[int, int]]) -> bool:
    a, b = span
    return any(a < d and c < b for c, d in spans)
