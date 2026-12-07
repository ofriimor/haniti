import Foundation
import ParkTraceCore
import Security

/// Device secrets live in the Keychain (never UserDefaults). Shared access group for the widget is NOT used
/// for the token: the widget never talks to the network.
enum Keychain {
    static let service = "com.parktrace.api"

    static func set(_ value: String, for account: String) {
        let base: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                   kSecAttrAccount as String: account]
        SecItemDelete(base as CFDictionary)
        var add = base
        add[kSecValueData as String] = Data(value.utf8)
        add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        SecItemAdd(add as CFDictionary, nil)
    }

    static func get(_ account: String) -> String? {
        let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                kSecAttrAccount as String: account, kSecReturnData as String: true, kSecMatchLimit as String: kSecMatchLimitOne]
        var out: AnyObject?
        guard SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let d = out as? Data else { return nil }
        return String(data: d, encoding: .utf8)
    }

    static func delete(_ account: String) {
        SecItemDelete([kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                       kSecAttrAccount as String: account] as CFDictionary)
    }
}

/// Optional, opt-in sync (AppSettings.serverSyncEnabled). Local features never depend on it.
actor APIClient {
    let base: URL
    init(base: URL) { self.base = base }

    private func token() async throws -> String {
        if let t = Keychain.get("device_token") { return t }
        var req = URLRequest(url: base.appendingPathComponent("v1/devices"))
        req.httpMethod = "POST"; req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try JSONSerialization.data(withJSONObject: ["platform": "ios"])
        let (data, resp) = try await URLSession.shared.data(for: req)
        guard (resp as? HTTPURLResponse)?.statusCode == 201,
              let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any], let t = obj["token"] as? String else {
            throw URLError(.userAuthenticationRequired)
        }
        Keychain.set(t, for: "device_token")
        return t
    }

    /// Idempotent upsert keyed by the client-generated session id; safe to retry offline.
    func upsert(sessionJSON: [String: Any], idempotencyKey: String) async throws {
        var req = URLRequest(url: base.appendingPathComponent("v1/sessions"))
        req.httpMethod = "POST"
        req.setValue("Bearer \(try await token())", forHTTPHeaderField: "Authorization")
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.setValue(idempotencyKey, forHTTPHeaderField: "Idempotency-Key")
        req.httpBody = try JSONSerialization.data(withJSONObject: sessionJSON)
        let (_, resp) = try await URLSession.shared.data(for: req)
        guard let code = (resp as? HTTPURLResponse)?.statusCode, (200..<300).contains(code) else { throw URLError(.badServerResponse) }
    }

    func deleteAccount() async throws {
        var req = URLRequest(url: base.appendingPathComponent("v1/account"))
        req.httpMethod = "DELETE"
        req.setValue("Bearer \(try await token())", forHTTPHeaderField: "Authorization")
        _ = try await URLSession.shared.data(for: req)
        Keychain.delete("device_token")
    }
}
