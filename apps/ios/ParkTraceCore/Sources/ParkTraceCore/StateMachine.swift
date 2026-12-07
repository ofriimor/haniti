import Foundation

// Swift port of backend/app/domain/state_machine.py. Behaviour is pinned by the shared golden
// traces in packages/contracts/test_vectors/state_machine_cases.json (see StateMachineTests).
// All probabilities are HEURISTIC scores (ADR D-008).

public enum Activity: String, Codable, Sendable { case automotive, walking, running, cycling, stationary, unknown }
public enum MotionConfidence: String, Codable, Sendable { case low, medium, high }

public enum ParkingEvent: Sendable {
    case motion(t: Double, activity: Activity, confidence: MotionConfidence)
    case location(t: Double, lat: Double, lon: Double, hAcc: Double, speed: Double?)
    case shortcut(t: Double, trigger: String)            // carplay_disconnect | bluetooth_disconnect | manual_shortcut
    case manualSave(t: Double, lat: Double?, lon: Double?, hAcc: Double?, vehicleID: String?)
    case userCorrection(t: Double, sessionID: String, action: String)  // not_parked | confirm | retrieved
    case navigationStarted(t: Double)
    case permission(t: Double, location: Bool, motion: Bool)
    case tick(t: Double)

    public var t: Double {
        switch self {
        case .motion(let t, _, _), .location(let t, _, _, _, _), .shortcut(let t, _), .manualSave(let t, _, _, _, _),
             .userCorrection(let t, _, _), .navigationStarted(let t), .permission(let t, _, _), .tick(let t): return t
        }
    }
}

public struct StateMachineConfig: Codable, Sendable {
    public var driveConfirmS = 90.0, drivingSpeedMps = 6.0, speedFixesForDrive = 3
    public var walkConfirmS = 30.0, trafficStopMaxS = 45.0, longStopCandidateS = 300.0
    public var tempStopWindowS = 600.0, tempStopRadiusM = 150.0, reliableFixAccM = 50.0, gpsFreshS = 120.0
    public var garageDriveSpeedMps = 3.0, maxGpsLossUncertaintyM = 400.0, walkAwayM = 40.0, returnRadiusM = 200.0
    public var retrievalRadiusM = 150.0, farTripStartM = 300.0, acceptThreshold = 0.6, busStopsPerKm = 1.5
    public var fixHistoryS = 900.0, singleVehicle = true
    public init() {}
}

public struct EngineSession: Codable, Sendable, Identifiable {
    public var id: String
    public var createdT: Double, parkedT: Double
    public var lat: Double?, lon: Double?, hAcc: Double?
    public var locationSource: String, trigger: String
    public var probability: Double
    public var status = "active"            // active | low_confidence | cancelled | retrieved | superseded
    public var userConfirmed = false
    public var gpsLostBeforeStop = false
    public var reasons: [String] = []
    public var vehicleID: String?
    public var retrievedT: Double?
}

public struct Transition: Codable, Sendable { public var t: Double; public var from: SessionState; public var to: SessionState; public var reason: String }

struct Fix: Codable, Sendable { var t, lat, lon, acc: Double; var speed: Double? }

struct Trip: Codable, Sendable {
    var startT: Double
    var startLat: Double?, startLon: Double?
    var distanceM = 0.0
    var stopCount = 0
    var farFromParkedCar: Bool?
    var lastLat: Double?, lastLon: Double?
}

public final class ParkingStateMachine: Codable {
    public private(set) var config: StateMachineConfig
    public private(set) var state: SessionState = .idle
    public private(set) var lastT: Double?
    public private(set) var sessions: [EngineSession] = []
    public private(set) var currentSessionID: String?
    public private(set) var transitions: [Transition] = []
    public private(set) var droppedEvents = 0

    private var runActivity: Activity?
    private var runStart: Double?
    private var speedFixTimes: [Double] = []
    private var fixes: [Fix] = []
    private var trip: Trip?
    private var stopStart: Double?
    private var candidateT: Double?
    private var permissions = ["location": true, "motion": true]
    private var prevDistanceToCar: Double?
    private var approachCount = 0
    private let makeID: @Sendable () -> String

    enum CodingKeys: String, CodingKey {
        case config, state, lastT, sessions, currentSessionID, droppedEvents, runActivity, runStart, speedFixTimes,
             fixes, trip, stopStart, candidateT, permissions
    }

    public init(config: StateMachineConfig = .init(), makeID: @escaping @Sendable () -> String = { UUID().uuidString }) {
        self.config = config
        self.makeID = makeID
    }

    public required init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        config = try c.decode(StateMachineConfig.self, forKey: .config)
        state = try c.decode(SessionState.self, forKey: .state)
        lastT = try c.decodeIfPresent(Double.self, forKey: .lastT)
        sessions = try c.decode([EngineSession].self, forKey: .sessions)
        currentSessionID = try c.decodeIfPresent(String.self, forKey: .currentSessionID)
        droppedEvents = try c.decode(Int.self, forKey: .droppedEvents)
        runActivity = try c.decodeIfPresent(Activity.self, forKey: .runActivity)
        runStart = try c.decodeIfPresent(Double.self, forKey: .runStart)
        speedFixTimes = try c.decode([Double].self, forKey: .speedFixTimes)
        fixes = try c.decode([Fix].self, forKey: .fixes)
        trip = try c.decodeIfPresent(Trip.self, forKey: .trip)
        stopStart = try c.decodeIfPresent(Double.self, forKey: .stopStart)
        candidateT = try c.decodeIfPresent(Double.self, forKey: .candidateT)
        permissions = try c.decode([String: Bool].self, forKey: .permissions)
        makeID = { UUID().uuidString }
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(config, forKey: .config); try c.encode(state, forKey: .state)
        try c.encodeIfPresent(lastT, forKey: .lastT); try c.encode(sessions, forKey: .sessions)
        try c.encodeIfPresent(currentSessionID, forKey: .currentSessionID); try c.encode(droppedEvents, forKey: .droppedEvents)
        try c.encodeIfPresent(runActivity, forKey: .runActivity); try c.encodeIfPresent(runStart, forKey: .runStart)
        try c.encode(speedFixTimes, forKey: .speedFixTimes); try c.encode(fixes, forKey: .fixes)
        try c.encodeIfPresent(trip, forKey: .trip); try c.encodeIfPresent(stopStart, forKey: .stopStart)
        try c.encodeIfPresent(candidateT, forKey: .candidateT); try c.encode(permissions, forKey: .permissions)
    }

    public var currentSession: EngineSession? { sessions.first { $0.id == currentSessionID } }

    // MARK: - Public API
    @discardableResult
    public func handle(_ event: ParkingEvent) -> [Transition] {
        if let last = lastT, event.t < last { droppedEvents += 1; return [] }
        lastT = event.t
        let before = transitions.count
        switch event {
        case let .motion(t, a, c): onMotion(t, a, c)
        case let .location(t, lat, lon, acc, speed): onLocation(t, lat, lon, acc, speed)
        case let .shortcut(t, trigger): onShortcut(t, trigger)
        case let .manualSave(t, lat, lon, acc, vid): onManualSave(t, lat, lon, acc, vid)
        case let .userCorrection(t, sid, action): onCorrection(t, sid, action)
        case let .navigationStarted(t): if state == .parked || state == .walkingAway { go(t, .returning, "user started guidance") }
        case let .permission(t, loc, mot): onPermission(t, loc, mot)
        case .tick: break
        }
        checkTimers(event.t)
        return Array(transitions[before...])
    }

    // MARK: - Handlers
    private func onPermission(_ t: Double, _ location: Bool, _ motion: Bool) {
        permissions = ["location": location, "motion": motion]
        if !location && !motion { go(t, .unknown, "all sensing permissions denied") }
        else if state == .unknown {
            go(t, currentSession?.status == "active" ? .parked : .idle, "permissions restored")
        }
    }

    private func onMotion(_ t: Double, _ a: Activity, _ c: MotionConfidence) {
        if a == .unknown || c == .low { return }
        guard a != runActivity else { return }
        if runActivity == .stationary, a == .automotive, trip != nil, let ss = stopStart, (10...90).contains(t - ss) {
            trip?.stopCount += 1
        }
        runActivity = a; runStart = t
        if a == .stationary && state == .driving { stopStart = t }
        if a == .automotive { stopStart = nil }
    }

    private func onLocation(_ t: Double, _ lat: Double, _ lon: Double, _ acc: Double, _ speed: Double?) {
        fixes.append(Fix(t: t, lat: lat, lon: lon, acc: acc, speed: speed))
        fixes.removeAll { t - $0.t > config.fixHistoryS }
        if let s = speed, s >= config.drivingSpeedMps, acc <= config.reliableFixAccM { speedFixTimes.append(t) }
        else if let s = speed, s < 1.0 { speedFixTimes.removeAll() }
        speedFixTimes.removeAll { t - $0 > 60 }
        if trip != nil, acc <= config.reliableFixAccM {
            if let ll = trip?.lastLat, let lo = trip?.lastLon {
                trip?.distanceM += Geo.distance(ll, lo, lat, lon)
            } else {
                trip?.startLat = lat; trip?.startLon = lon
                evaluateFarTrip(lat, lon)
            }
            trip?.lastLat = lat; trip?.lastLon = lon
        }
        if [.walkingAway, .parked, .returning].contains(state) { trackWalk(t, lat, lon, acc) }
    }

    private func onShortcut(_ t: Double, _ trigger: String) {
        let prob = ["carplay_disconnect": 0.95, "bluetooth_disconnect": 0.85, "manual_shortcut": 0.97][trigger] ?? 0.85
        _ = commit(t, trigger: "shortcut:\(trigger)", base: prob, reasons: ["shortcut \(trigger)"])
    }

    private func onManualSave(_ t: Double, _ lat: Double?, _ lon: Double?, _ acc: Double?, _ vid: String?) {
        if let lat, let lon { fixes.append(Fix(t: t, lat: lat, lon: lon, acc: acc ?? 30, speed: 0)) }
        if let id = commit(t, trigger: "manual", base: 1.0, reasons: ["user saved parking"], vehicleID: vid),
           let i = sessions.firstIndex(where: { $0.id == id }) {
            sessions[i].userConfirmed = true
        }
    }

    private func onCorrection(_ t: Double, _ sid: String, _ action: String) {
        guard let i = sessions.firstIndex(where: { $0.id == sid }) else { return }
        switch action {
        case "not_parked":
            sessions[i].status = "cancelled"; sessions[i].reasons.append("user: not parked")
            if currentSessionID == sid {
                currentSessionID = previousActive(excluding: sid)
                go(t, currentSessionID != nil ? .parked : .idle, "user rejected session")
            }
        case "confirm":
            sessions[i].userConfirmed = true; sessions[i].probability = max(sessions[i].probability, 0.99)
            if sessions[i].status == "low_confidence" { sessions[i].status = "active"; currentSessionID = sid }
        case "retrieved": retrieve(t, i, "user marked retrieved")
        default: break
        }
    }

    // MARK: - Rules
    private func runLen(_ t: Double) -> Double { runStart.map { t - $0 } ?? 0 }

    private func checkTimers(_ t: Double) {
        let c = config
        let sustained = runActivity
        let drivingEvidence = (sustained == .automotive && runLen(t) >= c.driveConfirmS) || speedFixTimes.count >= c.speedFixesForDrive
        if drivingEvidence && state != .driving && state != .unknown { startDrive(t); return }
        if state == .driving {
            let walking = (sustained == .walking || sustained == .running) && runLen(t) >= c.walkConfirmS
            let stationaryLen = stopStart.map { t - $0 } ?? 0
            if walking { openCandidate(t, "walking after drive"); resolveCandidate(t) }
            else if sustained == .stationary && stationaryLen >= c.longStopCandidateS { openCandidate(t, "long stationary period") }
        } else if state == .parkingCandidate {
            if (sustained == .walking || sustained == .running) && runLen(t) >= c.walkConfirmS { resolveCandidate(t) }
        }
    }

    private func driveStartTime(_ t: Double) -> Double {
        var c = [t]
        if runActivity == .automotive, let rs = runStart { c.append(rs) }
        if let f = speedFixTimes.first { c.append(f) }
        return c.min()!
    }

    private func latestReliableFix(_ t: Double, maxAge: Double?) -> Fix? {
        for f in fixes.reversed() where f.t <= t + 1e-6 && f.acc <= config.reliableFixAccM {
            if let m = maxAge, t - f.t > m { return nil }
            return f
        }
        return nil
    }

    private func fixAt(_ when: Double) -> Fix? { latestReliableFix(when + 5, maxAge: 120) }

    private func near(_ lat: Double?, _ lon: Double?, _ fix: Fix?, _ r: Double) -> Bool? {
        guard let lat, let lon, let fix else { return nil }
        return Geo.distance(lat, lon, fix.lat, fix.lon) <= r
    }

    private func startDrive(_ t: Double) {
        let startFix = fixAt(driveStartTime(t))
        if let cur = currentSession, cur.status == "active", !cur.userConfirmed, cur.trigger == "motion",
           t - cur.parkedT <= config.tempStopWindowS, near(cur.lat, cur.lon, startFix, config.tempStopRadiusM) != false,
           let i = sessions.firstIndex(where: { $0.id == cur.id }) {
            sessions[i].status = "cancelled"
            sessions[i].reasons.append("temporary stop: driving resumed nearby")
            currentSessionID = previousActive(excluding: cur.id)
        }
        if state == .parkingCandidate { candidateT = nil }
        if let cur = currentSession, cur.status == "active", [.returning, .walkingAway, .parked].contains(state),
           let i = sessions.firstIndex(where: { $0.id == cur.id }) {
            if near(cur.lat, cur.lon, startFix, config.retrievalRadiusM) == true || state == .returning {
                retrieve(t, i, "drive started at the car")
            }
        }
        trip = Trip(startT: t)
        if let f = startFix {
            trip?.startLat = f.lat; trip?.startLon = f.lon; trip?.lastLat = f.lat; trip?.lastLon = f.lon
            evaluateFarTrip(f.lat, f.lon)
        }
        stopStart = nil
        go(t, .driving, "sustained driving evidence")
    }

    private func openCandidate(_ t: Double, _ reason: String) {
        guard state != .parkingCandidate else { return }
        speedFixTimes.removeAll()
        if let ss = stopStart { candidateT = ss }
        else if runActivity == .walking || runActivity == .running, let rs = runStart { candidateT = rs }
        else { candidateT = t }
        go(t, .parkingCandidate, reason)
    }

    private func resolveCandidate(_ t: Double) {
        var prob = 0.55
        var reasons = ["motion: drive then walk"]
        if let tr = trip {
            if (candidateT ?? t) - tr.startT >= 300 { prob += 0.15; reasons.append("drive >= 5 min") }
            let km = tr.distanceM / 1000
            if km >= 2, Double(tr.stopCount) / km >= config.busStopsPerKm { prob -= 0.25; reasons.append("frequent stops (bus-like)") }
            if tr.farFromParkedCar == true && config.singleVehicle {
                prob -= 0.35; reasons.append("trip began far from your parked car (passenger/taxi?)")
            }
        }
        if runLen(t) >= 60 { prob += 0.10; reasons.append("walked >= 60 s") }
        let walkT = (runActivity == .walking || runActivity == .running) ? runStart : nil
        _ = commit(candidateT ?? t, trigger: "motion", base: prob, reasons: reasons, now: t, walkT: walkT)
        trip = nil
    }

    private func parkedFix(_ stopT: Double, _ walkT: Double?) -> Fix? {
        if let w = walkT, w > stopT {
            let window = fixes.filter { $0.t >= stopT - 1e-6 && $0.t <= w + 1e-6 && $0.acc <= config.reliableFixAccM && ($0.speed ?? 0) < 2 }
            if let best = window.min(by: { $0.acc < $1.acc }) { return best }
        }
        return latestReliableFix(stopT, maxAge: nil)
    }

    private func commit(_ t: Double, trigger: String, base: Double, reasons inReasons: [String],
                        vehicleID: String? = nil, now: Double? = nil, walkT: Double? = nil) -> String? {
        let c = config
        let now = now ?? t
        var reasons = inReasons
        let fix = trigger == "motion" ? parkedFix(t, walkT) : latestReliableFix(t, maxAge: nil)
        let gpsLost = fix == nil || (t - fix!.t) > c.gpsFreshS
        var lat: Double?, lon: Double?, acc: Double?
        var src = "none"
        if let f = fix {
            acc = f.acc
            if gpsLost {
                acc = min(f.acc + (t - f.t) * c.garageDriveSpeedMps, c.maxGpsLossUncertaintyM)
                reasons.append("GPS lost before stop: last reliable fix used")
            }
            lat = f.lat; lon = f.lon; src = gpsLost ? "gps_last_reliable" : "gps"
        } else { reasons.append("no reliable location") }
        let prob = max(0.02, min(trigger == "manual" ? 1.0 : 0.99, base))
        var s = EngineSession(id: makeID(), createdT: now, parkedT: t, lat: lat, lon: lon, hAcc: acc, locationSource: src,
                              trigger: trigger, probability: (prob * 1000).rounded() / 1000, gpsLostBeforeStop: gpsLost,
                              reasons: reasons, vehicleID: vehicleID)
        let cur = currentSession
        let replace: Bool
        if cur == nil || cur!.status != "active" { replace = true }
        else if trigger != "motion" { replace = true }
        else if cur!.userConfirmed || cur!.trigger != "motion" { replace = prob >= 0.8 }
        else { replace = prob >= c.acceptThreshold }
        if !replace { s.status = "low_confidence"; s.reasons.append("kept previous reliable session") }
        sessions.append(s)
        if replace {
            if let cur, cur.status == "active", let i = sessions.firstIndex(where: { $0.id == cur.id }) { sessions[i].status = "superseded" }
            currentSessionID = s.id
            prevDistanceToCar = nil; approachCount = 0
            go(now, .parked, "session committed (\(trigger))")
        } else {
            go(now, cur?.status == "active" ? .parked : .idle, "weak candidate stored without replacing current session")
        }
        candidateT = nil
        return s.id
    }

    private func retrieve(_ t: Double, _ i: Int, _ reason: String) {
        sessions[i].status = "retrieved"; sessions[i].retrievedT = t; sessions[i].reasons.append(reason)
        go(t, .vehicleRetrieved, reason)
    }

    private func trackWalk(_ t: Double, _ lat: Double, _ lon: Double, _ acc: Double) {
        guard let cur = currentSession, let clat = cur.lat, let clon = cur.lon, acc <= config.reliableFixAccM else { return }
        let d = Geo.distance(clat, clon, lat, lon)
        if state == .parked && d > config.walkAwayM { go(t, .walkingAway, "moved away from vehicle") }
        else if state == .walkingAway, let prev = prevDistanceToCar {
            if d < prev - 5 && d < config.returnRadiusM {
                approachCount += 1
                if approachCount >= 2 { go(t, .returning, "approaching vehicle") }
            } else { approachCount = 0 }
        }
        prevDistanceToCar = d
    }

    private func evaluateFarTrip(_ lat: Double, _ lon: Double) {
        guard trip != nil, let cur = currentSession, cur.status == "active", let clat = cur.lat, let clon = cur.lon else { return }
        trip?.farFromParkedCar = Geo.distance(clat, clon, lat, lon) > config.farTripStartM
    }

    private func previousActive(excluding id: String) -> String? {
        for i in sessions.indices.reversed() where sessions[i].id != id && ["active", "superseded"].contains(sessions[i].status)
            && sessions[i].retrievedT == nil {
            sessions[i].status = "active"
            return sessions[i].id
        }
        return nil
    }

    private func go(_ t: Double, _ to: SessionState, _ reason: String) {
        guard to != state else { return }
        transitions.append(Transition(t: t, from: state, to: to, reason: reason))
        state = to
    }
}
