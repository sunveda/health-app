#if DEBUG
import SwiftUI

private let sampleNotice = "架空の明細と仮の判定ルールを使った操作例です。税務申告には使用できません。"

private func yen(_ amount: Int) -> String {
    amount.formatted(.number.locale(Locale(identifier: "ja_JP"))) + "円"
}

struct ExpenseSampleList: View {
    private static let catalog = try? ExpenseSampleCatalog.bundled()
    @State private var selectedYear: Int?

    var body: some View {
        List {
            Text(sampleNotice)
            if let catalog = Self.catalog {
                let years = Set(catalog.cases.map(\.taxYear)).sorted()
                if years.count > 1 {
                    Picker("対象年", selection: $selectedYear) {
                        Text("すべての年").tag(nil as Int?)
                        ForEach(years, id: \.self) { year in
                            Text("\(String(year))年").tag(Optional(year))
                        }
                    }
                    .pickerStyle(.menu)
                    .accessibilityIdentifier("expense-sample-year")
                }
                ForEach(catalog.cases.filter { selectedYear == nil || $0.taxYear == selectedYear }) { sample in
                    NavigationLink {
                        ExpenseSampleDetail(sample: sample, rulesVersion: catalog.rulesVersion)
                    } label: {
                        VStack(alignment: .leading) {
                            Text(sample.titleJa)
                            Text("\(String(sample.taxYear))年 ｜ \(sample.statusJa)").font(.subheadline).foregroundStyle(.secondary)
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
    @State private var reviewOnly = false
    private enum FocusTarget: Hashable { case title, acknowledgement }
    @AccessibilityFocusState private var focus: FocusTarget?

    private var visibleLines: [ExpenseSampleLine] {
        if step == .preview { return sample.included }
        return reviewOnly ? sample.requiringReview : sample.lines
    }

    var body: some View {
        ScrollViewReader { proxy in
            List {
                Section {
                    Text(sample.titleJa).font(.headline)
                        .accessibilityAddTraits(.isHeader)
                        .accessibilityFocused($focus, equals: .title)
                        .id(FocusTarget.title)
                    Text("\(String(sample.taxYear))年 ｜ \(sample.statusJa)")
                    Text("\(sample.subtotalLabel)　\(yen(sample.eligibleAmountJpy))")
                    Text("判定ルール　\(rulesVersion)")
                    Text("表示先　この端末の画面")
                    Text(sampleNotice)
                }
                Section(step == .preview ? "出力対象の明細" : "明細") {
                    if sample.lines.isEmpty { Text("このサンプルには明細がありません。") }
                    if step == .review && !sample.requiringReview.isEmpty && sample.requiringReview.count < sample.lines.count {
                        Toggle("要確認の明細のみ表示", isOn: $reviewOnly)
                            .accessibilityIdentifier("expense-review-only")
                    }
                    ForEach(visibleLines) { line in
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
                        if step == .preview {
                            Button("プレビューを閉じる") { step = .review }
                        } else {
                            Button(step == .review ? "注意事項を理解しました" : "確認を取り消す") {
                                if step == .review { step.acknowledge(sample) } else { step = .review }
                            }
                            .accessibilityFocused($focus, equals: .acknowledgement)
                            .id(FocusTarget.acknowledgement)
                            if step == .acknowledged {
                                Button("出力プレビューを表示") { step.openPreview(sample) }
                            }
                        }
                    }
                }
            }
            .onChange(of: step) { _, next in
                if next == .preview {
                    proxy.scrollTo(FocusTarget.title, anchor: .top)
                    focus = .title
                } else if next == .review {
                    proxy.scrollTo(FocusTarget.acknowledgement, anchor: .center)
                    focus = .acknowledgement
                }
            }
        }
        .navigationTitle(step == .preview ? "出力プレビュー（見本）" : "明細の確認")
        .onDisappear { step = .review }
    }
}
#endif
