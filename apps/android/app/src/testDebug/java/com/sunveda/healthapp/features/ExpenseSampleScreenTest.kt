package com.sunveda.healthapp.features

import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import com.sunveda.healthapp.MainActivity
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class ExpenseSampleScreenTest {
    @get:Rule
    val compose = createAndroidComposeRule<MainActivity>()

    @Test
    fun yearFilterSurvivesReturningFromASampleAndCanShowAllYearsAgain() {
        fun tap(label: String) = compose.onNodeWithText(label).performClick()
        fun open(label: String) = compose.onNodeWithText(label).performScrollTo().performClick()
        val consultation = compose.onNodeWithText("記録のある診察費")
        val prescription = "処方薬と歯科治療の記録"

        tap("Expenses")
        consultation.assertExists()
        compose.onNodeWithText(prescription).assertExists()
        open("対象年：すべての年")
        tap("2025年")
        consultation.assertDoesNotExist()
        open(prescription)
        compose.onNodeWithText("2025年 ｜ プレビューを確認できます").assertExists()
        compose.onNodeWithText("集計額　12,000円").assertExists()
        open("サンプル一覧へ戻る")

        consultation.assertDoesNotExist()
        compose.onNodeWithText(prescription).assertExists()
        open("対象年：2025年")
        tap("2024年")
        consultation.assertExists()
        compose.onNodeWithText(prescription).assertDoesNotExist()
        open("対象年：2024年")
        tap("すべての年")
        consultation.assertExists()
        compose.onNodeWithText(prescription).assertExists()
    }
}
