package com.sunveda.healthapp.features

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

@Composable
fun ExpensesScreen(modifier: Modifier = Modifier) {
    PortalPlaceholder(
        title = "Expenses",
        detail = "Connect an approved source to get started.",
        modifier = modifier,
    )
}
