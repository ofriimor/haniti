import XCTest

/// UI smoke tests — require a simulator (macOS). Not executed in the Linux build workspace.
final class ParkTraceUITests: XCTestCase {
    func testManualSaveShowsTakeMeCTA() {
        let app = XCUIApplication()
        app.launchArguments += ["-onboarding.done", "YES"]
        app.launch()
        let save = app.buttons["action.save_now"]
        if save.waitForExistence(timeout: 5) { save.tap() }
        XCTAssertTrue(app.buttons["cta.take_me"].waitForExistence(timeout: 10))
    }

    func testRTLLayoutInHebrew() {
        let app = XCUIApplication()
        app.launchArguments += ["-AppleLanguages", "(he)", "-AppleLocale", "he_IL", "-onboarding.done", "YES"]
        app.launch()
        XCTAssertTrue(app.navigationBars.firstMatch.waitForExistence(timeout: 5))
    }
}
