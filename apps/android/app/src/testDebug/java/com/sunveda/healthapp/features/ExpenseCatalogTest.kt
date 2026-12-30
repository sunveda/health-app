package com.sunveda.healthapp.features

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class ExpenseCatalogTest {
    private data class Expected(val year: Int, val total: Int, val ids: List<String>)

    @Test
    fun bundledExpenseCasesAgreeOnContributorsAndPreviewAccess() {
        val assets = RuntimeEnvironment.getApplication().assets
        val catalog = assets.open("expense-review-samples.json").bufferedReader(Charsets.UTF_8).use {
            ExpenseCatalog.decode(it.readText())
        }
        assertEquals("synthetic-expenses-v1", catalog.rules)
        // Equal totals across years must still identify different contributors.
        val ready = mapOf(
            "SYNTH-CASE-documented-consultation" to Expected(2024, 12000, listOf("SYNTH-LINE-001")),
            "SYNTH-CASE-ineligible-does-not-block" to Expected(2024, 20000, listOf("SYNTH-LINE-010")),
            "SYNTH-CASE-prescription-and-dental" to Expected(2025, 12000, listOf("SYNTH-LINE-012", "SYNTH-LINE-013")),
        )
        assertEquals(11, catalog.cases.size)
        assertEquals(11, catalog.cases.map { it.id }.toSet().size)
        assertEquals(ready.keys, catalog.cases.filter { it.ready }.map { it.id }.toSet())
        for (sample in catalog.cases) {
            val id = sample.id
            val expected = ready[id]
            val contributors = sample.included
            assertEquals(id, sample.amount, contributors.sumOf { it.amount })
            for (row in contributors) {
                assertEquals(id, row.paid - row.reimbursed, row.amount)
                assertTrue(id, row.amount > 0)
            }
            if (expected != null) {
                assertEquals(id, expected.year, sample.year)
                assertEquals(id, expected.total, sample.amount)
                assertEquals(id, expected.ids, contributors.map { it.id })
            } else if (id == "SYNTH-CASE-mixed-documented-and-review") {
                assertEquals(6000, sample.amount)
                assertEquals(listOf("SYNTH-LINE-004"), contributors.map { it.id })
                assertEquals(listOf("SYNTH-LINE-005"), sample.lines.filter { it.disposition == "review_required" }.map { it.id })
            } else {
                assertTrue(id, contributors.isEmpty())
            }
            val start = ExpenseReviewStep.Review
            assertEquals(id, start, start.openPreview(sample))
            val next = start.acknowledge(sample)
            assertEquals(id, if (expected == null) start else ExpenseReviewStep.Acknowledged, next)
            assertEquals(id, if (expected == null) start else ExpenseReviewStep.Preview, next.openPreview(sample))
        }
        assertTrue(catalog.cases.any { it.id == "SYNTH-CASE-mixed-documented-and-review" })
    }
}
