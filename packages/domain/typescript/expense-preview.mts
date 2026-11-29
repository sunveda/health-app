import rules from "../synthetic-expense-rules.json" with { type: "json" };

export const syntheticExpenseRulesVersion = rules.version;

// Pure calculation for the bundled synthetic expense scenarios. No device or server dependencies.
export interface SyntheticExpenseLine {
  readonly id: string;
  readonly category: string;
  readonly amountJpy: number;
  readonly reimbursedJpy: number;
  readonly documented: boolean;
}

export interface SyntheticExpenseCase {
  readonly id: string;
  readonly taxYear: number;
  readonly lines: readonly SyntheticExpenseLine[];
}

function checkInteger(value: number): void {
  if (!Number.isSafeInteger(value)) {
    throw new RangeError(
      "Synthetic expense previews require exactly representable integers.",
    );
  }
}

type ReviewReason =
  "negative_amount" | "over_reimbursed" | "unknown_category" | "undocumented";

function reviewReason(line: SyntheticExpenseLine): ReviewReason | null {
  if (line.amountJpy < 0 || line.reimbursedJpy < 0) return "negative_amount";
  if (line.reimbursedJpy > line.amountJpy) return "over_reimbursed";
  if (rules.ineligibleCategories.includes(line.category)) return null;
  if (!rules.eligibleCategories.includes(line.category))
    return "unknown_category";
  if (!line.documented) return "undocumented";
  return null;
}

function assessLine(line: SyntheticExpenseLine) {
  checkInteger(line.amountJpy);
  checkInteger(line.reimbursedJpy);
  if (
    typeof line.id !== "string" ||
    typeof line.category !== "string" ||
    !/^SYNTH-LINE-[A-Za-z0-9_-]+$/.test(line.id) ||
    typeof line.documented !== "boolean"
  ) {
    throw new TypeError("Invalid synthetic expense line.");
  }
  const reason = reviewReason(line);
  const excluded = rules.ineligibleCategories.includes(line.category);
  const contribution =
    reason || excluded ? 0 : line.amountJpy - line.reimbursedJpy;
  let disposition:
    "review_required" | "excluded_category" | "included" | "zero_net";
  if (reason) disposition = "review_required";
  else if (excluded) disposition = "excluded_category";
  else disposition = contribution > 0 ? "included" : "zero_net";
  return {
    lineId: line.id,
    amountJpy: line.amountJpy,
    reimbursedJpy: line.reimbursedJpy,
    eligibleAmountJpy: contribution,
    disposition,
    reviewReason: reason,
  };
}

export function evaluateSyntheticPreview(scenario: SyntheticExpenseCase) {
  checkInteger(scenario.taxYear);
  if (
    scenario.taxYear < 2000 ||
    typeof scenario.id !== "string" ||
    !/^SYNTH-CASE-[A-Za-z0-9_-]+$/.test(scenario.id)
  ) {
    throw new TypeError("Invalid synthetic expense case.");
  }
  const lines = scenario.lines.map(assessLine);
  const eligibleAmountJpy = lines.reduce(
    (sum, line) => sum + line.eligibleAmountJpy,
    0,
  );
  checkInteger(eligibleAmountJpy);
  let calculationStatus:
    "review_required" | "ready_for_export" | "not_available";
  if (lines.some((line) => line.reviewReason !== null))
    calculationStatus = "review_required";
  else
    calculationStatus =
      eligibleAmountJpy > 0 ? "ready_for_export" : "not_available";
  return {
    kind: "synthetic-expense-preview" as const,
    caseId: scenario.id,
    taxYear: scenario.taxYear,
    calculationStatus,
    eligibleAmountJpy,
    lines,
  };
}
