"""Best-effort local diagnostics after xcodebuild fails or is interrupted."""

import json
import subprocess
import sys

from ios_test_summary import report_failure_locations, report_runner_timeout


def read_result(bundle, section, timeout):
    try:
        result = subprocess.run(
            ["xcrun", "xcresulttool", "get", "test-results", section, "--path", bundle],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=timeout,
        )
        data = json.loads(result.stdout)
        return data if isinstance(data, dict) else {}
    except (OSError, subprocess.SubprocessError, ValueError, RecursionError):
        return {}


def diagnose(bundle, output):
    # Interrupted runs can leave either section readable. Let the shared
    # recognizer check both at once so a duplicate diagnosis prints only once.
    summary = read_result(bundle, "summary", 5)
    tree = read_result(bundle, "tests", 30)
    report_runner_timeout(summary, tree, output)
    if isinstance(tree.get("testNodes"), list):
        report_failure_locations(tree, output)
    else:
        print("iOS test details unavailable. Check the xcodebuild output above.", file=output)


if __name__ == "__main__":
    diagnose(sys.argv[1], sys.stderr)
