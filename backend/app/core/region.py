"""Region profiles.

Everything country-specific lives here (plate formats, floor sign conventions, colour words,
timezone, default locale, enabled providers) so the localization engine itself stays generic.
Adding a country = adding a RegionProfile, not editing the engine.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class RegionProfile:
    code: str
    default_locale: str
    supported_locales: tuple[str, ...]
    timezone: str
    units: str
    plate_patterns: tuple[re.Pattern[str], ...]
    # Prefix letters on floor signs that mean "below ground, level n" (e.g. B2 -> -2).
    basement_prefixes: tuple[str, ...]
    # Prefix letters whose numeric meaning is ambiguous; kept as a label only.
    label_only_floor_prefixes: tuple[str, ...]
    floor_words: tuple[str, ...]
    minus_words: tuple[str, ...]
    zone_words: tuple[str, ...]
    spot_words: tuple[str, ...]
    elevator_words: tuple[str, ...]
    stairs_words: tuple[str, ...]
    exit_words: tuple[str, ...]
    colour_words: dict[str, str] = field(default_factory=dict)
    default_providers: tuple[str, ...] = ()


# Israeli private-vehicle plates: 7 digits (NN-NNN-NN) or 8 digits (NNN-NN-NNN).
_IL_PLATES = (
    re.compile(r"^\d{2}[-\s.]?\d{3}[-\s.]?\d{2}$"),
    re.compile(r"^\d{3}[-\s.]?\d{2}[-\s.]?\d{3}$"),
)

ISRAEL = RegionProfile(
    code="IL",
    default_locale="he-IL",
    supported_locales=("he-IL", "en-IL"),
    timezone="Asia/Jerusalem",
    units="metric",
    plate_patterns=_IL_PLATES,
    basement_prefixes=("B",),
    label_only_floor_prefixes=("P", "L"),
    floor_words=("קומה", "קומת", "מפלס", "floor", "level"),
    minus_words=("מינוס", "minus"),
    zone_words=("אזור", "איזור", "zone", "area", "section"),
    spot_words=("חניה", "חנייה", "מקום", "spot", "space", "bay"),
    elevator_words=("מעלית", "מעליות", "elevator", "elevators", "lift", "lifts"),
    stairs_words=("מדרגות", "חדר מדרגות", "stairs", "staircase"),
    exit_words=("יציאה", "exit"),
    colour_words={
        "כחול": "blue", "אדום": "red", "ירוק": "green", "צהוב": "yellow", "כתום": "orange",
        "סגול": "purple", "ורוד": "pink", "לבן": "white", "שחור": "black", "אפור": "gray",
        "תכלת": "light_blue", "חום": "brown", "טורקיז": "turquoise",
        "blue": "blue", "red": "red", "green": "green", "yellow": "yellow", "orange": "orange",
        "purple": "purple", "pink": "pink", "white": "white", "black": "black", "gray": "gray",
        "grey": "gray", "brown": "brown", "turquoise": "turquoise",
    },
    default_providers=("tel_aviv_open_data", "openstreetmap"),
)

_PROFILES = {"IL": ISRAEL}


def get_region(code: str) -> RegionProfile:
    try:
        return _PROFILES[code.upper()]
    except KeyError as exc:  # pragma: no cover - defensive
        raise ValueError(f"Unsupported region {code!r}. Add a RegionProfile.") from exc
