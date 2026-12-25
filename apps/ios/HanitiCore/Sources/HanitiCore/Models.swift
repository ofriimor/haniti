import Foundation

/// Mirrors backend/app/domain/models.py and packages/contracts/parking_session.schema.json.
public enum SessionState: String, Codable, Sendable, CaseIterable {
    case idle = "IDLE", driving = "DRIVING", parkingCandidate = "PARKING_CANDIDATE", parked = "PARKED"
    case walkingAway = "WALKING_AWAY", returning = "RETURNING", vehicleRetrieved = "VEHICLE_RETRIEVED", unknown = "UNKNOWN"
}

public enum VerificationStatus: String, Codable, Sendable {
    case unknown, estimated, observed, verified
}

public enum EvidenceSource: String, Codable, Sendable {
    case gps, motion, barometer, ocr, user, shortcut, pdr
    case barometerCalibrated = "barometer_calibrated"
    case manualSave = "manual_save"
    case providerLPR = "provider_lpr"
    case facilityMatch = "facility_match"

    public var isDirect: Bool { [.ocr, .user, .providerLPR, .manualSave].contains(self) }
    /// ADR D-007: the only sources allowed to produce a parking-spot value.
    public var mayProduceSpot: Bool { isDirect }
}

public struct FloorValue: Codable, Hashable, Sendable {
    public var label: String
    public var level: Int?
    public init(label: String, level: Int?) { self.label = label; self.level = level }
}

public enum FieldValue: Codable, Hashable, Sendable {
    case text(String)
    case floor(FloorValue)

    public var normalisedKey: String {
        switch self {
        case .text(let s): return s.trimmingCharacters(in: .whitespaces).uppercased()
        case .floor(let f): return "FLOOR|\(f.level.map(String.init) ?? "nil")|\(f.label.uppercased())"
        }
    }
    public var display: String {
        switch self {
        case .text(let s): return s
        case .floor(let f): return f.label
        }
    }
}

public struct Alternative: Codable, Hashable, Sendable {
    public var value: FieldValue
    public var source: EvidenceSource
    public var score: Double
}

public struct FieldEstimate: Codable, Hashable, Sendable {
    public var value: FieldValue?
    public var source: EvidenceSource?
    public var observedAt: Date?
    public var verificationStatus: VerificationStatus
    /// Heuristic until calibrated against pilot ground truth (ADR D-008).
    public var confidence: Double?
    public var confidenceKind: String = "heuristic"
    public var conflicting: Bool = false
    public var alternatives: [Alternative] = []
    public var explanationKey: String?

    public static func unknown(_ key: String? = nil) -> FieldEstimate {
        FieldEstimate(value: nil, source: nil, observedAt: nil, verificationStatus: .unknown, confidence: nil,
                      explanationKey: key)
    }
}

public struct ParkingObservation: Codable, Hashable, Sendable {
    public var field: String
    public var value: FieldValue
    public var source: EvidenceSource
    public var observedAt: Date
    public var confidence: Double
    public var evidenceID: String?

    public init(field: String, value: FieldValue, source: EvidenceSource, observedAt: Date,
                confidence: Double = 1, evidenceID: String? = nil) {
        self.field = field; self.value = value; self.source = source
        self.observedAt = observedAt; self.confidence = confidence; self.evidenceID = evidenceID
    }
}
