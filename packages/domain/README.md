# Domain package

Pure, platform-neutral business rules and synthetic test fixtures. Domain code must not depend on SwiftUI, Jetpack Compose, device APIs, network clients, or production secrets.

Native clients do **not** import this package at runtime. Swift and Kotlin ports of the same rules belong in a later Expenses stage. This package is the shared specification plus executable fixtures.

## Medical-expense eligibility (kickoff)

`eligibility.py` implements a **synthetic product placeholder**, not Japanese tax-law guidance and not a 医療費控除 calculator. Category allowlists, documentation checks, and `not_available` / `review_required` / `ready_for_export` mapping exist so both apps can share cases before a reviewed engine exists.

Legal thresholds, official eligible-expense categories, and user-facing tax copy are **TODO for product/tax counsel**.

Fixtures live in `fixtures/medical-expenses.json`:

- IDs use the `SYNTH-` prefix
- Payees are labeled `Fixture …`
- No patient names, emails, individual numbers, diagnoses, or clinic names that could be mistaken for real records

## Inspect a synthetic preview

From the repository root, list the bundled scenarios, then print one as JSON.

```bash
python3 packages/domain/fixtures.py
python3 packages/domain/fixtures.py SYNTH-CASE-mixed-documented-and-review
```

In the mixed case, line `SYNTH-LINE-004` contributes ¥6,000 after reimbursement. Line `SYNTH-LINE-005` contributes ¥0 and carries the `undocumented` reason. The whole case remains `review_required`. Callers of `evaluate_case` can read these decisions in `line_assessments`. Existing summary fields retain their meanings. The JSON is a local fixture view for reviewing the draft S9 contract. [Expense preview spec](../../docs/expense-preview.md)

## Walk through acknowledgement in Japanese

Run the local reviewer and select a bundled scenario by number. You can also pass a case ID to open its details directly.

```bash
python3 packages/domain/fixtures.py --review
python3 packages/domain/fixtures.py --review SYNTH-CASE-documented-consultation
```

For the documented consultation, check the ¥15,000 payment, ¥3,000 reimbursement and ¥12,000 contribution. The screen identifies the placeholder rules version and the console destination. Enter `a` to acknowledge the notice, then `p` to see the sample output with its contributing lines. Enter `c` to clear the acknowledgement, `b` to browse cases, or `q` to exit. Returning to a case starts a fresh review. The mixed case shows a provisional subtotal and the reason its second line needs review.

The walkthrough uses bundled synthetic records and keeps the selection in process memory. Its output is terminal text. Native presentation, destination selection and an actual export require the later product stage.

See the [restart rehearsal](../../docs/expense-preview.md#rehearse-a-lost-response-across-restarts) to simulate a lost delivery response and recover its receipt in a new terminal session.

## Preview a synthetic documentation change with TypeScript

The planned web client can import `evaluateSyntheticPreview` from `@health-app/expense-domain/synthetic-expense-preview`. It takes a synthetic case, applies the same versioned category lists as the Python engine, and returns a [synthetic detail record](../contracts/schemas/synthetic-expense-preview.json). Input and subtotal amounts must fit JavaScript's exact integer range.

With Node 22.18 or later, run the offline preview from the repository root. Omit the case ID to list available samples.

```sh
node packages/domain/typescript/preview-fixture.mjs SYNTH-CASE-mixed-documented-and-review
node packages/domain/typescript/preview-fixture.mjs SYNTH-CASE-mixed-documented-and-review --documented SYNTH-LINE-005
```

The first command shows a provisional ¥6,000 subtotal. In the second, supplying documentation for the ¥9,000 sample line brings the subtotal to ¥15,000. Its status becomes `ready_for_export` under the synthetic rules. Both commands print a preview to the terminal. The next run starts from the original fixture.

## Tests

From the repository root (no network):

```bash
python3 -m unittest discover -s packages/domain -t packages/domain -p 'test_*.py'
node --test packages/domain/typescript/expense-preview.test.mjs
```

With workspace dependencies installed, `pnpm test:expense-preview` also checks the TypeScript module in strict mode.
