import io
import unittest

from ios_test_summary import report


def summary(passed, failed, skipped):
    return {"passedTests": passed, "failedTests": failed, "skippedTests": skipped}


class TestSummaryTests(unittest.TestCase):
    def test_reports_counts_without_printing_test_contents(self):
        data = summary(17, 0, 1)
        data["testFailures"] = [{"failureText": "fixture details"}]
        output = io.StringIO()
        self.assertTrue(report(data, output))
        self.assertEqual(output.getvalue(), "iOS simulator tests: 17 passed, 0 failed, 1 skipped.\n")

    def test_empty_all_skipped_and_failed_runs_do_not_pass(self):
        for data in [summary(0, 0, 0), summary(0, 0, 3), summary(17, 1, 0)]:
            with self.subTest(data=data):
                self.assertFalse(report(data, io.StringIO()))

    def test_rejects_incomplete_or_invalid_summary(self):
        for data in [None, {}, {"failedTests": 0, "skippedTests": 0},
                     summary(True, 0, 0), summary(1, 0, -1)]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                report(data, io.StringIO())
