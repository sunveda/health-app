package com.sunveda.healthapp.features

import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.hasText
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

    private fun visit(label: String) {
        val tab = SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Tab)
        compose.onNode(tab and hasText(label)).performClick().assertIsSelected()
    }

    private fun press(label: String) {
        compose.onNodeWithText(label).performScrollTo().assertIsDisplayed().performClick()
    }

    private fun checkFreshReview() {
        compose.onNodeWithText("明細の確認").assertExists()
        compose.onNodeWithText("注意事項を理解しました").assertExists()
        compose.onNodeWithText("確認を取り消す").assertDoesNotExist()
        compose.onNodeWithText("出力プレビューを表示").assertDoesNotExist()
        compose.onNodeWithText("出力プレビュー（見本）").assertDoesNotExist()
    }

    @Test
    fun leavingExpensesClearsBothAcknowledgementAndPreview() {
        visit("Expenses")
        val sample = "記録のある診察費"
        for (openPreview in listOf(false, true)) {
            press(sample)
            checkFreshReview()
            press("注意事項を理解しました")
            compose.onNodeWithText("出力プレビューを表示").assertExists()
            if (openPreview) {
                press("出力プレビューを表示")
                compose.onNodeWithText("出力プレビュー（見本）").assertExists()
                compose.onNodeWithText("SYNTH-LINE-001").assertExists()
            }
            visit("Settings")
            compose.onNodeWithText("SYNTH-LINE-001").assertDoesNotExist()
            visit("Expenses")
            compose.onNodeWithText("医療費サンプル").assertExists()
            press(sample)
            checkFreshReview()
            press("サンプル一覧へ戻る")
        }
    }

    @Test
    fun androidBackFromPreviewResetsConfirmationBeforeReturningToTheSelectedYear() {
        val dispatcher = compose.activity.onBackPressedDispatcher
        fun back() = compose.runOnIdle { dispatcher.onBackPressed() }
        val sample = "処方薬と歯科治療の記録"
        fun expectFilteredList() {
            compose.onNodeWithText("医療費サンプル").assertExists()
            compose.onNodeWithText("対象年：2025年").assertExists()
            compose.onNodeWithText(sample).assertExists()
            compose.onNodeWithText("記録のある診察費").assertDoesNotExist()
            compose.onNodeWithText("SYNTH-LINE-012").assertDoesNotExist()
            compose.onNodeWithText("出力プレビュー（見本）").assertDoesNotExist()
        }

        visit("Expenses")
        press("対象年：すべての年")
        compose.onNodeWithText("2025年").performClick()
        expectFilteredList()
        press(sample)
        checkFreshReview()
        press("注意事項を理解しました")
        press("出力プレビューを表示")
        compose.onNodeWithText("出力プレビュー（見本）").assertExists()
        compose.onNodeWithText("SYNTH-LINE-012").assertExists()
        compose.onNodeWithText("SYNTH-LINE-013").assertExists()

        back()
        checkFreshReview()
        compose.onNodeWithText("2025年 ｜ プレビューを確認できます").assertExists()
        compose.onNodeWithText("集計額　12,000円").assertExists()
        back()
        expectFilteredList()

        press(sample)
        checkFreshReview()
        press("注意事項を理解しました")
        compose.onNodeWithText("出力プレビューを表示").assertExists()
        back()
        expectFilteredList()
        press(sample)
        checkFreshReview()
    }

    @Test
    fun equalTotalsRequireSeparateConfirmationAndShowOnlyTheirOwnLines() {
        visit("Expenses")
        press("記録のある診察費")
        checkFreshReview()
        compose.onNodeWithText("集計額　12,000円").assertExists()
        press("注意事項を理解しました")
        press("確認を取り消す")
        checkFreshReview()
        press("注意事項を理解しました")
        press("出力プレビューを表示")
        compose.onNodeWithText("出力プレビュー（見本）").assertExists()
        compose.onNodeWithText("SYNTH-LINE-001").assertExists()
        compose.onNodeWithText("SYNTH-LINE-012").assertDoesNotExist()
        compose.onNodeWithText("SYNTH-LINE-013").assertDoesNotExist()
        press("サンプル一覧へ戻る")

        press("処方薬と歯科治療の記録")
        checkFreshReview()
        compose.onNodeWithText("集計額　12,000円").assertExists()
        press("注意事項を理解しました")
        press("出力プレビューを表示")
        compose.onNodeWithText("出力プレビュー（見本）").assertExists()
        compose.onNodeWithText("SYNTH-LINE-001").assertDoesNotExist()
        compose.onNodeWithText("SYNTH-LINE-012").assertExists()
        compose.onNodeWithText("SYNTH-LINE-013").assertExists()
        compose.onNodeWithText("集計対象額　4,000円").assertExists()
        compose.onNodeWithText("集計対象額　8,000円").assertExists()
        press("プレビューを閉じる")
        checkFreshReview()
    }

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
