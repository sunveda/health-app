from contextlib import redirect_stdout
import hashlib
from io import StringIO
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

import android_prepare_images as staging
from android_prepare_images import ANDROID, main


MESSAGE = """Execution failed for task ':app:prepareRobolectricImages' (registered in build file 'app/build.gradle.kts').
> Could not download android-all-instrumented-15-robolectric-13954326-i7.jar
  > Could not GET 'https://example.invalid/android-all-instrumented-15-robolectric-13954326-i7.jar'. Received status code 429 from server: Too Many Requests
"""


def attempt(code=1, output=MESSAGE):
    return subprocess.CompletedProcess([], code, stdout=output)


class ImagePreparation(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.summary = Path(directory.name) / "summary.md"
        environment = patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(self.summary)})
        environment.start()
        self.addCleanup(environment.stop)

    def check_sequence(self, attempts, status, waits):
        with patch("android_prepare_images.subprocess.run", side_effect=attempts) as run, \
                patch("android_prepare_images.time.sleep") as sleep, redirect_stdout(StringIO()):
            self.assertEqual(main(), status)
        self.assertEqual(sleep.call_args_list, [call(delay) for delay in waits])
        self.assertEqual(run.call_count, len(attempts))
        for invocation in run.call_args_list:
            self.assertEqual(invocation.args[0], [
                "./gradlew", "--no-daemon", "--console=plain", ":app:prepareRobolectricImages",
            ])
            self.assertEqual(invocation.kwargs["cwd"], ANDROID)

    def test_mirror_only_handles_one_exact_central_throttle_in_ci(self):
        failure = MESSAGE.replace("example.invalid", "repo.maven.apache.org/maven2/org/"
                                  "robolectric/android-all-instrumented/15-robolectric-13954326-i7")
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_TEMP": "/runner"}), \
                patch.object(staging, "stage_mirror", return_value=True) as mirror:
            self.check_sequence([attempt(1, failure), attempt(0)], 0, [])
            mirror.assert_called_once_with("/runner", native=False)
            mirror.reset_mock()
            mirror.return_value = False
            self.check_sequence([attempt(1, failure)] * 4, 1, [30, 90, 180])
            mirror.assert_called_once_with("/runner", native=False)
            mirror.reset_mock()
            self.check_sequence([attempt(1, failure.replace("i7", "i8")), attempt(0)], 0, [30])
            self.check_sequence([attempt(1, failure.replace("429", "403"))], 1, [])
            with patch("android_prepare_images.time.monotonic", side_effect=[0, 490, 490]):
                self.check_sequence([attempt(1, failure)], 1, [])
            os.environ["GITHUB_ACTIONS"] = "false"
            self.check_sequence([attempt(1, failure), attempt(0)], 0, [30])
            mirror.assert_not_called()

    def test_only_complete_verified_bytes_reach_gradle(self):
        target = self.summary.parent / "verified-robolectric"
        image = target / staging.SDK_NAME
        script = (ANDROID / "app/build.gradle.kts").read_text()
        self.assertIn(staging.SDK_SHA256, script)
        self.assertIn(staging.SDK_VERSION, script)
        for content, status, expected in [(b"ab", 0, False), (b"bad", 0, False),
                                          (b"abc", 22, False), (b"abc", 0, True)]:
            def download(args):
                self.assertEqual(args[-1], staging.MIRROR_URL)
                Path(args[args.index("--output") + 1]).write_bytes(content)
                self.assertFalse(image.exists())
                return attempt(status)

            with self.subTest(content=content, status=status), \
                    patch.object(staging, "SDK_SIZE", 3), \
                    patch.object(staging, "SDK_SHA256", hashlib.sha256(b"abc").hexdigest()), \
                    patch.object(staging.subprocess, "run", side_effect=download):
                self.assertEqual(staging.stage_mirror(self.summary.parent), expected)
                self.assertEqual(list(target.iterdir()), [image] if expected else [])
        self.assertEqual(image.read_bytes(), b"abc")

    def test_native_runtime_mirror_requires_exact_central_failure_in_ci(self):
        failure = f"Execution failed for task '{staging.TASK}'.\n{staging.NATIVE_429} Too Many Requests"
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_TEMP": "/runner"}), \
                patch.object(staging, "stage_mirror", return_value=True) as mirror:
            self.check_sequence([attempt(1, failure), attempt(0)], 0, [])
            mirror.assert_called_once_with("/runner", native=True)
            mirror.reset_mock()
            mirror.return_value = False
            self.check_sequence([attempt(1, failure)] * 4, 1, [30, 90, 180])
            mirror.assert_called_once_with("/runner", native=True)
            mirror.reset_mock()
            for other in [failure.replace("1.0.18", "1.0.19"),
                          failure.replace("repo.maven.apache.org", "example.invalid")]:
                self.check_sequence([attempt(1, other), attempt(0)], 0, [30])
            with patch("android_prepare_images.time.monotonic", side_effect=[0, 490, 490]):
                self.check_sequence([attempt(1, failure)], 1, [])
            os.environ["GITHUB_ACTIONS"] = "false"
            self.check_sequence([attempt(1, failure), attempt(0)], 0, [30])
            mirror.assert_not_called()

    def test_both_downloads_share_one_staging_attempt_limit(self):
        failure = f"Execution failed for task '{staging.TASK}'.\n"
        sdk = attempt(1, failure + staging.CENTRAL_429)
        native = attempt(1, failure + staging.NATIVE_429)
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_TEMP": "/runner"}), \
                patch.object(staging, "stage_mirror", return_value=True) as mirror:
            self.check_sequence([sdk, native, sdk, native], 1, [180])
            self.assertEqual(mirror.call_args_list, [call("/runner", native=False), call("/runner", native=True)])

    def test_native_runtime_is_verified_before_publication_to_the_exact_maven_path(self):
        jar = self.summary.parent / "verified-robolectric" / staging.NATIVE_PATH
        settings = (ANDROID / "settings.gradle.kts").read_text()
        self.assertIn(staging.NATIVE_SHA256, settings)
        self.assertIn(staging.NATIVE_VERSION, settings)
        self.assertIn(f"org.robolectric:nativeruntime-dist-compat:{staging.NATIVE_VERSION}",
                      (ANDROID / "app/build.gradle.kts").read_text())
        for content, status, expected in [(b"bad", 0, False), (b"ab", 0, False),
                                          (b"abc", 22, False), (b"abc", 0, True)]:
            def download(args):
                self.assertEqual(args[-1], staging.NATIVE_URL)
                self.assertEqual(args[args.index("--max-filesize") + 1], "3")
                Path(args[args.index("--output") + 1]).write_bytes(content)
                self.assertFalse(jar.exists())
                return attempt(status)

            with self.subTest(content=content, status=status), \
                    patch.object(staging, "NATIVE_SIZE", 3), \
                    patch.object(staging, "NATIVE_SHA256", hashlib.sha256(b"abc").hexdigest()), \
                    patch.object(staging.subprocess, "run", side_effect=download):
                self.assertEqual(staging.stage_mirror(self.summary.parent, native=True), expected)
                self.assertEqual(list(jar.parent.iterdir()), [jar] if expected else [])
        self.assertEqual(jar.read_bytes(), b"abc")

    def test_success_never_repeats(self):
        self.check_sequence([attempt(0)], 0, [])

    def test_retry_only_preparation_then_stop(self):
        self.check_sequence([attempt(), attempt(0, "BUILD SUCCESSFUL")], 0, [30])

    def test_native_runtime_429_retries_only_while_staging(self):
        failure = MESSAGE.replace("android-all-instrumented-15-robolectric-13954326-i7",
                                  "nativeruntime-dist-compat-1.0.18")
        self.check_sequence([attempt(1, failure), attempt(0, "ok")], 0, [30])
        resolving = failure.replace("Execution failed for task",
                                    "Could not determine the dependencies of task")
        self.check_sequence([attempt(1, resolving), attempt(0, "ok")], 0, [30])
        for other in [
            failure.replace("prepareRobolectricImages", "testDebugUnitTest"),
            failure.replace("429", "403"),
            failure.replace(".jar", ".pom"),
            failure.replace("compat-1.0.18", "compat-extra-1.0.18"),
            failure.replace("Could not GET", "Could not HEAD"),
        ]:
            with self.subTest(other=other):
                self.check_sequence([attempt(1, other)], 1, [])

    def test_persistent_throttle_fails(self):
        self.check_sequence([attempt()] * 4, 1, [30, 90, 180])
        text = self.summary.read_text()
        self.assertIn("HTTP 429", text)
        self.assertIn("Attempts: 4", text)
        self.assertNotIn("example.invalid", text)

    def test_last_attempt_can_recover_without_marking_tests_as_passed(self):
        self.check_sequence([attempt()] * 3 + [attempt(0, "ok")], 0, [30, 90, 180])
        text = self.summary.read_text()
        self.assertIn("Image staging completed.", text)
        self.assertIn("does not run Android tests", text)
        self.assertNotIn("example.invalid", text)

    def test_insufficient_time_skips_the_last_wait(self):
        with patch("android_prepare_images.time.monotonic", side_effect=[100, 150, 180, 190, 280, 431]):
            self.check_sequence([attempt()] * 3, 1, [30, 90])
        self.assertIn("Too little time", self.summary.read_text())

    def test_a_delayed_wakeup_does_not_start_a_late_request(self):
        with patch("android_prepare_images.time.monotonic", side_effect=[100, 140, 611]):
            self.check_sequence([attempt()], 1, [30])
        self.assertIn("Attempts: 1", self.summary.read_text())

    def test_summary_failure_does_not_change_the_result(self):
        with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(self.summary.parent)}), \
                patch("sys.stderr", StringIO()):
            self.check_sequence([attempt(0, "ok")], 0, [])
            self.check_sequence([attempt(1, "failure")], 1, [])

    def test_different_failure_after_throttle_stops(self):
        self.check_sequence([attempt(), attempt(1, "Verification failed")], 1, [30])

    def test_unrelated_or_interrupted_failures_stop_immediately(self):
        for failure in [
            attempt(-15),
            attempt(1, MESSAGE.replace("429", "403")),
            attempt(1, MESSAGE.replace("prepareRobolectricImages", "testDebugUnitTest")),
            attempt(1, MESSAGE.replace("android-all-instrumented", "different-file")),
            attempt(1, MESSAGE.replace(".jar", ".pom")),
            attempt(1, "Received status code 429 from server: Too Many Requests"),
        ]:
            with self.subTest(failure=failure):
                self.check_sequence([failure], 1, [])
