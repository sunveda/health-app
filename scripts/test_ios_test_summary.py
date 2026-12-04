import io
import unittest

from ios_test_summary import report, report_targets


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


class TestTargetResults(unittest.TestCase):
    def bundle(self, kind, name, results):
        return {"nodeType": kind, "name": name, "children": [
            {"nodeType": "Test Suite", "children": [
                {"nodeType": "Test Case", "result": result} for result in results
            ]}
        ]}

    def check(self, *bundles):
        output = io.StringIO()
        result = report_targets({"testNodes": [{"nodeType": "Test Plan", "children": list(bundles)}]}, output)
        return result, output.getvalue()

    def test_counts_only_cases_in_the_matching_bundles(self):
        unit = self.bundle("Unit test bundle", "HealthAppTests", ["Passed", "Passed", "Skipped"])
        ui = self.bundle("UI test bundle", "HealthAppUITests", ["Passed"])
        other = self.bundle("UI test bundle", "AnotherAppUITests", ["Passed"])
        self.assertEqual(self.check(unit, ui, other), (True, "HealthAppTests: 2 passed.\nHealthAppUITests: 1 passed.\n"))

    def test_missing_skipped_or_mislabeled_targets_cannot_satisfy_the_scheme(self):
        unit = self.bundle("Unit test bundle", "HealthAppTests", ["Passed"])
        ui = self.bundle("UI test bundle", "HealthAppUITests", ["Passed"])
        skipped = self.bundle("UI test bundle", "HealthAppUITests", ["Skipped"])
        mislabeled = self.bundle("Unit test bundle", "HealthAppUITests", ["Passed"])
        for bundles in [[], [unit], [ui], [unit, skipped], [unit, mislabeled]]:
            with self.subTest(bundles=bundles):
                self.assertFalse(self.check(*bundles)[0])

    def test_rejects_unreadable_tree(self):
        for tree in [{}, {"testNodes": [None]}, {"testNodes": [{"children": None}]}]:
            with self.subTest(tree=tree), self.assertRaises(ValueError):
                report_targets(tree, io.StringIO())
