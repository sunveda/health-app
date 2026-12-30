"""Check the debug Gradle JUnit reports without copying test output into CI logs."""
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

# Require the actual tests by class and method. An unrelated new test cannot
# silently replace a removed privacy safeguard or sample walkthrough.
REQUIRED = {
    "features.PortalNavigationTest#compactPortraitKeepsStatusRowsReachable",
    "features.PortalNavigationTest#compactLandscapeKeepsStatusRowsReachable",
    "platform.CapabilityStatusMappingTest#mapsAdapterStatusesToUserFacingLabels",
    "platform.CompositionRootTest#wiresNotConfiguredAdapters",
    "platform.SecureStoreStubTest#notConfiguredStoreRejectsBothLanes",
    "platform.SecureStoreStubTest#unavailableStoreRejectsBothLanes",
    "platform.PrivacyBaselineTest#purposeRegistryCoversEveryDataCategoryOnce",
    "platform.PrivacyBaselineTest#logRedactionNeverInterpolatesSensitiveValues",
    "platform.PrivacyBaselineTest#notConfiguredPrivacyAdaptersRejectWritesAndDenyTelemetry",
    "platform.PrivacyBaselineTest#inMemoryConsentStoreRecordsGrantedAndDeniedWithoutPayloads",
    "platform.PrivacyBaselineTest#privacyCopyPlaceholdersStayTodosWithoutLegalClaims",
    "platform.WellnessBaselineTest#contractMappingCoversStubAndLaterStates",
    "platform.WellnessBaselineTest#presentationAndPermissionLabels",
    "platform.WellnessBaselineTest#notConfiguredAdaptersRejectReadsAndKeepEmptyScopes",
    "platform.WellnessBaselineTest#copyDoesNotClaimKitWiringOrCompletedStages",
    "platform.ClinicalBaselineTest#surfaceMappingCoversStubAndLaterStates",
    "platform.ClinicalBaselineTest#presentationAndSurfaceLabels",
    "platform.ClinicalBaselineTest#notConfiguredAdaptersRejectPipelineWork",
    "platform.ClinicalBaselineTest#copyDoesNotClaimUploadOrCompletedStages",
    "features.ExpenseCatalogTest#bundledExpenseCasesAgreeOnContributorsAndPreviewAccess",
    "features.ExpenseReviewStepTest#previewRequiresSeparateAcknowledgementAndContainsOnlyContributors",
    "features.ExpenseReviewStepTest#provisionalEmptyAndUnknownCasesCannotOpenPreview",
    "features.ExpenseSampleScreenTest#leavingExpensesClearsBothAcknowledgementAndPreview",
    "features.ExpenseSampleScreenTest#androidBackFromPreviewResetsConfirmationBeforeReturningToTheSelectedYear",
    "features.ExpenseSampleScreenTest#equalTotalsRequireSeparateConfirmationAndShowOnlyTheirOwnLines",
    "features.ExpenseSampleScreenTest#mixedSampleCanShowOnlyUnresolvedLinesWithoutChangingItsSubtotal",
    "features.ExpenseSampleScreenTest#yearFilterSurvivesReturningFromASampleAndCanShowAllYearsAgain",
    "features.WellnessSampleScreenTest#androidBackDropsTheResultBeforeClosingAndResettingTheSample",
    "features.WellnessSampleScreenTest#leavingHealthDropsTheSimulatedGrantAndHeartRateReading",
    "features.WellnessSampleScreenTest#readAccessChangesFromTheHealthTab",
    "features.WellnessSampleScreenTest#decliningHeartRateKeepsTheSelectedDayAndOnlyStepsAccess",
    "features.WellnessSampleScreenTest#scenarioShowsCurrentGrantsAfterReturningAndResetsWhenReopened",
    "features.WellnessSampleScreenTest#restoringInterruptedStepsNeedsAnotherReadAndKeepsTheSelectedDay",
    "features.WellnessSampleScreenTest#sameDaySwitchRequiresANewReadForZeroStepsAndEmptyHeartRate",
    "features.WellnessSampleScreenTest#revokingHeartRatePreservesStepsAndRequiresANewReadAfterGrant",
    "features.WellnessSampleScreenTest#changingTheDayShowsOnlyThatDaysRecordsAndPreservesMetricAccess",
    "features.WellnessSampleTest#missingAccessAndInterruptedReadRequireAnExplicitReadAfterGrant",
    "features.WellnessSampleTest#startingWithoutAccessAllowsEitherMetricToBeGrantedIndependently",
    "features.WellnessSampleTest#resettingTheScenarioDropsReadsAndRestoresItsOriginalGrants",
}


def plain_output(node):
    return node.tag in {"system-out", "system-err"} and not len(node)


def valid_suite_child(node):
    if node.tag == "properties":
        return all(item.tag == "property" and not len(item) for item in node)
    return node.tag == "testcase" or plain_output(node)


class ReportError(ValueError):
    # Only constant messages from this checker may reach the job summary.
    pass


def verify(directory):
    passed = set()
    for path in directory.glob("TEST-*.xml"):
        suite = ET.parse(path).getroot()
        cases = suite.findall("testcase")
        if (suite.tag != "testsuite" or not cases or suite.get("tests") != str(len(cases))
                or not all(map(valid_suite_child, suite))
                or any(suite.get(key) != "0" for key in ("skipped", "failures", "errors"))):
            raise ReportError("Invalid Android suite structure or unsuccessful totals.")
        for case in cases:
            owner = case.get("classname", "")
            method = case.get("name", "")
            if (not owner or owner != suite.get("name") or not method
                    or not all(map(plain_output, case))):
                raise ReportError("Invalid or unsuccessful Android case.")
            identifier = (owner, method)
            if identifier in passed:
                raise ReportError("Duplicate Android case.")
            passed.add(identifier)
    required = {tuple(("com.sunveda.healthapp." + name).split("#")) for name in REQUIRED}
    if not passed:
        raise ReportError("No Android debug test reports found.")
    if not required.issubset(passed):
        raise ReportError(f"Missing {len(required - passed)} of {len(required)} required Android cases.")
    return len(passed)


def main(directory):
    try:
        count = verify(directory)
    except ReportError as error:
        print(error, file=sys.stderr)
        return 1
    except (OSError, ValueError, ET.ParseError, LookupError):
        print("Unreadable Android debug test report.", file=sys.stderr)
        return 1
    print(f"Android debug tests passed {count} cases, including all {len(REQUIRED)} required cases.")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])) if len(sys.argv) == 2 else 1)
