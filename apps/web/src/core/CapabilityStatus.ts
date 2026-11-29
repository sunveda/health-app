export type CapabilityAvailability =
  "not_configured" | "unavailable" | "available";

export type PermissionState = "not_determined" | "denied" | "granted";

export type FeatureFlagState = "disabled" | "enabled";

export type SessionStatus = "not_configured" | "signed_out" | "signed_in";

export type SyncStatus =
  | "not_configured"
  | "not_connected"
  | "connected"
  | "permission_denied"
  | "error";

export type PipelineStatus =
  "not_configured" | "idle" | "processing" | "ready_for_review" | "error";
