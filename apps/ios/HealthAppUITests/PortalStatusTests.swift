import XCTest

final class PortalStatusTests: XCTestCase {
    override func setUp() {
        super.setUp()
        continueAfterFailure = false
        XCUIDevice.shared.orientation = .portrait
    }

    func testDisabledServicesRemainReachableAcrossTabs() {
        let app = XCUIApplication()
        app.launch()

        func select(_ name: String, title: String, line: UInt = #line) {
            // iPad may expose two copies of the floating tabs.
            let tab = app.buttons.matching(identifier: name).firstMatch
            XCTAssertTrue(tab.waitForExistence(timeout: 5), line: line)
            tab.tap()
            XCTAssertTrue(app.navigationBars[title].waitForExistence(timeout: 5), line: line)
        }

        // The settings list spans more than twenty short drags at maximum text.
        // Only flick toward endpoints, where momentum cannot skip the target.
        func reachEnd(_ row: XCUIElement, top: Bool = false, line: UInt = #line) {
            for _ in 0..<8 {
                if row.exists && row.isHittable { break }
                if top {
                    app.swipeDown(velocity: .fast)
                } else {
                    app.swipeUp(velocity: .fast)
                }
            }
            app.reveal(row, towardTop: top, line: line)
        }

        func checkDisabled(_ name: String, last: Bool = false, line: UInt = #line) {
            // SwiftUI can expose both a combined accessibility element and a
            // non-hittable child label. Scroll the list cell, then verify the
            // status inside that cell so a neighboring service cannot satisfy it.
            let disabled = "Not configured"
            let combined = name + ", " + disabled
            let label = NSPredicate(format: "label == %@ OR label == %@", name, combined)
            let row = app.cells.containing(label).firstMatch
            if last {
                reachEnd(row, line: line)
            } else {
                app.reveal(row, line: line)
            }
            let status = NSPredicate(format: "label == %@ OR (label == %@ AND value == %@)",
                                     combined, name, disabled)
            let elements = row.descendants(matching: .any)
            let paired = elements.matching(status).firstMatch.exists
            let separate = row.staticTexts[name].exists && row.staticTexts[disabled].exists
            XCTAssertTrue(paired || separate, "Expected disabled status for " + name, line: line)
        }

        XCTAssertTrue(app.navigationBars["My Health"].waitForExistence(timeout: 5))
        checkDisabled("Clinical pipeline")
        app.reveal(app.staticTexts["No insights yet"])

        select("Health", title: "Health")
        let sample = app.buttons["wellness-sample-entry"]
        app.reveal(sample)
        let notice = app.staticTexts["Clinical document upload and review are not configured. Document pickers and network uploads are deferred."]
        reachEnd(notice)
        reachEnd(sample, top: true)

        select("Settings", title: "Settings")
        let consent = app.staticTexts["Consent and connected sources"]
        app.reveal(consent)
        checkDisabled("Consent store")
        checkDisabled("Crash reporting")
        checkDisabled("Telemetry")
        app.reveal(app.staticTexts["Crash reporting and telemetry are not configured and do not send events."])
        checkDisabled("Health data source")
        checkDisabled("Wellness sync")
        checkDisabled("Pipeline")
        checkDisabled("Upload")
        checkDisabled("Validation")
        checkDisabled("Quarantine")
        checkDisabled("NFC", last: true)
        reachEnd(consent, top: true)

        select("Expenses", title: "医療費サンプル")
        app.reveal(app.buttons["expense-sample-year"])
        select("Home", title: "My Health")
        app.reveal(app.staticTexts["Connect your verified identity"], towardTop: true)
    }
}
