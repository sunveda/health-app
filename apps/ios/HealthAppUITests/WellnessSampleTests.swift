import XCTest

final class WellnessSampleTests: XCTestCase {
    override func setUp() {
        super.setUp()
        continueAfterFailure = false
        XCUIDevice.shared.orientation = .portrait
    }

    private func tapRow(_ id: String, in app: XCUIApplication, towardTop: Bool = false,
                        file: StaticString = #filePath, line: UInt = #line) {
        let row = app.descendants(matching: .any).matching(identifier: id).firstMatch
        app.tapRow(row, towardTop: towardTop, file: file, line: line)
    }

    private func choosePeriod(_ day: String, in app: XCUIApplication,
                              file: StaticString = #filePath, line: UInt = #line) {
        // The previous screen's controls can still be present during the pop.
        // Wait for the sample list before scrolling or tapping the period button.
        let list = app.navigationBars["健康データ（見本）"]
        XCTAssertTrue(list.waitForExistence(timeout: 5), file: file, line: line)
        let period = app.buttons["wellness-sample-period"]
        app.reveal(period, coordinateTap: true, file: file, line: line)
        let ready = NSPredicate { _, _ in
            list.exists && !app.buttons["閉じる"].exists && period.isHittable
        }
        let check = XCTNSPredicateExpectation(predicate: ready, object: nil)
        XCTAssertEqual(XCTWaiter.wait(for: [check], timeout: 5), .completed,
                       "Period picker is not ready", file: file, line: line)
        period.tap()
        let choice = app.buttons[day]
        XCTAssertTrue(choice.waitForExistence(timeout: 5), "Missing date choice " + day,
                      file: file, line: line)
        choice.tap()
    }

    func testRelaunchClearsSampleScenarioPeriodAndEmptyRefresh() {
        let app = XCUIApplication()
        let empty = app.staticTexts["この期間に表示できるデータはありません"]
        let zero = app.staticTexts["11月2日：0歩"]
        let steps = app.staticTexts["11月3日：600歩"]
        let read = app.buttons["架空の歩数を表示"]
        func launchSample() {
            app.launch()
            app.buttons.matching(identifier: "Health").firstMatch.tap()
            app.buttons["wellness-sample-entry"].tap()
            let initial = app.buttons["記録なし"]
            app.reveal(initial)
            XCTAssertTrue(initial.waitForExistence(timeout: 5))
            XCTAssertTrue(initial.isSelected)
            XCTAssertFalse(empty.exists)
            XCTAssertFalse(zero.exists)
            XCTAssertFalse(steps.exists)
        }

        launchSample()
        tapRow("一部の期間のみ", in: app)
        choosePeriod("11月2日", in: app)
        tapRow("wellness-purpose-歩数", in: app)
        app.tapRow(read)
        XCTAssertTrue(zero.waitForExistence(timeout: 5))
        XCTAssertFalse(steps.exists)
        tapRow("空の読み取り結果で更新する（見本）", in: app)
        XCTAssertTrue(empty.waitForExistence(timeout: 5))
        XCTAssertFalse(zero.exists)
        app.terminate()

        launchSample()
        tapRow("一部の期間のみ", in: app)
        tapRow("wellness-purpose-歩数", in: app)
        if !read.exists { app.reveal(read) }
        XCTAssertTrue(read.waitForExistence(timeout: 5))
        XCTAssertFalse(empty.exists)
        XCTAssertFalse(zero.exists)
        XCTAssertFalse(steps.exists)
        app.tapRow(read)
        XCTAssertTrue(zero.waitForExistence(timeout: 5))
        XCTAssertTrue(steps.exists)
        XCTAssertFalse(empty.exists)
    }

    func testEmptyReadsAndLimitedHistoryFromHealthTab() {
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Health").firstMatch.tap()
        app.buttons["wellness-sample-entry"].tap()

        let empty = app.staticTexts["この期間に表示できるデータはありません"]
        let recordedZero = app.staticTexts["11月2日：0歩"]
        let readSteps = app.buttons["架空の歩数を表示"]
        let close = app.buttons["閉じる"]
        tapRow("wellness-purpose-歩数", in: app)
        if !readSteps.exists { app.reveal(readSteps) }
        XCTAssertTrue(readSteps.exists)
        XCTAssertFalse(empty.exists)
        app.tapRow(close)
        for scenario in ["記録なし", "読み取り共有なし"] {
            tapRow(scenario, in: app, towardTop: true)
            tapRow("wellness-purpose-歩数", in: app)
            app.tapRow(readSteps)
            XCTAssertTrue(empty.waitForExistence(timeout: 5))
            XCTAssertFalse(recordedZero.exists)
            tapRow("もう一度読み取る（見本）", in: app)
            XCTAssertTrue(app.staticTexts["再読み取り済み"].waitForExistence(timeout: 5))
            XCTAssertTrue(empty.exists)
            XCTAssertFalse(recordedZero.exists)
            app.tapRow(close)
        }
        tapRow("一部の期間のみ", in: app, towardTop: true)
        tapRow("wellness-purpose-歩数", in: app)
        app.tapRow(readSteps)
        XCTAssertTrue(recordedZero.waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["11月3日：600歩"].exists)
        XCTAssertFalse(empty.exists)
        app.tapRow(close)
        tapRow("wellness-purpose-心拍数", in: app)
        app.tapRow(app.buttons["架空の心拍数を表示"])
        XCTAssertTrue(app.staticTexts["11月3日：72回/分"].waitForExistence(timeout: 5))
        XCTAssertFalse(recordedZero.exists)
        app.tapRow(close)
    }
    func testEmptyRefreshReplacesOnlyTheSelectedMetric() {
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Health").firstMatch.tap()
        app.buttons["wellness-sample-entry"].tap()
        tapRow("一部の期間のみ", in: app)
        tapRow("wellness-purpose-歩数", in: app)
        app.tapRow(app.buttons["架空の歩数を表示"])
        let recordedZero = app.staticTexts["11月2日：0歩"]
        let empty = app.staticTexts["この期間に表示できるデータはありません"]
        XCTAssertTrue(recordedZero.waitForExistence(timeout: 5))
        tapRow("空の読み取り結果で更新する（見本）", in: app)
        XCTAssertTrue(empty.waitForExistence(timeout: 5))
        XCTAssertFalse(recordedZero.exists)
        XCTAssertFalse(app.staticTexts["11月3日：600歩"].exists)
        app.tapRow(app.buttons["閉じる"])

        tapRow("wellness-purpose-心拍数", in: app)
        app.tapRow(app.buttons["架空の心拍数を表示"])
        XCTAssertTrue(app.staticTexts["11月3日：72回/分"].waitForExistence(timeout: 5))
        app.tapRow(app.buttons["閉じる"])
        tapRow("wellness-purpose-歩数", in: app)
        app.tapRow(app.buttons["架空の歩数を表示"])
        XCTAssertTrue(empty.waitForExistence(timeout: 5))
        XCTAssertFalse(recordedZero.exists)
        tapRow("もう一度読み取る（見本）", in: app)
        XCTAssertTrue(recordedZero.waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["11月3日：600歩"].exists)
        XCTAssertFalse(empty.exists)
    }

    func testRefreshAndRetryChangeOnlyTheSelectedDates() {
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Health").firstMatch.tap()
        app.buttons["wellness-sample-entry"].tap()
        tapRow("一部の期間のみ", in: app)

        func readSteps(for period: String) {
            choosePeriod(period, in: app)
            tapRow("wellness-purpose-歩数", in: app)
            app.tapRow(app.buttons["架空の歩数を表示"])
        }

        let zero = app.staticTexts["11月2日：0歩"]
        let later = app.staticTexts["11月3日：600歩"]
        let close = app.buttons["閉じる"]
        readSteps(for: "11月2日")
        XCTAssertTrue(zero.waitForExistence(timeout: 5))
        tapRow("空の読み取り結果で更新する（見本）", in: app)
        app.tapRow(close)
        readSteps(for: "11月1日〜3日")
        XCTAssertTrue(later.waitForExistence(timeout: 5))
        XCTAssertFalse(zero.exists)
        tapRow("空の読み取り結果で更新する（見本）", in: app)
        app.tapRow(close)
        readSteps(for: "11月2日")
        tapRow("もう一度読み取る（見本）", in: app)
        XCTAssertTrue(zero.waitForExistence(timeout: 5))
        app.tapRow(close)
        readSteps(for: "11月1日〜3日")
        XCTAssertTrue(zero.waitForExistence(timeout: 5))
        XCTAssertFalse(later.exists)
        tapRow("もう一度読み取る（見本）", in: app)
        XCTAssertTrue(later.waitForExistence(timeout: 5))
        XCTAssertTrue(zero.exists)
        XCTAssertTrue(app.staticTexts["再読み取り済み"].exists)
    }

    func testScenarioChangeResetsEmptyRefreshAndKeepsSelectedDay() {
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Health").firstMatch.tap()
        app.buttons["wellness-sample-entry"].tap()
        let limited = "一部の期間のみ"
        tapRow(limited, in: app)
        choosePeriod("11月2日", in: app)

        let zero = app.staticTexts["11月2日：0歩"]
        let later = app.staticTexts["11月3日：600歩"]
        let empty = app.staticTexts["この期間に表示できるデータはありません"]
        let close = app.buttons["閉じる"]
        func readSteps(expectZero: Bool) {
            tapRow("wellness-purpose-歩数", in: app)
            let read = app.buttons["架空の歩数を表示"]
            app.reveal(read)
            XCTAssertTrue(read.waitForExistence(timeout: 5))
            XCTAssertFalse(zero.exists)
            XCTAssertFalse(later.exists)
            XCTAssertFalse(empty.exists)
            app.tapRow(read)
            XCTAssertTrue((expectZero ? zero : empty).waitForExistence(timeout: 5))
            XCTAssertFalse((expectZero ? empty : zero).exists)
            XCTAssertFalse(later.exists)
        }

        readSteps(expectZero: true)
        tapRow("空の読み取り結果で更新する（見本）", in: app)
        XCTAssertTrue(empty.waitForExistence(timeout: 5))
        XCTAssertFalse(zero.exists)
        app.tapRow(close)
        readSteps(expectZero: false)
        app.tapRow(close)

        tapRow("読み取り共有なし", in: app, towardTop: true)
        readSteps(expectZero: false)
        app.tapRow(close)
        tapRow(limited, in: app, towardTop: true)
        readSteps(expectZero: true)
    }

    func testReopeningSameDayRequiresReadAndClearsRetryStatus() {
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Health").firstMatch.tap()
        app.buttons["wellness-sample-entry"].tap()
        tapRow("一部の期間のみ", in: app)
        choosePeriod("11月2日", in: app)

        let zero = app.staticTexts["11月2日：0歩"]
        let otherDay = app.staticTexts["11月3日：600歩"]
        let empty = app.staticTexts["この期間に表示できるデータはありません"]
        let retried = app.staticTexts["再読み取り済み"]
        let retry = app.buttons["もう一度読み取る（見本）"]
        let read = app.buttons["架空の歩数を表示"]
        let close = app.buttons["閉じる"]

        func openPurpose() {
            let list = app.navigationBars["健康データ（見本）"]
            XCTAssertTrue(list.waitForExistence(timeout: 5))
            tapRow("wellness-purpose-歩数", in: app)
            app.reveal(read)
            XCTAssertTrue(read.isHittable)
            XCTAssertFalse(zero.exists)
            XCTAssertFalse(otherDay.exists)
            XCTAssertFalse(empty.exists)
            XCTAssertFalse(retried.exists)
            XCTAssertFalse(retry.exists)
        }

        openPurpose()
        app.tapRow(read)
        XCTAssertTrue(zero.waitForExistence(timeout: 5))
        tapRow("空の読み取り結果で更新する（見本）", in: app)
        XCTAssertTrue(empty.waitForExistence(timeout: 5))
        XCTAssertFalse(zero.exists)
        app.tapRow(close)

        // Closing the purpose without reading must not undo the empty refresh.
        openPurpose()
        app.tapRow(close)
        openPurpose()
        app.tapRow(read)
        XCTAssertTrue(empty.waitForExistence(timeout: 5))
        XCTAssertFalse(zero.exists)
        app.tapRow(retry)
        XCTAssertTrue(retried.waitForExistence(timeout: 5))
        XCTAssertTrue(zero.exists)
        XCTAssertFalse(otherDay.exists)
        app.tapRow(close)

        openPurpose()
        app.tapRow(read)
        XCTAssertTrue(zero.waitForExistence(timeout: 5))
        XCTAssertFalse(otherDay.exists)
        XCTAssertFalse(empty.exists)
        XCTAssertFalse(retried.exists)
    }

    func testSwitchingMetricsOnSameDayRequiresSeparateReads() {
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Health").firstMatch.tap()
        app.buttons["wellness-sample-entry"].tap()
        tapRow("一部の期間のみ", in: app)
        choosePeriod("11月3日", in: app)

        let steps = app.staticTexts["11月3日：600歩"]
        let pulse = app.staticTexts["11月3日：72回/分"]
        let empty = app.staticTexts["この期間に表示できるデータはありません"]
        let retry = app.buttons["もう一度読み取る（見本）"]
        let close = app.buttons["閉じる"]
        let readPulse = app.buttons["架空の心拍数を表示"]
        let readSteps = app.buttons["架空の歩数を表示"]

        func openPurpose(_ metric: String, read: XCUIElement, other: XCUIElement) {
            XCTAssertTrue(app.navigationBars["健康データ（見本）"].waitForExistence(timeout: 5))
            tapRow("wellness-purpose-" + metric, in: app)
            app.reveal(read)
            XCTAssertFalse(other.exists)
            XCTAssertFalse(steps.exists)
            XCTAssertFalse(pulse.exists)
            XCTAssertFalse(empty.exists)
            XCTAssertFalse(retry.exists)
        }

        openPurpose("心拍数", read: readPulse, other: readSteps)
        app.tapRow(readPulse)
        XCTAssertTrue(pulse.waitForExistence(timeout: 5))
        XCTAssertFalse(steps.exists)
        tapRow("空の読み取り結果で更新する（見本）", in: app)
        XCTAssertTrue(empty.waitForExistence(timeout: 5))
        XCTAssertFalse(pulse.exists)
        app.tapRow(close)

        openPurpose("歩数", read: readSteps, other: readPulse)
        app.tapRow(close)
        openPurpose("歩数", read: readSteps, other: readPulse)
        app.tapRow(readSteps)
        XCTAssertTrue(steps.waitForExistence(timeout: 5))
        XCTAssertFalse(app.staticTexts["11月2日：0歩"].exists)
        XCTAssertFalse(pulse.exists)
        XCTAssertFalse(empty.exists)
        app.tapRow(close)

        openPurpose("心拍数", read: readPulse, other: readSteps)
        app.tapRow(readPulse)
        XCTAssertTrue(empty.waitForExistence(timeout: 5))
        XCTAssertFalse(pulse.exists)
        app.tapRow(retry)
        XCTAssertTrue(pulse.waitForExistence(timeout: 5))
        XCTAssertFalse(empty.exists)
        XCTAssertFalse(steps.exists)
    }

    func testHeartRateRetryKeepsWithheldSharingAndNoRecordsIndistinguishable() {
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Health").firstMatch.tap()
        app.buttons["wellness-sample-entry"].tap()
        tapRow("一部の期間のみ", in: app)
        choosePeriod("11月3日", in: app)

        let read = app.buttons["架空の心拍数を表示"]
        let pulse = app.staticTexts["11月3日：72回/分"]
        let empty = app.staticTexts["この期間に表示できるデータはありません"]
        let retry = app.buttons["もう一度読み取る（見本）"]
        let retried = app.staticTexts["再読み取り済み"]
        let refresh = app.buttons["空の読み取り結果で更新する（見本）"]
        let close = app.buttons["閉じる"]

        func readHeartRate() {
            tapRow("wellness-purpose-心拍数", in: app)
            app.reveal(read)
            XCTAssertFalse(pulse.exists)
            XCTAssertFalse(empty.exists)
            XCTAssertFalse(retried.exists)
            XCTAssertFalse(retry.exists)
            app.tapRow(read)
        }

        // Begin with a nonempty synthetic result so a stale result is observable.
        readHeartRate()
        XCTAssertTrue(pulse.waitForExistence(timeout: 5))
        app.tapRow(close)

        for scenario in ["読み取り共有なし", "記録なし"] {
            tapRow(scenario, in: app, towardTop: true)
            readHeartRate()
            func checkEmpty() {
                XCTAssertTrue(empty.waitForExistence(timeout: 5))
                XCTAssertFalse(pulse.exists)
                XCTAssertFalse(refresh.exists)
                XCTAssertFalse(app.staticTexts[scenario].exists)
            }
            checkEmpty()
            XCTAssertFalse(retried.exists)
            app.tapRow(retry)
            XCTAssertTrue(retried.waitForExistence(timeout: 5))
            checkEmpty()
            app.tapRow(close)
        }

        tapRow("一部の期間のみ", in: app, towardTop: true)
        readHeartRate()
        XCTAssertTrue(pulse.waitForExistence(timeout: 5))
        XCTAssertFalse(empty.exists)
        XCTAssertFalse(retried.exists)
    }

    func testChangingDayRequiresANewReadAndDistinguishesZero() {
        let app = XCUIApplication()
        app.launch()
        app.buttons.matching(identifier: "Health").firstMatch.tap()
        app.buttons["wellness-sample-entry"].tap()
        tapRow("一部の期間のみ", in: app)
        let empty = app.staticTexts["この期間に表示できるデータはありません"]
        let zero = app.staticTexts["11月2日：0歩"]
        for (day, metric, hasZero) in [("11月1日", "歩数", false), ("11月2日", "歩数", true), ("11月2日", "心拍数", false)] {
            choosePeriod(day, in: app)
            XCTAssertFalse(zero.exists)
            tapRow("wellness-purpose-" + metric, in: app)
            let read = app.buttons["架空の" + metric + "を表示"]
            XCTAssertFalse(empty.exists)
            app.tapRow(read)
            XCTAssertTrue((hasZero ? zero : empty).waitForExistence(timeout: 5))
            XCTAssertFalse((hasZero ? empty : zero).exists)
            XCTAssertFalse(app.staticTexts["11月3日：600歩"].exists)
            app.tapRow(app.buttons["閉じる"])
        }
    }
}
