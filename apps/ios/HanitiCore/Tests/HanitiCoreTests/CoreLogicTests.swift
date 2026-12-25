import XCTest
@testable import HanitiCore

final class CoreLogicTests: XCTestCase {
    let now = Date(timeIntervalSince1970: 1_765_000_000)

    func testPersistenceRoundTrip() throws {
        let m = ParkingStateMachine()
        m.handle(.manualSave(t: 1, lat: 32.07, lon: 34.79, hAcc: 5, vehicleID: nil))
        let data = try JSONEncoder().encode(m)
        let restored = try JSONDecoder().decode(ParkingStateMachine.self, from: data)
        XCTAssertEqual(restored.state, .parked)
        XCTAssertEqual(restored.currentSession?.id, m.currentSession?.id)
        XCTAssertTrue(restored.currentSession?.userConfirmed ?? false)
    }

    func testSpotNeverFromInferredSources() {
        let obs = [ParkingObservation(field: "spot", value: .text("C1"), source: .pdr, observedAt: now),
                   ParkingObservation(field: "spot", value: .text("C2"), source: .barometer, observedAt: now)]
        XCTAssertNil(Fusion.fuse(field: "spot", obs, now: now).value)
    }

    func testUserCorrectionWins() {
        let obs = [ParkingObservation(field: "floor", value: .floor(.init(label: "-2", level: -2)), source: .ocr, observedAt: now, confidence: 0.95),
                   ParkingObservation(field: "floor", value: .floor(.init(label: "-3", level: -3)), source: .user, observedAt: now)]
        let f = Fusion.fuse(field: "floor", obs, now: now)
        XCTAssertEqual(f.value?.display, "-3")
        XCTAssertEqual(f.verificationStatus, .verified)
    }

    func testConflictFlagged() {
        let obs = [ParkingObservation(field: "floor", value: .floor(.init(label: "-2", level: -2)), source: .ocr, observedAt: now, confidence: 0.8),
                   ParkingObservation(field: "floor", value: .floor(.init(label: "-3", level: -3)), source: .barometerCalibrated, observedAt: now, confidence: 0.95)]
        let f = Fusion.fuse(field: "floor", obs, now: now)
        XCTAssertTrue(f.conflicting)
        XCTAssertEqual(f.verificationStatus, .estimated)
    }

    func testUncalibratedBarometerHasNoLabel() {
        let s = (0..<200).map { i -> AltitudeSample in
            let t = Double(i * 2)
            return AltitudeSample(t: t, relAltM: t < 100 ? 0 : t < 160 ? -6.6 * (t - 100) / 60 : -6.6)
        }
        let e = FloorEstimator.estimate(s, entryT: 100, stopT: 170, walkStartT: 200)
        XCTAssertTrue(e.available)
        XCTAssertNil(e.levelLabel)
        XCTAssertTrue(e.levelsRange!.contains(-2))
        XCTAssertNil(Fusion.floorObservation(e, at: now))
    }

    func testCalibratedBarometer() {
        let s = (0..<200).map { i -> AltitudeSample in
            let t = Double(i * 2)
            return AltitudeSample(t: t, relAltM: t < 100 ? 0 : t < 160 ? -6.6 * (t - 100) / 60 : -6.6)
        }
        let p = GarageProfile(facilityID: "g", entryLevelLabel: "0", levels: [
            .init(label: "0", level: 0, heightM: 0), .init(label: "-1", level: -1, heightM: -3.4),
            .init(label: "-2", level: -2, heightM: -6.6), .init(label: "-3", level: -3, heightM: -9.9)])
        let e = FloorEstimator.estimate(s, entryT: 100, stopT: 170, walkStartT: 200, profile: p)
        XCTAssertEqual(e.levelLabel, "-2")
    }

    func testGuidanceLevels() {
        XCTAssertEqual(chooseGuidanceLevel(verifiedGraph: false, indoorPositionKnown: false, recordedRoute: false, hasLandmarks: true).0, .landmarks)
        XCTAssertEqual(chooseGuidanceLevel(verifiedGraph: false, indoorPositionKnown: false, recordedRoute: false, hasLandmarks: false).0, .none)
    }
}
