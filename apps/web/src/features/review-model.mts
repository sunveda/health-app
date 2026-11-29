import {
  evaluateSyntheticPreview,
  type SyntheticExpenseCase,
} from "@health-app/expense-domain/synthetic-expense-preview";

export interface ReviewState {
  readonly scenario: SyntheticExpenseCase;
  readonly step: "review" | "acknowledged" | "preview";
}
export type ReviewAction =
  | { type: "document"; id: string; documented: boolean }
  | { type: "acknowledge" | "open" | "cancel" };

export function updateReview(
  state: ReviewState,
  action: ReviewAction,
): ReviewState {
  const { scenario, step } = state;
  if (action.type === "document") {
    const line = scenario.lines.find((item) => item.id === action.id);
    if (!line || line.documented === action.documented) return state;
    return {
      scenario: {
        ...scenario,
        lines: scenario.lines.map((item) =>
          item.id === action.id
            ? { ...item, documented: action.documented }
            : item,
        ),
      },
      step: "review",
    };
  }
  if (action.type === "cancel") return { scenario, step: "review" };
  if (
    evaluateSyntheticPreview(scenario).calculationStatus !== "ready_for_export"
  )
    return state;
  if (action.type === "acknowledge" && step === "review")
    return { scenario, step: "acknowledged" };
  if (action.type === "open" && step === "acknowledged")
    return { scenario, step: "preview" };
  return state;
}
