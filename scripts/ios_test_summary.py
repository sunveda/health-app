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


def report_targets(tree, output, required_ui_cases=()):
    """Count actual passing cases in each test bundle declared by the HealthApp scheme."""
    passed_cases = {
        ("Unit test bundle", "HealthAppTests"): 0,
        ("UI test bundle", "HealthAppUITests"): 0,
    }
    if not isinstance(tree, dict) or not isinstance(tree.get("testNodes"), list):
        raise ValueError("Expected an Xcode test tree")

    missing_ui_cases = set(required_ui_cases)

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
                identifier = node.get("nodeIdentifier")
                if owner == ("UI test bundle", "HealthAppUITests") and isinstance(identifier, str):
                    missing_ui_cases.discard(identifier)
            visit(node.get("children", []), owner)

    visit(tree["testNodes"])
    for (_, name), passed in passed_cases.items():
        print(f"{name}: {passed} passed.", file=output)
    for identifier in sorted(set(required_ui_cases)):
        status = "did not pass" if identifier in missing_ui_cases else "passed"
        print(f"{identifier}: {status}.", file=output)
    return all(passed_cases.values()) and not missing_ui_cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-tree", help="Check the unit and UI bundles from xcresulttool get test-results tests")
    parser.add_argument("--require-ui-case", action="append", default=[], metavar="IDENTIFIER",
                        help="Require this exact test case to pass in HealthAppUITests (repeatable)")
    args = parser.parse_args()
    if args.require_ui_case and not args.test_tree:
        parser.error("--require-ui-case needs --test-tree")
    try:
        success = report(json.load(sys.stdin), sys.stdout)
        if args.test_tree:
            with open(args.test_tree, encoding="utf-8") as test_tree:
                targets_passed = report_targets(json.load(test_tree), sys.stdout, args.require_ui_case)
            success = success and targets_passed
    except (OSError, ValueError) as error:
        sys.exit(f"Could not read iOS test results: {error}")
    sys.exit(0 if success else 1)
