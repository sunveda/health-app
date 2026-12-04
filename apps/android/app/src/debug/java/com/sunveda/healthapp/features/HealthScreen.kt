package com.sunveda.healthapp.features

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.paneTitle
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.sunveda.healthapp.platform.PlatformDependencies

@Composable
fun HealthScreen(dependencies: PlatformDependencies, modifier: Modifier = Modifier) {
    var open by remember { mutableStateOf(false) }
    if (open) {
        WellnessSampleScreen(modifier) { open = false }
    } else {
        HealthStatusScreen(dependencies, modifier) {
            Button(onClick = { open = true }) { Text("健康データの読み取り（見本）") }
        }
    }
}

private data class SamplePrompt(val metric: SampleMetric, val requestGrant: Boolean = false)

@Composable
private fun WellnessSampleScreen(modifier: Modifier, close: () -> Unit) {
    var sample by remember { mutableStateOf(WellnessSample()) }
    var prompt by remember { mutableStateOf<SamplePrompt?>(null) }
    val result = sample.result
    val back = { if (result == null) close() else sample = sample.copy(result = null) }
    BackHandler(enabled = prompt == null, onBack = back)

    val title = result?.let { it.metric.label + "（架空の記録）" } ?: "健康データの読み取り（見本）"
    key(result?.metric, result?.outcome) {
        Column(
            modifier.fillMaxSize().semantics { paneTitle = title }.verticalScroll(rememberScrollState()).padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(title, modifier = Modifier.semantics { heading() }, style = MaterialTheme.typography.headlineSmall)
            if (result == null) {
                Text("この見本では端末の健康データにアクセスしません。すべての記録は架空です。")
                Text("開始時のシナリオ：" + sample.scenario.label)
                for (scenario in SampleScenario.entries) {
                    TextButton(onClick = { sample = WellnessSample(scenario, period = sample.period) }) { Text(scenario.label) }
                }
                val grantedMetrics = SampleMetric.entries.filter { it in sample.grants }
                val access = grantedMetrics.joinToString("・") { it.label }.ifEmpty { "なし" }
                Text("現在の読み取り許可（見本）：" + access)
                var periodMenu by remember { mutableStateOf(false) }
                Box {
                    TextButton(onClick = { periodMenu = true }) {
                        Text("対象期間：2026年" + sample.period.label)
                    }
                    DropdownMenu(expanded = periodMenu, onDismissRequest = { periodMenu = false }) {
                        for (period in SamplePeriod.entries) {
                            DropdownMenuItem(text = { Text(period.label) }, onClick = {
                                sample = sample.copy(period = period)
                                periodMenu = false
                            })
                        }
                    }
                }
                for (metric in SampleMetric.entries) {
                    Button(onClick = { prompt = SamplePrompt(metric) }) { Text(metric.label + "の利用目的") }
                }
            } else {
                val metric = result.metric
                Text("対象期間：2026年" + sample.period.label)
                when (result.outcome) {
                    ReadOutcome.RECORDS -> {
                        val records = metric.records(sample.period)
                        if (records.isEmpty()) Text("この期間に表示できるデータはありません", modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                        for (record in records) Text(record)
                        Button(onClick = { sample = sample.interrupt(metric) }) { Text("読み取り中の権限取り消しを試す") }
                    }
                    ReadOutcome.NEEDS_ACCESS, ReadOutcome.INTERRUPTED -> {
                        val message = if (result.outcome == ReadOutcome.INTERRUPTED) {
                            "読み取り中に権限が変更されました。"
                        } else {
                            metric.label + "を読み取るには、この項目の読み取り権限が必要です。"
                        }
                        Text(message, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                        Button(onClick = { prompt = SamplePrompt(metric, requestGrant = true) }) {
                            Text(metric.label + "の読み取り許可を試す")
                        }
                    }
                    ReadOutcome.GRANTED -> {
                        Text("見本で" + metric.label + "の読み取りを許可しました。",
                            modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                        Button(onClick = { sample = sample.read(metric) }) { Text("架空の" + metric.label + "を表示") }
                    }
                }
            }
            TextButton(onClick = back) { Text(if (result == null) "見本を閉じる" else "シナリオに戻る") }
        }
    }
    prompt?.let { choice ->
        val metric = choice.metric
        AlertDialog(
            onDismissRequest = { prompt = null },
            title = { Text(metric.label + if (choice.requestGrant) "の読み取り許可（見本）" else "の利用目的") },
            text = {
                Text(metric.purpose + if (choice.requestGrant) "\nこの選択は見本の中だけで有効です。端末の権限設定は変わりません。" else "")
            },
            confirmButton = {
                TextButton(onClick = {
                    prompt = null
                    sample = if (choice.requestGrant) sample.grant(metric) else sample.read(metric)
                }) { Text(if (choice.requestGrant) metric.label + "だけ許可する" else "架空の" + metric.label + "を表示") }
            },
            dismissButton = {
                TextButton(onClick = { prompt = null }) { Text(if (choice.requestGrant) "今は許可しない" else "閉じる") }
            },
        )
    }
}
