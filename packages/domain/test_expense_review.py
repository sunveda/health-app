"""Acceptance checks through the offline fixture command's Japanese review mode."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fixtures import load_fixture_document

CLI = Path(__file__).resolve().with_name("fixtures.py")
CASES = load_fixture_document()["cases"]
READY = "SYNTH-CASE-documented-consultation"
MIXED = "SYNTH-CASE-mixed-documented-and-review"
SAMPLE = "出力プレビュー（見本）"
ACKNOWLEDGED = "このサンプルの注意事項を確認しました。"


class ExpenseReviewTests(unittest.TestCase):
    def walk(self, commands, case_id=None):
        args = [sys.executable, str(CLI), "--review"]
        if case_id:
            args.append(case_id)
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                args, cwd=directory, input=commands, capture_output=True,
                encoding="utf-8", check=True, timeout=5,
            )
            self.assertEqual(list(Path(directory).iterdir()), [])
        return result.stdout

    def test_requires_acknowledgement_and_a_separate_preview_action(self):
        self.assertNotIn(SAMPLE, self.walk("p\nq\n", READY))
        acknowledged = self.walk("a\n", READY)
        self.assertIn(ACKNOWLEDGED, acknowledged)
        self.assertNotIn(SAMPLE, acknowledged)
        shown = self.walk("a\np\nq\n", READY)
        self.assertIn("支払額 15,000円 ｜ 補填額 3,000円 ｜ 集計対象額 12,000円", shown)
        self.assertIn("判定ルール synthetic-expenses-v1", shown.split(ACKNOWLEDGED)[0])
        self.assertIn("表示先 この端末のコンソール", shown.split(ACKNOWLEDGED)[0])
        self.assertIn(SAMPLE + " ｜ 2024年 ｜ 12,000円", shown)
        self.assertIn("SYNTH-LINE-001 ｜ 12,000円", shown.split(SAMPLE)[1])

    def test_preview_shows_only_contributing_lines(self):
        result = self.walk("a\np\nq\n", "SYNTH-CASE-ineligible-does-not-block")
        details, sample = result.split(SAMPLE)
        self.assertIn("対象外の区分", details)
        self.assertIn("SYNTH-LINE-010 ｜ 20,000円", sample)
        self.assertNotIn("SYNTH-LINE-009", sample)

    def test_all_nonready_cases_block_both_steps(self):
        for case in CASES:
            if case["expected"]["calculationStatus"] == "ready_for_export":
                continue
            with self.subTest(case=case["id"]):
                result = self.walk("a\np\nq\n", case["id"])
                self.assertIn(case["titleJa"], result)
                self.assertNotIn(ACKNOWLEDGED, result)
                self.assertNotIn(SAMPLE, result)
                if case["id"] == MIXED:
                    self.assertIn("暫定小計 6,000円", result)
                    self.assertIn("必要な記録がありません", result)
                if not case["lines"]:
                    self.assertIn("このサンプルには明細がありません。", result)

    def test_cancelling_or_reselecting_requires_fresh_acknowledgement(self):
        self.assertNotIn(SAMPLE, self.walk("a\nc\np\nq\n", READY))
        other = "SYNTH-CASE-ineligible-does-not-block"
        for case_id in [READY, other]:
            with self.subTest(case=case_id):
                number = next(i for i, c in enumerate(CASES, 1) if c["id"] == case_id)
                result = self.walk(f"a\nb\n{number}\np\nq\n", READY)
                self.assertNotIn(SAMPLE, result)

    def test_browsing_starts_with_choices_and_eof_exits(self):
        menu = self.walk("unknown\n")
        self.assertIn("一覧にある番号を入力してください。", menu)
        for case in CASES:
            self.assertIn(case["titleJa"], menu)
        self.assertNotIn(SAMPLE, menu)
        self.assertNotIn(ACKNOWLEDGED, menu)
