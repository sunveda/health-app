import type {
  ClinicalDocumentPipeline,
  ConsentStore,
  CrashReporter,
  HealthDataSource,
  HealthCapabilitySnapshot,
  IdentitySession,
  NfcCapability,
  TelemetryPolicy,
  WellnessSyncClient,
} from "./adapters";

/** HealthKit / Health Connect are mobile-only. */
export class UnavailableHealthDataSource implements HealthDataSource {
  capabilitySnapshot(): HealthCapabilitySnapshot {
    return {
      availability: "unavailable",
      permissionState: "not_determined",
      grantedReadScopes: [],
    };
  }
}

export class NotConfiguredWellnessSyncClient implements WellnessSyncClient {
  readonly status = "not_configured" as const;
  readonly featureFlag = "disabled" as const;
}

/** NFC card reading is not a web portal capability. */
export class UnavailableNfcCapability implements NfcCapability {
  readonly status = "unavailable" as const;
}

export class NotConfiguredIdentitySession implements IdentitySession {
  readonly status = "not_configured" as const;
}

export class NotConfiguredConsentStore implements ConsentStore {
  readonly status = "not_configured" as const;
}

export class NotConfiguredCrashReporter implements CrashReporter {
  readonly status = "not_configured" as const;
}

export class NotConfiguredTelemetryPolicy implements TelemetryPolicy {
  readonly status = "not_configured" as const;
}

export class NotConfiguredClinicalDocumentPipeline implements ClinicalDocumentPipeline {
  readonly status = "not_configured" as const;
}
