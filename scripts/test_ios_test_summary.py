import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ios_test_summary import report, report_failure_locations, report_targets


def summary(passed, failed, skipped):
    return {"passedTests": passed, "failedTests": failed, "skippedTests": skipped}


class TestSummaryTests(unittest.TestCase):
    def test_reports_only_failure_source_locations(self):
        message = {"nodeType": "Failure Message", "name": "private assertion",
                   "sourceLocation": {"filePath": "/private/tmp/ExpenseWalkthroughTests.swift", "lineNumber": 72}}
        output = io.StringIO()
        report_failure_locations({"testNodes": [{"children": [message, dict(message, nodeType="Test Case")]}]}, output)
        self.assertEqual(output.getvalue(), "ExpenseWalkthroughTests.swift:72\n")

    def test_reports_portal_status_failures_without_the_status_or_device_path(self):
        output = io.StringIO()
        report_failure_locations({"testNodes": [{
            "nodeType": "Failure Message",
            "name": "private status",
            "sourceLocation": {"filePath": "/private/PortalStatusTests.swift", "lineNumber": 33},
        }]}, output)
        self.assertEqual(output.getvalue(), "PortalStatusTests.swift:33\n")

    def test_runner_timeout_is_recognized_once_without_recording_private_details(self):
        detail = ("The test runner failed to initialize for UI testing. "
                  "(Underlying Error: Timed out while loading Accessibility.)")
        full = "HealthAppUITests-Runner (11614) encountered an error (" + detail + ")"
        ax = detail.replace("while loading Accessibility.", "waiting for AX loaded notification")
        wrapped = full.replace(detail, ax)
        expected = "XCTest UI runner timed out loading Accessibility during startup."
        for summary_text, tree_text, match in [
            (full, None, True), (None, detail, True), (full, full, True),
            (ax, None, True), (wrapped, wrapped, True), (None, ax, True),
            ("private " + ax, wrapped + "\nprivate", False),
            ("Timed out waiting for AX loaded notification", wrapped.replace("11614", "１１６１４"), False),
            (ax.replace("AX", "AXS"), wrapped.replace("HealthAppUI", "OtherUI"), False),
            ("private " + full, detail + " /private/path", False),
            ("Timed out while loading Accessibility.", full.replace("11614", "private"), False),
            (["private"], {"name": full}, False),
        ]:
            data = {**summary(18, 1, 0), "testFailures": [{"failureText": summary_text}]}
            tree = {"testNodes": [{"name": full, "nodeType": "Test Case", "children": [
                {"nodeType": "Failure Message", "name": tree_text}
            ]}]}
            with self.subTest(match=match), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "tree.json"
                path.write_text(json.dumps(tree))
                cmd = [sys.executable, str(Path(__file__).with_name("ios_test_summary.py"))]
                if tree_text is not None:
                    cmd.extend(["--test-tree", str(path)])
                result = subprocess.run(cmd, input=json.dumps(data), text=True, capture_output=True)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout.count(expected), int(match))
                for fragment in ("11614", "private", "Underlying Error", "Traceback"):
                    self.assertNotIn(fragment, result.stdout + result.stderr)

    def test_omits_unavailable_or_invalid_locations(self):
        output = io.StringIO()
        locations = [None, {}, "private assertion", ["private"], {"filePath": "ExpenseReviewTests.swift", "lineNumber": False},
                     {"filePath": "ExpenseReviewTests.swift", "lineNumber": 0},
                     {"filePath": "/private/tmp/Private.swift", "lineNumber": 10},
                     {"filePath": "fixture\nTest.swift", "lineNumber": 72}]
        report_failure_locations({"testNodes": [
            {"nodeType": "Failure Message", "sourceLocation": source} for source in locations
        ]}, output)
        self.assertEqual(output.getvalue(), "")

    def test_reports_counts_without_printing_test_contents(self):
        data = summary(17, 0, 1)
        data["testFailures"] = []
        output = io.StringIO()
        self.assertTrue(report(data, output))
        self.assertEqual(output.getvalue(), "iOS simulator tests: 17 passed, 0 failed, 1 skipped.\n")

    def test_summary_cannot_pass_with_failures_or_a_malformed_failure_list(self):
        for failures in [[{"failureText": "private assertion"}], None, {}, False, "private"]:
            with self.subTest(failures=failures):
                output = io.StringIO()
                self.assertFalse(report({**summary(2, 0, 0), "testFailures": failures}, output))
                self.assertNotIn("private", output.getvalue())

    def test_expected_failures_must_be_zero_in_summary_and_configuration(self):
        for where in ("summary", "configuration"):
            for value in (1, -1, False, None, 0.0, "private", ["private"]):
                with self.subTest(where=where, value=value):
                    run = {**summary(2, 0, 0), "expectedFailures": 0}
                    data = {**run, "devicesAndConfigurations": [run]}
                    target = data if where == "summary" else run
                    target["expectedFailures"] = value
                    output = io.StringIO()
                    self.assertFalse(report(data, output))
                    self.assertIn("zero expected failures", output.getvalue())
                    self.assertNotIn("private", output.getvalue())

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

    def test_failed_parent_or_nested_failure_overrides_passing_case_counts(self):
        for kind in ["Test Plan", "Unit test bundle", "UI test bundle", "Test Suite",
                     "Test Case Run", "Failure Message"]:
            unit = self.bundle("Unit test bundle", "HealthAppTests", ["Passed"])
            ui = self.bundle("UI test bundle", "HealthAppUITests", ["Passed"])
            for target in [unit, ui]:
                target["children"][0]["children"][0]["nodeIdentifier"] = "Example/testA()"
            plan = {"nodeType": "Test Plan", "children": [unit, ui]}
            if kind in ("Failure Message", "Test Case Run"):
                node = {"nodeType": kind, "name": "private detail"}
                ui["children"][0]["children"][0]["children"] = [node]
            else:
                node = next(n for n in [plan, unit, ui, ui["children"][0]] if n["nodeType"] == kind)
            if kind != "Failure Message":
                node["result"] = "Failed"
            with self.subTest(kind=kind):
                output = io.StringIO()
                self.assertFalse(report_targets({"testNodes": [plan]}, output, summary=summary(2, 0, 0)))
                self.assertNotIn("private", output.getvalue())

    def test_single_case_attempts_agree_with_each_parent_across_wrappers(self):
        unit = self.bundle("Unit test bundle", "HealthAppTests", ["Passed"])
        ui = self.bundle("UI test bundle", "HealthAppUITests", ["Passed", "Skipped"])
        unit_case = unit["children"][0]["children"][0]
        passed, skipped = ui["children"][0]["children"]
        run = {"nodeType": "Test Case Run", "result": "Passed", "name": "private attempt"}
        repeat = {"nodeType": "Repetition", "children": [run]}
        tree = {"testNodes": [unit, ui]}
        unit_case.update(nodeIdentifier="Unit/testA()", children=[run])
        passed.update(nodeIdentifier="UI/testA()", children=[repeat])
        skipped.update(nodeIdentifier="UI/testB()", children=[
            {**run, "result": "Skipped", "children": [{"nodeType": "Skip Message"}]},
        ])

        def verify():
            output = io.StringIO()
            result = report_targets(tree, output, summary=summary(2, 0, 1))
            self.assertNotIn("private", output.getvalue())
            return result

        self.assertTrue(verify())
        for children in [
            [run, run],
            [repeat, {"nodeType": "Device", "children": [repeat]}],
            [{"nodeType": "Repetition"}, {"nodeType": "Repetition"}],
            [{**run, "result": "Skipped"}],
            [{**run, "result": "unknown"}],
            [{**run, "result": "Expected Failure"}],
            [{**run, "children": [{"nodeType": "Skip Message", "name": "private skip"}]}],
            [{"nodeType": "Expected Failure", "name": "private reason"}],
            [{"nodeType": "Repetition", "result": "Skipped", "children": [run]}],
        ]:
            with self.subTest(children=children):
                passed["children"] = children
                self.assertFalse(verify())
        passed["children"] = [repeat]
        skipped["children"] = [run]
        self.assertFalse(verify())
        skipped["children"] = []
        self.assertTrue(verify())
        tree["testNodes"].append(run)
        self.assertFalse(verify())

    def test_cli_reports_only_known_test_source_locations_on_failure(self):
        unit = self.bundle("Unit test bundle", "HealthAppTests", ["Passed"])
        ui = self.bundle("UI test bundle", "HealthAppUITests", ["Failed"])
        for target in [unit, ui]:
            target["children"][0]["children"][0]["nodeIdentifier"] = "Private/testFixture()"
        ui["children"][0]["children"][0]["children"] = [
            {"nodeType": "Failure Message", "name": "private assertion", "sourceLocation": location}
            for location in [{"filePath": "/private/tests/ExpenseWalkthroughTests.swift", "lineNumber": 51},
                             {"filePath": "/private/Private.swift", "lineNumber": 72}, ["private"], None]
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-tree.json"
            path.write_text(json.dumps({"testNodes": [unit, ui]}))
            result = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("ios_test_summary.py")), "--test-tree", str(path)],
                input=json.dumps({**summary(1, 1, 0), "testFailures": [{"name": "private text"}]}),
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("ExpenseWalkthroughTests.swift:51", result.stdout)
        self.assertNotIn("private", (result.stdout + result.stderr).lower())
        self.assertNotIn("Traceback", result.stderr)

    def test_rejects_unreadable_tree(self):
        for tree in [{}, {"testNodes": [None]}, {"testNodes": [{"children": None}]}]:
            with self.subTest(tree=tree), self.assertRaises(ValueError):
                report_targets(tree, io.StringIO())

    def test_command_reconciles_the_same_run_without_printing_private_input(self):
        unit = self.bundle("Unit test bundle", "HealthAppTests", ["Passed"])
        ui = self.bundle("UI test bundle", "HealthAppUITests", ["Passed", "Skipped"])
        unit_case = unit["children"][0]["children"][0]
        ui_cases = ui["children"][0]["children"]
        unit_case["nodeIdentifier"] = ui_cases[0]["nodeIdentifier"] = "Example/testA()"
        ui_cases[1]["nodeIdentifier"] = "Private/testB()"
        tree = {"testNodes": [unit, ui]}
        good = {**summary(2, 0, 1), "totalTestCount": 3, "result": "Passed"}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-tree.json"

            def run(data):
                result = subprocess.run(
                    [sys.executable, str(Path(__file__).with_name("ios_test_summary.py")),
                     "--test-tree", str(path), "--require-ui-case", "Example/testA()",
                     "--require-unit-case", "Example/testA()"],
                    input=json.dumps(data), capture_output=True, text=True, check=False,
                )
                self.assertNotIn("private", (result.stdout + result.stderr).lower())
                self.assertNotIn("Traceback", result.stderr)
                return result.returncode

            path.write_text(json.dumps(tree))
            self.assertEqual(run(good), 0)
            for changes in ({"totalTestCount": 4}, {"totalTestCount": True}, {"result": "Failed"},
                            {"passedTests": 3, "skippedTests": 0}, {"passedTests": 1, "totalTestCount": 2}):
                with self.subTest(changes=changes):
                    self.assertEqual(run({**good, **changes}), 1)
            for changes in ({"nodeIdentifier": "Example/testA()"}, {"nodeIdentifier": None},
                            {"result": "Failed"}, {"result": "unknown"}):
                original = ui_cases[1]
                ui_cases[1] = {**original, **changes, "failureText": "private fixture"}
                path.write_text(json.dumps(tree))
                with self.subTest(changes=changes):
                    self.assertEqual(run(good), 1)
                ui_cases[1] = original
            path.write_bytes(b"\xffprivate")
            self.assertEqual(run(good), 1)
            path.unlink()
            self.assertEqual(run(good), 1)


class DestinationTests(unittest.TestCase):
    def test_cli_requires_matching_single_simulator_configuration_and_counts(self):
        device_id = "A1234567-1234-1234-1234-123456789ABC"
        device = {"deviceId": device_id, "platform": "iOS Simulator", "deviceName": "private name"}
        plan = {"configurationId": "1", "configurationName": "private plan"}
        run = {"device": device, "testPlanConfiguration": plan, **summary(2, 0, 0)}
        data = {**summary(2, 0, 0), "devicesAndConfigurations": [run]}
        bundles = []
        for kind, name in [("Unit", "HealthAppTests"), ("UI", "HealthAppUITests")]:
            bundles.append({"name": name, "nodeType": kind + " test bundle", "children": [
                {"nodeType": "Test Case", "nodeIdentifier": "Test/testExample()", "result": "Passed"}
            ]})
        tree = {"devices": [device], "testPlanConfigurations": [plan], "testNodes": bundles}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tree.json"

            def verify(summary_data=data, nodes=tree, selected=device_id.lower()):
                path.write_text(json.dumps(nodes))
                result = subprocess.run(
                    [sys.executable, str(Path(__file__).with_name("ios_test_summary.py")),
                     "--test-tree", str(path), "--simulator-id", selected],
                    input=json.dumps(summary_data), capture_output=True, text=True, check=False,
                )
                output = (result.stdout + result.stderr).lower()
                self.assertNotIn(device_id.lower(), output)
                self.assertNotIn("private", output)
                self.assertNotIn("traceback", output)
                return result.returncode

            self.assertEqual(verify(), 0)
            clean = {**data, "expectedFailures": 0,
                     "devicesAndConfigurations": [{**run, "expectedFailures": 0}]}
            self.assertEqual(verify(clean), 0)
            self.assertEqual(verify({**clean, "expectedFailures": 1}), 1)
            self.assertEqual(verify({**clean, "devicesAndConfigurations": [{**run, "expectedFailures": 1}]}), 1)
            self.assertEqual(verify(selected=""), 1)
            self.assertEqual(verify(selected="B" + device_id[1:]), 1)
            for runs in [[], [run, run], [None], [{**run, "device": None}],
                         [{**run, "testPlanConfiguration": {"configurationId": "2"}}],
                         [{**run, "passedTests": 1}], [{**run, "skippedTests": False}],
                         [{**run, "device": {**device, "platform": "iOS"}}]]:
                self.assertEqual(verify({**data, "devicesAndConfigurations": runs}), 1)
            for changes in [{"devices": []}, {"devices": [device, device]},
                            {"devices": [{**device, "deviceId": "private other"}]},
                            {"devices": [{**device, "platform": "iOS"}]},
                            {"testPlanConfigurations": [plan, plan]},
                            {"testPlanConfigurations": [{}]}]:
                self.assertEqual(verify(nodes={**tree, **changes}), 1)
