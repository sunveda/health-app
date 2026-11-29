#if DEBUG
import SwiftUI

private let sampleNotice = "架空の明細と仮の判定ルールを使った操作例です。税務申告には使用できません。"

private func yen(_ amount: Int) -> String {
    amount.formatted(.number.locale(Locale(identifier: "ja_JP"))) + "円"
}

struct ExpenseSampleList: View {
    private static let catalog = try? ExpenseSampleCatalog.bundled()

    var body: some View {
        List {
            Text(sampleNotice)
            if let catalog = Self.catalog {
                ForEach(catalog.cases) { sample in
                    NavigationLink {
                        ExpenseSampleDetail(sample: sample, rulesVersion: catalog.rulesVersion)
                    } label: {
                        VStack(alignment: .leading) {
                            Text(sample.titleJa)
                            Text(sample.statusJa).font(.subheadline).foregroundStyle(.secondary)
                        }
                    }
                    .accessibilityIdentifier(sample.caseId)
                }
            } else {
                Text("サンプルを読み込めませんでした。")
            }
        }
        .navigationTitle("医療費サンプル")
    }
}

private struct ExpenseSampleDetail: View {
    let sample: ExpenseSample
    let rulesVersion: String
    @State private var step = ExpenseReviewStep.review

    var body: some View {
        List {
            Section {
                Text(sample.titleJa).font(.headline)
                Text("\(String(sample.taxYear))年 ｜ \(sample.statusJa)")
                Text("\(sample.subtotalLabel)　\(yen(sample.eligibleAmountJpy))")
                Text("判定ルール　\(rulesVersion)")
                Text("表示先　この端末の画面")
                Text(sampleNotice)
            }
            Section(step == .preview ? "出力対象の明細" : "明細") {
                if sample.lines.isEmpty { Text("このサンプルには明細がありません。") }
                ForEach(step == .preview ? sample.included : sample.lines) { line in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(line.lineId).font(.headline)
                        if step != .preview {
                            Text(line.dispositionJa)
                            if let reason = line.reasonJa { Text(reason) }
                            Text("支払額　\(yen(line.amountJpy))")
                            Text("補填額　\(yen(line.reimbursedJpy))")
                        }
                        Text("集計対象額　\(yen(line.eligibleAmountJpy))")
                    }
                }
            }
            if sample.ready {
                Section {
                    switch step {
                    case .review:
                        Button("注意事項を理解しました") { step.acknowledge(sample) }
                    case .acknowledged:
                        Button("出力プレビューを表示") { step.openPreview(sample) }
                        Button("確認を取り消す") { step = .review }
                    case .preview:
                        Button("プレビューを閉じる") { step = .review }
                    }
                }
            }
        }
        .navigationTitle(step == .preview ? "出力プレビュー（見本）" : "明細の確認")
        .onDisappear { step = .review }
    }
}
#endif
