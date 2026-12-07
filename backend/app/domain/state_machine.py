"""Parking session state machine (Python reference implementation).

Deterministic, event-driven and serialisable (survives app termination / device restart).
The Swift implementation in apps/ios/ParkTraceCore mirrors this logic; shared replay traces
in packages/contracts/test_vectors keep the two in step.

All probabilities produced here are HEURISTIC scores, not calibrated probabilities.
"""

from __future__ import annotations

import uuid
from collections import deque
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from app.domain.geo import haversine_m
from app.domain.models import SessionState

Activity = Literal["automotive", "walking", "running", "cycling", "stationary", "unknown"]
Confidence = Literal["low", "medium", "high"]


# --------------------------------------------------------------------------- events
@dataclass(frozen=True)
class MotionEvent:
    t: float
    activity: Activity
    confidence: Confidence = "medium"
    kind: str = "motion"


@dataclass(frozen=True)
class LocationEvent:
    t: float
    lat: float
    lon: float
    h_acc: float
    speed: float | None = None  # m/s, None if unknown / invalid
    kind: str = "location"


@dataclass(frozen=True)
class ShortcutEvent:
    """Fired by SaveParkingIntent (e.g. from a CarPlay-disconnect Shortcut automation)."""

    t: float
    trigger: Literal["carplay_disconnect", "bluetooth_disconnect", "manual_shortcut"]
    kind: str = "shortcut"


@dataclass(frozen=True)
class ManualSaveEvent:
    t: float
    lat: float | None = None
    lon: float | None = None
    h_acc: float | None = None
    vehicle_id: str | None = None
    kind: str = "manual_save"


@dataclass(frozen=True)
class UserCorrectionEvent:
    t: float
    session_id: str
    action: Literal["not_parked", "confirm", "retrieved"]
    kind: str = "user_correction"


@dataclass(frozen=True)
class NavigationStartedEvent:
    t: float
    kind: str = "navigation_started"


@dataclass(frozen=True)
class PermissionEvent:
    t: float
    location: bool
    motion: bool
    kind: str = "permission"


@dataclass(frozen=True)
class TickEvent:
    t: float
    kind: str = "tick"


Event = (
    MotionEvent | LocationEvent | ShortcutEvent | ManualSaveEvent | UserCorrectionEvent
    | NavigationStartedEvent | PermissionEvent | TickEvent
)


# --------------------------------------------------------------------------- config
@dataclass
class StateMachineConfig:
    drive_confirm_s: float = 90.0            # sustained automotive before DRIVING
    driving_speed_mps: float = 6.0           # GPS speed that counts as driving evidence
    speed_fixes_for_drive: int = 3
    walk_confirm_s: float = 30.0             # sustained walking that confirms leaving the car
    traffic_stop_max_s: float = 45.0         # shorter stationary periods never create candidates
    long_stop_candidate_s: float = 300.0     # stationary this long (no walking seen) => candidate
    temp_stop_window_s: float = 600.0        # resume driving within this => refuel / drop-off
    temp_stop_radius_m: float = 150.0
    reliable_fix_acc_m: float = 50.0
    gps_fresh_s: float = 120.0               # a fix older than this at stop time => "GPS lost"
    garage_drive_speed_mps: float = 3.0      # used to grow uncertainty after GPS loss
    max_gps_loss_uncertainty_m: float = 400.0
    walk_away_m: float = 40.0
    return_radius_m: float = 200.0
    retrieval_radius_m: float = 150.0
    far_trip_start_m: float = 300.0
    accept_threshold: float = 0.6            # heuristic score needed to replace a current session
    bus_stops_per_km: float = 1.5
    fix_history_s: float = 900.0
    single_vehicle: bool = True


# --------------------------------------------------------------------------- records
@dataclass
class EngineSession:
    id: str
    created_t: float
    parked_t: float
    lat: float | None
    lon: float | None
    h_acc: float | None
    location_source: str
    trigger: str                      # motion | shortcut:<trigger> | manual
    probability: float
    status: str = "active"            # active | low_confidence | cancelled | retrieved
    user_confirmed: bool = False
    gps_lost_before_stop: bool = False
    reasons: list[str] = field(default_factory=list)
    vehicle_id: str | None = None
    retrieved_t: float | None = None


@dataclass
class Transition:
    t: float
    from_state: SessionState
    to_state: SessionState
    reason: str


@dataclass
class _Trip:
    start_t: float
    start_lat: float | None = None
    start_lon: float | None = None
    distance_m: float = 0.0
    stop_count: int = 0
    far_from_parked_car: bool | None = None
    last_lat: float | None = None
    last_lon: float | None = None


# --------------------------------------------------------------------------- machine
class ParkingStateMachine:
    def __init__(self, config: StateMachineConfig | None = None) -> None:
        self.config = config or StateMachineConfig()
        self.state = SessionState.IDLE
        self.last_t: float | None = None
        self.sessions: list[EngineSession] = []
        self.current_session_id: str | None = None
        self.transitions: list[Transition] = []
        self.dropped_events = 0

        self._run_activity: Activity | None = None
        self._run_start: float | None = None
        self._speed_fix_times: deque[float] = deque()
        self._fixes: deque[tuple[float, float, float, float, float | None]] = deque()  # t, lat, lon, acc, speed
        self._trip: _Trip | None = None
        self._stop_start: float | None = None
        self._candidate_t: float | None = None
        self._permissions = {"location": True, "motion": True}
        self._prev_distance_to_car: float | None = None
        self._approach_count = 0

    # ------------------------------------------------------------------ public API
    @property
    def current_session(self) -> EngineSession | None:
        return self._find(self.current_session_id)

    def handle(self, event: Event) -> list[Transition]:
        if self.last_t is not None and event.t < self.last_t:
            self.dropped_events += 1  # out-of-order; ignore deterministically
            return []
        self.last_t = event.t
        before = len(self.transitions)
        handler = getattr(self, f"_on_{event.kind}")
        handler(event)
        self._check_timers(event.t)
        return self.transitions[before:]

    # ------------------------------------------------------------------ handlers
    def _on_permission(self, e: PermissionEvent) -> None:
        self._permissions = {"location": e.location, "motion": e.motion}
        if not e.location and not e.motion:
            self._go(e.t, SessionState.UNKNOWN, "all sensing permissions denied")
        elif self.state == SessionState.UNKNOWN:
            cur = self.current_session
            self._go(e.t, SessionState.PARKED if cur and cur.status == "active" else SessionState.IDLE,
                     "permissions restored")

    def _on_tick(self, e: TickEvent) -> None:
        return None

    def _on_motion(self, e: MotionEvent) -> None:
        if e.activity == "unknown" or e.confidence == "low":
            return  # never start or break a run on weak evidence
        if e.activity != self._run_activity:
            prev = self._run_activity
            if (prev == "stationary" and e.activity == "automotive" and self._trip
                    and self._stop_start is not None and 10 <= e.t - self._stop_start <= 90):
                self._trip.stop_count += 1  # short driving stop (traffic light / bus stop)
            self._run_activity, self._run_start = e.activity, e.t
            if e.activity == "stationary" and self.state == SessionState.DRIVING:
                self._stop_start = e.t
            if e.activity == "automotive":
                self._stop_start = None

    def _on_location(self, e: LocationEvent) -> None:
        self._fixes.append((e.t, e.lat, e.lon, e.h_acc, e.speed))
        while self._fixes and e.t - self._fixes[0][0] > self.config.fix_history_s:
            self._fixes.popleft()
        if e.speed is not None and e.speed >= self.config.driving_speed_mps and e.h_acc <= self.config.reliable_fix_acc_m:
            self._speed_fix_times.append(e.t)
        elif e.speed is not None and e.speed < 1.0:
            self._speed_fix_times.clear()
        while self._speed_fix_times and e.t - self._speed_fix_times[0] > 60:
            self._speed_fix_times.popleft()
        if self._trip and e.h_acc <= self.config.reliable_fix_acc_m:
            if self._trip.last_lat is not None:
                self._trip.distance_m += haversine_m(self._trip.last_lat, self._trip.last_lon, e.lat, e.lon)
            else:
                self._trip.start_lat, self._trip.start_lon = e.lat, e.lon
                self._evaluate_far_trip(e.lat, e.lon)
            self._trip.last_lat, self._trip.last_lon = e.lat, e.lon
        if self.state in (SessionState.WALKING_AWAY, SessionState.PARKED, SessionState.RETURNING):
            self._track_walk(e)

    def _on_shortcut(self, e: ShortcutEvent) -> None:
        prob = {"carplay_disconnect": 0.95, "bluetooth_disconnect": 0.85, "manual_shortcut": 0.97}[e.trigger]
        self._commit(e.t, trigger=f"shortcut:{e.trigger}", base_probability=prob, reasons=[f"shortcut {e.trigger}"])

    def _on_manual_save(self, e: ManualSaveEvent) -> None:
        if e.lat is not None and e.lon is not None:
            self._fixes.append((e.t, e.lat, e.lon, e.h_acc or 30.0, 0.0))
        s = self._commit(e.t, trigger="manual", base_probability=1.0, reasons=["user saved parking"],
                         vehicle_id=e.vehicle_id)
        if s:
            s.user_confirmed = True

    def _on_user_correction(self, e: UserCorrectionEvent) -> None:
        s = self._find(e.session_id)
        if not s:
            return
        if e.action == "not_parked":
            s.status = "cancelled"
            s.reasons.append("user: not parked")
            if self.current_session_id == s.id:
                self.current_session_id = self._previous_active(exclude=s.id)
                self._go(e.t, SessionState.PARKED if self.current_session_id else SessionState.IDLE,
                         "user rejected session")
        elif e.action == "confirm":
            s.user_confirmed, s.probability = True, max(s.probability, 0.99)
            if s.status == "low_confidence":
                s.status = "active"
                self.current_session_id = s.id
        elif e.action == "retrieved":
            self._retrieve(e.t, s, "user marked retrieved")

    def _on_navigation_started(self, e: NavigationStartedEvent) -> None:
        if self.state in (SessionState.PARKED, SessionState.WALKING_AWAY):
            self._go(e.t, SessionState.RETURNING, "user started guidance")

    # ------------------------------------------------------------------ timers / rules
    def _check_timers(self, t: float) -> None:
        c = self.config
        sustained = self._sustained(t)

        # Drive start ---------------------------------------------------------
        driving_evidence = (sustained == "automotive" and self._run_len(t) >= c.drive_confirm_s) or (
            len(self._speed_fix_times) >= c.speed_fixes_for_drive
        )
        if driving_evidence and self.state not in (SessionState.DRIVING, SessionState.UNKNOWN):
            self._start_drive(t)
            return

        if self.state == SessionState.DRIVING:
            walking = sustained in ("walking", "running") and self._run_len(t) >= c.walk_confirm_s
            stationary_len = (t - self._stop_start) if self._stop_start is not None else 0.0
            if walking:
                self._open_candidate(t, "walking after drive")
                self._resolve_candidate(t)
            elif sustained == "stationary" and stationary_len >= c.long_stop_candidate_s:
                self._open_candidate(t, "long stationary period")
            elif sustained == "stationary" and stationary_len > c.traffic_stop_max_s and self._trip:
                pass  # medium stop: wait for walking or long-stop rule
        elif self.state == SessionState.PARKING_CANDIDATE:
            if sustained in ("walking", "running") and self._run_len(t) >= c.walk_confirm_s:
                self._resolve_candidate(t)

    def _start_drive(self, t: float) -> None:
        cur = self.current_session
        start_fix = self._fix_at(self._drive_start_time(t))
        # Resumed driving shortly after & near the latest session => temporary stop (refuel / drop-off)
        if cur and cur.status == "active" and not cur.user_confirmed and cur.trigger == "motion":
            near = self._near(cur.lat, cur.lon, start_fix, self.config.temp_stop_radius_m)
            if (t - cur.parked_t) <= self.config.temp_stop_window_s and near is not False:
                cur.status = "cancelled"
                cur.reasons.append("temporary stop: driving resumed nearby")
                self.current_session_id = self._previous_active(exclude=cur.id)
        if self.state == SessionState.PARKING_CANDIDATE:
            self._candidate_t = None
        cur = self.current_session
        if cur and cur.status == "active" and self.state in (
            SessionState.RETURNING, SessionState.WALKING_AWAY, SessionState.PARKED
        ):
            near = self._near(cur.lat, cur.lon, start_fix, self.config.retrieval_radius_m)
            if near is True or self.state == SessionState.RETURNING:
                self._retrieve(t, cur, "drive started at the car")
        self._trip = _Trip(start_t=t)
        fix = start_fix
        if fix:
            self._trip.start_lat, self._trip.start_lon = fix[1], fix[2]
            self._trip.last_lat, self._trip.last_lon = fix[1], fix[2]
            self._evaluate_far_trip(fix[1], fix[2])
        self._stop_start = None
        self._go(t, SessionState.DRIVING, "sustained driving evidence")

    def _open_candidate(self, t: float, reason: str) -> None:
        if self.state != SessionState.PARKING_CANDIDATE:
            self._speed_fix_times.clear()
            if self._stop_start is not None:
                self._candidate_t = self._stop_start
            elif self._run_activity in ("walking", "running") and self._run_start is not None:
                self._candidate_t = self._run_start
            else:
                self._candidate_t = t
            self._go(t, SessionState.PARKING_CANDIDATE, reason)

    def _resolve_candidate(self, t: float) -> None:
        c = self.config
        trip = self._trip
        prob, reasons = 0.55, ["motion: drive then walk"]
        if trip:
            dur = (self._candidate_t or t) - trip.start_t
            if dur >= 300:
                prob += 0.15
                reasons.append("drive >= 5 min")
            km = trip.distance_m / 1000.0
            if km >= 2.0 and trip.stop_count / km >= c.bus_stops_per_km:
                prob -= 0.25
                reasons.append("frequent stops (bus-like)")
            if trip.far_from_parked_car and c.single_vehicle:
                prob -= 0.35
                reasons.append("trip began far from your parked car (passenger/taxi?)")
        if self._run_len(t) >= 60:
            prob += 0.10
            reasons.append("walked >= 60 s")
        walk_t = self._run_start if self._run_activity in ("walking", "running") else None
        self._commit(self._candidate_t or t, trigger="motion", base_probability=prob, reasons=reasons, now=t,
                     walk_t=walk_t)
        self._trip = None

    def _commit(self, t: float, *, trigger: str, base_probability: float, reasons: list[str],
                vehicle_id: str | None = None, now: float | None = None,
                walk_t: float | None = None) -> EngineSession | None:
        c = self.config
        now = now if now is not None else t
        fix = self._parked_fix(t, walk_t) if trigger == "motion" else self._latest_reliable_fix(t, max_age=None)
        gps_lost = fix is None or (t - fix[0]) > c.gps_fresh_s
        if fix:
            acc = fix[3]
            if gps_lost:
                acc = min(acc + (t - fix[0]) * c.garage_drive_speed_mps, c.max_gps_loss_uncertainty_m)
                reasons = [*reasons, "GPS lost before stop: last reliable fix used"]
            lat, lon, src = fix[1], fix[2], "gps_last_reliable" if gps_lost else "gps"
        else:
            lat = lon = acc = None
            src = "none"
            reasons = [*reasons, "no reliable location"]
        prob = max(0.02, min(1.0 if trigger == "manual" else 0.99, base_probability))
        s = EngineSession(id=str(uuid.uuid4()), created_t=now, parked_t=t, lat=lat, lon=lon, h_acc=acc,
                          location_source=src, trigger=trigger, probability=round(prob, 3),
                          gps_lost_before_stop=gps_lost, reasons=reasons, vehicle_id=vehicle_id)
        cur = self.current_session
        if cur is None or cur.status != "active":
            replace = True
        elif trigger != "motion":
            replace = True  # explicit user action or strong platform trigger
        elif cur.user_confirmed or cur.trigger != "motion":
            replace = prob >= 0.8
        else:
            replace = prob >= c.accept_threshold
        if not replace:
            s.status = "low_confidence"
            s.reasons.append("kept previous reliable session")
        self.sessions.append(s)
        if replace:
            if cur and cur.status == "active":
                cur.status = "superseded"
            self.current_session_id = s.id
            self._prev_distance_to_car, self._approach_count = None, 0
            self._go(now, SessionState.PARKED, f"session committed ({trigger})")
        else:
            self._go(now, SessionState.PARKED if cur and cur.status == "active" else SessionState.IDLE,
                     "weak candidate stored without replacing current session")
        self._candidate_t = None
        return s

    def _retrieve(self, t: float, s: EngineSession, reason: str) -> None:
        s.status, s.retrieved_t = "retrieved", t
        s.reasons.append(reason)
        self._go(t, SessionState.VEHICLE_RETRIEVED, reason)

    def _track_walk(self, e: LocationEvent) -> None:
        cur = self.current_session
        if not cur or cur.lat is None or e.h_acc > self.config.reliable_fix_acc_m:
            return
        d = haversine_m(cur.lat, cur.lon, e.lat, e.lon)
        if self.state == SessionState.PARKED and d > self.config.walk_away_m:
            self._go(e.t, SessionState.WALKING_AWAY, "moved away from vehicle")
        elif self.state == SessionState.WALKING_AWAY and self._prev_distance_to_car is not None:
            if d < self._prev_distance_to_car - 5 and d < self.config.return_radius_m:
                self._approach_count += 1
                if self._approach_count >= 2:
                    self._go(e.t, SessionState.RETURNING, "approaching vehicle")
            else:
                self._approach_count = 0
        self._prev_distance_to_car = d

    # ------------------------------------------------------------------ helpers
    def _evaluate_far_trip(self, lat: float, lon: float) -> None:
        cur = self.current_session
        if self._trip is None or cur is None or cur.status != "active" or cur.lat is None:
            return
        self._trip.far_from_parked_car = haversine_m(cur.lat, cur.lon, lat, lon) > self.config.far_trip_start_m

    def _near(self, lat: float | None, lon: float | None, fix: tuple | None, radius: float) -> bool | None:
        if lat is None or not fix:
            return None
        return haversine_m(lat, lon, fix[1], fix[2]) <= radius

    def _drive_start_time(self, t: float) -> float:
        cands = [t]
        if self._run_activity == "automotive" and self._run_start is not None:
            cands.append(self._run_start)
        if self._speed_fix_times:
            cands.append(self._speed_fix_times[0])
        return min(cands)

    def _fix_at(self, when: float, max_age: float = 120.0) -> tuple | None:
        return self._latest_reliable_fix(when + 5.0, max_age=max_age)

    def _parked_fix(self, stop_t: float, walk_t: float | None) -> tuple | None:
        """Best fix of the stationary vehicle: most accurate low-speed fix between stop and walking."""
        if walk_t is not None and walk_t > stop_t:
            window = [f for f in self._fixes if stop_t - 1e-6 <= f[0] <= walk_t + 1e-6
                      and f[3] <= self.config.reliable_fix_acc_m and (f[4] is None or f[4] < 2.0)]
            if window:
                return min(window, key=lambda f: f[3])
        return self._latest_reliable_fix(stop_t, max_age=None)

    def _latest_reliable_fix(self, t: float, max_age: float | None) -> tuple[float, float, float, float] | None:
        for fx in reversed(self._fixes):
            if fx[0] <= t + 1e-6 and fx[3] <= self.config.reliable_fix_acc_m:
                if max_age is None or t - fx[0] <= max_age:
                    return fx
                return None
        return None

    def _sustained(self, t: float) -> Activity | None:
        return self._run_activity if self._run_start is not None and t >= self._run_start else None

    def _run_len(self, t: float) -> float:
        return (t - self._run_start) if self._run_start is not None else 0.0

    def _find(self, sid: str | None) -> EngineSession | None:
        return next((s for s in self.sessions if s.id == sid), None) if sid else None

    def _previous_active(self, exclude: str) -> str | None:
        for s in reversed(self.sessions):
            if s.id != exclude and s.status in ("active", "superseded") and s.retrieved_t is None:
                s.status = "active"
                return s.id
        return None

    def _go(self, t: float, to: SessionState, reason: str) -> None:
        if to == self.state:
            return
        self.transitions.append(Transition(t=t, from_state=self.state, to_state=to, reason=reason))
        self.state = to

    # ------------------------------------------------------------------ persistence
    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "state": self.state.value,
            "last_t": self.last_t,
            "current_session_id": self.current_session_id,
            "sessions": [asdict(s) for s in self.sessions],
            "run_activity": self._run_activity,
            "run_start": self._run_start,
            "speed_fix_times": list(self._speed_fix_times),
            "fixes": list(self._fixes),
            "trip": asdict(self._trip) if self._trip else None,
            "stop_start": self._stop_start,
            "candidate_t": self._candidate_t,
            "permissions": self._permissions,
            "config": asdict(self.config),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ParkingStateMachine:
        m = cls(StateMachineConfig(**d.get("config", {})))
        m.state = SessionState(d["state"])
        m.last_t = d["last_t"]
        m.current_session_id = d["current_session_id"]
        m.sessions = [EngineSession(**s) for s in d["sessions"]]
        m._run_activity, m._run_start = d["run_activity"], d["run_start"]
        m._speed_fix_times = deque(d["speed_fix_times"])
        m._fixes = deque(tuple(f) for f in d["fixes"])
        m._trip = _Trip(**d["trip"]) if d["trip"] else None
        m._stop_start, m._candidate_t = d["stop_start"], d["candidate_t"]
        m._permissions = d["permissions"]
        return m


__all__ = [
    "ParkingStateMachine", "StateMachineConfig", "EngineSession", "Transition",
    "MotionEvent", "LocationEvent", "ShortcutEvent", "ManualSaveEvent", "UserCorrectionEvent",
    "NavigationStartedEvent", "PermissionEvent", "TickEvent",
]
