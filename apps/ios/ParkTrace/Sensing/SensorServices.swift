import CoreLocation
import CoreMotion
import Foundation
import ParkTraceCore

/// Platform facts this file relies on (verified in docs/TECHNICAL_RESEARCH.md):
/// * No third-party API observes car Bluetooth/CarPlay disconnect -> we never claim to.
/// * CMMotionActivityManager can be queried retroactively (history) after a background wake.
/// * CMAltimeter has NO history: altitude only exists while updates are running.
/// * CLLocationUpdate.liveUpdates + CLBackgroundActivitySession (iOS 17) deliver updates in background
///   with a visible indicator; significant-change monitoring wakes a terminated app.

@MainActor
final class LocationService: NSObject, CLLocationManagerDelegate {
    private let manager = CLLocationManager()
    private var liveTask: Task<Void, Never>?
    private var backgroundSession: CLBackgroundActivitySession?
    var onFix: ((CLLocation) -> Void)?
    var onWake: (() -> Void)?
    var onAuthorizationChange: ((CLAuthorizationStatus) -> Void)?

    override init() {
        super.init()
        manager.delegate = self
    }

    var authorization: CLAuthorizationStatus { manager.authorizationStatus }

    func requestWhenInUse() { manager.requestWhenInUseAuthorization() }
    func requestAlways() { manager.requestAlwaysAuthorization() }

    /// Low-power wake source: lets iOS relaunch us when the user starts moving somewhere else.
    func startPassiveMonitoring() {
        guard CLLocationManager.significantLocationChangeMonitoringAvailable() else { return }
        manager.startMonitoringSignificantLocationChanges()
        manager.startMonitoringVisits()
    }

    /// High-accuracy updates only while a drive is in progress (battery principle #7).
    func startDriveTracking() {
        guard liveTask == nil else { return }
        if manager.authorizationStatus == .authorizedAlways { backgroundSession = CLBackgroundActivitySession() }
        liveTask = Task { [weak self] in
            do {
                for try await update in CLLocationUpdate.liveUpdates(.automotiveNavigation) {
                    if let loc = update.location { self?.onFix?(loc) }
                }
            } catch { /* stream ended; detector falls back to passive monitoring */ }
        }
    }

    func stopDriveTracking() {
        liveTask?.cancel(); liveTask = nil
        backgroundSession?.invalidate(); backgroundSession = nil
    }

    /// One fresh fix for SaveParkingIntent / manual save (timeout -> last known location).
    func oneShotFix(timeout: Duration = .seconds(8)) async -> CLLocation? {
        await withTaskGroup(of: CLLocation?.self) { group in
            group.addTask {
                do {
                    for try await u in CLLocationUpdate.liveUpdates() {
                        if let l = u.location, l.horizontalAccuracy > 0, l.horizontalAccuracy <= 65 { return l }
                    }
                } catch {}
                return nil
            }
            group.addTask { try? await Task.sleep(for: timeout); return nil }
            let first = await group.next() ?? nil
            group.cancelAll()
            return first ?? manager.location
        }
    }

    nonisolated func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        Task { @MainActor in
            locations.forEach { self.onFix?($0) }
            self.onWake?()
        }
    }

    nonisolated func locationManager(_ manager: CLLocationManager, didVisit visit: CLVisit) {
        Task { @MainActor in self.onWake?() }
    }

    nonisolated func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) {
        Task { @MainActor in self.onAuthorizationChange?(manager.authorizationStatus) }
    }
}

final class MotionService {
    private let manager = CMMotionActivityManager()
    private let queue = OperationQueue()

    static var isAvailable: Bool { CMMotionActivityManager.isActivityAvailable() }
    static var authorization: CMAuthorizationStatus { CMMotionActivityManager.authorizationStatus() }

    func start(_ handler: @escaping (ParkingEvent) -> Void) {
        guard Self.isAvailable else { return }
        manager.startActivityUpdates(to: queue) { a in
            if let a { handler(Self.event(a)) }
        }
    }

    func stop() { manager.stopActivityUpdates() }

    /// Retroactive history (e.g. after a significant-change wake) so drive->walk is not missed.
    func history(from: Date, to: Date) async -> [ParkingEvent] {
        guard Self.isAvailable else { return [] }
        return await withCheckedContinuation { cont in
            manager.queryActivityStarting(from: from, to: to, to: queue) { acts, _ in
                cont.resume(returning: (acts ?? []).map(Self.event))
            }
        }
    }

    static func event(_ a: CMMotionActivity) -> ParkingEvent {
        let activity: Activity = a.automotive ? .automotive : a.walking ? .walking : a.running ? .running
            : a.cycling ? .cycling : a.stationary ? .stationary : .unknown
        let conf: MotionConfidence = switch a.confidence { case .high: .high; case .medium: .medium; default: .low }
        return .motion(t: a.startDate.timeIntervalSince1970, activity: activity, confidence: conf)
    }
}

final class AltimeterService {
    private let altimeter = CMAltimeter()
    private let queue = OperationQueue()
    private(set) var samples: [AltitudeSample] = []
    private var baseline: Date?

    static var isAvailable: Bool { CMAltimeter.isRelativeAltitudeAvailable() }

    func start() {
        guard Self.isAvailable, baseline == nil else { return }
        baseline = .now
        samples.removeAll()
        altimeter.startRelativeAltitudeUpdates(to: queue) { [weak self] data, _ in
            guard let data, let self else { return }
            // CMAltitudeData.timestamp is seconds since boot; convert using wall clock at delivery.
            self.samples.append(AltitudeSample(t: Date().timeIntervalSince1970, relAltM: data.relativeAltitude.doubleValue))
            if self.samples.count > 5000 { self.samples.removeFirst(1000) }  // bounded memory, never uploaded
        }
    }

    func stop() { altimeter.stopRelativeAltitudeUpdates(); baseline = nil }
}
