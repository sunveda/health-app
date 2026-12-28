from contextlib import redirect_stdout
from io import StringIO
import subprocess
import unittest
from unittest.mock import call, patch

from android_prepare_images import ANDROID, main


MESSAGE = """Execution failed for task ':app:prepareRobolectricImages' (registered in build file 'app/build.gradle.kts').
> Could not download android-all-instrumented-15-robolectric-13954326-i7.jar
  > Could not GET 'https://example.invalid/android-all-instrumented-15-robolectric-13954326-i7.jar'. Received status code 429 from server: Too Many Requests
"""


def attempt(code=1, output=MESSAGE):
    return subprocess.CompletedProcess([], code, stdout=output)


class ImagePreparation(unittest.TestCase):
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

    def test_success_never_repeats(self):
        self.check_sequence([attempt(0)], 0, [])

    def test_retry_only_preparation_then_stop(self):
        self.check_sequence([attempt(), attempt(0, "BUILD SUCCESSFUL")], 0, [30])

    def test_persistent_throttle_fails(self):
        self.check_sequence([attempt()] * 3, 1, [30, 90])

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
