"""Exercise the two hosted simulator phases without starting Xcode."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("ios_simulator_ci.sh")


class SimulatorPhases(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "runner temp"
        self.root.mkdir()
        fake = self.root / "xcodebuild"
        fake.write_text("#!/usr/bin/env python3\nimport json, sys\nprint(json.dumps(sys.argv[1:]))\nsys.exit(65)\n")
        fake.chmod(0o700)

    def phase(self, action, destination="platform=iOS Simulator,id=example"):
        return subprocess.run(
            ["bash", str(SCRIPT), action], capture_output=True, text=True, timeout=10,
            env={**os.environ, "PATH": str(self.root) + os.pathsep + os.environ["PATH"],
                 "RUNNER_TEMP": str(self.root), "IOS_DESTINATION": destination},
        )

    def test_reuses_products_and_destination_and_preserves_xcode_exit(self):
        shared = [
            "-project", "HealthApp.xcodeproj", "-scheme", "HealthApp",
            "-configuration", "Debug", "-sdk", "iphonesimulator",
            "-derivedDataPath", str(self.root / "HealthApp-derived"),
            "-destination", "platform=iOS Simulator,id=example", "CODE_SIGNING_ALLOWED=NO",
        ]
        build = self.phase("build-for-testing")
        test = self.phase("test-without-building")
        self.assertEqual(build.returncode, 65)
        self.assertEqual(test.returncode, 65)
        self.assertEqual(json.loads(build.stdout), shared + ["build-for-testing"])
        self.assertEqual(json.loads(test.stdout), shared + [
            "-resultBundlePath", str(self.root / "HealthApp.xcresult"), "test-without-building",
        ])

    def test_never_substitutes_an_unselected_destination_or_other_action(self):
        for result in [self.phase("test"), self.phase("build-for-testing", destination="")]:
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
