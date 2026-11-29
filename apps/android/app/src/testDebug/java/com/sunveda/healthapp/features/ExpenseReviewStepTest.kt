package com.sunveda.healthapp.features

import org.junit.Assert.assertEquals
import org.junit.Test

class ExpenseReviewStepTest {
    private val included = ExpenseLine("included", 15000, 3000, 12000, "included", "集計対象", null)
    private val ready = ExpenseSample(
        "sample", "見本", 2024, "ready_for_export", "", 12000,
        listOf(included, included.copy(id = "excluded", disposition = "excluded_category", amount = 0)),
    )

    @Test fun previewRequiresSeparateAcknowledgementAndContainsOnlyContributors() {
        val start = ExpenseReviewStep.Review
        assertEquals(start, start.openPreview(ready))
        val acknowledged = start.acknowledge(ready)
        assertEquals(ExpenseReviewStep.Acknowledged, acknowledged)
        assertEquals(ExpenseReviewStep.Preview, acknowledged.openPreview(ready))
        assertEquals(listOf(included), ready.included)
    }

    @Test fun provisionalEmptyAndUnknownCasesCannotOpenPreview() {
        for (status in listOf("review_required", "not_available", "unknown")) {
            val sample = ready.copy(status = status)
            assertEquals(ExpenseReviewStep.Review, ExpenseReviewStep.Review.acknowledge(sample))
            assertEquals(ExpenseReviewStep.Acknowledged, ExpenseReviewStep.Acknowledged.openPreview(sample))
        }
    }
}
