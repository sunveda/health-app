# S14 · Japanese localization and accessibility

**Draft for owner review.** A Japanese-speaking resident should be able to check what is connected, understand why a feature is unavailable and leave a review screen without sharing data. This draft covers Home, Health, Expenses and Settings. The current native builds use synthetic and disabled adapters. The web checks apply when the web shell is available. [MVP screen inventory](mvp-screens.md)

## Copy and state

Use Japanese resources for visible text, control names, hints and status announcements. The proposed fallback for an unsupported device language is Japanese. If an English translation is offered, switch complete messages together, including the accessible names. Format dates, counts and yen amounts for the display locale while preserving the underlying timestamp and currency. Keep technical status values stable in the shared contract. A Japanese reviewer should check the following draft copy in context before release.

| Context | Proposed Japanese copy | Meaning the screen must preserve |
| --- | --- | --- |
| Four tabs | ホーム・健康・医療費・設定 | The accessible name of each tab matches its visible label. The selected state is available to assistive technology. |
| Identity adapter disabled | 本人確認機能はまだ利用できません | No verified identity or successful sign-in is implied. |
| Wellness disconnected | 健康データは接続されていません | A first visit shows neither a sync time nor a permission refusal. |
| Wellness permission denied | 健康データの読み取りが許可されていません | Use only for an established denial. For empty HealthKit reads use the [neutral, metric-specific empty state](wellness-baseline.md). |
| Clinical upload disabled | 書類のアップロードはまだ利用できません | The explanation is readable without activating a disabled control. |
| Expense review required | 医療費の内容を確認してください | Opening the review preserves the draft. Sending or exporting requires the separate confirmation described in the screen inventory. |

Use complete localized messages with placeholders that translators can reorder. A missing date should have its own message. Keep a formatted zero-yen amount distinct from an unknown amount. Permission, identity verification and purpose-specific consent each need their own label. [Wellness states](wellness-baseline.md) · [Privacy baseline](privacy-baseline.md)

## Checks on each release candidate

| Test | Action and expected result |
| --- | --- |
| Screen reader navigation | With VoiceOver on iOS and TalkBack on Android, visit all four tabs in Japanese. Hear one tab name and its selection state, then the screen heading and status rows in reading order. Decorative icons do not repeat the label. Returning to a tab retains a useful focus position. |
| Large text | On a compact screen, select the largest supported accessibility text size and visit Health and Settings. Scroll to the last row, read its complete label and value, and reach all four tabs. Repeat in landscape. Preserve the user's font setting. |
| State changes | With synthetic fixtures, compare an initially disconnected source and a denied permission. When a user action changes the status, announce the new state once. A blocked upload, a denied permission and an unavailable service each remain understandable without color. |
| Expense review | On the current empty screen, read the heading and empty state. When review and export are implemented, open a synthetic review, cancel and return focus to the initiating control. Check that cancellation creates no export. |
| Web keyboard and zoom | With a keyboard, move through navigation, controls and dialogs in reading order. Check visible focus, dialog dismissal and focus restoration. At a 320 CSS-pixel viewport and separately with text enlarged to 200%, verify wrapping, visible controls and readable status text. Set the page language to match the rendered copy. |

For web acceptance, use WCAG 2.2 AA as the proposed target. Check text contrast against both light and dark backgrounds where supported, and check target size or the applicable spacing exception. Native checks use each platform's semantic controls and accessibility settings. [WCAG 2.2](https://www.w3.org/TR/WCAG22/) · [Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) · [Target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) · [Apple accessibility guidance](https://developer.apple.com/design/human-interface-guidelines/accessibility) · [Android accessibility guidance](https://developer.android.com/guide/topics/ui/accessibility/apps)

## Evidence to collect

The iOS and Android tab shells currently contain English labels. In the Android navigation code, both the icon description and the visible label use the tab name. Check the actual TalkBack announcement for duplication. Android Health and Settings also use full-size columns with many rows, so verify reachability on a compact device with enlarged text. [SwiftUI tabs](../apps/ios/HealthApp/App/HealthAppApp.swift) · [Compose tabs](../apps/android/app/src/main/java/com/sunveda/healthapp/MainActivity.kt) · [Compose screens](../apps/android/app/src/main/java/com/sunveda/healthapp/features/PortalScreens.kt)

For each run, record build, platform and device, language, font setting, synthetic scenario, expected result and observed result. Capture the spoken words for screen-reader discrepancies and the last reachable control for layout failures. Use synthetic screens for screenshots and recordings. The native UI and screen-reader acceptance runs are pending.
