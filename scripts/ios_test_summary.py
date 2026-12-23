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
    total = summary.get("totalTestCount", sum(counts))
    return (passed > 0 and failed == 0 and type(total) is int and total == sum(counts)
            and summary.get("result", "Passed") == "Passed")


def report_targets(tree, output, required_ui_cases=(), required_unit_cases=(), *, summary=None):
    """Count actual passing cases in each test bundle declared by the HealthApp scheme."""
    if not isinstance(tree, dict) or not isinstance(tree.get("testNodes"), list):
        raise ValueError("Expected an Xcode test tree")

    required = {
        ("Unit test bundle", "HealthAppTests"): set(required_unit_cases),
        ("UI test bundle", "HealthAppUITests"): set(required_ui_cases),
    }
    passed_cases = dict.fromkeys(required, 0)
    missing = {bundle: cases.copy() for bundle, cases in required.items()}
    counts = {"Passed": 0, "Failed": 0, "Skipped": 0}
    seen = set()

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
            if kind == "Test Case" and summary is not None:
                # CI runs one destination and configuration. Each case should
                # contribute exactly once, even if the tree has repeated nodes.
                identifier = node.get("nodeIdentifier")
                result = node.get("result")
                if (owner is None or not isinstance(identifier, str) or not identifier.strip()
                        or not isinstance(result, str) or result not in counts
                        or (owner, identifier) in seen):
                    raise ValueError("Invalid or duplicate case in simulator results")
                seen.add((owner, identifier))
                counts[result] += 1
            if owner in passed_cases and kind == "Test Case" and node.get("result") == "Passed":
                passed_cases[owner] += 1
                identifier = node.get("nodeIdentifier")
                if isinstance(identifier, str):
                    missing[owner].discard(identifier)
            visit(node.get("children", []), owner)

    visit(tree["testNodes"])
    for (_, name), passed in passed_cases.items():
        print(f"{name}: {passed} passed.", file=output)
    for bundle, cases in required.items():
        for identifier in sorted(cases):
            status = "did not pass" if identifier in missing[bundle] else "passed"
            print(f"{bundle[1]} / {identifier}: {status}.", file=output)
    if summary is not None and any(count != summary.get(status.lower() + "Tests")
                                   for status, count in counts.items()):
        print("Simulator test tree and summary counts disagree.", file=output)
        return False
    return all(passed_cases.values()) and not any(missing.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-tree", help="Check the unit and UI bundles from xcresulttool get test-results tests")
    parser.add_argument("--require-ui-case", action="append", default=[], metavar="IDENTIFIER",
                        help="Require this exact test case to pass in HealthAppUITests (repeatable)")
    parser.add_argument("--require-unit-case", action="append", default=[], metavar="IDENTIFIER",
                        help="Require this exact test case to pass in HealthAppTests (repeatable)")
    args = parser.parse_args()
    if (args.require_ui_case or args.require_unit_case) and not args.test_tree:
        parser.error("Required test cases need --test-tree")
    try:
        summary = json.load(sys.stdin)
        success = report(summary, sys.stdout)
        if args.test_tree:
            with open(args.test_tree, encoding="utf-8") as test_tree:
                targets_passed = report_targets(
                    json.load(test_tree), sys.stdout, args.require_ui_case, args.require_unit_case,
                    summary=summary,
                )
            success = success and targets_passed
    except (OSError, ValueError, RecursionError):
        sys.exit("Could not verify iOS test results. Check the summary and test tree locally.")
    sys.exit(0 if success else 1)
