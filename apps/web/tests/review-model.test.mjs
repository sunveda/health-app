import { test } from "node:test";
import assert from "node:assert/strict";
import { evaluateSyntheticPreview } from "@health-app/expense-domain/synthetic-expense-preview";
import { expenseCases } from "@health-app/expense-domain/synthetic-expense-cases";
import { updateReview } from "../src/features/review-model.mts";

test("documenting a mixed case recalculates and any subsequent edit expires acknowledgement", () => {
  const original = expenseCases.find((s) =>
    s.id.endsWith("mixed-documented-and-review"),
  );
  const fresh = { scenario: original, step: "review" };
  assert.equal(updateReview(fresh, { type: "acknowledge" }), fresh);
  const corrected = updateReview(fresh, {
    type: "document",
    id: "SYNTH-LINE-005",
    documented: true,
  });
  assert.equal(
    evaluateSyntheticPreview(corrected.scenario).eligibleAmountJpy,
    15000,
  );
  const ack = updateReview(corrected, { type: "acknowledge" });
  assert.equal(updateReview(ack, { type: "open" }).step, "preview");
  const edited = updateReview(ack, {
    type: "document",
    id: "SYNTH-LINE-005",
    documented: false,
  });
  assert.equal(edited.step, "review");
  assert.deepEqual(edited.scenario, original);
  assert.equal(updateReview(edited, { type: "open" }), edited);
  assert.equal(
    updateReview(updateReview(ack, { type: "cancel" }), { type: "open" }).step,
    "review",
  );
});

test("all bundled scenarios expose only review inputs and require a ready case before acknowledgement", () => {
  assert.equal(expenseCases.length, 10);
  for (const scenario of expenseCases) {
    assert.deepEqual(Object.keys(scenario).sort(), [
      "id",
      "lines",
      "taxYear",
      "titleJa",
    ]);
    for (const line of scenario.lines)
      assert.deepEqual(Object.keys(line).sort(), [
        "amountJpy",
        "category",
        "documented",
        "id",
        "reimbursedJpy",
      ]);
    const fresh = { scenario, step: "review" };
    assert.equal(updateReview(fresh, { type: "open" }), fresh);
    const ready =
      evaluateSyntheticPreview(scenario).calculationStatus ===
      "ready_for_export";
    assert.equal(
      updateReview(fresh, { type: "acknowledge" }).step,
      ready ? "acknowledged" : "review",
    );
  }
});
