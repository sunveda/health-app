#if DEBUG
import Foundation

struct ExpenseSampleCatalog: Decodable {
    let rulesVersion: String
    let cases: [ExpenseSample]

    static func bundled() throws -> Self {
        guard let url = Bundle.main.url(forResource: "expense-review-samples", withExtension: "json") else {
            throw CocoaError(.fileNoSuchFile)
        }
        return try JSONDecoder().decode(Self.self, from: Data(contentsOf: url))
    }
}

struct ExpenseSample: Decodable, Identifiable {
    let caseId: String
    let titleJa: String
    let taxYear: Int
    let calculationStatus: String
    let statusJa: String
    let eligibleAmountJpy: Int
    let lines: [ExpenseSampleLine]

    var id: String { caseId }
    var ready: Bool { calculationStatus == "ready_for_export" }
    var subtotalLabel: String { calculationStatus == "review_required" ? "暫定小計" : "集計額" }
    var requiringReview: [ExpenseSampleLine] { lines.filter { $0.disposition == "review_required" } }
    var included: [ExpenseSampleLine] { lines.filter { $0.disposition == "included" } }
}

struct ExpenseSampleLine: Decodable, Identifiable {
    let lineId: String
    let amountJpy: Int
    let reimbursedJpy: Int
    let eligibleAmountJpy: Int
    let disposition: String
    let dispositionJa: String
    let reasonJa: String?

    var id: String { lineId }
}

enum ExpenseReviewStep {
    case review, acknowledged, preview

    mutating func acknowledge(_ sample: ExpenseSample) {
        if self == .review && sample.ready { self = .acknowledged }
    }

    mutating func openPreview(_ sample: ExpenseSample) {
        if self == .acknowledged && sample.ready { self = .preview }
    }
}
#endif
