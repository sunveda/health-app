import io
import json
import subprocess
import unittest
from unittest.mock import Mock, patch

from ios_failed_run import diagnose


class FailedRunTests(unittest.TestCase):
    @patch("ios_failed_run.subprocess.run")
    def test_reports_only_known_locations_from_a_readable_bundle(self, run):
        tree = {"testNodes": [{
            "nodeType": "Failure Message", "name": "private assertion",
            "sourceLocation": {"filePath": "/private/PortalStatusTests.swift", "lineNumber": 17},
        }]}
        run.return_value.stdout = json.dumps(tree).encode()
        output = io.StringIO()
        diagnose("/private/run.xcresult", output)
        self.assertEqual(output.getvalue(), "PortalStatusTests.swift:17\n")
        self.assertEqual(run.call_args.args[0], [
            "xcrun", "xcresulttool", "get", "test-results", "tests", "--path", "/private/run.xcresult",
        ])
        self.assertIs(run.call_args.kwargs["check"], True)
        self.assertEqual(run.call_args.kwargs["stderr"], subprocess.DEVNULL)
        self.assertGreater(run.call_args.kwargs["timeout"], 0)

    @patch("ios_failed_run.subprocess.run")
    def test_startup_diagnostic_can_survive_either_partial_result_and_never_duplicates(self, run):
        detail = ("The test runner failed to initialize for UI testing. "
                  "(Underlying Error: Timed out while loading Accessibility.)")
        summary = {"testFailures": [{"failureText":
                   "HealthAppUITests-Runner (5521) encountered an error (" + detail + ")"}]}
        tree = {"testNodes": [{"nodeType": "Failure Message", "name": detail,
                               "sourceLocation": {"filePath": "/private/PortalStatusTests.swift", "lineNumber": 3}}]}
        unavailable = subprocess.TimeoutExpired("private", 30)
        for tests, stats in [(tree, summary), (tree, unavailable), (unavailable, summary)]:
            with self.subTest(tree=tests is tree, summary=stats is summary):
                def result(args, **kwargs):
                    self.assertEqual(args[:4], ["xcrun", "xcresulttool", "get", "test-results"])
                    self.assertEqual(args[5:], ["--path", "/private/input.xcresult"])
                    self.assertIs(kwargs["stderr"], subprocess.DEVNULL)
                    self.assertTrue(0 < kwargs["timeout"] <= 30)
                    value = {"tests": tests, "summary": stats}[args[4]]
                    if value is unavailable:
                        raise value
                    return Mock(stdout=json.dumps(value).encode())

                run.side_effect = result
                output = io.StringIO()
                diagnose("/private/input.xcresult", output)
                text = output.getvalue()
                self.assertEqual(text.count("XCTest UI runner timed out loading Accessibility during startup."), 1)
                self.assertEqual("PortalStatusTests.swift:3" in text, tests is tree)
                for fragment in ("private", "5521", "Underlying Error", "Traceback"):
                    self.assertNotIn(fragment, text)

    @patch("ios_failed_run.subprocess.run")
    def test_partial_timeout_text_and_non_failure_nodes_are_not_diagnoses(self, run):
        private = "private Timed out while loading Accessibility."
        data = {"testNodes": [{"nodeType": "Test Case", "name": private}],
                "testFailures": [{"failureText": private}]}
        run.return_value.stdout = json.dumps(data).encode()
        output = io.StringIO()
        diagnose("private", output)
        self.assertEqual(output.getvalue(), "")

    @patch("ios_failed_run.subprocess.run")
    def test_rotation_reports_only_expected_layout_fields_at_the_call_site(self, run):
        message = "Layout timeout expected landscape device landscape window 466x678"
        cases = [
            (message, " expected landscape, device landscape, window 466x678 pt"),
            ("failed - " + message, " expected landscape, device landscape, window 466x678 pt"),
            ("Layout timeout expected portrait device other window 0x0",
             " expected portrait, device other, window 0x0 pt"),
            (message + "\nprivate", ""), ("private " + message, ""),
            (message.replace("466", "123456"), ""), (message.replace("678", "６７８"), ""),
            (message.replace("device landscape", "device private"), ""), (None, ""), ({}, ""),
        ]
        for name, expected in cases:
            with self.subTest(name=name):
                node = {"nodeType": "Failure Message", "name": name, "sourceLocation": {
                    "filePath": "/private/ExpenseWalkthroughTests.swift", "lineNumber": 81}}
                run.return_value.stdout = json.dumps({"testNodes": [node]}).encode()
                output = io.StringIO()
                diagnose("/private/run.xcresult", output)
                self.assertEqual(output.getvalue(), f"ExpenseWalkthroughTests.swift:81{expected}\n")
        node["name"] = message
        node["sourceLocation"]["filePath"] = "PortalStatusTests.swift"
        run.return_value.stdout = json.dumps({"testNodes": [node]}).encode()
        output = io.StringIO()
        diagnose("/private/run.xcresult", output)
        self.assertEqual(output.getvalue(), "PortalStatusTests.swift:81\n")

    @patch("ios_failed_run.subprocess.run")
    def test_unreadable_bundles_do_not_print_raw_diagnostics(self, run):
        for failure in (OSError("private path"), subprocess.TimeoutExpired("private", 1),
                        subprocess.CalledProcessError(1, "private", stderr=b"private"),
                        b"", b"{", b"\xff", b"null", b'{"testNodes": "private"}'):
            with self.subTest(failure=failure):
                run.side_effect = failure if isinstance(failure, Exception) else None
                run.return_value.stdout = failure
                output = io.StringIO()
                diagnose("/private/run.xcresult", output)
                self.assertEqual(output.getvalue(), "iOS test details unavailable. Check the xcodebuild output above.\n")
