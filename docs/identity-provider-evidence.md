# S6 · My Number sign-in evidence and acceptance criteria

**Draft, 2026-11-29. Live identity integration is blocked.** The Digital Agency publishes an implementation guide and a private-business API reference. The guide describes a browser-initiated authentication flow. The project still needs evidence of its own registration, approved client environments, permitted data use and assurance level. A successful local demo cannot establish any of these. [Digital Agency implementation guide](https://developers.digital.go.jp/documents/auth-and-sign/implement-guideline/) · [Private-business API reference](https://developers.digital.go.jp/documents/auth-and-sign/authserver/)

## Evidence to record before wiring a client

| Question | Evidence for the project record | Who checks it |
| --- | --- | --- |
| Which service and environment can the app use? | Reference to the relying-party registration, enabled environments, agreed purpose and responsible operator. Keep credentials in the approved secret store. | Product owner and registration contact |
| How does the user return to the right client? | For iOS, Android and web separately, record the applicable guide section, registered return route and session owner. Confirm browser support and financial terms for this relying party before selecting the first branch of the web auth decision. | Platform leads |
| What does a successful authentication establish? | Record the documented meaning and lifetime of the subject identifier and assurance signal, including what happens across device changes and credential renewals. Determine whether an existing account may be linked. | Identity, security and privacy reviewers |
| Which fields may reach the portal? | Map each proposed field to its purpose, consumer and retention. Resolve the approved subject representation and verification time before changing the shared contract. Keep the individual number, PIN and card contents out of portal records and logs. | Product and privacy reviewers |
| How will the team demonstrate the flow? | Identify the registered test environment, applicable test facility, approved scenarios and evidence location. Retain a result and sanitized reference. Keep callback addresses containing parameters, screenshots with personal data and credentials out of the review. | Engineering and release owner |

The repository reserves the names `HEALTH_APP_OIDC_ISSUER`, `HEALTH_APP_OIDC_CLIENT_ID` and `HEALTH_APP_OIDC_REDIRECT_URI`. Each value must come from the approved environment. Web sessions belong to the BFF. The accepted web decision tree also considers passkeys and email OTP. An app-account session from either fallback leaves My Number verification pending and cannot open features requiring that assurance. [Configuration template](../.env.example) · [Identity decision](adr/0004-identity-blocked.md) · [Web authentication decision](adr/0010-web-auth-strategy.md)

## Acceptance scenarios

| Scenario | Expected outcome | How to verify |
| --- | --- | --- |
| Fresh install or missing configuration | The native Identity screen shows its unavailable state. Home can still present local capability states. No subject or verification timestamp is synthesized. | Exercise both shipping composition roots and inspect their stub results. |
| User cancels or returns after expiry | The attempt finishes signed out. The user can start a fresh attempt without resuming the old one. | Use a synthetic adapter in client tests once the spec is approved. |
| Callback belongs to a different attempt or is delivered twice | Only the original valid attempt can establish its session once. Any later delivery cannot replace that session or create another one. | Use synthetic attempts in adapter tests. Reserve provider interoperability for the registered test environment. |
| Two people use the same device | After sign-out the second session cannot see the first person's subject or protected screens. | Test sign-out, restart and sign-in with two synthetic subjects after contract approval. |
| Web user signs in with an app-account fallback | The UI names that method. My Number verification stays pending, including after refresh. | Exercise the BFF session and a verification-gated route when the web client exists. |
| Registered provider test succeeds | Record platform, environment and outcome. Verify the agreed subject and assurance interpretation before enabling identity-dependent access. | Use only the test facility approved for the registration. The Agency documents a test-card alternative. [Test-card guidance](https://developers.digital.go.jp/documents/auth-and-sign/testcard_alternative/) |

In the web portal, expand **本人確認の利用状況を確認する** on Home and follow **設定で理由を確認する**. Settings explains the registration and review still needed, and links to the two identity purposes. Opening or dismissing the explanation requires no credentials. This exercises the unavailable state. The fallback-session and registered-provider scenarios above still require their respective integrations.

Today the native clients inject `NotConfiguredIdentitySession`. The synthetic scenarios above describe future acceptance checks. Project registration, platform-specific evidence, legal review, threat-model review and owner approval remain open. [iOS composition root](../apps/ios/HealthApp/Core/CompositionRoot.swift) · [Android composition root](../apps/android/app/src/main/java/com/sunveda/healthapp/platform/CompositionRoot.kt) · [Shared contract plan](contract-expansion-plan.md)
