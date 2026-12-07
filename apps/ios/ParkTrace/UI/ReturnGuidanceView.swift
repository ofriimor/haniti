import CoreLocation
import MapKit
import ParkTraceCore
import SwiftData
import SwiftUI

/// Return-to-vehicle. Levels per spec §13; with no verified indoor map we NEVER draw an indoor route.
struct ReturnGuidanceView: View {
    @Query(filter: #Predicate<ParkingRecord> { $0.status == "active" }, sort: \ParkingRecord.parkedAt, order: .reverse)
    private var active: [ParkingRecord]
    @Environment(AppEnvironment.self) private var env
    @State private var here: CLLocation?

    var body: some View {
        ScrollView {
            if let r = active.first {
                let (level, reasons) = chooseGuidanceLevel(verifiedGraph: false, indoorPositionKnown: false, recordedRoute: false,
                                                           hasLandmarks: r.estimate("floor").value != nil || r.estimate("zone").value != nil
                                                               || r.estimate("spot").value != nil || r.photoFilename != nil)
                VStack(spacing: 16) {
                    if let lat = r.lat, let lon = r.lon { outdoorCard(r, lat, lon) }
                    Card {
                        Text("guidance.indoor").font(.headline)
                        if level == .landmarks || level == .none {
                            HStack(spacing: 24) {
                                FieldRow(titleKey: "field.floor", estimate: r.estimate("floor"), large: true)
                                FieldRow(titleKey: "field.zone", estimate: r.estimate("zone"), large: true)
                            }
                            FieldRow(titleKey: "field.spot", estimate: r.estimate("spot"))
                        }
                        ForEach(reasons, id: \.self) { Label(LocalizedStringKey($0), systemImage: "info.circle").font(.footnote).foregroundStyle(Theme.muted) }
                        Text("guidance.no_fake_routes").font(.footnote).foregroundStyle(Theme.muted)
                    }
                    Button { env.detector.ingest(.userCorrection(t: Date().timeIntervalSince1970, sessionID: r.id, action: "retrieved")) } label: {
                        Label("action.found_car", systemImage: "checkmark.circle").frame(maxWidth: .infinity, minHeight: 48)
                    }.buttonStyle(.bordered)
                }
                .padding()
            } else {
                ContentUnavailableView("empty.title", systemImage: "car", description: Text("empty.body"))
            }
        }
        .background(Theme.background.ignoresSafeArea())
        .navigationTitle("cta.take_me")
        .task {
            env.detector.ingest(.navigationStarted(t: Date().timeIntervalSince1970))
            here = await env.location.oneShotFix(timeout: .seconds(5))
        }
    }

    @ViewBuilder private func outdoorCard(_ r: ParkingRecord, _ lat: Double, _ lon: Double) -> some View {
        Card {
            Map(initialPosition: .region(MKCoordinateRegion(center: .init(latitude: lat, longitude: lon),
                                                            latitudinalMeters: 400, longitudinalMeters: 400))) {
                Annotation("map.car", coordinate: .init(latitude: lat, longitude: lon)) { Image(systemName: "car.fill").padding(6).background(.white, in: Circle()) }
                if let acc = r.hAccM { MapCircle(center: .init(latitude: lat, longitude: lon), radius: acc).foregroundStyle(Theme.secondary.opacity(0.15)) }
                UserAnnotation()
            }
            .frame(height: 220).clipShape(RoundedRectangle(cornerRadius: 14))
            if let here {
                let d = Geo.distance(here.coordinate.latitude, here.coordinate.longitude, lat, lon)
                Text("guidance.distance \(Int(d))").font(.title3.weight(.semibold))
                if r.locationSource == "gps_last_reliable" { Text("location.gps_lost").font(.footnote).foregroundStyle(Theme.warning) }
            }
            Button {
                let item = MKMapItem(placemark: MKPlacemark(coordinate: .init(latitude: lat, longitude: lon)))
                item.name = String(localized: "map.car")
                item.openInMaps(launchOptions: [MKLaunchOptionsDirectionsModeKey: MKLaunchOptionsDirectionsModeWalking])
            } label: { Label("guidance.open_maps", systemImage: "map").frame(maxWidth: .infinity, minHeight: 44) }
                .buttonStyle(.borderedProminent)
        }
    }
}
