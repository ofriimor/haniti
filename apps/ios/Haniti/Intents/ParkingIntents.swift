import AppIntents
import Foundation
import HanitiCore
import SwiftData

/// Zero-touch path (ADR D-005): users add a Shortcuts personal automation
/// "When CarPlay disconnects -> Save Parking (Haniti)". Apple lists CarPlay among triggers that can
/// run without asking; Bluetooth triggers may still prompt (docs/TECHNICAL_RESEARCH.md §1).
struct SaveParkingIntent: AppIntent {
    static let title: LocalizedStringResource = "intent.save.title"
    static let description = IntentDescription("intent.save.description")
    static let openAppWhenRun = false

    @Parameter(title: "intent.save.trigger", default: .manual)
    var trigger: SaveTrigger

    @MainActor
    func perform() async throws -> some IntentResult & ProvidesDialog {
        let env = AppEnvironment.shared
        let fix = await env.location.oneShotFix()
        if let fix {
            env.detector.ingest(.location(t: fix.timestamp.timeIntervalSince1970, lat: fix.coordinate.latitude,
                                          lon: fix.coordinate.longitude, hAcc: fix.horizontalAccuracy, speed: 0))
        }
        env.detector.ingest(.shortcut(t: Date().timeIntervalSince1970, trigger: trigger.engineValue))
        let dialog: IntentDialog = fix == nil ? "intent.save.done_no_location" : "intent.save.done"
        return .result(dialog: dialog)
    }
}

enum SaveTrigger: String, AppEnum {
    case carplay, bluetooth, manual
    static let typeDisplayRepresentation: TypeDisplayRepresentation = "intent.trigger.type"
    static let caseDisplayRepresentations: [SaveTrigger: DisplayRepresentation] = [
        .carplay: "intent.trigger.carplay", .bluetooth: "intent.trigger.bluetooth", .manual: "intent.trigger.manual",
    ]
    var engineValue: String {
        switch self { case .carplay: "carplay_disconnect"; case .bluetooth: "bluetooth_disconnect"; case .manual: "manual_shortcut" }
    }
}

struct OpenCarIntent: AppIntent {
    static let title: LocalizedStringResource = "intent.open.title"
    static let openAppWhenRun = true
    @MainActor func perform() async throws -> some IntentResult {
        AppEnvironment.shared.route = .guidance
        return .result()
    }
}

struct HanitiShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(intent: SaveParkingIntent(), phrases: ["Save parking in \(.applicationName)", "שמור חניה ב\(.applicationName)"],
                    shortTitle: "intent.save.short", systemImageName: "parkingsign.circle")
        AppShortcut(intent: OpenCarIntent(), phrases: ["Where is my car in \(.applicationName)", "איפה הרכב ב\(.applicationName)"],
                    shortTitle: "intent.open.short", systemImageName: "car")
    }
}
