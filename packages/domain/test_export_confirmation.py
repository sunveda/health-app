"""Executable S9 examples using a fresh synthetic session per test."""

import unittest

from export_exercise import CASES, open_exercise


class ExportConfirmationTests(unittest.TestCase):
    def setUp(self):
        exercise = open_exercise()
        self.flow = exercise.__enter__()
        self.addCleanup(exercise.__exit__, None, None, None)
        self.flow.change(subject="SYNTH-USER-A")
        self.destination = self.flow.destination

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
        self.assertEqual(self.destination.receipt_count, 0)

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
        receipt = self.destination.lookup(self.flow.binding)
        preview = self.review_ready()
        self.assertEqual(self.flow.resolve(preview, destination_available=False), "unknown")
        self.assertEqual(self.flow.confirm(preview), "unknown")
        self.assertEqual(self.destination.calls, 1)
        self.assertEqual(self.flow.resolve(preview), receipt)
        self.assertEqual(self.flow.confirm(preview), receipt)
        self.assertEqual(self.destination.receipt_count, 1)
        self.assertEqual(self.destination.calls, 1)

    def test_another_account_cannot_resolve_or_reuse_a_receipt(self):
        first = self.review_ready()
        self.assertEqual(self.flow.confirm(first, "timeout_after_commit"), "unknown")
        original_receipt = self.destination.lookup(self.flow.binding)
        self.flow.change(subject="SYNTH-USER-B")
        second = self.review_ready()
        self.assertEqual(self.flow.resolve(first), "blocked")
        self.assertEqual(self.flow.resolve(second), "blocked")
        self.assertEqual(self.flow.confirm(first), "blocked")
        self.assertNotEqual(self.flow.confirm(second), original_receipt)
        self.flow.change(subject="SYNTH-USER-A")
        self.assertEqual(self.flow.resolve(self.review_ready()), original_receipt)
        self.assertEqual(self.destination.receipt_count, 2)

    def test_retry_after_confirmed_absence_or_definite_failure(self):
        preview = self.review_ready()
        self.assertEqual(self.flow.confirm(preview, "timeout_before_commit"), "unknown")
        self.assertEqual(self.flow.confirm(preview), "unknown")
        self.assertEqual(self.destination.calls, 1)
        self.assertEqual(self.flow.resolve(preview), "retry_allowed")
        self.assertEqual(self.flow.confirm(preview, "rejected"), "failed")
        self.assertEqual(self.destination.receipt_count, 0)
        receipt = self.flow.confirm(preview)
        self.assertEqual(self.destination.lookup(self.flow.binding), receipt)
        self.assertEqual(self.destination.receipt_count, 1)
