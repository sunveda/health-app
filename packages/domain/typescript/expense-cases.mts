import fixtures from "../fixtures/medical-expenses.json" with { type: "json" };
import type { SyntheticExpenseCase } from "./expense-preview.mts";

export interface NamedExpenseCase extends SyntheticExpenseCase {
  readonly titleJa: string;
}

/** Project only the synthetic inputs used in the review UI. */
export const expenseCases: readonly NamedExpenseCase[] = fixtures.cases.map(
  (item) => ({
    id: item.id,
    taxYear: item.taxYear,
    titleJa: item.titleJa,
    lines: item.lines.map(
      ({ id, category, amountJpy, reimbursedJpy, documented }) => ({
        id,
        category,
        amountJpy,
        reimbursedJpy,
        documented,
      }),
    ),
  }),
);
