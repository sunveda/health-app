package com.sunveda.healthapp.features

import org.json.JSONObject

internal data class ExpenseCatalog(val rules: String, val cases: List<ExpenseSample>) {
    companion object {
        fun decode(text: String): ExpenseCatalog {
            val catalog = JSONObject(text)
            val cases = catalog.getJSONArray("cases")
            return ExpenseCatalog(catalog.getString("rulesVersion"), List(cases.length()) { index ->
                val sample = cases.getJSONObject(index)
                val lines = sample.getJSONArray("lines")
                ExpenseSample(
                    sample.getString("caseId"), sample.getString("titleJa"), sample.getInt("taxYear"),
                    sample.getString("calculationStatus"), sample.getString("statusJa"), sample.getInt("eligibleAmountJpy"),
                    List(lines.length()) { i ->
                        val line = lines.getJSONObject(i)
                        ExpenseLine(
                            line.getString("lineId"), line.getInt("amountJpy"), line.getInt("reimbursedJpy"),
                            line.getInt("eligibleAmountJpy"), line.getString("disposition"), line.getString("dispositionJa"),
                            if (line.isNull("reasonJa")) null else line.getString("reasonJa"),
                        )
                    },
                )
            })
        }
    }
}

internal data class ExpenseSample(
    val id: String, val title: String, val year: Int, val status: String,
    val statusLabel: String, val amount: Int, val lines: List<ExpenseLine>,
) {
    val ready get() = status == "ready_for_export"
    val subtotalLabel get() = if (status == "review_required") "暫定小計" else "集計額"
    val included get() = lines.filter { it.disposition == "included" }
}

internal data class ExpenseLine(
    val id: String, val paid: Int, val reimbursed: Int, val amount: Int,
    val disposition: String, val label: String, val reason: String?,
)

internal enum class ExpenseReviewStep {
    Review, Acknowledged, Preview;

    fun acknowledge(sample: ExpenseSample) =
        if (this == Review && sample.ready) Acknowledged else this

    fun openPreview(sample: ExpenseSample) =
        if (this == Acknowledged && sample.ready) Preview else this
}
