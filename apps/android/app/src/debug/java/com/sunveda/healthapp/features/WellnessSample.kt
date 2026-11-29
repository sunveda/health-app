package com.sunveda.healthapp.features

internal enum class SampleMetric(val label: String, val purpose: String, val records: List<String>) {
    STEPS("歩数", "選んだ期間の歩数を、この端末で確認するために使います。歩数をサーバーに送信することはありません。", listOf("11月2日：0歩", "11月3日：600歩")),
    HEART_RATE("心拍数", "選んだ期間に記録された心拍数を、この端末で確認するために使います。心拍数をサーバーに送信することはありません。", listOf("11月3日：72回/分")),
}

internal enum class SampleScenario(val label: String, val grants: Set<SampleMetric>) {
    STEPS_ONLY("歩数のみ許可", setOf(SampleMetric.STEPS)),
    BOTH("両方を許可", SampleMetric.entries.toSet()),
}

internal enum class ReadOutcome { RECORDS, NEEDS_ACCESS, INTERRUPTED, GRANTED }
internal data class SampleRead(val metric: SampleMetric, val outcome: ReadOutcome)

internal data class WellnessSample(
    val scenario: SampleScenario = SampleScenario.STEPS_ONLY,
    val grants: Set<SampleMetric> = scenario.grants,
    val result: SampleRead? = null,
) {
    fun read(metric: SampleMetric) = copy(result = SampleRead(metric,
        if (metric in grants) ReadOutcome.RECORDS else ReadOutcome.NEEDS_ACCESS))

    fun interrupt(metric: SampleMetric) = copy(grants = grants - metric,
        result = SampleRead(metric, ReadOutcome.INTERRUPTED))

    fun grant(metric: SampleMetric) = copy(grants = grants + metric,
        result = SampleRead(metric, ReadOutcome.GRANTED))
}
