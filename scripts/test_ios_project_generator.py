"""Check the CI installer failure paths without contacting GitHub."""

import hashlib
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

    def test_only_a_timeout_uses_the_release_api_and_still_checks_the_digest(self):
        for first, second, expected in [
            ("success", "unused", 0), ("timeout", "success", 0),
            ("timeout", "corrupt", 1), ("timeout", "timeout", 28),
            ("corrupt", "unused", 1), ("http", "unused", 22),
        ]:
            with self.subTest(first=first, second=second), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                temp = root / "runner temp"
                temp.mkdir()
                # Exercise the real hash check against a harmless offline fixture.
                digest = hashlib.sha256(b"fixture").hexdigest()
                script = root / "generate"
                script.write_text("\n".join(
                    "sha256=" + digest if line.startswith("sha256=") else line
                    for line in SCRIPT.read_text().splitlines()
                ) + "\n")
                for program, body in [
                    ("curl", """
echo "$*" >> "$TEST_ROOT/calls"
if [[ "$*" == *api.github.com* ]]; then
  [[ ! -e xcodegen.zip ]] || exit 90
  reply=$SECOND
else
  reply=$FIRST
fi
case $reply in
  success) printf fixture > xcodegen.zip ;;
  timeout) printf partial > xcodegen.zip; exit 28 ;;
  http) exit 22 ;;
  corrupt) printf bad > xcodegen.zip ;;
  *) exit 91 ;;
esac
"""),
                    ("unzip", """
touch "$TEST_ROOT/extracted"
mkdir -p xcodegen/bin
printf '#!/bin/bash\\nexit 0\\n' > xcodegen/bin/xcodegen
chmod +x xcodegen/bin/xcodegen
"""),
                ]:
                    path = root / program
                    path.write_text("#!/bin/bash\n" + body)
                    path.chmod(0o700)
                result = subprocess.run(
                    ["bash", str(script)], cwd=root, capture_output=True, timeout=10,
                    env={**os.environ, "RUNNER_TEMP": str(temp), "TEST_ROOT": str(root),
                         "PATH": str(root) + os.pathsep + os.environ["PATH"],
                         "FIRST": first, "SECOND": second},
                )
                calls = (root / "calls").read_text().splitlines()
                self.assertEqual(len(calls), 2 if first == "timeout" else 1)
                self.assertIn("/releases/download/2.49.1/xcodegen.zip", calls[0])
                if first == "timeout":
                    self.assertIn("Accept: application/octet-stream", calls[1])
                    self.assertIn("https://api.github.com/repos/yonaskolb/XcodeGen/releases/assets/862487951", calls[1])
                for call in calls:
                    self.assertIn("--proto =https --proto-redir =https", call)
                    self.assertIn("--connect-timeout 15 --max-time 90", call)
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertEqual((root / "extracted").exists(), expected == 0)
                self.assertEqual(list(temp.iterdir()), [])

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
