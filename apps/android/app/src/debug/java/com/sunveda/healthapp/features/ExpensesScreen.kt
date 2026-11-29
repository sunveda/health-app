package com.sunveda.healthapp.features

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import java.io.IOException
import java.text.NumberFormat
import java.util.Locale
import org.json.JSONException

private const val notice = "架空の明細と仮の判定ルールを使った操作例です。税務申告には使用できません。"

@Composable
fun ExpensesScreen(modifier: Modifier = Modifier) {
    val assets = LocalContext.current.assets
    val catalog = remember(assets) {
        try {
            assets.open("expense-review-samples.json").bufferedReader(Charsets.UTF_8).use { ExpenseCatalog.decode(it.readText()) }
        } catch (_: IOException) {
            null
        } catch (_: JSONException) {
            null
        }
    }
    var selected by remember { mutableStateOf<ExpenseSample?>(null) }
    val sample = selected
    var step by remember(sample?.id) { mutableStateOf(ExpenseReviewStep.Review) }
    BackHandler(enabled = sample != null) {
        if (step == ExpenseReviewStep.Preview) step = ExpenseReviewStep.Review else selected = null
    }
    val numbers = remember { NumberFormat.getIntegerInstance(Locale.JAPAN) }
    fun yen(amount: Int) = numbers.format(amount) + "円"

    key(sample?.id, step == ExpenseReviewStep.Preview) {
        Column(
            modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (catalog == null || sample == null) {
                Text("医療費サンプル", style = MaterialTheme.typography.headlineMedium)
                Text(notice)
                if (catalog == null) Text("サンプルを読み込めませんでした。")
                catalog?.cases?.forEach { item ->
                    TextButton(onClick = { selected = item }, modifier = Modifier.fillMaxWidth()) {
                        Column(modifier = Modifier.fillMaxWidth()) {
                            Text(item.title, style = MaterialTheme.typography.titleMedium)
                            Text(item.statusLabel)
                        }
                    }
                }
            } else {
                val preview = step == ExpenseReviewStep.Preview
                Text(if (preview) "出力プレビュー（見本）" else "明細の確認", style = MaterialTheme.typography.headlineMedium)
                Text(sample.title, style = MaterialTheme.typography.titleLarge)
                Text("${sample.year}年 ｜ ${sample.statusLabel}")
                Text("${sample.subtotalLabel}　${yen(sample.amount)}")
                Text("判定ルール　${catalog.rules}")
                Text("表示先　この端末の画面")
                Text(notice)
                Text(if (preview) "出力対象の明細" else "明細", style = MaterialTheme.typography.titleMedium)
                if (sample.lines.isEmpty()) Text("このサンプルには明細がありません。")
                for (line in if (preview) sample.included else sample.lines) {
                    HorizontalDivider()
                    Text(line.id)
                    if (!preview) {
                        Text(line.label)
                        line.reason?.let { Text(it) }
                        Text("支払額　${yen(line.paid)}")
                        Text("補填額　${yen(line.reimbursed)}")
                    }
                    Text("集計対象額　${yen(line.amount)}")
                }
                if (sample.ready) {
                    when (step) {
                        ExpenseReviewStep.Review -> Button(onClick = { step = step.acknowledge(sample) }) { Text("注意事項を理解しました") }
                        ExpenseReviewStep.Acknowledged -> {
                            Button(onClick = { step = step.openPreview(sample) }) { Text("出力プレビューを表示") }
                            TextButton(onClick = { step = ExpenseReviewStep.Review }) { Text("確認を取り消す") }
                        }
                        ExpenseReviewStep.Preview -> Button(onClick = { step = ExpenseReviewStep.Review }) { Text("プレビューを閉じる") }
                    }
                }
                TextButton(onClick = { selected = null }) { Text("サンプル一覧へ戻る") }
            }
        }
    }
}
