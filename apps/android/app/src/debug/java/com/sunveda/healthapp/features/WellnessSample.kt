package com.sunveda.healthapp.features

internal enum class SamplePeriod(val label: String) {
    ALL("11月1日〜3日"), FIRST("11月1日"), SECOND("11月2日"), THIRD("11月3日"),
}

internal enum class SampleMetric(val label: String, val purpose: String, private val observations: List<Pair<SamplePeriod, String>>) {
    STEPS("歩数", "選んだ期間の歩数を、この端末で確認するために使います。歩数をサーバーに送信することはありません。", listOf(SamplePeriod.SECOND to "0歩", SamplePeriod.THIRD to "600歩")),
    HEART_RATE("心拍数", "選んだ期間に記録された心拍数を、この端末で確認するために使います。心拍数をサーバーに送信することはありません。", listOf(SamplePeriod.THIRD to "72回/分"));

    fun records(period: SamplePeriod) = observations.filter { (day, _) ->
        period == SamplePeriod.ALL || period == day
    }.map { (day, value) -> day.label + "：" + value }
}

internal enum class SampleScenario(val label: String, val grants: Set<SampleMetric>) {
    NONE("どちらも未許可", emptySet()),
    STEPS_ONLY("歩数のみ許可", setOf(SampleMetric.STEPS)),
    BOTH("両方を許可", SampleMetric.entries.toSet()),
}

internal enum class ReadOutcome { RECORDS, NEEDS_ACCESS, INTERRUPTED, GRANTED }
internal data class SampleRead(val metric: SampleMetric, val outcome: ReadOutcome)

internal data class WellnessSample(
    val scenario: SampleScenario = SampleScenario.STEPS_ONLY,
    val grants: Set<SampleMetric> = scenario.grants,
    val result: SampleRead? = null,
    val period: SamplePeriod = SamplePeriod.ALL,
) {
    fun read(metric: SampleMetric) = copy(result = SampleRead(metric,
        if (metric in grants) ReadOutcome.RECORDS else ReadOutcome.NEEDS_ACCESS))

    fun interrupt(metric: SampleMetric) = copy(grants = grants - metric,
        result = SampleRead(metric, ReadOutcome.INTERRUPTED))

    fun grant(metric: SampleMetric) = copy(grants = grants + metric,
        result = SampleRead(metric, ReadOutcome.GRANTED))
}
