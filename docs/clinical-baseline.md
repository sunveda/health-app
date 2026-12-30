# Clinical baseline (upload/review stubs)

This note is the Clinical capability record for the native clients. It describes intended later pipeline stages, that real upload and document-picker wiring is deferred, and the NotConfigured posture. It does **not** complete Clinical, Identity, Wellness, or legal review.

Related: [`architecture.md`](architecture.md), [`privacy-baseline.md`](privacy-baseline.md), [`security.md`](security.md), [`wellness-baseline.md`](wellness-baseline.md).

## Status of this slice

CompositionRoot wires `ClinicalDocumentPipeline`, `ReportUploadClient`, `FileValidation`, and `QuarantineStore` as **NotConfigured** (with matching Unavailable stubs for tests). Feature modules read availability and failure state from those adapters. They must not import document pickers, request files or photo permissions, open a network session, or persist report bytes.

| Item | This slice | Not in this slice |
|---|---|---|
| Adapter surface | Availability, last failure, rejected select / validate / quarantine / upload / review / delete | Live document picker, resumable transfer, server processing |
| Document picker | Mentioned only behind the pipeline adapter; stubs never present it | `UIDocumentPickerViewController`, `ACTION_OPEN_DOCUMENT`, photo-library sheets |
| Validation | Interface only; no byte inspection | MIME sniffing, vendor malware scanners, content extraction |
| Quarantine | Interface only; stores nothing | On-device holding of real or synthetic report files |
| Upload | Interface only; no URL, bucket, or SDK | AWS / GCS / Firebase Storage clients, resumable multipart transfer |
| Review / deletion | Interface only; no documents to show or erase | Extraction, summarization, retention-policy deletion |
| Fixtures | None required; tests use synthetic ids only | Real medical documents, diagnoses, or filenames that encode them |

Identity remains blocked on IdP / legal review. Wellness remains NotConfigured kit stubs. This slice does not unblock OIDC, NFC, biometrics, Keychain/Keystore, HealthKit, Health Connect, backend clients, or Expenses deepening.

## Intended later pipeline stages

Engineering stage identifiers used by the stubs: `selection`, `validation`, `quarantine`, `upload`, `review`, `deletion`. Stubs never advance these. There is **no** clinical wire contract in `packages/contracts` yet and no invented upload URL.

When a later slice implements the pipeline, the intended order is:

1. **Selection** — user chooses a report through a Core/platform picker adapter after purpose-tied UX. No permission prompt until that adapter is reviewed.
2. **Validation** — client-side type and size checks before anything is stored. Principles only: enforce an allowlist and a maximum size; reject archives and executables; never log contents. Exact byte limits and type lists are TBD with product/security. Do not require a named MIME or malware-scanner vendor here.
3. **Quarantine** — hold metadata (and later, encrypted bytes) locally until upload is approved. Quarantine is not a cache of extracted diagnoses.
4. **Upload** — encrypted in transit, through the BFF/API (web and native) into a **private** object store quarantine prefix; short-lived signed URLs or authenticated streaming only, never public URLs. Web upload is in MVP scope but fail closed until security review. Do not invent storage hosts or URLs in the client; see [threat-model §2.5](security/threat-model.md).
5. **Review** — user-facing review of what was accepted before extraction or AI. Contents stay unloggable (see privacy baseline).
6. **Deletion** — user-initiated delete plus retention-policy delete; both must be testable before the Clinical stage can exit.

Server-side malware scanning, redaction, and extraction are backend concerns. This note does not pick a scanner product or a bucket name.

## Proposed document status and review

S8 draft for owner and security review, 2026-11-29. Home and Settings show capability availability. Once Clinical is enabled, Health can also show the signed-in owner's individual document status. A capability can be ready while a particular document is still awaiting a scan. Keep these two states separate when designing the future contract. The descriptions below are observable outcomes, with transport names still open. [Shared contract expansion plan](contract-expansion-plan.md) · [Planned API rules](architecture/api-contracts.md#9-clinical-upload-contract-rules-web-and-native)

| Event | What the owner sees | What the service may do |
| --- | --- | --- |
| Cancel selection or fail local validation | Return to Health, or explain that the selected file cannot be accepted | Discard transient selection. No upload session is needed. |
| Authorized transfer starts, then the connection drops | Show incomplete transfer and a retry action while the session is valid | Bind the retry to the same owner and document. Discard abandoned partial data under the agreed cleanup policy. |
| Transfer completes and the server accepts its size and type | Show that checks are in progress | Finalize once into private quarantine. A repeated finalize returns the existing outcome. Only validation and scanning components may access quarantined bytes. |
| Scan rejects the document or returns an error | Show a generic failure with no preview | Delete the quarantined object. Keep access closed if cleanup needs a retry. |
| Scan succeeds for this exact object revision | Offer the owner a review action | Recheck session and ownership before issuing private read access. A clean scan alone grants no downstream processing permission. |
| Owner explicitly confirms review | Show reviewed status on subsequent visits | Save one confirmation for the reviewed revision. An interrupted confirmation can be retried. Extraction requires its own approved purpose. AI is deferred. |
| Owner requests deletion, or retention expires | Remove access immediately. Distinguish cleanup in progress from completed removal. | Invalidate access, cancel pending work, and remove active objects, partial copies, metadata and any derived records. Retry partial cleanup. A late scan or confirmation must never restore access. |

Deletion includes outstanding read authorizations. The delivery design must demonstrate that a previously issued read handle stops serving the document after deletion starts. Where a private storage provider cannot revoke a signed read URL, use authenticated streaming with a fresh access check. Backup expiry and any deletion handling after restoration need a documented policy before making a promise about erasure from backups. [Clinical threat model](security/threat-model.md#25-clinical-upload-web-and-native-in-mvp-scope-fail-closed-until-security-review)

## Synthetic acceptance scenarios

Run these scenarios on iOS, Android and the planned web client when the corresponding adapters exist. Use opaque test references such as `doc-a`, two synthetic accounts and simulated scan outcomes. The cases require no patient file.

| Scenario | Observation required |
| --- | --- |
| Disabled capability | Open Health and request selection. No picker, permission prompt, network request or document reference appears. |
| Interrupted transfer | Lose the finalize response and retry. Exactly one document enters quarantine. An expired upload authorization cannot extend or finalize a transfer. |
| Session change during transfer | Leave before transfer completion or after a lost acknowledgement. Another account cannot see the receipt. Returning to the original account must not revive the old upload grant. |
| Validation or scanner failure | Simulate a size mismatch, a rejected scan and a scanner error separately. Each leaves the file unreadable. Rejected bytes are removed, with cleanup retried on failure. |
| Review and ownership | Before the scan completes, neither account can open the document. After a clean scan, only the owner can view and confirm the exact revision. The other account cannot discover it through status, download, confirmation or deletion. |
| Session change | Sign out with a review screen open and sign in as the other account. The previous document disappears, and opening the old handle grants no access. |
| Delete during scanning | Delete, then deliver a delayed clean result and repeat the deletion request. Access stays closed and cleanup converges on one removal. Repeat with retention expiry as the initiating event. |
| Partial removal | Simulate an object-store deletion failure after access has closed. The UI cannot report completion prematurely. Retry removes the remaining object. A restore exercise must verify that deleted documents do not reappear in the active service. |

Product and security still need to choose allowed types, byte limits and the scan service. Product and legal still need to agree on retention for partial transfers, active documents and backups, and the wording shown during deletion. Record the decisions with the owner before enabling the adapters. [Product open questions](product-spec.md) · [Privacy baseline](privacy-baseline.md)

### Run the offline acceptance exercise

From the repository root, run either trace or the scenario suite.

```sh
python3 packages/domain/clinical_exercise.py
python3 packages/domain/clinical_exercise.py --rescan
python3 -m unittest discover -s packages/domain -p 'test_clinical_exercise.py' -v
```

The default trace follows one synthetic revision from a clean scan through deletion, a failed cleanup, a retry and a simulated restore from an older backup. Each JSON line reports the owner's visible status, whether the original review handle still works, and whether an object marker remains. At `cleanup_interrupted` and `restore_before_cleanup`, the marker is present and the handle is closed. The final retry clears the marker.

Use `--rescan` to repeat the [previous viewing permission check](#try-a-previous-read-permission) for document A without deleting it. The backup represents the same revision waiting for a scan. Restoring it closes the previous permission, even in the same session. At `rescanned`, the sample is ready again but `oldHandleReadable` stays false. At `reopened`, only `freshHandleReadable` is true. This exercise excludes rejected, confirmed and removed revisions from this replay. The browser walkthrough also shows an unaffected document B.

The suite exercises the seven scenarios above with two synthetic accounts. It also verifies the trace. The fixture runs in process memory with size markers, a logical clock and simulated scanner outcomes. It retains the deletion record outside the restored snapshot. That separation is an assumption for the production recovery design to validate. Provider scanning, storage recovery, measurable expiry and deletion guarantees, and client integration need their own acceptance evidence.

## NotConfigured posture

`ClinicalDocumentPipeline.requestDocumentSelection` fails with not configured / unavailable and must not present a system picker or request permissions. `FileValidation.validate`, `QuarantineStore` writes and lists, `ReportUploadClient.upload`, and pipeline review/delete fail the same way.

Screens should treat NotConfigured status as the “Not configured” user-visible path. Do not infer picker or storage availability from device APIs.

When real adapters are reviewed later, only CompositionRoot may construct them. Feature modules must not branch on compile-time picker, upload-SDK, or storage imports.

## Exit criteria for the real Clinical stage

When upload/review is implemented, exit criteria are:

1. Secure upload (encrypted in transit, resumable, authorized) with no hardcoded object-storage URLs in the client.
2. File validation (type/size; plus server-side scanning once a reviewed service exists) before processing.
3. Quarantine of untrusted files until validation completes.
4. User review of accepted reports before extraction or downstream use.
5. Deletion that the user can invoke, covered by tests, aligned with the retention policy once product/legal set it.
6. Keep adapters behind CompositionRoot; feature screens never import document pickers or upload SDKs.
7. Log event names only; never log report bytes, extracted text, diagnoses, or identifying filenames.

This stub slice records those criteria. It does not satisfy them by pretending an upload pipeline exists.

## Surface mapping

There is no `clinicalDocument` object in `packages/contracts` yet. Pure mappers translate adapter snapshots to a local surface status for shells:

- Not configured (or a not-configured failure) → `not_configured`
- Unavailable (or an unavailable failure) → `unavailable`
- Ready, no failure, no active stage → `idle`
- Ready, no failure, an active stage → `in_progress`
- Otherwise → `not_configured`

Stubs therefore map to `not_configured`. No backend upload client is implied.

## UI

Health and Settings shells (and a Home status line) read adapter status and show “Not configured”. Tab structure is unchanged: Home / Health / Expenses / Settings. There is no Clinical tab. Do not infer upload readiness from device APIs.

## Try the synthetic document in the web portal

Under **健康 → 架空の文書で確認と削除を試す**, start with a single quarantined sample. Try a successful scan, open revision 1 as the sample owner, then switch to the other viewer. Returning to the owner requires reopening the revision before confirming review. The owner can reopen the confirmed revision for reading until deletion starts. A rejected scan or scanner error offers cleanup with the same generic message. Requesting deletion closes review immediately. Interrupt cleanup to see the pending status, then retry to complete removal.

The exercise holds a stage and a sample viewer in page memory. Reloading starts a fresh exercise. It uses no file bytes, credentials or delivery service. The Health tab continues to show the configured adapter status. Transfer authorization and provider integration require separate acceptance checks. The offline exercise below covers expiry and restore using a synthetic backup.

### Rehearse retention expiry and recovery from an older backup

Open the [offline Japanese retention and restore exercise](prototypes/clinical-retention.html). The synthetic backup contains two documents from before expiry. A is awaiting a scan and B is already available. Complete A’s scan and open it, then simulate expiry. Its contents disappear immediately and cleanup remains pending. You can also expire A while its scan is pending.

Restore the older backup and deliver the scan result again. The exercise checks a separate deletion record before publishing the restored rows or accepting the result. A stays inaccessible, B remains available, and a failed cleanup still needs a retry. Repeat the restore after cleanup succeeds. Reloading starts the exercise again. The exercise uses page memory and fictional labels. It sets no retention duration or backup-erasure deadline.


#### Retry cleanup of a restored copy

Complete removal of A in the [offline exercise](prototypes/clinical-retention.html). Leave B open and choose **復元したコピーの削除失敗を試す**. This variant restores the older snapshot while the simulated object store is unavailable. It corresponds to `restore_before_cleanup` in the Python trace. The deletion record still blocks publication of A. Its restored copy is awaiting cleanup, so the exercise must stop reporting completed removal. No second deletion request is needed.

Deliver a held scan, try an earlier read permission, restore the ordinary snapshot and switch sessions. None can make A readable or clear the pending copy. A rejected scan keeps the same generic rejection while the exercise shows the separate cleanup state. Choose **削除を再試行する** to clear the copy. The normal restore path assumes successful disposal of newly restored copies and preserves outstanding retries. Both paths use only page memory. The real storage adapter still needs a restore test with independent evidence of object removal.

#### Delay a scan result across a restore

Choose **文書 A の検査結果を保留する** while A is quarantined. Open B, then choose **保留した検査結果を届ける**. A becomes available and B stays on screen. A repeated delivery has no effect.

Restore the older backup and deliver the held result again. Even though A is back in quarantine, the old result must leave it there. Only a successful scan for the restored copy can release it. Repeat after deletion or expiry, including an interrupted cleanup and another restore. No delayed result can reopen A. Reloading discards the held result.

The fixture compares an in-memory version at inspection and delivery. A future adapter still needs to prove which exact document revision was scanned and that the result came from its trusted scanner.

#### Try a failed scan across a restore

In the offline retention exercise, hold A’s scan result, open B and choose **文書 A の検査で拒否を試す**. Repeat from a fresh page with **文書 A の検査でエラーを試す**. Both outcomes show the same message to the owner. A has no preview or review action. The status for the exercise reviewer distinguishes pending cleanup, interrupted cleanup and successful removal of the sample object. B stays available.

Interrupt cleanup and restore the pre-scan backup. Deliver the held success and try a new success. Neither may release A. Retry cleanup and restore again. The generic failure must remain visible after the sample object is gone. This exercise keeps a rejection marker outside its snapshot for the lifetime of the page. It sets no retention period and runs no scanner.

#### Retry a review confirmation

In the offline retention exercise, complete the scan and open A. Choose **確認の応答が届かない状態を試す**. The simulated service records one review, but the owner sees no confirmation. Use **前の確認を再試行する** twice. The reviewer count for this revision stays at one. Opening A alone never records a review. B can remain open during a retry for A.

Restore the old backup, scan A again and open it. Retrying the previous confirmation must leave the new revision unreviewed. Choose **文書 A の内容を確認した** to review this revision explicitly. Delete A or let it expire. A retry during cleanup or after restoring the backup must fail without reopening A. Only a generation marker survives for the retry demonstration. The exercise uses no document data or service.

#### Check review status without resubmitting

The owner sees a review status beside document A only after a successful scan. A new revision starts at **未確認**. After simulating a lost review reply, the visible status stays at **応答未確認** even if another document is opened. The separate verification count shows the exercise’s internal state.

Choose **文書 A の確認状況を照会する** to read the current status without sending another confirmation or opening a document. Expect **確認済み** and one record after the lost reply. Querying a fresh revision must still show **未確認** and zero records. A new owner session reads the current status again. Old permissions remain invalid. Quarantine, rejection and removal hide both the status and its lookup. This uses only the in-memory fixture.

#### Switch sessions during review

Open the [offline retention exercise](prototypes/clinical-retention.html), finish A’s scan, open A and simulate losing its confirmation reply. Under **見本の利用者**, choose **サインアウト**, then **別の利用者**. Neither view shows document names, statuses, confirmation history, cleanup controls or previously displayed contents. **前の閲覧許可を試す** gives the same refusal whether or not the owner had opened anything.

Return to **本人**. No document reopens. The sample service remembers one confirmation. Trying the previous read permission or retrying the old confirmation must fail even though this is the same person and revision. A fresh open works while the document remains available. Repeat after deletion during cleanup. Changing accounts must leave removal pending. Session changes have no effect on the simulated scanner’s revision check.

The selector is a fictional actor switch. The page stores no credentials and performs no sign-in. The markers only exercise the access rules in the [Python fixture](../packages/domain/test_clinical_exercise.py).

#### Confirm removal of document A

Open the [offline exercise](prototypes/clinical-retention.html), complete the scan and open document A. Choose **文書 A を削除する**. Focus starts on **キャンセル**. Read the consequences and cancel with that button or Escape. Focus returns to the original control. The document, its review and the previous read permission are unchanged. Repeat with a pending scan and confirm that cancellation leaves it pending.

Open the dialog again and leave the page. Returning to the owner view must require a fresh choice. A restore, scope change or automatic removal also dismisses the dialog. To proceed, choose **文書 A の削除を確定する**. Access ends immediately and cleanup becomes pending. Expiry and rejection still run without user confirmation. This is a synthetic document in page memory.

#### Retry a removal request during scanning

In the [offline exercise](prototypes/clinical-retention.html), hold the scan result before opening A, then open B. Choose deletion, select **削除の応答が届かない状態を試す** and confirm. A is immediately unavailable. Deliver the delayed result and choose **同じ削除要求を再送する**. The original cleanup is still in progress. Repeat with expiry as the initiating event.

Interrupt cleanup and resubmit the same request. It must still report that cleanup needs a retry. Only the separate cleanup retry can complete it. Resubmit after completion and verify A stays removed, the exercise still shows one removal record and B remains open. Restoring the backup or changing accounts clears the simulated request. A held scan cannot restore access. The in-memory record only demonstrates the expected behavior. A storage adapter still needs evidence of durable deduplication across retries.

#### Check a removal without sending it again

In the [offline retention exercise](prototypes/clinical-retention.html), open B and request deletion of A with the lost reply option. Choose **文書 A の削除状況を照会する** twice. The first lookup clears the uncertain reply. Both show pending cleanup with one submission and one removal record. B stays open. Interrupt cleanup and check again. The status now indicates a retry is needed. A lookup must never trigger cleanup or restore access.

Use the separate cleanup retry and check again to see completion. The send count stays at one until **同じ削除要求を再送する** is chosen. Only that action increments it, with no additional removal record. After an account change, leaving the page or restoring a backup, the previous request is no longer available for lookup. These checks use a fictional in-memory record. They cannot establish deletion in production.

#### Leave the retention exercise

Open the [offline retention exercise](prototypes/clinical-retention.html), finish the scan, open A and simulate losing the confirmation reply. Choose **見本からサインアウトする** or hide the tab. Returning to the same page, including a browser cache restore, leaves the exercise signed out. Choose **本人** explicitly. The single sample confirmation remains and no document opens. Retry the old read and confirmation, then open A with a fresh permission. Repeat after interrupting a deletion. The cleanup remains pending and A stays unavailable.

These transitions only simulate a session boundary in the standalone example. Selecting an actor cannot verify a person's identity. A full reload starts a new fictional exercise. Native authentication and uploads remain disabled.

#### Try a previous read permission

After opening A, open B and choose **前の閲覧許可で文書 A を開く**. The earlier permission still works. Restore the older backup and complete the scan again. Open B and retry the same permission. It must leave B on screen even though the regular button can open A again.

Open A normally to obtain a fresh permission. Choose **文書 A を削除する** followed by **文書 A の削除を確定する**, or choose **文書 A の保存期限を過ぎる**. Confirm the viewer clears immediately. Repeat the previous permission check during cleanup, after an interruption and after a successful retry. Include a backup restore and a late scan each time. B must remain readable throughout. Reloading clears all sample state.

This exercise models a read permission with an in-memory counter. An actual storage adapter still needs an independent test that an issued read handle stops returning bytes when removal starts.

### Rehearse an interrupted transfer confirmation

Open the [offline Japanese transfer exercise](prototypes/clinical-transfer.html). It starts with a fictional transfer whose bytes have already arrived. Simulate losing the reply to finalization, then confirm the same transfer again. The exercise keeps the receiver’s quarantine receipt separate from the reply on screen. The first accepted request creates one quarantine entry. Retries with valid authorization recover the same receipt.

Try **完了通知が相手に届かない状態を試す** before the first confirmation. The same missing reply can also mean the request never arrived. Choose **再送せずに完了記録を見る** to check without resubmitting. An empty record leaves sizes editable and creates no quarantine entry. Compare with a lost reply after processing. Reading an existing acceptance or rejection changes neither the count nor cleanup. A later missed request cannot erase that outcome. The lookup requires the original active permission. This is a rehearsal only and defines no service endpoint.

Expire the permission and try confirming again. The old permission cannot create an entry or retrieve the receipt. Reload and expire the permission before the first confirmation to verify the count stays at zero. The count is visible to the exercise reviewer for inspection. The page uses no file, network request, credential or provider API.

#### Start a fresh transfer example

Choose **見本を最初からやり直す** in the [offline exercise](prototypes/clinical-transfer.html) after a lost reply, during cleanup or while signed out. The original scenario ends. Focus moves to the expected size in a separate fictional owner session with a new sample permission. The count starts at zero. Check the completion record before confirming anything. It should be empty. Neither a held reply nor an unfinished discard decision can cross into the new example.

Repeat after switching users. Returning as the original owner within an example still leaves the old permission invalid. Restarting only resets this exercise and cannot authorize a real transfer or complete a deletion.

#### Rehearse a status check timeout

In the [offline transfer exercise](prototypes/clinical-transfer.html), simulate a lost completion reply. Hold the completion record check, then choose **完了記録の確認が時間切れになる場合を試す**. The timeout ends only that lookup. The reviewer can check the record again without resending the completion request. Deliver the older reply after the fresh check and verify that the displayed result stays current.

Repeat with a rejected size and a missed deletion request or lost deletion reply. Hold the deletion check and choose **削除結果の確認が時間切れになる場合を試す**. The timeout supplies no evidence that removal succeeded or failed. The retry action stays unavailable until a fresh check finds that removal is incomplete. A late reply cannot undo a newer result. The controls simulate elapsed time in the page and define no real service deadline.

#### Delay a transfer status reply

In the [offline exercise](prototypes/clinical-transfer.html), choose **完了記録の応答を保留する** before confirming the transfer. The simulated read finds no receipt yet. Confirm the transfer and then choose **保留した応答を受け取る**. The earlier empty result must leave the newer confirmation and quarantine count intact. Try again with a size mismatch. Neither the rejection nor cleanup changes.

A lookup never finalizes a transfer. After a lost confirmation reply, hold a lookup and deliver it without another action to inspect the existing receipt. A newer lookup, another completion attempt or a change of size makes the held result stale. Expiring the grant or leaving the session discards the pending result. Returning as the owner cannot recover it with the old grant. This exercise uses local buttons to control the order of delivery. It creates no files or network requests.

#### Switch sessions during a transfer

The proposed offline rule binds a transfer permission to the session that started it. Try **サインアウト** or **別の利用者に切り替える** before confirming, then retry the old permission. Repeat after a lost reply. The exercise hides the document details, reviewer counts and cleanup controls while away. Each old request gives the same generic refusal.

Choose **本人に戻る**. The reviewer can inspect the count again. Retrying the old permission cannot create or retrieve a receipt, even for the same person. A previously accepted sample still counts once. A rejected transfer can still be cleaned up. Reload to create a fresh example. This is a synthetic acceptance case. The production recovery flow remains undecided.

#### Leave the transfer exercise

In the same offline example, hide the tab with a discard question open. Return to the tab and check that the exercise is signed out. Returning as the owner requires a fresh discard decision. Repeat after a lost reply or interrupted cleanup. The old permission cannot retrieve the receipt, the accepted count stays at one for a successful transfer and unfinished cleanup still needs an explicit retry.

Hiding the page or restoring it from the browser’s back/forward cache also ends this simulated session. A full reload starts a new fictional transfer. This proposed behavior applies only to the offline exercise.

#### Check a transfer size mismatch

In the offline exercise choose the short or long transfer before confirming. The sample compares 7 or 9 received units with 8 declared units, using the same size markers as the [domain exercise](../packages/domain/clinical_exercise.py). These are fictional values and set no upload limit. Simulate a lost reply, then confirm again. The mismatch stays rejected, the original sizes stay fixed and the quarantine count stays at zero.

Choose **削除を中断する** and let the permission expire. Retry confirmation and verify the document stays unavailable. Use **削除を再試行する** to finish cleanup independently of that expired permission. The reviewer can observe the cleanup state separately. Completing cleanup cannot turn the rejection into a successful transfer. Reload to start a different example.

#### Check cleanup without repeating removal

In the offline transfer exercise, trigger a size mismatch or confirm discard of an unfinished transfer. In the reviewer section, choose **削除の依頼が届かない状態を試す**. The page cannot yet confirm the result. Choose **再送せずに削除結果を確認する**. The fictional receiver still has the sample, so an explicit retry is available. Choose **削除後に応答を失う状態を試す** and check again. The same uncertain message now resolves to removal with no further retry.

Repeat with a session switch before checking. The other user cannot see or operate the reviewer section. Returning as the owner permits inspection without renewing the old transfer grant. A lookup never removes data or creates a quarantine entry. This local exercise models no provider API.

#### Rehearse a delayed cleanup result

After either lost cleanup reply, choose **削除結果の応答を保留する**. The simulated lookup takes a snapshot without sending another deletion. Choose **保留した削除結果を受け取る** to use that result. Checking again immediately supersedes it. For example, start with a missed request, hold the check, check again, and finish the removal. Deliver the old reply. It cannot restore the retry button or replace the completed result.

Switching users, signing out or hiding the page discards the held reply. On return the owner may still check an unresolved cleanup. Expiry of the upload permission alone does not cancel a reviewer's cleanup check. These buttons model only a page-local sequence with fictional outcomes.

#### Discard an unfinished transfer

In the [offline transfer exercise](prototypes/clinical-transfer.html), expire the fictional permission before confirming the transfer. Alternatively, leave the session and return as the owner. Choose **未完了の送信データを削除する**. Cancel once and verify that nothing has been removed. Repeat and choose **削除を確定する**. The previous permission must stay unusable. Interrupt cleanup, switch accounts, then return as the owner and retry cleanup. The document count stays at zero. A finished cleanup cannot restore permission.

Repeat after simulating a lost finalization reply. A document already in quarantine must never offer the unfinished transfer action. A rejected document follows its own cleanup path. Leaving the owner session clears any unconfirmed choice. All states are page-local examples with a fictional size marker. No real upload, deletion service or retention interval is defined.
