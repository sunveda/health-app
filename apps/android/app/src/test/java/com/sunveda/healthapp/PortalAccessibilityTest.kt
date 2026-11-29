package com.sunveda.healthapp

import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotDisplayed
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import com.sunveda.healthapp.platform.ClinicalCopyPlaceholder
import com.sunveda.healthapp.platform.PrivacyCopyPlaceholder
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.rules.ExternalResource
import org.junit.rules.RuleChain
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], qualifiers = "w360dp-h480dp-mdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class PortalAccessibilityTest {
    private val compose = createAndroidComposeRule<MainActivity>()
    private val largeText = object : ExternalResource() {
        override fun before() = RuntimeEnvironment.setFontScale(2f)
    }

    @get:Rule
    val rules: RuleChain = RuleChain.outerRule(largeText).around(compose)

    @Test
    fun openStatusTabsAndReachTheirFinalRowsAtLargeTextSize() {
        val configuration = compose.activity.resources.configuration
        assertEquals(2f, configuration.fontScale, 0f)
        val tabRole = SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Tab)
        for (label in listOf("Home", "Health", "Expenses", "Settings")) {
            compose.onNode(tabRole and hasClickAction() and hasText(label)).assertTextEquals(label).assertIsDisplayed()
            compose.onAllNodesWithContentDescription(label, useUnmergedTree = true).assertCountEquals(0)
        }

        for ((label, finalRow) in listOf(
            "Health" to ClinicalCopyPlaceholder.PIPELINE_NOT_CONFIGURED,
            "Settings" to PrivacyCopyPlaceholder.LEGAL_REVIEW_TODO,
        )) {
            val tab = compose.onNode(hasClickAction() and hasText(label))
            tab.performClick().assertIsSelected()
            val row = compose.onNodeWithText(finalRow)
            row.assertIsNotDisplayed()
            row.performScrollTo().assertIsDisplayed()
            tab.assertIsDisplayed()
        }
    }
}
