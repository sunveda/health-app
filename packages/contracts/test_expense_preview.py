"""Check the JSON that a client can read from the synthetic fixture preview command."""

import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
COMMAND = [sys.executable, str(ROOT / "packages/domain/fixtures.py")]


class ExpensePreviewContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schema = json.loads(
            (ROOT / "packages/contracts/schemas/synthetic-expense-preview.json").read_text()
        )
        Draft202012Validator.check_schema(schema)
        cls.validator = Draft202012Validator(schema)
        cls.cases = json.loads(
            (ROOT / "packages/domain/fixtures/medical-expenses.json").read_text()
        )["cases"]

    def test_all_bundled_cases_produce_a_valid_preview(self):
        listed = subprocess.check_output(COMMAND, text=True).splitlines()
        self.assertEqual(listed, [case["id"] for case in self.cases])
        for case in self.cases:
            with self.subTest(case=case["id"]):
                preview = json.loads(subprocess.check_output(COMMAND + [case["id"]]))
                self.validator.validate(preview)
                self.assertEqual(preview["caseId"], case["id"])
                self.assertEqual(preview["taxYear"], case["taxYear"])
                self.assertEqual(preview["eligibleAmountJpy"], case["expected"]["eligibleAmountJpy"])
                self.assertEqual(preview["calculationStatus"], case["expected"]["calculationStatus"])
                subtotal = sum(line["eligibleAmountJpy"] for line in preview["lines"])
                self.assertEqual(preview["eligibleAmountJpy"], subtotal)
                for source, expected, line in zip(
                    case["lines"], case["expected"]["lineAssessments"], preview["lines"], strict=True
                ):
                    self.assertEqual(line, {
                        **expected,
                        "amountJpy": source["amountJpy"],
                        "reimbursedJpy": source["reimbursedJpy"],
                    })

    def test_rejects_mislabeled_results_and_extra_data(self):
        command = COMMAND + ["SYNTH-CASE-mixed-documented-and-review"]
        preview = json.loads(subprocess.check_output(command))
        for index, field, value in [
            (None, "kind", "receipt"),
            (None, "calculationStatus", "ready_for_export"),
            (None, "eligibleAmountJpy", 0),
            (0, "eligibleAmountJpy", 0),
            (0, "amountJpy", -1),
            (1, "reviewReason", "negative_amount"),
            (0, "reviewReason", "undocumented"),
            (1, "reviewReason", None),
            (1, "eligibleAmountJpy", 15),
            (1, "payeeLabel", "Fixture Payee"),
        ]:
            with self.subTest(index=index, field=field, value=value):
                changed = deepcopy(preview)
                target = changed if index is None else changed["lines"][index]
                target[field] = value
                self.assertFalse(self.validator.is_valid(changed))

    def test_unknown_case_produces_no_preview(self):
        attempt = subprocess.run(COMMAND + ["SYNTH-CASE-unknown"], capture_output=True)
        self.assertNotEqual(attempt.returncode, 0)
        self.assertEqual(attempt.stdout, b"")


if __name__ == "__main__":
    unittest.main()
