"""Terminate a synthetic client at a commit boundary, then reopen its local fixture stores."""

import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from export_exercise import FixtureStoreMismatch, open_exercise


OWNER = "SYNTH-USER-A"
CRASH = 73


def interrupt_confirmation(directory, boundary):
    with open_exercise(directory) as flow:
        flow.change(subject=OWNER)
        preview = flow.open_preview()
        if not flow.acknowledge(preview):
            raise RuntimeError("Fixture preview must be ready")
        if boundary == "before_delivery":
            with patch.object(flow.destination, "deliver", side_effect=lambda *_: os._exit(CRASH)):
                flow.confirm(preview)
        elif boundary == "after_delivery":
            with patch.object(flow, "_record", side_effect=lambda *_: os._exit(CRASH)):
                flow.confirm(preview)
        elif boundary == "after_receipt":
            flow.confirm(preview)
            os._exit(CRASH)
        raise RuntimeError("Expected fixture interruption")


class ExportRestartTests(unittest.TestCase):
    def interrupt(self, directory, boundary):
        worker = subprocess.run(
            [sys.executable, __file__, "--interrupt", str(directory), boundary],
            capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(worker.returncode, CRASH, worker.stderr)

    def review(self, flow, subject=OWNER):
        flow.change(subject=subject)
        preview = flow.open_preview()
        self.assertEqual(flow.confirm(preview), "blocked")
        self.assertTrue(flow.acknowledge(preview))
        return preview

    def test_restart_before_delivery_requires_a_lookup_and_explicit_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self.interrupt(directory, "before_delivery")
            with open_exercise(directory) as flow:
                preview = self.review(flow)
                self.assertEqual(flow.confirm(preview), "unknown")
                self.assertEqual(flow.resolve(preview, destination_available=False), "unknown")
                self.assertEqual(flow.destination.calls, 0)
                self.assertEqual(flow.resolve(preview), "retry_allowed")
                self.assertEqual(flow.destination.calls, 0)
                receipt = flow.confirm(preview)
                self.assertEqual(receipt, flow.destination.lookup(flow.binding))
                self.assertEqual(flow.destination.receipt_count, 1)
                self.assertEqual(flow.destination.calls, 1)

    def test_restart_after_delivery_recovers_receipt_only_for_reviewed_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self.interrupt(directory, "after_delivery")
            with open_exercise(directory) as flow:
                signed_out = flow.open_preview()
                self.assertFalse(flow.acknowledge(signed_out))
                self.assertEqual(flow.resolve(signed_out), "blocked")
                other = self.review(flow, "SYNTH-USER-B")
                self.assertEqual(flow.resolve(other), "blocked")

                for field, value in (("revision", 2), ("destination", "SYNTH-DEST-B")):
                    original = getattr(flow.binding, field)
                    flow.change(subject=OWNER, **{field: value})
                    preview = flow.open_preview()
                    self.assertTrue(flow.acknowledge(preview))
                    self.assertEqual(flow.resolve(preview), "blocked")
                    flow.change(**{field: original})

                preview = self.review(flow)
                self.assertEqual(flow.confirm(preview), "unknown")
                self.assertEqual(flow.resolve(preview, destination_available=False), "unknown")
                self.assertEqual(flow.confirm(preview), "unknown")
                receipt = flow.destination.lookup(flow.binding)
                self.assertIsNotNone(receipt)
                self.assertEqual(flow.resolve(preview), receipt)
                self.assertEqual(flow.confirm(preview), receipt)
                self.assertEqual(flow.destination.calls, 1)

            # Reopening again must read back the resolved journal entry.
            with open_exercise(directory) as flow:
                self.assertEqual(flow.confirm(self.review(flow)), receipt)
                self.assertEqual(flow.destination.receipt_count, 1)
                self.assertEqual(flow.destination.calls, 1)

    def test_a_new_review_cannot_bypass_an_unknown_outcome_after_restart(self):
        for boundary in ("before_delivery", "after_delivery"):
            with self.subTest(boundary=boundary), tempfile.TemporaryDirectory() as tmp:
                directory = Path(tmp)
                self.interrupt(directory, boundary)
                calls = int(boundary == "after_delivery")
                with open_exercise(directory) as changed, open_exercise(directory) as original:
                    initial = self.review(original)
                    for field, value in (("destination", "SYNTH-DEST-B"), ("revision", 2),
                                         ("rules", "synthetic-expenses-v2"), ("year", 2025)):
                        changed.change(**{field: value})
                        new = self.review(changed)
                        self.assertEqual(changed.resolve(new), "blocked")
                        self.assertEqual(changed.confirm(new), "resolve_original")
                        self.assertFalse(changed.acknowledge(new))
                        self.assertEqual(changed.destination.calls, calls)
                        changed.change(**{field: getattr(original.binding, field)})
                    self.assertEqual(original.resolve(initial, destination_available=False), "unknown")

                with open_exercise(directory) as original, open_exercise(directory) as changed:
                    changed.change(destination="SYNTH-DEST-B")
                    stale = self.review(changed)
                    self.assertEqual(changed.confirm(stale), "resolve_original")
                    outcome = original.resolve(self.review(original))
                    self.assertEqual(outcome, "SYNTH-RECEIPT-1" if calls else "retry_allowed")
                    self.assertEqual(changed.confirm(stale), "blocked")
                    self.assertEqual(changed.destination.calls, calls)
                    self.assertEqual(changed.confirm(self.review(changed)), f"SYNTH-RECEIPT-{calls + 1}")
                    self.assertEqual(changed.destination.calls, calls + 1)

    def test_stale_preview_across_clients_requires_review_after_lookup(self):
        for outcome in ("timeout_after_commit", "timeout_before_commit"):
            for opened_before in (True, False):
                with self.subTest(outcome=outcome, opened_before=opened_before), tempfile.TemporaryDirectory() as tmp:
                    with open_exercise(Path(tmp)) as a, open_exercise(Path(tmp)) as b:
                        original = self.review(a)
                        b.change(subject=OWNER, destination="SYNTH-DEST-B")
                        if opened_before:
                            other = b.open_preview()
                        self.assertEqual(a.confirm(original, outcome), "unknown")
                        if not opened_before:
                            other = b.open_preview()
                            self.assertTrue(b.acknowledge(other))
                        a.resolve(original)
                        if opened_before:
                            self.assertTrue(b.acknowledge(other))
                        self.assertEqual(b.confirm(other), "superseded")
                        self.assertFalse(b.acknowledge(other))
                        self.assertEqual(b.confirm(other), "blocked")
                        self.assertEqual(a.destination.calls, 1)
                        self.assertEqual(b.confirm(self.review(b)), "SYNTH-RECEIPT-2")

    def test_old_screen_cannot_resolve_a_new_attempt_with_identical_details(self):
        for outcome in ("timeout_before_commit", "timeout_after_commit"):
            for action in ("lookup", "unavailable", "confirm"):
                with self.subTest(outcome=outcome, action=action), tempfile.TemporaryDirectory() as tmp:
                    with open_exercise(Path(tmp)) as a, open_exercise(Path(tmp)) as b:
                        stale = self.review(b)
                        first = self.review(a)
                        self.assertEqual(a.confirm(first, "timeout_before_commit"), "unknown")
                        self.assertEqual(a.resolve(first), "retry_allowed")
                        self.assertEqual(a.confirm(self.review(a), outcome), "unknown")
                        with patch.object(b.destination, "lookup", return_value=None) as lookup:
                            result = (b.confirm(stale) if action == "confirm"
                                      else b.resolve(stale, destination_available=action != "unavailable"))
                            self.assertEqual(result, "superseded")
                            lookup.assert_not_called()
                        self.assertEqual(b.confirm(stale), "blocked")
                        self.assertFalse(b.acknowledge(stale))
                        fresh = self.review(b)
                        self.assertEqual(b.confirm(fresh), "unknown")
                        expected = "retry_allowed" if outcome == "timeout_before_commit" else "SYNTH-RECEIPT-2"
                        self.assertEqual(b.resolve(fresh), expected)
                        self.assertEqual(b.destination.calls, 2)

    def test_old_screen_can_read_a_completed_receipt_without_contacting_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open_exercise(Path(tmp)) as a, open_exercise(Path(tmp)) as b:
                stale = self.review(b)
                receipt = a.confirm(self.review(a))
                with patch.object(b.destination, "lookup") as lookup:
                    self.assertEqual(b.resolve(stale), receipt)
                    self.assertEqual(b.confirm(stale), receipt)
                    lookup.assert_not_called()
                self.assertEqual(b.destination.calls, 1)

    def test_closed_attempt_does_not_expire_other_cases_or_residents(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open_exercise(Path(tmp)) as a, open_exercise(Path(tmp)) as b:
                ready = self.review(b)
                self.assertEqual(a.confirm(self.review(a, "SYNTH-USER-B")), "SYNTH-RECEIPT-1")
                a.change(case="SYNTH-CASE-ineligible-does-not-block")
                self.assertEqual(a.confirm(self.review(a)), "SYNTH-RECEIPT-2")
                self.assertEqual(b.confirm(ready), "SYNTH-RECEIPT-3")

    def test_pending_confirmation_is_scoped_to_one_resident_and_case(self):
        with open_exercise() as flow:
            self.assertEqual(flow.confirm(self.review(flow), "timeout_before_commit"), "unknown")
            self.assertEqual(flow.confirm(self.review(flow, "SYNTH-USER-B")), "SYNTH-RECEIPT-2")
            flow.change(case="SYNTH-CASE-ineligible-does-not-block")
            self.assertEqual(flow.confirm(self.review(flow)), "SYNTH-RECEIPT-3")
            self.assertEqual(flow.destination.calls, 3)

    def test_two_destinations_racing_an_unknown_outcome_only_dispatch_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            ready = Barrier(2, timeout=10)

            def confirm_from_client(desk):
                with open_exercise(directory) as flow:
                    flow.change(destination=desk)
                    preview = self.review(flow)
                    ready.wait()
                    return flow.confirm(preview, "timeout_after_commit")

            with ThreadPoolExecutor(max_workers=2) as pool:
                clients = [pool.submit(confirm_from_client, desk) for desk in ("SYNTH-DEST-A", "SYNTH-DEST-B")]
                self.assertCountEqual([c.result(timeout=15) for c in clients], ["unknown", "resolve_original"])
            with open_exercise(directory) as flow:
                self.assertEqual(flow.destination.calls, 1)
                self.assertEqual(flow.destination.receipt_count, 1)

    def test_two_clients_confirming_the_same_revision_get_one_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            ready = Barrier(2, timeout=5)

            def confirm_from_client():
                with open_exercise(directory) as flow:
                    preview = self.review(flow)
                    ready.wait()
                    return flow.confirm(preview)

            with ThreadPoolExecutor(max_workers=2) as pool:
                clients = [pool.submit(confirm_from_client) for _ in range(2)]
                results = [client.result(timeout=10) for client in clients]

            with open_exercise(directory) as flow:
                receipt = flow.confirm(self.review(flow))
                self.assertIn(receipt, results)
                self.assertTrue(all(r in (receipt, "unknown") for r in results))
                self.assertEqual(flow.destination.calls, 1)
                self.assertEqual(flow.destination.receipt_count, 1)

    def test_a_missing_or_unrelated_destination_cannot_authorize_retry(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as other:
            directory = Path(tmp)
            self.interrupt(directory, "after_delivery")
            destination = directory / "fixture-destination.sqlite"
            original = destination.rename(directory / "saved.sqlite")
            with self.assertRaises(FixtureStoreMismatch), open_exercise(directory):
                pass
            with open_exercise(Path(other)):
                pass
            (Path(other) / destination.name).replace(destination)
            with self.assertRaises(FixtureStoreMismatch), open_exercise(directory):
                pass
            original.replace(destination)
            with open_exercise(directory) as flow:
                self.assertEqual(flow.resolve(self.review(flow)), "SYNTH-RECEIPT-1")
                self.assertEqual(flow.destination.calls, 1)

    def test_terminal_walkthrough_after_lost_response(self):
        with tempfile.TemporaryDirectory() as directory:
            command = [sys.executable, str(Path(__file__).with_name("fixtures.py")),
                       "--rehearse-recovery", directory]

            def run(commands, *args):
                return subprocess.run(command + list(args), input=commands, capture_output=True,
                                      text=True, check=True, timeout=15).stdout

            self.assertIn("明細の確認が必要です", run("", "SYNTH-CASE-mixed-documented-and-review"))
            self.assertNotIn("架空の受付番号", run("q\n"))
            self.assertIn("送信結果は未確認", run("a\nl\n"))
            self.assertNotIn("架空の受付番号", run("q\n"))
            recovered = run("a\ns\nr\nq\n")
            self.assertIn("送信結果は未確認", recovered)
            self.assertIn("架空の受付番号 SYNTH-RECEIPT-1", recovered)
            self.assertIn("架空の受付番号 SYNTH-RECEIPT-1", run("a\ns\nq\n"))
            with open_exercise(Path(directory)) as flow:
                self.assertEqual(flow.destination.calls, 1)

    def test_terminal_unavailable_lookup_cannot_authorize_a_retry(self):
        for interruption, receipts in (("b", 0), ("l", 1)):
            with self.subTest(interruption=interruption), tempfile.TemporaryDirectory() as directory:
                def run(commands):
                    program = [sys.executable, str(Path(__file__).with_name("fixtures.py")),
                               "--rehearse-recovery", directory, "--desk", "B"]
                    return subprocess.run(program, input=commands, capture_output=True, text=True,
                                          check=True, timeout=15).stdout

                def counts():
                    with open_exercise(Path(directory)) as flow:
                        return flow.destination.calls, flow.destination.receipt_count

                self.assertIn("送信結果は未確認", run(f"a\n{interruption}\n"))
                pending = run("a\nu\ns\nq\n")
                self.assertEqual(pending.count("送信結果は未確認"), 2)
                self.assertNotIn("架空の受付番号", pending)
                self.assertEqual(counts(), (1, receipts))
                lookup = run("a\nr\ns\nq\n")
                self.assertEqual(counts(), (1, receipts))
                if receipts:
                    self.assertIn("SYNTH-RECEIPT-1", lookup)
                    self.assertNotIn("記録はありません", lookup)
                else:
                    self.assertIn("記録はありません", lookup)
                    self.assertNotIn("架空の受付番号", lookup)
                    run("s\n")
                    self.assertEqual(counts(), (1, 0))
                    self.assertIn("SYNTH-RECEIPT-2", run("a\ns\nq\n"))
                    self.assertEqual(counts(), (2, 1))

    def test_pending_hint_requires_the_same_review_and_never_contacts_the_destination(self):
        with tempfile.TemporaryDirectory() as directory, open_exercise(Path(directory)) as flow:
            original = flow.binding
            self.assertEqual(flow.confirm(self.review(flow), "timeout_before_commit"), "unknown")
            with patch.object(flow.destination, "lookup", side_effect=AssertionError):
                flow.change(destination="SYNTH-DEST-B")
                preview = flow.open_preview()
                self.assertIsNone(flow.pending_desk(preview))
                self.assertTrue(flow.acknowledge(preview))
                self.assertEqual(flow.pending_desk(preview), "A")
                for change in (dict(subject="SYNTH-USER-B"), dict(revision=2), dict(rules="other"),
                               dict(case="SYNTH-CASE-ineligible-does-not-block")):
                    flow.change(subject=OWNER, revision=original.revision, rules=original.rules)
                    flow.change(**change)
                    current = flow.open_preview()
                    self.assertTrue(flow.acknowledge(current))
                    self.assertIsNone(flow.pending_desk(preview))
                    self.assertIsNone(flow.pending_desk(current))
                self.assertEqual(flow.destination.calls, 1)
            flow.change(destination=original.destination, rules=original.rules, case=original.case)
            current = self.review(flow)
            self.assertEqual(flow.resolve(current), "retry_allowed")
            self.assertIsNone(flow.pending_desk(current))

    def test_terminal_desk_switch_requires_original_lookup(self):
        program = [sys.executable, str(Path(__file__).with_name("fixtures.py"))]
        with tempfile.TemporaryDirectory() as directory:
            def run(commands, *args):
                return subprocess.run([*program, "--rehearse-recovery", directory, *args], input=commands,
                                      capture_output=True, text=True, check=True, timeout=15).stdout

            lost = run("a\nl\n", "--desk", "B")
            self.assertIn("架空の送信先 B", lost)
            self.assertIn("送信結果は未確認", lost)
            self.assertNotIn("--desk B", run("q\n"))
            blocked = run("a\n")
            self.assertIn("--desk B", blocked)
            self.assertNotIn("s 送信を確認", blocked)
            self.assertIn("架空の送信先 A", blocked)
            self.assertIn("元の内容で送信結果を照会", blocked)
            self.assertNotIn("SYNTH-RECEIPT", blocked)
            resumed = run("a\nr\nq\n", "--desk", "B")
            self.assertIn("送信先 B の結果が未確認です。r で照会", resumed)
            self.assertIn("SYNTH-RECEIPT-1", resumed)
            self.assertNotIn("--desk B", run("a\nq\n"))
            with open_exercise(Path(directory)) as flow:
                self.assertEqual(flow.destination.calls, 1)
            for args in (["--desk", "A"], ["--rehearse-recovery", directory, "--desk", "external"]):
                result = subprocess.run(program + args, capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode, 2)

    def test_restart_after_receipt_commit_returns_it_without_delivery_or_lookup(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self.interrupt(directory, "after_receipt")
            with open_exercise(directory) as flow:
                preview = self.review(flow)
                receipt = flow.destination.lookup(flow.binding)
                self.assertIsNotNone(receipt)
                with patch.object(flow.destination, "lookup", side_effect=AssertionError("Unexpected lookup")):
                    self.assertEqual(flow.confirm(preview), receipt)
                    self.assertEqual(flow.resolve(preview, destination_available=False), receipt)
                self.assertEqual(flow.destination.receipt_count, 1)
                self.assertEqual(flow.destination.calls, 1)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--interrupt":
        interrupt_confirmation(Path(sys.argv[2]), sys.argv[3])
    else:
        unittest.main()
