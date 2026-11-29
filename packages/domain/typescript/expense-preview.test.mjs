import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { evaluateSyntheticPreview } from "./expense-preview.mts";

const domain = new URL("../", import.meta.url);
const fixtures = JSON.parse(
  readFileSync(new URL("fixtures/medical-expenses.json", domain), "utf8"),
);
const mixed = fixtures.cases.find(
  (item) => item.id === "SYNTH-CASE-mixed-documented-and-review",
);

test("matches the complete Python preview for every fixture and edited line", () => {
  const cases = fixtures.cases.flatMap((scenario) => [
    scenario,
    ...scenario.lines.map((_, index) => ({
      ...scenario,
      lines: scenario.lines.map((line, i) =>
        i === index ? { ...line, documented: !line.documented } : line,
      ),
    })),
  ]);
  const rules = JSON.parse(
    readFileSync(new URL("synthetic-expense-rules.json", domain), "utf8"),
  );
  const labels = JSON.parse(
    readFileSync(new URL("synthetic-expense-labels-ja.json", domain), "utf8"),
  );
  assert.deepEqual(
    Object.keys(labels.category).sort(),
    [
      ...rules.eligibleCategories,
      ...rules.ineligibleCategories,
      "unspecified_fixture_bucket",
    ].sort(),
  );
  for (const category of Object.keys(labels.category)) {
    cases.push({
      ...mixed,
      lines: mixed.lines.map((line) => ({ ...line, category })),
    });
  }
  // Combine validation failures on a single line to exercise the reference rule precedence.
  for (const [amountJpy, reimbursedJpy] of [
    [-1, 2],
    [2, -1],
    [2, 3],
    [2, 2],
  ]) {
    cases.push({
      ...mixed,
      lines: [
        { ...mixed.lines[1], category: "unknown", amountJpy, reimbursedJpy },
      ],
    });
  }
  const expected = spawnSync(
    "python3",
    [
      "-c",
      [
        "import json, sys",
        "from fixtures import preview_case",
        "print(json.dumps([preview_case(case) for case in json.load(sys.stdin)]))",
      ].join("\n"),
    ],
    { cwd: domain, input: JSON.stringify(cases), encoding: "utf8" },
  );
  assert.equal(expected.status, 0, expected.stderr);
  assert.deepEqual(
    cases.map((item) => evaluateSyntheticPreview(item)),
    JSON.parse(expected.stdout),
  );
});

test("rejects lossy yen inputs and subtotals", () => {
  const evaluate = (...amounts) =>
    evaluateSyntheticPreview({
      ...mixed,
      lines: amounts.map((amountJpy, i) => ({
        ...mixed.lines[0],
        id: "SYNTH-LINE-" + i,
        amountJpy,
        reimbursedJpy: 0,
      })),
    });
  assert.equal(
    evaluate(Number.MAX_SAFE_INTEGER).eligibleAmountJpy,
    Number.MAX_SAFE_INTEGER,
  );
  for (const amount of [
    1.5,
    Number.NaN,
    Infinity,
    Number.MAX_SAFE_INTEGER + 1,
  ]) {
    assert.throws(() => evaluate(amount), RangeError);
  }
  assert.throws(() => evaluate(Number.MAX_SAFE_INTEGER, 1), RangeError);
  assert.throws(
    () =>
      evaluateSyntheticPreview({
        ...mixed,
        lines: [{ ...mixed.lines[0], reimbursedJpy: 0.25 }],
      }),
    RangeError,
  );
});

const cli = (...args) =>
  spawnSync(
    process.execPath,
    [fileURLToPath(new URL("./preview-fixture.mjs", import.meta.url)), ...args],
    { encoding: "utf8" },
  );

test("lists bundled cases and recalculates documentation for the selected sample only", () => {
  assert.deepEqual(
    cli().stdout.trim().split("\n"),
    fixtures.cases.map((item) => item.id),
  );
  const before = JSON.parse(cli(mixed.id).stdout);
  const edited = JSON.parse(
    cli(mixed.id, "--documented", mixed.lines[1].id).stdout,
  );
  assert.deepEqual(
    [before.calculationStatus, before.eligibleAmountJpy],
    ["review_required", 6000],
  );
  assert.deepEqual(
    [edited.calculationStatus, edited.eligibleAmountJpy],
    ["ready_for_export", 15000],
  );
  assert.deepEqual(
    edited.lines.map((line) => line.eligibleAmountJpy),
    [6000, 9000],
  );
  assert.deepEqual(JSON.parse(cli(mixed.id).stdout), before);
  for (const args of [
    [mixed.id, "--documented", "SYNTH-LINE-001"],
    [mixed.id, "--documented", ""],
    ["external-case"],
    [mixed.id, "--documented"],
  ]) {
    const failure = cli(...args);
    assert.equal(failure.status, 1);
    assert.equal(failure.stdout, "");
  }
});
