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

    def run_walkthrough(self, directory, commands, *args):
        command = [sys.executable, str(Path(__file__).with_name("fixtures.py")),
                   "--rehearse-recovery", directory, *args]
        return subprocess.run(command, input=commands, capture_output=True,
                              text=True, check=True, timeout=15).stdout

    def test_terminal_walkthrough_after_lost_response(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertIn("明細の確認が必要です", self.run_walkthrough(directory, "", "SYNTH-CASE-mixed-documented-and-review"))
            self.assertNotIn("架空の受付番号", self.run_walkthrough(directory, "q\n"))
            self.assertIn("送信結果は未確認", self.run_walkthrough(directory, "a\nl\n"))
            self.assertNotIn("架空の受付番号", self.run_walkthrough(directory, "q\n"))
            recovered = self.run_walkthrough(directory, "a\ns\nr\nq\n")
            self.assertIn("送信結果は未確認", recovered)
            self.assertIn("架空の受付番号 SYNTH-RECEIPT-1", recovered)
            self.assertIn("架空の受付番号 SYNTH-RECEIPT-1", self.run_walkthrough(directory, "a\ns\nq\n"))
            with open_exercise(Path(directory)) as flow:
                self.assertEqual(flow.destination.calls, 1)

    def test_terminal_two_residents_recover_only_their_own_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertIn("送信結果は未確認", self.run_walkthrough(directory, "a\nl\n"))
            switched = self.run_walkthrough(
                directory, "a\nr\ns\nx\nr\ns\n1\na\nr\ns\nq\n", "--resident", "B"
            )
            before_logout, rest = switched.split("ログアウトしました。")
            signed_out, back_as_a = rest.split("現在の架空の利用者：A")
            self.assertIn("現在の架空の利用者：B", before_logout)
            self.assertIn("照会が必要な送信はありません", before_logout)
            self.assertIn("SYNTH-RECEIPT-2", before_logout)
            self.assertNotIn("SYNTH-RECEIPT-1", before_logout)
            self.assertNotIn("SYNTH-RECEIPT", signed_out)
            self.assertEqual(signed_out.count("利用者を選択してください"), 2)
            self.assertIn("注意事項を理解しました", back_as_a)
            self.assertEqual(back_as_a.count("SYNTH-RECEIPT-1"), 2)
            self.assertNotIn("SYNTH-RECEIPT-2", back_as_a)
            with open_exercise(Path(directory)) as flow:
                self.assertEqual(flow.destination.calls, 2)
                self.assertEqual(flow.destination.receipt_count, 2)

    def test_terminal_switch_requires_new_acknowledgement(self):
        with tempfile.TemporaryDirectory() as directory:
            for command in ("s", "r"):
                output = self.run_walkthrough(directory, f"x\n2\na\ns\nx\n1\n{command}\n", "--resident", "A")
                returned = output.rsplit("現在の架空の利用者：A", 1)[1]
                self.assertIn("注意事項を理解しました", returned)
                self.assertNotIn("架空の受付番号", returned)
            with open_exercise(Path(directory)) as flow:
                self.assertEqual(flow.destination.calls, 1)
                self.assertEqual(flow.destination.receipt_count, 1)

    def test_terminal_lost_request_unavailable_lookup_and_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertIn("送信結果は未確認", self.run_walkthrough(directory, "a\nb\n"))
            pending = self.run_walkthrough(directory, "a\nu\ns\nq\n")
            self.assertIn("架空の送信先に接続できません", pending)
            self.assertEqual(pending.count("送信結果は未確認"), 2)
            self.assertNotIn("架空の受付番号", pending)
            with open_exercise(Path(directory)) as flow:
                self.assertEqual(flow.destination.calls, 1)
                self.assertEqual(flow.destination.receipt_count, 0)

            retry = self.run_walkthrough(directory, "a\nr\nf\nq\n")
            self.assertIn("架空の送信先に記録はありません", retry)
            self.assertIn("受付を拒否しました", retry)
            self.assertNotIn("架空の受付番号", retry)
            delivered = self.run_walkthrough(directory, "a\ns\ns\nq\n")
            self.assertEqual(delivered.count("架空の受付番号 SYNTH-RECEIPT-3"), 2)
            with open_exercise(Path(directory)) as flow:
                self.assertEqual(flow.destination.calls, 3)
                self.assertEqual(flow.destination.receipt_count, 1)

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
