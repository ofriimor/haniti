import XCTest
@testable import ParkTraceCore

/// Replays the SAME vectors the Python backend tests use, so the two implementations cannot drift.
/// Run with `swift test` in apps/ios/ParkTraceCore (macOS; not executed in the Linux build workspace).
final class SharedVectorTests: XCTestCase {
    static var repoRoot: URL {
        var u = URL(fileURLWithPath: #filePath)
        for _ in 0..<6 { u.deleteLastPathComponent() }
        return u
    }

    func load(_ name: String) throws -> [String: Any] {
        let url = Self.repoRoot.appendingPathComponent("packages/contracts/test_vectors/\(name)")
        return try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as! [String: Any]
    }

    func testOCRVectors() throws {
        let parser = SignageParser()
        for case_ in try load("ocr_cases.json")["cases"] as! [[String: Any]] {
            let id = case_["id"] as! String
            let lines = (case_["lines"] as! [[String: Any]]).map { OCRLine(text: $0["text"] as! String, confidence: $0["confidence"] as! Double) }
            let r = parser.parse(lines)
            let exp = case_["expect"] as! [String: Any]
            var floor: FloorValue?
            if case .floor(let f)? = r.best(\.floor)?.value { floor = f }
            if let v = exp["floor_label"] { XCTAssertEqual(floor?.label, v as? String, id) }
            if let v = exp["floor_level"] { XCTAssertEqual(floor?.level, v as? Int, id) }
            for (key, kp) in [("zone", \ParsedSignage.zone), ("spot", \ParsedSignage.spot), ("colour", \ParsedSignage.colour)] {
                if let v = exp[key] { XCTAssertEqual(r.best(kp)?.value.display, v as? String, "\(id) \(key)") }
            }
            if let n = exp["elevators_count"] as? Int { XCTAssertEqual(r.elevator.count, n, id) }
            if let reason = exp["rejected_reason"] as? String { XCTAssertTrue(r.rejected.contains { $0.reason == reason }, id) }
            if let c = exp["conflicts"] as? [String] { XCTAssertEqual(r.conflicts, c, id) }
        }
    }

    func testStateMachineGoldenTraces() throws {
        for case_ in try load("state_machine_cases.json")["cases"] as! [[String: Any]] {
            let m = ParkingStateMachine()
            for e in case_["events"] as! [[String: Any]] { m.handle(Self.event(e)) }
            let exp = case_["expect"] as! [String: Any]
            XCTAssertEqual(m.state.rawValue, exp["final_state"] as? String, case_["id"] as? String)
            XCTAssertEqual(m.sessions.map(\.status), exp["session_statuses"] as? [String], case_["id"] as? String)
            if let p = exp["current_probability"] as? Double {
                XCTAssertEqual(m.currentSession?.probability ?? -1, p, accuracy: 1e-6, case_["id"] as? String)
            }
        }
    }

    static func event(_ e: [String: Any]) -> ParkingEvent {
        let t = e["t"] as! Double
        switch e["kind"] as! String {
        case "motion": return .motion(t: t, activity: Activity(rawValue: e["activity"] as! String)!,
                                      confidence: MotionConfidence(rawValue: e["confidence"] as? String ?? "medium")!)
        case "location": return .location(t: t, lat: e["lat"] as! Double, lon: e["lon"] as! Double,
                                          hAcc: e["h_acc"] as! Double, speed: e["speed"] as? Double)
        case "shortcut": return .shortcut(t: t, trigger: e["trigger"] as! String)
        default: return .tick(t: t)
        }
    }
}
