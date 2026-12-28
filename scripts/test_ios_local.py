"""Exercise the local verifier without a simulator, network or personal devices."""
import os
import plistlib
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_release_metadata import IOS

VERIFIER = Path(__file__).resolve().with_name("verify_ios_local.sh")

BUILD = r"""
set -eu
echo "$*" >> "$FIXTURES/calls"
while [[ "$1" != -derivedDataPath ]]; do shift; done
products="$2/Build/Products"
if [[ "$*" == *build-for-testing* ]]; then
  dir="$products/Debug-iphonesimulator"
  app="$dir/HealthApp.app"
  unit="$app/PlugIns/HealthAppTests.xctest"
  ui="$dir/HealthAppUITests-Runner.app/PlugIns/HealthAppUITests.xctest"
  mkdir -p "$unit" "$ui"
  cp "$FIXTURES/simulator" "$app/Info.plist"
  cp ../../packages/domain/native-samples/expense-review-samples.json "$app/"
  if [[ "$CASE" != unit ]]; then cp "$0" "$unit/HealthAppTests"; fi
  if [[ "$CASE" == mode ]]; then chmod -x "$unit/HealthAppTests"; fi
  if [[ "$CASE" != ui ]]; then cp "$0" "$ui/HealthAppUITests"; fi
  if [[ "$CASE" == sample ]]; then echo bad > "$app/expense-review-samples.json"; fi
elif [[ "${!#}" == build ]]; then
  app="$products/Release-iphoneos/HealthApp.app"
  mkdir -p "$app"
  cp "$FIXTURES/device" "$app/Info.plist"
  cp "$0" "$app/HealthApp"
  if [[ "$CASE" == release ]]; then touch "$app/expense-review-samples.json"; fi
else
  exit 45
fi
"""


class LocalPackageTests(unittest.TestCase):
    def verify(self, *args, case="success"):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            scratch = root / "scratch directory"
            scratch.mkdir()
            for name, platform in (("device", "iPhoneOS"), ("simulator", "iPhoneSimulator")):
                (root / name).write_bytes(plistlib.dumps({**IOS, "CFBundleSupportedPlatforms": [platform]}))
            for name, body in [
                ("xcodegen", "exit 0"),
                ("xcodebuild", BUILD),
                ("xcrun", 'echo simctl >> "$FIXTURES/calls"; exit 43'),
            ]:
                program = root / name
                program.write_text("#!/bin/bash\n" + body + "\n")
                program.chmod(0o700)
            calls = root / "calls"
            calls.touch()
            result = subprocess.run(
                ["bash", str(VERIFIER), *args],
                env={**os.environ, "CASE": case, "TMPDIR": str(scratch), "FIXTURES": folder,
                     "PATH": folder + os.pathsep + os.environ["PATH"]},
                text=True, capture_output=True, timeout=30,
            )
            self.assertEqual(list(scratch.iterdir()), [])
            return result, calls.read_text().splitlines()

    def test_checks_both_builds_without_boot_or_test_success(self):
        result, calls = self.verify("--build-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(calls), 2)
        self.assertIn("generic/platform=iOS Simulator build-for-testing", calls[0])
        self.assertIn("generic/platform=iOS -derivedDataPath", calls[1])
        self.assertTrue(calls[1].endswith(" build"))
        self.assertIn("Simulator tests were not run", result.stdout)
        self.assertNotIn("Verified iOS tests", result.stdout)

    def test_rejects_missing_binaries_bad_samples_and_release_catalog(self):
        for case in ("ui", "unit", "mode", "sample", "release"):
            with self.subTest(case=case):
                result, calls = self.verify("--build-only", case=case)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("Verified unsigned", result.stdout)
                self.assertEqual(len(calls), 2 if case == "release" else 1)
                self.assertNotIn("simctl", calls)
                if case in ("ui", "unit", "mode"):
                    self.assertIn("Missing or invalid test executable", result.stderr)

    def test_cannot_mislabel_a_device_or_text_size_run(self):
        for flag in ("--ipad", "--compact", "--duo", "--largest-text"):
            with self.subTest(flag=flag):
                result, calls = self.verify(flag, "--build-only")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(calls, [])

    def test_normal_run_does_not_fall_back_after_simulator_failure(self):
        result, calls = self.verify("--duo", "--largest-text")
        self.assertEqual(result.returncode, 43)
        self.assertEqual(calls, ["simctl"])
        self.assertNotIn("Verified", result.stdout)
