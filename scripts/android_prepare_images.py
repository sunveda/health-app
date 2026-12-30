"""Stage the Gradle-managed SDK images and native runtime before running any Android tests."""

import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time


ANDROID = Path(__file__).resolve().parents[1] / "apps" / "android"
TASK = ":app:prepareRobolectricImages"
BACKOFF = (30, 90, 180)
SDK_VERSION = "15-robolectric-13954326-i7"
SDK_NAME = f"android-all-instrumented-{SDK_VERSION}.jar"
SDK_PATH = f"org/robolectric/android-all-instrumented/{SDK_VERSION}/{SDK_NAME}"
CENTRAL_429 = (f"Could not GET 'https://repo.maven.apache.org/maven2/{SDK_PATH}'. "
               "Received status code 429 from server:")
MIRROR_URL = f"https://maven-central.storage-download.googleapis.com/maven2/{SDK_PATH}"
SDK_SHA256 = "06c4c8602d6db7486266a982bc55834ed6dfebd62a0b88daca204139ecf142cb"
SDK_SIZE = 200643142
MIRROR_TIMEOUT = 90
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


def stage_mirror(root):
    # Neither the download URL nor the expected digest comes from a job diagnostic.
    try:
        target = Path(root) / "verified-robolectric"
        target.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=target) as scratch:
            image = Path(scratch) / SDK_NAME
            result = subprocess.run([
                "curl", "--disable", "--fail", "--silent", "--proto", "=https",
                "--max-time", str(MIRROR_TIMEOUT), "--max-filesize", str(SDK_SIZE),
                "--output", str(image), MIRROR_URL,
            ])
            if result.returncode or image.stat().st_size != SDK_SIZE:
                return False
            digest = hashlib.sha256()
            with image.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            if digest.hexdigest() != SDK_SHA256:
                return False
            image.replace(target / SDK_NAME)
            return True
    except OSError:
        return False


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
    mirror_root = os.getenv("RUNNER_TEMP") if os.getenv("GITHUB_ACTIONS") == "true" else None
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
        if (mirror_root and CENTRAL_429 in result.stdout and
                time.monotonic() - started + MIRROR_TIMEOUT <= LATEST_RETRY_START):
            verified = stage_mirror(mirror_root)
            mirror_root = None
            if verified:
                print("Verified the mirrored API 35 image. Retrying staging.", flush=True)
                if time.monotonic() - started > LATEST_RETRY_START:
                    break
                continue
            print("No verified mirror image available. Keeping normal backoff.", flush=True)
        if time.monotonic() - started + delay > LATEST_RETRY_START:
            break
        print(f"Robolectric image request rate limited. Retrying in {delay}s.", flush=True)
        time.sleep(delay)
        if time.monotonic() - started > LATEST_RETRY_START:
            break
    return finish(1, attempts, "Too little time left to retry the image download after HTTP 429.")


if __name__ == "__main__":
    sys.exit(main())
