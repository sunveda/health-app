# Expense preview and export confirmation

S9 draft for product review, 2026-11-29. The current Expenses stage uses synthetic records and engineering placeholder rules. Its amounts illustrate the interface. A resident-facing deduction calculator would need reviewed rules, their effective tax years, sources and Japanese copy before release. [Domain package](../packages/domain/README.md) · [Expenses screen](mvp-screens.md)

## What a preview shows

Show the selected year, the result status, the contributing lines and their net amounts in integer yen. When a line requires review, show the reason next to that line if the information is available. The offline fixture preview returns one assessment per input line in source order. A client displaying the older aggregate has only the case status and amount. Line-specific explanations require the detail record.

| Synthetic 2024 case | Preview | Available action |
| --- | --- | --- |
| `SYNTH-CASE-documented-consultation` | ¥15,000 paid less ¥3,000 reimbursed gives ¥12,000 on line `SYNTH-LINE-001`. Status is `ready_for_export`. | Review the calculation. After the explanatory notice is acknowledged, the shell may show its export-preview placeholder. |
| `SYNTH-CASE-mixed-documented-and-review` | ¥6,000 from `SYNTH-LINE-004` contributes to the subtotal. Status is `review_required` because line `SYNTH-LINE-005` is undocumented. | Explain why the subtotal is provisional and keep export confirmation unavailable. |
| `SYNTH-CASE-over-reimbursed` | ¥0 with `review_required`. The reimbursement exceeds the amount paid. | Ask the user to review the figures. In the fixture demo they can select another case. |
| `SYNTH-CASE-empty` | ¥0 with `not_available`. The case contains no lines. | Show the empty state. |
| `SYNTH-CASE-ineligible-does-not-block` | ¥20,000 from `SYNTH-LINE-010` contributes. The excluded line creates no review reason under the fixture rules. | Show the included line and distinguish the excluded line in the details. |

The portal summary carries only the year, an integer amount and a status. For example, zero can mean either an empty case or an unresolved one. Preserve the status when displaying the amount. The separate [synthetic detail schema](../packages/contracts/schemas/synthetic-expense-preview.json) adds the amounts paid and reimbursed, the contribution, and a disposition for each fixture line. `zero_net` covers a documented eligible category whose paid amount equals its reimbursement. `excluded_category` identifies a category excluded by the placeholder rules. Only `review_required` lines carry a review reason. Run the [offline preview command](../packages/domain/README.md#inspect-a-synthetic-preview) to inspect a case. [Executable cases](../packages/domain/fixtures/medical-expenses.json) · [Portal schema](../packages/contracts/schemas/portal.json) · [Contract expansion plan](contract-expansion-plan.md)

## Exercise the local preview

The Japanese [fixture walkthrough](../packages/domain/README.md#walk-through-acknowledgement-in-japanese) opens each sample with its year, placeholder rules version, display destination and line evidence. A ready case requires two actions to see the output example. First acknowledge the fixture notice, then choose to display the example in the console. Cancelling or returning to the list clears that acknowledgement. Unresolved and empty cases offer browsing and exit. This exercise covers the preview stage. The offline acceptance suite below exercises proposed confirmation and retry behavior.

### Web walkthrough

From the repository root, use Node 22 and the pinned pnpm version with Corepack:

```sh
corepack pnpm install --frozen-lockfile --ignore-scripts
corepack pnpm --filter @health-app/web dev
```

Open `http://localhost:3000/expenses` and choose **集計できる明細と要確認の明細**. The provisional subtotal is ¥6,000. In the summary, activate **SYNTH-LINE-005 の記録を確認** to focus the documentation checkbox. Mark it checked. The shortcut disappears and the total becomes ¥15,000. Acknowledge the fixture notice and open the preview to inspect the contributing lines. Editing a record, changing samples or closing the preview requires a fresh acknowledgement. Changes live only in the page. The displayed destination is the browser screen and the figures use placeholder rules.

At 200% text size and a width of 320 CSS pixels, switch samples and change a category to **市販のサプリメント**. Check the same selection when adding a line. The native menus must fit the page or dialog, and the entire selected name must remain readable when the menu closes. Rotate to landscape and back, keeping the selection and keyboard focus. Repeat with **別の架空の利用者 B** on the synthetic document screen.

With text at 200%, open the preview at 320 × 480 and 480 × 320 CSS pixels. Each opening starts at the preview heading, even after scrolling to the end on a previous visit. Resize between the two orientations while it is open. Check the reviewed lines, then use Tab (Option-Tab when WebKit skips buttons) to reach **プレビューを閉じる** and Enter to return to the unchecked acknowledgement. This browser exercise uses the synthetic sample only.

Switch **対象年** from 2024 to 2025 to review **処方薬と歯科治療の記録**. The 2025 case includes ¥4,000 for the prescription and ¥8,000 for dental treatment. It has the same ¥12,000 total as the first 2024 sample. Changing year opens the new year’s first bundled case, discards edits and requires fresh acknowledgement. The preview lists only the selected year’s lines.

To check amount errors at large text sizes, enter `10,000` for the payment and `1.5` for reimbursement in the synthetic editor. Submit the form. Both inputs should identify the whole-yen message, with focus on the payment. Correct it to `１００００` and submit again. Focus should move to reimbursement. Entering `３０００` clears the message. Escape discards these edits. Repeat with **サンプル明細を追加** on the empty sample.

Choose 2024 again, then **補填額が支払額を超える例** to correct an over-reimbursement. Select **SYNTH-LINE-006 の補填額を確認** to focus the amount editor button. Open **金額を編集** on line **SYNTH-LINE-006**, keep the ¥10,000 payment, change the reimbursement from ¥15,000 to ¥3,000, and choose **金額を反映**. The reviewed amount becomes ¥7,000. Both fields accept whole yen in half-width or full-width digits. Cancelling restores the last applied amounts. Opening the editor clears a prior acknowledgement, and reloading restores the bundled sample.

Choose **区分を確認する例** and change **サンプルの区分** on line **SYNTH-LINE-007** from **未分類（要確認）** to **診察**. The synthetic subtotal becomes ¥2,500. Selecting **市販のサプリメント** excludes that line under the sample rules. Each category change requires a fresh acknowledgement, including changes that keep the same total. Reopening the sample restores its original category.

To enter a new line, select the empty sample and choose **サンプル明細を追加**. Enter a synthetic payment of ¥4,000, a reimbursement of ¥500, the **診察** category and **サンプルの記録あり**. Choose **明細を追加** to review the ¥3,500 contribution. You can add more lines to the same sample. Cancelling the form discards that entry, and reloading discards all additions.

To correct an extra line, choose **明細を取り除く** beside its ID. The subtotal and review status update immediately. **取り消して明細を戻す** restores the most recently removed line to its original position until the next applied line edit or sample change. Both removal and undo require a fresh acknowledgement.

### Native debug walkthrough

Open **Expenses** in an iOS or Android debug build, select a Japanese sample by its year and title and inspect its line amounts and reasons. When the catalog covers multiple years, **対象年** starts at **すべての年** on both platforms. Selecting a year shows that year’s cases in catalog order. Returning from a case keeps the selected year. Ready samples offer **注意事項を理解しました**, followed by **出力プレビューを表示**. The device preview lists the included lines. Closing it or returning to the case list clears acknowledgement. Review-required cases label the amount as a provisional subtotal. Empty cases explain why there are no details.

The native examples use one bundled catalog generated from the domain fixture evaluator. To update it after a fixture or label change, run `python3 packages/domain/native_samples.py > packages/domain/native-samples/expense-review-samples.json` from the repository root. The domain test compares the bundled output with a fresh calculation. This debug exercise uses synthetic data and a screen-only destination. Q7 and production rule approval remain open.

On iOS and Android, select **要確認の明細のみ表示** in a case with both resolved and unresolved lines to read just the lines that need attention. Turn it off to see the full case again. The subtotal always covers the whole case.

## Proposed confirmation flow

1. Opening Expenses or recalculating shows a preview. These actions produce no file, share sheet or external request to a tax service.
2. For a ready case, show the year, included lines, amount, rules version and intended destination before asking for confirmation. Acknowledging the synthetic preview notice only enables viewing the placeholder. Generating a shareable artifact requires a separate, deliberate action once the export stage exists.
3. Bind confirmation to the signed-in user, year, reviewed input revision, rules version and destination. An edit to the inputs, a change of year or destination, a rules update, or a session change invalidates the old preview. Show the revised details and request a fresh confirmation.
4. If the user cancels, return to their expense details. If confirmation succeeds but its response is lost, a retry for the same confirmed preview returns the prior outcome. A failure keeps the status visible and allows a retry without creating a duplicate export. If a delivery outcome is unknown, resolve that attempt before offering to send again.
5. Keep amounts, payees, receipts, line narratives and exported contents out of telemetry. A summary visible to one signed-in resident must disappear on sign-out. The current fixture demonstration requires no clinical upload or identity claim.

## Try the Japanese receipt screens offline

Open the [receipt recovery storyboard](prototypes/expense-recovery.html) in a browser from a local checkout. It opens with the documented 2024 consultation and a fictional destination. No data leaves the page. Choose **内容を確認しました** to review the proposed action, then **キャンセル** to return or **送信を試す** to simulate it.

Under **通信のシナリオ**, compare the eight choices without opening a menu. At 320 CSS pixels and 200% text size, each full label should wrap within the screen. Use arrow keys to change the selection. Focus should stay on the new option and any previous confirmation should disappear.

| Scenario | What to check |
| --- | --- |
| 受付後に応答が届かない | Select **受付状況を照会**. The first lookup fails. Select **もう一度照会** to recover receipt DEMO-001. The counter still shows one send. |
| 受付前に通信が切れる | The second lookup confirms no record. Return to the details and confirm again to complete a second attempt. |
| 受付先から断られる | The destination explicitly rejects the first attempt. A fresh review allows another attempt without a lookup. |
| 別の対象年の受付記録が返る | The second lookup returns a receipt for the other sample year. Both totals are equal. Keep the status unresolved. |
| 別の送信先の受付記録が返る | The second lookup returns a receipt for a different desk. Keep the original desk locked and offer only another lookup. |
| 別の版の受付記録が返る | The receipt matches the year and desk but refers to the other version of the bill. Keep the status unresolved. |
| 別の送信の受付記録が返る | Another send has identical details, including the calculation rules. Its receipt cannot resolve this request. |
| 別の計算ルールの受付記録が返る | Only the calculation rules differ. Do not show a receipt or offer a resend. |

For any mismatched receipt, verify that no receipt number or details from the unrelated record appear, including in history. Pause and resume. The reviewed year, bill version and desk remain fixed. A third lookup returns the matching sample receipt. Confirm one send and three lookups. Only an explicit absence for the reviewed request allows a fresh submission after an uncertain result. The exercise compares the request, year, bill version, desk and calculation rules. Request numbers belong to a single in-memory exercise. The exercise makes no identity or delivery claims.

The first two scenarios deliberately show the same uncertain outcome until the destination replies. Check that focus moves to the result and that the result offers only a lookup while delivery is uncertain. The counters count simulated attempts and lookups. Changing the scenario, resetting or reloading starts an independent exercise and discards all page state. Use the separate restart rehearsal below to check persistence. This design example does not select a destination for Q7 or implement an app export.

### Correct the sample without changing the total

In **明細の版（見本）**, switch between **元の明細** and **訂正後の明細**. The correction adds 1,000 yen to both the payment and the reimbursement on the first line only. The total stays at 12,000 yen. This is a local variation of the two examples. The bundled fixtures remain unchanged. Each switch, including a switch back, requires a fresh review.

1. Choose **別の版の受付記録が返る**. Review a corrected bill and try sending it. While the outcome is unknown, the version stays locked. After the unavailable lookup, a receipt for the other version must still leave the attempt unresolved. The third lookup recovers the reviewed version.
2. Choose **受付先から断られる** and try the original bill. Return to the details, then switch to the correction. Check that the comparison names the change before confirming. The history distinguishes the corrected attempt from the original. Reset to return to the original amounts.

### Change the practice year

Select **内容を確認しました** for 2024, then switch **対象年（見本）** to 2025. The bundled prescription and dental example has two included lines and the same 12,000 yen total. Review the year and both lines again. Switching back must also discard confirmation, even when the destination and amount are unchanged.

Send the 2025 example and pause the exercise while the outcome is unknown. Confirm that the year stays locked on resume and that lookups keep the same year and desk. The operation history retains each operation’s year. After a rejection or confirmed absence, return to the details to select a different year. Reset or change scenario to begin at 2024 again. These two samples exercise a proposed confirmation rule offline.

### Change the practice destination

In the [offline receipt exercise](prototypes/expense-recovery.html), select **内容を確認しました** and change **送信先（見本）** from A to B. Switching back to A must still require another review. Check that changing destinations leaves the counters alone. Only the two fictional desks are available. Neither represents a real service or a decision on Q7.

Send once to B with **受付後に応答が届かない** selected. The outcome and lookup screens must name B and lock the destination. Pause and resume, fail one lookup and retry. The receipt must still name B and show only one send. Repeat with **受付前に通信が切れる**. Only after the destination confirms no record and you return to the details can you choose another desk and confirm a new attempt. The reset control and scenario switch start a separate exercise at A.

### Compare a retry with the previous attempt

In the [offline exercise](prototypes/expense-recovery.html), use **受付先から断られる** or confirm that no delivery occurred after **受付前に通信が切れる**. Return to the details. The review and confirmation steps identify the previous practice year, desk and confirmed outcome. Change just the desk, then the year. Both samples total 12,000 yen, so the comparison calls out changed lines even when the total matches. Switching back still requires a fresh review.

An uncertain result offers lookup only. The comparison appears only after a rejection or a confirmed absence and disappears on the next simulated send. Pausing hides it. Reset, scenario changes and reload clear it. The comparison uses existing page state and makes no request.

### Repeat an unavailable lookup

After the first unavailable lookup or an unrelated receipt, select **次の照会で通信エラーを試す（見本）** and choose **もう一度照会**. Each simulated outage adds one lookup to the history. The year, desk and bill stay locked. The checkbox clears after that lookup or a pause. Leave it unchecked to continue with the next reply.

Try two extra outages in the wrong-desk scenario. The fourth lookup should still show the mismatch. Add one more outage. Only the sixth lookup returns the matching receipt. Check that the history shows one send throughout. No requests leave the page.

### Resume the receipt exercise

Choose **見本を一時停止** or press **Escape** to hide the sample without switching tabs. The pause screen offers **見本を再開する** and **練習を消去** without displaying the sample. Resume to continue at the previous step. If you paused before sending, review the details again. The history stays closed until you open it. No send, lookup or new entry occurs on pause or resume. This hides the practice screen on the device. Anyone with access to the tab can resume it.

Open **操作履歴（見本）** after a send. Each entry identifies a send or lookup, its number, the practice desk and the result known at that step. An unanswered send stays unknown in that entry even when a later lookup succeeds. Compare the two lost-response scenarios through the first failed lookup. Their histories must match. A second send appears only after a fresh review following rejection or confirmed absence. The list contains no amounts, personal details or receipt numbers.

To clear the practice session without displaying it again, choose **練習を消去**. Focus moves to **消去しない**. Cancel or press Escape to stay paused with the exercise intact. Leaving the tab also cancels this confirmation. Choose **消去する** to discard the practice history, selections, receipt, retry comparison and counts. The screen stays covered until you choose **新しい練習を始める**. This starts with the initial 2024 example, desk A and the first scenario. No real receipt or delivery is affected.

Pausing hides and closes the history. Resuming preserves the entries without recording a new action. Changing scenario, resetting or reloading clears the list. This practice history lives in the open page only.

Hide the tab while confirming, then return and choose **見本を再開する**. The offline example hides the details, receipt and counters until you resume. Leaving the page cancels an unsubmitted confirmation. Review the amount and destination again. A cached page restoration follows the same rule.

Repeat after an uncertain send or a failed lookup. Resuming should offer only the outstanding lookup. It cannot send again or perform a lookup on your behalf. A completed exercise returns to the existing receipt. These checks cover the same open page and use only the fictional destination. Reloading starts over.

## Run the confirmation acceptance examples

From the repository root, run the six scenarios against a fresh in-memory destination for each test.

```sh
python3 -m unittest discover -s packages/domain -p 'test_export_confirmation.py' -v
```

| Exercise | Expected observation |
| --- | --- |
| Open, acknowledge and cancel | The destination sees zero calls. A cancelled preview cannot be confirmed. |
| Edit or change account, year, rules, case or destination | The old confirmation expires even if the original details are restored. Signing out prevents acknowledgement. |
| Review an empty or provisional case | Confirmation is unavailable, including for a positive provisional subtotal. |
| Lose the response after the destination records success | Reopening the same case preserves the unknown outcome. While lookup is unavailable, a second send is blocked. Lookup returns the original synthetic receipt. |
| Change accounts while the outcome is unknown | The other account cannot resolve the first receipt. The original account can recover it after a fresh review. |
| Lose the request before delivery, or receive an explicit rejection | An authoritative lookup that finds no delivery allows a retry. A definite rejection also permits retry. One successful receipt results. |

The six session examples use fresh in-memory stores. For restart checks, the fixture opens two separate temporary SQLite databases. One records the reviewed binding and pending attempt before dispatch. The other represents the destination and commits a synthetic receipt independently. Preview selection, sign-in and acknowledgement start over after every process exit.

### Resolve an earlier version before sending again

In the offline restart fixture, an unknown delivery reserves the resident and case until the original attempt has a known outcome. Reopening the same review still offers lookup. Changing the destination, revision, year or rules must never bypass that check. A conflicting confirmation closes the changed preview and directs the user back to the original review. It reveals no receipt or destination from that review. Only the exact original binding can look up its outcome.

After lookup returns the existing receipt or confirms absence, review the changed details again before a separate send. An unavailable lookup keeps the restriction in place across restarts. Another resident or a different case has an independent rehearsal. If two clients confirm different versions concurrently and the first outcome remains unknown, only one may reach the dummy destination. This is a proposed S9 acceptance condition. Q7 remains open.

### Keep two open reviews from authorizing a second delivery

Use two local fixture clients for the same resident and case. Leave a review for desk B open while desk A resolves an uncertain send. Once A finds its receipt or confirms no delivery, confirming the old B screen must close that review with no destination call. This also applies if A finishes while B is still reading the screen, before acknowledgement. Open B again to review the updated situation before sending.

Try another interruption with the same details. Open the same review on A and B. On A, interrupt before delivery, confirm the absence by lookup, then interrupt a new attempt. On B, try to check the outcome with the original screen. It must expire before contacting the dummy destination, even if the destination is unavailable. A fresh review can check the second attempt. If a receipt was already recorded locally, either client can still read it without sending.

The fixture journal records the last closed attempt number for each synthetic resident and case. The check and reservation share one database transaction. A completed receipt for the exact same review stays readable. Unrelated residents and cases keep their own reviews. This acceptance exercise has no external destination.

## Rehearse a lost response across restarts

Run the Japanese walkthrough twice with the same empty temporary directory. The command uses the documented consultation fixture by default.

```sh
recovery_dir="$(mktemp -d)"
python3 packages/domain/fixtures.py --rehearse-recovery "$recovery_dir"
python3 packages/domain/fixtures.py --rehearse-recovery "$recovery_dir"
```

On the first run, enter `a` to acknowledge the displayed case, then `l` to simulate losing the response after the dummy destination accepts it. The session exits. On the second run, review the details again and enter `a`, then `s`. The pending attempt asks for lookup. Enter `r` to recover the original synthetic receipt, then `q` to leave. The two fixture databases remain in the temporary directory for another rehearsal. Use a fresh directory to start a separate example.

### Distinguish an unavailable lookup from an absent delivery

Start in a fresh fixture directory. Enter `a`, then `b` to lose the request before the dummy destination records a receipt. This exits with the same unknown status as a lost reply. Reopen, enter `a`, then `u` for a simulated unavailable lookup. Entering `s` still cannot send again. Quit with `q` and reopen with the same directory and desk.

Enter `a`, then `r` for the actual fixture lookup. A confirmed absence ends the session without sending. Reopen, check the amount and destination again, then enter `a` and `s` to make a separate attempt. Only this last step produces a receipt. Repeat with `l` in place of `b` in another directory. The same unavailable lookup leaves that receipt recoverable by `r` with no retry.

To try the same change of destination as the browser exercise, start in a fresh directory. Run the command once with `--desk B` and enter `a`, then `l`. Reopen without that option (desk A) and enter `a`. Check that the reminder names B and gives the exact restart option. The rehearsal must stop without a second send or a receipt. Reopen with `--desk B`, enter `a`, then `r` to recover the first receipt. The switch accepts only A and B, two labels for the local dummy destination.

The reminder reads only the local journal. Show it only for an unresolved attempt matching the reviewed resident, case, year, revision and rules. For the original desk, suggest `r` after review. For the other desk, show the restart option and end this review before offering any commands. Never switch, send or ask the destination for a result automatically. A reminder is a snapshot. Confirm and lookup still check the journal again.

Run the restart acceptance checks with `python3 -m unittest discover -s packages/domain -p 'test_export_restart.py' -v`. The tests terminate the client immediately before delivery, after the destination commits and after the local receipt commits. They check lookup before retry, isolation of the original account and reviewed revision, one receipt across two confirming clients, and the terminal walkthrough. A missing or mismatched destination database blocks the rehearsal until the original pair is restored. The receipt stands in for one delivery to a local test double. Device lifecycle, production storage, and the selected export adapter still need their own acceptance checks.

## Acceptance before enabling export

On each supported client, exercise an empty case, an unresolved zero, a positive subtotal under review and a ready case. Verify status, amount, line IDs and reasons against the shared fixtures. Open, acknowledge and dismiss the preview and confirm that no artifact or transmission results. For an eventual export adapter, also exercise editing after preview, changing accounts, cancelling confirmation and retrying after a lost response. A stale or cross-account confirmation must never release a file. Verify separately that an eligible retry yields at most one artifact or delivery for the reviewed destination.

Product question Q7 leaves the destination open. The owner must choose local file generation or a specific service handoff and define the fields, retention and deletion behavior for that destination. Product and tax reviewers must approve rule provenance and user-facing wording before the synthetic calculations can be used with real records. [Product decisions](product-spec.md) · [Planned export contracts](architecture/api-contracts.md) · [Privacy baseline](privacy-baseline.md)
