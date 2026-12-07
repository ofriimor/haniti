import Foundation

// Port of backend/app/localization/floor.py — EXPERIMENTAL (P1). Relative altitude only.

public struct AltitudeSample: Codable, Sendable { public var t: Double; public var relAltM: Double
    public init(t: Double, relAltM: Double) { self.t = t; self.relAltM = relAltM } }

public struct GarageLevel: Codable, Sendable, Hashable { public var label: String; public var level: Int?; public var heightM: Double
    public init(label: String, level: Int?, heightM: Double) { self.label = label; self.level = level; self.heightM = heightM } }

public struct GarageProfile: Codable, Sendable {
    public var facilityID: String
    public var entryLevelLabel: String
    public var levels: [GarageLevel]
    public var source: String = "user_calibrated"
    public init(facilityID: String, entryLevelLabel: String, levels: [GarageLevel], source: String = "user_calibrated") {
        self.facilityID = facilityID; self.entryLevelLabel = entryLevelLabel; self.levels = levels; self.source = source
    }
}

public struct FloorEstimate: Sendable {
    public var available: Bool
    public var displacementM: Double?
    public var sigmaM: Double?
    public var levelLabel: String?
    public var level: Int?
    public var probability: Double?
    public var levelsRange: ClosedRange<Int>?
    public var calibrated = false
    public var reasonKey: String
}

public enum FloorEstimator {
    public static let defaultFloorHeightBand = (2.6, 3.8)
    static let sensorNoiseM = 0.6, driftMPerMin = 0.15

    static func smooth(_ s: [AltitudeSample], window: Int = 5) -> [AltitudeSample] {
        guard !s.isEmpty else { return [] }
        let half = window / 2
        let med = s.indices.map { i -> AltitudeSample in
            let w = s[max(0, i - half)...min(s.count - 1, i + half)].map(\.relAltM).sorted()
            let m = w.count % 2 == 1 ? w[w.count / 2] : (w[w.count / 2 - 1] + w[w.count / 2]) / 2
            return AltitudeSample(t: s[i].t, relAltM: m)
        }
        var ema = med[0].relAltM
        return med.map { ema = 0.4 * $0.relAltM + 0.6 * ema; return AltitudeSample(t: $0.t, relAltM: ema) }
    }

    static func median(_ xs: [Double]) -> Double? {
        guard !xs.isEmpty else { return nil }
        let s = xs.sorted(); let n = s.count
        return n % 2 == 1 ? s[n / 2] : (s[n / 2 - 1] + s[n / 2]) / 2
    }

    static func windowMedian(_ s: [AltitudeSample], _ t0: Double, _ t1: Double) -> Double? {
        median(s.filter { $0.t >= t0 && $0.t <= t1 }.map(\.relAltM))
    }

    static func normCDF(_ x: Double) -> Double {
        if x == .infinity { return 1 }
        if x == -.infinity { return 0 }
        return 0.5 * (1 + erf(x / 2.0.squareRoot()))
    }

    /// Vehicle altitude = stationary window [stop, walkStart]; samples after walking starts are the PERSON (excluded).
    public static func estimate(_ samples: [AltitudeSample]?, entryT: Double, stopT: Double, walkStartT: Double,
                                profile: GarageProfile? = nil, referenceWindowS: Double = 20) -> FloorEstimate {
        guard let samples, !samples.isEmpty else { return FloorEstimate(available: false, reasonKey: "floor.reason.no_barometer") }
        let walkT = max(walkStartT, stopT)
        let s = smooth(samples.sorted { $0.t < $1.t })
        guard let ref = windowMedian(s, entryT - referenceWindowS, entryT) else {
            return FloorEstimate(available: false, reasonKey: "floor.reason.no_reference")
        }
        guard let veh = (walkT > stopT ? windowMedian(s, stopT, walkT) : nil) ?? windowMedian(s, stopT - 10, stopT) else {
            return FloorEstimate(available: false, reasonKey: "floor.reason.no_samples_at_stop")
        }
        let disp = veh - ref
        let minutes = max(0, (stopT - entryT) / 60)
        let sigma = (sensorNoiseM * sensorNoiseM + pow(driftMPerMin * minutes, 2)).squareRoot()
        guard let profile else {
            let (lo, hi) = defaultFloorHeightBand
            let range: ClosedRange<Int>
            if abs(disp) < max(1.2, 2 * sigma) { range = 0...0 }
            else { let a = Int((disp / hi).rounded()), b = Int((disp / lo).rounded()); range = min(a, b)...max(a, b) }
            return FloorEstimate(available: true, displacementM: disp, sigmaM: sigma, levelsRange: range, calibrated: false,
                                 reasonKey: "floor.reason.uncalibrated")
        }
        let levels = profile.levels.sorted { $0.heightM < $1.heightM }
        var best: (GarageLevel, Double)?
        for (i, lv) in levels.enumerated() {
            let lo = i == 0 ? -Double.infinity : (levels[i - 1].heightM + lv.heightM) / 2
            let hi = i == levels.count - 1 ? Double.infinity : (lv.heightM + levels[i + 1].heightM) / 2
            let p = normCDF((hi - disp) / sigma) - normCDF((lo - disp) / sigma)
            if best == nil || p > best!.1 { best = (lv, p) }
        }
        return FloorEstimate(available: true, displacementM: disp, sigmaM: sigma, levelLabel: best?.0.label, level: best?.0.level,
                             probability: best?.1, calibrated: true, reasonKey: "floor.reason.calibrated")
    }
}
