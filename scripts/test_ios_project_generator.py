"""Check the CI installer failure paths without contacting GitHub."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("generate_ios_project_ci.sh").resolve()


class ProjectGeneratorTests(unittest.TestCase):
    def test_local_verifier_uses_the_requested_generator_before_creating_a_device(self):
        # Stop in each generator so the test never needs Xcode, a network or an iOS runtime.
        verifier = SCRIPT.with_name("verify_ios_local.sh")
        for flags, expected in [
            ([], 42), (["--pinned-generator", "--duo", "--largest-text"], 22),
            (["--pinned-generator", "--ipad", "--compact"], 2),
        ]:
            with self.subTest(flags=flags), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                scratch = root / "temporary files"
                scratch.mkdir()
                for program, code in (("curl", 22), ("xcodegen", 42), ("xcrun", 43)):
                    path = root / program
                    path.write_text(f"#!/bin/bash\nexit {code}\n")
                    path.chmod(0o700)
                result = subprocess.run(
                    ["bash", str(verifier), *flags], cwd=root,
                    env={**os.environ, "TMPDIR": str(scratch),
                         "PATH": str(root) + os.pathsep + os.environ["PATH"]},
                    capture_output=True, timeout=20,
                )
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertEqual(list(scratch.iterdir()), [])

    def test_bad_downloads_stop_before_extraction_and_clean_up(self):
        for download in ("exit 22", "printf corrupt > xcodegen.zip"):
            with self.subTest(download=download), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                temp = root / "runner temp"
                temp.mkdir()
                for program, body in (("curl", download), ("unzip", 'touch "$RUNNER_TEMP/extracted"')):
                    path = root / program
                    path.write_text("#!/bin/bash\n" + body + "\n")
                    path.chmod(0o700)
                result = subprocess.run(
                    ["bash", str(SCRIPT)], cwd=root,
                    env={**os.environ, "RUNNER_TEMP": str(temp),
                         "PATH": str(root) + os.pathsep + os.environ["PATH"]},
                    capture_output=True, timeout=10,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(list(temp.iterdir()), [])
                if download.startswith("exit"):
                    self.assertEqual(result.returncode, 22)
                else:
                    self.assertIn(b"FAILED", result.stdout)
