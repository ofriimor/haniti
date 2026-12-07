import Foundation
import ParkTraceCore
import UserNotifications

/// Spec §8 notification policy:
/// * confident & complete -> no notification at all
/// * incomplete (no floor/zone/spot) -> at most ONE contextual notification per session, ignorable
/// * never repeat for the same session
@MainActor
final class NotificationPolicy {
    func requestAuthorizationIfNeeded() async {
        _ = try? await UNUserNotificationCenter.current().requestAuthorization(options: [.alert])
    }

    func parkingSaved(_ r: ParkingRecord) {
        guard !r.notificationSent, AppSettings.photoPromptEnabled else { return }
        let incomplete = r.estimate("floor").value == nil && r.estimate("spot").value == nil
        let indoorLikely = r.locationSource == "gps_last_reliable" || (r.hAccM ?? 0) > 40
        guard incomplete && indoorLikely else { return }
        let content = UNMutableNotificationContent()
        content.body = String(localized: "notification.photo_prompt")
        // "שמרנו את מיקום הרכב. צילום קצר של השלט יעזור לנו לזכור את החניה המדויקת."
        content.userInfo = ["session_id": r.id, "route": "photo"]
        content.interruptionLevel = .passive
        let req = UNNotificationRequest(identifier: "photo-\(r.id)", content: content, trigger: nil)
        UNUserNotificationCenter.current().add(req)
        r.notificationSent = true
    }
}
