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

The Japanese [fixture walkthrough](../packages/domain/README.md#walk-through-acknowledgement-in-japanese) opens each sample with its year, placeholder rules version, display destination and line evidence. A ready case requires two actions to see the output example. First acknowledge the fixture notice, then choose to display the example in the console. Cancelling or returning to the list clears that acknowledgement. Unresolved and empty cases offer browsing and exit. This exercise covers the preview stage. External delivery, signed-in sessions and delivery retry behavior remain future acceptance scenarios.

### Native debug walkthrough

Open **Expenses** in an iOS or Android debug build, select one of the ten Japanese samples and inspect its line amounts and reasons. Ready samples offer **注意事項を理解しました**, followed by **出力プレビューを表示**. The device preview lists the included lines. Closing it or returning to the case list clears acknowledgement. Review-required cases label the amount as a provisional subtotal. Empty cases explain why there are no details.

The native examples use one bundled catalog generated from the domain fixture evaluator. To update it after a fixture or label change, run `python3 packages/domain/native_samples.py > packages/domain/native-samples/expense-review-samples.json` from the repository root. The domain test compares the bundled output with a fresh calculation. This debug exercise uses synthetic data and a screen-only destination. Q7 and production rule approval remain open.

## Proposed confirmation flow

1. Opening Expenses or recalculating shows a preview. These actions produce no file, share sheet or external request to a tax service.
2. For a ready case, show the year, included lines, amount, rules version and intended destination before asking for confirmation. Acknowledging the synthetic preview notice only enables viewing the placeholder. Generating a shareable artifact requires a separate, deliberate action once the export stage exists.
3. Bind confirmation to the signed-in user, year, reviewed input revision, rules version and destination. An edit to the inputs, a change of year or destination, a rules update, or a session change invalidates the old preview. Show the revised details and request a fresh confirmation.
4. If the user cancels, return to their expense details. If confirmation succeeds but its response is lost, a retry for the same confirmed preview returns the prior outcome. A failure keeps the status visible and allows a retry without creating a duplicate export. If a delivery outcome is unknown, resolve that attempt before offering to send again.
5. Keep amounts, payees, receipts, line narratives and exported contents out of telemetry. A summary visible to one signed-in resident must disappear on sign-out. The current fixture demonstration requires no clinical upload or identity claim.

## Acceptance before enabling export

On each supported client, exercise an empty case, an unresolved zero, a positive subtotal under review and a ready case. Verify status, amount, line IDs and reasons against the shared fixtures. Open, acknowledge and dismiss the preview and confirm that no artifact or transmission results. For an eventual export adapter, also exercise editing after preview, changing accounts, cancelling confirmation and retrying after a lost response. A stale or cross-account confirmation must never release a file. Verify separately that an eligible retry yields at most one artifact or delivery for the reviewed destination.

Product question Q7 leaves the destination open. The owner must choose local file generation or a specific service handoff and define the fields, retention and deletion behavior for that destination. Product and tax reviewers must approve rule provenance and user-facing wording before the synthetic calculations can be used with real records. [Product decisions](product-spec.md) · [Planned export contracts](architecture/api-contracts.md) · [Privacy baseline](privacy-baseline.md)
