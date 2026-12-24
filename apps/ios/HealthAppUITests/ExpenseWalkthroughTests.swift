import XCTest

final class ExpenseWalkthroughTests: XCTestCase {
    private func tap(_ element: XCUIElement, in app: XCUIApplication) {
        for _ in 0..<5 {
            if element.isHittable { element.tap(); return }
            app.swipeUp()
        }
        XCTFail("Expected a reachable walkthrough control")
    }

    private func openSample(_ id: String, in app: XCUIApplication) {
        let row = app.buttons["SYNTH-CASE-" + id]
        // A full swipe can skip a sample on an iPhone SE.
        let start = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.72))
        let end = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.42))
        for _ in 0..<10 {
            if row.exists && row.isHittable { break }
            start.press(forDuration: 0.1, thenDragTo: end, withVelocity: .slow, thenHoldForDuration: 0.3)
        }
        guard row.exists && row.isHittable else {
            XCTFail("Could not reach expense sample " + id)
            return
        }
        row.tap()
    }

    private func waitForLayout(in app: XCUIApplication, landscape: Bool) {
        let layout = NSPredicate { _, _ in
            let frame = app.windows.firstMatch.frame
            return !frame.isEmpty && (landscape ? frame.width > frame.height : frame.height > frame.width)
        }
        let ready = XCTNSPredicateExpectation(predicate: layout, object: nil)
        XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 8), .completed)
    }

    func testExpenseYearSurvivesRotation() {
        let device = XCUIDevice.shared
        device.orientation = .portrait
        defer { device.orientation = .portrait }
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Expenses").firstMatch.tap()
        let year = app.buttons["expense-sample-year"]
        XCTAssertTrue(year.waitForExistence(timeout: 5))

        device.orientation = .landscapeLeft
        waitForLayout(in: app, landscape: true)
        tap(year, in: app)
        let option = app.buttons["2025年"]
        XCTAssertTrue(option.waitForExistence(timeout: 5))
        option.tap()
        let prescription = app.buttons["SYNTH-CASE-prescription-and-dental"]
        XCTAssertTrue(prescription.waitForExistence(timeout: 5))
        device.orientation = .portrait
        waitForLayout(in: app, landscape: false)
        XCTAssertFalse(app.buttons["SYNTH-CASE-documented-consultation"].exists)
        tap(prescription, in: app)
        XCTAssertTrue(app.staticTexts["2025年 ｜ プレビューを確認できます"].waitForExistence(timeout: 5))
    }

    func testYearSelectionKeepsOnlyTheSelectedSamplesAndSurvivesReturning() {
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Expenses").firstMatch.tap()
        let year = app.buttons["expense-sample-year"]
        XCTAssertTrue(year.waitForExistence(timeout: 5))
        let consultation = app.buttons["SYNTH-CASE-documented-consultation"]
        XCTAssertTrue(consultation.exists)
        year.tap()
        app.buttons["2025年"].tap()
        let prescription = app.buttons["SYNTH-CASE-prescription-and-dental"]
        XCTAssertTrue(prescription.waitForExistence(timeout: 5))
        XCTAssertFalse(consultation.exists)
        prescription.tap()
        XCTAssertTrue(app.staticTexts["2025年 ｜ プレビューを確認できます"].exists)
        XCTAssertTrue(app.staticTexts["集計額　12,000円"].exists)
        app.navigationBars.buttons.element(boundBy: 0).tap()
        XCTAssertTrue(prescription.waitForExistence(timeout: 5))
        XCTAssertFalse(consultation.exists)
        year.tap()
        app.buttons["すべての年"].tap()
        XCTAssertTrue(consultation.waitForExistence(timeout: 5))
    }

    func testEmptyAndProvisionalSamplesKeepPreviewUnavailable() {
        let app = XCUIApplication()
        let cases = [
            ("undocumented-consultation", "明細の確認が必要です", "暫定小計　0円",
             ["SYNTH-LINE-003", "必要な記録がありません"]),
            ("mixed-documented-and-review", "明細の確認が必要です", "暫定小計　6,000円",
             ["SYNTH-LINE-004", "SYNTH-LINE-005", "必要な記録がありません"]),
            ("empty", "対象となる金額がありません", "集計額　0円",
             ["このサンプルには明細がありません。"])
        ]
        for (id, status, amount, details) in cases {
            XCTContext.runActivity(named: id) { _ in
                app.launch()
                app.buttons.matching(identifier: "Expenses").firstMatch.tap()
                openSample(id, in: app)
                let detail = app.navigationBars["明細の確認"]
                XCTAssertTrue(detail.waitForExistence(timeout: 5))
                XCTAssertTrue(app.staticTexts["2024年 ｜ " + status].exists)
                XCTAssertTrue(app.staticTexts[amount].exists)
                let reviewOnly = app.switches["expense-review-only"]
                if id == "mixed-documented-and-review" {
                    // The filter should hide the included line while keeping the unresolved reason.
                    for _ in 0..<4 where !reviewOnly.isHittable { app.swipeUp() }
                    XCTAssertTrue(reviewOnly.isHittable)
                    reviewOnly.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.5)).tap()
                    XCTAssertEqual(reviewOnly.value as? String, "1")
                    XCTAssertFalse(app.staticTexts["SYNTH-LINE-004"].exists)
                    XCTAssertTrue(app.staticTexts["SYNTH-LINE-005"].exists)
                    XCTAssertTrue(app.staticTexts["必要な記録がありません"].exists)
                    XCTAssertFalse(app.buttons["出力プレビューを表示"].exists)
                    reviewOnly.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.5)).tap()
                    XCTAssertEqual(reviewOnly.value as? String, "0")
                } else {
                    XCTAssertFalse(reviewOnly.exists)
                }
                for text in details {
                    let field = app.staticTexts[text]
                    for _ in 0..<3 where !field.exists { app.swipeUp() }
                    XCTAssertTrue(field.exists, "Expected fixture detail: " + text)
                }
                // The confirmation controls would follow the line items at the bottom of the list.
                app.swipeUp()
                XCTAssertFalse(app.buttons["注意事項を理解しました"].exists)
                XCTAssertFalse(app.buttons["出力プレビューを表示"].exists)
                app.terminate()
            }
        }
    }

    func testRotationKeepsPreviewBehindConfirmationAndClearsItOnDismissal() {
        continueAfterFailure = false
        let device = XCUIDevice.shared
        device.orientation = .portrait
        defer { device.orientation = .portrait }
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Expenses").firstMatch.tap()
        openSample("ineligible-does-not-block", in: app)
        let review = app.navigationBars["明細の確認"]
        let preview = app.navigationBars["出力プレビュー（見本）"]
        let acknowledge = app.buttons["注意事項を理解しました"]
        let open = app.buttons["出力プレビューを表示"]
        XCTAssertTrue(review.waitForExistence(timeout: 5))

        // Scroll within the rotated window, clear of the tab bar and home indicator.
        func reveal(_ control: XCUIElement) {
            let window = app.windows.firstMatch
            let start = window.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.68))
            let end = window.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.25))
            for _ in 0..<10 {
                if control.exists && control.isHittable { return }
                start.press(forDuration: 0.1, thenDragTo: end, withVelocity: .fast, thenHoldForDuration: 0)
            }
            XCTAssertTrue(control.isHittable)
        }

        device.orientation = .landscapeLeft
        waitForLayout(in: app, landscape: true)
        reveal(acknowledge)
        XCTAssertFalse(open.exists)
        acknowledge.tap()
        reveal(open)

        device.orientation = .portrait
        waitForLayout(in: app, landscape: false)
        XCTAssertFalse(preview.exists)
        tap(open, in: app)
        XCTAssertTrue(preview.waitForExistence(timeout: 5))

        device.orientation = .landscapeRight
        waitForLayout(in: app, landscape: true)
        XCTAssertTrue(preview.exists)
        let close = app.buttons["プレビューを閉じる"]
        reveal(close)
        close.tap()
        XCTAssertTrue(review.waitForExistence(timeout: 5))
        device.orientation = .portrait
        waitForLayout(in: app, landscape: false)
        XCTAssertTrue(acknowledge.waitForExistence(timeout: 5))
        XCTAssertFalse(open.exists)
        XCTAssertFalse(preview.exists)
    }

    func testRelaunchRequiresFreshConfirmationAfterAcknowledgementAndPreview() {
        let app = XCUIApplication()
        let acknowledge = app.buttons["注意事項を理解しました"]
        let open = app.buttons["出力プレビューを表示"]
        let preview = app.navigationBars["出力プレビュー（見本）"]
        func launchReview() {
            app.launch()
            let expenses = app.buttons.matching(identifier: "Expenses").firstMatch
            XCTAssertTrue(expenses.waitForExistence(timeout: 5))
            expenses.tap()
            XCTAssertFalse(preview.exists)
            openSample("ineligible-does-not-block", in: app)
            XCTAssertTrue(app.navigationBars["明細の確認"].waitForExistence(timeout: 5))
            for _ in 0..<5 where !acknowledge.isHittable { app.swipeUp() }
            XCTAssertTrue(acknowledge.isHittable)
            XCTAssertFalse(app.buttons["確認を取り消す"].exists)
            XCTAssertFalse(open.exists)
            XCTAssertFalse(preview.exists)
        }

        launchReview()
        acknowledge.tap()
        XCTAssertTrue(open.waitForExistence(timeout: 5))
        app.terminate()

        launchReview()
        acknowledge.tap()
        tap(open, in: app)
        XCTAssertTrue(preview.waitForExistence(timeout: 5))
        app.terminate()

        launchReview()
    }

    func testReadySampleCanCancelOpenAndDismissPreview() {
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Expenses").firstMatch.tap()
        openSample("ineligible-does-not-block", in: app)
        XCTAssertTrue(app.navigationBars["明細の確認"].waitForExistence(timeout: 5))
        let excluded = app.staticTexts["SYNTH-LINE-009"]
        let included = app.staticTexts["SYNTH-LINE-010"]
        XCTAssertTrue(app.staticTexts["集計額　20,000円"].exists)
        for _ in 0..<3 where !excluded.exists { app.swipeUp() }
        XCTAssertTrue(excluded.exists)
        XCTAssertTrue(app.staticTexts["対象外の区分"].exists)
        let acknowledge = app.buttons["注意事項を理解しました"]
        let open = app.buttons["出力プレビューを表示"]
        XCTAssertFalse(open.exists)
        tap(acknowledge, in: app)
        tap(app.buttons["確認を取り消す"], in: app)
        XCTAssertFalse(open.exists)
        tap(acknowledge, in: app)
        tap(open, in: app)
        XCTAssertTrue(app.navigationBars["出力プレビュー（見本）"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["集計額　20,000円"].exists)
        for _ in 0..<3 where !included.exists { app.swipeUp() }
        XCTAssertTrue(included.exists)
        XCTAssertTrue(app.staticTexts["集計対象額　20,000円"].exists)
        XCTAssertFalse(excluded.exists)
        tap(app.buttons["プレビューを閉じる"], in: app)
        XCTAssertTrue(app.navigationBars["明細の確認"].waitForExistence(timeout: 5))
        XCTAssertFalse(open.exists)
    }
}
