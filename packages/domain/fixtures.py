"""Load synthetic medical-expense fixtures. No network. No real PII."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from eligibility import ExpenseLine, evaluate_case

FIXTURES_PATH = Path(__file__).resolve().parent / "fixtures" / "medical-expenses.json"

SYNTHETIC_ID_PREFIX = "SYNTH-"


def load_fixture_document(path: Path | None = None) -> dict[str, Any]:
    target = path or FIXTURES_PATH
    return json.loads(target.read_text(encoding="utf-8"))


def lines_from_case(case: dict[str, Any]) -> list[ExpenseLine]:
    return [
        ExpenseLine(
            id=line["id"],
            category=line["category"],
            amount_jpy=line["amountJpy"],
            reimbursed_jpy=line["reimbursedJpy"],
            documented=line["documented"],
            payee_label=line["payeeLabel"],
        )
        for line in case["lines"]
    ]


def preview_case(case: dict[str, Any]) -> dict[str, Any]:
    result = evaluate_case(case["taxYear"], lines_from_case(case))
    return {
        "kind": "synthetic-expense-preview",
        "caseId": case["id"],
        "taxYear": result.tax_year,
        "calculationStatus": result.calculation_status.value,
        "eligibleAmountJpy": result.eligible_amount_jpy,
        "lines": [
            {
                "lineId": a.line_id,
                "amountJpy": a.amount_jpy,
                "reimbursedJpy": a.reimbursed_jpy,
                "eligibleAmountJpy": a.eligible_amount_jpy,
                "disposition": a.disposition.value,
                "reviewReason": a.review_reason.value if a.review_reason else None,
            }
            for a in result.line_assessments
        ],
    }


if __name__ == "__main__":
    cases = {c["id"]: c for c in load_fixture_document()["cases"]}
    parser = argparse.ArgumentParser(description="Preview a bundled synthetic expense scenario.")
    parser.add_argument("case_id", nargs="?", choices=cases, help="omit to list the scenario IDs")
    selected = parser.parse_args().case_id
    if selected is None:
        print("\n".join(cases))
    else:
        print(json.dumps(preview_case(cases[selected]), indent=2))
