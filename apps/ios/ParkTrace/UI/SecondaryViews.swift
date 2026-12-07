import CoreLocation
import CoreMotion
import ParkTraceCore
import SwiftData
import SwiftUI

// MARK: - Onboarding (< 60 s, progressive permissions, everything skippable)
struct OnboardingView: View {
    let done: () -> Void
    @Environment(AppEnvironment.self) private var env
    @State private var step = 0

    var body: some View {
        VStack(spacing: 24) {
            Spacer()
            Image(systemName: ["car.fill", "location.fill", "figure.walk.motion", "car.side.and.exclamationmark"][step])
                .font(.system(size: 64)).foregroundStyle(Theme.primary).accessibilityHidden(true)
            Text(LocalizedStringKey("onboarding.\(step).title")).font(.title.bold()).multilineTextAlignment(.center)
            Text(LocalizedStringKey("onboarding.\(step).body")).multilineTextAlignment(.center).foregroundStyle(Theme.muted)
            Spacer()
            Button(LocalizedStringKey("onboarding.\(step).cta")) { advance(grant: true) }
                .buttonStyle(.borderedProminent).controlSize(.large)
            if step > 0 { Button("common.skip") { advance(grant: false) }.foregroundStyle(Theme.muted) }
        }
        .padding(32).background(Theme.background.ignoresSafeArea())
    }

    private func advance(grant: Bool) {
        if grant {
            switch step {
            case 1: env.location.requestWhenInUse()
            case 2: CMMotionActivityManager().queryActivityStarting(from: .now, to: .now, to: .main) { _, _ in }  // triggers motion prompt
            default: break
            }
        }
        if step == 3 {   // optional: CarPlay Shortcut guide; "Always" is requested only if the user wants auto-detection
            if grant { env.location.requestAlways() }
            AppSettings.onboardingDone = true
            env.detector.reportPermissions()
            done()
        } else { step += 1 }
    }
}

// MARK: - History
struct HistoryView: View {
    @Query(sort: \ParkingRecord.parkedAt, order: .reverse) private var all: [ParkingRecord]
    @Environment(\.modelContext) private var context
    var body: some View {
        List {
            ForEach(all) { r in
                VStack(alignment: .leading) {
                    Text(r.facilityName ?? String(localized: "facility.unknown")).font(.headline)
                    Text(r.parkedAt, format: .dateTime.day().month().hour().minute()).foregroundStyle(Theme.muted)
                    HStack {
                        Text(r.estimate("floor").value?.display ?? "—"); Text(r.estimate("zone").value?.display ?? "—")
                        Text(r.estimate("spot").value?.display ?? "—")
                    }.environment(\.layoutDirection, .leftToRight).font(.subheadline)
                    Text(LocalizedStringKey("session.status.\(r.status)")).font(.caption).foregroundStyle(Theme.muted)
                }
            }
            .onDelete { idx in idx.map { all[$0] }.forEach(context.delete); try? context.save() }
        }
        .navigationTitle("nav.history")
    }
}

// MARK: - Settings: vehicles, privacy, permissions
struct SettingsView: View {
    @Query private var vehicles: [VehicleRecord]
    @Environment(\.modelContext) private var context
    @State private var newVehicle = ""
    @State private var hideWidget = AppSettings.hideWidgetDetails
    @State private var photoPrompt = AppSettings.photoPromptEnabled
    @State private var sync = AppSettings.serverSyncEnabled
    @State private var confirmDelete = false

    var body: some View {
        Form {
            Section("settings.vehicles") {
                ForEach(vehicles) { Text($0.nickname) }.onDelete { $0.map { vehicles[$0] }.forEach(context.delete) }
                HStack {
                    TextField("settings.vehicle.add", text: $newVehicle)
                    Button("common.add") { guard !newVehicle.isEmpty else { return }; context.insert(VehicleRecord(nickname: newVehicle)); newVehicle = "" }
                }
            }
            Section("settings.privacy") {
                Toggle("settings.widget.hide", isOn: $hideWidget).onChange(of: hideWidget) { _, v in AppSettings.hideWidgetDetails = v }
                Toggle("settings.notify.photo", isOn: $photoPrompt).onChange(of: photoPrompt) { _, v in AppSettings.photoPromptEnabled = v }
                Toggle("settings.sync", isOn: $sync).onChange(of: sync) { _, v in AppSettings.serverSyncEnabled = v }
                Text("settings.local_first_note").font(.footnote).foregroundStyle(Theme.muted)
                Button("settings.delete_all", role: .destructive) { confirmDelete = true }
            }
            Section("settings.permissions") {
                PermissionRow(titleKey: "perm.location", granted: [.authorizedAlways, .authorizedWhenInUse].contains(CLLocationManager().authorizationStatus))
                PermissionRow(titleKey: "perm.location_always", granted: CLLocationManager().authorizationStatus == .authorizedAlways)
                PermissionRow(titleKey: "perm.motion", granted: CMMotionActivityManager.authorizationStatus() == .authorized)
                Button("perm.open_settings") { UIApplication.shared.open(URL(string: UIApplication.openSettingsURLString)!) }
                Text("perm.degraded_note").font(.footnote).foregroundStyle(Theme.muted)
            }
            Section("settings.automation") {
                Text("settings.shortcut_guide").font(.footnote)
            }
            Section { NavigationLink("nav.diagnostics", value: Route.diagnostics) }
        }
        .navigationTitle("nav.settings")
        .confirmationDialog("settings.delete_all.confirm", isPresented: $confirmDelete, titleVisibility: .visible) {
            Button("settings.delete_all", role: .destructive) { try? DataDeletion.deleteAll(context: context) }
        }
    }
}

struct PermissionRow: View {
    let titleKey: LocalizedStringKey; let granted: Bool
    var body: some View {
        HStack { Text(titleKey); Spacer(); Image(systemName: granted ? "checkmark.circle.fill" : "xmark.circle").foregroundStyle(granted ? Theme.secondary : Theme.muted) }
            .accessibilityElement(children: .combine)
    }
}
