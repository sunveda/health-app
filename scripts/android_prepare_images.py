"""Stage the Gradle-managed SDK images before running any Android tests."""

from pathlib import Path
import re
import subprocess
import sys
import time


ANDROID = Path(__file__).resolve().parents[1] / "apps" / "android"
TASK = ":app:prepareRobolectricImages"
BACKOFF = (30, 90)
THROTTLED = re.compile(
    r"Could not GET 'https://[^'\r\n]+/android-all-instrumented-[\w.-]+\.jar'\. "
    r"Received status code 429 from server:"
)


def image_rate_limited(output):
    return (f"Execution failed for task '{TASK}'" in output
            and THROTTLED.search(output) is not None)


def main():
    for delay in (*BACKOFF, None):
        result = subprocess.run(
            ["./gradlew", "--no-daemon", "--console=plain", TASK],
            cwd=ANDROID, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace",
        )
        print(result.stdout, flush=True)
        if result.returncode == 0:
            return 0
        if (result.returncode < 0 or delay is None
                or not image_rate_limited(result.stdout)):
            return 1
        print(f"Robolectric image request rate limited. Retrying in {delay}s.", flush=True)
        time.sleep(delay)


if __name__ == "__main__":
    sys.exit(main())
