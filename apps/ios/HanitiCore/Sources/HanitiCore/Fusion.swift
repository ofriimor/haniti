import Foundation

// Port of backend/app/localization/fusion.py (field-level evidence fusion).

public enum Fusion {
    public static let sourcePrior: [EvidenceSource: Double] = [
        .user: 0.98, .manualSave: 0.9, .providerLPR: 0.95, .ocr: 0.9, .barometerCalibrated: 0.7, .barometer: 0.4,
        .gps: 0.8, .shortcut: 0.85, .facilityMatch: 0.6, .pdr: 0.35, .motion: 0.5,
    ]
    static let halfLife: [EvidenceSource: Double] = [.providerLPR: 6 * 3600, .facilityMatch: 24 * 3600]
    static let defaultHalfLife = 72.0 * 3600
    static let conflictRatio = 0.6

    static func decay(_ o: ParkingObservation, now: Date) -> Double {
        if o.source == .user { return 1 }
        let age = max(0, now.timeIntervalSince(o.observedAt))
        return pow(0.5, age / (halfLife[o.source] ?? defaultHalfLife))
    }

    static func score(_ o: ParkingObservation, _ now: Date) -> Double {
        (sourcePrior[o.source] ?? 0.3) * min(1, max(0, o.confidence)) * decay(o, now: now)
    }

    public static func fuse(field: String, _ all: [ParkingObservation], now: Date = .now) -> FieldEstimate {
        var obs = all.filter { $0.field == field }
        if field == "spot" { obs = obs.filter { $0.source.mayProduceSpot } }   // ADR D-007
        guard !obs.isEmpty else { return .unknown("field.unknown.no_evidence") }

        if let u = obs.filter({ $0.source == .user }).max(by: { $0.observedAt < $1.observedAt }) {
            let others = obs.filter { $0.value.normalisedKey != u.value.normalisedKey }
            return FieldEstimate(value: u.value, source: .user, observedAt: u.observedAt, verificationStatus: .verified,
                                 confidence: sourcePrior[.user], alternatives: alternatives(others, now),
                                 explanationKey: "field.explain.user")
        }
        var support: [String: Double] = [:]
        var groups: [String: [ParkingObservation]] = [:]
        for o in obs { support[o.value.normalisedKey, default: 0] += score(o, now); groups[o.value.normalisedKey, default: []].append(o) }
        let ranked = support.sorted { $0.value > $1.value }
        let (winKey, winSupport) = ranked[0]
        let runner = ranked.count > 1 ? ranked[1].value : 0
        let win = groups[winKey]!
        let best = win.max { (sourcePrior[$0.source] ?? 0, $0.observedAt) < (sourcePrior[$1.source] ?? 0, $1.observedAt) }!

        let direct = win.filter { $0.source.isDirect }
        let directSources = Set(direct.map(\.source))
        let directEvidence = Set(direct.compactMap(\.evidenceID))
        var status: VerificationStatus = directSources.count >= 2 || directEvidence.count >= 2 ? .verified
            : !direct.isEmpty ? .observed : .estimated
        let conflicting = runner > 0 && runner / winSupport >= conflictRatio
        var key = "field.explain.\(best.source.rawValue)"
        if conflicting { status = .estimated; key = "field.explain.conflict" }
        let pSupport = 1 - win.reduce(1.0) { $0 * (1 - min(0.99, score($1, now))) }
        let total = support.values.reduce(0, +)
        let losers = groups.filter { $0.key != winKey }.flatMap(\.value)
        return FieldEstimate(value: best.value, source: best.source, observedAt: win.map(\.observedAt).max(),
                             verificationStatus: status, confidence: ((pSupport * winSupport / total) * 1000).rounded() / 1000,
                             conflicting: conflicting, alternatives: alternatives(losers, now), explanationKey: key)
    }

    static func alternatives(_ obs: [ParkingObservation], _ now: Date) -> [Alternative] {
        var seen: [String: Alternative] = [:]
        for o in obs {
            let sc = score(o, now)
            if (seen[o.value.normalisedKey]?.score ?? -1) < sc { seen[o.value.normalisedKey] = Alternative(value: o.value, source: o.source, score: sc) }
        }
        return Array(seen.values.sorted { $0.score > $1.score }.prefix(3))
    }

    /// Floor: calibrated barometer is fused; uncalibrated displacement is never turned into a label.
    public static func floorObservation(_ e: FloorEstimate, at date: Date) -> ParkingObservation? {
        guard e.available, e.calibrated, let label = e.levelLabel else { return nil }
        return ParkingObservation(field: "floor", value: .floor(FloorValue(label: label, level: e.level)), source: .barometerCalibrated,
                           observedAt: date, confidence: e.probability ?? 0.5)
    }
}

/// Indoor guidance capability levels (spec §13).
public enum GuidanceLevel: String, Codable, Sendable { case verifiedMap = "A_verified_map", recordedRoute = "B_recorded_route", landmarks = "C_landmarks", none }

public func chooseGuidanceLevel(verifiedGraph: Bool, indoorPositionKnown: Bool, recordedRoute: Bool, hasLandmarks: Bool) -> (GuidanceLevel, [String]) {
    var reasons: [String] = []
    if verifiedGraph && indoorPositionKnown { return (.verifiedMap, reasons) }
    reasons.append(verifiedGraph ? "guidance.reason.position_unknown" : "guidance.reason.no_map")
    if recordedRoute { return (.recordedRoute, reasons) }
    reasons.append("guidance.reason.no_route")
    if hasLandmarks { return (.landmarks, reasons) }
    reasons.append("guidance.reason.no_landmarks")
    return (.none, reasons)
}
