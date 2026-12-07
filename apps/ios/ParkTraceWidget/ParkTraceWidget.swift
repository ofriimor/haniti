import SwiftUI
import WidgetKit

// Widgets are not continuously running; reloads are budgeted by iOS (Apple: "Keeping a widget up to date").
// We show the LAST SAVED session and refresh only when the app saves a change — never "live" claims.

struct Snapshot: Codable {
    var parkedAt: Date?
    var facility: String?
    var floor: String?
    var zone: String?
    var spot: String?
    var floorIsEstimate: Bool
    var hideDetails: Bool
}

struct Entry: TimelineEntry { let date: Date; let snap: Snapshot? }

struct Provider: TimelineProvider {
    func read() -> Snapshot? {
        guard let d = UserDefaults(suiteName: "group.com.parktrace.shared")?.data(forKey: "widget.snapshot.v1") else { return nil }
        return try? JSONDecoder().decode(Snapshot.self, from: d)
    }
    func placeholder(in context: Context) -> Entry {
        Entry(date: .now, snap: Snapshot(parkedAt: .now, facility: "—", floor: "-2", zone: "C", spot: nil, floorIsEstimate: false, hideDetails: false))
    }
    func getSnapshot(in context: Context, completion: @escaping (Entry) -> Void) { completion(Entry(date: .now, snap: read())) }
    func getTimeline(in context: Context, completion: @escaping (Timeline<Entry>) -> Void) {
        completion(Timeline(entries: [Entry(date: .now, snap: read())], policy: .never))  // app triggers reloads
    }
}

struct WidgetView: View {
    @Environment(\.widgetFamily) var family
    let entry: Entry

    var body: some View {
        Group {
            if let s = entry.snap, s.parkedAt != nil {
                if s.hideDetails {
                    Label("widget.saved", systemImage: "car.fill")
                } else {
                    switch family {
                    case .accessoryInline:
                        Text(inline(s))
                    case .accessoryRectangular:
                        VStack(alignment: .leading) {
                            Text(s.facility ?? String(localized: "widget.parked")).font(.headline).lineLimit(1)
                            Text(inline(s)).environment(\.layoutDirection, .leftToRight)
                        }
                    default:
                        VStack(alignment: .leading, spacing: 4) {
                            Text("widget.parked").font(.caption).foregroundStyle(.secondary)
                            Text(s.floor ?? "—").font(.system(size: 34, weight: .bold, design: .rounded))
                                .environment(\.layoutDirection, .leftToRight)
                            if s.floorIsEstimate { Text("status.estimated").font(.caption2) }
                            Text([s.zone, s.spot].compactMap { $0 }.joined(separator: " · ")).font(.headline)
                                .environment(\.layoutDirection, .leftToRight)
                            if let d = s.parkedAt { Text(d, style: .relative).font(.caption2).foregroundStyle(.secondary) }
                        }
                    }
                }
            } else {
                Label("widget.none", systemImage: "car")
            }
        }
        .widgetURL(URL(string: "parktrace://guidance"))
        .containerBackground(for: .widget) { Color(red: 0.97, green: 0.97, blue: 0.95) }
    }

    func inline(_ s: Snapshot) -> String {
        [s.floor.map { "\($0)\(s.floorIsEstimate ? "~" : "")" }, s.zone, s.spot].compactMap { $0 }.joined(separator: " · ")
    }
}

@main
struct ParkTraceWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "ParkTraceWidget", provider: Provider()) { WidgetView(entry: $0) }
            .configurationDisplayName("widget.name")
            .description("widget.description")
            .supportedFamilies([.systemSmall, .accessoryRectangular, .accessoryInline])
    }
}
