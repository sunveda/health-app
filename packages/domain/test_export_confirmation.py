"""Executable S9 examples. All delivery and session state lives in this test process."""

import unittest
from dataclasses import dataclass, replace

from eligibility import SYNTHETIC_RULES_VERSION
from fixtures import load_fixture_document, preview_case


CASES = {case["id"]: case for case in load_fixture_document()["cases"]}
READY = "SYNTH-CASE-documented-consultation"


@dataclass(frozen=True)
class Binding:
    subject: str = "SYNTH-USER-A"
    case: str = READY
    year: int = CASES[READY]["taxYear"]
    revision: int = 1
    rules: str = SYNTHETIC_RULES_VERSION
    destination: str = "SYNTH-DEST-A"


class MemoryDestination:
    def __init__(self):
        self.calls = 0
        self.receipts = {}

    def deliver(self, binding, outcome):
        self.calls += 1
        if outcome == "rejected":
            return "failed"
        if outcome == "timeout_before_commit":
            return "unknown"
        receipt = self.receipts.setdefault(binding, f"SYNTH-RECEIPT-{self.calls}")
        return "unknown" if outcome == "timeout_after_commit" else receipt


class ReviewExercise:
    """Test double for the proposed interaction, independent of device or identity APIs."""

    def __init__(self, destination):
        self.destination = destination
        self.binding = Binding()
        self.active_preview = None
        self.acknowledged = False
        self.unresolved = set()
        self.confirmed = {}

    def dismiss(self):
        self.active_preview = None
        self.acknowledged = False

    def change(self, **fields):
        self.dismiss()
        self.binding = replace(self.binding, **fields)

    def open_preview(self):
        self.dismiss()
        self.active_preview = object()
        return self.active_preview

    def acknowledge(self, preview):
        if preview is None or preview is not self.active_preview or not self.binding.subject:
            return False
        case = dict(CASES[self.binding.case], taxYear=self.binding.year)
        self.acknowledged = preview_case(case)["calculationStatus"] == "ready_for_export"
        return self.acknowledged

    def confirm(self, preview, outcome="delivered"):
        if preview is not self.active_preview or not self.acknowledged:
            return "blocked"
        if self.binding in self.confirmed:
            return self.confirmed[self.binding]
        if self.binding in self.unresolved:
            return "unknown"
        result = self.destination.deliver(self.binding, outcome)
        if result == "unknown":
            self.unresolved.add(self.binding)
        elif result != "failed":
            self.confirmed[self.binding] = result
        return result

    def resolve(self, preview, destination_available=True):
        if preview is not self.active_preview or not self.acknowledged or self.binding not in self.unresolved:
            return "blocked"
        if not destination_available:
            return "unknown"
        self.unresolved.remove(self.binding)
        receipt = self.destination.receipts.get(self.binding)
        if receipt is None:
            return "retry_allowed"
        self.confirmed[self.binding] = receipt
        return receipt


class ExportConfirmationTests(unittest.TestCase):
    def setUp(self):
        self.destination = MemoryDestination()
        self.flow = ReviewExercise(self.destination)

    def review_ready(self):
        preview = self.flow.open_preview()
        self.assertTrue(self.flow.acknowledge(preview))
        return preview

    def test_open_acknowledge_and_cancel_make_no_delivery(self):
        for unopened in (None, 0):
            self.assertFalse(self.flow.acknowledge(unopened))
            self.assertEqual(self.flow.confirm(unopened), "blocked")
        preview = self.flow.open_preview()
        self.assertEqual(self.flow.confirm(preview), "blocked")
        self.assertTrue(self.flow.acknowledge(preview))
        self.flow.dismiss()
        self.assertFalse(self.flow.acknowledge(None))
        self.assertFalse(self.flow.acknowledge(preview))
        self.assertEqual(self.flow.confirm(preview), "blocked")
        self.assertEqual(self.destination.calls, 0)
        self.assertEqual(self.destination.receipts, {})

    def test_changes_invalidate_even_after_returning_to_original_details(self):
        original = self.flow.binding
        for field, new_value in (
            ("subject", "SYNTH-USER-B"), ("subject", ""), ("revision", 2),
            ("case", "SYNTH-CASE-ineligible-does-not-block"), ("year", 2025),
            ("rules", "synthetic-expenses-v2"), ("destination", "SYNTH-DEST-B"),
        ):
            with self.subTest(field=field, value=new_value):
                preview = self.review_ready()
                self.flow.change(**{field: new_value})
                self.assertEqual(self.flow.confirm(preview), "blocked")
                if not self.flow.binding.subject:
                    self.assertFalse(self.flow.acknowledge(self.flow.open_preview()))
                self.flow.change(**{field: getattr(original, field)})
                self.assertEqual(self.flow.confirm(preview), "blocked")
        self.assertEqual(self.destination.calls, 0)
        self.assertTrue(self.flow.confirm(self.review_ready()).startswith("SYNTH-RECEIPT-"))

    def test_only_ready_cases_can_reach_a_destination(self):
        for case in CASES.values():
            if case["expected"]["calculationStatus"] == "ready_for_export":
                continue
            with self.subTest(case=case["id"]):
                self.flow.change(case=case["id"])
                preview = self.flow.open_preview()
                self.assertFalse(self.flow.acknowledge(preview))
                self.assertEqual(self.flow.confirm(preview), "blocked")
        self.assertEqual(self.destination.calls, 0)

    def test_lost_success_is_resolved_to_the_original_receipt(self):
        preview = self.review_ready()
        self.assertEqual(self.flow.confirm(preview, "timeout_after_commit"), "unknown")
        receipt = self.destination.receipts[self.flow.binding]
        preview = self.review_ready()
        self.assertEqual(self.flow.resolve(preview, destination_available=False), "unknown")
        self.assertEqual(self.flow.confirm(preview), "unknown")
        self.assertEqual(self.destination.calls, 1)
        self.assertEqual(self.flow.resolve(preview), receipt)
        self.assertEqual(self.flow.confirm(preview), receipt)
        self.assertEqual(len(self.destination.receipts), 1)
        self.assertEqual(self.destination.calls, 1)

    def test_another_account_cannot_resolve_or_reuse_a_receipt(self):
        first = self.review_ready()
        self.assertEqual(self.flow.confirm(first, "timeout_after_commit"), "unknown")
        original_receipt = self.destination.receipts[self.flow.binding]
        self.flow.change(subject="SYNTH-USER-B")
        second = self.review_ready()
        self.assertEqual(self.flow.resolve(first), "blocked")
        self.assertEqual(self.flow.resolve(second), "blocked")
        self.assertEqual(self.flow.confirm(first), "blocked")
        self.assertNotEqual(self.flow.confirm(second), original_receipt)
        self.flow.change(subject="SYNTH-USER-A")
        self.assertEqual(self.flow.resolve(self.review_ready()), original_receipt)
        self.assertEqual(len(self.destination.receipts), 2)

    def test_retry_after_confirmed_absence_or_definite_failure(self):
        preview = self.review_ready()
        self.assertEqual(self.flow.confirm(preview, "timeout_before_commit"), "unknown")
        self.assertEqual(self.flow.confirm(preview), "unknown")
        self.assertEqual(self.destination.calls, 1)
        self.assertEqual(self.flow.resolve(preview), "retry_allowed")
        self.assertEqual(self.flow.confirm(preview, "rejected"), "failed")
        self.assertEqual(self.destination.receipts, {})
        receipt = self.flow.confirm(preview)
        self.assertEqual(self.destination.receipts, {self.flow.binding: receipt})
