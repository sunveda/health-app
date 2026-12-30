"""Summarize xcresulttool test counts for CI and reject an empty simulator run."""

import argparse
import json
import re
import sys


# Only these checked-in basenames may appear in a local or hosted failure summary.
TEST_SOURCES = {
    "ExpenseReviewTests.swift", "HealthAppTests.swift", "ExpenseWalkthroughTests.swift",
    "PortalStatusTests.swift", "SampleNavigation.swift", "WellnessSampleTests.swift",
}


def failure_nodes(tree):
    """Find structured failures even when XCTest could not start a case."""
    roots = tree.get("testNodes") if isinstance(tree, dict) else None
    nodes = roots.copy() if isinstance(roots, list) else []
    while nodes:
        node = nodes.pop()
        if not isinstance(node, dict):
            continue
        if isinstance(node.get("children"), list):
            nodes.extend(node["children"])
        if node.get("nodeType") == "Failure Message":
            yield node


def is_runner_timeout(text, *, wrapped_only=False):
    """Accept only complete XCTest diagnoses from the Health App UI runner."""
    if not isinstance(text, str):
        return False
    wrapped = re.fullmatch(r"HealthAppUITests-Runner \([0-9]{1,10}\) encountered an error \((.+)\)", text)
    if wrapped_only and not wrapped:
        return False
    detail = wrapped[1] if wrapped else text
    return detail in (
        "The test runner failed to initialize for UI testing. "
        "(Underlying Error: Timed out while loading Accessibility.)",
        "The test runner failed to initialize for UI testing. "
        "(Underlying Error: Timed out waiting for AX loaded notification)",
    )


def report_runner_timeout(summary, tree, output):
    """Recognize a specific XCTest initialization failure without echoing logs."""
    failures = summary.get("testFailures")
    texts = [node.get("name") for node in failure_nodes(tree)]
    if isinstance(failures, list):
        texts.extend(item.get("failureText") for item in failures if isinstance(item, dict))
    if any(is_runner_timeout(text) for text in texts):
        print("XCTest UI runner timed out loading Accessibility during startup.", file=output)


def report_failure_locations(tree, output):
    """Show Swift source locations without printing assertions or full local paths."""
    for node in failure_nodes(tree):
        source = node.get("sourceLocation")
        if not isinstance(source, dict):
            continue
        path = source.get("filePath")
        line = source.get("lineNumber")
        if not isinstance(path, str) or type(line) is not int or line < 1:
            continue
        filename = path.rsplit("/", 1)[-1]
        if filename in TEST_SOURCES:
            detail = ""
            message = node.get("name")
            if filename == "ExpenseWalkthroughTests.swift" and isinstance(message, str):
                # Reconstruct only the fields emitted by waitForLayout. Never
                # print the assertion itself, attachments, paths or screen text.
                match = re.fullmatch(
                    r"(?:failed - )?Layout timeout expected (portrait|landscape) "
                    r"device (portrait|landscape|other) window ([0-9]{1,5})x([0-9]{1,5})",
                    message,
                )
                if match:
                    target, device, width, height = match.groups()
                    detail = f" expected {target}, device {device}, window {width}x{height} pt"
            print(f"{filename}:{line}{detail}", file=output)


def report(summary, output):
    if not isinstance(summary, dict):
        raise ValueError("Expected an Xcode test summary object")
    fields = ("passedTests", "failedTests", "skippedTests")
    counts = [summary.get(field) for field in fields]
    if any(type(count) is not int or count < 0 for count in counts):
        raise ValueError("Expected nonnegative integer passed, failed and skipped test counts")

    passed, failed, skipped = counts
    print(f"iOS simulator tests: {passed} passed, {failed} failed, {skipped} skipped.", file=output)
    # Xcode can count expected failures separately from ordinary failures.
    # The HealthApp scheme does not permit any, including on a single device.
    runs = summary.get("devicesAndConfigurations", [])
    if not isinstance(runs, list):
        raise ValueError("Expected simulator configurations")
    for result in [summary, *runs]:
        if not isinstance(result, dict):
            raise ValueError("Expected a simulator result")
        expected = result.get("expectedFailures", 0)
        if type(expected) is not int or expected != 0:
            print("Simulator results require zero expected failures.", file=output)
            return False
    if not failed and summary.get("testFailures", []) != []:
        print("Simulator summary has inconsistent failure evidence.", file=output)
        return False
    total = summary.get("totalTestCount", sum(counts))
    return (passed > 0 and failed == 0 and type(total) is int and total == sum(counts)
            and summary.get("result", "Passed") == "Passed")


def check_destination(summary, tree, simulator_id):
    """Bind both xcresulttool views to the single destination used by xcodebuild."""
    def single(data, key):
        values = data.get(key) if isinstance(data, dict) else None
        if not isinstance(values, list) or len(values) != 1 or not isinstance(values[0], dict):
            raise ValueError("Expected one simulator and one configuration")
        return values[0]

    if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", simulator_id):
        raise ValueError("Invalid simulator identifier")
    run = single(summary, "devicesAndConfigurations")
    for device in (run.get("device"), single(tree, "devices")):
        if (not isinstance(device, dict) or device.get("platform") != "iOS Simulator"
                or not isinstance(device.get("deviceId"), str)
                or device["deviceId"].lower() != simulator_id.lower()):
            raise ValueError("Unexpected test destination")

    plan = single(tree, "testPlanConfigurations")
    configuration = run.get("testPlanConfiguration")
    identifier = plan.get("configurationId")
    if (not isinstance(configuration, dict) or not isinstance(identifier, str)
            or not identifier.strip() or configuration.get("configurationId") != identifier):
        raise ValueError("Inconsistent simulator configuration")
    for key in ("passedTests", "failedTests", "skippedTests"):
        if type(run.get(key)) is not int or run[key] != summary.get(key):
            raise ValueError("Inconsistent simulator counts")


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
    failure_found = False
    inconsistent_attempts = False
    attempts = set()

    def visit(nodes, bundle=None, case=None):
        nonlocal failure_found, inconsistent_attempts
        if not isinstance(nodes, list):
            raise ValueError("Expected child test nodes")
        for node in nodes:
            if not isinstance(node, dict):
                raise ValueError("Expected a test node")
            kind = node.get("nodeType")
            # A failed suite, failed attempt or failure message can contradict
            # passing case totals. This scheme has no expected failures or retries.
            if kind == "Failure Message" or node.get("result") == "Failed":
                failure_found = True
            if kind == "Expected Failure" or node.get("result") == "Expected Failure":
                inconsistent_attempts = True
            owner = bundle
            parent = case
            if kind in ("Unit test bundle", "UI test bundle"):
                parent = None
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
                parent = (owner, identifier, result)
            # Xcode may omit attempt nodes or nest them inside device and
            # configuration wrappers. Count each kind once per owning case.
            if summary is not None and kind in ("Test Case Run", "Repetition"):
                key = (parent, kind)
                if (parent is None or key in attempts
                        or ("result" in node and node["result"] != parent[2])):
                    inconsistent_attempts = True
                attempts.add(key)
            if kind == "Skip Message" and parent is not None and parent[2] != "Skipped":
                inconsistent_attempts = True
            if owner in passed_cases and kind == "Test Case" and node.get("result") == "Passed":
                passed_cases[owner] += 1
                identifier = node.get("nodeIdentifier")
                if isinstance(identifier, str):
                    missing[owner].discard(identifier)
            visit(node.get("children", []), owner, parent)

    visit(tree["testNodes"])
    if inconsistent_attempts:
        print("Simulator test tree contains inconsistent attempt or expected failure evidence.", file=output)
        if failure_found:
            report_failure_locations(tree, output)
        return False
    for (_, name), passed in passed_cases.items():
        print(f"{name}: {passed} passed.", file=output)
    for bundle, cases in required.items():
        for identifier in sorted(cases):
            status = "did not pass" if identifier in missing[bundle] else "passed"
            print(f"{bundle[1]} / {identifier}: {status}.", file=output)
    if failure_found:
        print("Simulator test tree contains a failure.", file=output)
        report_failure_locations(tree, output)
        return False
    if summary is not None and any(count != summary.get(status.lower() + "Tests")
                                   for status, count in counts.items()):
        print("Simulator test tree and summary counts disagree.", file=output)
        return False
    return all(passed_cases.values()) and not any(missing.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulator-id", help="Require results for this single iOS simulator")
    parser.add_argument("--test-tree", help="Check the unit and UI bundles from xcresulttool get test-results tests")
    parser.add_argument("--require-ui-case", action="append", default=[], metavar="IDENTIFIER",
                        help="Require this exact test case to pass in HealthAppUITests (repeatable)")
    parser.add_argument("--require-unit-case", action="append", default=[], metavar="IDENTIFIER",
                        help="Require this exact test case to pass in HealthAppTests (repeatable)")
    args = parser.parse_args()
    for cases in (args.require_unit_case, args.require_ui_case):
        if len(set(cases)) != len(cases):
            parser.error("Duplicate required case in the same iOS test bundle")
    if (args.require_ui_case or args.require_unit_case or args.simulator_id is not None) and not args.test_tree:
        parser.error("Destination and case checks need --test-tree")
    try:
        summary = json.load(sys.stdin)
        success = report(summary, sys.stdout)
        if not args.test_tree:
            report_runner_timeout(summary, None, sys.stdout)
        else:
            with open(args.test_tree, encoding="utf-8") as test_tree:
                tree = json.load(test_tree)
                report_runner_timeout(summary, tree, sys.stdout)
                if args.simulator_id is not None:
                    check_destination(summary, tree, args.simulator_id)
                    print("Verified the selected iOS simulator and test configuration.")
                targets_passed = report_targets(
                    tree, sys.stdout, args.require_ui_case, args.require_unit_case,
                    summary=summary,
                )
            success = success and targets_passed
    except (OSError, ValueError, RecursionError):
        sys.exit("Could not verify iOS test results. Check the summary and test tree locally.")
    sys.exit(0 if success else 1)
