#if DEBUG
import XCTest
@testable import HealthApp

final class ExpenseReviewTests: XCTestCase {
    func testPackagedSamplesRequireTwoActionsAndRetainOnlyIncludedLines() throws {
        let samples = try ExpenseSampleCatalog.bundled()
        XCTAssertEqual(samples.cases.count, 11)
        XCTAssertEqual(Set(samples.cases.map(\.taxYear)), [2024, 2025])
        let ready = try XCTUnwrap(samples.cases.first { $0.caseId == "SYNTH-CASE-ineligible-does-not-block" })
        var step = ExpenseReviewStep.review
        step.openPreview(ready)
        XCTAssertEqual(step, .review)
        step.acknowledge(ready)
        XCTAssertEqual(step, .acknowledged)
        step.openPreview(ready)
        XCTAssertEqual(step, .preview)
        XCTAssertEqual(ready.included.map(\.lineId), ["SYNTH-LINE-010"])
        XCTAssertEqual(ready.eligibleAmountJpy, 20000)
        for sample in samples.cases where !sample.ready {
            step = .review
            step.acknowledge(sample)
            step.openPreview(sample)
            XCTAssertEqual(step, .review)
        }
    }
}
#endif
