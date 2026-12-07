import ParkTraceCore
import SwiftData
import SwiftUI

enum Route: Hashable { case current, guidance, photo, history, settings, diagnostics }

enum AppSettings {
    private static var d: UserDefaults { SharedContainer.defaults }
    static var onboardingDone: Bool { get { d.bool(forKey: "onboarding.done") } set { d.set(newValue, forKey: "onboarding.done") } }
    /// Lock-screen privacy: default hides floor/spot on widgets until the user opts in.
    static var hideWidgetDetails: Bool { get { d.object(forKey: "widget.hide") as? Bool ?? true } set { d.set(newValue, forKey: "widget.hide") } }
    static var photoPromptEnabled: Bool { get { d.object(forKey: "notify.photo") as? Bool ?? true } set { d.set(newValue, forKey: "notify.photo") } }
    static var serverSyncEnabled: Bool { get { d.bool(forKey: "sync.enabled") } set { d.set(newValue, forKey: "sync.enabled") } }
    static var testerMode: Bool { get { d.bool(forKey: "tester.mode") } set { d.set(newValue, forKey: "tester.mode") } }
}

/// Single owner of long-lived services (App Intents run in-process and need the same detector).
@MainActor
@Observable
final class AppEnvironment {
    static let shared = AppEnvironment()
    let container: ModelContainer
    let location = LocationService()
    let notifications = NotificationPolicy()
    let detector: ParkingDetector
    var route: Route = .current
    var revision = 0   // bumps on every engine change so views refresh

    private init() {
        let config = ModelConfiguration(groupContainer: .identifier(SharedContainer.appGroup))
        do {
            container = try ModelContainer(for: ParkingRecord.self, VehicleRecord.self, configurations: config)
        } catch {
            // Never lose the ability to show the last session: fall back to in-memory store and surface the error.
            container = try! ModelContainer(for: ParkingRecord.self, VehicleRecord.self,
                                            configurations: ModelConfiguration(isStoredInMemoryOnly: true))
        }
        detector = ParkingDetector(context: container.mainContext, location: location, notifications: notifications)
        detector.onChange = { [weak self] in self?.revision += 1 }
    }
}

@main
struct ParkTraceApp: App {
    @State private var env = AppEnvironment.shared

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(env)
                .modelContainer(env.container)
                .onAppear { env.detector.start() }
                .onOpenURL { url in if url.host == "guidance" { env.route = .guidance } }
        }
    }
}

struct RootView: View {
    @Environment(AppEnvironment.self) private var env
    @State private var showOnboarding = !AppSettings.onboardingDone

    var body: some View {
        @Bindable var env = env
        NavigationStack {
            CurrentParkingView()   // the default screen — no tabs to dig through (spec §20)
                .navigationDestination(for: Route.self) { r in
                    switch r {
                    case .guidance: ReturnGuidanceView()
                    case .history: HistoryView()
                    case .settings: SettingsView()
                    case .diagnostics: DiagnosticsView()
                    case .photo, .current: CurrentParkingView()
                    }
                }
        }
        .tint(Theme.primary)
        .fullScreenCover(isPresented: $showOnboarding) { OnboardingView { showOnboarding = false } }
        .sheet(isPresented: .init(get: { env.route == .guidance }, set: { if !$0 { env.route = .current } })) {
            NavigationStack { ReturnGuidanceView() }
        }
    }
}
