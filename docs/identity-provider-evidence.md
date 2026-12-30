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

## Review the proposed Settings copy offline

Open the [Japanese identity status examples](prototypes/identity-status.html) directly from the checkout. This is a copy review for S6 and S14. Only the unavailable screen represents the current product. The other cards illustrate proposed outcomes for discussion. There is no provider flow, session, account lookup or verified state.

1. Start on **現在の設定**. Check the unavailable message against the [Japanese copy baseline](accessibility-localization.md). There must be no request for card or account details.
2. Compare cancellation, expiry and a reply to another attempt. Each case should remain signed out and explain why. The sample cannot authorize access.
3. Compare the two hypothetical app-account methods in [ADR-0010](adr/0010-web-auth-strategy.md). Confirm the method is named and My Number verification remains pending. Try **再表示した場合**. The example must still deny access to features requiring verification.
4. Choose **サインアウト後の表示**. All details of the prior method should disappear. Reset the examples with the keyboard. Hiding or reloading the page also returns to the unavailable example.

Check focus, status announcements and wrapping at 320 CSS pixels with double text size. Obtain Japanese copy review before release. Passing this exercise supplies no evidence of registration or assurance.

## Acceptance scenarios

| Scenario | Expected outcome | How to verify |
| --- | --- | --- |
| Fresh install or missing configuration | The native Identity screen shows its unavailable state. Home can still present local capability states. No subject or verification timestamp is synthesized. | Exercise both shipping composition roots and inspect their stub results. |
| User cancels or returns after expiry | The attempt finishes signed out. The user can start a fresh attempt without resuming the old one. | Use a synthetic adapter in client tests once the spec is approved. |
| Callback belongs to a different attempt or is delivered twice | Only the original valid attempt can establish its session once. Any later delivery cannot replace that session or create another one. | Use synthetic attempts in adapter tests. Reserve provider interoperability for the registered test environment. |
| Two people use the same device | After sign-out the second session cannot see the first person's subject or protected screens. | Test sign-out, restart and sign-in with two synthetic subjects after contract approval. |
| Web user signs in with an app-account fallback | The UI names that method. My Number verification stays pending, including after refresh. | Exercise the BFF session and a verification-gated route when the web client exists. |
| Registered provider test succeeds | Record platform, environment and outcome. Verify the agreed subject and assurance interpretation before enabling identity-dependent access. | Use only the test facility approved for the registration. The Agency documents a test-card alternative. [Test-card guidance](https://developers.digital.go.jp/documents/auth-and-sign/testcard_alternative/) |

Today the native clients inject `NotConfiguredIdentitySession`. The synthetic scenarios above describe future acceptance checks. Project registration, platform-specific evidence, legal review, threat-model review and owner approval remain open. [iOS composition root](../apps/ios/HealthApp/Core/CompositionRoot.swift) · [Android composition root](../apps/android/app/src/main/java/com/sunveda/healthapp/platform/CompositionRoot.kt) · [Shared contract plan](contract-expansion-plan.md)
