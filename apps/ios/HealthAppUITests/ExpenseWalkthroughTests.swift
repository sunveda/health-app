import XCTest

final class ExpenseWalkthroughTests: XCTestCase {
    override func setUp() {
        super.setUp()
        continueAfterFailure = false
        XCUIDevice.shared.orientation = .portrait
    }

    private func selectYear(_ year: XCUIElement, in app: XCUIApplication, towardTop: Bool = false) {
        // A menu picker can report a hittable label while the value is below the tab bar.
        app.reveal(year, towardTop: towardTop, coordinateTap: true)
        // A compact row has an inline value. At the largest text size
        // the value wraps below the label, so tap the lower line.
        if year.frame.height > 100 {
            year.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.72)).tap()
        } else {
            year.tap()
        }
    }

    private func openSample(_ id: String, in app: XCUIApplication) {
        app.tapRow(app.buttons["SYNTH-CASE-" + id])
    }

    private func returnToSamples(in app: XCUIApplication,
                                 file: StaticString = #filePath, line: UInt = #line) {
        let detail = app.navigationBars["明細の確認"]
        XCTAssertTrue(detail.waitForExistence(timeout: 5), file: file, line: line)
        let back = detail.buttons.firstMatch
        if back.exists && back.isHittable {
            back.tap()
        } else {
            // On Duo the detail bar can have no button descendants. Use the
            // leading-edge back gesture and verify the same destination.
            let window = app.windows.firstMatch
            let start = window.coordinate(withNormalizedOffset: CGVector(dx: 0.005, dy: 0.5))
            let end = window.coordinate(withNormalizedOffset: CGVector(dx: 0.8, dy: 0.5))
            start.press(forDuration: 0.05, thenDragTo: end)
        }
        XCTAssertTrue(app.navigationBars["医療費サンプル"].waitForExistence(timeout: 5),
                      file: file, line: line)
        XCTAssertFalse(detail.exists, file: file, line: line)
    }

    private func waitForLayout(in app: XCUIApplication, landscape: Bool,
                               file: StaticString = #filePath, line: UInt = #line) {
        let layout = NSPredicate { _, _ in
            let frame = app.windows.firstMatch.frame
            return !frame.isEmpty && (landscape ? frame.width > frame.height : frame.height > frame.width)
        }
        let ready = XCTNSPredicateExpectation(predicate: layout, object: nil)
        let outcome = XCTWaiter.wait(for: [ready], timeout: 8)
        guard outcome == .timedOut else {
            XCTAssertEqual(outcome, .completed, file: file, line: line)
            return
        }

        // Device orientation alone cannot establish that the app rotated.
        let orientation = XCUIDevice.shared.orientation
        let device = orientation.isLandscape ? "landscape" : (orientation.isPortrait ? "portrait" : "other")
        let target = landscape ? "landscape" : "portrait"
        let window = app.windows.firstMatch
        let frame = window.exists ? window.frame : .zero
        let size = String(format: "%.0fx%.0f", frame.width, frame.height)
        XCTFail("Layout timeout expected \(target) device \(device) window \(size)", file: file, line: line)
    }

    func testExpenseYearSurvivesRotation() {
        let device = XCUIDevice.shared
        device.orientation = .portrait
        defer { device.orientation = .portrait }
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Expenses").firstMatch.tap()
        let year = app.buttons["expense-sample-year"]
        if !year.exists { app.reveal(year, coordinateTap: true) }
        XCTAssertTrue(year.waitForExistence(timeout: 5))

        device.orientation = .landscapeLeft
        waitForLayout(in: app, landscape: true)
        selectYear(year, in: app)
        let option = app.buttons["2025年"]
        XCTAssertTrue(option.waitForExistence(timeout: 5))
        option.tap()
        let prescription = app.buttons["SYNTH-CASE-prescription-and-dental"]
        if !prescription.exists { app.reveal(prescription) }
        XCTAssertTrue(prescription.waitForExistence(timeout: 5))
        device.orientation = .portrait
        waitForLayout(in: app, landscape: false)
        XCTAssertFalse(app.buttons["SYNTH-CASE-documented-consultation"].exists)
        app.tapRow(prescription)
        XCTAssertTrue(app.staticTexts["2025年 ｜ プレビューを確認できます"].waitForExistence(timeout: 5))
    }

    func testYearSelectionKeepsOnlyTheSelectedSamplesAndSurvivesReturning() {
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Expenses").firstMatch.tap()
        let year = app.buttons["expense-sample-year"]
        if !year.exists { app.reveal(year, coordinateTap: true) }
        XCTAssertTrue(year.waitForExistence(timeout: 5))
        let consultation = app.buttons["SYNTH-CASE-documented-consultation"]
        if !consultation.exists { app.reveal(consultation) }
        XCTAssertTrue(consultation.exists)
        selectYear(year, in: app, towardTop: true)
        app.buttons["2025年"].tap()
        let prescription = app.buttons["SYNTH-CASE-prescription-and-dental"]
        if !prescription.exists { app.reveal(prescription) }
        XCTAssertTrue(prescription.waitForExistence(timeout: 5))
        XCTAssertFalse(consultation.exists)
        app.tapRow(prescription)
        XCTAssertTrue(app.staticTexts["2025年 ｜ プレビューを確認できます"].waitForExistence(timeout: 5))
        let amount = app.staticTexts["集計額　12,000円"]
        if !amount.exists { app.reveal(amount) }
        XCTAssertTrue(amount.exists)
        returnToSamples(in: app)
        if !prescription.exists { app.reveal(prescription) }
        XCTAssertTrue(prescription.waitForExistence(timeout: 5))
        XCTAssertFalse(consultation.exists)
        selectYear(year, in: app, towardTop: true)
        app.buttons["すべての年"].tap()
        if !consultation.exists { app.reveal(consultation) }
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
                    app.reveal(reviewOnly, coordinateTap: true)
                    XCTAssertTrue(reviewOnly.isHittable)
                    reviewOnly.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.5)).tap()
                    XCTAssertEqual(reviewOnly.value as? String, "1")
                    // The filtered line may not have been created yet on a short screen.
                    let unresolved = app.staticTexts["SYNTH-LINE-005"]
                    if !unresolved.exists { app.reveal(unresolved) }
                    XCTAssertTrue(unresolved.exists)
                    XCTAssertFalse(app.staticTexts["SYNTH-LINE-004"].exists)
                    let reason = app.staticTexts["必要な記録がありません"]
                    if !reason.exists { app.reveal(reason) }
                    XCTAssertTrue(reason.exists)
                    XCTAssertFalse(app.buttons["出力プレビューを表示"].exists)
                    app.reveal(reviewOnly, towardTop: true, coordinateTap: true)
                    reviewOnly.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.5)).tap()
                    XCTAssertEqual(reviewOnly.value as? String, "0")
                } else {
                    XCTAssertFalse(reviewOnly.exists)
                }
                for text in details {
                    let field = app.staticTexts[text]
                    if !field.exists { app.reveal(field) }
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

        device.orientation = .landscapeLeft
        waitForLayout(in: app, landscape: true)
        app.reveal(acknowledge)
        XCTAssertFalse(open.exists)
        acknowledge.tap()
        app.reveal(open)

        device.orientation = .portrait
        waitForLayout(in: app, landscape: false)
        XCTAssertFalse(preview.exists)
        app.tapRow(open)
        XCTAssertTrue(preview.waitForExistence(timeout: 5))

        device.orientation = .landscapeRight
        waitForLayout(in: app, landscape: true)
        XCTAssertTrue(preview.exists)
        let close = app.buttons["プレビューを閉じる"]
        app.reveal(close)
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
            app.reveal(acknowledge)
            XCTAssertTrue(acknowledge.isHittable)
            XCTAssertFalse(app.buttons["確認を取り消す"].exists)
            XCTAssertFalse(open.exists)
            XCTAssertFalse(preview.exists)
        }

        launchReview()
        acknowledge.tap()
        // At maximum text size the new row can be below the iPad viewport.
        // Verify that the preview is reachable without opening it on this launch.
        app.reveal(open)
        XCTAssertTrue(open.isHittable)
        XCTAssertFalse(preview.exists)
        app.terminate()

        launchReview()
        acknowledge.tap()
        app.tapRow(open)
        XCTAssertTrue(preview.waitForExistence(timeout: 5))
        app.terminate()

        launchReview()
    }

    func testEqualTotalsRequireFreshConfirmationAcrossExpenseYears() {
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Expenses").firstMatch.tap()
        let year = app.buttons["expense-sample-year"]
        let acknowledge = app.buttons["注意事項を理解しました"]
        let open = app.buttons["出力プレビューを表示"]

        func review(_ id: String, yearLabel: String) {
            openSample(id, in: app)
            XCTAssertTrue(app.staticTexts[yearLabel + "年 ｜ プレビューを確認できます"].waitForExistence(timeout: 5))
            let subtotal = app.staticTexts["集計額　12,000円"]
            if !subtotal.exists { app.reveal(subtotal) }
            XCTAssertTrue(subtotal.exists)
            app.reveal(acknowledge)
            XCTAssertTrue(acknowledge.isHittable)
            XCTAssertFalse(app.buttons["確認を取り消す"].exists)
            XCTAssertFalse(open.exists)
        }

        func acknowledgeAndLeave() {
            acknowledge.tap()
            app.reveal(open)
            XCTAssertTrue(open.isHittable)
            XCTAssertFalse(app.navigationBars["出力プレビュー（見本）"].exists)
            returnToSamples(in: app)
            selectYear(year, in: app, towardTop: true)
        }

        // The same amount cannot identify the review or carry its acknowledgement.
        review("documented-consultation", yearLabel: "2024")
        acknowledgeAndLeave()
        app.buttons["2025年"].tap()
        review("prescription-and-dental", yearLabel: "2025")
        acknowledgeAndLeave()
        app.buttons["2024年"].tap()
        review("documented-consultation", yearLabel: "2024")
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
        if !excluded.exists { app.reveal(excluded) }
        XCTAssertTrue(excluded.exists)
        XCTAssertTrue(app.staticTexts["対象外の区分"].exists)
        let acknowledge = app.buttons["注意事項を理解しました"]
        let open = app.buttons["出力プレビューを表示"]
        XCTAssertFalse(open.exists)
        app.tapRow(acknowledge)
        app.tapRow(app.buttons["確認を取り消す"])
        XCTAssertFalse(open.exists)

        func returnFromSettings(file: StaticString = #filePath, line: UInt = #line) {
            let settings = app.buttons.matching(identifier: "Settings").firstMatch
            XCTAssertTrue(settings.waitForExistence(timeout: 5), file: file, line: line)
            settings.tap()
            XCTAssertTrue(app.navigationBars["Settings"].waitForExistence(timeout: 5), file: file, line: line)
            app.buttons.matching(identifier: "Expenses").firstMatch.tap()
            XCTAssertTrue(app.navigationBars["明細の確認"].waitForExistence(timeout: 5), file: file, line: line)
            XCTAssertTrue(app.staticTexts["集計額　20,000円"].exists, file: file, line: line)
            app.reveal(acknowledge)
            XCTAssertTrue(acknowledge.isHittable, file: file, line: line)
            XCTAssertFalse(app.buttons["確認を取り消す"].exists, file: file, line: line)
            XCTAssertFalse(open.exists, file: file, line: line)
            XCTAssertFalse(app.navigationBars["出力プレビュー（見本）"].exists, file: file, line: line)
            XCTAssertFalse(app.buttons["プレビューを閉じる"].exists, file: file, line: line)
        }

        app.tapRow(acknowledge)
        app.reveal(open)
        XCTAssertTrue(open.isHittable)
        returnFromSettings()
        app.tapRow(acknowledge)
        app.tapRow(open)
        XCTAssertTrue(app.navigationBars["出力プレビュー（見本）"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["集計額　20,000円"].exists)
        if !included.exists { app.reveal(included) }
        XCTAssertTrue(included.exists)
        XCTAssertTrue(app.staticTexts["集計対象額　20,000円"].exists)
        XCTAssertFalse(excluded.exists)
        returnFromSettings()
        app.tapRow(acknowledge)
        app.tapRow(open)
        XCTAssertTrue(app.navigationBars["出力プレビュー（見本）"].waitForExistence(timeout: 5))
        app.tapRow(app.buttons["プレビューを閉じる"])
        XCTAssertTrue(app.navigationBars["明細の確認"].waitForExistence(timeout: 5))
        XCTAssertFalse(open.exists)
    }
}
