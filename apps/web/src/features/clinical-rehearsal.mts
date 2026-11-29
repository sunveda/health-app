// Browser-only S8 exercise. Each visit models a single synthetic revision.
export type Viewer = "owner" | "other" | "signedOut";
type Stage =
  | "empty"
  | "transferring"
  | "transferInterrupted"
  | "transferExpired"
  | "receiptLost"
  | "receiptExpired"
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
  | "beginTransfer"
  | "dropConnection"
  | "resumeTransfer"
  | "finishTransfer"
  | "loseReceipt"
  | "retryFinalize"
  | "expireGrant"
  | "checkStatus"
  | "sizeMismatch"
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

type State = { viewer: Viewer; stage: Stage; quarantineWrites: number };
type Action = Operation | { switchTo: Viewer };
export const initialClinicalState: State = {
  viewer: "owner",
  stage: "empty",
  quarantineWrites: 0,
};

// A removed revision is terminal. A late scan or review cannot reopen it.
const cleanupActions = {
  interrupt: "cleanupFailed",
  cleanup: "removed",
} as const;
const removalTriggers = { delete: "deleting", expire: "expired" } as const;
const transitions: Record<Stage, Partial<Record<Operation, Stage>>> = {
  empty: { start: "quarantined", beginTransfer: "transferring" },
  transferring: {
    finishTransfer: "quarantined",
    dropConnection: "transferInterrupted",
    loseReceipt: "receiptLost",
    expireGrant: "transferExpired",
    sizeMismatch: "rejected",
    delete: "deleting",
  },
  transferInterrupted: {
    resumeTransfer: "transferring",
    expireGrant: "transferExpired",
    delete: "deleting",
  },
  transferExpired: { delete: "deleting" },
  // The service has committed the revision even though the owner missed its receipt.
  receiptLost: {
    retryFinalize: "quarantined",
    expireGrant: "receiptExpired",
    delete: "deleting",
  },
  receiptExpired: { checkStatus: "quarantined", delete: "deleting" },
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
      ...state,
      viewer: action.switchTo,
      stage: transitions[state.stage].close ?? state.stage,
    };
  }
  if (state.viewer !== "owner") return state;
  const stage = transitions[state.stage][action];
  if (!stage) return state;
  const writesRevision =
    action === "start" ||
    action === "finishTransfer" ||
    action === "loseReceipt";
  return {
    ...state,
    stage,
    quarantineWrites: state.quarantineWrites + Number(writesRevision),
  };
}
