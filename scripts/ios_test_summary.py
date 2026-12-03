"""Summarize xcresulttool test counts for CI and reject an empty simulator run."""

import json
import sys


def report(summary, output):
    if not isinstance(summary, dict):
        raise ValueError("Expected an Xcode test summary object")
    fields = ("passedTests", "failedTests", "skippedTests")
    counts = [summary.get(field) for field in fields]
    if any(type(count) is not int or count < 0 for count in counts):
        raise ValueError("Expected nonnegative integer passed, failed and skipped test counts")

    passed, failed, skipped = counts
    print(f"iOS simulator tests: {passed} passed, {failed} failed, {skipped} skipped.", file=output)
    return passed > 0 and failed == 0


if __name__ == "__main__":
    try:
        success = report(json.load(sys.stdin), sys.stdout)
    except ValueError as error:
        sys.exit(f"Could not read iOS test results: {error}")
    sys.exit(0 if success else 1)
