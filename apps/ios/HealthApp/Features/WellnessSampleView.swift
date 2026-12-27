#if DEBUG
import SwiftUI

private enum SampleScenario: String, CaseIterable {
    case empty = "記録なし"
    case withheld = "読み取り共有なし"
    case limited = "一部の期間のみ"
}

private enum SamplePeriod: String, CaseIterable {
    case all = "11月1日〜3日"
    case first = "11月1日"
    case second = "11月2日"
    case third = "11月3日"

    var days: Set<SamplePeriod> {
        self == .all ? [.first, .second, .third] : [self]
    }
}

private enum SampleMetric: String, CaseIterable {
    case steps = "歩数"
    case heartRate = "心拍数"

    var purpose: String {
        switch self {
        case .steps: return "選んだ期間の歩数を、この端末で確認するために使います。歩数をサーバーに送信することはありません。"
        case .heartRate: return "選んだ期間に記録された心拍数を、この端末で確認するために使います。心拍数をサーバーに送信することはありません。"
        }
    }

    func records(in period: SamplePeriod, excluding emptyDays: Set<SamplePeriod>) -> [String] {
        let observations: [(SamplePeriod, String)]
        switch self {
        case .steps: observations = [(.second, "0歩"), (.third, "600歩")]
        case .heartRate: observations = [(.third, "72回/分")]
        }
        return observations.compactMap { day, value in
            guard period.days.contains(day), !emptyDays.contains(day) else { return nil }
            return day.rawValue + "：" + value
        }
    }
}

struct WellnessSampleView: View {
    @State private var scenario = SampleScenario.empty
    @State private var period = SamplePeriod.all
    @State private var choosingPeriod = false
    @State private var emptyDays: [SampleMetric: Set<SamplePeriod>] = [:]

    var body: some View {
        List {
            Text("この見本では端末の健康データにアクセスしません。すべての記録は架空です。")
            Section("確認用のシナリオ") {
                ForEach(SampleScenario.allCases, id: \.self) { item in
                    Button {
                        if scenario != item { emptyDays.removeAll() }
                        scenario = item
                    } label: {
                        HStack {
                            Text(item.rawValue)
                            Spacer()
                            if scenario == item { Image(systemName: "checkmark").accessibilityHidden(true) }
                        }
                    }
                    .accessibilityAddTraits(scenario == item ? .isSelected : [])
                }
            }
            Button {
                choosingPeriod = true
            } label: {
                LabeledContent("対象期間（2026年11月）", value: period.rawValue)
            }
            .accessibilityIdentifier("wellness-sample-period")
            .confirmationDialog("対象期間（2026年11月）", isPresented: $choosingPeriod, titleVisibility: .visible) {
                ForEach(SamplePeriod.allCases, id: \.self) { day in
                    Button(day.rawValue) { period = day }
                }
                Button("キャンセル", role: .cancel) {}
            }
            Section("利用目的") {
                ForEach(SampleMetric.allCases, id: \.self) { metric in
                    NavigationLink(metric.rawValue + "の利用目的") {
                        SampleMetricView(metric: metric, scenario: scenario, period: period, emptyDays: $emptyDays)
                    }
                    .accessibilityIdentifier("wellness-purpose-" + metric.rawValue)
                }
            }
        }
        .navigationTitle("健康データ（見本）")
        .navigationBarTitleDisplayMode(.inline)
    }
}

private struct SampleMetricView: View {
    let metric: SampleMetric
    let scenario: SampleScenario
    let period: SamplePeriod
    @Binding var emptyDays: [SampleMetric: Set<SamplePeriod>]
    @Environment(\.dismiss) private var dismiss
    @State private var showRecords = false
    @State private var didRetry = false

    var body: some View {
        List {
            if showRecords {
                Section("対象期間：2026年" + period.rawValue) {
                    let records = scenario == .limited
                        ? metric.records(in: period, excluding: emptyDays[metric] ?? [])
                        : []
                    if records.isEmpty {
                        Text("この期間に表示できるデータはありません")
                    } else {
                        ForEach(records, id: \.self) { record in Text(record) }
                        Button("空の読み取り結果で更新する（見本）") {
                            didRetry = false
                            emptyDays[metric, default: []].formUnion(period.days)
                        }
                    }
                    if didRetry { Text("再読み取り済み") }
                    Button("もう一度読み取る（見本）") {
                        didRetry = true
                        if scenario == .limited {
                            emptyDays[metric, default: []].subtract(period.days)
                        }
                    }
                }
            } else {
                Text(metric.purpose)
                Button("架空の" + metric.rawValue + "を表示") { showRecords = true }
            }
            Button("閉じる") { dismiss() }
        }
        // The purpose can require several screens at large text sizes.
        // Start the records at the top instead of inheriting that scroll position.
        .id(showRecords)
        .navigationTitle(metric.rawValue + (showRecords ? "（架空の記録）" : "の利用目的"))
        .navigationBarTitleDisplayMode(.inline)
    }
}
#endif
