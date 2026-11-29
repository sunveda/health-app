#if DEBUG
import SwiftUI

private enum SampleScenario: String, CaseIterable {
    case empty = "記録なし"
    case withheld = "読み取り共有なし"
    case limited = "一部の期間のみ"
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

    var records: [String] {
        switch self {
        case .steps: return ["11月2日：0歩", "11月3日：600歩"]
        case .heartRate: return ["11月3日：72回/分"]
        }
    }
}

struct WellnessSampleView: View {
    @State private var scenario = SampleScenario.empty

    var body: some View {
        List {
            Text("この見本では端末の健康データにアクセスしません。すべての記録は架空です。")
            Section("確認用のシナリオ") {
                ForEach(SampleScenario.allCases, id: \.self) { item in
                    Button {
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
            Section("利用目的") {
                ForEach(SampleMetric.allCases, id: \.self) { metric in
                    NavigationLink(metric.rawValue + "の利用目的") {
                        SampleMetricView(metric: metric, scenario: scenario)
                    }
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
    @Environment(\.dismiss) private var dismiss
    @State private var showRecords = false

    var body: some View {
        List {
            if showRecords {
                Section("対象期間：2026年11月1日〜3日") {
                    if scenario == .limited {
                        ForEach(metric.records, id: \.self) { record in Text(record) }
                    } else {
                        Text("この期間に表示できるデータはありません")
                    }
                }
            } else {
                Text(metric.purpose)
                Button("架空の" + metric.rawValue + "を表示") { showRecords = true }
            }
            Button("閉じる") { dismiss() }
        }
        .navigationTitle(metric.rawValue + (showRecords ? "（架空の記録）" : "の利用目的"))
        .navigationBarTitleDisplayMode(.inline)
    }
}
#endif
