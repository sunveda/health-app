# S3 shared contract expansion plan

**Draft for review, 2026-11-29.** The current shared payload requires identity, wellness sync and medical expenses together. Identity requires a pairwise subject and a verification time. A signed-out screen therefore cannot construct a valid portal response from its local adapter states. Home can display the local availability of each capability without synthesizing a subject or a verification timestamp. [Current schema](../packages/contracts/schemas/portal.json) · [Home screen states](mvp-screens.md)

## Changes by stage

| Stage | Contract decision before implementation | Acceptance example |
| --- | --- | --- |
| Identity | Use the approved provider documentation and registration to establish the session boundary. Keep provider credentials in the identity component. Choose how a client obtains the verified identity summary only after the approved flow succeeds. | A synthetic verified identity satisfies the current identity shape. A signed-out or expired session cannot expose a previous user's summary. A blocked adapter leaves Home signed out. |
| Wellness | Map each native adapter to the existing platform, status and last-sync fields. A future measurement batch needs a separate consent and purpose review. The web client needs an explicit unavailable state when it has no native data source. | Exercise both native platforms. On a fresh installation, a disabled connection has no successful sync time. A denied permission cannot appear connected. Opening the web client does not select a native platform on the user's behalf. |
| Clinical | Specify the document-status contract independently of the existing aggregate. Use the clinical baseline to map user-visible states before defining a transport. Review storage, deletion and retention before introducing a document reference. | The disabled adapter creates no document. A quarantined document has no readable content. Test an unavailable scanner, a rejected upload and deletion using synthetic references. |
| Expenses | Retain the existing year, integer yen amount and calculation status. Compare any proposed export envelope against the synthetic domain cases. Specify how the user previews and confirms an export separately from calculating its totals. | Use the documented-consultation fixture for a ready result and a review-required fixture for an incomplete case. Opening a preview produces no export. |
| AI | Revisit a separate summary contract only if the deferred feature resumes under ADR-0012. | The existing portal payload can be read without an AI response. |

See the [staging plan](technical-spec.md), [wellness baseline](wellness-baseline.md), [clinical baseline](clinical-baseline.md), [expense fixtures](../packages/domain/fixtures/medical-expenses.json) and [AI decision](adr/0012-ai-deferred.md).

## Compatibility and evidence

The current schema closes its root and each nested object with `additionalProperties: false`. Even an optional new field can invalidate a response for an older strict reader. The producer can continue emitting the old shape while a separate resource or version introduces new data. Select the migration route before a producer starts sending the field. Keep both contracts available through client migration. [Versioning policy](architecture/api-contracts.md)

For each proposed change, record the producer, consuming screen, field purpose and classification. Include a valid synthetic payload for each supported version and a rejected payload for each changed constraint. Run schema validation on both versions and exercise how older clients present unavailable or unfamiliar values. For example, an unfamiliar wellness status must never render as a successful connection. CI validates the current schema, accepts synthetic iOS and Android payloads and rejects malformed examples, including unknown fields and invalid timestamps. Consumer behavior still needs a client-level test when a consuming feature is implemented. [Privacy baseline](privacy-baseline.md) · [Development guide](development.md)

The first decision for review is whether signed-out and partly available screens need a shared summary resource or can continue composing local states. Capture the decision and its compatibility examples before changing the aggregate.
