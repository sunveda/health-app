#if DEBUG
import XCTest
@testable import HealthApp

final class ExpenseReviewTests: XCTestCase {
    func testBundledExpenseCasesAgreeOnContributorsAndPreviewAccess() throws {
        let catalog = try ExpenseSampleCatalog.bundled()
        XCTAssertEqual(catalog.rulesVersion, "synthetic-expenses-v1")
        // Two examples have the same total but different years and source lines.
        let ready: [String: (year: Int, total: Int, ids: [String])] = [
            "SYNTH-CASE-documented-consultation": (2024, 12000, ["SYNTH-LINE-001"]),
            "SYNTH-CASE-ineligible-does-not-block": (2024, 20000, ["SYNTH-LINE-010"]),
            "SYNTH-CASE-prescription-and-dental": (2025, 12000, ["SYNTH-LINE-012", "SYNTH-LINE-013"])
        ]
        XCTAssertEqual(catalog.cases.count, 11)
        XCTAssertEqual(Set(catalog.cases.map(\.caseId)).count, 11)
        XCTAssertEqual(Set(catalog.cases.filter(\.ready).map(\.caseId)), Set(ready.keys))
        for sample in catalog.cases {
            let id = sample.caseId
            let expected = ready[id]
            let contributors = sample.included
            XCTAssertEqual(contributors.reduce(0) { $0 + $1.eligibleAmountJpy }, sample.eligibleAmountJpy, id)
            for row in contributors {
                XCTAssertEqual(row.amountJpy - row.reimbursedJpy, row.eligibleAmountJpy, id)
                XCTAssertGreaterThan(row.eligibleAmountJpy, 0, id)
            }
            if let expected {
                XCTAssertEqual(sample.taxYear, expected.year, id)
                XCTAssertEqual(sample.eligibleAmountJpy, expected.total, id)
                XCTAssertEqual(contributors.map(\.lineId), expected.ids, id)
            } else if id == "SYNTH-CASE-mixed-documented-and-review" {
                XCTAssertEqual(sample.eligibleAmountJpy, 6000)
                XCTAssertEqual(contributors.map(\.lineId), ["SYNTH-LINE-004"])
                XCTAssertEqual(sample.requiringReview.map(\.lineId), ["SYNTH-LINE-005"])
            } else {
                XCTAssertTrue(contributors.isEmpty, id)
            }
            var step = ExpenseReviewStep.review
            step.openPreview(sample)
            XCTAssertEqual(step, .review, id)
            step.acknowledge(sample)
            XCTAssertEqual(step, expected == nil ? .review : .acknowledged, id)
            step.openPreview(sample)
            XCTAssertEqual(step, expected == nil ? .review : .preview, id)
        }
        XCTAssertTrue(catalog.cases.contains { $0.caseId == "SYNTH-CASE-mixed-documented-and-review" })
    }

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
