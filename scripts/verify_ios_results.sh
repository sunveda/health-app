#!/usr/bin/env bash
# Apply the same required test identifiers locally and in the hosted iOS job.
set -euo pipefail
bundle="${1:?Expected an Xcode result bundle path}"
device="${2:?Expected the selected simulator identifier}"
scripts="$(cd "$(dirname "$0")" && pwd)"
tree="$(mktemp)"
trap 'rm -f "$tree"' EXIT
xcrun xcresulttool get test-results tests --path "$bundle" > "$tree"
xcrun xcresulttool get test-results summary --path "$bundle" |
  python3 "$scripts/ios_test_summary.py" --test-tree "$tree" --simulator-id "$device" \
    --require-unit-case 'ExpenseReviewTests/testBundledExpenseCasesAgreeOnContributorsAndPreviewAccess()' \
    --require-unit-case 'ExpenseReviewTests/testPackagedSamplesRequireTwoActionsAndRetainOnlyIncludedLines()' \
    --require-unit-case 'HealthAppTests/testCompositionRootWiresNotConfiguredAdapters()' \
    --require-unit-case 'HealthAppTests/testRootViewAcceptsCompositionRootDependencies()' \
    --require-unit-case 'HealthAppTests/testDisplayLabelMapsAdapterStatuses()' \
    --require-unit-case 'HealthAppTests/testPrivacyCopyPlaceholdersStayTodosWithoutLegalClaims()' \
    --require-unit-case 'HealthAppTests/testWellnessContractMappingCoversStubAndLaterStates()' \
    --require-unit-case 'HealthAppTests/testWellnessPresentationAndPermissionLabels()' \
    --require-unit-case 'HealthAppTests/testWellnessCopyDoesNotClaimKitWiringOrCompletedStages()' \
    --require-unit-case 'HealthAppTests/testClinicalSurfaceMappingCoversStubAndLaterStates()' \
    --require-unit-case 'HealthAppTests/testClinicalPresentationAndSurfaceLabels()' \
    --require-unit-case 'HealthAppTests/testClinicalCopyDoesNotClaimUploadOrCompletedStages()' \
    --require-unit-case 'HealthAppTests/testSecureStoreStubsDistinguishLanesAndRejectReads()' \
    --require-unit-case 'HealthAppTests/testPurposeRegistryCoversEveryDataCategoryOnce()' \
    --require-unit-case 'HealthAppTests/testLogRedactionNeverInterpolatesSensitiveValues()' \
    --require-unit-case 'HealthAppTests/testNotConfiguredPrivacyAdaptersRejectWritesAndDenyTelemetry()' \
    --require-unit-case 'HealthAppTests/testInMemoryConsentStoreRecordsGrantedAndDeniedWithoutPayloads()' \
    --require-unit-case 'HealthAppTests/testNotConfiguredWellnessAdaptersRejectReadsAndKeepEmptyScopes()' \
    --require-unit-case 'HealthAppTests/testNotConfiguredClinicalAdaptersRejectPipelineWork()' \
    --require-ui-case 'PortalStatusTests/testDisabledServicesRemainReachableAcrossTabs()' \
    --require-ui-case 'ExpenseWalkthroughTests/testRotationKeepsPreviewBehindConfirmationAndClearsItOnDismissal()' \
    --require-ui-case 'ExpenseWalkthroughTests/testExpenseYearSurvivesRotation()' \
    --require-ui-case 'ExpenseWalkthroughTests/testYearSelectionKeepsOnlyTheSelectedSamplesAndSurvivesReturning()' \
    --require-ui-case 'ExpenseWalkthroughTests/testEmptyAndProvisionalSamplesKeepPreviewUnavailable()' \
    --require-ui-case 'ExpenseWalkthroughTests/testRelaunchRequiresFreshConfirmationAfterAcknowledgementAndPreview()' \
    --require-ui-case 'ExpenseWalkthroughTests/testEqualTotalsRequireFreshConfirmationAcrossExpenseYears()' \
    --require-ui-case 'ExpenseWalkthroughTests/testReadySampleCanCancelOpenAndDismissPreview()' \
    --require-ui-case 'WellnessSampleTests/testRelaunchClearsSampleScenarioPeriodAndEmptyRefresh()' \
    --require-ui-case 'WellnessSampleTests/testEmptyReadsAndLimitedHistoryFromHealthTab()' \
    --require-ui-case 'WellnessSampleTests/testEmptyRefreshReplacesOnlyTheSelectedMetric()' \
    --require-ui-case 'WellnessSampleTests/testRefreshAndRetryChangeOnlyTheSelectedDates()' \
    --require-ui-case 'WellnessSampleTests/testScenarioChangeResetsEmptyRefreshAndKeepsSelectedDay()' \
    --require-ui-case 'WellnessSampleTests/testReopeningSameDayRequiresReadAndClearsRetryStatus()' \
    --require-ui-case 'WellnessSampleTests/testSwitchingMetricsOnSameDayRequiresSeparateReads()' \
    --require-ui-case 'WellnessSampleTests/testHeartRateRetryKeepsWithheldSharingAndNoRecordsIndistinguishable()' \
    --require-ui-case 'WellnessSampleTests/testChangingDayRequiresANewReadAndDistinguishesZero()'
