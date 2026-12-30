"""Stage the Gradle-managed SDK images and native runtime before running any Android tests."""

import os
from pathlib import Path
import re
import subprocess
import sys
import time


ANDROID = Path(__file__).resolve().parents[1] / "apps" / "android"
TASK = ":app:prepareRobolectricImages"
BACKOFF = (30, 90, 180)
# The workflow limits this step to ten minutes. Avoid waiting for a retry
# that would start with less than 90 seconds left to resolve the image.
LATEST_RETRY_START = 510
THROTTLED = re.compile(
    r"Could not GET 'https://[^'\r\n]+/(?:android-all-instrumented-[\w.-]+|"
    r"nativeruntime-dist-compat-\d+(?:\.\d+)+)\.jar'\. "
    r"Received status code 429 from server:"
)


def image_rate_limited(output):
    staging_failure = (f"Execution failed for task '{TASK}'" in output or
                       f"Could not determine the dependencies of task '{TASK}'" in output)
    return staging_failure and THROTTLED.search(output) is not None


def finish(code, attempts, outcome):
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        # A Gradle diagnostic can contain local paths and repository URLs.
        # Keep the summary limited to fixed labels and counts.
        try:
            with open(summary, "a", encoding="utf-8") as stream:
                print(f"### Robolectric image staging\n\n{outcome} Attempts: {attempts}. "
                      "This step does not run Android tests.\n", file=stream)
        except OSError:
            print("Could not write the image staging summary.", file=sys.stderr)
    return code


def main():
    started = time.monotonic()
    for attempts, delay in enumerate((*BACKOFF, None), start=1):
        result = subprocess.run(
            ["./gradlew", "--no-daemon", "--console=plain", TASK],
            cwd=ANDROID, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace",
        )
        print(result.stdout, flush=True)
        if result.returncode == 0:
            return finish(0, attempts, "Image staging completed.")
        if result.returncode < 0 or not image_rate_limited(result.stdout):
            return finish(1, attempts, "Image staging failed or was interrupted.")
        if delay is None:
            return finish(1, attempts, "Image download remained rate limited (HTTP 429).")
        if time.monotonic() - started + delay > LATEST_RETRY_START:
            break
        print(f"Robolectric image request rate limited. Retrying in {delay}s.", flush=True)
        time.sleep(delay)
        if time.monotonic() - started > LATEST_RETRY_START:
            break
    return finish(1, attempts, "Too little time left to retry the image download after HTTP 429.")


if __name__ == "__main__":
    sys.exit(main())
