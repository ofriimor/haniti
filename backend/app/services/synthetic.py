"""SYNTHETIC scenario generator for deterministic tests and the replay harness.

Every trace produced here is labelled data_kind="synthetic". These traces exercise logic paths;
they are NOT evidence of real-world accuracy and must never be reported as such.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any

from app.domain.geo import offset

TLV = (32.0720, 34.7930)  # generic central Tel Aviv reference point (synthetic)


@dataclass
class Builder:
    rng: random.Random
    t: float = 0.0
    lat: float = TLV[0]
    lon: float = TLV[1]
    alt: float = 0.0
    heading: float = 0.0
    events: list[dict[str, Any]] = field(default_factory=list)
    baro: list[dict[str, float]] = field(default_factory=list)
    gps_ok: bool = True
    motion_quality: str = "high"      # high | noisy (phone in bag)
    barometer: bool = True
    motion_permission: bool = True

    def _motion(self, activity: str) -> None:
        if not self.motion_permission:
            return
        conf = "high"
        if self.motion_quality == "noisy":
            r = self.rng.random()
            if r < 0.25:
                conf = "low"
            elif r < 0.35:
                activity = "unknown"
        self.events.append({"kind": "motion", "t": round(self.t, 1), "activity": activity, "confidence": conf})

    def _fix(self, speed: float) -> None:
        if not self.gps_ok:
            return
        acc = max(4.0, self.rng.gauss(8, 3))
        jlat, jlon = offset(self.lat, self.lon, self.rng.gauss(0, acc / 3), self.rng.gauss(0, acc / 3))
        self.events.append({"kind": "location", "t": round(self.t, 1), "lat": round(jlat, 7), "lon": round(jlon, 7),
                            "h_acc": round(acc, 1), "speed": round(max(0.0, speed + self.rng.gauss(0, 0.5)), 2)})

    def _baro(self) -> None:
        if self.barometer:
            self.baro.append({"t": round(self.t, 1), "rel_alt_m": round(self.alt + self.rng.gauss(0, 0.25), 3)})

    def drive(self, seconds: float, speed: float = 11.0, dt: float = 5.0, stops: list[tuple[float, float]] | None = None,
              descend_m: float = 0.0, turn_deg_per_step: float = 0.0) -> None:
        stops = sorted(stops or [])
        end = self.t + seconds
        climb_rate = descend_m / seconds if seconds else 0.0
        while self.t < end:
            if stops and self.t >= stops[0][0] + (end - seconds):
                _, dur = stops.pop(0)
                self.stationary(dur, in_vehicle=True)
                continue
            self._motion("automotive")
            self._fix(speed)
            self._baro()
            self.heading += turn_deg_per_step + self.rng.gauss(0, 3)
            self.lat, self.lon = offset(self.lat, self.lon, speed * dt * math.cos(math.radians(self.heading)),
                                        speed * dt * math.sin(math.radians(self.heading)))
            self.alt += climb_rate * dt
            self.t += dt

    def enter_garage(self, descend_m: float, seconds: float = 90.0) -> None:
        """GPS is lost at the entrance; the car spirals down ramps (compact footprint)."""
        self.gps_ok = False
        self.drive(seconds, speed=3.0, descend_m=descend_m, turn_deg_per_step=30.0)

    def stationary(self, seconds: float, in_vehicle: bool = True, dt: float = 5.0) -> None:
        end = self.t + seconds
        while self.t < end:
            self._motion("stationary")
            self._fix(0.0)
            self._baro()
            self.t += dt

    def walk(self, seconds: float, speed: float = 1.3, dt: float = 5.0, climb_m: float = 0.0) -> None:
        end = self.t + seconds
        rate = climb_m / seconds if seconds else 0.0
        while self.t < end:
            self._motion("walking")
            self._fix(speed)
            self._baro()
            self.lat, self.lon = offset(self.lat, self.lon, speed * dt, 0)
            self.alt += rate * dt
            self.t += dt

    def exit_garage_on_foot(self, climb_m: float, seconds: float = 60.0) -> None:
        self.walk(seconds, climb_m=climb_m)
        self.gps_ok = True

    def shortcut(self, trigger: str = "carplay_disconnect") -> None:
        self.events.append({"kind": "shortcut", "t": round(self.t, 1), "trigger": trigger})

    def teleport(self, north_m: float, east_m: float) -> None:
        self.lat, self.lon = offset(self.lat, self.lon, north_m, east_m)


PROFILE_STD = {"facility_id": "synthetic-garage", "entry_level_label": "0",
               "levels": [{"label": "0", "level": 0, "height_m": 0.0}, {"label": "-1", "level": -1, "height_m": -3.4},
                          {"label": "-2", "level": -2, "height_m": -6.6}, {"label": "-3", "level": -3, "height_m": -9.9}]}
PROFILE_SPLIT = {"facility_id": "synthetic-split", "entry_level_label": "0",
                 "levels": [{"label": "0", "level": 0, "height_m": 0.0}, {"label": "-0.5", "level": None, "height_m": -1.6},
                            {"label": "-1", "level": -1, "height_m": -3.2}, {"label": "-1.5", "level": None, "height_m": -4.8},
                            {"label": "-2", "level": -2, "height_m": -6.4}]}


def _scenario(sid: str, kind: str, b: Builder, truth: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {"id": sid, "kind": kind, "data_kind": "synthetic", "events": b.events, "baro": b.baro,
            "barometer_available": b.barometer, "ground_truth": truth, **extra}


def underground(seed: int, level: int = -2, *, barometer: bool = True, noisy: bool = False,
                split: bool = False, with_photo: bool = True, wrong_sign: bool = False,
                calibrated: bool = True) -> dict[str, Any]:
    """wrong_sign: the photo shows a sign from a different level (e.g. lift lobby) — a realistic OCR trap.
    calibrated=False: no floor-height profile known for this garage."""
    rng = random.Random(seed)
    b = Builder(rng, barometer=barometer, motion_quality="noisy" if noisy else "high")
    b.drive(rng.uniform(400, 900))
    entry_t = b.t
    prof = PROFILE_SPLIT if split else PROFILE_STD
    target = next(lv for lv in prof["levels"] if lv["label"] == (str(level) if not split else "-1.5"))
    b.enter_garage(descend_m=target["height_m"], seconds=rng.uniform(60, 120))
    park_lat, park_lon, stop_t = b.lat, b.lon, b.t
    b.stationary(rng.uniform(15, 40))
    walk_t = b.t
    b.walk(40)
    b.exit_garage_on_foot(climb_m=-target["height_m"], seconds=50)   # person takes stairs up
    b.walk(rng.uniform(60, 180))
    zone = "ABCD"[seed % 4]
    spot = f"{zone}{100 + seed % 80}"
    sign_level = abs(int(float(target["label"]))) + (1 if wrong_sign else 0)
    lines = [{"text": f"קומה מינוס {sign_level}" if not split else "קומה 1.5-", "confidence": 0.93},
             {"text": spot, "confidence": 0.88},
             {"text": f"{rng.randint(10, 99)}-{rng.randint(100, 999)}-{rng.randint(10, 99)}", "confidence": 0.9}] if with_photo else []
    truth = {"parking_events": [{"t": stop_t, "lat": park_lat, "lon": park_lon, "floor_label": target["label"],
                                 "zone": zone, "spot": spot, "entry_t": entry_t, "walk_t": walk_t}],
             "non_parking_stops": []}
    kind = "underground_split" if split else "underground_wrong_sign" if wrong_sign else \
        "underground_no_photo" if not with_photo else "underground"
    if not with_photo:
        truth["parking_events"][0]["zone"] = zone   # truth exists even if we could not observe it
        truth["parking_events"][0]["spot"] = spot
    return _scenario(f"underground-{seed}", kind, b, truth, ocr_lines=lines,
                     garage_profile=prof if calibrated else None, environment="underground")


def open_air(seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    b = Builder(rng)
    b.drive(rng.uniform(300, 900), stops=[(120, 30), (240, 25)])
    stop_t, lat, lon = b.t, b.lat, b.lon
    b.stationary(20)
    b.walk(rng.uniform(90, 200))
    return _scenario(f"open-air-{seed}", "open_air", b,
                     {"parking_events": [{"t": stop_t, "lat": lat, "lon": lon}], "non_parking_stops": [120, 240]},
                     environment="open_air")


def traffic_jam(seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    b = Builder(rng)
    b.drive(900, speed=4.0, stops=[(i * 60.0, rng.uniform(20, 40)) for i in range(1, 12)])
    stop_t, lat, lon = b.t, b.lat, b.lon
    b.stationary(10)
    b.walk(120)
    return _scenario(f"traffic-jam-{seed}", "traffic_jam", b,
                     {"parking_events": [{"t": stop_t, "lat": lat, "lon": lon}], "non_parking_stops": list(range(60, 720, 60))},
                     environment="open_air")


def refuel(seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    b = Builder(rng)
    b.drive(500)
    refuel_t = b.t
    b.stationary(20)
    b.walk(45, speed=1.2)      # walk to pay ...
    b.walk(45, speed=-1.2)     # ... and back to the car
    b.stationary(30)
    b.drive(400)
    stop_t, lat, lon = b.t, b.lat, b.lon
    b.stationary(20)
    b.walk(150)
    return _scenario(f"refuel-{seed}", "refuel", b,
                     {"parking_events": [{"t": stop_t, "lat": lat, "lon": lon}], "non_parking_stops": [refuel_t]},
                     environment="open_air")


def passenger_after_parking(seed: int) -> dict[str, Any]:
    """User parks own car, later rides a taxi from 3 km away. Own car must stay the current session."""
    rng = random.Random(seed)
    b = Builder(rng)
    b.drive(600)
    stop_t, lat, lon = b.t, b.lat, b.lon
    b.stationary(20)
    b.walk(200)
    b.teleport(3000, 1500)
    b.walk(120)
    taxi_t = b.t
    b.drive(700, speed=9.0)
    b.stationary(15)
    b.walk(150)
    return _scenario(f"passenger-{seed}", "passenger", b,
                     {"parking_events": [{"t": stop_t, "lat": lat, "lon": lon}], "non_parking_stops": [taxi_t + 700],
                      "final_current_event_index": 0},
                     environment="open_air")


def shortcut_carplay(seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    b = Builder(rng, motion_permission=False)  # works even with motion denied
    b.drive(500)
    stop_t, lat, lon = b.t, b.lat, b.lon
    b.stationary(10)                 # engine off -> CarPlay disconnects
    b.shortcut("carplay_disconnect")
    b.walk(120)
    return _scenario(f"shortcut-{seed}", "shortcut", b,
                     {"parking_events": [{"t": stop_t, "lat": lat, "lon": lon}], "non_parking_stops": []},
                     environment="open_air")


def consecutive(seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    b = Builder(rng)
    b.drive(500)
    s1 = (b.t, b.lat, b.lon)
    b.stationary(20)
    b.walk(400)
    b.walk(400, speed=-1.3)   # walk back towards car
    b.stationary(10)
    b.drive(600)
    s2 = (b.t, b.lat, b.lon)
    b.stationary(20)
    b.walk(200)
    return _scenario(f"consecutive-{seed}", "consecutive", b,
                     {"parking_events": [{"t": s1[0], "lat": s1[1], "lon": s1[2]}, {"t": s2[0], "lat": s2[1], "lon": s2[2]}],
                      "non_parking_stops": [], "final_current_event_index": 1},
                     environment="open_air")


def generate_suite(n_per_kind: int = 10, base_seed: int = 1000) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for i in range(n_per_kind):
        s = base_seed + i
        out += [
            underground(s, level=-1 - (i % 3)),
            underground(s + 500, level=-2, barometer=False),
            underground(s + 900, level=-2, noisy=True, with_photo=False),
            underground(s + 1700, level=-3, wrong_sign=True),
            underground(s + 2100, level=-1, with_photo=False, calibrated=False),
            underground(s + 1300, split=True),
            open_air(s), traffic_jam(s), refuel(s), passenger_after_parking(s), shortcut_carplay(s), consecutive(s),
        ]
    return out
