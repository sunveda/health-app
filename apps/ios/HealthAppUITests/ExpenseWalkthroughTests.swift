import XCTest

final class ExpenseWalkthroughTests: XCTestCase {
    private func tap(_ element: XCUIElement, in app: XCUIApplication) {
        for _ in 0..<5 {
            if element.isHittable { element.tap(); return }
            app.swipeUp()
        }
        XCTFail("Expected a reachable walkthrough control")
    }

    func testReadySampleCanCancelOpenAndDismissPreview() {
        let app = XCUIApplication()
        app.launch()
        app.tabBars.buttons["Expenses"].tap()
        app.buttons["SYNTH-CASE-documented-consultation"].tap()
        let acknowledge = app.buttons["注意事項を理解しました"]
        let open = app.buttons["出力プレビューを表示"]
        XCTAssertFalse(open.exists)
        tap(acknowledge, in: app)
        tap(app.buttons["確認を取り消す"], in: app)
        XCTAssertFalse(open.exists)
        tap(acknowledge, in: app)
        tap(open, in: app)
        XCTAssertTrue(app.navigationBars["出力プレビュー（見本）"].waitForExistence(timeout: 5))
        tap(app.buttons["プレビューを閉じる"], in: app)
        XCTAssertTrue(app.navigationBars["明細の確認"].waitForExistence(timeout: 5))
        XCTAssertFalse(open.exists)
    }
}
