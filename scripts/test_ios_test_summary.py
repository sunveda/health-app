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

    def test_named_wellness_cases_must_pass_under_the_ui_target(self):
        unit = self.bundle("Unit test bundle", "HealthAppTests", ["Passed"])
        ui = self.bundle("UI test bundle", "HealthAppUITests", ["Passed", "Passed"])
        required = ["WellnessSampleTests/testEmpty()", "WellnessSampleTests/testRetry()"]
        first, second = ui["children"][0]["children"]
        first["nodeIdentifier"], second["nodeIdentifier"] = required
        unit["children"][0]["children"][0]["nodeIdentifier"] = required[1]
        tree = {"testNodes": [unit, ui]}
        self.assertTrue(report_targets(tree, io.StringIO(), required))

        for change in [{"result": "Skipped"}, {"result": "Failed"}, {"nodeType": "Test Case Run"},
                       {"nodeIdentifier": "ExpenseTests/testRetry()"}, {"nodeIdentifier": None}, {"nodeIdentifier": []}]:
            with self.subTest(change=change):
                changed = {**second, **change}
                ui["children"][0]["children"] = [first, changed]
                output = io.StringIO()
                self.assertFalse(report_targets(tree, output, required))
                self.assertIn(f"{required[1]}: did not pass.", output.getvalue())

    def test_unit_safeguards_must_pass_in_the_unit_bundle_even_when_ui_matches(self):
        unit = self.bundle("Unit test bundle", "HealthAppTests", ["Passed", "Passed"])
        ui = self.bundle("UI test bundle", "HealthAppUITests", ["Passed"])
        required = ["ExpenseReviewTests/testPackaged()", "HealthAppTests/testPrivacy()"]
        first, second = unit["children"][0]["children"]
        first["nodeIdentifier"], second["nodeIdentifier"] = required
        ui["children"][0]["children"][0]["nodeIdentifier"] = required[1]
        tree = {"testNodes": [unit, ui]}
        self.assertTrue(report_targets(tree, io.StringIO(), required_unit_cases=required))
        for change in [{"result": "Skipped"}, {"result": "Failed"}, {"nodeType": "Test Case Run"},
                       {"nodeIdentifier": None}, {"nodeIdentifier": required[0]}]:
            with self.subTest(change=change):
                changed = {**second, **change, "failureText": "private fixture"}
                unit["children"][0]["children"] = [first, changed]
                output = io.StringIO()
                self.assertFalse(report_targets(tree, output, required_unit_cases=required))
                self.assertIn(f"{required[1]}: did not pass.", output.getvalue())
                self.assertNotIn("private fixture", output.getvalue())

    def test_identical_identifiers_are_checked_separately_in_each_bundle(self):
        unit = self.bundle("Unit test bundle", "HealthAppTests", ["Passed"])
        ui = self.bundle("UI test bundle", "HealthAppUITests", ["Passed"])
        tree = {"testNodes": [unit, ui]}
        shared = "SampleTests/testRead()"
        for bundle in [unit, ui]:
            bundle["children"][0]["children"][0]["nodeIdentifier"] = shared
        self.assertTrue(report_targets(tree, io.StringIO(), [shared], [shared]))
        ui["children"][0]["children"][0]["nodeIdentifier"] = "Different/testRead()"
        self.assertFalse(report_targets(tree, io.StringIO(), [shared], [shared]))

    def test_rejects_unreadable_tree(self):
        for tree in [{}, {"testNodes": [None]}, {"testNodes": [{"children": None}]}]:
            with self.subTest(tree=tree), self.assertRaises(ValueError):
                report_targets(tree, io.StringIO())
