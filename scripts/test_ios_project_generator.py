"""Check the CI installer failure paths without contacting GitHub."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("generate_ios_project_ci.sh").resolve()


class ProjectGeneratorTests(unittest.TestCase):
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
