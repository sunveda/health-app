"""Synthetic medical-expense eligibility engine.

Platform-neutral product placeholder. This is not Japanese tax-law guidance,
not a 医療費控除 implementation, and not legal advice. Category allowlists and
status mapping exist so clients can share fixtures before a reviewed calculator
exists. Legal thresholds and official category mapping are TODO for product/tax
counsel.

No network. No device APIs. Fixtures must stay synthetic.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Iterable

_RULES = json.loads(Path(__file__).with_name("synthetic-expense-rules.json").read_text(encoding="utf-8"))
SYNTHETIC_RULES_VERSION = _RULES["version"]
ELIGIBLE_CATEGORIES = frozenset(_RULES["eligibleCategories"])
INELIGIBLE_CATEGORIES = frozenset(_RULES["ineligibleCategories"])
KNOWN_CATEGORIES = ELIGIBLE_CATEGORIES | INELIGIBLE_CATEGORIES


class CalculationStatus(str, Enum):
    NOT_AVAILABLE = "not_available"
    REVIEW_REQUIRED = "review_required"
    READY_FOR_EXPORT = "ready_for_export"


class ReviewReason(str, Enum):
    UNDOCUMENTED = "undocumented"
    UNKNOWN_CATEGORY = "unknown_category"
    NEGATIVE_AMOUNT = "negative_amount"
    OVER_REIMBURSED = "over_reimbursed"


@dataclass(frozen=True)
class ExpenseLine:
    """One synthetic receipt line. No patient identity, no diagnoses."""

    id: str
    category: str
    amount_jpy: int
    reimbursed_jpy: int
    documented: bool
    payee_label: str


class LineDisposition(str, Enum):
    INCLUDED = "included"
    EXCLUDED_CATEGORY = "excluded_category"
    ZERO_NET = "zero_net"
    REVIEW_REQUIRED = "review_required"


@dataclass(frozen=True)
class LineAssessment:
    line_id: str
    amount_jpy: int
    reimbursed_jpy: int
    eligible_amount_jpy: int
    disposition: LineDisposition
    review_reason: ReviewReason | None


@dataclass(frozen=True)
class EligibilityResult:
    tax_year: int
    eligible_amount_jpy: int
    calculation_status: CalculationStatus
    review_reasons: tuple[ReviewReason, ...]
    contributing_line_ids: tuple[str, ...]
    line_assessments: tuple[LineAssessment, ...] = ()


def evaluate_case(tax_year: int, lines: Iterable[ExpenseLine]) -> EligibilityResult:
    assessments = tuple(_assess_line(line) for line in lines)
    reasons = tuple(dict.fromkeys(
        a.review_reason for a in assessments if a.review_reason is not None
    ))
    eligible_total = sum(a.eligible_amount_jpy for a in assessments)

    if reasons:
        status = CalculationStatus.REVIEW_REQUIRED
    elif eligible_total > 0:
        status = CalculationStatus.READY_FOR_EXPORT
    else:
        status = CalculationStatus.NOT_AVAILABLE

    return EligibilityResult(
        tax_year=tax_year,
        eligible_amount_jpy=eligible_total,
        calculation_status=status,
        review_reasons=reasons,
        contributing_line_ids=tuple(a.line_id for a in assessments if a.eligible_amount_jpy > 0),
        line_assessments=assessments,
    )


def _assess_line(line: ExpenseLine) -> LineAssessment:
    reason = None
    if line.amount_jpy < 0 or line.reimbursed_jpy < 0:
        reason = ReviewReason.NEGATIVE_AMOUNT
    elif line.reimbursed_jpy > line.amount_jpy:
        reason = ReviewReason.OVER_REIMBURSED
    elif line.category not in KNOWN_CATEGORIES:
        reason = ReviewReason.UNKNOWN_CATEGORY
    elif line.category in ELIGIBLE_CATEGORIES and not line.documented:
        reason = ReviewReason.UNDOCUMENTED

    contribution = 0
    if reason is not None:
        disposition = LineDisposition.REVIEW_REQUIRED
    elif line.category in INELIGIBLE_CATEGORIES:
        disposition = LineDisposition.EXCLUDED_CATEGORY
    else:
        contribution = line.amount_jpy - line.reimbursed_jpy
        disposition = LineDisposition.INCLUDED if contribution else LineDisposition.ZERO_NET

    return LineAssessment(
        line_id=line.id,
        amount_jpy=line.amount_jpy,
        reimbursed_jpy=line.reimbursed_jpy,
        eligible_amount_jpy=contribution,
        disposition=disposition,
        review_reason=reason,
    )
