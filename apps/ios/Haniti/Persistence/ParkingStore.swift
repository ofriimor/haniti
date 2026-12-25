import Foundation
import HanitiCore
import SwiftData
import WidgetKit

/// Local-first persistence (SwiftData). The phone is the source of truth; server sync is opt-in.
@Model
final class ParkingRecord {
    @Attribute(.unique) var id: String
    var parkedAt: Date
    var createdAt: Date
    var lat: Double?
    var lon: Double?
    var hAccM: Double?
    var locationSource: String
    var trigger: String
    var probability: Double
    var status: String
    var vehicleID: String?
    var facilityName: String?
    var facilityAddress: String?
    var photoFilename: String?
    var observationsJSON: Data
    var displacementM: Double?
    var displacementSigmaM: Double?
    var notificationSent: Bool
    var retrievedAt: Date?

    init(id: String, parkedAt: Date, lat: Double?, lon: Double?, hAccM: Double?, locationSource: String,
         trigger: String, probability: Double, status: String = "active", vehicleID: String? = nil) {
        self.id = id; self.parkedAt = parkedAt; self.createdAt = .now; self.lat = lat; self.lon = lon; self.hAccM = hAccM
        self.locationSource = locationSource; self.trigger = trigger; self.probability = probability; self.status = status
        self.vehicleID = vehicleID; self.observationsJSON = Data("[]".utf8); self.notificationSent = false
    }

    var observations: [ParkingObservation] {
        get { (try? JSONDecoder().decode([ParkingObservation].self, from: observationsJSON)) ?? [] }
        set { observationsJSON = (try? JSONEncoder().encode(newValue)) ?? Data("[]".utf8) }
    }

    func estimate(_ field: String) -> FieldEstimate { Fusion.fuse(field: field, observations) }
}

@Model
final class VehicleRecord {
    @Attribute(.unique) var id: String
    var nickname: String
    var createdAt: Date
    init(nickname: String) { id = UUID().uuidString; self.nickname = nickname; createdAt = .now }
}

enum SharedContainer {
    static let appGroup = "group.com.haniti.shared"
    static var url: URL {
        FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: appGroup)
            ?? FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
    }
    static var photos: URL {
        let u = url.appendingPathComponent("Photos", isDirectory: true)
        try? FileManager.default.createDirectory(at: u, withIntermediateDirectories: true,
                                                 attributes: [.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication])
        return u
    }
    static var machineState: URL { url.appendingPathComponent("state_machine.json") }
    static var defaults: UserDefaults { UserDefaults(suiteName: appGroup) ?? .standard }
}

/// Small, privacy-filtered snapshot the widget reads (widgets cannot query SwiftData cheaply).
struct WidgetSnapshot: Codable {
    var parkedAt: Date?
    var facility: String?
    var floor: String?
    var zone: String?
    var spot: String?
    var floorIsEstimate: Bool
    var hideDetails: Bool

    static let key = "widget.snapshot.v1"

    static func write(from r: ParkingRecord?, hideDetails: Bool) {
        let snap: WidgetSnapshot
        if let r {
            let f = r.estimate("floor")
            snap = WidgetSnapshot(parkedAt: r.parkedAt, facility: r.facilityName, floor: f.value?.display,
                                  zone: r.estimate("zone").value?.display, spot: r.estimate("spot").value?.display,
                                  floorIsEstimate: f.verificationStatus == .estimated, hideDetails: hideDetails)
        } else {
            snap = WidgetSnapshot(floorIsEstimate: false, hideDetails: hideDetails)
        }
        SharedContainer.defaults.set(try? JSONEncoder().encode(snap), forKey: key)
        WidgetCenter.shared.reloadTimelines(ofKind: "HanitiWidget")  // a request; OS budgets reloads
    }

    static func read() -> WidgetSnapshot? {
        guard let d = SharedContainer.defaults.data(forKey: key) else { return nil }
        return try? JSONDecoder().decode(WidgetSnapshot.self, from: d)
    }
}

enum DataDeletion {
    /// User-controlled deletion: removes every local record, photo and the engine state.
    @MainActor static func deleteAll(context: ModelContext) throws {
        try context.delete(model: ParkingRecord.self)
        try context.delete(model: VehicleRecord.self)
        try context.save()
        try? FileManager.default.removeItem(at: SharedContainer.photos)
        try? FileManager.default.removeItem(at: SharedContainer.machineState)
        SharedContainer.defaults.removeObject(forKey: WidgetSnapshot.key)
        WidgetCenter.shared.reloadAllTimelines()
    }

    /// Retention: drop retrieved/cancelled sessions older than `days` (default 90).
    @MainActor static func applyRetention(context: ModelContext, days: Int = 90) throws {
        let cutoff = Calendar.current.date(byAdding: .day, value: -days, to: .now)!
        let old = try context.fetch(FetchDescriptor<ParkingRecord>(predicate: #Predicate { $0.parkedAt < cutoff && $0.status != "active" }))
        for r in old {
            if let p = r.photoFilename { try? FileManager.default.removeItem(at: SharedContainer.photos.appendingPathComponent(p)) }
            context.delete(r)
        }
        try context.save()
    }
}
