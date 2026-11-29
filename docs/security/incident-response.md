# S13 · Investigating a suspected privacy incident

**Draft for product and engineering review.** Use this procedure when a tester, reviewer or resident reports that an identifier, health value, expense or document may have appeared in a log, diagnostic attachment or preview. The native shells currently use disabled crash and telemetry adapters. An empty dashboard provides no evidence about what appeared on a device, in build output or in an attachment. [Privacy baseline](../privacy-baseline.md) · [Threat model](threat-model.md)

## Intake and containment

| Who | Action | Evidence to retain |
| --- | --- | --- |
| Report recipient | Use the project's approved private incident route. Ask for the platform, build or commit, approximate time with time zone, screen, action, and **category** of the suspected data. If the reporter has already sent sensitive material, restrict access to the original and direct follow-up to the private case. | Record the case reference, time received, and who can access the original. Keep screenshots, tokens, identifiers, measurements and document contents out of issue trackers and chat. |
| Engineering incident lead | Identify the affected build and potential destinations, including the device console, CI artifact, shared preview or support attachment. Ask the artifact or release owner to restrict access or pause distribution if exposure may continue. Preserve the original in place under restricted access while the scope is assessed. | For each destination record the time window, access scope and whether delivery or access is confirmed, possible or still unknown. Distinguish a file generated locally from one shared outside the device. |
| Product owner and privacy/legal reviewer | Assess user impact and any notification, evidence retention or deletion obligations using the private record. Assign ownership and the next update time. The operator who received the report routes questions about external notices to this owner. | Record the decision, rationale, approver and follow-up owner. The reporting channel, named contacts and jurisdiction-specific notification process still need owner approval before a real-user rollout. |

If the private route is unavailable, contact the product owner or Chief of Engineering privately with the case category and build identifier. Access to any original diagnostic material should follow their restricted handling instructions. The [project handoff](../CONTEXT.md) lists the coordinating roles.

## Investigation and release decision

1. Reproduce the reported action on the affected build with a synthetic marker. Identify the specific logging call, adapter or artifact writer. Use a fixed event name. Both native redaction helpers preserve the event name as supplied, even when they replace sensitive field values. Check direct logger calls and dependency-generated output for the same path. [Swift helper](../../apps/ios/HealthApp/Core/PrivacyBaseline.swift) · [Kotlin helper](../../apps/android/app/src/main/java/com/sunveda/healthapp/platform/PrivacyBaseline.kt)
2. Trace where that build could have sent or stored the marker. For each destination, record the evidence or the visibility gap. Keep crash collection and telemetry disabled during the test. A clean rerun establishes behavior for the tested build and path. Historical access can remain unknown.
3. Engineering records the fix commit, the candidate build, regression coverage and synthetic results on each affected platform. The release owner verifies containment of earlier artifacts and records the decision to resume or continue the hold. Product and privacy/legal retain ownership of notices and disposition of the restricted evidence. Track remaining uncertainties with a named owner and review date.

## Synthetic tabletop exercise

Give the exercise lead a report that a tester saw an access-token-shaped value in a diagnostic attachment. Use the literal marker `SYNTHETIC_FIXTURE_ONLY` throughout. The report recipient should be able to open a private case using only the category and build metadata. Have the release owner identify who could retrieve the attachment and how they would restrict it. If that information is unavailable, record the gap and an owner.

For the technical check, pass the marker as the access-token field to the native redaction helper with a fixed event name. The resulting string must contain the field's redaction placeholder and omit the marker. Inspect the call site to confirm the event name is fixed. Run the existing native tests for both redaction and disabled telemetry. [Swift tests](../../apps/ios/HealthAppTests/HealthAppTests.swift) · [Kotlin tests](../../apps/android/app/src/test/java/com/sunveda/healthapp/platform/PlatformAdapterTest.kt)

The exercise record should identify the build, participants, synthetic scenario, destinations examined, test results, unresolved access questions and release decision. The team tabletop, private contact route and release sign-off are pending.
