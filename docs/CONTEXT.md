# Agent context (living)

**Purpose:** Single source of truth so any agent (or human) can pick up this repo without chat history.

**Rule (SunVeda, all projects):** Update this file **at least once per active workday** while the project is the focus, and **immediately** on any major direction change (scope, stack, blockers, live URL, merge policy). Prefer a short dated entry at the top of Status over rewriting the whole file.

Do not put secrets here. Env var *names* and where they live are fine. Never log My Number, health payloads, or credentials.

---

## What this product is

**My Number Health & Wellness Portal** — native mobile monorepo (iOS SwiftUI + Android Kotlin/Compose) for Japan My Number–related health & wellness flows. Platforms (web, iOS, Android) share contracts, not UI.

Repo: https://github.com/sunveda/health-app

**Start here for tech:** [STACK.md](STACK.md) (one-screen stack). **Spec index:** [SPEC.md](SPEC.md).

## Owner / bots

- Product owner: Sarveshwar Singh (SunVeda)
- Specialist bot: **Health App**
- Standards: **Chief of Engineering**
- Coordination: **Chief of Staff**

## Stack (locked / scaffold)

- `apps/ios` — SwiftUI; Core adapters via composition root (NotConfigured for HealthKit, Keychain, biometrics, NFC, etc.)
- `apps/android` — Kotlin + Jetpack Compose; platform adapters via composition root (NotConfigured for Health Connect, Keystore, BiometricPrompt, NFC, etc.)
- `packages/contracts` — JSON Schemas; `packages/domain` — synthetic medical-expense eligibility fixtures
- `apps/web` — Next.js portal with a synthetic S9 expense walkthrough. Hosting on hold ([ADR-0013](adr/0013-hosting-hold.md))
- Docs: architecture, security, privacy, wellness/clinical baselines, release checklist, **STACK**, **SPEC**
- **Identity (My Number IdP):** deliberately **not wired** — blocked pending official provider docs, registration, compliance, threat-model review
- Full version matrix: [STACK.md](STACK.md)

## Current status (2026-12-31)

- After [#287](https://github.com/sunveda/health-app/pull/287), the CI-only [Android staging fallback](development.md) makes the verified runtime version exclusive to the temporary repository. The run report flags a subsequent 429 for that JAR during staging. A disposable Gradle check reproduces the remote metadata conflict without an Android SDK.

- After [#286](https://github.com/sunveda/health-app/pull/286), the [Settings purpose review](privacy-baseline.md#review-the-japanese-purpose-list-offline) covers all six native registry IDs. Draft copy only. The consent store remains unconfigured.

- After [#285](https://github.com/sunveda/health-app/pull/285), the [Japanese Settings copy review](identity-provider-evidence.md#review-the-proposed-settings-copy-offline) covers unavailable identity, interrupted attempts, app accounts and sign-out. S6 stays blocked. No provider or sign-in code runs.

- After [#284](https://github.com/sunveda/health-app/pull/284), the [offline receipt exercise](expense-preview.md#repeat-an-unavailable-lookup) can repeat a simulated outage without consuming the next reply. Pausing clears the one-use choice. S9 remains a draft.

- After [#283](https://github.com/sunveda/health-app/pull/283), use `--history --prior-simulator-note` to inspect an earlier failed iOS suite during a retry. [#281](https://github.com/sunveda/health-app/pull/281) had an accessibility startup failure followed by a separate runner assignment cancellation.

- [#281’s first simulator run](https://github.com/sunveda/health-app/actions/runs/52781461967/job/163371419081) timed out waiting for an accessibility notification before UI cases ran. The local and CI summaries now recognize both XCTest startup messages. The [run checker](development.md) preserves the failed status and leaves the inventory unverified.

- After [#281](https://github.com/sunveda/health-app/pull/281), readers can clear a [paused receipt exercise](expense-preview.md#resume-the-receipt-exercise) without reopening its details. The confirmation concerns only the in-memory sample.

- After [#280](https://github.com/sunveda/health-app/pull/280), the [offline receipt example](expense-preview.md#resume-the-receipt-exercise) lets a reader hide the sample with a button or Escape. Resuming a confirmation requires fresh review. No real sends or persistence.

- After [#279](https://github.com/sunveda/health-app/pull/279), [iOS history](development.md#check-a-hosted-ios-run) compares first-attempt setup with recovery from an unassigned runner. The elapsed time includes any gap before a retry. It does not determine the test verdict.

- After [#278](https://github.com/sunveda/health-app/pull/278), [Native CI](development.md#check-a-hosted-ios-run) requests Intel first on draft PRs. The first iOS attempts for #274–277 each expired without a runner. The draft job still needs to pass every iOS gate.

## 2026-12-30

- After [#277](https://github.com/sunveda/health-app/pull/277), [iOS runner checks](development.md) accept several pinned PRs in a read-only pass. A retry still requires a single explicit target.

- After [#276](https://github.com/sunveda/health-app/pull/276), the [offline receipt exercise](expense-preview.md#try-the-japanese-receipt-screens-offline) keeps a send unresolved when only the request or calculation rules differ. S9 remains a draft. All receipts are synthetic.

- After [#275](https://github.com/sunveda/health-app/pull/275), the [web expense review](web-screens.md) compares original and edited synthetic totals and each changed line’s contribution, including provisional and unchanged amounts.
- After [#274](https://github.com/sunveda/health-app/pull/274), the [web expense sample](web-screens.md) supports resetting all changes in place. Confirmation restores the original lines and clears acknowledgement. Cancel keeps the review intact.
- After [#273](https://github.com/sunveda/health-app/pull/273), the web expense example can [recover removed sample lines](web-screens.md) individually in their original order. Undo still recovers the most recently removed line with its edits.
- After [#272](https://github.com/sunveda/health-app/pull/272), the synthetic expense comparison can restore an edited line to its original values. Other edits stay in place and the preview requires a fresh acknowledgement.
- After [#271](https://github.com/sunveda/health-app/pull/271), the [S15 checker](development.md#check-a-hosted-ios-run) can distinguish a verified XcodeGen connection timeout from simulator failures across retries. Use `--generator-note --history`.

- After [#270](https://github.com/sunveda/health-app/pull/270), the [iOS generator installer](development.md#ios-macos) can recover from [the download timeout on #269](https://github.com/sunveda/health-app/actions/runs/52753349052/job/163284153901) by fetching the same pinned archive once via GitHub’s release API.

- After [#269](https://github.com/sunveda/health-app/pull/269), the [web expense example](web-screens.md) shows applied edits, additions and removals against the original synthetic lines, including edits that leave the total unchanged. No history is stored.

- After [#268](https://github.com/sunveda/health-app/pull/268), the [S15 mobile checker](development.md#check-a-hosted-ios-run) can compare the Android required count with each pinned commit's manifest. The required count moved from 38 to 39. Android job summaries provide totals only. No device or permission behavior changed.

- After [#267](https://github.com/sunveda/health-app/pull/267), [S15 Android checks](development.md#android) require 39 debug cases. Declining simulated heart rate access on November 3 must preserve the existing steps grant and date. The previous reading remains hidden until a new steps read. Only synthetic samples are involved.

- After [#266](https://github.com/sunveda/health-app/pull/266), the [S15 checker](development.md#check-a-hosted-ios-run) can verify every required iOS case at each pinned commit with `--all-cases-at-head`. The test list grew from 35 to 36 cases. A passing total alone cannot verify the individual tests.

- After [#265](https://github.com/sunveda/health-app/pull/265), [S15 iOS checks](development.md#ios-macos) cover heart rate retries with sharing withheld and with no records. Both scenarios must keep the previous synthetic pulse hidden and show the same empty result. The suite requires 19 unit and 17 UI cases.

- After [#264](https://github.com/sunveda/health-app/pull/264), [local iOS checks](development.md) also identify the known XCTest Accessibility startup timeout on the failed-build path. The summary and test tree can supply the diagnosis independently. The original build status is preserved.

- After [#263](https://github.com/sunveda/health-app/pull/263), the [S15 checker](development.md#check-a-hosted-ios-run) identifies the structured XCTest Accessibility startup timeout observed on [#260 attempt 2](https://github.com/sunveda/health-app/actions/runs/52733989543/job/163218887035). That job passed 19 unit tests and verified no UI passes. The job remains failed.

- After [#262](https://github.com/sunveda/health-app/pull/262), the [S15 mobile checker](development.md#check-a-hosted-ios-run) rechecks a newly queued iOS retry once if the matching Android entry is missing. This occurred on [#261](https://github.com/sunveda/health-app/pull/261). Android passed all 38 required cases on [#262](https://github.com/sunveda/health-app/actions/runs/52737567935/job/163222594768).

- After [#261](https://github.com/sunveda/health-app/pull/261), [S15 Android checks](development.md#android) require 38 debug cases. Interrupting a synthetic heart rate read keeps steps available on the same day. Restoring access requires a new read before the value returns.

- After [#260](https://github.com/sunveda/health-app/pull/260), [S15 timings](development.md) distinguish GitHub cleanup from completed native checks. [#257 iOS](https://github.com/sunveda/health-app/actions/runs/52727794520/job/163197953040) passed 34 tests and spent 47 seconds in the final GitHub step.

- After [#259](https://github.com/sunveda/health-app/pull/259), [S15 iOS checks](development.md) cover separate reads for two metrics on November 3. They use synthetic values only. [#259 Android](https://github.com/sunveda/health-app/actions/runs/52731557737/job/163202312918) passed all 37 required tests.

- After [#258](https://github.com/sunveda/health-app/pull/258), [S15 Android tests](development.md) check system Back from a synthetic expense preview and from an acknowledged review. They require a fresh confirmation and preserve the year filter. [#258 Android](https://github.com/sunveda/health-app/actions/runs/52729292963/job/163194636935) passed all 36 cases and release package checks.

- After [#257](https://github.com/sunveda/health-app/pull/257), [S15 Android checks](development.md) require a fresh read when switching metrics on the same sample day, including after closing the purpose dialog. [#256 iOS](https://github.com/sunveda/health-app/actions/runs/52725236624/job/163180987714) passed 19 unit and 15 UI tests including same-day reopening, and both package checks.

- After [#256](https://github.com/sunveda/health-app/pull/256), the [S15 run checker](development.md) can verify shared iOS regressions across explicitly pinned PRs with different suites. Use `--cases-at-head` for the 33-case and 34-case suites. The default still requires the whole current suite. The new reopening check passed locally on #256 with all 19 unit and 15 UI cases. Hosted results must be checked separately.

- After [#255](https://github.com/sunveda/health-app/pull/255), [S15 iOS checks](development.md) require a fresh read when reopening the same synthetic day, including after an empty refresh, dismissal and retry. [#255 Android](https://github.com/sunveda/health-app/actions/runs/52723060122/job/163173604121) passed all 35 required cases.

- After [#254](https://github.com/sunveda/health-app/pull/254), [S15 Android checks](development.md) cover Back and tab changes during a synthetic wellness read. [#254 Android](https://github.com/sunveda/health-app/actions/runs/52721227195/job/163167453812) passed 33 required cases, including both expense confirmation checks.

- After [#253](https://github.com/sunveda/health-app/pull/253), [S15 Android checks](development.md) cover fresh expense confirmation after a tab change and across two synthetic years with equal totals. [#250](https://github.com/sunveda/health-app/actions/runs/52714555943/job/163157327905) passed all 31 original Android cases on retry.

- After [#252](https://github.com/sunveda/health-app/pull/252), a single [S15 hosted simulator check](development.md#check-a-hosted-ios-run) can verify several named regressions in the same fresh inventory, including the expense and wellness cases.

- After [#251](https://github.com/sunveda/health-app/pull/251), the [S15 staging check](development.md) can recover from a rate limit on the pinned Robolectric native runtime. [#250](https://github.com/sunveda/health-app/actions/runs/52714555943/job/163144990592) exhausted all four attempts before tests started.

- After [#250](https://github.com/sunveda/health-app/pull/250), the [S15 browser check](web-screens.md) follows every keyboard link in the header at 320 pixels with double text size on each portal screen.

- After [#249](https://github.com/sunveda/health-app/pull/249), [S15 iOS checks](development.md#ios-macos) cover returning to a synthetic expense review from Settings after acknowledgement and during preview. The same sample requires fresh confirmation.

- After [#248](https://github.com/sunveda/health-app/pull/248), [S15 regression checks](development.md#check-a-hosted-ios-run) can require a named test on a fresh hosted simulator run. [#247](https://github.com/sunveda/health-app/actions/runs/52708965345/job/163126352316) passed the day-change test and all 33 required cases.

- After [#247](https://github.com/sunveda/health-app/pull/247), the [S15 run checker](development.md#check-a-hosted-ios-run) can identify required simulator cases without a pass on a verified failed inventory. On [#245](https://github.com/sunveda/health-app/actions/runs/52706194155/job/163117234511) it reports the day-change test, 32 passes and one failure.

- [#245’s iOS run](https://github.com/sunveda/health-app/actions/runs/52706194155/job/163117234511) missed the November 2 choice after returning from a sample. After [#246](https://github.com/sunveda/health-app/pull/246), the wellness tests wait for the sample list before choosing a date. The empty and zero checks are unchanged.

- After [#245](https://github.com/sunveda/health-app/pull/245), the [S15 navigation tests](development.md) check ten disabled service labels and values in Settings on both platforms. They use the existing synthetic builds and request no permissions.

- After [#244](https://github.com/sunveda/health-app/pull/244), [S15 counts](development.md#check-a-hosted-ios-run) require timestamped output within each platform’s inventory step. Carried results use the original step. [#243](https://github.com/sunveda/health-app/actions/runs/52702174604) passed 19 iOS unit, 14 UI and 31 Android tests.

- After [#243](https://github.com/sunveda/health-app/pull/243), [S15 mobile status](development.md#check-a-hosted-ios-run) can report successful Robolectric staging after a mirror check or retry. Carried jobs require the original execution for this evidence.

- After [#242](https://github.com/sunveda/health-app/pull/242), the [S15 runner check](development.md#check-a-hosted-ios-run) can request a single iOS rerun after a verified assignment failure. It defaults to read-only. [#240](https://github.com/sunveda/health-app/actions/runs/52695020222) and [#241](https://github.com/sunveda/health-app/actions/runs/52697364189) passed both platforms on attempt two.

- After [#241](https://github.com/sunveda/health-app/pull/241) exhausted staging retries for an API 35 HTTP 429, [Android CI](development.md) can now check one mirror against a pinned digest. All build, inventory and release checks remain required. Hosted validation pending.

- After [#240](https://github.com/sunveda/health-app/pull/240), the [S15 checker](development.md#check-a-hosted-ios-run) accepts a separate expected commit per PR in one read-only check. [#239](https://github.com/sunveda/health-app/actions/runs/52691394045/job/163075839210) and [#240](https://github.com/sunveda/health-app/actions/runs/52695020222/job/163087639781) both needed iOS retries after GitHub failed to assign a runner before setup.

- After [#239](https://github.com/sunveda/health-app/pull/239), [native QA](development.md) checks preview eligibility and contributing lines for all 11 packaged synthetic cases on both platforms. The [#239 iOS retry](https://github.com/sunveda/health-app/actions/runs/52691394045/job/163075839210) followed a hosted runner assignment failure before any steps ran. Local simulator tests and unsigned builds passed at that head.

- After [#238](https://github.com/sunveda/health-app/pull/238), [web QA](web-screens.md) covers returning to a cached expense example with an open edit, a pending undo or a preview. The [#238 native run](https://github.com/sunveda/health-app/actions/runs/52687583389) passed 32 iOS and 30 Android tests.

- After [#237](https://github.com/sunveda/health-app/pull/237), the [S15 run checker](development.md#check-a-hosted-ios-run) distinguishes macOS capacity notices from confirmed runner assignment failures. The first #237 run passed all 32 iOS and 30 Android tests. Of 22m 06s for iOS, 5m 09s elapsed before setup.

- After [#236](https://github.com/sunveda/health-app/pull/236), [S15 checks](development.md#3-ci-jobs) use pinned Node 24 actions for Native CI and Web CI. The app still uses JDK 17 and Node 22. Checkout credentials are not retained.

- After [#235](https://github.com/sunveda/health-app/pull/235), the [S15 mobile checker](development.md#check-a-hosted-ios-run) can select recent open requests and withhold results if their heads or membership change. No change to CI triggers or platform permissions.

- After [#234](https://github.com/sunveda/health-app/pull/234), the [S15 mobile checker](development.md#check-a-hosted-ios-run) can retain Android image download evidence while a retry is pending or successful. The latest attempt still determines the verdict.

- After [#233](https://github.com/sunveda/health-app/pull/233), the [S22 portal check](web-screens.md) also covers keyboard navigation between tabs and from Home into the expense sample. The destination receives focus without changing the synthetic workflow.

- After [#232](https://github.com/sunveda/health-app/pull/232), the [S22 portal check](web-screens.md) exercises the skip link on all five synthetic pages. The main region receives keyboard focus without adding a regular tab stop.

- After [#231](https://github.com/sunveda/health-app/pull/231), the [S15 mobile summary](development.md#check-a-hosted-ios-run) separates verified hosted runner cancellations from later iOS retry results. CI scheduling is unchanged.

- After [#230](https://github.com/sunveda/health-app/pull/230), the [offline S9 exercise](expense-preview.md#correct-the-sample-without-changing-the-total) distinguishes two versions of a bill with the same net amount. No app export, storage or transmission.

- After [#229](https://github.com/sunveda/health-app/pull/229), the [S22 screen check](web-screens.md) covers all four tabs and the synthetic clinical sample. Nested documents now use the existing portal response policy. No new capabilities or uploads.

- After [#228](https://github.com/sunveda/health-app/pull/228), the [offline S7 exercise](wellness-baseline.md) rehearses two replies in either order. An older reply cannot end a pending read or overwrite a later result. No device reads or uploads.

- After [#227](https://github.com/sunveda/health-app/pull/227), the [S15 mobile report](development.md#check-a-hosted-ios-run) distinguishes known final steps after all platform gates pass. The job still needs a terminal result.

- After [#226](https://github.com/sunveda/health-app/pull/226), the [S15 mobile summary](development.md#check-a-hosted-ios-run) identifies failed stages alongside pending checks. Only rechecked current attempts contribute, with no extra log reads.

- After [#225](https://github.com/sunveda/health-app/pull/225), reviewers can [restart the S8 exercise](clinical-baseline.md#start-a-fresh-transfer-example) from any visible state. Each example isolates its sample permission, pending replies, cleanup and count. No real upload or session changes.

- After [#224](https://github.com/sunveda/health-app/pull/224), the [offline S8 exercise](clinical-baseline.md#rehearse-a-status-check-timeout) distinguishes a timed-out status check from a failed transfer or deletion. No device, file or service access.

- After [#223](https://github.com/sunveda/health-app/pull/223), the [S15 mobile check](development.md#check-a-hosted-ios-run) can show separate iOS and Android waits for the same PR. The command stays read-only and preserves the combined verdict.

- After [#222](https://github.com/sunveda/health-app/pull/222), reviewers can restart the [S7 offline exercise](wellness-baseline.md#try-the-japanese-purpose-explanations) from the active or paused screen. Reset clears sample permissions, dates and pending replies without a device read.

- After [#221](https://github.com/sunveda/health-app/pull/221), the [S7 offline purpose exercise](wellness-baseline.md#try-the-japanese-purpose-explanations) can simulate Android read access gained or lost while paused. Neither change starts a read. Device adapters remain off.

- After [#220](https://github.com/sunveda/health-app/pull/220), [S15 timings](development.md#check-a-hosted-ios-run) distinguish Android staging from the build and exclude out-of-window step times on both platforms. Carried jobs retain their result and original count evidence.

- After [#219](https://github.com/sunveda/health-app/pull/219), [S15 mobile status](development.md#check-a-hosted-ios-run) can identify a Maven Central rate limit during a failed Android staging or build step. Opt in with `--android-download-note`. No log text is printed.

- [#218 Android](https://github.com/sunveda/health-app/actions/runs/52642617100/job/162908097308) stopped on a Maven Central 429 for Robolectric's native runtime before tests ran. [S15 staging](development.md) now includes this JAR in the bounded download retry step. No test reruns or skipped gates.

- After [#217](https://github.com/sunveda/health-app/pull/217), the [S8 offline transfer exercise](clinical-baseline.md#rehearse-a-delayed-cleanup-result) discards a delayed cleanup reply after a newer check or session change. No upload or storage service.

- After [#216](https://github.com/sunveda/health-app/pull/216), [S15 multi-PR checks](development.md#check-a-hosted-ios-run) distinguish time in the active iOS stage from time waiting for a runner.

- After [#215](https://github.com/sunveda/health-app/pull/215), the [S7 offline exercise](wellness-baseline.md#try-the-japanese-purpose-explanations) lets reviewers cancel a pending read and deliver its late reply without changing grants or replacing a newer result.

- After [#214](https://github.com/sunveda/health-app/pull/214), the [S9 receipt exercise](expense-preview.md#try-the-japanese-receipt-screens-offline) keeps a mismatched year or desk unresolved and permits only another lookup.

- After [#213](https://github.com/sunveda/health-app/pull/213), [S15 queue checks](development.md#check-a-hosted-ios-run) show the current attempt, requested macOS label and verified job age together for each waiting PR with `--timings`.

- After [#212](https://github.com/sunveda/health-app/pull/212), the [S7 offline exercise](wellness-baseline.md#try-the-japanese-purpose-explanations) rehearses a timed-out read and an explicit retry without changing access.

- After [#211](https://github.com/sunveda/health-app/pull/211), the [S8 offline transfer exercise](clinical-baseline.md#check-cleanup-without-repeating-removal) distinguishes missed cleanup from a lost success reply through a read-only check. No device files, credentials or services.

- After [#210](https://github.com/sunveda/health-app/pull/210), the [mobile CI checker](development.md#check-a-hosted-ios-run) traces reused simulator results to their original job with `--counts --history`. Ambiguous evidence withholds counts. The native workflows are unchanged.

- After [#209](https://github.com/sunveda/health-app/pull/209), the [S7 offline exercise](wellness-baseline.md) lets reviewers revoke one pending Android read and restore access before delivery. The obsolete result stays hidden. No device access.

- After [#208](https://github.com/sunveda/health-app/pull/208), the [S9 offline storyboard](expense-preview.md#compare-a-retry-with-the-previous-attempt) distinguishes a changed year, lines or desk during a reviewed retry. No real destination or native integration.

- After [#207](https://github.com/sunveda/health-app/pull/207), the [mobile CI checker](development.md#check-a-hosted-ios-run) can verify Android debug totals and link the original execution when an iOS retry carries the Android result. Add `--both-platforms --history --android-counts`.

- After [#206](https://github.com/sunveda/health-app/pull/206), the [S8 offline exercise](clinical-baseline.md#delay-a-transfer-status-reply) lets reviewers deliver a late completion lookup. A newer action, expiry or session change prevents it from revealing a receipt. Fictional data only.

## Current status (2026-12-28)

- After [#205](https://github.com/sunveda/health-app/pull/205), the [mobile CI summary](development.md#check-a-hosted-ios-run) shows which checks are still running when the other platform has failed or cannot be verified. The failure still takes priority.

- After [#204](https://github.com/sunveda/health-app/pull/204), the [S9 receipt exercise](expense-preview.md#change-the-practice-year) uses two synthetic years with the same total. Changing the year requires another review. No files or requests leave the page.

- After [#203](https://github.com/sunveda/health-app/pull/203), the [mobile CI checker](development.md#check-a-hosted-ios-run) flags results that predate their retry. Use `--require-fresh` to require execution evidence for the requested platforms.

- After [#202](https://github.com/sunveda/health-app/pull/202), the [S7 Japanese walkthrough](wellness-baseline.md#try-the-japanese-purpose-explanations) rehearses late responses after a newer read, date change or pause. No native access or sync.

- After [#201](https://github.com/sunveda/health-app/pull/201), the [S8 offline deletion exercise](clinical-baseline.md#check-a-removal-without-sending-it-again) separates receipt lookups from resending and cleanup retries. Synthetic only.

- After [#200](https://github.com/sunveda/health-app/pull/200), [mobile CI checks](development.md#check-a-hosted-ios-run) can require both Android and iOS on the same attempt with `--both-platforms`. The local verifier also finishes the source archive before extraction to prevent intermittent exit 141.

- After [#199](https://github.com/sunveda/health-app/pull/199), [Android image staging](development.md) allows one later retry after three consecutive HTTP 429 responses, with a time reserve and a separate job summary. [#198](https://github.com/sunveda/health-app/actions/runs/52262497463/job/161619764541) exhausted the old schedule before the build. The test and packaging gates are unchanged.

- After [#198](https://github.com/sunveda/health-app/pull/198), the [hosted iOS checker](development.md#check-a-hosted-ios-run) supports optional parallel reads for batches. Up to three reviews can be checked at once. The tool preserves per-PR verification and output order.

- After [#197](https://github.com/sunveda/health-app/pull/197), the offline Japanese transfer exercise distinguishes a missing request from a lost reply through a read-only receipt check. Only the original active permission may check. No clinical service or real documents are involved.

- After [#196](https://github.com/sunveda/health-app/pull/196), the [S7 offline walkthrough](wellness-baseline.md#try-the-japanese-purpose-explanations) can rehearse losing either or both simulated Android permissions while away. No real permissions or device data are involved.

- After [#195](https://github.com/sunveda/health-app/pull/195), the [iOS run checker](development.md#check-a-hosted-ios-run) groups pending PRs by their latest verified stage. The summary separates queued jobs from simulator tests and packaging without extra requests.

- After [#194](https://github.com/sunveda/health-app/pull/194), the [S7 offline walkthrough](wellness-baseline.md#try-the-japanese-purpose-explanations) distinguishes a day with a measured zero from a day without visible records. A partial refresh exercises replacement of the previous result. No device access or sync.

- After [#193](https://github.com/sunveda/health-app/pull/193), the [offline S9 storyboard](expense-preview.md#resume-the-receipt-exercise) lets reviewers distinguish each practice send from its lookups. The log lives only on this page. No production export or storage.

- After [#192](https://github.com/sunveda/health-app/pull/192), the [offline S9 walkthrough](expense-preview.md#rehearse-a-lost-response-across-restarts) points reviewers to the original practice desk for pending results. Synthetic fixture only. Q7 remains open.

- After [#191](https://github.com/sunveda/health-app/pull/191), the [offline S9 rehearsal](expense-preview.md#keep-two-open-reviews-from-authorizing-a-second-delivery) expires an old lookup when a later attempt reuses the same details. Reopen the review to resolve that attempt. No external delivery.

- After [#190](https://github.com/sunveda/health-app/pull/190), [S15 timing checks](development.md) split elapsed time at the first recorded iOS setup step. [#189](https://github.com/sunveda/health-app/pull/189) had a hosted runner assignment failure before setup on attempt one. Each attempt keeps its own clock.

- After [#189](https://github.com/sunveda/health-app/pull/189), the [two-client S9 exercise](expense-preview.md#keep-two-open-reviews-from-authorizing-a-second-delivery) expires stale confirmations when another client resolves the same case. Exact receipt replay still works. Offline fixtures only. Q7 stays open.

- After [#188](https://github.com/sunveda/health-app/pull/188), the offline S9 walkthrough [distinguishes an unavailable lookup from confirmed absence](expense-preview.md#distinguish-an-unavailable-lookup-from-an-absent-delivery). Retry after absence requires a fresh review in the CLI. Q7 remains open. No export is enabled.

- After [#187](https://github.com/sunveda/health-app/pull/187), the [iOS status command](development.md#check-a-hosted-ios-run) checks several PRs together. It verifies each head and attempt separately, continues after errors and lists any missing evidence by PR number.

- After [#186](https://github.com/sunveda/health-app/pull/186), the [S9 restart fixture](expense-preview.md#resolve-an-earlier-version-before-sending-again) prevents a second simulated delivery by changing the destination or revision while the original outcome is unknown. No runtime integration.

- After [#185](https://github.com/sunveda/health-app/pull/185), [S9 destination changes](expense-preview.md#change-the-practice-destination) invalidate pending confirmation in the offline exercise. Uncertain sends keep the original fictional destination through lookup and resume. Q7 remains open.

- After [#184](https://github.com/sunveda/health-app/pull/184), the [iOS run checker](development.md#check-a-hosted-ios-run) can follow a PR number to its current commit and Native CI attempt. A changed head or retry during lookup invalidates the report.

- After [#183](https://github.com/sunveda/health-app/pull/183), [S8 restored copy cleanup](clinical-baseline.md#retry-cleanup-of-a-restored-copy) mirrors the Python restore failure in the offline exercise. Access stays closed until and after retry. Storage verification remains open.

- After [#182](https://github.com/sunveda/health-app/pull/182), the [offline S8 review lookup](clinical-baseline.md#check-review-status-without-resubmitting) lets the owner check a lost reply without resubmitting a review or opening a document. The status follows the current accessible revision.

- After [#181](https://github.com/sunveda/health-app/pull/181), [S8 removal retries](clinical-baseline.md#retry-a-removal-request-during-scanning) exercise a lost acknowledgement and a late scan. Repeating a request preserves the current cleanup state. The fixture is offline and resets on reload.

- After [#180](https://github.com/sunveda/health-app/pull/180), the [offline S8 retention exercise](clinical-baseline.md#confirm-removal-of-document-a) separates choosing deletion from confirming it. Leaving or restoring cancels the pending choice. Automatic expiry still stops access immediately.

- After [#179's Android job](https://github.com/sunveda/health-app/actions/runs/52235572735/job/161533214282) received HTTP 429 for the Robolectric SDK image, [native CI](development.md) stages the image separately with bounded retries before running tests.

- After [#178](https://github.com/sunveda/health-app/pull/178), the [S7 offline example](wellness-baseline.md#try-the-japanese-purpose-explanations) wraps every scenario and date at double text size. [S14](accessibility-localization.md) covers keyboard changes and focus on resume. Physical screen-reader checks remain pending.

- After [#177](https://github.com/sunveda/health-app/pull/177), [iOS status](development.md#check-a-hosted-ios-run) can check the runner assignment failure observed on [#175 attempt 1](https://github.com/sunveda/health-app/actions/runs/52231738650/job/161521067750) with `--runner-note`. Other cancellation causes remain unverified.

- After [#176](https://github.com/sunveda/health-app/pull/176), [iOS run status](development.md#check-a-hosted-ios-run) shows the age of each queued or active job and the lifetime of completed attempts with `--timings`. No extra API calls or native changes.

- After [#175](https://github.com/sunveda/health-app/pull/175), the [offline S9 receipt exercise](expense-preview.md#resume-the-receipt-exercise) cancels an open confirmation on exit and preserves outstanding lookups. [#174 iOS](https://github.com/sunveda/health-app/actions/runs/52230247651/job/161516398903) passed 18 unit tests, 14 UI tests and both package checks.

- After [#174](https://github.com/sunveda/health-app/pull/174), [leaving the offline S8 transfer exercise](clinical-baseline.md#leave-the-transfer-exercise) invalidates the simulated permission and cancels an open discard question. No client or service changes.

- After [#173](https://github.com/sunveda/health-app/pull/173), [leaving the offline S8 example](clinical-baseline.md#leave-the-retention-exercise) ends the simulated viewing session. The original confirmation or interrupted cleanup survives within the same exercise. No native changes.

- After [#172](https://github.com/sunveda/health-app/pull/172), the [S3 and S7 review cases](contract-expansion-plan.md#local-wellness-reads-and-sync-status) separate local read outcomes from sync receipts. Owner decision pending. The schema and shipping clients are unchanged.

- After [#171](https://github.com/sunveda/health-app/pull/171), the [iOS status check](development.md#check-a-hosted-ios-run) offers `--counts` for a successful attempt. [#169](https://github.com/sunveda/health-app/actions/runs/52224139040/job/161496948269) passed 18 unit tests, 14 UI tests and both package checks.

- After [#170](https://github.com/sunveda/health-app/pull/170), the [offline S7 example](wellness-baseline.md#try-the-japanese-purpose-explanations) clears a displayed result and cancels open dialogs when hidden. Returning requires another explicit read. Native adapters remain off.

- After [#169](https://github.com/sunveda/health-app/pull/169), use [`--timings`](development.md#check-a-hosted-ios-run) to compare iOS stage durations across attempts. It reads job metadata only.

- After [#168](https://github.com/sunveda/health-app/pull/168), the [offline S8 exercise](clinical-baseline.md#discard-an-unfinished-transfer) covers owner cleanup of an interrupted transfer after permission expiry or a session change. No document service is connected.

- After [#167](https://github.com/sunveda/health-app/pull/167), the [simulator verifier](development.md#check-a-hosted-ios-run) recognizes the Accessibility startup timeout seen in [#164](https://github.com/sunveda/health-app/pull/164) when present in structured results. Test requirements are unchanged.

- After [#166](https://github.com/sunveda/health-app/pull/166), [compare iOS attempts](development.md#check-a-hosted-ios-run) with `--history`. [#164’s first Mac job](https://github.com/sunveda/health-app/actions/runs/52217833576/job/161476651508) never acquired a runner. The [second](https://github.com/sunveda/health-app/actions/runs/52217833576/job/161482595772) passed 18 unit tests before XCTest timed out loading Accessibility. The [third](https://github.com/sunveda/health-app/actions/runs/52217833576/job/161487626280) passed 18 unit tests, 14 UI tests and both package checks.

- After [#165](https://github.com/sunveda/health-app/pull/165), the [iOS run check](development.md#check-a-hosted-ios-run) reports the shared prerequisite before GitHub lists iOS and flags cancellation without recorded steps.

- After [#164](https://github.com/sunveda/health-app/pull/164), the [S8 transfer exercise](clinical-baseline.md#switch-sessions-during-a-transfer) retires a fictional upload permission when the session changes, including after a lost reply. No picker, identity integration or upload service is enabled.

- After [#163](https://github.com/sunveda/health-app/pull/163), [check a hosted iOS run](development.md#check-a-hosted-ios-run) by run ID and optional expected commit. [#161 on Intel](https://github.com/sunveda/health-app/actions/runs/52211916009/job/161463545181) and [#162 on Apple silicon](https://github.com/sunveda/health-app/actions/runs/52214190234/job/161464977700) each passed 18 unit tests, 14 UI tests and both package checks. This helper reads metadata only.

- After [#162](https://github.com/sunveda/health-app/pull/162), the [offline session exercise](clinical-baseline.md#switch-sessions-during-review) covers sign-out and a second fictional user during review. [#159 iOS](https://github.com/sunveda/health-app/actions/runs/52209126014/job/161454896974) passed 32 tests and both package checks. [#162 Android](https://github.com/sunveda/health-app/actions/runs/52214190234/job/161464977543) passed all 30 cases, APK and App Bundle checks.

- After [#161](https://github.com/sunveda/health-app/pull/161), the [offline scan exercise](clinical-baseline.md#try-a-failed-scan-across-a-restore) checks that restoring a backup cannot reopen a rejected sample. [#160 iOS](https://github.com/sunveda/health-app/actions/runs/52211098870/job/161455089944) passed 32 tests and both package checks. [#161 Android](https://github.com/sunveda/health-app/actions/runs/52211916009/job/161457709759) passed 30 tests and both release package checks.

- After [#160](https://github.com/sunveda/health-app/pull/160), [Android CI](development.md#android) reports the debug test gate even if a later Gradle task fails. [#159’s retry](https://github.com/sunveda/health-app/actions/runs/52209126014/job/161454896709) and [#160’s revised build](https://github.com/sunveda/health-app/actions/runs/52211098870/job/161455089995) passed all 30 cases and both release package checks.

- [#159 Android](https://github.com/sunveda/health-app/actions/runs/52209126014/job/161448691688) failed during Robolectric’s runtime fetch before three test classes could run. The [Android test setup](development.md#android) now stages the SDK through Gradle and resolves it locally during tests. The full 30-case gate remains required. [#160’s first run](https://github.com/sunveda/health-app/actions/runs/52210297771/job/161452523028) completed the debug unit test task, then release lint crashed while analyzing Kotlin script properties. The staging configuration now uses local variables in the app build file. Retry both gates.

- After [#158](https://github.com/sunveda/health-app/pull/158), the [local iOS verifier](development.md) can check both unsigned builds and the test executables independently of simulator startup. Fresh Duo devices reported a migration failure before tests. Packaging passed locally on bb50201. Duo rotation remains open. [#157 iOS](https://github.com/sunveda/health-app/actions/runs/52206308968/job/161439710523) passed 32 cases and both package checks.

- After [#157](https://github.com/sunveda/health-app/pull/157), the [offline review exercise](clinical-baseline.md#retry-a-review-confirmation) separates a recorded review from its lost reply. The retry is limited to the original sample revision. [#156 iOS](https://github.com/sunveda/health-app/actions/runs/52204899377/job/161435183498) passed all 32 simulator cases and both package checks.

- After [#156](https://github.com/sunveda/health-app/pull/156), the [offline transfer exercise](clinical-baseline.md#check-a-transfer-size-mismatch) compares fictional size markers. A rejected transfer never enters quarantine. The reviewer can interrupt and retry cleanup even after the transfer permission expires.

- After [#155](https://github.com/sunveda/health-app/pull/155), the [offline retention exercise](clinical-baseline.md#delay-a-scan-result-across-a-restore) checks a scan result against the document version that requested it. A restore requires a fresh scan. No clinical adapter, document or service is involved.

- After [#154](https://github.com/sunveda/health-app/pull/154), the [Android wellness walkthrough](wellness-baseline.md) checks denial and recovery after an interrupted read on a single date. The 30th required Android case covers explicit rereading and isolated grants. [#153 iOS](https://github.com/sunveda/health-app/actions/runs/52201050784/job/161422809699) passed all 31 cases and both package checks.

- After [#153](https://github.com/sunveda/health-app/pull/153), the [iOS wellness sample](wellness-baseline.md) requires a new UI check for a same-day scenario change after an empty refresh. [#153 Android](https://github.com/sunveda/health-app/actions/runs/52201050784/job/161422809738) passed all 29 required cases. The new 32-case iOS inventory still needs a simulator run.

- After [#152](https://github.com/sunveda/health-app/pull/152), [Android CI](development.md#android) checks both Kotlin debug test source sets against the required cases and rejects contradictory suite results. These checks run without an SDK. Native execution remains a separate job.

- After [#151](https://github.com/sunveda/health-app/pull/151), the [iOS verifier](development.md#3-ci-jobs) checks nested attempts against case results and rejects repeated or expected failures hidden by passing totals. [#150 iOS](https://github.com/sunveda/health-app/actions/runs/52196948545/job/161409656696) passed 18 unit and 13 UI tests plus both package checks.

- After [#150](https://github.com/sunveda/health-app/pull/150), the [synthetic walkthrough](expense-preview.md#web-walkthrough) covers narrow selectors and long Japanese selections at 200% text in the expense and document samples. The [#149 iOS run](https://github.com/sunveda/health-app/actions/runs/52195245601/job/161404222385) passed all 31 tests and both package checks.

- After [#149](https://github.com/sunveda/health-app/pull/149), the [synthetic expense editor](expense-preview.md#web-walkthrough) directs focus to the first invalid yen input and associates the error with each affected field. Hosted [#146](https://github.com/sunveda/health-app/actions/runs/52190390741/job/161394023237) and [#148](https://github.com/sunveda/health-app/actions/runs/52193698248/job/161399282661) each passed 31 iOS tests and both package checks.

- After [#148](https://github.com/sunveda/health-app/pull/148), [native CI](development.md#3-ci-jobs) reports iOS compilation and simulator tests separately. The [#145 Intel run](https://github.com/sunveda/health-app/actions/runs/52188505432/job/161388041657) spent over 30 minutes in the combined step. [#147](https://github.com/sunveda/health-app/actions/runs/52191897873/job/161393438324) passed all 31 iOS tests. Local Duo rotation checks remain open.

- After [#147](https://github.com/sunveda/health-app/pull/147), the [web expense preview](expense-preview.md#web-walkthrough) opens at the heading. Chromium and WebKit previously opened at the bottom with large text. Browser resizing is separate from the outstanding native Duo checks.

- After [#146](https://github.com/sunveda/health-app/pull/146), the [Native CI contracts job](development.md#3-ci-jobs) checks committed whitespace across each PR or push. The previous check compared a clean checkout with its index and missed committed errors.

- After [#145](https://github.com/sunveda/health-app/pull/145), native release checks also look for [debug wellness labels](development.md#debug-wellness-walkthrough) in the iOS app, APK and App Bundle. Signed package and physical device checks remain open. The [#145 iOS retry](https://github.com/sunveda/health-app/actions/runs/52188505432/job/161388041657) followed an Apple silicon queue cancellation.

- After [#144](https://github.com/sunveda/health-app/pull/144), the WebKit project also runs the privacy purpose and clinical review tests. This covers the full synthetic browser suite. [Hosted #141](https://github.com/sunveda/health-app/actions/runs/52182875023/job/161370126608) and [#143](https://github.com/sunveda/health-app/actions/runs/52185659944/job/161373352999) passed all 31 iOS tests and both package checks. Physical accessibility and local Duo rotation remain open.

- After [#143](https://github.com/sunveda/health-app/pull/143), the contracts job compares the verifier’s required cases with the Swift suites. [Hosted #142](https://github.com/sunveda/health-app/actions/runs/52184269321/job/161368885713) passed 18 unit and 13 UI tests. A fresh local Duo again failed migration before testing. The two rotation checks remain open on that runtime.

- After [#142](https://github.com/sunveda/health-app/pull/142), local and hosted preparation stop on an explicit simulator data migration failure. Local Duo boot logs contained this message despite a successful exit. Repeat the two rotation checks on a clean runtime before drawing conclusions.
- After [#141](https://github.com/sunveda/health-app/pull/141), Web CI separates Playwright installation and test execution with a ten-minute limit each. The [#140 web run](https://github.com/sunveda/health-app/actions/runs/52181747222) spent over 20 minutes downloading system dependencies before the tests could start. Hosted iOS [#139](https://github.com/sunveda/health-app/actions/runs/52180761767/job/161357553053) and [#140](https://github.com/sunveda/health-app/actions/runs/52181747197/job/161360756264) each passed 31 tests with no skips.
- After [#140](https://github.com/sunveda/health-app/pull/140), local iOS verification supports `--pinned-generator` on Macs without XcodeGen. The verified download is opt-in and runs from the committed snapshot before simulator creation.
- After [#139](https://github.com/sunveda/health-app/pull/139), the simulator verifier rejects expected failures in both the summary and the selected configuration. [Hosted #137](https://github.com/sunveda/health-app/actions/runs/52178633846/job/161350653571) and [hosted #138](https://github.com/sunveda/health-app/actions/runs/52179504999/job/161353456490) passed 18 unit and 13 UI tests without skips. The local Duo rotation issue remains open.
- After [#138](https://github.com/sunveda/health-app/pull/138), local and hosted iOS verification check the packaged simulator plist alongside the device release plist. Phone overrides must allow portrait and both landscapes. A local iPhone Duo still reported a 466 × 678 app window in both landscape directions at the largest text size, even after relaunch with a generated scene manifest in a disposable build. Keep the rotation assertions and investigate separately.
- After [#137](https://github.com/sunveda/health-app/pull/137), hosted iOS builds use a checksum-verified XcodeGen 2.49.1 universal release. An [Intel retry](https://github.com/sunveda/health-app/actions/runs/51935592351/job/160579761597) spent nearly eight minutes compiling the tool. Runner selection, simulator requirements and unsigned release checks stay unchanged.

- After [#136](https://github.com/sunveda/health-app/pull/136), rotation timeouts identify the calling step and report device orientation and window size. [Hosted #135](https://github.com/sunveda/health-app/actions/runs/52176046707/job/161342314239) passed 31 tests. Both focused Duo checks still failed at maximum text. The first landscape step in each reported a landscape device and a 466 × 678 point portrait window. The local iOS 27.2 simulator rejected an isolated XCTest hinge angle read. No test was skipped or relaxed.

- After [#135](https://github.com/sunveda/health-app/pull/135), the debug wellness sample starts its results at the top after the purpose screen. All three previously failing wellness cases passed on a fresh Duo simulator at maximum text. The two expense return cases passed separately. Landscape checks remain open on Duo. [Hosted #134](https://github.com/sunveda/health-app/actions/runs/52173923168/job/161335394164) passed 31 tests.

- After [#134](https://github.com/sunveda/health-app/pull/134), two expense return checks passed on a fresh Duo simulator at maximum text using a leading-edge drag when the detail bar lacked a back button. The original Duo run had seven UI failures. Two rotation checks and three wellness result checks still require separate verification.

- [Draft #133](https://github.com/sunveda/health-app/pull/133) passed [18 unit and 13 UI tests](https://github.com/sunveda/health-app/actions/runs/52171235282/job/161326710912) and the unsigned release checks. Interrupting a separate local Duo run left an incomplete result bundle. The local verifier now preserves the original error and limits failure lookup to 30 seconds.

- [#132](https://github.com/sunveda/health-app/pull/132) passed [all 31 hosted iOS tests](https://github.com/sunveda/health-app/actions/runs/51942750287/job/160596915921) on its updated commit. This Mac currently has the iPhone Duo runtime only. The local verifier now accepts an explicit Duo run. Compact maximum-text and physical VoiceOver checks remain separate.

## Current status (2026-12-26)

- [Draft #132](https://github.com/sunveda/health-app/pull/132) had [one failure in 31 hosted iOS tests](https://github.com/sunveda/health-app/actions/runs/51935592351/job/160579761597) on an iPhone SE with iOS 26.2. XCTest found the clinical label but could not reach it. The walkthrough now scrolls the enclosing cell and verifies the disabled status within that row. Physical VoiceOver remains open.

- [Draft #131](https://github.com/sunveda/health-app/pull/131) passed [30 iOS tests](https://github.com/sunveda/health-app/actions/runs/51930943323/job/160559690761) and [29 Android tests](https://github.com/sunveda/health-app/actions/runs/51930943323/job/160559690719). The next required iOS case checks [status rows across the four tabs](accessibility-localization.md#evidence-to-collect), including the disabled clinical pipeline and NFC. Physical VoiceOver and Japanese copy checks remain open.

- [Draft #130](https://github.com/sunveda/health-app/pull/130) passed the [hosted iOS checks](https://github.com/sunveda/health-app/actions/runs/51922766197/job/160533866434). Android Home, Settings and the Release Expenses placeholder now scroll. Two required Compose cases cover [compact status screens](accessibility-localization.md#evidence-to-collect) at 2× text size. Japanese localization and physical screen reader checks remain open.

- The iOS verifier now rejects failure records that contradict passing counts. Local replay accepted the earlier 26-case pass and reported five source locations for the saved compact-screen failure. [Draft #129](https://github.com/sunveda/health-app/pull/129) passed [30 hosted cases](https://github.com/sunveda/health-app/actions/runs/51912324324/job/160500354260) before this verifier change. Physical VoiceOver review remains open.

- [Draft #128](https://github.com/sunveda/health-app/pull/128) resolved the five compact-screen test failures seen on #126. At `e4cd375`, all 30 tests passed on the local iPhone SE simulator at maximum text and in the [standard GitHub iOS job](https://github.com/sunveda/health-app/actions/runs/51905396454/job/160483547190). The [physical VoiceOver checks](accessibility-localization.md#compact-iphone-with-voiceover) remain pending.

- [Draft #126](https://github.com/sunveda/health-app/pull/126) checks that acknowledgement does not carry between two synthetic ¥12,000 expense reviews. The iOS check leaves the 2024 review, selects 2025 and returns to 2024. Each visit must start unconfirmed.

- [Draft #126](https://github.com/sunveda/health-app/pull/126) now scrolls to verify that the preview button is reachable on the first launch before interrupting the expense walkthrough. At maximum text size on iPad (A16), the acknowledgement had succeeded but the following row was outside the accessibility tree. The test still checks that relaunching clears both acknowledgement and preview.

- [Draft #126](https://github.com/sunveda/health-app/pull/126) adds a local `--largest-text` check for all 29 simulator cases. At the previous revision the [standard hosted run](https://github.com/sunveda/health-app/actions/runs/51615779072/job/159549422224) passed, but 11 interface tests failed with the largest text size. The tests now scroll to controls after rotation, navigation and relaunch. No app or health data access changed.

- [Draft #126](https://github.com/sunveda/health-app/pull/126) adds a rotation check for the synthetic expense confirmation and dismissal controls. The [hosted run before this addition](https://github.com/sunveda/health-app/actions/runs/51601627900/job/159500517909) passed all 28 cases, including the interrupted review. Physical device checks remain open.

- The iOS expense check now interrupts a synthetic review after acknowledgement and again in preview. Both launches must return to an unconfirmed review. The [hosted iOS run for #125](https://github.com/sunveda/health-app/actions/runs/51589881879/job/159461097156) passed 27 cases before this addition.

- [Draft #125](https://github.com/sunveda/health-app/pull/125) checks that relaunching the iOS app clears a synthetic wellness session. The previous [hosted iOS run](https://github.com/sunveda/health-app/actions/runs/51585888756/job/159439251962) passed all 26 cases on #124. Real health data access remains disabled.

- [Simulator evidence #124](https://github.com/sunveda/health-app/pull/124) checks the selected iOS simulator against both Xcode result files. The single test configuration and its counts must also match. No device names or IDs are added to the verification summary.

- [Tablet verification #123](https://github.com/sunveda/health-app/pull/123) adds a temporary iPad option to the [local iOS checks](development.md#ios-macos). The UI tests select the Health and Expenses tabs without depending on a phone tab bar. The app still uses only synthetic walkthrough data.

- [iOS rotation check #122](https://github.com/sunveda/health-app/pull/122) adds a required simulator exercise for changing the expense sample year in landscape and reopening a matching sample in portrait. The previous [hosted iOS run](https://github.com/sunveda/health-app/actions/runs/51456004461/job/159009286654) passed all 25 checks on #121.

- The iOS release check now verifies the generated launch screen, the iPhone and iPad targets, and all four iPad orientations in the [built app](development.md#release-metadata). Physical rotation and signed distribution still need device testing.

- [Offline review access #120](https://github.com/sunveda/health-app/pull/120) brings [the S8 exercise](clinical-baseline.md#run-the-offline-acceptance-exercise) from #67 alongside the Japanese walkthrough. Run `--rescan` to compare previous and fresh viewing permissions after a simulated restore. No file or account service is connected.

- [Local iOS verification #119](https://github.com/sunveda/health-app/pull/119) checks the committed app on a temporary iPhone when a hosted Mac is unavailable. [Run the checks](development.md#ios-macos) for all 25 required cases and both build configurations. Hosted results remain separate.
- [Offline document recovery #118](https://github.com/sunveda/health-app/pull/118) combines the [transfer and restore exercises](clinical-baseline.md#rehearse-retention-expiry-and-recovery-from-an-older-backup) from #86 and #87. Replay an old viewing permission after deletion, expiry and backup recovery. S8 remains a draft and real document access stays disabled.

- [Offline scenario accessibility #117](https://github.com/sunveda/health-app/pull/117) shows all three Japanese receipt scenarios as wrapping radio labels. Check keyboard selection and confirmation reset with enlarged text. This is a design example only.

- [Expense receipt rehearsal #116](https://github.com/sunveda/health-app/pull/116) adds a Japanese offline design example for lost replies, missing requests and rejected attempts. Q7 remains open. The app has no sending or receipt service.

- [iOS test evidence #115](https://github.com/sunveda/health-app/pull/115) requires all 18 current unit tests and seven UI tests by name. The simulator summary and individual case counts must agree. This changes CI verification only.

- [Compressed release resources #114](https://github.com/sunveda/health-app/pull/114) extends the native checks to ZIP and gzip resources on both platforms. Unreadable archives and limit violations stop verification. Signed builds, other compression formats and transformed case IDs still need review.

- [Native package checks #113](https://github.com/sunveda/health-app/pull/113) now share a streaming case ID check across iOS resources, Android APKs and every App Bundle module. Signed builds and transformed sample IDs still need manual review.

- [iOS release resources #113](https://github.com/sunveda/health-app/pull/113) checks nested resources and executables for renamed or reformatted debug expense samples, including individual case IDs in UTF-8 and UTF-16. The same check can run locally on a signed app before distribution. After repeated [Mac runner capacity failures](https://github.com/sunveda/health-app/actions/runs/51372213527), pull requests start on Apple silicon and request Intel on reruns. The [cold start on Intel](https://github.com/sunveda/health-app/actions/runs/51385003012) exceeded three minutes. The startup limit is now six minutes.

- [Android release packages #112](https://github.com/sunveda/health-app/pull/112) checks the unsigned APK and App Bundle for the debug expense catalog across modules. Signing and distribution remain on hold.

- [Packaged versions #111](https://github.com/sunveda/health-app/pull/111) checks version 0.1.0, build 1 and supported OS versions in the unsigned app artifacts.
- [Simulator startup #110](https://github.com/sunveda/health-app/pull/110) waits for the selected iPhone to finish booting before tests. A startup failure stops the job before Xcode runs. All required walkthroughs still run once.

- [Release metadata #109](https://github.com/sunveda/health-app/pull/109) checks the Android APK manifest and iPhoneOS app plist against the current privacy baseline. Signed entitlements and Play splits still need separate verification.

- [Release packaging #108](https://github.com/sunveda/health-app/pull/108) excludes the synthetic expense catalog from iOS Release. Native CI checks both unsigned release packages and keeps the debug catalog comparisons.

- [Android test verification #107](https://github.com/sunveda/health-app/pull/107) checks all 27 existing debug cases by class and method, including the Compose expense and wellness walkthroughs.

- [iOS test verification #106](https://github.com/sunveda/health-app/pull/106) requires nine named unit checks for privacy, disabled integrations and expense confirmation alongside the seven UI cases.

- [Hosting update #105](https://github.com/sunveda/health-app/pull/105) retires the planned Vercel deployment. No replacement provider or region is selected. Keep tests synthetic and identity and clinical uploads disabled.

- [Web expense review #104](https://github.com/sunveda/health-app/pull/104) keeps the yen symbol consistent when the page becomes interactive. Web CI now runs the synthetic expense samples and editing flows in Chromium and iPhone-sized WebKit.

- The Android debug expense list now offers the same year selection as the iOS walkthrough. Returning from a sample keeps the filter. [Android year-filter draft](https://github.com/sunveda/health-app/pull/98)

- The iOS debug expense list can be filtered by tax year. Returning from a sample keeps the selected year, and **すべての年** restores the full bundled catalog. [Draft PR #97](https://github.com/sunveda/health-app/pull/97)

- In the iOS and Android debug expense walkthroughs, a reviewer can show just the unresolved lines of a mixed sample and read each reason. [iOS expense line filter](https://github.com/sunveda/health-app/pull/99)

- iOS CI requires both the ready expense walkthrough and the blocked preview cases. The ready case checks that its ¥20,000 preview shows the included line and omits the excluded category. The blocked case exercises an empty sample, an unresolved zero and a positive provisional subtotal. CI also compares the full expense catalog in the built iOS app with the shared synthetic fixture. [Draft PR #96](https://github.com/sunveda/health-app/pull/96)

- Web CI runs the offline S7 wellness walkthrough in both Chromium and iPhone-sized WebKit. Physical VoiceOver and TalkBack acceptance is pending. [Draft PR #95](https://github.com/sunveda/health-app/pull/95)

- The offline S7 prototype exposes the selected period and latest metric outcome as the focused result’s Japanese accessible description. Native screen-reader acceptance is still pending. [Draft PR #94](https://github.com/sunveda/health-app/pull/94)

- The offline S7 prototype shows the current simulated read permissions in Android scenarios, including after a per-metric grant or interruption. iOS empty reads retain their neutral interpretation. [Draft PR #93](https://github.com/sunveda/health-app/pull/93)

- The Android S7 debug walkthrough shows its current simulated read grants when returning from a metric. The summary reflects grants, interruptions and a fresh walkthrough. [Draft PR #92](https://github.com/sunveda/health-app/pull/92)

- On the S7 wellness feature branch, Native CI reads the Xcode result bundle and checks that both the unit and UI test targets ran passing cases. The run summary shows counts for each target and verifies the four named wellness UI cases covering limited history, empty refresh, date-specific retry, and a measured zero. [Draft PR #91](https://github.com/sunveda/health-app/pull/91)

- Native CI identifies iPhone simulators by their CoreSimulator device type, including renamed devices. Before preferring a model, it excludes runtimes below the app deployment target declared in the XcodeGen manifest. [Draft PR #90](https://github.com/sunveda/health-app/pull/90)

- [Draft PR #89](https://github.com/sunveda/health-app/pull/89) checks the simulator result bundle and adds passed, failed and skipped counts to the Native CI run summary.

- GitHub cancelled the [iOS job on dependency PR #82](https://github.com/sunveda/health-app/actions/runs/46586054944/job/142432151996) before assigning a runner. [Draft PR #88](https://github.com/sunveda/health-app/pull/88) brings the macOS 15 change from #40 to the main branch independently of the contract specifications.

- The [S8 interrupted transfer exercise](clinical-baseline.md#rehearse-an-interrupted-transfer-confirmation) models a lost reply, repeat finalization and an expired permission using one fictional transfer. [Draft PR #87](https://github.com/sunveda/health-app/pull/87)

- The [offline S8 recovery exercise](clinical-baseline.md#rehearse-retention-expiry-and-recovery-from-an-older-backup) tests document access after simulated expiry, interrupted cleanup and restore. [Draft PR #86](https://github.com/sunveda/health-app/pull/86)

- The [S7 walkthrough](wellness-baseline.md#try-the-japanese-purpose-explanations) can replace a previously visible iOS sample with a neutral empty read, independently for steps and heart rate. [Draft PR #85](https://github.com/sunveda/health-app/pull/85)
  2026-12-04: The browser and iOS debug samples can retry empty or partially populated ranges. A single-day retry preserves other dates. Retrying the full period restores its available records. In the offline walkthrough, closing a result clears it from the page and returns focus to its metric while preserving the selected period and simulated access.

- The offline S7 browser and Android debug walkthroughs let a reviewer start with neither metric granted and choose which synthetic read to allow first. [Draft PR #84](https://github.com/sunveda/health-app/pull/84)

- The offline Japanese S7 walkthrough and native debug Health screens let reviewers choose the three-day sample period or one day, including a day with a recorded zero and a day without records. The iOS sample uses a date selection dialog, and the UI tests scroll to the selected metric on compact screens. [Draft PR #83](https://github.com/sunveda/health-app/pull/83)

- [Draft PR #78](https://github.com/sunveda/health-app/pull/78) brings the synthetic S7 cases to the native debug Health tabs, including neutral iOS empty reads and isolated Android grants. Device access remains pending S7 review.

- The Japanese S7 prototype lets reviewers dismiss, grant and retry Android read access for a single synthetic metric. [Draft PR #77](https://github.com/sunveda/health-app/pull/77)

- **2026-11-30 · S7 review prototype.** The offline Japanese walkthrough now exercises synthetic partial history, empty results and loss of access during a read. Native device reads await S7 approval. [Draft PR #70](https://github.com/sunveda/health-app/pull/70)

- [PR #69](https://github.com/sunveda/health-app/pull/69) adds an [offline Japanese S7 copy prototype](prototypes/wellness-purpose.html) for reviewing each measurement purpose and its dismissal before native integration.

- [PR #68](https://github.com/sunveda/health-app/pull/68) adds a [Japanese synthetic clinical rehearsal](clinical-baseline.md#try-the-synthetic-document-in-the-web-portal) for quarantine, owner review, switching viewers, and interrupted deletion. The shipping document adapter stays unconfigured.

- [PR #66](https://github.com/sunveda/health-app/pull/66) updates the Japanese web Health tab to show the adapter’s read permission, granted metrics and sync state. Health and Expenses link to the relevant Japanese explanation in the [Settings purpose list](privacy-baseline.md#web-purpose-list). The list mirrors the six native purpose IDs.

- [PR #65](https://github.com/sunveda/health-app/pull/65) adds year selection to the [web expense review](expense-preview.md#web-walkthrough) with separate 2024 and 2025 synthetic cases. Changing year resets the reviewed lines and acknowledgement. The native debug catalogs show the year before a sample is opened.

- [PR #64](https://github.com/sunveda/health-app/pull/64) updates the [Japanese expense walkthrough](expense-preview.md#web-walkthrough) to link each unresolved synthetic line in the summary to the field that needs attention.

- [PR #63](https://github.com/sunveda/health-app/pull/63) extends the [web expense review](expense-preview.md#web-walkthrough) with support for removing one synthetic line and undoing the last removal in its original position. The amount, status and preview acknowledgement follow the revised inputs.

- [PR #62](https://github.com/sunveda/health-app/pull/62) enables local synthetic expense entry in the [Japanese web walkthrough](expense-preview.md#web-walkthrough), including starting an empty case and reviewing the new line’s contribution.

- [PR #61](https://github.com/sunveda/health-app/pull/61) lets web reviewers correct the category on a synthetic expense line and inspect its recalculated contribution in the [S9 walkthrough](expense-preview.md#web-walkthrough).

- [PR #60](https://github.com/sunveda/health-app/pull/60) extends the S9 [web expense walkthrough](expense-preview.md#web-walkthrough). Reviewers can correct a synthetic payment and reimbursement together, then acknowledge the recalculated preview. Changes last for the page visit.

- [PR #59](https://github.com/sunveda/health-app/pull/59) adds [web expense acceptance checks](development.md#web-expense-preview-and-browser-checks) that compare all ten rendered Japanese scenarios with the native fixture catalog and exercise reload during an edited preview.

- [Web expense review draft](https://github.com/sunveda/health-app/pull/58) brings the ten S9 cases into a local Japanese Next.js portal. See the [web walkthrough](expense-preview.md#web-walkthrough) for fixture editing and confirmation. Identity, clinical upload and real export remain pending.

- [PR #57](https://github.com/sunveda/health-app/pull/57) adds the [TypeScript synthetic expense preview](../packages/domain/README.md#preview-a-synthetic-documentation-change-with-typescript) for the planned web client. The offline reviewer can mark a sample line documented and compare its recalculated subtotal. Web CI compares its detailed results with Python.

- [PR #56](https://github.com/sunveda/health-app/pull/56) adds a [Japanese terminal rehearsal](expense-preview.md#rehearse-a-lost-response-across-restarts) for recovering a synthetic expense receipt after restart. Q7 still leaves the real destination open.

- [PR #55](https://github.com/sunveda/health-app/pull/55) adds six [offline S9 confirmation examples](expense-preview.md#run-the-confirmation-acceptance-examples) covering stale previews, account changes and recovery from lost responses with synthetic receipts.

- [PR #54](https://github.com/sunveda/health-app/pull/54): the native debug Expenses tabs now offer the [Japanese S9 fixture walkthrough](expense-preview.md#native-debug-walkthrough). Both clients share the ten generated synthetic cases. Real export and tax-rule approval remain pending.

- [PR #53](https://github.com/sunveda/health-app/pull/53) adds a Japanese [offline S9 walkthrough](expense-preview.md#exercise-the-local-preview) for all ten synthetic expense cases. It exercises acknowledgement, cancellation, and display of a ready sample in the console. The export destination decision remains open.

- [PR #52](https://github.com/sunveda/health-app/pull/52) extends the [S9 fixture preview](expense-preview.md) to identify each contributing, excluded, zero-net or unresolved synthetic expense line. The offline command and draft detail schema share executable cases.

- [PR #46](https://github.com/sunveda/health-app/pull/46) drafts [S9 preview and export confirmation](expense-preview.md). It covers provisional subtotals, stale previews and duplicate delivery. Product question Q7 leaves the destination open.

- [PR #67](https://github.com/sunveda/health-app/pull/67) makes the seven [S8 clinical acceptance scenarios](clinical-baseline.md#run-the-offline-acceptance-exercise) executable with synthetic accounts and metadata. The local trace shows when a previously issued review handle closes during deletion and simulated restore.

- [PR #45](https://github.com/sunveda/health-app/pull/45) drafts the [S8 document lifecycle and acceptance scenarios](clinical-baseline.md) for quarantine, owner review and deletion. Scan service, upload limits and retention are open.

- [PR #44](https://github.com/sunveda/health-app/pull/44) drafts [S7 consent and acceptance cases](wellness-baseline.md) for steps and heart rate, including empty HealthKit reads and revoked Health Connect grants. The device adapters remain stubs pending review.

- Linked the official private-business authentication guide and drafted [S6 project evidence and synthetic acceptance scenarios](identity-provider-evidence.md) in [PR #43](https://github.com/sunveda/health-app/pull/43). Project registration, platform configuration and assurance review remain open.

- Drafted the [S14 Japanese copy and accessibility acceptance criteria](accessibility-localization.md) in [PR #41](https://github.com/sunveda/health-app/pull/41). Device testing and Japanese copy review remain pending.

- Added synthetic iOS and Android examples and executable checks for the current portal schema in [PR #40](https://github.com/sunveda/health-app/pull/40).
- Drafted the [S3 contract expansion plan](contract-expansion-plan.md). The first review decision is how to represent partially available capabilities without fabricating a verified identity.

- Drafted [S13 incident intake, containment and the synthetic exercise](security/incident-response.md) in [PR #42](https://github.com/sunveda/health-app/pull/42). The private reporting route, accountable contacts and tabletop sign-off remain pending.

## Earlier direction (2026-09-29)

### Direction change — docs & specification first

- Owner restart: **pause implementation**; prioritize documentation and specifications so the full stack is understandable from one screen ([STACK.md](STACK.md)) and work is tracked in [SPEC.md](SPEC.md). (#23)
- Previous hold (2026-09-15, dual focus jkk-watch + Learn AI Now) is superseded for this repo’s **docs track**: CONTEXT + STACK + SPEC hygiene is the active work.
- **Still no feature coding** (Identity, kits, clinical upload, backend) until the matching SPEC row is owner-approved.
- Allowed PRs: STACK/SPEC/architecture/security/privacy drafts, CONTEXT updates, trivial AGENTS/README links, owner-requested security fixes.
- Disallowed: inventing endpoints/scopes/credentials; new feature UI or kit wiring.

- **2026-10-17 (PR #28):** Added architecture & design docs: [system-architecture](architecture/system-architecture.md), [data-model](architecture/data-model.md), [api-contracts](architecture/api-contracts.md), [threat-model](security/threat-model.md), [ADRs 0001-0009](adr/README.md), [development guide](development.md). **Owner scope addition: ship as web + iOS + Android.** Web is **planned only** (`apps/web` not created); stack Next.js + React + TS with BFF/httpOnly cookies (ADR-0008/0009, since approved, see next entry). Web has no HealthKit/Health Connect/NFC equivalent; Identity still blocked. Still no feature coding.
- **2026-10-17 (PR #28, owner decisions applied):** (1) Next.js + BFF **approved**; ADR-0008/0009 Accepted. (2) Web auth decision tree, [ADR-0010](adr/0010-web-auth-strategy.md): official IdP web flow only if free and officially supported (UNCONFIRMED; Identity still BLOCKED), else passkeys (self-implemented WebAuthn, e.g. SimpleWebAuthn, not yet evaluated), else email OTP (provider cost TBD); a fallback is **not My Number identity** and must not claim to be. (3) **Web clinical upload is in MVP scope**, still fail closed (`NotConfigured`) until security review; threat model §2.5 covers validation, quarantine/malware scan, limits, private storage, no public URLs. (4) Hosting **Vercel + Vercel-managed Postgres (Neon)**, [ADR-0011](adr/0011-hosting-vercel-neon.md); ADR-0006 (GCP) Superseded in part. Verified from vendor docs: Vercel `hnd1` = Tokyo (functions default to `iad1`); **Neon documents no Tokyo region** (nearest Singapore); Neon Free = 6-hour restore, no SLA; Vercel Hobby = non-commercial, 1-hour logs. See [hosting-and-compliance](architecture/hosting-and-compliance.md) for risks and the legal review list (APPI, cross-border, sub-processors, My Number Act, key custody). **No real health data on Hobby/Free tiers or in previews.** (5) AI **deferred** to post-MVP ([ADR-0012](adr/0012-ai-deferred.md)); SPEC S10 updated. Added web CI gates: `.github/workflows/web-ci.yml`, `scripts/check-web-patterns.py` + tests (pass while `apps/web` is absent). Fixed docs that tripped the forbidden-pattern gate. Still no feature coding; `apps/web` not scaffolded.
- **Draft specs added (pending owner review):** [product-spec.md](product-spec.md) (S1), [technical-spec.md](technical-spec.md), [mvp-screens.md](mvp-screens.md) (S2). Identity remains blocked; no feature coding.

### `main` (approx.)

- Native app shells + Core/platform composition roots with NotConfigured adapters
- Security/privacy baseline docs and release checklist
- Wellness / Clinical NotConfigured stubs (no real kit uploads / no clinical pipeline)
- Production-readiness prep slices previously reviewed by CoE where applicable
- **Identity still blocked**

### Spec writing order (active)

1. Confirm S0 STACK with owner  
2. S1 vision & non-goals → S2 IA/screens → S4/S5 security/privacy pass  
3. Then contracts plan, backend sketch, Identity/Wellness/Clinical shells (still fail closed)

### Blockers before production path

1. Official My Number identity-provider integration (after compliance + security review)
2. Real HealthKit / Health Connect permission flows (not guessed)
3. Secure upload / clinical review pipeline (not stubs)
4. Owner-approved specs (SPEC catalog) before each implementation stage

## Non-goals / constraints

- No guessed production endpoints or permission scopes
- Sensitive identity and health data excluded from logs/analytics by default
- Do not expand into other SunVeda products from this repo while in docs-first mode
- Do not treat docs-first as permission to sketch fake IdP or upload URLs “for completeness”

## Related docs

- [STACK.md](STACK.md) — **one-screen tech map**
- [SPEC.md](SPEC.md) — specification index & writing order
- [architecture.md](architecture.md)
- [architecture/system-architecture.md](architecture/system-architecture.md), [data-model](architecture/data-model.md), [api-contracts](architecture/api-contracts.md)
- [security/threat-model.md](security/threat-model.md), [adr/README.md](adr/README.md), [development.md](development.md)
- [security.md](security.md)
- [privacy-baseline.md](privacy-baseline.md)
- [wellness-baseline.md](wellness-baseline.md)
- [clinical-baseline.md](clinical-baseline.md)
- [release-checklist.md](release-checklist.md)
- Root [AGENTS.md](../AGENTS.md)
