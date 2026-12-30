# S14 · Japanese localization and accessibility

**Draft for owner review.** A Japanese-speaking resident should be able to check what is connected, understand why a feature is unavailable and leave a review screen without sharing data. This draft covers Home, Health, Expenses and Settings. The current native builds use synthetic and disabled adapters. The web checks apply when the web shell is available. [MVP screen inventory](mvp-screens.md) · [Review the identity messages](identity-provider-evidence.md#review-the-proposed-settings-copy-offline)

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

## Compact iPhone with VoiceOver

**Pending physical verification.** Use a test iPhone with a compact display, Japanese language, VoiceOver and the largest accessibility text size. Record the original settings and restore them afterward. Run these steps in a Debug build with the bundled fictional samples. The current tabs use English labels. Record localization gaps separately from navigation failures.

1. On **Expenses**, find `対象年` by swiping forward from the notice. Select 2024 and open `記録のある診察費`. Check that VoiceOver reads the year and `集計額　12,000円`. Reach `注意事項を理解しました` above the tab bar. The preview action should be absent until you activate this button.
2. Activate `確認を取り消す`. Focus should return to the acknowledgement and the preview action should disappear. Acknowledge again, open `出力プレビューを表示` and check that focus moves to the sample title. Rotate to landscape and reach `プレビューを閉じる`. Closing should return focus to the acknowledgement without saving or sharing anything.
3. Acknowledge once more and go back without opening the preview. Select 2025 and open `処方薬と歯科治療の記録`. Both samples have the same subtotal. Check that the 2025 sample starts unconfirmed. Acknowledge it, go back and reopen the 2024 sample. Check that it also starts unconfirmed.
4. On **Health**, open `健康データの読み取り（見本）` and select `一部の期間のみ`. Check that VoiceOver announces the selection. Choose `11月2日` under `対象期間（2026年11月）`, open `歩数の利用目的` and activate `架空の歩数を表示`. Listen for a recorded zero (`0歩`). Reach `閉じる`, return and repeat for `11月1日`. Expect `この期間に表示できるデータはありません` without a denial announcement. Repeat the last control check in portrait.

Record the spoken label, value, focus destination and last reachable control for each step. A control fails if VoiceOver skips it, the tab bar covers its value or activating it opens another tab. Keep results from the [compact simulator procedure](development.md#ios-macos) separate from physical observations. The Release build must omit the sample paths. Repeat the four-tab and large-text checks above on that build.

## Offline Settings purpose review

At 320 CSS pixels with 200% text, open the [Japanese purpose list](prototypes/privacy-purposes.html). Tab through all six headings. Enter opens the focused description. Confirm that the current limits remain readable alongside the proposed purpose and the long engineering code wraps. Space closes the last item. Leave the page and return. The descriptions should be closed and the unconfigured consent notice should remain visible. Native language and assistive technology review are pending.

## Offline wellness choices at large text sizes

Open the [Japanese S7 example](prototypes/wellness-purpose.html) at 320 CSS pixels. Double the text size. Check that all six scenario labels and four date labels are readable before selection, including the end of Android：どちらも未許可. Each group has a single tab stop. The checked radio and keyboard focus should both be visible.

Choose iOS：一部の期間のみ and 11月2日. Open 歩数の利用目的 and show the synthetic steps. After reading 0歩, return to the date and press the right arrow. The previous result should disappear. Read again for 11月3日 and check 600歩. From the selected scenario press the down arrow. Focus should move to Android：どちらも未許可, the previous result should clear and the simulated grants should show なし. Pause and resume. Check focus on the selected scenario and confirm the date stayed on 11月3日.

These browser checks cover the offline document only. Keep native VoiceOver and TalkBack observations separate.

## Evidence to collect

The iOS and Android tab shells currently contain English labels. On Android, check that each decorative icon leaves the visible tab label as the only accessible name. With TalkBack on, navigate by headings to the current screen, read through the last row and return to the heading. Check the clinical status on Home, the pipeline notice on Health and the privacy placeholder on Settings. Repeat the route in landscape. In Release, check the Expenses placeholder instead of looking for Debug samples.

In the iOS simulator, start on Home. Check the disabled clinical pipeline and reach the empty insights section. Select Health and scroll from the sample link to the final clinical notice. Switch to Settings, check the telemetry notice and reach the NFC row. It must expose “Not configured” with its label. Scroll back to the first consent row. Visit Expenses and return Home using the tabs. Repeat at maximum text size on a compact iPhone. Record physical VoiceOver observations separately.

The Compose checks exercise the four tabs in 320 × 480 dp and 480 × 320 dp layouts at 2× font scale. They check selection, semantics and scrolling to and from the final status rows. A resized layout does not exercise activity recreation, spoken output or physical focus order. [SwiftUI tabs](../apps/ios/HealthApp/App/HealthAppApp.swift) · [Compose tabs](../apps/android/app/src/main/java/com/sunveda/healthapp/MainActivity.kt) · [Compose screens](../apps/android/app/src/main/java/com/sunveda/healthapp/features/PortalScreens.kt)

For each run, record build, platform and device, language, font setting, synthetic scenario, expected result and observed result. Capture the spoken words for screen-reader discrepancies and the last reachable control for layout failures. Use synthetic screens for screenshots and recordings. Physical screen-reader acceptance and Japanese copy review remain pending.
