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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rehearse-recovery", metavar="DIRECTORY", type=Path,
                      help="reopen a local synthetic confirmation rehearsal in an existing directory")
    mode.add_argument("--review", action="store_true", help="walk through bundled previews in Japanese")
    parser.add_argument("--resident", choices=("A", "B"),
                        help="synthetic resident for --rehearse-recovery (default: A)")
    args = parser.parse_args()
    if args.resident is not None and args.rehearse_recovery is None:
        parser.error("--resident requires --rehearse-recovery")
    selected = args.case_id
    if args.rehearse_recovery is not None:
        from sqlite3 import Error as DatabaseError
        from export_exercise import READY, FixtureStoreMismatch, rehearse_recovery

        if not args.rehearse_recovery.is_dir():
            parser.error("--rehearse-recovery requires an existing fixture directory")
        try:
            rehearse_recovery(args.rehearse_recovery, selected or READY, args.resident or "A")
        except (FixtureStoreMismatch, DatabaseError) as error:
            parser.exit(1, f"復旧の練習用データを開けませんでした。元のデータベース2件を確認してください。 ({error})\n")
        except EOFError:
            pass
        except KeyboardInterrupt:
            raise SystemExit(130) from None
    elif args.review:
        from expense_review import review_session

        try:
            previews = {
                key: {**preview_case(case), "titleJa": case["titleJa"]}
                for key, case in cases.items()
            }
            review_session(previews, selected)
        except EOFError:
            pass  # Closed input dismisses the walkthrough at any step.
        except KeyboardInterrupt:
            raise SystemExit(130) from None
    elif selected is None:
        print("\n".join(cases))
    else:
        print(json.dumps(preview_case(cases[selected]), indent=2))
