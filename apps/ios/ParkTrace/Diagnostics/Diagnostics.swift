import Foundation
import ParkTraceCore
import SwiftData
import SwiftUI
import UIKit

/// Battery instrumentation for the ≤3 pp/day target. Samples on app wake/foreground only (no timers),
/// so it measures without adding drain. Export as CSV for the pilot analysis (scripts/analyze_battery.py).
enum BatteryLogger {
    private static var url: URL { SharedContainer.url.appendingPathComponent("battery_log.csv") }

    static func sample(_ context: String) {
        UIDevice.current.isBatteryMonitoringEnabled = true
        let level = UIDevice.current.batteryLevel
        guard level >= 0 else { return }
        let line = "\(Int(Date().timeIntervalSince1970)),\(level),\(UIDevice.current.batteryState.rawValue),\(ProcessInfo.processInfo.isLowPowerModeEnabled ? 1 : 0),\(context)\n"
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(Data(line.utf8)); try? h.close() }
        else { try? ("ts,level,state,low_power,context\n" + line).write(to: url, atomically: true, encoding: .utf8) }
    }

    static func exportURL() -> URL { url }
}

/// Tester-only ground truth (spec §23). Not part of production onboarding. Exported in the replay format.
struct GroundTruthEntry: Codable {
    var sessionID: String
    var actualFacility: String
    var actualFloor: String
    var actualZone: String
    var actualSpot: String
    var phonePlacement: String     // pocket | bag | mount | hand
    var networkAvailable: Bool
    var deviceModel: String
    var osVersion: String
    var secondsToReachCar: Int?
    var recordedAt: Date
}

enum GroundTruthStore {
    static var url: URL { SharedContainer.url.appendingPathComponent("ground_truth.jsonl") }
    static func append(_ e: GroundTruthEntry) {
        guard let data = try? JSONEncoder().encode(e) else { return }
        let line = data + Data("\n".utf8)
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line); try? h.close() }
        else { try? line.write(to: url) }
    }
}

struct DiagnosticsView: View {
    @Environment(AppEnvironment.self) private var env
    @Query(sort: \ParkingRecord.parkedAt, order: .reverse) private var all: [ParkingRecord]
    @State private var gt = GroundTruthEntry(sessionID: "", actualFacility: "", actualFloor: "", actualZone: "", actualSpot: "",
                                             phonePlacement: "pocket", networkAvailable: true,
                                             deviceModel: UIDevice.current.model, osVersion: UIDevice.current.systemVersion,
                                             secondsToReachCar: nil, recordedAt: .now)

    var body: some View {
        Form {
            Section("diag.engine") {
                LabeledContent("diag.state", value: env.detector.machine.state.rawValue)
                LabeledContent("diag.sessions", value: "\(env.detector.machine.sessions.count)")
                LabeledContent("diag.dropped", value: "\(env.detector.machine.droppedEvents)")
                ForEach(Array(env.detector.machine.transitions.suffix(15).enumerated()), id: \.offset) { _, t in
                    Text("\(Date(timeIntervalSince1970: t.t).formatted(date: .omitted, time: .standard))  \(t.from.rawValue)→\(t.to.rawValue)  \(t.reason)")
                        .font(.caption.monospaced()).environment(\.layoutDirection, .leftToRight)
                }
            }
            Section("diag.battery") {
                Button("diag.battery.sample") { BatteryLogger.sample("manual") }
                ShareLink("diag.export", item: BatteryLogger.exportURL())
            }
            if let r = all.first {
                Section("diag.ground_truth") {
                    TextField("gt.facility", text: $gt.actualFacility)
                    TextField("gt.floor", text: $gt.actualFloor)
                    TextField("gt.zone", text: $gt.actualZone)
                    TextField("gt.spot", text: $gt.actualSpot)
                    Picker("gt.placement", selection: $gt.phonePlacement) {
                        ForEach(["pocket", "bag", "mount", "hand"], id: \.self) { Text(LocalizedStringKey("gt.placement.\($0)")).tag($0) }
                    }
                    Toggle("gt.network", isOn: $gt.networkAvailable)
                    Button("common.save") { gt.sessionID = r.id; gt.recordedAt = .now; GroundTruthStore.append(gt) }
                    ShareLink("diag.export", item: GroundTruthStore.url)
                }
            }
        }
        .navigationTitle("nav.diagnostics")
        .onAppear { BatteryLogger.sample("diagnostics_open") }
    }
}
