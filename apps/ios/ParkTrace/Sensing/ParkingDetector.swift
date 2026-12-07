import CoreLocation
import Foundation
import ParkTraceCore
import SwiftData

/// Bridges iOS sensors to the deterministic ParkingStateMachine and persists results.
/// The machine state is saved after every batch so app termination / reboot loses nothing.
@MainActor
final class ParkingDetector {
    private(set) var machine: ParkingStateMachine
    private let location: LocationService
    private let motion = MotionService()
    private let altimeter = AltimeterService()
    private let context: ModelContext
    private let notifications: NotificationPolicy
    private var lastHistoryQuery = Date.now.addingTimeInterval(-3600)
    var onChange: (() -> Void)?

    init(context: ModelContext, location: LocationService, notifications: NotificationPolicy) {
        self.context = context
        self.location = location
        self.notifications = notifications
        if let data = try? Data(contentsOf: SharedContainer.machineState),
           let m = try? JSONDecoder().decode(ParkingStateMachine.self, from: data) {
            machine = m
        } else {
            machine = ParkingStateMachine()
        }
        location.onFix = { [weak self] loc in self?.ingest(.location(t: loc.timestamp.timeIntervalSince1970,
                                                                       lat: loc.coordinate.latitude, lon: loc.coordinate.longitude,
                                                                       hAcc: loc.horizontalAccuracy,
                                                                       speed: loc.speed >= 0 ? loc.speed : nil)) }
        location.onWake = { [weak self] in Task { await self?.backfillMotion() } }
        location.onAuthorizationChange = { [weak self] _ in self?.reportPermissions() }
    }

    func start() {
        reportPermissions()
        location.startPassiveMonitoring()
        motion.start { [weak self] e in Task { @MainActor in self?.ingest(e) } }
    }

    func reportPermissions() {
        let loc = [.authorizedAlways, .authorizedWhenInUse].contains(location.authorization)
        let mot = MotionService.authorization == .authorized
        ingest(.permission(t: Date().timeIntervalSince1970, location: loc, motion: mot))
    }

    /// After a background wake, replay missed motion history so the drive->walk transition is found.
    func backfillMotion() async {
        let now = Date.now
        let events = await motion.history(from: lastHistoryQuery, to: now)
        lastHistoryQuery = now
        for e in events.sorted(by: { $0.t < $1.t }) { ingest(e) }
    }

    func ingest(_ event: ParkingEvent) {
        let before = machine.state
        let previousIDs = Set(machine.sessions.map(\.id))
        let transitions = machine.handle(event)
        guard !transitions.isEmpty || machine.sessions.count != previousIDs.count else { return }
        if before != .driving && machine.state == .driving {
            location.startDriveTracking(); altimeter.start()
        }
        if before == .driving && machine.state != .driving && machine.state != .parkingCandidate {
            location.stopDriveTracking()
        }
        for s in machine.sessions where !previousIDs.contains(s.id) { persistNew(s) }
        syncStatuses()
        save()
        onChange?()
    }

    private func persistNew(_ s: EngineSession) {
        let rec = ParkingRecord(id: s.id, parkedAt: Date(timeIntervalSince1970: s.parkedT), lat: s.lat, lon: s.lon,
                                hAccM: s.hAcc, locationSource: s.locationSource, trigger: s.trigger,
                                probability: s.probability, status: s.status, vehicleID: s.vehicleID)
        if s.status != "low_confidence", s.trigger == "motion" || s.trigger.hasPrefix("shortcut") {
            // Floor (experimental): only if the altimeter ran through the descent.
            let walkT = s.createdT - 30
            let entryT = s.gpsLostBeforeStop ? max(s.parkedT - 600, (altimeter.samples.first?.t ?? s.parkedT)) : s.parkedT - 60
            let est = FloorEstimator.estimate(altimeter.samples, entryT: entryT, stopT: s.parkedT, walkStartT: walkT,
                                              profile: GarageProfiles.profile(near: s.lat, s.lon))
            rec.displacementM = est.displacementM
            rec.displacementSigmaM = est.sigmaM
            if let o = Fusion.floorObservation(est, at: Date(timeIntervalSince1970: s.parkedT)) { rec.observations = [o] }
            altimeter.stop()
        }
        context.insert(rec)
        if s.status == "active" {
            WidgetSnapshot.write(from: rec, hideDetails: AppSettings.hideWidgetDetails)
            notifications.parkingSaved(rec)
        }
    }

    private func syncStatuses() {
        for s in machine.sessions {
            let id = s.id
            if let rec = try? context.fetch(FetchDescriptor<ParkingRecord>(predicate: #Predicate { $0.id == id })).first,
               rec.status != s.status {
                rec.status = s.status
                if s.status == "retrieved" { rec.retrievedAt = s.retrievedT.map(Date.init(timeIntervalSince1970:)) }
            }
        }
    }

    private func save() {
        try? context.save()
        if let data = try? JSONEncoder().encode(machine) {
            try? data.write(to: SharedContainer.machineState, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        }
    }
}

/// Garage-specific floor heights (P1 learning). Empty until the user confirms floors in a garage.
enum GarageProfiles {
    static func profile(near lat: Double?, _ lon: Double?) -> GarageProfile? { nil }
}
