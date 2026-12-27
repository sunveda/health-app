"""Best-effort local diagnostics after xcodebuild fails or is interrupted."""

import json
import subprocess
import sys

from ios_test_summary import report_failure_locations


def diagnose(bundle, output):
    try:
        result = subprocess.run(
            ["xcrun", "xcresulttool", "get", "test-results", "tests", "--path", bundle],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=30,
        )
        tree = json.loads(result.stdout)
        if not isinstance(tree, dict) or not isinstance(tree.get("testNodes"), list):
            raise ValueError("Expected an Xcode test tree")
        report_failure_locations(tree, output)
    except (OSError, subprocess.SubprocessError, ValueError, RecursionError):
        print("iOS test details unavailable. Check the xcodebuild output above.", file=output)


if __name__ == "__main__":
    diagnose(sys.argv[1], sys.stderr)
