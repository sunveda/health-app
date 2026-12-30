import { test } from "node:test";
import assert from "node:assert/strict";
import { evaluateSyntheticPreview } from "@health-app/expense-domain/synthetic-expense-preview";
import { expenseCases } from "@health-app/expense-domain/synthetic-expense-cases";
import { changedLines, updateReview } from "../src/features/review-model.mts";

test("compares the applied inputs by ID in sample order even when the total is unchanged", () => {
  const original = expenseCases.find((s) =>
    s.id.endsWith("mixed-documented-and-review"),
  );
  const [first, second] = original.lines;
  const modified = {
    ...first,
    amountJpy: first.amountJpy + 1,
    reimbursedJpy: first.reimbursedJpy + 1,
  };
  const current = { ...original, lines: [second, modified] };
  assert.equal(
    evaluateSyntheticPreview(original).eligibleAmountJpy,
    evaluateSyntheticPreview(current).eligibleAmountJpy,
  );
  assert.deepEqual(changedLines(original.lines, current.lines), [
    { id: first.id, before: first, after: modified },
  ]);
  assert.deepEqual(changedLines(original.lines, [second, { ...first }]), []);
  for (const change of [
    { documented: !second.documented },
    { category: "cosmetic" },
    { reimbursedJpy: second.reimbursedJpy + 1 },
    { amountJpy: second.amountJpy + 1 },
  ]) {
    const next = { ...second, ...change };
    assert.deepEqual(changedLines(original.lines, [first, next]), [
      { id: second.id, before: second, after: next },
    ]);
  }
  const added = { ...first, id: "SYNTH-LINE-WEB-3" };
  assert.deepEqual(changedLines(original.lines, [second, added]), [
    { id: first.id, before: first, after: undefined },
    { id: added.id, before: undefined, after: added },
  ]);
});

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
  assert.equal(expenseCases.length, 11);
  assert.deepEqual(
    new Set(expenseCases.map((item) => item.taxYear)),
    new Set([2024, 2025]),
  );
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

test("fixture amount edits are atomic and revoke acknowledgement even on cancellation", () => {
  const scenario = expenseCases.find((s) =>
    s.id.endsWith("documented-consultation"),
  );
  const acknowledged = updateReview(
    { scenario, step: "review" },
    { type: "acknowledge" },
  );
  const edit = updateReview(acknowledged, {
    type: "editAmounts",
    id: scenario.lines[0].id,
  });
  assert.equal(updateReview(edit, { type: "acknowledge" }), edit);
  for (const paid of ["", " ", "12.1", "8e2", "１２x", "9007199254740992"]) {
    const invalid = updateReview(edit, {
      type: "applyAmounts",
      paid,
      reimbursed: "300",
    });
    assert.equal(invalid.error, "amount");
    assert.equal(invalid.scenario, scenario);
    assert.equal(invalid.editor.id, scenario.lines[0].id);
  }
  assert.deepEqual(updateReview(edit, { type: "cancel" }), {
    scenario,
    step: "review",
  });
  const apply = (paid, reimbursed) =>
    evaluateSyntheticPreview(
      updateReview(edit, { type: "applyAmounts", paid, reimbursed }).scenario,
    );
  assert.equal(apply("１００００", "３０００").eligibleAmountJpy, 7000);
  assert.equal(apply("10000", "10000").lines[0].disposition, "zero_net");
  assert.equal(
    apply("10000", "12000").lines[0].reviewReason,
    "over_reimbursed",
  );
  assert.equal(apply("−１０", "0").lines[0].reviewReason, "negative_amount");
  assert.equal(apply("−０", "-0").lines[0].amountJpy, 0);
  assert.equal(scenario.lines[0].amountJpy, 15000);
});

test("an unrepresentable sum retains the last reviewed values for amount and documentation edits", () => {
  const scenario = expenseCases.find((s) =>
    s.id.endsWith("mixed-documented-and-review"),
  );
  const [first, second] = scenario.lines;
  const edit = updateReview(
    { scenario, step: "review" },
    { type: "editAmounts", id: first.id },
  );
  const large = updateReview(edit, {
    type: "applyAmounts",
    paid: String(Number.MAX_SAFE_INTEGER),
    reimbursed: "0",
  });
  const documentation = updateReview(large, {
    type: "document",
    id: second.id,
    documented: true,
  });
  assert.equal(documentation.error, "subtotal");
  assert.equal(documentation.scenario, large.scenario);
  const documented = updateReview(
    { scenario, step: "review" },
    { type: "document", id: second.id, documented: true },
  );
  const edited = updateReview(documented, {
    type: "editAmounts",
    id: first.id,
  });
  const overflow = updateReview(edited, {
    type: "applyAmounts",
    paid: String(Number.MAX_SAFE_INTEGER),
    reimbursed: "0",
  });
  assert.equal(overflow.error, "subtotal");
  assert.equal(overflow.scenario, documented.scenario);
  assert.deepEqual(
    updateReview(overflow, {
      type: "applyAmounts",
      paid: "8000",
      reimbursed: "0",
    }).scenario.lines.map((l) => l.amountJpy),
    [8000, 9000],
  );
});

test("category changes preserve other evidence and reject unknown choices or unsafe subtotals", () => {
  const scenario = expenseCases.find((s) =>
    s.id.endsWith("mixed-documented-and-review"),
  );
  const state = { scenario, step: "review" };
  const line = scenario.lines[1];
  const change = (category) => ({ type: "category", id: line.id, category });
  for (const invalid of ["", "custom", "constructor"])
    assert.equal(updateReview(state, change(invalid)), state);
  for (const blocked of [
    { ...state, step: "preview" },
    { ...state, editor: { kind: "amounts", id: line.id } },
  ])
    assert.equal(updateReview(blocked, change("inpatient")), blocked);
  const next = updateReview(state, change("inpatient"));
  assert.deepEqual(next.scenario.lines[1], { ...line, category: "inpatient" });
  assert.equal(next.scenario.lines[0], scenario.lines[0]);
  assert.equal(
    evaluateSyntheticPreview(next.scenario).lines[1].reviewReason,
    "undocumented",
  );
  const atLimit = {
    step: "acknowledged",
    scenario: {
      ...scenario,
      lines: [
        {
          ...scenario.lines[0],
          amountJpy: Number.MAX_SAFE_INTEGER,
          reimbursedJpy: 0,
        },
        { ...line, category: "cosmetic", documented: true },
      ],
    },
  };
  const rejected = updateReview(atLimit, change("consultation"));
  assert.equal(rejected.error, "subtotal");
  assert.equal(rejected.step, "review");
  assert.equal(rejected.scenario, atLimit.scenario);
});

test("creates lines atomically in a fresh review and keeps prior evidence on rejection", () => {
  const empty = expenseCases.find((item) => item.id === "SYNTH-CASE-empty");
  const original = { scenario: empty, step: "review" };
  const add = { type: "addLine" };
  const entry = {
    type: "createLine",
    paid: "４０００",
    reimbursed: "５００",
    category: "consultation",
    documented: true,
  };
  const draft = updateReview(original, add);
  assert.equal(updateReview(original, entry), original);
  assert.equal(updateReview(draft, add), draft);
  assert.deepEqual(updateReview(draft, { type: "cancel" }), original);
  for (const [bad, error] of [
    [{ paid: "3.5" }, "amount"],
    [{ category: "constructor" }, "category"],
  ]) {
    const failed = updateReview(draft, { ...entry, ...bad });
    assert.equal(failed.scenario, empty);
    assert.equal(failed.error, error);
  }
  const first = updateReview(draft, entry);
  const ack = updateReview(first, { type: "acknowledge" });
  assert.equal(ack.step, "acknowledged");
  assert.equal(
    updateReview(updateReview(ack, { type: "open" }), add).step,
    "preview",
  );
  const next = updateReview(ack, add);
  assert.equal(next.step, "review");
  const overflow = updateReview(next, {
    ...entry,
    paid: String(Number.MAX_SAFE_INTEGER),
    reimbursed: "0",
  });
  assert.equal(overflow.error, "subtotal");
  assert.equal(overflow.scenario, first.scenario);
  const second = updateReview(overflow, { ...entry, documented: false });
  assert.deepEqual(
    second.scenario.lines.map((line) => line.id),
    ["SYNTH-LINE-WEB-1", "SYNTH-LINE-WEB-2"],
  );
  const result = evaluateSyntheticPreview(second.scenario);
  assert.equal(result.calculationStatus, "review_required");
  assert.equal(result.eligibleAmountJpy, 3500);
  assert.equal(result.lines[1].reviewReason, "undocumented");
  assert.deepEqual(empty.lines, []);
});

test("undo restores one removed row in place and never overwrites a newer edit", () => {
  const scenario = expenseCases.find((s) =>
    s.id.endsWith("mixed-documented-and-review"),
  );
  const start = { scenario, step: "review" };
  const [first, second] = scenario.lines;
  const remove = (state, line) =>
    updateReview(state, { type: "removeLine", id: line.id });
  const undo = (state) => updateReview(state, { type: "undoRemove" });
  const one = remove(start, first);
  const empty = remove(one, second);
  assert.equal(empty.scenario.lines.length, 0);
  assert.deepEqual(undo(empty).scenario.lines, [second]);
  const editing = updateReview(one, { type: "editAmounts", id: second.id });
  assert.equal(remove(editing, second), editing);
  assert.equal(undo(editing), editing);
  assert.deepEqual(
    undo(updateReview(editing, { type: "cancel" })).scenario,
    scenario,
  );
  const edited = updateReview(one, {
    type: "document",
    id: second.id,
    documented: true,
  });
  assert.equal(undo(edited), edited);
  const ack = updateReview(remove(start, second), { type: "acknowledge" });
  const preview = updateReview(ack, { type: "open" });
  assert.equal(undo(preview), preview);
  assert.equal(remove(preview, first), preview);
  assert.equal(undo(ack).step, "review");
  assert.deepEqual(undo(ack).scenario, scenario);
});

test("restoring one edited line uses the original case and requires a fresh review", () => {
  const original = expenseCases.find((s) =>
    s.id.endsWith("mixed-documented-and-review"),
  );
  const [first, second] = original.lines;
  const other = { ...second, documented: true };
  const edit = { ...first, amountJpy: 6300, reimbursedJpy: 300 };
  const scenario = { ...original, lines: [other, edit] };
  const state = { scenario, step: "acknowledged" };
  const action = { type: "restoreLine", id: first.id };
  const result = updateReview(state, action);
  assert.deepEqual(result, {
    step: "review",
    scenario: { ...original, lines: [other, first] },
  });
  assert.equal(result.scenario.lines[0], other);
  assert.equal(edit.amountJpy, 6300);
  assert.equal(updateReview(result, action), result);
  for (const blocked of [
    { ...state, step: "preview" },
    { ...state, editor: { kind: "add" } },
    { ...state, scenario: { ...scenario, taxYear: 0 } },
    { ...state, scenario: { ...scenario, id: "SYNTH-CASE-empty" } },
    { ...state, scenario: { ...scenario, lines: [other] } },
  ])
    assert.equal(updateReview(blocked, action), blocked);
  const changed = { ...edit, category: "cosmetic", documented: false };
  const prior = {
    ...state,
    scenario: { ...scenario, lines: [changed] },
    removed: { line: other, index: 1 },
  };
  assert.deepEqual(updateReview(prior, action), {
    step: "review",
    scenario: { ...original, lines: [first] },
  });
  const added = { ...edit, id: "SYNTH-LINE-WEB-3" };
  const withAdded = { ...state, scenario: { ...scenario, lines: [added] } };
  assert.equal(updateReview(withAdded, { ...action, id: added.id }), withAdded);
  const full = {
    ...scenario,
    lines: [
      { ...first, amountJpy: 0, reimbursedJpy: 0 },
      { ...other, amountJpy: Number.MAX_SAFE_INTEGER, reimbursedJpy: 0 },
    ],
  };
  const rejected = updateReview({ scenario: full, step: "review" }, action);
  assert.equal(rejected.scenario, full);
  assert.equal(rejected.error, "subtotal");
});

test("recover removed sample lines independently in original order before additions", () => {
  const original = expenseCases.find((s) =>
    s.id.endsWith("mixed-documented-and-review"),
  );
  const [first, second] = original.lines;
  const extra = { ...first, id: "SYNTH-LINE-WEB-1", amountJpy: 700 };
  const edited = { ...second, documented: true };
  const base = {
    scenario: { ...original, lines: [extra] },
    step: "acknowledged",
  };
  const recover = (state, line) =>
    updateReview(state, { type: "restoreRemoved", id: line.id });
  for (const [a, b] of [
    [first, second],
    [second, first],
  ]) {
    const one = recover(base, a);
    assert.equal(one.step, "review");
    assert.deepEqual(one.scenario.lines, [a, extra]);
    const both = recover(one, b);
    assert.deepEqual(both.scenario.lines, [first, second, extra]);
    assert.equal(recover(both, b), both);
    assert.deepEqual(base.scenario.lines, [extra]);
  }
  const partial = {
    ...base,
    scenario: { ...original, lines: [edited, extra] },
    removed: { line: { ...first, amountJpy: 2000 }, index: 0 },
  };
  const restored = recover(partial, first);
  assert.deepEqual(restored.scenario.lines, [first, edited, extra]);
  assert.equal(restored.removed, undefined);
  assert.equal(recover(partial, second), partial);
  assert.equal(recover(base, { id: "SYNTH-LINE-WEB-2" }), base);
  for (const blocked of [
    { ...base, step: "preview" },
    { ...base, editor: { kind: "add" } },
    { ...base, scenario: { ...base.scenario, taxYear: 0 } },
  ])
    assert.equal(recover(blocked, first), blocked);
  const full = {
    ...original,
    lines: [{ ...extra, amountJpy: Number.MAX_SAFE_INTEGER, reimbursedJpy: 0 }],
  };
  const rejected = recover({ scenario: full, step: "review" }, first);
  assert.equal(rejected.error, "subtotal");
  assert.equal(rejected.scenario, full);
});

test("reset restores the selected case and clears edits, removal undo and acknowledgement", () => {
  const original = expenseCases.find((s) =>
    s.id.endsWith("mixed-documented-and-review"),
  );
  const [first, second] = original.lines;
  const extra = { ...first, id: "SYNTH-LINE-WEB-1" };
  const state = {
    scenario: { ...original, lines: [{ ...first, amountJpy: 22 }, extra] },
    removed: { index: 1, line: second },
    step: "acknowledged",
  };
  const reset = (s) => updateReview(s, { type: "resetSample" });
  const result = reset(state);
  assert.deepEqual(result, { scenario: original, step: "review" });
  assert.equal(state.scenario.lines[0].amountJpy, 22);
  assert.equal(updateReview(result, { type: "undoRemove" }), result);
  assert.equal(updateReview(result, { type: "open" }), result);
  const empty = expenseCases.find((s) => s.id.endsWith("-empty"));
  assert.deepEqual(
    reset({ step: "review", scenario: { ...empty, lines: [extra] } }),
    { step: "review", scenario: empty },
  );
  for (const blocked of [
    result,
    { ...state, step: "preview" },
    { ...state, editor: { kind: "add" } },
    { ...state, scenario: { ...state.scenario, taxYear: 0 } },
  ])
    assert.equal(reset(blocked), blocked);
});
