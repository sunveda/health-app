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
    fun mixedSampleCanShowOnlyUnresolvedLinesWithoutChangingItsSubtotal() {
        fun open(label: String) = compose.onNodeWithText(label).performScrollTo().performClick()
        val filter = "要確認の明細のみ表示"
        val mixed = "集計できる明細と要確認の明細"
        val resolved = compose.onNodeWithText("SYNTH-LINE-004")
        compose.onNodeWithText("Expenses").performClick()
        open(mixed)
        resolved.assertExists()
        open(filter)
        resolved.assertDoesNotExist()
        compose.onNodeWithText("SYNTH-LINE-005").assertExists()
        compose.onNodeWithText("必要な記録がありません").assertExists()
        compose.onNodeWithText("暫定小計　6,000円").assertExists()
        compose.onNodeWithText("注意事項を理解しました").assertDoesNotExist()
        compose.onNodeWithText("出力プレビューを表示").assertDoesNotExist()
        open(filter)
        resolved.assertExists()
        open(filter)
        open("サンプル一覧へ戻る")
        open(mixed)
        resolved.assertExists()
        for (other in listOf("記録が不足している診察費", "明細がない例")) {
            open("サンプル一覧へ戻る")
            open(other)
            compose.onNodeWithText(filter).assertDoesNotExist()
        }
    }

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
