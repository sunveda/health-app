"""Exercise the shared shell verifier against the checked-in XCTest inventory."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DEVICE_ID = "A1234567-1234-1234-1234-123456789ABC"


class RequiredCasesTests(unittest.TestCase):
    def test_duplicate_requirements_in_one_bundle_fail_before_reading_results(self):
        for flag in ("--require-unit-case", "--require-ui-case"):
            with self.subTest(flag=flag):
                case = "Private/testSample()"
                result = subprocess.run(
                    [sys.executable, str(ROOT / "scripts/ios_test_summary.py"),
                     "--test-tree", "unused", flag, case, flag, case],
                    input="", text=True, capture_output=True, timeout=30,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn("Duplicate required case", result.stderr)
                self.assertNotIn(case, result.stderr)

    def test_verifier_requires_each_current_case_in_its_own_bundle(self):
        device = {"deviceId": DEVICE_ID, "platform": "iOS Simulator"}
        plan = {"configurationId": "1"}
        expected = []
        bundles = []
        for kind, name in [("Unit", "HealthAppTests"), ("UI", "HealthAppUITests")]:
            cases = []
            for source in sorted((ROOT / "apps/ios" / name).rglob("*.swift")):
                text = source.read_text(encoding="utf-8")
                # Current suites have one XCTestCase per file and zero-argument methods.
                methods = re.findall(r"^\s*func\s+(test\w*)\s*\(\s*\)", text, re.MULTILINE)
                if not methods:
                    continue
                classes = re.findall(r"^\s*(?:final\s+)?class\s+(\w+)\s*:\s*XCTestCase\b",
                                     text, re.MULTILINE)
                self.assertEqual(len(classes), 1, source.name)
                for method in methods:
                    case = f"{classes[0]}/{method}()"
                    cases.append({"nodeType": "Test Case", "nodeIdentifier": case, "result": "Passed"})
                    expected.append(f"{name} / {case}: passed.")
            self.assertTrue(cases, name)
            bundles.append({"name": name, "nodeType": kind + " test bundle", "children": cases})

        counts = {"passedTests": len(expected), "failedTests": 0, "skippedTests": 0}
        summary = {**counts, "devicesAndConfigurations": [
            {**counts, "device": device, "testPlanConfiguration": plan}
        ]}
        tree = {"devices": [device], "testPlanConfigurations": [plan], "testNodes": bundles}
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / "tests.json").write_text(json.dumps(tree))
            (work / "summary.json").write_text(json.dumps(summary))
            xcrun = work / "xcrun"
            xcrun.write_text('#!/bin/sh\nset -eu\ncat "$6/$4.json"\n')
            xcrun.chmod(0o700)
            result = subprocess.run(
                ["bash", str(ROOT / "scripts/verify_ios_results.sh"), directory, DEVICE_ID],
                env={**os.environ, "PATH": directory + os.pathsep + os.environ["PATH"]},
                text=True, capture_output=True, timeout=30,
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        # A passing result alone cannot catch a missing --require-*-case argument.
        reported = [line for line in result.stdout.splitlines() if " / " in line]
        self.assertCountEqual(reported, expected)
