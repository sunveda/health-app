package com.sunveda.healthapp.features

import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assert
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
class WellnessSampleScreenTest {
    @get:Rule
    val compose = createAndroidComposeRule<MainActivity>()

    private fun visitTab(label: String) {
        val tab = SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Tab)
        compose.onNode(tab and hasText(label)).performClick().assertIsSelected()
    }

    private fun expectFreshSample() {
        compose.onNodeWithText("開始時のシナリオ：歩数のみ許可").assertExists()
        compose.onNodeWithText("現在の読み取り許可（見本）：歩数").assertExists()
        compose.onNodeWithText("対象期間：2026年11月1日〜3日").assertExists()
        compose.onNodeWithText("11月2日：0歩").assertDoesNotExist()
        compose.onNodeWithText("11月3日：72回/分").assertDoesNotExist()
    }

    @Test
    fun androidBackDropsTheResultBeforeClosingAndResettingTheSample() {
        fun go(label: String) = compose.onNodeWithText(label).performScrollTo().performClick()
        val dispatcher = compose.activity.onBackPressedDispatcher
        fun back() = compose.runOnIdle { dispatcher.onBackPressed() }
        visitTab("Health")
        go("健康データの読み取り（見本）")
        go("両方を許可")
        go("対象期間：2026年11月1日〜3日")
        compose.onNodeWithText("11月2日").performClick()
        go("歩数の利用目的")
        compose.onNodeWithText("架空の歩数を表示").performClick()
        compose.onNodeWithText("11月2日：0歩").assertExists()

        back()
        compose.onNodeWithText("11月2日：0歩").assertDoesNotExist()
        compose.onNodeWithText("対象期間：2026年11月2日").assertExists()
        compose.onNodeWithText("現在の読み取り許可（見本）：歩数・心拍数").assertExists()
        back()
        compose.onNodeWithText("対象期間：2026年11月2日").assertDoesNotExist()
        go("健康データの読み取り（見本）")
        expectFreshSample()
    }

    @Test
    fun leavingHealthDropsTheSimulatedGrantAndHeartRateReading() {
        fun go(label: String) = compose.onNodeWithText(label).performScrollTo().performClick()
        fun tap(label: String) = compose.onNodeWithText(label).performClick()
        fun requestRead() {
            go("心拍数の利用目的")
            tap("架空の心拍数を表示")
            compose.onNodeWithText("心拍数を読み取るには、この項目の読み取り権限が必要です。").assertExists()
        }
        visitTab("Health")
        go("健康データの読み取り（見本）")
        go("対象期間：2026年11月1日〜3日")
        tap("11月3日")
        requestRead()
        go("心拍数の読み取り許可を試す")
        tap("心拍数だけ許可する")
        go("架空の心拍数を表示")
        compose.onNodeWithText("11月3日：72回/分").assertExists()

        visitTab("Settings")
        compose.onNodeWithText("11月3日：72回/分").assertDoesNotExist()
        visitTab("Health")
        compose.onNodeWithText("11月3日：72回/分").assertDoesNotExist()
        go("健康データの読み取り（見本）")
        expectFreshSample()
        requestRead()
        compose.onNodeWithText("11月3日：72回/分").assertDoesNotExist()
    }

    @Test
    fun readAccessChangesFromTheHealthTab() {
        fun go(label: String) = compose.onNodeWithText(label).performScrollTo().performClick()
        fun dialogAction(label: String) = compose.onNodeWithText(label).performClick()
        val announced = SemanticsMatcher.expectValue(SemanticsProperties.LiveRegion, LiveRegionMode.Polite)
        val record = compose.onNodeWithText("11月3日：72回/分")
        val missing = "心拍数を読み取るには、この項目の読み取り権限が必要です。"

        compose.onNodeWithText("Health").performClick()
        go("健康データの読み取り（見本）")
        go("心拍数の利用目的")
        dialogAction("閉じる")
        record.assertDoesNotExist()
        go("心拍数の利用目的")
        dialogAction("架空の心拍数を表示")
        compose.onNodeWithText("心拍数（架空の記録）").assert(SemanticsMatcher.keyIsDefined(SemanticsProperties.Heading))
        compose.onNodeWithText(missing).assert(announced)
        go("心拍数の読み取り許可を試す")
        dialogAction("今は許可しない")
        compose.onNodeWithText(missing).assertExists()
        go("心拍数の読み取り許可を試す")
        dialogAction("心拍数だけ許可する")
        compose.onNodeWithText("見本で心拍数の読み取りを許可しました。").assert(announced)
        record.assertDoesNotExist()
        go("架空の心拍数を表示")
        record.assertExists()
        go("読み取り中の権限取り消しを試す")
        compose.onNodeWithText("読み取り中に権限が変更されました。").assert(announced)
        record.assertDoesNotExist()
        go("シナリオに戻る")
        go("歩数の利用目的")
        dialogAction("架空の歩数を表示")
        compose.onNodeWithText("11月2日：0歩").assertExists()
        compose.onNodeWithText("11月3日：600歩").assertExists()
    }

    @Test
    fun decliningHeartRateKeepsTheSelectedDayAndOnlyStepsAccess() {
        fun go(label: String) = compose.onNodeWithText(label).performScrollTo().performClick()
        fun tap(label: String) = compose.onNodeWithText(label).performClick()
        val day = compose.onNodeWithText("対象期間：2026年11月3日")
        val steps = compose.onNodeWithText("11月3日：600歩")
        val pulse = compose.onNodeWithText("11月3日：72回/分")
        val missing = compose.onNodeWithText("心拍数を読み取るには、この項目の読み取り権限が必要です。")
        fun readSteps() {
            go("歩数の利用目的")
            tap("架空の歩数を表示")
            day.assertExists()
            steps.assertExists()
            compose.onNodeWithText("11月2日：0歩").assertDoesNotExist()
            pulse.assertDoesNotExist()
            missing.assertDoesNotExist()
        }
        fun tryHeartRate() {
            go("心拍数の利用目的")
            tap("架空の心拍数を表示")
            day.assertExists()
            missing.assertExists()
            steps.assertDoesNotExist()
            pulse.assertDoesNotExist()
        }

        visitTab("Health")
        go("健康データの読み取り（見本）")
        go("対象期間：2026年11月1日〜3日")
        tap("11月3日")
        readSteps()
        go("シナリオに戻る")
        tryHeartRate()
        go("心拍数の読み取り許可を試す")
        tap("今は許可しない")
        missing.assertExists()
        pulse.assertDoesNotExist()
        go("シナリオに戻る")
        day.assertExists()
        compose.onNodeWithText("現在の読み取り許可（見本）：歩数").assertExists()
        steps.assertDoesNotExist()
        pulse.assertDoesNotExist()
        readSteps()
        go("シナリオに戻る")
        tryHeartRate()
    }

    @Test
    fun scenarioShowsCurrentGrantsAfterReturningAndResetsWhenReopened() {
        fun go(label: String) = compose.onNodeWithText(label).performScrollTo().performClick()
        fun tap(label: String) = compose.onNodeWithText(label).performClick()
        fun expectAccess(metrics: String) = compose.onNodeWithText("現在の読み取り許可（見本）：" + metrics).assertExists()

        tap("Health")
        go("健康データの読み取り（見本）")
        expectAccess("歩数")
        go("どちらも未許可")
        expectAccess("なし")
        go("心拍数の利用目的")
        tap("架空の心拍数を表示")
        go("心拍数の読み取り許可を試す")
        tap("今は許可しない")
        go("シナリオに戻る")
        expectAccess("なし")
        go("心拍数の利用目的")
        tap("架空の心拍数を表示")
        go("心拍数の読み取り許可を試す")
        tap("心拍数だけ許可する")
        go("シナリオに戻る")
        expectAccess("心拍数")
        compose.onNodeWithText("11月3日：72回/分").assertDoesNotExist()

        go("両方を許可")
        expectAccess("歩数・心拍数")
        go("歩数の利用目的")
        tap("架空の歩数を表示")
        go("読み取り中の権限取り消しを試す")
        go("シナリオに戻る")
        expectAccess("心拍数")
        compose.onNodeWithText("11月2日：0歩").assertDoesNotExist()
        go("見本を閉じる")
        go("健康データの読み取り（見本）")
        expectAccess("歩数")
    }

    @Test
    fun restoringInterruptedStepsNeedsAnotherReadAndKeepsTheSelectedDay() {
        fun go(label: String) = compose.onNodeWithText(label).performScrollTo().performClick()
        fun tap(label: String) = compose.onNodeWithText(label).performClick()
        val zero = compose.onNodeWithText("11月2日：0歩")
        val later = compose.onNodeWithText("11月3日：600歩")
        val interrupted = compose.onNodeWithText("読み取り中に権限が変更されました。")
        val granted = compose.onNodeWithText("見本で歩数の読み取りを許可しました。")
        val announced = SemanticsMatcher.expectValue(SemanticsProperties.LiveRegion, LiveRegionMode.Polite)

        tap("Health")
        go("健康データの読み取り（見本）")
        go("対象期間：2026年11月1日〜3日")
        tap("11月2日")
        go("歩数の利用目的")
        tap("架空の歩数を表示")
        zero.assertExists()
        later.assertDoesNotExist()

        go("読み取り中の権限取り消しを試す")
        interrupted.assert(announced)
        zero.assertDoesNotExist()
        go("歩数の読み取り許可を試す")
        tap("今は許可しない")
        interrupted.assertExists()
        granted.assertDoesNotExist()
        zero.assertDoesNotExist()

        go("歩数の読み取り許可を試す")
        tap("歩数だけ許可する")
        interrupted.assertDoesNotExist()
        granted.assert(announced)
        zero.assertDoesNotExist()
        later.assertDoesNotExist()
        go("架空の歩数を表示")
        granted.assertDoesNotExist()
        zero.assertExists()
        later.assertDoesNotExist()
        go("シナリオに戻る")
        compose.onNodeWithText("現在の読み取り許可（見本）：歩数").assertExists()
        compose.onNodeWithText("対象期間：2026年11月2日").assertExists()
        zero.assertDoesNotExist()
    }

    @Test
    fun sameDaySwitchRequiresANewReadForZeroStepsAndEmptyHeartRate() {
        fun go(label: String) = compose.onNodeWithText(label).performScrollTo().performClick()
        fun tap(label: String) = compose.onNodeWithText(label).performClick()
        val day = compose.onNodeWithText("対象期間：2026年11月2日")
        val zero = compose.onNodeWithText("11月2日：0歩")
        val empty = compose.onNodeWithText("この期間に表示できるデータはありません")
        val later = compose.onNodeWithText("11月3日：72回/分")
        fun expectNoResult() {
            day.assertExists()
            zero.assertDoesNotExist()
            empty.assertDoesNotExist()
            later.assertDoesNotExist()
            compose.onNodeWithText("読み取り中の権限取り消しを試す").assertDoesNotExist()
        }

        visitTab("Health")
        go("健康データの読み取り（見本）")
        go("両方を許可")
        go("対象期間：2026年11月1日〜3日")
        tap("11月2日")
        go("歩数の利用目的")
        tap("架空の歩数を表示")
        zero.assertExists()
        empty.assertDoesNotExist()

        go("シナリオに戻る")
        expectNoResult()
        go("心拍数の利用目的")
        tap("架空の心拍数を表示")
        day.assertExists()
        empty.assert(SemanticsMatcher.expectValue(SemanticsProperties.LiveRegion, LiveRegionMode.Polite))
        zero.assertDoesNotExist()
        later.assertDoesNotExist()

        go("シナリオに戻る")
        expectNoResult()
        go("歩数の利用目的")
        tap("閉じる")
        expectNoResult()
        compose.onNodeWithText("現在の読み取り許可（見本）：歩数・心拍数").assertExists()
        go("歩数の利用目的")
        tap("架空の歩数を表示")
        day.assertExists()
        zero.assertExists()
        empty.assertDoesNotExist()
        compose.onNodeWithText("11月3日：600歩").assertDoesNotExist()
    }

    @Test
    fun revokingHeartRatePreservesStepsAndRequiresANewReadAfterGrant() {
        fun go(label: String) = compose.onNodeWithText(label).performScrollTo().performClick()
        fun tap(label: String) = compose.onNodeWithText(label).performClick()
        val day = compose.onNodeWithText("対象期間：2026年11月3日")
        val heart = compose.onNodeWithText("11月3日：72回/分")
        val steps = compose.onNodeWithText("11月3日：600歩")
        val announced = SemanticsMatcher.expectValue(SemanticsProperties.LiveRegion, LiveRegionMode.Polite)
        fun readHeart() {
            go("心拍数の利用目的")
            tap("架空の心拍数を表示")
        }

        visitTab("Health")
        go("健康データの読み取り（見本）")
        go("両方を許可")
        go("対象期間：2026年11月1日〜3日")
        tap("11月3日")
        readHeart()
        heart.assertExists()
        steps.assertDoesNotExist()
        go("読み取り中の権限取り消しを試す")
        compose.onNodeWithText("読み取り中に権限が変更されました。").assert(announced)
        heart.assertDoesNotExist()

        go("シナリオに戻る")
        day.assertExists()
        compose.onNodeWithText("現在の読み取り許可（見本）：歩数").assertExists()
        go("歩数の利用目的")
        tap("架空の歩数を表示")
        steps.assertExists()
        heart.assertDoesNotExist()
        compose.onNodeWithText("11月2日：0歩").assertDoesNotExist()

        go("シナリオに戻る")
        readHeart()
        compose.onNodeWithText("心拍数を読み取るには、この項目の読み取り権限が必要です。").assert(announced)
        heart.assertDoesNotExist()
        steps.assertDoesNotExist()
        go("心拍数の読み取り許可を試す")
        tap("心拍数だけ許可する")
        compose.onNodeWithText("見本で心拍数の読み取りを許可しました。").assert(announced)
        heart.assertDoesNotExist()
        steps.assertDoesNotExist()
        go("架空の心拍数を表示")
        day.assertExists()
        heart.assertExists()
        steps.assertDoesNotExist()
        go("シナリオに戻る")
        compose.onNodeWithText("現在の読み取り許可（見本）：歩数・心拍数").assertExists()
        heart.assertDoesNotExist()
    }

    @Test
    fun changingTheDayShowsOnlyThatDaysRecordsAndPreservesMetricAccess() {
        fun go(label: String) = compose.onNodeWithText(label).performScrollTo().performClick()
        fun tap(label: String) = compose.onNodeWithText(label).performClick()
        val empty = compose.onNodeWithText("この期間に表示できるデータはありません")
        val zero = compose.onNodeWithText("11月2日：0歩")
        tap("Health")
        go("健康データの読み取り（見本）")
        go("対象期間：2026年11月1日〜3日")
        tap("11月1日")
        go("歩数の利用目的")
        tap("架空の歩数を表示")
        empty.assertExists()
        zero.assertDoesNotExist()
        go("シナリオに戻る")
        go("対象期間：2026年11月1日")
        tap("11月2日")
        empty.assertDoesNotExist()
        zero.assertDoesNotExist()
        go("歩数の利用目的")
        tap("架空の歩数を表示")
        zero.assertExists()
        compose.onNodeWithText("11月3日：600歩").assertDoesNotExist()
        go("シナリオに戻る")
        go("心拍数の利用目的")
        tap("架空の心拍数を表示")
        compose.onNodeWithText("心拍数を読み取るには、この項目の読み取り権限が必要です。").assertExists()
        empty.assertDoesNotExist()
    }

}
