package com.sunveda.healthapp.features

import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertHeightIsEqualTo
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.assertWidthIsEqualTo
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import com.sunveda.healthapp.HealthApp
import com.sunveda.healthapp.MainActivity
import com.sunveda.healthapp.core.HealthAppTheme
import com.sunveda.healthapp.platform.ClinicalCopyPlaceholder
import com.sunveda.healthapp.platform.CompositionRoot
import com.sunveda.healthapp.platform.PrivacyCopyPlaceholder
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], qualifiers = "w600dp-h800dp")
class PortalNavigationTest {
    @get:Rule
    val compose = createAndroidComposeRule<MainActivity>()

    @Test
    fun compactPortraitKeepsStatusRowsReachable() = checkNavigation(320, 480)

    @Test
    fun compactLandscapeKeepsStatusRowsReachable() = checkNavigation(480, 320)

    private fun checkNavigation(width: Int, height: Int) {
        val dependencies = CompositionRoot.create()
        val activity = compose.activity
        compose.runOnUiThread {
            activity.setContent {
                val density = Density(LocalDensity.current.density, fontScale = 2f)
                CompositionLocalProvider(LocalDensity provides density) {
                    HealthAppTheme {
                        Box {
                            Box(Modifier.size(width.dp, height.dp).testTag("viewport")) {
                                HealthApp(dependencies)
                            }
                        }
                    }
                }
            }
        }

        compose.onNodeWithTag("viewport")
            .assertWidthIsEqualTo(width.dp)
            .assertHeightIsEqualTo(height.dp)
        val tab = SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Tab)
        val heading = SemanticsMatcher.keyIsDefined(SemanticsProperties.Heading)
        val decorativeIcon = SemanticsMatcher("tab has no extra icon description") {
            SemanticsProperties.ContentDescription !in it.config
        }
        fun visit(label: String, title: String = label) {
            compose.onNode(tab and hasText(label)).assertIsDisplayed().assert(decorativeIcon)
                .performClick().assertIsSelected()
            compose.onNode(heading and hasText(title)).assertIsDisplayed()
        }

        fun readToEnd(title: String, lastRow: String) {
            compose.onNodeWithText(lastRow, substring = true).performScrollTo().assertIsDisplayed()
            compose.onNode(heading and hasText(title)).performScrollTo().assertIsDisplayed()
        }

        visit("Home")
        readToEnd("Home", "Clinical pipeline:")
        visit("Health")
        readToEnd("Health", ClinicalCopyPlaceholder.PIPELINE_NOT_CONFIGURED)
        visit("Expenses", "医療費サンプル")
        visit("Settings")
        // Assert each service and its value in the same node, in screen order.
        listOf(
            "NFC", "Health data source", "Wellness sync",
            "Clinical pipeline", "Report upload", "File validation", "Quarantine",
            "Consent store", "Crash reporting", "Telemetry",
        ).forEach { service ->
            compose.onNodeWithText("$service: Not configured")
                .performScrollTo().assertIsDisplayed()
        }
        readToEnd("Settings", PrivacyCopyPlaceholder.LEGAL_REVIEW_TODO)
        visit("Home")
    }
}
