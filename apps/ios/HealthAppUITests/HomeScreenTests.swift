import XCTest

final class HomeScreenTests: XCTestCase {
    func testHomeShowsUnavailableServicesWithoutPromisingInsights() {
        let app = XCUIApplication()
        app.launchArguments = ["-AppleLanguages", "(en)", "-AppleLocale", "en_US"]
        app.launch()

        let title = app.navigationBars["My Health"]
        XCTAssertTrue(title.waitForExistence(timeout: 10))
        let rows = app.cells.allElementsBoundByIndex.map { cell in
            ([cell] + cell.staticTexts.allElementsBoundByIndex).flatMap { element in
                [element.label, element.value as? String].compactMap { $0 }
            }.joined(separator: " ")
        }
        for service in ["Identity session", "Wellness sync", "Clinical pipeline"] {
            XCTAssertTrue(rows.contains { $0.contains(service) && $0.contains("Not configured") },
                          "Missing unavailable status for \(service). Home rows: \(rows)")
        }

        let deferredCopy = NSPredicate(
            format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@",
            "insight", "summaries"
        )
        XCTAssertFalse(app.descendants(matching: .any).matching(deferredCopy).firstMatch.exists)
        app.tabBars.buttons["Health"].tap()
        XCTAssertTrue(app.navigationBars["Health"].waitForExistence(timeout: 5))
        app.tabBars.buttons["Home"].tap()
        XCTAssertTrue(title.waitForExistence(timeout: 5))
    }
}
