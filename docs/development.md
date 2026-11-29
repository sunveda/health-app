# Development and test guide

**Last updated:** 2026-10-17. Commands below are the ones used by `.github/workflows/native-ci.yml`, `.github/workflows/web-ci.yml` or documented in the repo READMEs. Web app items are **PLANNED** (`apps/web` does not exist yet); web CI gates are **BUILT** and conditional.

Docs-first mode applies ([ADR-0005](adr/0005-docs-first.md)): no feature coding until the SPEC.md row is owner-approved.

## 1. Prerequisites (from the actual toolchain)

| Area | Requirement |
|---|---|
| Python | Python 3 (CI uses `python3` on ubuntu-latest). Portal schema tests use the isolated dependencies in `packages/contracts/requirements.txt`. Other Python checks use the standard library. |
| iOS | macOS, Xcode 15+, [XcodeGen](https://github.com/yonaskolb/XcodeGen) (`brew install xcodegen`); iOS 17.0 deployment target, Swift 5.9 |
| Android | JDK 17 (Temurin in CI), Android SDK (compile/target 37, min 26), Gradle wrapper 9.7.1, AGP 9.4.0, Kotlin Compose plugin 2.4.10 |
| Workspace | pnpm 10.12.1 (`packageManager`), Node for workspace tooling (Prettier ^3.6, TypeScript ^5.9 dev deps) |
| Web (PLANNED) | Node LTS + pnpm; Next.js per [ADR-0008](adr/0008-web-client-stack.md) (Accepted); hosting [ADR-0011](adr/0011-hosting-vercel-neon.md) |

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
git diff --check

# forbidden-pattern gate
python3 scripts/check-forbidden-patterns.py

# domain eligibility tests
python3 -m unittest discover -s packages/domain -t packages/domain -p 'test_*.py'

# iOS simulator destination resolver tests
python3 -m unittest discover -s scripts -t scripts -p 'test_ios_simulator_destination.py'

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
"$portal_env/bin/python" packages/contracts/test_portal_contract.py -v
```

### Android

```bash
cd apps/android
./gradlew --no-daemon test assembleDebug
```

The checked-in wrapper selects the same Gradle distribution as CI.

### iOS (macOS)

```bash
cd apps/ios
xcodegen generate --spec project.yml
DESTINATION="$(python3 ../../scripts/ios_simulator_destination.py)"
xcodebuild -project HealthApp.xcodeproj -scheme HealthApp -sdk iphonesimulator \
  -destination "${DESTINATION}" CODE_SIGNING_ALLOWED=NO test
```

Never use `generic/platform=iOS Simulator` for tests; it cannot run them.

### Workspace scripts

`pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm format:check` exist in the root `package.json` and run `pnpm -r` across packages. No workspace package currently defines these scripts, so they are effectively no-ops; they are not part of CI.

### Web (PLANNED)

The app does not exist, so there are no app commands yet. **The web CI gates do exist** and are conditional: `.github/workflows/web-ci.yml` always runs the checker tests and `scripts/check-web-patterns.py`; once `apps/web/package.json` exists it also runs `pnpm install --frozen-lockfile --ignore-scripts`, `pnpm audit --prod --audit-level=high`, and the app's `typecheck`, `lint`, `test`, `build` scripts (all four scripts must exist and succeed). Playwright E2E is a later addition. Do not scaffold `apps/web` before the owner approves the matching SPEC rows and Identity/clinical stages stay behind `NotConfigured`.

Web conventions: SDKs for auth (WebAuthn/OIDC/email), Postgres and object storage may be imported **only** under `apps/web/src/core/`; stub adapters are constructed **only** in `apps/web/src/core/composition-root.ts`; Preview and local environments use synthetic data and separate credentials; never commit `.env*` files except `.env.example`.

## 3. S15 testing evidence by stage

Native CI and Web CI run on pull requests and pushes to `main`. Use the results on the candidate commit when reviewing a change.

| Stage | Evidence for review | Limits |
|---|---|---|
| Current scaffold | **Built.** The contracts job parses fixture JSON, validates portal examples against the schema, checks forbidden patterns and runs the domain and simulator resolver tests. Android and iOS both depend on this job. | Fixtures exercise synthetic inputs. A contracts failure prevents both native jobs from starting. |
| Native clients | **Built.** Android runs unit tests and builds the debug APK. iOS runs unsigned tests on an available iPhone simulator selected by UDID. | Device permission dialogs, accessibility on hardware, signing and store installation need separate evidence. |
| Web client absent | **Built.** The web pattern checker tests run on every change. CI records the skipped install, audit and build when the manifest is absent. | A green web job at this stage offers no client build evidence. |
| First web client and later changes | **Planned client, built gate.** With the manifest present, CI installs from the frozen lockfile, audits production dependencies and runs `typecheck`, `lint`, `test` and `build` in the client directory. Each script must exist and exit successfully. | Browser journeys and accessibility testing still need coverage once screens exist. |
| Internal distribution | **Planned.** Collect signed-build and installation evidence for the chosen track using the [release checklist](release-checklist.md). Record the build identifier and the platform tested. | Simulator or debug jobs alone leave distribution unverified. |

For acceptance of the web gate, a synthetic client with four successful scripts should pass. Remove each script in turn and expect failure. Make a present script exit unsuccessfully and expect failure before later scripts execute. The absent-client case should still run the checker tests.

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
