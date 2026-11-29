import type { AppDependencies } from "./adapters";
import {
  NotConfiguredClinicalDocumentPipeline,
  NotConfiguredConsentStore,
  NotConfiguredCrashReporter,
  NotConfiguredIdentitySession,
  NotConfiguredTelemetryPolicy,
  NotConfiguredWellnessSyncClient,
  UnavailableHealthDataSource,
  UnavailableNfcCapability,
} from "./StubAdapters";

/** Single composition root. Feature screens must not construct adapters. */
export function createCompositionRoot(): AppDependencies {
  return {
    healthDataSource: new UnavailableHealthDataSource(),
    wellnessSync: new NotConfiguredWellnessSyncClient(),
    nfcCapability: new UnavailableNfcCapability(),
    identitySession: new NotConfiguredIdentitySession(),
    consentStore: new NotConfiguredConsentStore(),
    crashReporter: new NotConfiguredCrashReporter(),
    telemetryPolicy: new NotConfiguredTelemetryPolicy(),
    clinicalPipeline: new NotConfiguredClinicalDocumentPipeline(),
  };
}
