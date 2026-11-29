import { readFileSync } from "node:fs";
import { evaluateSyntheticPreview } from "./expense-preview.mts";

const fixtures = JSON.parse(
  readFileSync(
    new URL("../fixtures/medical-expenses.json", import.meta.url),
    "utf8",
  ),
);
const args = process.argv.slice(2);

function run() {
  if (args.length === 0) {
    console.log(fixtures.cases.map((scenario) => scenario.id).join("\n"));
    return;
  }
  const [caseId, option, lineId] = args;
  if (args.length !== 1 && !(args.length === 3 && option === "--documented")) {
    throw new Error(
      "Usage: preview-fixture.mjs [SYNTH-CASE-ID [--documented SYNTH-LINE-ID]]",
    );
  }
  const scenario = fixtures.cases.find((item) => item.id === caseId);
  if (!scenario)
    throw new Error("Choose a case from the bundled synthetic fixtures.");
  let lines = scenario.lines;
  if (option === "--documented") {
    if (!lines.some((line) => line.id === lineId)) {
      throw new Error("Choose a line belonging to the selected fixture.");
    }
    lines = lines.map((line) =>
      line.id === lineId ? { ...line, documented: true } : line,
    );
  }
  console.log(
    JSON.stringify(evaluateSyntheticPreview({ ...scenario, lines }), null, 2),
  );
}

try {
  run();
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
