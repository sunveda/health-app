"""Summarize xcresulttool test counts for CI and reject an empty simulator run."""

import argparse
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


def report_targets(tree, output):
    """Count actual passing cases in each test bundle declared by the HealthApp scheme."""
    passed_cases = {
        ("Unit test bundle", "HealthAppTests"): 0,
        ("UI test bundle", "HealthAppUITests"): 0,
    }
    if not isinstance(tree, dict) or not isinstance(tree.get("testNodes"), list):
        raise ValueError("Expected an Xcode test tree")

    def visit(nodes, bundle=None):
        if not isinstance(nodes, list):
            raise ValueError("Expected child test nodes")
        for node in nodes:
            if not isinstance(node, dict):
                raise ValueError("Expected a test node")
            kind = node.get("nodeType")
            owner = bundle
            if kind in ("Unit test bundle", "UI test bundle"):
                if not isinstance(node.get("name"), str):
                    raise ValueError("Expected a test bundle name")
                owner = (kind, node["name"])
            if owner in passed_cases and kind == "Test Case" and node.get("result") == "Passed":
                passed_cases[owner] += 1
            visit(node.get("children", []), owner)

    visit(tree["testNodes"])
    for (_, name), passed in passed_cases.items():
        print(f"{name}: {passed} passed.", file=output)
    return all(passed_cases.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-tree", help="Check the unit and UI bundles from xcresulttool get test-results tests")
    args = parser.parse_args()
    try:
        success = report(json.load(sys.stdin), sys.stdout)
        if args.test_tree:
            with open(args.test_tree, encoding="utf-8") as test_tree:
                targets_passed = report_targets(json.load(test_tree), sys.stdout)
            success = success and targets_passed
    except (OSError, ValueError) as error:
        sys.exit(f"Could not read iOS test results: {error}")
    sys.exit(0 if success else 1)
