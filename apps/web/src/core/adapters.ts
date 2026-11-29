import type {
  CapabilityAvailability,
  FeatureFlagState,
  PermissionState,
  PipelineStatus,
  SessionStatus,
  SyncStatus,
} from "./CapabilityStatus";

export type WellnessReadScope = "steps" | "heartRate";

export interface HealthCapabilitySnapshot {
  availability: CapabilityAvailability;
  permissionState: PermissionState;
  grantedReadScopes: WellnessReadScope[];
}

export interface HealthDataSource {
  capabilitySnapshot(): HealthCapabilitySnapshot;
}

export interface WellnessSyncClient {
  readonly status: SyncStatus;
  readonly featureFlag: FeatureFlagState;
}

export interface NfcCapability {
  readonly status: CapabilityAvailability;
}

export interface IdentitySession {
  readonly status: SessionStatus;
}

export interface ConsentStore {
  readonly status: CapabilityAvailability;
}

export interface CrashReporter {
  readonly status: CapabilityAvailability;
}

export interface TelemetryPolicy {
  readonly status: CapabilityAvailability;
}

export interface ClinicalDocumentPipeline {
  readonly status: PipelineStatus;
}

export interface AppDependencies {
  healthDataSource: HealthDataSource;
  wellnessSync: WellnessSyncClient;
  nfcCapability: NfcCapability;
  identitySession: IdentitySession;
  consentStore: ConsentStore;
  crashReporter: CrashReporter;
  telemetryPolicy: TelemetryPolicy;
  clinicalPipeline: ClinicalDocumentPipeline;
}
