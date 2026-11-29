import {
  evaluateSyntheticPreview,
  type SyntheticExpenseCase,
  type SyntheticExpenseLine,
} from "@health-app/expense-domain/synthetic-expense-preview";

import labels from "@health-app/expense-domain/synthetic-labels-ja.json" with { type: "json" };

export interface ReviewState {
  readonly scenario: SyntheticExpenseCase;
  readonly step: "review" | "acknowledged" | "preview";
  readonly editingId?: string;
  readonly error?: "amount" | "subtotal";
}
export type ReviewAction =
  | { type: "document"; id: string; documented: boolean }
  | { type: "category"; id: string; category: string }
  | { type: "editAmounts"; id: string }
  | { type: "applyAmounts"; paid: string; reimbursed: string }
  | { type: "acknowledge" | "open" | "cancel" };

function wholeYen(input: string) {
  const digits = input
    .trim()
    .replace(/[０-９]/g, (digit) =>
      String.fromCharCode(digit.charCodeAt(0) - 0xfee0),
    )
    .replace(/^[−－]/, "-");
  if (!/^-?[0-9]+$/.test(digits)) return null;
  const value = Number(digits);
  if (!Number.isSafeInteger(value)) return null;
  return value === 0 ? 0 : value;
}

export function updateReview(
  state: ReviewState,
  action: ReviewAction,
): ReviewState {
  const { scenario, step, editingId } = state;
  if (action.type === "cancel") return { scenario, step: "review" };
  if (action.type === "editAmounts") {
    if (
      step === "preview" ||
      editingId ||
      !scenario.lines.some((line) => line.id === action.id)
    )
      return state;
    return { scenario, step: "review", editingId: action.id };
  }
  if (
    action.type === "applyAmounts" ||
    action.type === "document" ||
    action.type === "category"
  ) {
    let lines: SyntheticExpenseCase["lines"];
    if (action.type === "applyAmounts") {
      if (!editingId) return state;
      const amountJpy = wholeYen(action.paid);
      const reimbursedJpy = wholeYen(action.reimbursed);
      if (amountJpy === null || reimbursedJpy === null)
        return { ...state, error: "amount" };
      lines = scenario.lines.map((line) =>
        line.id === editingId ? { ...line, amountJpy, reimbursedJpy } : line,
      );
    } else {
      if (editingId || step === "preview") return state;
      const line = scenario.lines.find((item) => item.id === action.id);
      if (!line) return state;
      let updated: SyntheticExpenseLine;
      if (action.type === "category") {
        if (
          !Object.hasOwn(labels.category, action.category) ||
          line.category === action.category
        )
          return state;
        updated = { ...line, category: action.category };
      } else {
        if (line.documented === action.documented) return state;
        updated = { ...line, documented: action.documented };
      }
      lines = scenario.lines.map((item) => (item === line ? updated : item));
    }
    const updated = { ...scenario, lines };
    try {
      evaluateSyntheticPreview(updated);
    } catch (error) {
      if (!(error instanceof RangeError)) throw error;
      return { ...state, step: "review", error: "subtotal" };
    }
    return { scenario: updated, step: "review" };
  }
  if (
    editingId ||
    evaluateSyntheticPreview(scenario).calculationStatus !== "ready_for_export"
  )
    return state;
  if (action.type === "acknowledge" && step === "review")
    return { scenario, step: "acknowledged" };
  if (action.type === "open" && step === "acknowledged")
    return { scenario, step: "preview" };
  return state;
}
