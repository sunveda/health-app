import {
  evaluateSyntheticPreview,
  type SyntheticExpenseCase,
  type SyntheticExpenseLine,
} from "@health-app/expense-domain/synthetic-expense-preview";

import { expenseCases } from "@health-app/expense-domain/synthetic-expense-cases";
import labels from "@health-app/expense-domain/synthetic-labels-ja.json" with {
  type: "json",
};

export interface ReviewState {
  readonly scenario: SyntheticExpenseCase;
  readonly step: "review" | "acknowledged" | "preview";
  readonly editor?: { kind: "add" } | { kind: "amounts"; id: string };
  readonly removed?: { line: SyntheticExpenseLine; index: number };
  readonly error?: "amount" | "subtotal" | "category";
}
export type ReviewAction =
  | { type: "document"; id: string; documented: boolean }
  | { type: "category"; id: string; category: string }
  | { type: "removeLine" | "editAmounts"; id: string }
  | { type: "restoreLine"; id: string }
  | { type: "restoreRemoved"; id: string }
  | { type: "resetSample" }
  | { type: "undoRemove" }
  | { type: "addLine" }
  | {
      type: "createLine";
      paid: string;
      reimbursed: string;
      category: string;
      documented: boolean;
    }
  | { type: "applyAmounts"; paid: string; reimbursed: string }
  | { type: "acknowledge" | "open" | "cancel" };

// Compare committed inputs, not derived amounts. A payment and reimbursement
// can both change without moving the eligible subtotal.
export function changedLines(
  original: SyntheticExpenseCase["lines"],
  current: SyntheticExpenseCase["lines"],
) {
  const beforeById = new Map(original.map((line) => [line.id, line]));
  const afterById = new Map(current.map((line) => [line.id, line]));
  const ids = new Set([...beforeById.keys(), ...afterById.keys()]);
  return Array.from(ids, (id) => ({
    id,
    before: beforeById.get(id),
    after: afterById.get(id),
  })).filter(
    ({ before, after }) =>
      !before ||
      !after ||
      before.category !== after.category ||
      before.amountJpy !== after.amountJpy ||
      before.reimbursedJpy !== after.reimbursedJpy ||
      before.documented !== after.documented,
  );
}

export function wholeYen(input: string) {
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

function originalSample(scenario: SyntheticExpenseCase) {
  return expenseCases.find(
    (sample) =>
      sample.id === scenario.id && sample.taxYear === scenario.taxYear,
  );
}

export function updateReview(
  state: ReviewState,
  action: ReviewAction,
): ReviewState {
  const { scenario, step, editor } = state;
  const review = {
    scenario,
    step: "review" as const,
    ...(state.removed && { removed: state.removed }),
  };
  if (action.type === "resetSample") {
    if (editor || step === "preview") return state;
    const source = originalSample(scenario);
    if (!source || !changedLines(source.lines, scenario.lines).length)
      return state;
    return { scenario: source, step: "review" };
  }
  if (action.type === "cancel") return review;
  if (action.type === "removeLine" || action.type === "undoRemove") {
    if (editor || step === "preview") return state;
    const lines = [...scenario.lines];
    if (action.type === "removeLine") {
      const index = lines.findIndex((line) => line.id === action.id);
      if (index === -1) return state;
      const [line] = lines.splice(index, 1);
      return {
        scenario: { ...scenario, lines },
        step: "review",
        removed: { line, index },
      };
    }
    if (!state.removed) return state;
    lines.splice(state.removed.index, 0, state.removed.line);
    return { scenario: { ...scenario, lines }, step: "review" };
  }
  if (action.type === "addLine") {
    if (editor || step === "preview") return state;
    return { ...review, editor: { kind: "add" } };
  }
  if (action.type === "editAmounts") {
    if (
      step === "preview" ||
      editor ||
      !scenario.lines.some((line) => line.id === action.id)
    )
      return state;
    return {
      ...review,
      editor: { kind: "amounts", id: action.id },
    };
  }
  if (
    action.type === "createLine" ||
    action.type === "applyAmounts" ||
    action.type === "restoreLine" ||
    action.type === "restoreRemoved" ||
    action.type === "document" ||
    action.type === "category"
  ) {
    let lines: SyntheticExpenseCase["lines"];
    if (action.type === "applyAmounts" || action.type === "createLine") {
      const editId = editor?.kind === "amounts" ? editor.id : undefined;
      if (action.type === "createLine" && editor?.kind !== "add") return state;
      if (action.type === "applyAmounts" && !editId) return state;
      const amountJpy = wholeYen(action.paid);
      const reimbursedJpy = wholeYen(action.reimbursed);
      if (amountJpy === null || reimbursedJpy === null)
        return { ...state, error: "amount" };
      if (action.type === "createLine") {
        if (!Object.hasOwn(labels.category, action.category))
          return { ...state, error: "category" };
        const ids = new Set(scenario.lines.map((line) => line.id));
        let number = scenario.lines.length + 1;
        while (ids.has(`SYNTH-LINE-WEB-${number}`)) number++;
        lines = [
          ...scenario.lines,
          {
            id: `SYNTH-LINE-WEB-${number}`,
            category: action.category,
            documented: action.documented,
            amountJpy,
            reimbursedJpy,
          },
        ];
      } else {
        lines = scenario.lines.map((line) =>
          line.id === editId ? { ...line, amountJpy, reimbursedJpy } : line,
        );
      }
    } else if (
      action.type === "restoreLine" ||
      action.type === "restoreRemoved"
    ) {
      if (editor || step === "preview") return state;
      const source = originalSample(scenario);
      if (!source) return state;
      const index = source.lines.findIndex((item) => item.id === action.id);
      const original = source.lines[index];
      if (!original) return state;
      const line = scenario.lines.find((item) => item.id === action.id);
      if (action.type === "restoreLine") {
        if (!line || !changedLines([original], [line]).length) return state;
        lines = scenario.lines.map((item) => (item === line ? original : item));
      } else {
        if (line) return state;
        // Only surviving earlier sample lines precede the restored entry.
        // New lines stay at the end in their current order.
        const earlier = new Set(
          source.lines.slice(0, index).map((item) => item.id),
        );
        const position = scenario.lines.filter((item) =>
          earlier.has(item.id),
        ).length;
        lines = [
          ...scenario.lines.slice(0, position),
          original,
          ...scenario.lines.slice(position),
        ];
      }
    } else {
      if (editor || step === "preview") return state;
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
    editor ||
    evaluateSyntheticPreview(scenario).calculationStatus !== "ready_for_export"
  )
    return state;
  if (action.type === "acknowledge" && step === "review")
    return { ...review, step: "acknowledged" };
  if (action.type === "open" && step === "acknowledged")
    return { ...review, step: "preview" };
  return state;
}
