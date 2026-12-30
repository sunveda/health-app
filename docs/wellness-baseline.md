# Wellness baseline (device-health stubs)

This note is the Wellness capability record for the native clients. It describes intended later read scopes, that real HealthKit / Health Connect wiring is deferred, and the feature-flag approach. It does **not** complete Wellness, Identity, Clinical, or legal review.

Related: [`architecture.md`](architecture.md), [`privacy-baseline.md`](privacy-baseline.md), [`security.md`](security.md).

## Status of this slice

CompositionRoot wires `HealthDataSource` and `WellnessSyncClient` as **NotConfigured** (with matching Unavailable stubs for tests). Feature modules read availability, permission state, read scope, and failure state from those adapters. They must not import or call device health kits.

| Item | This slice | Not in this slice |
|---|---|---|
| Adapter surface | Availability, permission state, granted read scopes, last failure, sync client | Live `HKHealthStore` / `HealthConnectClient` |
| Feature flag | Shipping default **disabled** | Enabling the flag in production |
| Permission prompts | None; `requestReadAccess` fails with not configured / unavailable | System permission sheets |
| Samples | No reads; no synthetic personal health fixtures | Quantity samples, workouts, background delivery |
| Entitlements / manifest | HealthKit and Health Connect declarations stay off | Info.plist usage descriptions, Health Connect permissions |

Identity remains blocked on IdP / legal review. This slice does not unblock OIDC, NFC, biometrics, Keychain/Keystore, backend clients, or Clinical upload.

## Feature flag

`WellnessFeatureFlag` is part of `WellnessSyncClient`. CompositionRoot currently supplies `.disabled`. Screens should treat a disabled flag plus NotConfigured status as the “Not configured” user-visible path.

When kit adapters are reviewed later, only CompositionRoot may construct them, and only then may the flag flip to `.enabled`. Feature modules must not branch on compile-time kit imports.

## Intended later read scopes

Engineering identifiers used by the stubs: `steps`, `heartRate`. These are **not** requested today. Granted scope sets on the stubs are always empty.

If a later slice adds real reads, start with the smallest publicly documented platform read types that match those identifiers, and only after purpose-tied UX and privacy review:

| Engineering scope | Public iOS type (future) | Public Android permission (future) |
|---|---|---|
| `steps` | HealthKit step count (`HKQuantityTypeIdentifierStepCount`) | `android.permission.health.READ_STEPS` |
| `heartRate` | HealthKit heart rate (`HKQuantityTypeIdentifierHeartRate`) | `android.permission.health.READ_HEART_RATE` |

Do not add write scopes, background delivery, or a “full dump” read by default. Additional types (sleep, energy, workouts, and so on) need their own purpose, minimization review, and tests. Do not invent product-specific Apple or Google permission strings.

For the proposed read-only iOS flow, `NSHealthShareUsageDescription` explains reading. Apple reserves `NSHealthUpdateUsageDescription` for writing. [HealthKit authorization guidance](https://developer.apple.com/documentation/healthkit/authorizing-access-to-health-data) Future Android Health Connect permission declarations belong in the app manifest only when that slice is approved. Neither is claimed done here.

## Permission minimization (exit criteria for the real Wellness stage)

When kit wiring is implemented, exit criteria are:

1. Request only the read scopes required for a named purpose (`purpose.health.measurements-display` today).
2. Explain the purpose before a user-initiated system prompt. Present only the permission information the platform makes observable for that type.
3. Keep adapters behind CompositionRoot; feature screens never import HealthKit or Health Connect.
4. Keep the feature flag off in shipping builds until those adapters pass platform tests.
5. Log event names only; never log raw samples (see privacy baseline).

This stub slice records those criteria. It does not satisfy them by pretending the kits are connected.

## Contract mapping

`packages/contracts` `wellnessSync.status` values remain `not_connected`, `connected`, `permission_denied`, and `error`. Pure mappers translate adapter snapshots to that contract:

- Not configured → `not_connected`
- Explicitly established denial → `permission_denied`. A HealthKit read with zero records supplies no evidence of denial.
- Unavailable (or an unavailable failure) → `error`
- Ready, authorized, and a last-synced timestamp → `connected`
- Otherwise → `not_connected`

Stubs therefore map to `not_connected`. No backend sync client is implied.

## UI

Health and Settings shells read adapter status (and the disabled feature flag) and show “Not configured”. Tab structure is unchanged. Do not infer kit availability from device APIs.

## S7 · Reading steps and heart rate on demand

**Draft acceptance criteria, 2026-11-29.** The intended purpose is to display the measure the person chooses on their device. Opening Health or Home only shows capability status. Choosing steps explains the step display and asks for the corresponding read type. Choosing heart rate later explains that display separately. A person may dismiss either explanation and keep using the rest of the portal. These actions cover foreground display on that device. Sending data to a server would need a separate purpose, consent flow and approved sync contract. [Privacy baseline](privacy-baseline.md) · [Shared contract plan](contract-expansion-plan.md)

### Try the Japanese purpose explanations

Download and open the [standalone Japanese prototype](prototypes/wellness-purpose.html) in a browser. Select 歩数の利用目的 (steps), close the dialog with 閉じる or Escape, then select 心拍数の利用目的 (heart rate). Each dialog describes just the selected metric. After dismissal, keyboard focus returns to the button that opened it. Reloading starts with both dialogs closed. After a read, **結果を閉じる** clears the displayed result and returns keyboard focus to that metric’s purpose button. Reading again uses the same period, simulated records and grant state.

Use Tab to move between the scenario and date groups and arrow keys to change the checked option. On resume, focus returns to the selected scenario. See the [large text walkthrough](accessibility-localization.md#offline-wellness-choices-at-large-text-sizes).

To rehearse a read, choose a scenario from 確認用のシナリオ, open a metric’s explanation, and select 架空の歩数を表示 or 架空の心拍数を表示. The first two iOS scenarios show the same empty result. The limited-history scenario shows a recorded zero on November 2 and leaves November 1 without a record. On Android, choose 両方を許可, read a metric, and select 読み取り中の権限取り消しを試す. The values disappear. Open that metric again to check the missing-access message, then open the other metric to see its records. The Android scenarios show the current simulated read permissions below the scenario selector. Granting or interrupting access updates the summary immediately. Closing the result or changing the date preserves the grants. Changing scenarios resets them. The iOS scenarios omit the permission summary because an empty read cannot establish whether sharing was granted.

For a three-day read with visible samples, count distinct dates and name the days with no visible records separately. Do not assign a value to missing days or infer a reason. A measured zero counts as a recorded day. A single-day read shows just its own outcome.

In **iOS：一部の期間のみ**, choose **11月1日〜3日** and display steps. Check that two days are represented, including November 2 with zero steps. Choose **一部の記録だけで更新する（見本）**. The new response contains only November 2. The previous November 3 value disappears, and November 1 and 3 have no visible step records. Check that the November 3 heart rate is still available. Return to steps and choose **もう一度読み取る（見本）** to restore both recorded days. A pause, empty result or access loss clears the coverage summary.

In the limited-history iOS example, display either metric and choose **空の読み取り結果で更新する（見本）** to rehearse a later read that returns no records. The previous values disappear, including any recorded zero. The result uses the same empty message as an initial empty read. The other metric keeps its own sample records. A one-day refresh or retry also preserves every other day. Reading the whole period shows the combined result of those changes. Changing the date or reopening the same metric respects the updated sample. Choose **もう一度読み取る（見本）** to simulate a fresh read of the selected metric and dates. The action is available even when the range already shows some records. For example, retrying the full range after restoring November 2 shows both the recorded zero and November 3’s 600 steps once each. A date without records, an empty store and withheld sharing all keep the same neutral result. Switching scenarios restarts the exercise. To check this in the iOS debug sample, select November 2 in the limited scenario, read the zero step count and refresh to an empty result. Reopening that metric in the same scenario still gives an empty result. Switch to withheld sharing and confirm an empty read. Return to limited history and read again. Only the November 2 zero should return. Each visit requires an explicit read. This works in the standalone prototype and the iOS debug Health tab.

In **Android：歩数のみ許可**, open 心拍数の利用目的 and choose 架空の心拍数を表示. The missing-access message offers 心拍数の読み取り許可を試す. Review the purpose and choose 今は許可しない to keep access as it was, or 心拍数だけ許可する to change the simulated heart-rate grant. Choose 架空の心拍数を表示 to read the synthetic record. To rehearse recovery after an interruption, start with only steps allowed, choose November 2 and read the recorded zero. Interrupt the read. Declining a new grant must leave the interruption visible. Granting steps again must leave the record hidden until another explicit read. The new read restores only the November 2 zero. Returning to the scenario must still show steps as the only allowed metric.

In **Android：どちらも未許可**, both metrics start without simulated read access. In the offline prototype or Android debug sample, choose either metric first, grant that metric, then explicitly read it. The other metric still requires its own choice. Switch away and return to this starting scenario to clear both grants.

**Try a date range.** In the offline prototype or a native debug sample, select the full November 1–3 period or a single day before choosing a metric. In the limited-history iOS or authorized Android scenario, November 1 has no step record, November 2 has a recorded zero, and November 3 has 600 steps and a heart-rate record. November 2 has no heart-rate record. On native, return to the sample’s selection screen to change dates. Changing the period clears the previous result and preserves simulated Android access. Choose the metric and read again to see the selected period.

Keyboard check: open a metric, read a selected date, and refresh or change its simulated permission. Focus returns to the result. Its accessible name identifies the metric, and its description contains the selected period and current records or status. The action buttons follow in tab order.

**Try a change in Android access while away.** Start with both permissions, read steps and pause. Set 歩数 to 取り消す under the simulated permission changes and resume. The grant summary now shows only heart rate. Steps require a new permission decision, and a fresh heart-rate read still works. Choose 取り消す for both metrics to remove both grants. Both menus start at 変更なし regardless of previous permissions. Leaving before resuming discards a pending choice. These controls only change the offline example.

**Try a delayed response.** After a sample read, choose **次の読み取り結果を保留する（見本）**. The displayed observations disappear. Use **保留した結果を受け取る** to finish the same read. Repeat, but choose another period and then return to the original one before delivery. The earlier request must stay obsolete. Repeat with a newer read of either metric. Delivering the older response must leave the newer result unchanged, including missing days and any permission warning. A scenario change, leaving the page or pausing discards the pending request. Resuming requires an explicit read. The exercise retains a request marker, never a delayed copy of the observation values.

**Receive two replies in either order.** In the offline limited-history example, hold a steps read, then read heart rate and hold that reply too. Choose **前の読み取り結果を受け取る（見本）** first. The newer request stays pending and can still time out or be cancelled. Choose **保留した結果を受け取る** to display only heart rate. Repeat with **最新の読み取り結果を受け取る（見本）** first to reverse the order. The earlier reply cannot replace the newer result, even if both reads used the same metric and dates. The example keeps at most one earlier reply marker. Pausing, restarting or changing scenarios clears both.

**Stop waiting for one read.** In the offline exercise, hold a read and select **読み取りを中止する（見本）**. Focus moves to a cancellation message. No data, timeout or permission decision appears. The period, simulated grants and underlying samples remain unchanged. Start a fresh read of either metric, then deliver the older response. The older response cannot replace the new result, even for the same metric and dates. This simulates discarding a response locally. It makes no claim about whether an operating system can stop work already in progress.

**Try a timeout without changing access.** In the offline exercise, hold a read, then choose **待ち時間を過ぎた場合を試す（見本）**. This explicitly simulates a timeout. The result identifies the metric and period and explains that the read did not finish. Clear all observations and coverage. Neither an empty result nor a permission decision follows from a timeout. Choose **同じ期間で読み直す（見本）** for one fresh read of that metric and period under the existing sample access. A previous delayed result must stay discarded even if it arrives after the retry. Changing the date or metric, pausing, or leaving the page cancels the retry option. No timer, background retry, new grant or device access is involved.

**Revoke a pending Android read.** With both sample grants, hold a steps read and choose **保留中に歩数の許可を取り消す（見本）**. The warning replaces the pending status and heart rate stays available. Grant steps again before delivering the old result. It must remain obsolete even after access returns. Only a fresh explicit read can show steps. Changing dates or starting a new read removes the older request’s revocation control. This exercise is offline and never changes device permissions.

**Rehearse a private return.** In the offline example, display a recorded value, then choose 表示を一時停止する or switch to another tab. A hidden page also dismisses an open purpose or permission dialog without granting anything. Returning presents 見本を再開する. Resume returns focus to the scenario selector and preserves the selected date and prior simulated choices unless you explicitly change a sample grant. The result stays empty until the person chooses a metric and explicitly reads again. Repeat with an Android grant dialog open and verify that the pending grant did not take effect. This exercise does not authenticate the person returning or implement a native screen lock.

**Start over without reloading.** Choose 見本を最初からやり直す while showing a result, holding a reply or reviewing permission changes on the pause screen. Focus returns to iOS：記録なし with November 1–3 selected. Prior sample grants, proposed changes, hidden samples and pending results are cleared. There is no automatic read. This affects the offline example only. Use 見本を再開する instead to continue the same scenario.

**Change access while away.** Start with Android：歩数のみ許可, select November 3 and read steps. Hold a reply and pause. The return screen always starts with 変更なし for both metrics, regardless of prior grants. For 歩数 choose 取り消す and for 心拍数 choose 許可する. Resume applies both simulated changes together. No record or held reply appears. A fresh steps read asks for access. A fresh heart-rate read shows the fictional November 3 record. Pause again and restore steps without changing heart rate. Returning still requires a new explicit read. Leaving before resuming discards both choices. The iOS scenarios have no return-access controls.

The prototype runs offline. All observations and permission changes are synthetic and live only in the page.

### Rehearse the native debug screens

In a debug build, open **Health → 健康データの読み取り（見本）**. The dates and values come from the offline walkthrough. Opening a purpose and closing it leaves the records unread.

- **iOS** — select 記録なし or 読み取り共有なし, open 歩数の利用目的, then choose 架空の歩数を表示. Both scenarios show the same empty result. With 一部の期間のみ, the steps result shows the recorded zero on November 2 and 600 steps on November 3. The heart-rate result shows only November 3.
- **Android** — start with 歩数のみ許可 and open the heart-rate purpose. Reading offers a simulated heart-rate grant. You can dismiss it, grant only that metric, and explicitly read again. Interrupting a displayed read clears the records for that metric. Return to the scenario screen to see which simulated read permissions are currently granted. Granting or interrupting one metric updates its entry in the summary. Reading records still requires choosing a metric and confirming the read. Choosing a starting scenario or reopening the walkthrough resets simulated grants.

The debug screens use in-memory examples. Shipping builds keep the existing adapter status screen. Native device access and backend sync remain pending S7 review.

### What the platform can establish

| Observation | Expected presentation and behavior |
| --- | --- |
| iOS completes the authorization request | Treat completion as the end of the request sheet. Keep per-type grant and denial unknown where HealthKit withholds them. A write-authorization query cannot establish read access. |
| A HealthKit read returns an empty result | Show a neutral empty state for the selected metric and date range. For example, the draft Japanese copy is 「この期間に表示できるデータはありません」. Leave missing steps and heart-rate values empty. A measured step count of zero is a separate result. |
| HealthKit returns records for the selected interval | Display only the available records. A person may have allowed a limited history. A successful read says nothing about another metric, complete coverage of earlier dates or consent to upload. |
| Android has granted steps access only | Query the current Health Connect grants before reading. Display steps when available and offer a separate heart-rate access action when the person selects that metric. A missing grant establishes lack of current access. It does not establish whether the person declined a prompt. |
| A grant changes while the app is open | Recheck before the next Android read and handle loss of access during a read. Clear the affected metric from the current view when loss is known. On iOS, refresh from the data HealthKit returns for the selection and apply the neutral empty state where appropriate. |

Apple documents limits on observing read authorization and the possibility of limited history. Android documents checking grants before use because permissions can change at any time. [Apple HealthKit authorization](https://developer.apple.com/documentation/healthkit/authorizing-access-to-health-data) · [Android Health Connect permissions](https://developer.android.com/health-and-fitness/health-connect/get-started)

### Acceptance checks for an approved implementation

| Synthetic scenario | Pass condition |
| --- | --- |
| Open Home, Health and Settings on a fresh install with the shipping flag disabled | Neither native client requests a system permission or performs a read. The contract remains `not_connected`, and the UI shows no successful sync time. |
| Select steps, dismiss the explanation, then revisit the tab | Dismissal opens no system sheet. Revisiting the tab leaves the choice with the user. |
| Supply an empty iOS result for both an authorized empty store and a store that withholds read access | Both display the same empty state. Neither indicates refusal, zero steps or a successful sync. |
| Return only recent iOS records for a longer requested interval | The display reflects the available period. Earlier missing days remain empty. |
| Select Android steps, with heart-rate permission missing | Only the steps read is attempted. The heart-rate screen can explain how to request its own permission. |
| Remove Android steps access between the permission check and read | Handle the failed read without displaying stale metrics or updating a success timestamp. Returning later rechecks current access. |
| Open the same feature on web | Show the web capability state. No native permission prompt appears and opening the screen creates no wellness-sync event. |

Use synthetic adapter outcomes for these checks. Before wiring real clients, review the [S3 proposal for per-metric and unknown access](contract-expansion-plan.md#local-wellness-reads-and-sync-status) with the contract owner. The current aggregate status serves the shipping stubs. Foreground reads and system-sheet completion do not create a backend `lastSyncedAt` value.
