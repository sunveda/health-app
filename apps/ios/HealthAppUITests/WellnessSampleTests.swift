import XCTest

final class WellnessSampleTests: XCTestCase {
    func testEmptyReadsAndLimitedHistoryFromHealthTab() {
        let app = XCUIApplication()
        app.launch()
        app.tabBars.buttons["Health"].tap()
        app.buttons["wellness-sample-entry"].tap()

        let empty = app.staticTexts["この期間に表示できるデータはありません"]
        let recordedZero = app.staticTexts["11月2日：0歩"]
        let steps = app.buttons["歩数の利用目的"]
        let readSteps = app.buttons["架空の歩数を表示"]
        let close = app.buttons["閉じる"]
        steps.tap()
        XCTAssertTrue(readSteps.exists)
        XCTAssertFalse(empty.exists)
        close.tap()
        for scenario in ["記録なし", "読み取り共有なし"] {
            app.buttons[scenario].tap()
            steps.tap()
            readSteps.tap()
            XCTAssertTrue(empty.waitForExistence(timeout: 5))
            XCTAssertFalse(recordedZero.exists)
            close.tap()
        }
        app.buttons["一部の期間のみ"].tap()
        steps.tap()
        readSteps.tap()
        XCTAssertTrue(recordedZero.waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["11月3日：600歩"].exists)
        XCTAssertFalse(empty.exists)
        close.tap()
        app.buttons["心拍数の利用目的"].tap()
        app.buttons["架空の心拍数を表示"].tap()
        XCTAssertTrue(app.staticTexts["11月3日：72回/分"].waitForExistence(timeout: 5))
        XCTAssertFalse(recordedZero.exists)
        close.tap()
    }
    func testChangingDayRequiresANewReadAndDistinguishesZero() {
        let app = XCUIApplication()
        app.launch()
        app.tabBars.buttons["Health"].tap()
        app.buttons["wellness-sample-entry"].tap()
        app.buttons["一部の期間のみ"].tap()
        let picker = app.buttons["wellness-sample-period"]
        let empty = app.staticTexts["この期間に表示できるデータはありません"]
        let zero = app.staticTexts["11月2日：0歩"]
        for (day, metric, hasZero) in [("11月1日", "歩数", false), ("11月2日", "歩数", true), ("11月2日", "心拍数", false)] {
            picker.tap()
            app.buttons[day].tap()
            XCTAssertFalse(zero.exists)
            app.buttons[metric + "の利用目的"].tap()
            let read = app.buttons["架空の" + metric + "を表示"]
            XCTAssertFalse(empty.exists)
            read.tap()
            XCTAssertTrue((hasZero ? zero : empty).waitForExistence(timeout: 5))
            XCTAssertFalse((hasZero ? empty : zero).exists)
            XCTAssertFalse(app.staticTexts["11月3日：600歩"].exists)
            app.buttons["閉じる"].tap()
        }
    }

}
