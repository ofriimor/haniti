import ParkTraceCore
import SwiftUI

enum Theme {
    static let primary = Color(light: 0x203B2D, dark: 0x9CCFB3)
    static let secondary = Color(light: 0x438566, dark: 0x6FB08F)
    static let background = Color(light: 0xF7F7F2, dark: 0x111613)
    static let surface = Color(light: 0xFFFFFF, dark: 0x1B221E)
    static let text = Color(light: 0x17231C, dark: 0xEEF2EF)
    static let muted = Color(light: 0x7A857E, dark: 0xA3ADA6)   // 4.6:1 on background (light) — verify in a11y review
    static let warning = Color(light: 0x8A5A00, dark: 0xF0C060)
}

extension Color {
    init(light: UInt32, dark: UInt32) {
        self.init(uiColor: UIColor { $0.userInterfaceStyle == .dark ? UIColor(hex: dark) : UIColor(hex: light) })
    }
}

extension UIColor {
    convenience init(hex: UInt32) {
        self.init(red: CGFloat((hex >> 16) & 0xFF) / 255, green: CGFloat((hex >> 8) & 0xFF) / 255,
                  blue: CGFloat(hex & 0xFF) / 255, alpha: 1)
    }
}

/// Every field shows value + where it came from + how sure we are. Unknown is said out loud, never faked.
struct FieldRow: View {
    let titleKey: LocalizedStringKey
    let estimate: FieldEstimate
    var large = false

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(titleKey).font(.subheadline).foregroundStyle(Theme.muted)
            if let v = estimate.value {
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text(v.display).font(large ? .system(.largeTitle, design: .rounded).weight(.bold) : .title2.weight(.semibold))
                        .foregroundStyle(Theme.text)
                        .environment(\.layoutDirection, .leftToRight)   // "-2", "C124" read LTR inside RTL UI
                    StatusBadge(status: estimate.verificationStatus, conflicting: estimate.conflicting)
                }
            } else {
                Text("field.unknown").font(.title3).foregroundStyle(Theme.muted)
            }
            if let key = estimate.explanationKey {
                Text(LocalizedStringKey(key)).font(.footnote).foregroundStyle(Theme.muted)
            }
        }
        .accessibilityElement(children: .combine)
    }
}

struct StatusBadge: View {
    let status: VerificationStatus
    var conflicting = false
    var body: some View {
        let (key, color): (LocalizedStringKey, Color) = conflicting ? ("status.conflict", Theme.warning) : switch status {
        case .verified: ("status.verified", Theme.secondary)
        case .observed: ("status.observed", Theme.secondary)
        case .estimated: ("status.estimated", Theme.warning)
        case .unknown: ("status.unknown", Theme.muted)
        }
        Text(key).font(.caption.weight(.semibold)).padding(.horizontal, 8).padding(.vertical, 3)
            .background(color.opacity(0.15), in: Capsule()).foregroundStyle(color)
    }
}

struct Card<Content: View>: View {
    @ViewBuilder var content: Content
    var body: some View {
        VStack(alignment: .leading, spacing: 14) { content }
            .padding(18).frame(maxWidth: .infinity, alignment: .leading)
            .background(Theme.surface, in: RoundedRectangle(cornerRadius: 20, style: .continuous))
    }
}
