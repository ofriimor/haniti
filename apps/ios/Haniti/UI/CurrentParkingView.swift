import MapKit
import HanitiCore
import SwiftData
import SwiftUI

/// Default screen: everything needed to get back to the car, readable at a glance, offline.
struct CurrentParkingView: View {
    @Environment(AppEnvironment.self) private var env
    @Environment(\.modelContext) private var context
    @Query(filter: #Predicate<ParkingRecord> { $0.status == "active" }, sort: \ParkingRecord.parkedAt, order: .reverse)
    private var active: [ParkingRecord]
    @State private var showCamera = false
    @State private var correcting: String?

    var body: some View {
        ScrollView {
            VStack(spacing: 16) {
                if let r = active.first {
                    sessionCard(r)
                    Button { env.route = .guidance } label: {
                        Label("cta.take_me", systemImage: "figure.walk").font(.title3.weight(.semibold))
                            .frame(maxWidth: .infinity, minHeight: 56)
                    }
                    .buttonStyle(.borderedProminent).accessibilityIdentifier("cta.take_me")
                    if r.photoFilename == nil {
                        Button { showCamera = true } label: { Label("action.add_photo", systemImage: "camera").frame(maxWidth: .infinity) }
                            .buttonStyle(.bordered)
                    }
                } else {
                    emptyState
                }
                HStack {
                    NavigationLink(value: Route.history) { Label("nav.history", systemImage: "clock") }
                    Spacer()
                    NavigationLink(value: Route.settings) { Label("nav.settings", systemImage: "gearshape") }
                }
                .font(.subheadline).padding(.horizontal, 4)
            }
            .padding()
        }
        .background(Theme.background.ignoresSafeArea())
        .navigationTitle("app.title")
        .id(env.revision)
        .sheet(isPresented: $showCamera) {
            CameraPicker { image in
                guard let r = active.first else { return }
                Task {
                    let (file, parsed) = await SignOCR.process(image, sessionID: r.id)
                    r.photoFilename = file
                    if let parsed { r.observations += parsed.observations(at: .now, photoID: file ?? r.id) }
                    try? context.save()
                    WidgetSnapshot.write(from: r, hideDetails: AppSettings.hideWidgetDetails)
                }
            }
        }
        .sheet(item: Binding(get: { correcting.map(IdentifiedString.init) }, set: { correcting = $0?.value })) { f in
            if let r = active.first { CorrectionSheet(record: r, field: f.value) }
        }
    }

    @ViewBuilder private func sessionCard(_ r: ParkingRecord) -> some View {
        Card {
            HStack {
                VStack(alignment: .leading) {
                    Text(r.facilityName ?? String(localized: "facility.unknown")).font(.headline).foregroundStyle(Theme.text)
                    if let a = r.facilityAddress { Text(a).font(.subheadline).foregroundStyle(Theme.muted) }
                    Text(r.parkedAt, format: .dateTime.hour().minute().weekday()).font(.subheadline).foregroundStyle(Theme.muted)
                }
                Spacer()
                Image(systemName: r.trigger == "manual" ? "hand.tap" : "sparkles").foregroundStyle(Theme.secondary)
                    .accessibilityLabel(r.trigger == "manual" ? Text("trigger.manual") : Text("trigger.auto"))
            }
            Divider()
            HStack(alignment: .top, spacing: 24) {
                FieldRow(titleKey: "field.floor", estimate: floorEstimate(r), large: true).onTapGesture { correcting = "floor" }
                FieldRow(titleKey: "field.zone", estimate: r.estimate("zone"), large: true).onTapGesture { correcting = "zone" }
            }
            FieldRow(titleKey: "field.spot", estimate: r.estimate("spot")).onTapGesture { correcting = "spot" }
            if let f = r.photoFilename, let img = UIImage(contentsOfFile: SharedContainer.photos.appendingPathComponent(f).path) {
                Image(uiImage: img).resizable().scaledToFill().frame(height: 160).clipShape(RoundedRectangle(cornerRadius: 14))
                    .accessibilityLabel(Text("photo.saved"))
            }
            locationNote(r)
        }
    }

    /// Uncalibrated barometer: show the displacement in words, never a floor number (spec §11).
    private func floorEstimate(_ r: ParkingRecord) -> FieldEstimate {
        var f = r.estimate("floor")
        if f.value == nil, let d = r.displacementM, abs(d) >= 1.5 {
            f.verificationStatus = .estimated
            f.explanationKey = d < 0 ? "floor.estimate.below" : "floor.estimate.above"
        }
        return f
    }

    @ViewBuilder private func locationNote(_ r: ParkingRecord) -> some View {
        if r.lat == nil {
            Label("location.none", systemImage: "location.slash").font(.footnote).foregroundStyle(Theme.warning)
        } else if r.locationSource == "gps_last_reliable" {
            Label("location.gps_lost", systemImage: "exclamationmark.triangle").font(.footnote).foregroundStyle(Theme.warning)
        } else if let acc = r.hAccM {
            Text("location.accuracy \(Int(acc))").font(.footnote).foregroundStyle(Theme.muted)
        }
    }

    private var emptyState: some View {
        Card {
            Text("empty.title").font(.title3.weight(.semibold))
            Text("empty.body").foregroundStyle(Theme.muted)
            Button {
                Task {
                    let fix = await env.location.oneShotFix()
                    env.detector.ingest(.manualSave(t: Date().timeIntervalSince1970, lat: fix?.coordinate.latitude,
                                                    lon: fix?.coordinate.longitude, hAcc: fix?.horizontalAccuracy, vehicleID: nil))
                }
            } label: { Label("action.save_now", systemImage: "mappin.and.ellipse").frame(maxWidth: .infinity, minHeight: 48) }
                .buttonStyle(.borderedProminent).accessibilityIdentifier("action.save_now")
        }
    }
}

struct IdentifiedString: Identifiable { let value: String; var id: String { value } }

struct CorrectionSheet: View {
    let record: ParkingRecord
    let field: String
    @State private var text = ""
    @Environment(\.dismiss) private var dismiss
    @Environment(\.modelContext) private var context

    var body: some View {
        NavigationStack {
            Form {
                TextField(LocalizedStringKey("field.\(field)"), text: $text).environment(\.layoutDirection, .leftToRight)
                if field == "floor" { Text("correction.floor_hint").font(.footnote).foregroundStyle(Theme.muted) }
            }
            .navigationTitle("correction.title")
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("common.save") {
                        let v = text.trimmingCharacters(in: .whitespaces)
                        guard !v.isEmpty else { return }
                        let value: FieldValue = field == "floor" ? .floor(FloorValue(label: v, level: Int(v))) : .text(v.uppercased())
                        record.observations += [ParkingObservation(field: field, value: value, source: .user, observedAt: .now)]
                        try? context.save()
                        WidgetSnapshot.write(from: record, hideDetails: AppSettings.hideWidgetDetails)
                        dismiss()
                    }
                }
                ToolbarItem(placement: .cancellationAction) { Button("common.cancel") { dismiss() } }
            }
        }
        .presentationDetents([.medium])
    }
}

struct CameraPicker: UIViewControllerRepresentable {
    let onImage: (UIImage) -> Void
    func makeUIViewController(context: Context) -> UIImagePickerController {
        let p = UIImagePickerController()
        p.sourceType = UIImagePickerController.isSourceTypeAvailable(.camera) ? .camera : .photoLibrary
        p.delegate = context.coordinator
        return p
    }
    func updateUIViewController(_ vc: UIImagePickerController, context: Context) {}
    func makeCoordinator() -> Coordinator { Coordinator(onImage) }
    final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let onImage: (UIImage) -> Void
        init(_ f: @escaping (UIImage) -> Void) { onImage = f }
        func imagePickerController(_ p: UIImagePickerController, didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            if let img = info[.originalImage] as? UIImage { onImage(img) }
            p.dismiss(animated: true)
        }
    }
}
