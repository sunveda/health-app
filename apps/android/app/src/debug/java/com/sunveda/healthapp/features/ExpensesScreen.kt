package com.sunveda.healthapp.features

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.paneTitle
import androidx.compose.ui.semantics.semantics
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
    var selectedYear by remember { mutableStateOf<Int?>(null) }
    var selected by remember { mutableStateOf<ExpenseSample?>(null) }
    val sample = selected
    var step by remember(sample?.id) { mutableStateOf(ExpenseReviewStep.Review) }
    var reviewOnly by remember(sample?.id) { mutableStateOf(false) }
    val acknowledgementFocus = remember { FocusRequester() }
    var restoreFocus by remember(sample?.id) { mutableStateOf(false) }
    val pageTitle = when {
        sample == null -> "医療費サンプル"
        step == ExpenseReviewStep.Preview -> "出力プレビュー（見本）"
        else -> "明細の確認"
    }
    fun closePreview() {
        step = ExpenseReviewStep.Review
        restoreFocus = true
    }
    BackHandler(enabled = sample != null) {
        if (step == ExpenseReviewStep.Preview) closePreview() else selected = null
    }
    val numbers = remember { NumberFormat.getIntegerInstance(Locale.JAPAN) }
    fun yen(amount: Int) = numbers.format(amount) + "円"

    key(sample?.id, step == ExpenseReviewStep.Preview) {
        Column(
            modifier.fillMaxSize().semantics { paneTitle = pageTitle }.verticalScroll(rememberScrollState()).padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (catalog == null || sample == null) {
                Text(pageTitle, modifier = Modifier.semantics { heading() }, style = MaterialTheme.typography.headlineMedium)
                Text(notice)
                if (catalog == null) Text("サンプルを読み込めませんでした。")
                val cases = catalog?.cases.orEmpty()
                val years = cases.map { it.year }.distinct().sorted()
                if (years.size > 1) {
                    ExpenseYearMenu(years, selectedYear) { selectedYear = it }
                }
                cases.filter { selectedYear == null || it.year == selectedYear }.forEach { item ->
                    TextButton(onClick = { selected = item }, modifier = Modifier.fillMaxWidth()) {
                        Column(modifier = Modifier.fillMaxWidth()) {
                            Text(item.title, style = MaterialTheme.typography.titleMedium)
                            Text("${item.year}年 ｜ ${item.statusLabel}")
                        }
                    }
                }
            } else {
                val preview = step == ExpenseReviewStep.Preview
                Text(pageTitle, modifier = Modifier.semantics { heading() }, style = MaterialTheme.typography.headlineMedium)
                Text(sample.title, style = MaterialTheme.typography.titleLarge)
                Text("${sample.year}年 ｜ ${sample.statusLabel}")
                Text("${sample.subtotalLabel}　${yen(sample.amount)}")
                Text("判定ルール　${catalog.rules}")
                Text("表示先　この端末の画面")
                Text(notice)
                Text(if (preview) "出力対象の明細" else "明細", style = MaterialTheme.typography.titleMedium)
                if (sample.lines.isEmpty()) Text("このサンプルには明細がありません。")
                val unresolved = sample.lines.filter { it.disposition == "review_required" }
                if (!preview && unresolved.isNotEmpty() && unresolved.size < sample.lines.size) {
                    FilterChip(
                        selected = reviewOnly,
                        onClick = { reviewOnly = !reviewOnly },
                        label = { Text("要確認の明細のみ表示") },
                    )
                }
                val visibleLines = when {
                    preview -> sample.included
                    reviewOnly -> unresolved
                    else -> sample.lines
                }
                for (line in visibleLines) {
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
                    if (preview) {
                        Button(onClick = { closePreview() }) { Text("プレビューを閉じる") }
                    } else {
                        Button(
                            onClick = {
                                step = if (step == ExpenseReviewStep.Review) step.acknowledge(sample) else ExpenseReviewStep.Review
                            },
                            modifier = Modifier.focusRequester(acknowledgementFocus),
                        ) {
                            Text(if (step == ExpenseReviewStep.Review) "注意事項を理解しました" else "確認を取り消す")
                        }
                        if (step == ExpenseReviewStep.Acknowledged) {
                            Button(onClick = { step = step.openPreview(sample) }) { Text("出力プレビューを表示") }
                        }
                        LaunchedEffect(restoreFocus) {
                            if (restoreFocus) {
                                acknowledgementFocus.requestFocus()
                                restoreFocus = false
                            }
                        }
                    }
                }
                TextButton(onClick = { selected = null }) { Text("サンプル一覧へ戻る") }
            }
        }
    }
}

@Composable
private fun ExpenseYearMenu(years: List<Int>, selectedYear: Int?, onSelect: (Int?) -> Unit) {
    var expanded by remember { mutableStateOf(false) }
    fun label(year: Int?) = year?.let { "${it}年" } ?: "すべての年"

    Box {
        TextButton(onClick = { expanded = true }) {
            Text("対象年：" + label(selectedYear))
        }
        DropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
            for (year in listOf<Int?>(null) + years) {
                DropdownMenuItem(
                    text = { Text(label(year)) },
                    onClick = {
                        onSelect(year)
                        expanded = false
                    },
                )
            }
        }
    }
}
