# Development and test guide

**Last updated:** 2026-12-28. The commands below follow the [native](../.github/workflows/native-ci.yml) and [web](../.github/workflows/web-ci.yml) workflows and the repository READMEs. The portal lives in `apps/web`.

Docs-first mode applies ([ADR-0005](adr/0005-docs-first.md)): no feature coding until the SPEC.md row is owner-approved.

## 1. Prerequisites (from the actual toolchain)

| Area | Requirement |
|---|---|
| Python | Python 3 (CI uses `python3` on ubuntu-latest). Portal schema tests use the isolated dependencies in `packages/contracts/requirements.txt`. Other Python checks use the standard library. |
| iOS | macOS, Xcode 15+, [XcodeGen](https://github.com/yonaskolb/XcodeGen) (`brew install xcodegen`); iOS 17.0 deployment target, Swift 5.9 |
| Android | JDK 17 (Temurin in CI), Android SDK (compile/target 37, min 26), Gradle wrapper 9.7.1, AGP 9.4.0, Compose compiler plugin 2.4.10 |
| Workspace | pnpm 10.12.1 (`packageManager`), Node for workspace tooling (Prettier ^3.6, TypeScript ^5.9 dev deps) |
| Local web client | Node LTS + pnpm; Next.js per [ADR-0008](adr/0008-web-client-stack.md) (Accepted); [hosting on hold](adr/0013-hosting-hold.md) |

Do not commit secrets, signing material, or filled `.env`. Use `.env.example` names only (`HEALTH_APP_API_BASE_URL`, `HEALTH_APP_OIDC_ISSUER`, `HEALTH_APP_OIDC_CLIENT_ID`, `HEALTH_APP_OIDC_REDIRECT_URI`).

## 2. Build and test commands

### Repository checks (no network, runs anywhere with Python 3)

```bash
# contracts/domain JSON parse + whitespace check (as in CI)
python3 - <<'PY'
import json
from pathlib import Path
for d in ("packages/contracts", "packages/domain"):
    for p in Path(d).rglob("*.json"):
        json.loads(p.read_text(encoding="utf-8")); print("Validated", p)
PY
git diff --check HEAD                     # local tracked edits, including staged changes
git diff --check origin/main...HEAD --    # use your PR's base branch for a stacked change

# forbidden-pattern gate
python3 scripts/check-forbidden-patterns.py

# domain eligibility tests
python3 -m unittest discover -s packages/domain -t packages/domain -p 'test_*.py'

# iOS simulator helper tests
python3 -m unittest discover -s scripts -t scripts -p 'test_ios_*.py'

# web gates (pass with "apps/web not present" until the app exists)
python3 -m unittest discover -s scripts -t scripts -p 'test_check_web_patterns.py'
python3 scripts/check-web-patterns.py
```

### Portal schema and fixtures

Run the same contract tests as Native CI with an isolated Python environment. Installing the test dependencies requires a package index or a local wheel cache. The tests then run offline.

```bash
portal_env=$(mktemp -d)
python3 -m venv "$portal_env"
"$portal_env/bin/python" -m pip install -r packages/contracts/requirements.txt
"$portal_env/bin/python" -m unittest discover -s packages/contracts -p 'test_*.py' -v
```

### Android

```bash
cd apps/android
./gradlew --no-daemon test assembleDebug assembleRelease
python3 ../../scripts/android_test_summary.py app/build/test-results/testDebugUnitTest
```

The debug expense catalog checks run on both platforms. XCTest reads the bundled JSON on the simulator and Robolectric reads the Android debug assets. Verify that only the three expected cases open after separate acknowledgement and preview actions. The two ¥12,000 examples must retain different years and contributors. The mixed example contributes ¥6,000 to a provisional subtotal and cannot open a preview. Keep the case expectations aligned with the shared synthetic fixtures.

Use the checked-in wrapper. CI compares the 39 required debug cases with the Kotlin JUnit 4 declarations in both `test` and `testDebug` before checking the Gradle XML. Keep each `@Test` on a parameterless function in a top-level test class. Update the required names with any intentional additions or renames. For new declaration styles, extend the source check first. Reports must have consistent totals and no missing, duplicate, skipped or failed cases. Only plain output and Gradle properties may accompany the results. The Compose walkthroughs use Robolectric with SDK 35. In the expense sample walkthroughs, two ready cases with equal totals must each require confirmation. Leaving Expenses for Settings must clear both an acknowledgement and an open preview. Android Back from the preview returns to the same review with the acknowledgement cleared. Back from review returns to the filtered year, including after acknowledgement. Reopening the sample requires a new confirmation. The wellness walkthroughs exercise Android Back from a result and from scenario selection, plus departure through Settings. Back from a result clears the record and keeps the selected day. With both sample permissions, switching between steps and heart rate on November 2 must distinguish a recorded zero from an empty result. Closing the purpose dialog must leave both results hidden until an explicit read. On November 3, interrupting a heart rate read must hide the prior 72 bpm and leave 600 steps available. Simulating a new heart rate grant must keep the records hidden until the next explicit read. With steps access only, decline a heart rate request on November 3. The same day and steps grant must remain selected, with no previous result on screen. A new steps read must show 600 steps. Another heart rate read must still require permission. Leaving the sample resets its simulated grants and date. Device checks remain separate.

The **Verify Android debug test results** step also runs if the Gradle command fails. A complete debug inventory can therefore be verified even if release lint or packaging fails afterward. The job still fails on either failure. A missing or invalid report fails the inventory check. The step summary shows verified counts on success. On failure, the checker logs a fixed category and, for missing cases, a count. Neither includes XML content, report paths or test output.

The `prepareRobolectricImages` Gradle task stages the instrumented SDK 35 JAR under `app/build/robolectric-images` before `testDebugUnitTest`. The tests use [Robolectric’s offline dependency directory](https://robolectric.org/configuring/#system-properties). The same task resolves the Robolectric native runtime distribution into the Gradle cache as a separate input. The runtime JAR stays out of the SDK image directory. The debug test classpath still comes from the normal Robolectric dependency. An uncached artifact requires a network connection during Gradle resolution. The image is a test input and stays off the application classpath.

CI runs `python3 scripts/android_prepare_images.py` from the project root before the full Android build. The helper invokes only the wrapper’s image preparation task. If Gradle reports HTTP 429 while fetching an instrumented SDK JAR or the native runtime distribution JAR for that task, it waits 30, 90 and then 180 seconds before successive retries. The step has a ten-minute limit. It skips a wait or a retry that would leave less than 90 seconds for the next attempt. The job summary shows the number of attempts and whether staging recovered, failed or ran out of retry time. It excludes raw Gradle output. Other failures stop the step. If staging fails, the build and test inventory steps stay skipped. A successful staging step supplies no test evidence. The build, inventory and release gates still have to pass. Test failures never trigger this retry.

On GitHub Actions, a Maven Central 429 for the exact API 35 image allows one download from [Google’s Maven Central mirror](https://docs.cloud.google.com/docs/buildpacks/java?hl=en) if at least 90 seconds remain before the retry cutoff. Only the expected size and [published SHA-256](https://repo.maven.apache.org/maven2/org/robolectric/android-all-instrumented/15-robolectric-13954326-i7/android-all-instrumented-15-robolectric-13954326-i7.jar.sha256) permit a temporary file to move into the runner’s staging directory. Gradle checks the digest again before copying. A verified image replaces the next wait with a staging retry. Otherwise normal backoff applies within the same four Gradle attempts. Update both pins and the size when changing SDK versions.

The same fallback applies once to the exact Robolectric native runtime [1.0.18 JAR](https://repo.maven.apache.org/maven2/org/robolectric/nativeruntime-dist-compat/1.0.18/nativeruntime-dist-compat-1.0.18.jar) after a Maven Central HTTP 429. The helper checks the expected length and [SHA-256](https://repo.maven.apache.org/maven2/org/robolectric/nativeruntime-dist-compat/1.0.18/nativeruntime-dist-compat-1.0.18.jar.sha256) before publishing the file under the runner’s temporary directory. Gradle rechecks the digest and uses that local repository only for this exact dependency during staging and the subsequent build. Exclusive resolution prevents remote POM metadata from redirecting this verified JAR back to Central. Other versions still resolve normally. The native JAR stays on the test classpath, outside the SDK image directory. Keep both digest pins and the dependency version together when updating. The four-attempt limit applies across both downloads.

From the repository root with JDK 17 and the wrapper distribution cached, run `python3 -B scripts/check_android_runtime_resolution.py`. A disposable Gradle project supplies a POM without its JAR and checks the CI gate, staging, debug classpath, version isolation and rejection of a changed file offline. This uses synthetic artifacts and does not run Android tests.

To isolate a download problem, run `./gradlew --no-daemon :app:prepareRobolectricImages` from `apps/android`. After that succeeds, `./gradlew --offline --no-daemon :app:prepareRobolectricImages --rerun-tasks` checks the cache. Neither command runs tests. Use the full test command above for acceptance.

When updating Robolectric, run `./gradlew :app:dependencyInsight --dependency nativeruntime-dist-compat --configuration debugUnitTestRuntimeClasspath` and align the staged version with the resolved one. The current version comes from the [Android dependency resolution log for #218](https://github.com/sunveda/health-app/actions/runs/52642617100/job/162908097308).

When changing Robolectric, Java or the test SDK, verify the image versions against [DefaultSdkProvider in Robolectric 4.16.1](https://github.com/robolectric/robolectric/blob/robolectric-4.16.1/robolectric/src/main/java/org/robolectric/plugins/DefaultSdkProvider.java) or its replacement. The current tests request API 35. Java 17 also uses 35 for compile resources. Java 21 or later can use API 36 for compile resources, so the task stages that additional image separately.

From the repository root, test the report checker with `python3 -m unittest discover -s scripts -t scripts -p 'test_android_*.py'` without an Android SDK.

### iOS (macOS)

To verify the current commit while a hosted Mac is unavailable, run `bash scripts/verify_ios_local.sh` from the repository root. Install Xcode with an iPhone 15 compatible simulator runtime (iOS 17 or newer), XcodeGen and Python 3 first. The script prints the commit, exports tracked sources from that revision and uses a new simulator on the newest compatible runtime. Uncommitted app changes are excluded. It checks the required tests, Debug sample and unsigned Release app, then removes its temporary device, build products and result bundle. Save the console output if you need a record. Record the GitHub job separately.

If CoreSimulator cannot start, run `bash scripts/verify_ios_local.sh --build-only --pinned-generator` to isolate packaging problems. This runs Xcode’s generic simulator build for testing on the committed snapshot, checks for both unit and UI test executables, verifies the packaged sample and metadata, and checks the unsigned device build for the expected metadata and absence of the debug catalog. It creates no simulator and runs no tests. Omit the generator flag to use a local XcodeGen installation.

Record a build-only result separately from simulator test evidence. Device and text size options require a full run. A failed full run stays failed and never switches modes automatically. After resolving startup, rerun the original device command and check the required test inventory.

To use the same generator as CI without installing XcodeGen, add `--pinned-generator`. For example, `bash scripts/verify_ios_local.sh --duo --largest-text --pinned-generator` downloads the pinned release from GitHub, verifies its digest, generates the project in the temporary checkout and removes the generator. A download or digest failure stops the run before simulator creation. Omitting the flag uses only the installed generator.

If xcodebuild fails, the local verifier looks for Swift test locations for up to 30 seconds before removing the temporary simulator and bundle. An interrupted run may have no readable results. In that case, check the earlier xcodebuild output and rerun the original command. The script returns the original build status.

For an iPad run, install the iPad (A16) simulator device type with a compatible runtime and run `bash scripts/verify_ios_local.sh --ipad`. With no arguments the script uses iPhone 15. Both runs require the same expense and wellness exercises, including the year selection after rotating the device. On iPad the floating tabs can appear twice in the accessibility tree without a tab bar container. The tests tap the first matching button by name and check the destination controls. Use a physical tablet separately for device acceptance.

For a machine with the iPhone Duo runtime, run `bash scripts/verify_ios_local.sh --duo --largest-text`. The device choices `--duo`, `--compact` and `--ipad` are mutually exclusive. This run uses the same required tests and unsigned builds. Record the model separately. A Duo run cannot establish compact layout or physical VoiceOver coverage.

A timed-out expense rotation points to the test step that requested the layout. For recognized timeout messages the summary includes the expected layout, device orientation category and window dimensions in points. A missing window reports 0x0. A landscape device can still have a portrait window. The test requires the window to change shape within eight seconds. If the result bundle reports the known XCTest UI runner timeout while loading Accessibility, the verifier prints a fixed startup diagnostic even when no Swift location is available. It checks structured failure messages only. When local xcodebuild fails, the diagnostic helper reads the result tree and summary separately. Either can identify this timeout even if the other is unreadable. The helper prints the fixed explanation once, keeps any allowed source locations and leaves the original failure status in place. A console message alone or an unreadable bundle may leave this diagnosis unavailable. Check the affected attempt before retrying. The verifier still requires the full UI inventory and both package checks remain separate. Other failures report only the allowed Swift source location.

The destination selector also recognizes the observed iOS runtime suffix `-iPhone19-4` when the device type identifies iPhone Duo. The numeric iOS version still has to meet the deployment target. An unknown suffix or a mismatched device type cannot qualify based on its display name.

For a 375-by-667 point display, run `bash scripts/verify_ios_local.sh --compact --largest-text`. This selects a temporary iPhone SE (3rd generation) simulator. Install its device type and a compatible runtime first. Choose one device per run. The default remains iPhone 15. On a failed test run, the script prints Swift filenames and line numbers from failed assertions when available before cleaning up the simulator and bundle.

For an additional Dynamic Type run, use `bash scripts/verify_ios_local.sh --largest-text`. Combine it with `--ipad` for a tablet. The script sets the largest accessibility text size on the temporary simulator and checks it before and after the test run. The same 32 cases, sample resources and unsigned release checks are required. The walkthroughs scroll within the current window to reach offscreen controls. This does not verify every label, VoiceOver, physical devices or the full accessibility specification.

To test changes in your working tree using an existing simulator, run the following commands from the repository root.

```bash
cd apps/ios
xcodegen generate --spec project.yml
MINIMUM_IOS="$(ruby -ryaml -e 'puts YAML.load_file("project.yml").fetch("targets").fetch("HealthApp").fetch("deploymentTarget")')"
DESTINATION="$(python3 ../../scripts/ios_simulator_destination.py --minimum-ios "$MINIMUM_IOS" --boot)"
xcodebuild -project HealthApp.xcodeproj -scheme HealthApp -sdk iphonesimulator \
  -destination "${DESTINATION}" CODE_SIGNING_ALLOWED=NO test
```

Use `--boot` to wait up to six minutes for the selected iPhone to finish starting, including any first-run data migration. The helper prints the destination only after startup succeeds. Both this helper and the local script check for an explicit `Data Migration Failed` line even when `simctl` exits successfully. Boot diagnostics are written to standard error when the command finishes or times out. Check the simulator runtime and retry with a fresh test device if migration fails. A timeout or simulator error stops CI in the preparation step, before Xcode expects a result bundle. Check that step's diagnostics and the installed runtimes if it fails. Running the helper without `--boot` only selects a destination. A saved device inventory cannot be used to start a simulator.

The simulator helper chooses an available iPhone on an iOS runtime. It prefers the iPhone 15 model even if someone renamed the simulator. Older inventories without a device type use the display name. In GitHub Actions, the iOS job writes an Xcode result bundle and reads it with `xcresulttool`. After simulator testing, CI compares the expense catalog in the built Debug app byte for byte with `packages/domain/native-samples/expense-review-samples.json`. A missing or changed packaged file fails the job. The run summary shows passed, failed and skipped counts. The summary also lists passing cases for `HealthAppTests` and `HealthAppUITests`. The job requires a successful build and zero reported failures. All 19 current unit cases and 17 UI cases must pass in their assigned bundles. These include the display and permission labels, placeholder privacy copy, clinical and wellness restrictions, composition and secure storage, the expense confirmation flow and all walkthroughs. The wellness scenario check distinguishes an empty refresh from a recorded zero when the user changes scenarios on the same date. The year picker rotation case checks the window dimensions after switching to landscape and back. It selects a sample year in landscape and opens a matching expense in portrait. A second rotation case acknowledges the expense in landscape, checks that rotation alone does not open the preview, opens it explicitly in portrait and dismisses it in the opposite landscape orientation. Returning to portrait must require acknowledgement again. This covers the simulator only.

On both platforms the navigation tests check ten Settings rows individually. Consent storage, crash reporting, telemetry, the health data source, wellness sync, the clinical pipeline, upload, validation, quarantine and NFC must each say “Not configured”. Android checks the complete label and value in a single Compose node at double text size in compact portrait and landscape. iOS checks each list cell in screen order. These tests cover the displayed status. The adapter tests separately cover the underlying stub behavior.

The [portal status test](../apps/ios/HealthAppUITests/PortalStatusTests.swift) visits Home, Health, Settings and Expenses in portrait and returns Home. It checks the disabled clinical pipeline, the clinical and telemetry notices, and the final NFC status. On Health and Settings it scrolls back to the first row. A passing test confirms that XCTest can reach these elements. Check speech, clipping and focus order on a physical device using the [accessibility checklist](accessibility-localization.md#evidence-to-collect). For each status row, scroll the containing list cell into reach. SwiftUI can expose both a combined status and a separate label. Check the label and disabled value inside the same cell so a different service cannot supply the expected text.

The equal-total case acknowledges the 2024 consultation and leaves before opening the preview. It then selects the 2025 prescription and dental sample with the same ¥12,000 total and returns to 2024. Each visit requires a new acknowledgement.

The ready expense case also switches from Expenses to Settings and back, first after acknowledgement and then with the synthetic preview open. The same review must return with the original sample amount, confirmation available and no preview controls active. Reopening the preview requires a new acknowledgement. This exercises the detail screen’s disappearance within a running app.

The expense relaunch case terminates the same simulator installation twice, once after acknowledgement and once with the synthetic preview open. Reopening the same sample must return to review with the acknowledgement available and the preview action absent. Only a fresh acknowledgement can expose that action again. This checks visible demo state and does not establish deletion of stored data.

The wellness UI tests wait for the sample list, scroll the date button clear of the tab bar and check that the previous detail screen’s Close button is gone before opening the picker. Each date choice still requires a visible button after a single tap. The day-change case checks an empty day, zero steps and an empty heart-rate result on the same date. The same-day case closes and reopens the purpose screen without changing the date. Each visit requires an explicit read. Closing without reading preserves an empty refresh. A retry restores the recorded zero for that date and its retry label clears on the next visit.

The heart rate retry case starts with the November 3 sample reading. With sharing withheld and with no records, both the first read and the retry must show the same neutral empty message. Neither may offer to clear a reading or reveal the previous value. Returning to limited history requires another explicit read before the sample appears.

The metric switch case uses November 3 because both synthetic metrics have records that day. It clears heart rate, dismisses the steps purpose screen without reading and then checks that steps still show 600 after an explicit read. Reopening heart rate requires another read and still shows an empty result until retry. Neither view may show the other metric’s records.

The wellness relaunch case opens limited history, reads the November 2 sample and replaces it with an empty result. It terminates the app with the result visible and starts the same installation again. The default scenario must be selected, and the user must choose to read again. Returning to limited history must show both November 2 and November 3. This checks the visible state of the synthetic walkthrough. It does not exercise HealthKit or prove deletion of stored data.

Both the local and hosted runs pass the selected simulator ID to the shared verifier. Xcode’s summary and test tree must each describe exactly one iOS simulator with that ID and the same test plan configuration. The configuration’s passed, failed and skipped counts must agree with the overall summary. If this check fails, inspect the selected destination and the result bundle for that run. The verifier omits device names, identifiers and configuration names from its output.

The verifier compares individual test case results with Xcode’s passed, failed and skipped totals. If Xcode includes an overall result or total count they must agree with a successful run. For this single simulator configuration, a missing case identifier, a duplicate identifier within a bundle or an unknown result stops verification. A skipped required case fails even if other tests pass. A zero-failure summary must have an empty `testFailures` array if the field is present. A failed plan, bundle, suite, attempt or nested failure message also fails verification, even if all case totals appear successful. This scheme expects a single run without retries or expected failures. The verifier accepts a case with no attempt details or one matching attempt. Repeated runs or repetitions for the same test, a run outside a case, a contradictory nested result, a skip message under a passing case, or any expected failure marker fails verification. The diagnostic omits attempt names and messages. When Xcode reports `expectedFailures` in the overall summary or a device configuration, each value must be the integer zero.

For a failed tree, the verifier can include the Swift test filename and line number in the job summary. Only names listed in `TEST_SOURCES` in `scripts/ios_test_summary.py` are eligible. Add a new test source there to make its locations visible. An unknown file or malformed location still fails the run when attached to a failure message. The verifier omits assertion text, full paths and case identifiers outside the required list. This filtering applies to the verifier’s output. Xcode’s own build log is separate.

When adding or renaming a test, update the corresponding identifier in `scripts/verify_ios_results.sh` and check the Xcode test tree. The shared contract job runs the shell verifier with synthetic results and checks its required cases against the Swift sources. A duplicate requirement within a bundle fails verification. This check recognizes the current layout of one XCTestCase per suite file with zero-argument `func test…()` declarations. Update `scripts/test_ios_required_cases.py` if the layout changes. Only the simulator job verifies actual execution. The blocked expense walkthrough checks the Japanese status, amount and line details for an empty case, an unresolved zero and a positive provisional subtotal. All three must withhold acknowledgement and preview. The ready expense case checks that review shows the excluded category, then acknowledges, cancels and reopens the preview. It verifies the ¥20,000 total and the included line and checks that the excluded line is absent before dismissal. The run summary names any missing or skipped case. A missing or unreadable result bundle fails the check.

### Web expense preview and browser checks

From the repository root, use Node 22 and the pnpm version pinned in `package.json`. The browser tests start their own local production server on port 3917.

```sh
corepack pnpm install --frozen-lockfile --ignore-scripts
corepack pnpm test:expense-preview
corepack pnpm --filter @health-app/web typecheck
corepack pnpm --filter @health-app/web lint
corepack pnpm --filter @health-app/web test
corepack pnpm --filter @health-app/web build
corepack pnpm --filter @health-app/web exec playwright install chromium webkit
corepack pnpm --filter @health-app/web test:browser
```

In Web CI, Playwright installation and browser tests each have ten minutes. An installation timeout blocks the test step. For a test timeout, check the last reported test and the local web server output. Both steps must pass. Run the commands above locally to reproduce the checks with the same browser versions.

To verify all five document loads and optionally save a local screenshot of each, follow the [portal screen check](web-screens.md).

The browser suite checks the rendered Japanese amounts, reasons and preview controls for each case against the [shared native fixture catalog](../packages/domain/native-samples/expense-review-samples.json). The Python domain suite checks that catalog against a fresh calculation. The web suite also exercises documentation edits, navigation and a reload while the confirmation dialog is open.

Web conventions: SDKs for auth (WebAuthn/OIDC/email), Postgres and object storage may be imported **only** under `apps/web/src/core/`; stub adapters are constructed **only** in `apps/web/src/core/composition-root.ts`; Preview and local environments use synthetic data and separate credentials; never commit `.env*` files except `.env.example`.

## 3. CI jobs

Native CI and Web CI pin each action to a full commit. For an upgrade, check the release tag, the exact commit’s `action.yml` runtime and the inputs used here. Both workflows use Node 24 actions. The Android project keeps Temurin 17 and the repository Gradle wrapper. Only setup-gradle manages the Gradle user home cache, with the basic provider and read-only access on pull requests. The web build keeps Node 22, Corepack and the frozen pnpm lockfile. Automatic npm caching is disabled.

Checkout does not persist credentials. Verify the full-history whitespace check, both mobile packages and web gates on the same pull request head. Check job annotations for runtime fallback warnings even on a passing run.

The contracts job fetches the history for the whitespace check. It compares the PR base with the tested merge commit, or the previous tip of `main` with the new tip for a push. This covers changes across multiple commits, including on a clean checkout. For the first push to a new branch the baseline is the empty tree. If a previous commit is unavailable, the check fails.

The iOS workflow runs `scripts/generate_ios_project_ci.sh` from `apps/ios`. It checks the SHA-256 of the official [XcodeGen 2.49.1 universal archive](https://github.com/yonaskolb/XcodeGen/releases/tag/2.49.1) before extraction and removes the temporary generator after use. This avoids a Homebrew source build on Intel. After a download timeout (curl exit 28) exhausts the normal retries, the installer discards partial bytes and makes one request to GitHub’s release asset API for the same archive. Both routes must pass the same digest check before extraction. HTTP errors and digest mismatches stop the installer. For upgrades, update the release version, asset ID and published digest for `xcodegen.zip` together and verify both runner architectures. The local verifier uses this installer only with `--pinned-generator`.

### Check a hosted iOS run

To check the newest open Health App PRs without first looking up their numbers, run:

```bash
python3 scripts/ios_run_status.py --recent-open 5 --parallel --history --both-platforms --counts --android-counts
```

Choose 1–10 requests. This includes drafts in creation order, newest first. A push to an older PR does not move it into the list. Use an explicit `--pr` for that case. The checker pins each selected number and head, checks its Native CI run and rechecks the open list before showing results. A change to the selection or any selected commit discards the batch and exits 2. An empty or unreadable list also exits 2. If fewer requests are open, the summary covers only those returned. Job observations can still be taken at different times. This command is read-only and never requests a retry.

Check several reviews with `python3 scripts/ios_run_status.py --pr 185 --pr 186 --pr 187 --timings --counts`. Each PR uses its own current head and attempt. The command checks them in order and continues past a failed, waiting or unverifiable run. The final summary groups PR numbers by result. Under **In progress**, it separates shared contracts, jobs waiting to start and active iOS stages such as simulator tests. Only the latest verified attempt contributes to these groups, even with `--history`. These are individual observations taken at different times. A newer push requires another check.

**Job finalization** means one known checkout, Java or Gradle cleanup step or GitHub’s final step is active after all required platform gates succeeded. Java and Gradle cleanup apply only to Android. The job remains pending until GitHub reports its conclusion. Unknown cleanup steps and missing or conflicting gate evidence retain the generic label. Use `--both-platforms --timings` to see each platform separately.

With `--timings` the summary also shows **stage elapsed** for a single active iOS gate with a verified start inside the current job. For example, a job created 15 minutes ago that started simulator tests 2 minutes ago shows 2 minutes beside the PR. Setup, cleanup, overlapping steps, repeated gate names or unreliable timestamps leave the PR number alone. Duration cannot predict completion or establish failure.

To compare queued iOS jobs, use `python3 scripts/ios_run_status.py --pr 212 --pr 213 --parallel --history --timings`. In the summary, each waiting PR includes its current attempt number, the requested macOS label and, when verifiable, the job age at observation. The age starts at job creation even if GitHub already populated a start time. It cannot establish runner assignment or a reason for delay. A missing or inconsistent timestamp omits the age. Earlier attempts, pending shared validation and Android waits alone never supply these details. No additional GitHub reads are needed.

Use `python3 scripts/ios_run_status.py --pr 198 --pr 199 --parallel --both-platforms --counts` to require Android alongside iOS. Android must have one successful image staging, build, test inventory, debug sample, release manifest and APK/AAB verification step apiece. This uses the same job metadata, with no Android log access or retry. If Android fails while iOS is testing, **Failed** identifies the Android outcome alongside the active simulator stage. For example, **Android failure (image staging)** means the image step failed. A cancellation with no recorded steps is labelled separately. The summary uses only known stage labels from the current attempt and cannot establish the cause of a failure. Likewise, an Android wait can appear under **Failed** or **Unverified** while iOS has already finished. A pending check never overrides the combined verdict or exit code.

Add `--timings` to a multi-PR `--both-platforms` check to see Android and iOS waits on separate lines. If iOS is queued while Android builds, the same PR appears once in the verdict and under each pending platform. Android queue age starts at job creation. An active Android stage shows its own elapsed time only for a single recognized step with consistent timing. This reuses the current attempt metadata without reading more logs or requesting a retry. Omit `--timings` for the compact summary.

The combined result covers mobile checks only. Check the web and shared gates separately before merge.

A PR check with `--history --both-platforms` can see a newly queued iOS retry before GitHub lists its Android job. If the retry is under a minute old, has no steps yet and an earlier Android job passed, the checker waits five seconds and reads the complete history once more. Every job already seen must retain its name, ID and attempt. The second read stands on its own. Missing or ambiguous results remain unverified. This never starts a job.

Only the latest iOS attempt is paired with Android, even with `--history`. An absent Android job once iOS is listed, a different attempt or incomplete coverage cannot pass. While shared contracts are the only job, the prerequisite status still applies. The timing, counts and runner annotation flags refer to iOS. Omit `--both-platforms` to keep the iOS-only verdict.

A single-job retry can list both platforms under the new attempt number while keeping the other platform’s old result. When a passing job’s completion predates its creation, the checker flags that result even without `--timings`. The normal verdict still checks the recorded result. The absence of a warning alone does not prove a fresh run.

For test totals on both platforms, use `python3 scripts/ios_run_status.py --pr 205 --both-platforms --history --counts --android-counts`. Reading Android test counts requires `--android-counts`. The checker displays only the debug total and the required case count from the log. It verifies successful stages and their order first. When GitHub carries a result into a retry, `--history` can identify the original execution by matching the commit, job start and end, and every required stage interval within the same run. The output links the original job. For both platforms, every verifier summary line must fall within that execution’s inventory step in log order. The checker compares UTC seconds, including both endpoints because GitHub records step times at whole-second precision. This also covers a step starting and finishing in the same second. A matching line from another step makes the counts ambiguous. Missing, duplicate or inconsistent evidence returns 2 unless a platform failed.

For an iOS project generation failure, add `--generator-note`. With `--history`, the checker inspects the most recent failed project generation across attempts. For example, run `python3 scripts/ios_run_status.py --pr 269 --history --generator-note`. It checks that curl reported a connection timeout and the step ended with exit 28 during that same attempt. The diagnostic prints a fixed message with the attempt number. It leaves the latest verdict unchanged. Missing logs, ambiguous timestamps or another exit code cannot establish a timeout.

For a failed Android staging or build, add `--android-download-note` to `--both-platforms`. The failure diagnostic reads the job log for an eligible failed step. It looks for a timestamped Maven Central HTTP 429 for the Robolectric SDK image or native runtime JAR within that step. A separate note identifies a later 429 for native runtime 1.0.18 after mirror verification in the same failed staging step. It prints fixed labels, omits raw log lines and keeps the failure status. Missing evidence does not rule out a download problem. This option neither establishes test coverage nor starts a retry.

For a passing Android job, the same flag checks for the staging helper’s timestamped mirror verification, unavailable mirror and rate-limit backoff messages during image staging. This describes recovery steps, without asserting which repository ultimately supplied a dependency. No marker means the route is unknown. Unavailable recovery details leave the verdict unchanged. Combine with `--android-counts` to share one log read, and add `--history` for results carried from the original attempt.

After a retry, use `python3 scripts/ios_run_status.py --pr 234 --history --both-platforms --android-download-note`. If the latest Android job is pending or successful, the checker also checks the most recent prior failed Android job in this run. It links that attempt separately when it has a staging or build diagnostic. A new failure takes priority. Only one failed job log is read for this option. Earlier evidence never changes the current result.

Use `python3 scripts/ios_run_status.py --pr 202 --both-platforms --require-fresh` when both platforms must have run again. This adds a timestamp check to each requested platform’s successful result. Each required stage must start and finish in sequence between job creation and completion, no later than the observation time. A carried result or unverifiable timing returns 2. If a platform failed, exit 1 takes priority. An active job still reports its progress. With `--history`, the newest verdict controls the exit code. No extra log access or automatic retries are needed.

Add `--parallel` when checking two or more PRs to run up to three independent checks at once. Reports and summary groups still follow the requested order. Each check verifies its own head and attempt before returning. A slow first PR can delay display of a later result. Omit this flag to make the requests sequentially.

The combined exit status is 1 if any run failed, otherwise 2 if any result could not be verified, otherwise 3 if any job is pending or running. It returns 0 only when all requested checks passed. Use distinct PR numbers. Reserve `--head` for a single PR or run.

To resume a specific set of reviews, pair each PR with its expected commit. Use a full lowercase SHA on every target. For example, these are the heads reviewed for #239 and #240.

```sh
python3 scripts/ios_run_status.py --parallel --history --timings --runner-note \
  --pr 239@6983d18c41e30ebfc674c6762d750cd66e7cac81 \
  --pr 240@c329654a3a2e9715026cc33160537956f13bace1
```

A changed PR is reported as unverified. Other PRs retain their own verdicts in the requested order. A batch mixing pinned and unpinned numbers, duplicate PR numbers or a separate `--head` with inline pins is rejected before contacting GitHub.

For a pull request, use `python3 scripts/ios_run_status.py --pr 184 --timings --counts`. This reads the PR head and matches the Native CI workflow for that exact commit and PR. Add `--head` to require a particular commit as well. The tool checks the association and attempt again before displaying the result. An absent, ambiguous or changing run returns 2. Check again once GitHub lists the job, or inspect a specific run by ID. The lookup only reads GitHub. It never retries a job.

From a checkout with GitHub CLI access, use the run ID from the Native CI URL, for example `python3 scripts/ios_run_status.py 52214190234 --head 3b10123261b589c62e6591238e7a003ed3d6456e`. The optional full commit SHA prevents a result for an older head from passing. This read-only check reports the latest iOS job for that run, including its own attempt, requested runner label, phase and job link. By default it reads job metadata only. Open the linked job for failure logs.

To recheck one required regression on a fresh simulator run, use the exact case identifier from `scripts/verify_ios_results.sh`.

~~~sh
python3 scripts/ios_run_status.py --pr 247 --require-case 'WellnessSampleTests/testChangingDayRequiresANewReadAndDistinguishesZero()'
~~~

Repeat the flag to check multiple distinct cases in one read per iOS job. For example, check both the expense preview and the day change in the same run.

~~~sh
python3 scripts/ios_run_status.py --pr 249 \
  --require-case 'ExpenseWalkthroughTests/testReadySampleCanCancelOpenAndDismissPreview()' \
  --require-case 'WellnessSampleTests/testChangingDayRequiresANewReadAndDistinguishesZero()'
~~~

Unknown, repeated or ambiguous identifiers stop the check before lookup. The checker prints the requested passes in argument order only after verifying the entire suite.

This implies `--counts` and requires a fresh iOS result. A successful result must match the current checked-in unit and UI case lists, bundle totals, simulator configuration and inventory step timestamps. An older suite, missing case, carried iOS result or ambiguous log returns 2, unless another platform failed. Pending jobs remain pending. The checker only prints a pass for a checked-in case. Use ordinary `--counts` for totals alone.

For explicit PR pins, add `--both-platforms --android-counts-at-head` to compare the Android job's required count with the test list at each commit. For example, #267 requires 38 and #268 requires 39. Extra passing tests may increase the total without changing the required count. This checks totals only. The Android job already checks each required test against the XML. Use `--history` for an Android result carried over from an earlier attempt. A mismatched count, an unavailable local commit or an unrecognized verifier leaves the result unverified. The checker reads local Git objects without executing historical code or fetching missing objects.

Use `--all-cases-at-head` to verify every required simulator case for each pinned commit. This checks the complete unit and UI lists in a fresh passing job against the manifest in local Git history. It also verifies the selected simulator, configuration and totals. A successful check prints **Full simulator inventory verified** and the commit. A pending run keeps its pending status. A carried iOS pass, a missing local manifest or a different case with the same totals leaves the run unverified.

For example, the following checks the 35 cases required by #265 and the 36 required by #266. It reads GitHub Actions without starting either job.

~~~sh
python3 scripts/ios_run_status.py --history --parallel --all-cases-at-head \
  --pr 265@cb9c982618ffe3a8945372b51dd9fd18d952eff3 \
  --pr 266@00f3f504eb7559d7fb454f79d52fb21e907637d9
~~~

To verify the same regression across PRs that added tests, pin each head and use `--cases-at-head`. For example, #256 added a same-day reopening case after #255.

~~~sh
python3 scripts/ios_run_status.py --history --cases-at-head \
  --pr 255@4ca91d9e55187fe96f31dbe1ddfab023574715b0 \
  --pr 256@5132207ac718c97edca696256b7b8ab4dfc641aa \
  --require-case 'WellnessSampleTests/testChangingDayRequiresANewReadAndDistinguishesZero()'
~~~

Each PR must pass its own complete suite, including the requested cases. Asking for the new reopening case leaves #255 unverified. A single PR can also use `--pr NUMBER --head SHA`. Git must support `--no-lazy-fetch` and have the pinned verifier blobs locally. The checker reads the case declarations as data, without fetching or running earlier scripts. Missing objects, unsupported declarations or cases outside the local bundle and name list prevent a verified pass. Use a checkout that recognizes all requested suites. The normal head and attempt checks still apply.

When both simulator execution and inventory fail, `--counts` also checks the latest attempt for a complete failure summary. It reports only required case identifiers from the local verification script. It requires a fresh execution, ordered gates, a verified simulator, no skips and a full match between individual results and bundle totals. A changed inventory, a missing log or conflicting evidence leaves case details unverified. A failed job still exits with status 1. No log lines or assertion messages are printed.

A UI runner startup failure can produce one XCTest failure before any UI case passes. The verifier recognizes both XCTest messages about loading Accessibility and waiting for the AX loaded notification. For older logs missing that marker, the checker requires one matching Health App UI runner diagnosis between the xcodebuild failure markers during the simulator test step. It reports a fixed diagnostic without printing the runner ID or the error text. It requires the entire expected unit suite to pass and all required UI cases to have no pass, in order, with no skipped tests. The checker still reports an unverified failure inventory and exits 1. No UI case is identified as a failed assertion. A timeout in a raw console line alone is insufficient.

Add `--counts` for a test breakdown after a successful run. For example, run `python3 scripts/ios_run_status.py 52224139040 --counts --head 0fa7ec6b7ed1659b8866946b2cd5191f5e84a34a`. Once all required stages pass with verifiable execution times, this option reads the corresponding iOS job log in memory and displays only unit, UI and total counts from the simulator verifier. It requires positive counts, matching totals and zero failures and skips. Missing, expired or ambiguous log evidence returns 2 even when the stage checks passed. If the latest iOS result predates the retry, add `--history`. The checker links the original job and reads its counts only when exactly one earlier successful execution matches the job interval and every required stage interval on the same run and head. Use `--require-fresh` to reject reused results before any log read. A running or failed attempt never borrows earlier results.

Use `--timings` with either view to see elapsed time since each iOS job was created, including while it waits. A queued job can already have a start timestamp. Read the job status to tell whether work has begun. The age includes waiting time and does not predict when a runner will be available. Completed jobs show creation to completion for that attempt.

When GitHub records the start of step 1 (`Set up job`), the same view shows the interval from job creation to setup and the time from setup through completion or the current observation. The first interval includes scheduling overhead. Only the runner annotation can confirm a failure to assign a runner. Jobs still waiting, attempts cancelled without steps and attempts with missing or inconsistent setup times keep the overall clock alone.

When all required steps have passed, `--timings` can also show GitHub checkout cleanup and job completion, plus Gradle and Java cleanup on Android. These optional times start after the required checks. A live summary times only the active step. The job remains pending until GitHub confirms completion.

The same option shows recorded durations for named iOS stages, including failed stages. With `--both-platforms` it also shows the latest paired Android job and stage durations, including Robolectric image staging separately from the Android build and tests. A retry can carry the other platform’s earlier success. The report omits stage durations outside the current job’s recorded time range, including those copied from a previous attempt. If the job has no creation time, older records can still show individual step durations. For a running stage, `elapsed` uses this machine’s UTC clock when the jobs response arrives. Missing, malformed, future or reversed times and skipped or duplicate stages are omitted. Stage durations exclude queue time and do not affect the exit code or trigger a retry.

Add `--history` to compare recorded attempts, for example `python3 scripts/ios_run_status.py 52217833576 --history --head d634dbaf10882368485aaee325f18c165172c91f`. The report orders attempts numerically and links each job. Check the last entry for the current result. A past failure remains visible after a successful retry. An older success cannot satisfy a newer attempt. This option reads up to 100 jobs from the same run. A truncated response, duplicate iOS jobs within one attempt, different commits or mismatched run identifiers make the result unverifiable.

Add `--prior-simulator-note` to `--history` to diagnose the most recent **earlier** iOS attempt that failed both simulator execution and inventory. For example, run `python3 scripts/ios_run_status.py --pr 281@a957742f61a7637df63422d3d0a7bdd42b5b1322 --history --prior-simulator-note --runner-note --all-cases-at-head`. The two notes distinguish an earlier XCTest failure from a later cancellation without a runner. Each diagnostic line for the older suite names its attempt. The command checks at most one additional simulator log. Missing or inconsistent evidence leaves that attempt unverified. The latest attempt still determines the result and exit code.

Before GitHub lists iOS, the helper links to **Validate shared contracts** for the same workflow, run and commit. A running prerequisite means iOS is still waiting. If the prerequisite passes but no iOS job is visible, check again later. The helper cannot verify the native result from the prerequisite alone. For skipped jobs it reports a failed prerequisite from the same attempt when available. Cancellation without recorded steps does not identify the cause. Inspect the job annotations before considering a retry.

| Exit | Meaning |
| --- | --- |
| 0 | The iOS job and every required build, simulator, inventory and packaging step passed. |
| 1 | The job finished unsuccessfully, was cancelled or was skipped, or its prerequisite failed before iOS appeared. |
| 2 | Access, the expected commit or the required steps could not be verified. |
| 3 | The job or its prerequisite is waiting or running. Check again later. |

To distinguish a runner shortage from a simulator failure across several PRs, run `python3 scripts/ios_run_status.py --pr 230 --pr 231 --parallel --history --runner-note --timings`. The summary groups confirmed assignment failures by current PR result. **Earlier iOS attempt without a hosted runner** refers only to the listed older attempt. **iOS hosted runner unavailable** means the current attempt ended before any steps ran. Each entry shows the requested runner and attempt. With valid timings, the duration covers job creation through cancellation, excluding any subsequent retry.

Use `python3 scripts/ios_run_status.py --pr 237 --history --runner-note --timings` to check for GitHub’s macOS arm64 capacity notice. With both options enabled, the checker reads one page of annotations for the latest macos-15 job if it has a verified setup interval. The notice appears beside the observed time before setup, including in multi-PR summaries. The notice alone cannot explain a delay or cancellation. A carried result gets no new duration. Missing or incomplete setup timestamps leave only the job total. A missing notice or unavailable annotations leave the verdict unchanged.

If iOS was cancelled before any steps ran, add `--runner-note`. With `--history`, this checks the most recent such cancellation even if a later attempt is running. For example, run `python3 scripts/ios_run_status.py 52231738650 --history --runner-note --head 055ab4b847150ad40c1865879e81f231880e7c0e`. The checker reads at most one page of annotations for the matching job. It reports a hosted runner assignment failure only for the specific GitHub failure message. A general capacity notice or missing evidence leaves the cause unverified. The checker prints no annotation text, keeps the latest attempt’s exit status and never schedules a retry.

To compare setup across PRs, run `python3 scripts/ios_run_status.py --pr 276 --pr 279 --parallel --history --timings --runner-note`. The summary shows elapsed time from creation of the first iOS job to the start of **Set up job**. For a second attempt after a confirmed assignment failure, this includes the first job, the gap between attempts and the time before setup on the retry. It is elapsed time, not a measurement of runner capacity. The comparison omits jobs without a verified setup time, later attempts, overlapping attempts and retries without a confirmed unassigned first job. The check is read-only.

Draft PRs start on `macos-15-intel` after repeated Apple silicon assignment failures on #274–277. Ready PRs start on `macos-15` (Apple silicon). The second PR attempt switches queues. Any subsequent PR attempt uses Intel. Pushes to `main` always use Apple silicon. Earlier runs keep their original workflow. Check the runner label in the job log when investigating a failure. Both run the same tests and build the unsigned iPhoneOS Release app. A local simulator result cannot replace a missing GitHub check.

To check whether a single cancelled job qualifies for a retry, run `python3 scripts/retry_unassigned_ios.py --pr NUMBER --head FULL_COMMIT` from this checkout. This defaults to a read-only check. Adding `--retry` requests one rerun of that iOS job through the authenticated GitHub CLI. The script has no scheduler and the CI token permissions are unchanged.

Only a completed first PR attempt from this repository qualifies. Contracts and Android must have passed. The iOS job must request exactly one of the two supported macOS labels, with no assigned runner, no steps and the specific hosted assignment failure annotation. A capacity notice alone never qualifies. The script checks the open head and attempt again before sending a request. Exit 0 means eligible in dry run mode or request accepted in retry mode. Exit 3 means no confirmed candidate, 2 means verification failed and 1 means acceptance is unknown. Check the actual new attempt with `ios_run_status.py` before taking further action. An accepted request supplies no test evidence.

For a read-only check of several commits, use the same full, lowercase SHA pins as the status report.

```sh
python3 scripts/retry_unassigned_ios.py --pr "274@$HEAD_274" --pr "275@$HEAD_275"
```

Replace the variables with the expected commit for each PR. The command checks each distinct PR once, in order. It reports eligibility separately for each pin and continues after a failed read. Exit 2 means at least one pin could not be verified. Otherwise exit 0 means at least one job qualifies and exit 3 means none qualifies. Multiple PRs cannot be combined with `--retry` or `--head`. Use a separate, single-PR command for a retry. It verifies the current head and runner evidence again.

The simulator build and test steps share a scheme, destination and derived data directory. Allow up to 20 minutes for `build-for-testing` to compile the app and both test bundles. A build failure skips test execution and result verification. The `test-without-building` step has 60 minutes, including UI launches on slower Intel runners. If execution fails, inspect the simulator result summary for the failing cases. An interrupted run may leave an incomplete result bundle. Both steps must pass before package checks.

**BUILT — Native CI.** Both debug apps must include the shared `expense-review-samples.json` exactly. The unsigned Android release APK, all modules in the unsigned Android App Bundle and the unsigned iOS device Release app must omit it. CI checks that each release contains an application before inspecting its resources. The separate iPhone simulator test step still requires an available simulator and passing tests.

`Web CI` (`web-ci.yml`) runs on the same triggers with one job (`web-gates`) covering forbidden patterns, frozen installation, dependency audit, the TypeScript/Python comparison, production build, the full browser suite in Chromium and the same suite in WebKit using the iPhone 13 profile. The clinical review test checks keyboard behavior on an isolated page first. When Tab moves directly between text fields, the test confirms that Alt+Tab reaches a button before using it for navigation. The portal must focus the next-actions group, then reach the expected button or link with one keystroke. No test directly focuses those targets.

`Native CI` runs on pull requests and pushes to `main`: **contracts** job (JSON syntax, portal schema and fixture validation, whitespace, forbidden patterns, domain tests, simulator resolver tests) → **android** and **ios** jobs (both `needs: contracts`). Merge gate used so far: all three green.

### Android release packages

From the repository root with the Android SDK and JDK configured, build both unsigned outputs and verify the final archives locally.

```bash
(cd apps/android && ./gradlew --no-daemon assembleRelease bundleRelease)
python3 scripts/android_release_packages.py \
  apps/android/app/build/outputs/apk/release/app-release-unsigned.apk \
  apps/android/app/build/outputs/bundle/release/app-release.aab
python3 -m unittest discover -s scripts -p 'test_android_release_packages.py'
```

The check looks for a nonempty application manifest and executable code in each archive, plus the bundle configuration in the AAB. It checks every module for the debug catalog by filename and for identical copies under a different name. It also streams decompressed entries through the same case ID check as iOS. A single known literal case ID in UTF-8 or either UTF-16 byte order blocks the release, even in DEX code or a renamed resource. No archive contents are written to disk or posted to CI logs. See [compressed resources](#compressed-resources) for the nested checks. Inspect transformed IDs and Play-generated split packages separately.

### iOS release resources

Set `IOS_APP` to the built `HealthApp.app` directory, including the app inside a local distribution archive when checking the signed build. Run these commands from the repository root.

```bash
python3 scripts/ios_release_resources.py "$IOS_APP"
python3 -m unittest discover -s scripts -p 'test_ios_release_resources.py'
```

The check requires a nonempty Info.plist and executable. It walks nested resources, including extensions and localized bundles, and rejects the debug catalog name in any letter case or a byte-identical file under another name. The checker scans every regular file, including executables, for any current sample case ID in UTF-8 or either UTF-16 byte order. This catches reformatted JSON, individual cases and identifiers split across reads. It also rejects an invalid reference catalog, unreadable files or directories, symbolic links and special files. The current app uses regular files and directories only. Verify any new packaging requirements before accepting a layout change. No resource contents or paths appear in the result. See [compressed resources](#compressed-resources) for the nested checks. Inspect transformed copies whose case IDs were removed, escaped or changed separately. Check metadata, entitlements and signatures separately.

### Debug wellness walkthrough

The iOS app, Android APK and App Bundle checks also reject the debug title `健康データの読み取り（見本）` and the iOS identifiers `wellness-sample-entry` and `wellness-sample-period`. These checks cover the executable, other ordinary files and the compressed resources described below. They recognize literal UTF-8, UTF-16LE and UTF-16BE strings. A normal health status screen may still appear. When the debug screens change, update the markers in `scripts/release_samples.py` and the native package tests together. Inspect translated, split or otherwise transformed strings separately.

### Compressed resources

Both native checks recognize ZIP and gzip headers at the start of an individual resource, even after renaming. They inspect the expanded bytes for the same literal case IDs and wellness markers and check ZIP member names for the debug catalog. ZIP members must be stored or deflated and unencrypted. The checks read in memory without extracting files to disk.

Each app, APK or App Bundle gets a separate budget of 64 MiB across nested containers and expanded content, 4,096 ZIP entries and three compression layers. The outer APK or App Bundle does not use a layer. A damaged recognized archive, unsupported ZIP member or exceeded limit stops verification. Inspect the resource locally before changing the limits. Review other formats, embedded archives with leading data, archive metadata and transformed identifiers separately.

### Release metadata

Use the packaged app with the same paths as Native CI. From the repository root, run the following with the Android SDK command-line tools on PATH, `IOS_APP` pointing to the unsigned iPhoneOS Release app and `IOS_SIM_APP` pointing to the Debug simulator app.

```bash
set -o pipefail
apkanalyzer manifest print apps/android/app/build/outputs/apk/release/app-release-unsigned.apk |
  python3 scripts/release_metadata.py android
python3 scripts/release_metadata.py ios-simulator < "$IOS_SIM_APP/Info.plist"
python3 scripts/release_metadata.py ios < "$IOS_APP/Info.plist"
python3 -m unittest discover -s scripts -p 'test_release_metadata.py'
```

The two iOS checks require distinct platforms. Each checks the shared orientation list and any [platform and device overrides](https://developer.apple.com/documentation/bundleresources/managing-your-app-s-information-property-list). Shared and tablet lists need all four directions. Phone overrides may omit upside-down portrait. The UI tests still check whether the window actually rotates.

Compare the packaged version and build with the [release checklist](release-checklist.md). When preparing a version change, update both native projects, the stack and checklist, and the expected values in `scripts/release_metadata.py` with its fixtures. The check reads the OS requirements from the built artifacts, including Android's merged `uses-sdk` element. Missing fields fail the check.

Inspect the merged Android manifest for backup, debugging and permission changes, including permissions added by dependencies. The iOS check reads the built plist, including binary plists. It verifies that Xcode generated a launch screen dictionary, retained iPhone and iPad support, and declared all four orientations for iPad. No check prints the manifest or plist. If a check fails, inspect the local artifact and trace the declaration to its source before changing the baseline. No signing credentials or patient data are needed.

## 4. Forbidden-pattern gates

`scripts/check-forbidden-patterns.py` scans tracked files and fails on:

- the Expo public-env prefix, PEM private-key headers, obvious secret assignments and token prefixes (all files)
- HealthKit, CoreNFC, LocalAuthentication, Security/Keychain, Health Connect, BiometricPrompt, Android Keystore, Android NFC, iOS/Android document/photo pickers, AWS/GCP/Firebase storage SDKs, hardcoded object-storage URLs — **outside** `apps/ios/HealthApp/Core/` and `apps/android/.../platform/`
- `NotConfigured*` / `Unavailable*` / `InMemory*` constructors outside the CompositionRoot files (unit tests exempt)

Web: `scripts/check-web-patterns.py` (see [threat-model §3](security/threat-model.md) item 11) fails on browser storage, `document.cookie`, XSS sinks, third-party script tags, secret-like `NEXT_PUBLIC_` names, token-like strings, credentialed database URLs, public blob access or hardcoded storage hosts, auth/db/storage/email SDK imports outside `apps/web/src/core/`, stub constructors outside the composition root, committed `.env*`, unpinned/git dependencies, install lifecycle scripts and a missing lockfile; tests (`*.test.*`, `__tests__`, `e2e`) are exempt from source rules. Gaps: all checks are regex based tripwires; they do not replace review.

## 5. How to add a feature behind the CompositionRoot

1. Confirm the SPEC.md row is **Owner-approved**; Identity-related work is **Blocked**.
2. Write/extend the spec and data classification first (new sensitive field → classification review + `docs/security.md` update).
3. Define or extend the adapter **interface** in `Core/PlatformAdapters.swift` and `platform/PlatformAdapters.kt` (and the web `core/` once it exists). Expose status via `CapabilityStatus`; return `CapabilityError` / `CapabilityOutcome` instead of throwing past the boundary.
4. Add `NotConfigured` and `Unavailable` implementations in `StubAdapters` and keep them fail-closed.
5. Add the field to `AppDependencies` and construct it **only** in `CompositionRoot`.
6. Consume it from the feature layer via dependencies; never import kits, pickers or SDKs there.
7. Add unit tests (not-configured, unavailable, and for real adapters: denied and ready) on both platforms, mirroring `PlatformAdapterTest.kt` / `HealthAppTests.swift`.
8. Real adapters (kit access) live only in adapter paths, behind a feature flag defaulting off, and need CoE review before the flag flips.
9. Update contracts + synthetic fixtures if the wire shape changes; update the baseline doc and `CONTEXT.md`.

## 6. Fixtures and data

Synthetic only (`SYNTH-` ids, `Fixture …` labels). Never paste real documents, identifiers, or screenshots into the repo, PRs, or issues ([ADR-0007](adr/0007-synthetic-fixtures-only.md)).

## 7. PR workflow

- Branch from `main`, small PRs, descriptive titles; draft until CI is green.
- Required: CI green (contracts, Android, iOS), no secrets, data-classification note for new fields, statement on whether a new native permission is introduced, dependency review.
- Standards review by Chief of Engineering; product ownership by the Health App bot; owner approves specs.
- Do not merge or close PRs unless instructed; Dependabot PRs are handled separately.
- After meaningful work, add a dated entry to `docs/CONTEXT.md`.

## 8. Docs conventions

Mark every statement **BUILT / STUB / PLANNED / BLOCKED**. Mermaid diagrams must render on GitHub; validate with `npx @mermaid-js/mermaid-cli` when changed. Never invent endpoints, scopes, client IDs, or vendors.
