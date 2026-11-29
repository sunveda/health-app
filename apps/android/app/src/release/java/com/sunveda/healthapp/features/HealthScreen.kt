package com.sunveda.healthapp.features

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import com.sunveda.healthapp.platform.PlatformDependencies

@Composable
fun HealthScreen(dependencies: PlatformDependencies, modifier: Modifier = Modifier) {
    HealthStatusScreen(dependencies, modifier)
}
