# S11 backend service boundaries

**Draft for review.** The native apps currently use local adapters. The shared portal contract and synthetic fixtures exist today. The backend below is planned. ADR-0011 places the web backend-for-frontend (BFF) and API on Vercel Functions, structured records in Neon Postgres and clinical bytes in private storage. The services can share a deployment while enforcing their own access rules. [Hosting decision](../adr/0011-hosting-vercel-neon.md) · [Current stack](../STACK.md)

## Who can read and write each record

| Responsibility | Authoritative records | Access and failure behavior |
|---|---|---|
| Session and identity | Server-side session and the resident’s identity link, including verification evidence when available | The BFF resolves the signed-in resident before accessing private data. Native clients need an approved session mechanism. A fallback web session grants only its approved capabilities. A verified identity date requires provider evidence. [Identity evidence](../identity-provider-evidence.md) |
| Consent and wellness | Purpose-specific consent decisions and, if sync is enabled and separately authorized, the approved measurements and sync state | Device permission enables the local read. Server sync requires the current resident’s consent for that purpose at write time, including on retries. A withdrawn purpose closes the write path. [Wellness baseline](../wellness-baseline.md) |
| Clinical documents | Owner, document revision and processing status in Postgres. Private file bytes in quarantine or approved storage | A scan result applies only to its document revision. Reading requires an owner check and a readable state. Deletion immediately closes reads while object cleanup completes or retries. [Document lifecycle](../clinical-baseline.md) |
| Expenses and exports | Expense case, lines and the rules version used for evaluation. A confirmed export refers to the reviewed case revision and destination | The Expenses service can compute a preview. Only the Exports service may release the confirmed artifact. It must resolve an uncertain delivery outcome before retrying. The destination remains a product decision. [Preview and confirmation](../expense-preview.md) |
| Operations | Minimal audit events and opaque correlation IDs | Record the operation, outcome and timing needed to investigate a failure. Keep identity attributes, measurements, file contents, expense details and credentials out of operational telemetry. [Privacy baseline](../privacy-baseline.md) |

The BFF should compose only the fields a screen needs. The current portal schema requires identity, wellness and expense sections together. If identity evidence is unavailable, keep the affected screen in its unavailable state. Partial availability needs the compatibility decision in S3. [Contract expansion plan](../contract-expansion-plan.md)

## Synthetic acceptance cases

These cases describe observations to collect when the corresponding adapters exist. Use two synthetic residents, an in-memory metadata store and simulated dependency outcomes.

| Exercise | Expected evidence |
|---|---|
| Switch from resident A to B while A’s summary request is pending, then finish A’s request | B’s screen shows none of A’s fields. Reading A’s document or expense case with B’s session returns no private metadata or bytes. |
| Queue a wellness batch, withdraw its sync purpose, then retry | The stored measurement count is unchanged, the last-success timestamp does not advance and the affected screen explains that sync is unavailable. |
| Delete a quarantined document while its scan is pending. Fail the first storage cleanup and then deliver a clean scan result | Read access stays closed. Cleanup can retry against the same object revision. The record shows completion only after the required cleanup succeeds. |
| Confirm a ready expense preview and lose the response, then repeat the action | The same confirmation resolves to one artifact or one delivery. Changing the reviewed case, rules or destination requires a fresh preview. |
| Make the identity provider unavailable during a portal read | The client presents the blocked capability. The response contains no invented verification evidence. Logs contain only the permitted operational fields. |

The next implementation decision is how to persist a pending export or deletion alongside its work request so it can survive a worker restart. A synthetic restart exercise should prove the recovery behavior before selecting a queue or job runner. Key custody, private storage access, residency and retention still need their project-specific decisions. [Hosting review](hosting-and-compliance.md) · [Service operations](api-contracts.md)
