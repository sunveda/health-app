// Browser-only S8 exercise. Each visit models a single synthetic revision.
export type Viewer = "owner" | "other" | "signedOut";
type Stage =
  | "empty"
  | "quarantined"
  | "ready"
  | "reviewing"
  | "reviewed"
  | "readingReviewed"
  | "rejected"
  | "deleting"
  | "cleanupFailed"
  | "removed";
type Operation =
  | "start"
  | "clean"
  | "reject"
  | "scanError"
  | "open"
  | "close"
  | "confirm"
  | "delete"
  | "interrupt"
  | "cleanup";

type State = { viewer: Viewer; stage: Stage };
type Action = Operation | { switchTo: Viewer };
export const initialClinicalState: State = { viewer: "owner", stage: "empty" };

// A removed revision is terminal. A late scan or review cannot reopen it.
const transitions: Record<Stage, Partial<Record<Operation, Stage>>> = {
  empty: { start: "quarantined" },
  quarantined: {
    clean: "ready",
    reject: "rejected",
    scanError: "rejected",
    delete: "deleting",
  },
  ready: { open: "reviewing", delete: "deleting" },
  reviewing: { close: "ready", confirm: "reviewed", delete: "deleting" },
  reviewed: { open: "readingReviewed", delete: "deleting" },
  readingReviewed: { close: "reviewed", delete: "deleting" },
  rejected: { interrupt: "cleanupFailed", cleanup: "removed" },
  deleting: { interrupt: "cleanupFailed", cleanup: "removed" },
  cleanupFailed: { cleanup: "removed" },
  removed: {},
};

export function clinicalActions(state: State): Operation[] {
  return state.viewer === "owner"
    ? (Object.keys(transitions[state.stage]) as Operation[])
    : [];
}

export function updateClinicalRehearsal(state: State, action: Action): State {
  if (typeof action === "object") {
    if (state.viewer === action.switchTo) return state;
    return {
      viewer: action.switchTo,
      stage: transitions[state.stage].close ?? state.stage,
    };
  }
  if (state.viewer !== "owner") return state;
  const stage = transitions[state.stage][action];
  return stage ? { ...state, stage } : state;
}
