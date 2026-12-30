"""Check pinned Health App PRs for iOS assignment failures. Only --retry may rerun a single job."""

import argparse
import re
import subprocess

from ios_run_status import identity, pr_target, read_jobs, read_metadata, resolve_pr, runner_note


REPO = "sunveda/health-app"
IOS = "iOS build and test"
OTHERS = {"Validate shared contracts", "Android build and test"}
READ_ERRORS = (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError, AttributeError)


def candidate(number, head):
    run_id, _, attempt = resolve_pr(number, head)
    if attempt != 1:
        return None
    run = read_metadata(f"actions/runs/{run_id}")
    if (run["id"] != run_id or run["head_sha"] != head or run["run_attempt"] != 1
            or run["event"] != "pull_request" or run["name"] != "Native CI"
            or run["path"] != ".github/workflows/native-ci.yml"
            or run["repository"]["full_name"] != REPO or run["head_repository"]["full_name"] != REPO
            or run["status"] != "completed" or run["conclusion"] not in ("failure", "cancelled")):
        return None
    payload = read_jobs(run_id, history=True)
    jobs = payload["jobs"]
    if (not isinstance(jobs, list) or payload["total_count"] != len(jobs) or len(jobs) != 3
            or {job["name"] for job in jobs} != OTHERS | {IOS}):
        return None
    ids = set()
    for job in jobs:
        _, job_id, job_attempt = identity(job, run_id, head)
        if job_attempt != 1 or job_id in ids or job["status"] != "completed":
            return None
        ids.add(job_id)
        if job["name"] in OTHERS and job["conclusion"] != "success":
            return None
    ios, = [job for job in jobs if job["name"] == IOS]
    if (ios["labels"] not in (["macos-15"], ["macos-15-intel"]) or ios["runner_id"] != 0 or ios["runner_name"] != ""
            or ios["steps"] != [] or ios["conclusion"] != "cancelled"):
        return None
    _, unassigned = runner_note(jobs)
    if unassigned is not ios:
        return None
    # Recheck both the attempt and open same-repository head after the annotation lookup.
    if resolve_pr(number, head) != (run_id, head, 1):
        return None
    pull = read_metadata(f"pulls/{number}")
    if (pull["number"] != number or pull["state"] != "open" or pull["head"]["sha"] != head
            or pull["head"]["repo"]["full_name"] != REPO or pull["base"]["repo"]["full_name"] != REPO
            or pull["head"]["ref"] != run["head_branch"]):
        return None
    return ios["id"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--pr", type=pr_target, action="append", required=True, metavar="NUMBER[@SHA]",
                        help="Repeat NUMBER@SHA for a read-only check of several PRs")
    parser.add_argument("--head", action="append", help="Full expected commit for one unpinned PR number")
    parser.add_argument("--retry", action="store_true", help="Request this iOS job once if eligible")
    args = parser.parse_args(argv)
    targets = args.pr
    if args.head:
        if len(args.head) != 1 or len(targets) != 1 or targets[0][1] is not None:
            parser.error("Use --head once with a single PR number, or use NUMBER@SHA.")
        targets = [(targets[0][0], args.head[0])]
    if any(not head or not re.fullmatch("[0-9a-f]{40}", head) for _, head in targets):
        parser.error("Provide a full lowercase commit SHA for every PR.")
    if len({number for number, _ in targets}) != len(targets):
        parser.error("Specify each PR only once.")
    if args.retry and len(targets) != 1:
        parser.error("A retry requires one pinned PR.")

    # Validate the entire list before reading any PR. Never submit a batch.
    if args.retry:
        number, head = targets[0]
        return check(number, head, retry=True)
    results = [check(number, head) for number, head in targets]
    if 2 in results:
        return 2
    return 0 if 0 in results else 3


def check(number, head, *, retry=False):
    prefix = f"PR #{number} · {head} · "
    try:
        job = candidate(number, head)
    except READ_ERRORS:
        print(prefix + "Could not verify this PR, attempt and job. No rerun requested.")
        return 2
    if job is None:
        print(prefix + "No confirmed first-attempt iOS assignment failure eligible for retry. No rerun requested.")
        return 3
    if not retry:
        print(prefix + f"iOS job {job} is eligible. Dry run only.")
        return 0
    try:
        subprocess.run(["gh", "api", "--hostname", "github.com", "--method", "POST",
                        f"repos/{REPO}/actions/jobs/{job}/rerun"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=True)
    except (OSError, subprocess.SubprocessError):
        print("Retry acceptance unknown. Check Native CI before any further request.")
        return 1
    print(f"GitHub accepted one rerun request for PR #{number}, iOS job {job}. Check the new attempt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
