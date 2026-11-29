import assert from "node:assert/strict";
import { test } from "node:test";
import {
  clinicalActions,
  initialClinicalState,
  updateClinicalRehearsal as step,
} from "../src/features/clinical-rehearsal.mts";

test("scan and owner review are separate and changing accounts closes the revision", () => {
  const pending = step(initialClinicalState, "start");
  assert.equal(pending.stage, "quarantined");
  assert.equal(step(pending, "open"), pending);
  const ready = step(pending, "clean");
  assert.equal(step(ready, "confirm"), ready);
  const opened = step(ready, "open");
  for (const switchTo of ["other", "signedOut"]) {
    const away = step(opened, { switchTo });
    assert.deepEqual(clinicalActions(away), []);
    for (const action of ["start", "open", "confirm", "delete", "cleanup"])
      assert.equal(step(away, action), away);
    const back = step(away, { switchTo: "owner" });
    assert.equal(back.stage, "ready");
    assert.equal(step(back, "confirm"), back);
    const reviewed = step(step(back, "open"), "confirm");
    assert.equal(reviewed.stage, "reviewed");
    assert.equal(step(reviewed, "confirm"), reviewed);
    const reopened = step(reviewed, "open");
    assert.equal(reopened.stage, "readingReviewed");
    assert.equal(step(reopened, "confirm"), reopened);
    assert.deepEqual(step(reopened, "close"), reviewed);
    const switched = step(reopened, { switchTo });
    assert.equal(step(switched, "open"), switched);
    assert.deepEqual(step(switched, { switchTo: "owner" }), reviewed);
    assert.equal(step(reopened, "delete").stage, "deleting");
  }
});

test("rejection, scanner error and deletion close access throughout cleanup and retry", () => {
  const quarantined = step(initialClinicalState, "start");
  for (const action of ["reject", "scanError", "delete"]) {
    const initial = step(quarantined, action);
    assert.equal(initial.stage, action === "delete" ? "deleting" : "rejected");
    const failed = step(initial, "interrupt");
    assert.equal(failed.stage, "cleanupFailed");
    const removed = step(failed, "cleanup");
    assert.equal(removed.stage, "removed");
    for (const state of [initial, failed, removed]) {
      for (const late of ["clean", "open", "confirm", "delete"])
        assert.equal(step(state, late), state);
    }
    assert.deepEqual(clinicalActions(removed), []);
    assert.equal(step(initial, "cleanup").stage, "removed");
  }
});

test("expiry immediately closes every active stage and late work cannot restore access", () => {
  const pending = step(initialClinicalState, "start");
  const ready = step(pending, "clean");
  const reading = step(ready, "open");
  const reviewed = step(reading, "confirm");
  for (const active of [
    pending,
    ready,
    reading,
    reviewed,
    step(reviewed, "open"),
  ]) {
    const expired = step(active, "expire");
    assert.equal(expired.stage, "expired");
    const late = step(expired, "deliverLateScan");
    assert.equal(late.stage, "lateScanIgnored");
    for (const closed of [expired, late]) {
      const failed = step(closed, "interrupt");
      assert.equal(failed.stage, "cleanupFailed");
      const removed = step(failed, "cleanup");
      assert.equal(removed.stage, "removed");
      assert.deepEqual(step(closed, "cleanup"), removed);
      for (const state of [closed, failed, removed]) {
        for (const action of ["clean", "open", "confirm", "delete", "expire"])
          assert.equal(step(state, action), state);
      }
    }
  }
});

test("interrupted transfer, lost completion and status recovery all refer to one revision", () => {
  const transfer = step(initialClinicalState, "beginTransfer");
  const partial = step(transfer, "dropConnection");
  assert.equal(partial.stage, "transferInterrupted");
  assert.equal(partial.quarantineWrites, 0);
  assert.deepEqual(step(partial, "resumeTransfer"), transfer);
  const normal = step(transfer, "finishTransfer");
  assert.equal(normal.quarantineWrites, 1);
  const lost = step(transfer, "loseReceipt");
  assert.equal(lost.stage, "receiptLost");
  assert.equal(lost.quarantineWrites, 1);
  const expired = step(lost, "expireGrant");
  assert.equal(step(expired, "retryFinalize"), expired);
  for (const result of [
    step(lost, "retryFinalize"),
    step(expired, "checkStatus"),
  ]) {
    assert.deepEqual(result, normal);
    assert.equal(step(result, "retryFinalize"), result);
    assert.equal(step(result, "finishTransfer"), result);
    assert.equal(step(result, "open"), result);
    assert.equal(step(step(result, "clean"), "open").stage, "reviewing");
  }
  for (const source of [transfer, partial, lost, expired]) {
    for (const switchTo of ["other", "signedOut"]) {
      const away = step(source, { switchTo });
      assert.deepEqual(clinicalActions(away), []);
      for (const action of [
        "resumeTransfer",
        "finishTransfer",
        "retryFinalize",
        "checkStatus",
        "open",
        "delete",
      ]) {
        assert.equal(step(away, action), away);
      }
      assert.deepEqual(step(away, { switchTo: "owner" }), source);
    }
  }
});

test("an expired transfer or size mismatch cannot enter quarantine, even on retry", () => {
  const transfer = step(initialClinicalState, "beginTransfer");
  const partial = step(transfer, "dropConnection");
  for (const source of [transfer, partial]) {
    const expired = step(source, "expireGrant");
    assert.equal(expired.stage, "transferExpired");
    assert.deepEqual(clinicalActions(expired), ["delete"]);
    assert.equal(step(step(expired, "delete"), "cleanup").stage, "removed");
    for (const stale of [
      "beginTransfer",
      "resumeTransfer",
      "finishTransfer",
      "retryFinalize",
      "checkStatus",
      "clean",
      "open",
    ])
      assert.equal(step(expired, stale), expired);
    assert.equal(expired.quarantineWrites, 0);
  }
  const mismatch = step(transfer, "sizeMismatch");
  assert.equal(mismatch.stage, "rejected");
  assert.equal(mismatch.quarantineWrites, 0);
  assert.equal(step(mismatch, "clean"), mismatch);
  assert.equal(step(step(mismatch, "interrupt"), "cleanup").stage, "removed");
});
