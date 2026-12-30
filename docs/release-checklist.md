# Release-path checklist

Prerequisites for TestFlight and Play internal testing. This is a delivery checklist, not a substitute for legal, privacy, or identity-provider review.

Account emails, Apple Team IDs, Play developer account names, and signing-certificate fingerprints are **TBD with the product owner** and must not be invented or committed here.

Related: [`architecture.md`](architecture.md) (signing placeholders), [`security.md`](security.md), [`privacy-baseline.md`](privacy-baseline.md), [`wellness-baseline.md`](wellness-baseline.md), [`clinical-baseline.md`](clinical-baseline.md).

## Bundle / application ID freeze

Keep both clients on **`com.sunveda.healthapp`** until a coordinated rename is approved:

| Client | Setting | Current value |
|---|---|---|
| iOS | `PRODUCT_BUNDLE_IDENTIFIER` in `apps/ios/project.yml` | `com.sunveda.healthapp` |
| iOS tests | `PRODUCT_BUNDLE_IDENTIFIER` | `com.sunveda.healthapp.tests` |
| Android | `applicationId` / `namespace` in `apps/android/app/build.gradle.kts` | `com.sunveda.healthapp` |

Changing the identifier after TestFlight or Play internal enrollment orphans the listing. Do not ship a different id “just for staging.”

## Secrets and signing material

Do **not** commit certificates, provisioning profiles, upload keystores, API keys, crash DSNs, or filled `.env` files. Native CI builds iOS with `CODE_SIGNING_ALLOWED=NO`. Inject signing and runtime values from a managed secret store at build time. See `.gitignore` and `.env.example`.

## TestFlight (iOS)

Complete before uploading a build. Ownership of each Apple account is TBD with the product owner.

- [ ] Apple Developer Program membership for the shipping organization (owner TBD)
- [ ] App Store Connect app record whose bundle ID is `com.sunveda.healthapp`
- [ ] Signing: development + distribution certificates and an app App Store / ad hoc profile, held outside this repository
- [ ] Xcode team and signing settings supplied locally or via CI secrets — not in `project.yml`
- [ ] TestFlight internal group created; tester invitations sent by the account owner
- [ ] Privacy Nutrition labels and App Privacy details drafted with product/legal (copy is not in this repo yet)
- [ ] Export compliance, encryption, and health-data questionnaire answers reviewed — do not guess
- [ ] Identity, HealthKit, NFC, and associated-domain entitlements stay **off** until those stages are approved (current stubs are NotConfigured)

CI runs the unit and UI suites on an available iPhone simulator, preferring iPhone 15. Draft PRs start on `macos-15-intel` and ready PRs on `macos-15`. The second attempt switches queues and later PR attempts use Intel. Pushes to `main` always use `macos-15`. Both check an unsigned device build. TestFlight still requires a signed build.

## Play internal track (Android)

Complete before promoting an App Bundle. Play Console ownership is TBD with the product owner.

- [ ] Google Play Console developer account for the shipping organization (owner TBD)
- [ ] Application created with application id `com.sunveda.healthapp`
- [ ] Play App Signing enrolled; upload keystore stored in a secret manager, never in Git
- [ ] Internal testing track created; testers added by the account owner
- [ ] `assembleDebug` / unit tests in Native CI are not a substitute for a signed AAB
- [ ] Data safety form drafted with product/legal; Health Connect and identity scopes stay undeclared until those stages
- [ ] Release signing config remains out of `build.gradle.kts` until secrets exist

## Native package checks

**BUILT.** Native CI checks both debug packages against the synthetic expense catalog and checks its absence from the unsigned iPhoneOS app, Android APK and every module of the [unsigned Android App Bundle](development.md#android-release-packages). Before distribution, repeat the check on the final signed artifacts.

**Unsigned metadata checks.** Native CI requires the expected app ID in the Android release APK and iPhoneOS app. Both packages must report version `0.1.0` and build `1`. The iPhoneOS app requires iOS 17.0. Android declares minimum API 26 and target API 37. The Android manifest must disable backups and debugging and rejects requests for Health Connect, body sensors, activity recognition, NFC, biometrics, camera, audio recording and media access. The iOS app must omit privacy usage prompts and sign-in URL handlers while those integrations are on hold. [How to rerun the checks](development.md#release-metadata).

- [ ] Record [compact iPhone VoiceOver results](accessibility-localization.md#compact-iphone-with-voiceover) for the Debug samples separately from Release navigation. Verify that sample entry points are absent in Release.
- [ ] Check the launch screen on a cold start and rotate the app on iPhone and iPad. Confirm that labels and actions remain accessible in portrait and landscape. The simulator checks the sample year picker, confirmation, preview and dismissal across rotations. The unsigned package check verifies the generated launch screen and orientation settings. Record physical device results separately.
- [ ] Recheck the final signed artifacts, including iOS entitlements, Android split manifests and distribution profiles. The unsigned checks cannot verify these.
- [ ] Verify that the [debug wellness walkthrough](development.md#debug-wellness-walkthrough) is absent from both release apps. Check the Health tab and inspect translated or transformed sample strings separately.
- [ ] Run the [iOS resource check](development.md#ios-release-resources) on the signed app and inspect resources outside the [ZIP and gzip checks](development.md#compressed-resources) and copies with changed or escaped case IDs from `expense-review-samples.json`. Block distribution on failure or if samples are present.
- [ ] Repeat the [Android release check](development.md#android-release-packages) with the release APK and signed Android App Bundle. Inspect archives outside the [ZIP and gzip checks](development.md#compressed-resources), transformed case IDs and Play-generated splits. Block distribution if the debug catalog or any individual sample remains.

## Native CI (known iOS simulator risk)

GitHub-hosted `macos-14` images have drifted between Xcode 15 runtimes (`iPhone 15`) and later images that may omit that exact device name, or advertise several OS versions under the same name. A hardcoded `-destination 'platform=iOS Simulator,name=iPhone 15'` can fail destination matching even when simulators exist.

**Mitigation (does not weaken gates):** `scripts/ios_simulator_destination.py` resolves a **concrete** available iPhone running the deployment target or later (prefer `iPhone 15`, else another available iPhone) and prints `platform=iOS Simulator,id=<udid>`. `xcodebuild test` still runs. There is no fallback to `generic/platform=iOS Simulator`, which cannot execute tests.

If the resolver exits non-zero, the iOS job must fail. Do not skip tests to paper over a missing runtime.

## Privacy incident readiness before real-user rollout

- [ ] Product and engineering identify the private reporting route, accountable incident and release owners, and the privacy/legal escalation contact.
- [ ] Record the [synthetic tabletop](security/incident-response.md) outcome, including who can restrict a shared artifact and authorize resuming distribution.

## Still blocked (do not treat this checklist as unblocking)

- Official IdP / My Number registration, OIDC/PKCE, and guessed issuer URLs
- HealthKit / Health Connect / NFC / biometrics / Keychain production wiring
- Clinical document picker, upload SDKs, object-storage URLs, and malware-scanner vendors
- Backend clients, crash DSNs, and AI
- App Store / Play production submission and legal notices
