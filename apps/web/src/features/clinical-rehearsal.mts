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
  | "expired"
  | "lateScanIgnored"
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
  | "expire"
  | "deliverLateScan"
  | "interrupt"
  | "cleanup";

type State = { viewer: Viewer; stage: Stage };
type Action = Operation | { switchTo: Viewer };
export const initialClinicalState: State = { viewer: "owner", stage: "empty" };

// A removed revision is terminal. A late scan or review cannot reopen it.
const cleanupActions = {
  interrupt: "cleanupFailed",
  cleanup: "removed",
} as const;
const removalTriggers = { delete: "deleting", expire: "expired" } as const;
const transitions: Record<Stage, Partial<Record<Operation, Stage>>> = {
  empty: { start: "quarantined" },
  quarantined: {
    clean: "ready",
    reject: "rejected",
    scanError: "rejected",
    ...removalTriggers,
  },
  ready: { open: "reviewing", ...removalTriggers },
  reviewing: { close: "ready", confirm: "reviewed", ...removalTriggers },
  reviewed: { open: "readingReviewed", ...removalTriggers },
  readingReviewed: { close: "reviewed", ...removalTriggers },
  rejected: cleanupActions,
  deleting: cleanupActions,
  expired: { deliverLateScan: "lateScanIgnored", ...cleanupActions },
  lateScanIgnored: cleanupActions,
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
