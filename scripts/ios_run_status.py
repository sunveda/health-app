"""Read the latest iOS job or its prerequisite metadata for Health App Native CI runs."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import io
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
from time import sleep

from ios_test_summary import is_runner_timeout


GATES = {
    "Generate Xcode project": "project generation",
    "Prepare iOS simulator": "simulator preparation",
    "Build iOS app and simulator test bundles": "build for testing",
    "Run iOS simulator tests": "simulator tests",
    "Verify simulator test results": "test inventory",
    "Verify packaged iOS simulator metadata and expense samples": "simulator packaging",
    "Verify iOS release metadata and exclude the debug catalog": "release packaging",
}


ANDROID_GATES = {
    "Stage Robolectric test images": "image staging",
    "Build and test Android app": "build and tests",
    "Verify Android debug test results": "test inventory",
    "Verify packaged debug expense samples": "debug samples",
    "Verify Android release manifest": "release manifest",
    "Verify unsigned Android APK and App Bundle contents": "APK and App Bundle",
}


def read_metadata(path):
    result = subprocess.run(
        ["gh", "api", "--method", "GET", "--hostname", "github.com",
         "repos/sunveda/health-app/" + path],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20, check=True,
    )
    return json.loads(result.stdout)


def recent_open(limit):
    """Return an ordered snapshot of the newest open Health App PRs, including drafts."""
    try:
        rows = read_metadata(f"pulls?state=open&sort=created&direction=desc&per_page={limit}")
        if not isinstance(rows, list) or not 1 <= len(rows) <= limit:
            return None
        heads = {}
        previous = None
        for row in rows:
            number, sha = row["number"], row["head"]["sha"]
            created = timestamp(row["created_at"])
            if (type(number) is not int or number < 1 or number in heads
                    or row["state"] != "open" or row["base"]["repo"]["full_name"] != "sunveda/health-app"
                    or not re.fullmatch("[a-f0-9]{40}", sha)
                    or (previous is not None and created > previous)):
                return None
            heads[number] = sha
            previous = created
        return heads
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None


def resolve_pr(number, expected_head):
    """Require one Native CI run linked to this PR at the current head."""
    pull = read_metadata(f"pulls/{number}")
    head = pull["head"]["sha"]
    if (pull["number"] != number or not re.fullmatch("[a-f0-9]{40}", head)
            or (expected_head and expected_head != head)):
        raise ValueError("Unexpected pull request")
    data = read_metadata("actions/workflows/native-ci.yml/runs"
                         f"?event=pull_request&head_sha={head}&per_page=100")
    runs = data["workflow_runs"]
    if not isinstance(runs, list) or type(data["total_count"]) is not int or data["total_count"] != len(runs):
        raise ValueError("Incomplete workflow list")
    run, = [row for row in runs if row["name"] == "Native CI"
            and row["path"] == ".github/workflows/native-ci.yml"
            and row["event"] == "pull_request" and row["head_sha"] == head
            and any(pr["number"] == number and pr["head"]["sha"] == head
                    for pr in row["pull_requests"])]
    if any(type(n) is not int or n < 1 for n in (run["id"], run["run_attempt"])):
        raise ValueError("Invalid workflow identifiers")
    return run["id"], head, run["run_attempt"]


def read_jobs(run_id, *, history=False):
    selection = "all" if history else "latest"
    result = subprocess.run(
        ["gh", "api", "--method", "GET", "--hostname", "github.com",
         f"repos/sunveda/health-app/actions/runs/{run_id}/jobs?filter={selection}&per_page=100"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20, check=True,
    )
    return json.loads(result.stdout)


WAITING = ("queued", "waiting", "pending", "requested")
UNSUCCESSFUL = ("failure", "cancelled", "timed_out", "skipped")


def identity(job, run_id, head):
    if job["run_id"] != run_id or job["workflow_name"] != "Native CI":
        raise ValueError("Unexpected run")
    sha = job["head_sha"]
    if not re.fullmatch("[a-f0-9]{40}", sha) or (head and sha != head):
        raise ValueError("Unexpected commit")
    job_id, attempt = job["id"], job["run_attempt"]
    if any(type(value) is not int or value < 1 for value in (job_id, attempt)):
        raise ValueError("Invalid job metadata")
    return sha, job_id, attempt


def prerequisite(jobs, run_id, head, skipped_attempt=None):
    job, = [j for j in jobs if j["name"] == "Validate shared contracts"]
    sha, job_id, attempt = identity(job, run_id, head)
    if skipped_attempt is not None and skipped_attempt != attempt:
        raise ValueError("Unexpected prerequisite attempt")
    prefix = (f"https://github.com/sunveda/health-app/actions/runs/{run_id}/job/{job_id}\n"
              f"Head {sha} · shared contracts attempt {attempt}\n")
    if job["status"] in (*WAITING, "in_progress") and job["conclusion"] is None:
        return 3, prefix + "Waiting for shared contracts before iOS."
    if job["status"] != "completed":
        raise ValueError("Unexpected prerequisite status")
    if job["conclusion"] in UNSUCCESSFUL:
        return 1, prefix + f"Shared contracts · {job['conclusion']}. No iOS tests verified."
    if job["conclusion"] == "success":
        return 2, prefix + "Shared contracts passed. No iOS job listed yet."
    raise ValueError("Unexpected prerequisite conclusion")


def timestamp(value):
    if not isinstance(value, str) or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value):
        raise ValueError("Missing UTC time")
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def duration(start, end):
    minutes, seconds = divmod(int((end - start).total_seconds()), 60)
    return f"{minutes}m {seconds:02d}s"


def job_span(job, now):
    """Measure from creation. A queued job can already have a started_at timestamp."""
    complete = job["status"] == "completed"
    if not complete and (job.get("completed_at") is not None or job.get("conclusion") is not None):
        return None
    try:
        start = timestamp(job.get("created_at"))
        end = timestamp(job.get("completed_at")) if complete else now
    except ValueError:
        return None
    if end < start or end > now:
        return None
    return start, end


def setup_start(job, start, end):
    complete = job["status"] == "completed"
    if job["status"] in WAITING:
        return None
    first = [step for step in job["steps"] if step.get("number") == 1]
    if len(first) != 1 or first[0].get("name") != "Set up job":
        return None
    setup = first[0]
    if setup.get("status") == "in_progress":
        if complete or setup.get("completed_at") is not None or setup.get("conclusion") is not None:
            return None
    elif setup.get("status") != "completed" or setup.get("conclusion") not in ("success", "failure"):
        return None
    try:
        began = timestamp(setup.get("started_at"))
        finished = timestamp(setup.get("completed_at")) if setup.get("status") == "completed" else began
    except ValueError:
        return None
    if not start <= began <= finished <= end:
        return None
    return began


def job_timing(job, now):
    span = job_span(job, now)
    if not span:
        return ""
    start, end = span
    complete = job["status"] == "completed"
    label = "creation to completion" if complete else "since job creation"
    total = f"  {label} · {duration(start, end)}\n"
    began = setup_start(job, start, end)
    if began is None:
        return total
    tail = "setup to completion" if complete else "since setup began"
    return (total + f"  creation to setup · {duration(start, began)}\n"
            + f"  {tail} · {duration(began, end)}\n")


# GitHub cleanup is optional. It must never become part of the required test gates.
FINAL_STEPS = {"Post Check out repository": "checkout cleanup", "Complete job": "job completion"}
ANDROID_FINAL_STEPS = {"Post Set up Gradle": "Gradle cleanup", "Post Set up Java": "Java cleanup",
                       **FINAL_STEPS}


def final_steps(gates):
    return ANDROID_FINAL_STEPS if gates is ANDROID_GATES else FINAL_STEPS


def timed_stages(steps, gates, span):
    """Only time cleanup recorded after every required step succeeded in this job."""
    closing = final_steps(gates)
    if not span or not any(step["name"] in closing for step in steps) or missing_gate(steps, gates):
        return gates
    end = span[0]
    try:
        for step in steps:
            if step["name"] in gates:
                start = timestamp(step.get("started_at"))
                finish = timestamp(step.get("completed_at"))
                if not span[0] <= start <= finish <= span[1]:
                    return gates
                end = max(end, finish)
    except ValueError:
        return gates
    stages = dict(gates)
    running = sum(step.get("status") == "in_progress" for step in steps)
    for step in steps:
        name = step["name"]
        if name not in closing or (step.get("status") == "in_progress" and running != 1):
            continue
        try:
            if timestamp(step.get("started_at")) >= end:
                stages[name] = closing[name]
        except ValueError:
            continue
    return stages


def gate_timings(job, now, gates):
    """Show only known stages. Timing metadata never determines the job verdict."""
    steps = job["steps"]
    running = job["status"] == "in_progress"
    # A platform-only retry can carry its sibling's older step timestamps.
    # If the job has a recorded creation time, enforce the full job window.
    span = job_span(job, now)
    if "created_at" in job and not span:
        return ""
    lines = []
    for name, label in timed_stages(steps, gates, span).items():
        matches = [step for step in steps if step["name"] == name]
        if len(matches) != 1:
            continue
        step = matches[0]
        active = step.get("status") == "in_progress"
        if active:
            if not running or step.get("completed_at") is not None or step.get("conclusion") is not None:
                continue
        elif step.get("status") != "completed" or step.get("conclusion") == "skipped":
            continue
        try:
            start = timestamp(step.get("started_at"))
            end = now if active else timestamp(step.get("completed_at"))
        except ValueError:
            continue
        if end < start or end > now or (span and not span[0] <= start <= end <= span[1]):
            continue
        suffix = " elapsed" if active else ""
        lines.append(f"  {label} · {duration(start, end)}{suffix}\n")
    return "".join(lines)


def active_step(steps, gates=GATES):
    running = [step for step in steps if step["status"] == "in_progress"]
    if not running:
        return "between steps"
    step = running[0]
    name = step["name"]
    if (name in final_steps(gates) and len(running) == 1 and step.get("conclusion") is None
            and step.get("completed_at") is None and sum(s["name"] == name for s in steps) == 1
            and not missing_gate(steps, gates)):
        return "job finalization" if gates is ANDROID_GATES else "iOS job finalization"
    return gates.get(name, "setup or cleanup")


def runner_label(job):
    return {
        ("macos-15",): "macos-15",
        ("macos-15-intel",): "macos-15-intel",
    }.get(tuple(job["labels"]), "unrecognized runner label")


def pending_reference(number, latest, attempt, timing_at):
    reference = f"#{number}"
    if timing_at is None or latest is None or latest["run_attempt"] != attempt:
        return reference
    android = latest["name"] == "Android build and test"
    gates = ANDROID_GATES if android else GATES
    span = job_span(latest, timing_at)
    if latest["status"] in WAITING:
        detail = f", age {duration(*span)}" if span else ""
    elif latest["status"] == "in_progress" and span:
        # A job can spend time waiting before the test stage actually starts.
        active = [step for step in latest["steps"] if step["status"] == "in_progress"]
        if (len(active) != 1
                or active[0]["name"] not in timed_stages(latest["steps"], gates, span)):
            return reference
        step = active[0]
        if (step.get("completed_at") is not None or step.get("conclusion") is not None
                or sum(s["name"] == step["name"] for s in latest["steps"]) != 1):
            return reference
        try:
            start = timestamp(step.get("started_at"))
        except ValueError:
            return reference
        if not span[0] <= start <= timing_at:
            return reference
        detail = f", stage elapsed {duration(start, timing_at)}"
    else:
        return reference
    runner = "" if android else ", " + runner_label(latest)
    return f"{reference} (attempt {attempt}{runner}{detail})"


def setup_reference(number, latest, attempt, unassigned, now):
    """Elapsed time, including any gap between an unassigned job and the retry."""
    if not latest or latest["run_attempt"] != attempt or attempt not in (1, 2):
        return None
    span = job_span(latest, now)
    began = setup_start(latest, *span) if span else None
    if not began:
        return None
    prefix = f"#{number} ({runner_label(latest)}, "
    current = duration(span[0], began)
    if attempt == 1:
        return prefix + current + " on first attempt)"
    if (not unassigned or unassigned["run_attempt"] != 1
            or unassigned.get("runner_id") != 0 or unassigned.get("runner_name") != ""):
        return None
    prior = job_span(unassigned, now)
    if not prior or prior[1] > span[0]:
        return None
    return (prefix + f"{duration(prior[0], began)} total, {duration(*prior)} before cancellation, "
            f"{duration(prior[1], span[0])} between jobs, {current} on retry)")


def pending_stage(jobs, attempt):
    """Only called after verifying this PR's current pending attempt."""
    for job in jobs:
        if job["name"] == "iOS build and test" and job["run_attempt"] == attempt:
            if job["status"] in WAITING:
                return "waiting for iOS to start"
            return active_step(job["steps"])
    return "waiting for shared contracts"


def missing_gate(steps, gates):
    for name, label in gates.items():
        matches = [s for s in steps if s["name"] == name]
        if (len(matches) != 1 or matches[0]["status"] != "completed"
                or matches[0]["conclusion"] != "success"):
            return label


def verified_pass(job, gates, message, require_fresh):
    """A retry can carry an older successful job under the new attempt number."""
    try:
        created = timestamp(job.get("created_at"))
        completed = timestamp(job.get("completed_at"))
        if completed < created:
            return (2 if require_fresh else 0), message + " Result predates this job’s creation."
        if not require_fresh:
            return 0, message
        if completed > datetime.now(timezone.utc):
            raise ValueError("Future completion")
        # missing_gate has already verified one successful step per required name.
        steps = {step["name"]: step for step in job["steps"] if step["name"] in gates}
        previous = created
        for name in gates:
            start = timestamp(steps[name].get("started_at"))
            end = timestamp(steps[name].get("completed_at"))
            if not previous <= start <= end <= completed:
                raise ValueError("Inconsistent stage times")
            previous = end
    except ValueError:
        if require_fresh:
            return 2, message + " Cannot verify fresh execution."
        return 0, message
    return 0, message + " Verified fresh execution."


RATE_LIMIT = re.compile(
    rb"([0-9T:-]{19})(?:\.[0-9]+)?Z +> Could not GET "
    rb"'https://repo\.maven\.apache\.org/maven2/org/robolectric/"
    rb"(nativeruntime-dist-compat|android-all-instrumented)/([a-zA-Z0-9._-]+)/\2-\3\.jar'\. "
    rb"Received status code 429 from server: Too Many Requests"
)


NATIVE_VERIFIED = b"Verified the mirrored native runtime. Retrying staging."


def log_instant(stamp):
    match = re.fullmatch(rb"([0-9T:-]{19})(?:\.([0-9]+))?Z", stamp)
    if match:
        # Actions can emit more than six digits. Keep ordering within a second.
        return timestamp(match[1].decode("ascii") + "Z"), (match[2] or b"").rstrip(b"0")


def android_download_note(job):
    """Match only a known Maven JAR in the failed stage of this exact job."""
    unknown = "\nCould not verify Android download details."
    try:
        gates = ("Stage Robolectric test images", "Build and test Android app")
        failures = [s for s in job["steps"] if s["name"] in gates and s["conclusion"] == "failure"]
        if not failures:
            return ""
        step, = failures
        if step["status"] != "completed" or sum(s["name"] == step["name"] for s in job["steps"]) != 1:
            return unknown
        start, end = timestamp(step["started_at"]), timestamp(step["completed_at"])
        if not (timestamp(job["created_at"]) <= timestamp(job["started_at"]) <= start <= end
                <= timestamp(job["completed_at"])):
            return unknown
        hits = set()
        verified = None
        repeated = False
        for line in job_log(job["id"]).splitlines():
            stamp, _, text = line.partition(b" ")
            match = RATE_LIMIT.fullmatch(line)
            if not match and text != NATIVE_VERIFIED:
                continue
            instant = log_instant(stamp)
            if not instant or not start <= instant[0] <= end:
                continue
            if text == NATIVE_VERIFIED:
                if step["name"] == gates[0]:
                    verified = instant
                continue
            native = match[2] == b"nativeruntime-dist-compat"
            hits.add("native runtime" if native else "SDK image")
            if native and match[3] == b"1.0.18" and verified and instant > verified:
                repeated = True
        if hits:
            return ("\nMaven Central HTTP 429 recorded for the Robolectric "
                    + " and ".join(sorted(hits)) + " during " + ANDROID_GATES[step["name"]] + "."
                    + ("\nNative runtime request rate limited after mirror verification." if repeated else ""))
        return "\nNo matching Robolectric download limit found in the failed stage."
    except (OSError, subprocess.SubprocessError, KeyError, ValueError, TypeError):
        return unknown


RECOVERY = {
    NATIVE_VERIFIED: "native runtime mirror verified",
    b"No verified mirror artifact available. Keeping normal backoff.": "mirror artifact unavailable",
    b"Verified the mirrored API 35 image. Retrying staging.": "API 35 mirror verified",
    b"No verified mirror image available. Keeping normal backoff.": "mirror unavailable",
    **{f"Robolectric image request rate limited. Retrying in {delay}s.".encode(): "rate-limit backoff"
       for delay in (30, 90, 180)},
}
RECOVERY_UNKNOWN = "\nCould not verify Android image recovery details."


def android_recovery(source, log):
    """Only summarize fixed helper messages from a verified successful staging step."""
    try:
        step, = [s for s in source["steps"] if s["name"] == "Stage Robolectric test images"]
        start, end = timestamp(step["started_at"]), timestamp(step["completed_at"])
        if not timestamp(source["created_at"]) <= timestamp(source["started_at"]) <= start:
            return RECOVERY_UNKNOWN
        found = {}
        for line in log.splitlines():
            stamp, _, text = line.partition(b" ")
            if text not in RECOVERY:
                continue
            instant = log_instant(stamp)
            if instant and start <= instant[0] <= end:
                found[RECOVERY[text]] = None
        if "API 35 mirror verified" in found and "mirror unavailable" in found:
            return RECOVERY_UNKNOWN
        if found:
            return "\nAndroid image staging passed · " + " and ".join(found) + "."
        return ""
    except (ValueError, KeyError, TypeError):
        return RECOVERY_UNKNOWN


def earlier_android_download(jobs, run_id, attempt):
    """History already checked each job's workflow, run, commit and unique ID."""
    earlier = [j for j in jobs if j["name"] == "Android build and test"
               and j["run_attempt"] < attempt]
    failure = max((j for j in earlier if j.get("status") == "completed"
                   and j.get("conclusion") == "failure"), key=lambda j: j["run_attempt"], default=None)
    if not failure:
        return ""
    number = failure["run_attempt"]
    if sum(j["run_attempt"] == number for j in earlier) != 1:
        return ""
    note = android_download_note(failure)
    if not note:
        return ""
    url = f"https://github.com/sunveda/health-app/actions/runs/{run_id}/job/{failure['id']}"
    return f"Earlier Android attempt {number} · {url}{note}\n\n"


def failed_gates(steps, gates):
    return [gates[s["name"]] for s in steps if s["name"] in gates
            and s["conclusion"] in ("failure", "timed_out")]


def failure_label(job, platform, gates):
    """Use fixed labels from the verified job, never a runner's diagnostic text."""
    result = job["conclusion"]
    reason = result.replace("_", " ") if result in UNSUCCESSFUL else "incomplete"
    if result == "cancelled" and not job["steps"]:
        return f"{platform} cancelled without recorded steps"
    if result == "skipped":
        return f"{platform} skipped"
    failed = failed_gates(job["steps"], gates)
    detail = " (" + ", ".join(dict.fromkeys(failed)) + ")" if failed else ""
    return f"{platform} {reason}{detail}"


def android_status(jobs, run_id, ios, *, require_fresh=False, counts=False, history=False, download_note=False,
                   timing_at=None, counts_head=None):
    sha, ios_id, attempt = identity(ios, run_id, None)
    matches = [j for j in jobs if j["name"] == "Android build and test"
               and j["run_attempt"] == attempt]
    if len(matches) != 1:
        return 2, "Cannot verify a unique Android job for this iOS attempt."
    job = matches[0]
    _, job_id, _ = identity(job, run_id, sha)
    steps, status, result = job["steps"], job["status"], job["conclusion"]
    if job_id == ios_id or not isinstance(steps, list):
        raise ValueError("Invalid Android job")
    prefix = (f"https://github.com/sunveda/health-app/actions/runs/{run_id}/job/{job_id}\n"
              f"Android attempt {attempt} · ")
    if history and download_note and (
        (status in (*WAITING, "in_progress") and result is None)
        or (status == "completed" and result == "success")
    ):
        prefix = earlier_android_download(jobs, run_id, attempt) + prefix
    if timing_at is not None:
        durations = job_timing(job, timing_at)
        if status not in WAITING:
            durations += gate_timings(job, timing_at, ANDROID_GATES)
        if durations:
            prefix += "timings\n" + durations + f"Android attempt {attempt} · "
    if status in WAITING and result is None:
        return 3, prefix + "waiting to start."
    if status == "in_progress" and result is None:
        return 3, prefix + active_step(steps, ANDROID_GATES) + "."
    if status != "completed":
        raise ValueError("Unexpected Android status")
    if result in UNSUCCESSFUL:
        failed = failed_gates(steps, ANDROID_GATES)
        note = android_download_note(job) if download_note and result == "failure" else ""
        return 1, prefix + result + (" · " + ", ".join(failed) if failed else "") + "." + note
    if result != "success":
        return 2, prefix + "unverified result."
    missing = missing_gate(steps, ANDROID_GATES)
    if missing:
        return 2, prefix + f"cannot verify {missing}."
    code, message = verified_pass(job, ANDROID_GATES, prefix +
                                  "passed tests, inventory, samples, manifest and APK/App Bundle checks.",
                                  require_fresh)
    if code or not (counts or download_note):
        return code, message
    try:
        source = count_source(job, jobs if history else [], ANDROID_GATES)
        log = job_log(source["id"])
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        if counts:
            return 2, message + "\nCannot verify Android counts. Include --history for a carried result."
        return 0, message + RECOVERY_UNKNOWN
    if source is not job:
        message += (f"\nOriginal Android attempt {source['run_attempt']} · "
                    f"https://github.com/sunveda/health-app/actions/runs/{run_id}/job/{source['id']}")
    if download_note:
        message += android_recovery(source, log)
    if counts:
        try:
            message += "\n" + android_counts(log, source, counts_head)
        except (OSError, subprocess.SubprocessError, ValueError):
            return 2, message + "\nCannot verify Android counts."
    return 0, message


def count_source(job, jobs, gates):
    """Only a unique fresh job with the exact same gate times can explain a carried result."""
    def fresh(candidate):
        return verified_pass(candidate, gates, "", True)[0] == 0

    if fresh(job):
        return job
    if not timestamp(job["started_at"]) <= timestamp(job["completed_at"]) < timestamp(job["created_at"]):
        raise ValueError("Unverified execution")

    def intervals(candidate):
        return {s["name"]: (s["started_at"], s["completed_at"])
                for s in candidate["steps"] if s["name"] in gates}

    # History has already validated run, head, unique IDs and attempt numbers.
    source, = [j for j in jobs if j["name"] == job["name"]
               and j["run_attempt"] < job["run_attempt"]
               and j["status"] == "completed" and j["conclusion"] == "success"
               and j["started_at"] == job["started_at"] and j["completed_at"] == job["completed_at"]
               and not missing_gate(j["steps"], gates)
               and fresh(j) and intervals(j) == intervals(job)]
    return source


def summarize(data, run_id, head=None, *, timing_at=None, require_fresh=False):
    """Return an exit status and a short report without runner names or log text."""
    jobs = data["jobs"]
    if not isinstance(jobs, list) or data["total_count"] != len(jobs):
        raise ValueError("Incomplete job list")
    ios = [j for j in jobs if j["name"] == "iOS build and test"]
    if not ios:
        return prerequisite(jobs, run_id, head)
    job, = ios
    sha, job_id, attempt = identity(job, run_id, head)
    runner = runner_label(job)
    prefix = (f"https://github.com/sunveda/health-app/actions/runs/{run_id}/job/{job_id}\n"
              f"Head {sha} · iOS attempt {attempt} · {runner}\n")
    status = job["status"]
    steps = job["steps"]
    if not isinstance(steps, list):
        raise ValueError("Invalid steps")
    if timing_at is not None:
        prefix += job_timing(job, timing_at)
    if status in WAITING:
        return 3, prefix + "Waiting for the iOS job to start."
    if timing_at is not None:
        prefix += gate_timings(job, timing_at, GATES)
    if status == "in_progress":
        return 3, prefix + f"In progress · {active_step(steps)}."
    if status != "completed":
        raise ValueError("Unexpected job status")
    result = job["conclusion"]
    if result != "success":
        if result == "cancelled" and not steps:
            return 1, prefix + "iOS cancelled with no recorded steps. Check job annotations."
        if result == "skipped" and any(j["name"] == "Validate shared contracts" for j in jobs):
            code, report = prerequisite(jobs, run_id, sha, attempt)
            if code == 1:
                return 1, prefix + "iOS skipped.\n" + report
        reason = result if result in UNSUCCESSFUL else "incomplete"
        failed = failed_gates(steps, GATES)
        detail = " · " + ", ".join(failed) if failed else ""
        return 1, prefix + f"iOS {reason}{detail}."
    # A completed build alone cannot establish simulator and package coverage.
    missing = missing_gate(steps, GATES)
    if missing:
        return 2, prefix + f"Cannot verify {missing}."
    return verified_pass(job, GATES, prefix + "Passed simulator tests, test inventory and both package checks.",
                         require_fresh)


def summarize_history(data, run_id, head=None, *, timing_at=None, require_fresh=False):
    """Group jobs by attempt so a prior green run cannot hide an active retry."""
    jobs = data["jobs"]
    if not isinstance(jobs, list) or type(data["total_count"]) is not int or data["total_count"] != len(jobs):
        raise ValueError("Incomplete job history")
    attempts = {}
    seen = set()
    for job in jobs:
        sha, job_id, attempt = identity(job, run_id, head)
        head = sha
        if job_id in seen:
            raise ValueError("Repeated job")
        seen.add(job_id)
        attempts.setdefault(attempt, []).append(job)
    if not attempts:
        raise ValueError("No recorded jobs")
    reports = []
    for attempt in sorted(attempts):
        group = attempts[attempt]
        code, text = summarize({"total_count": len(group), "jobs": group}, run_id, head,
                               timing_at=timing_at, require_fresh=require_fresh)
        reports.append(text)
    return code, "\n\n".join(reports)


def runner_annotations(job):
    """Only query the verified job's own check run. Never print raw annotations."""
    path = f"repos/sunveda/health-app/check-runs/{job['id']}"
    if job.get("check_run_url") != "https://api.github.com/" + path:
        return []
    try:
        result = subprocess.run(
            ["gh", "api", "--method", "GET", "--hostname", "github.com",
             path + "/annotations?per_page=100"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20, check=True,
        )
        annotations = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError, RecursionError):
        return []
    return [row for row in annotations if isinstance(row, dict)] if isinstance(annotations, list) else []


def capacity_delay(job, now):
    """Pair a general notice with measured pre-setup time, without inferring a cause."""
    if not job or not now or runner_label(job) != "macos-15":
        return None
    span = job_span(job, now)
    if not span:
        return None
    began = setup_start(job, *span)
    if began is None:
        return None
    notice = "Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times."
    if any(row.get("annotation_level") == "notice" and row.get("message") == notice
           for row in runner_annotations(job)):
        return duration(span[0], began)
    return None


def runner_note(jobs):
    """Check only the newest step-free iOS cancellation in verified job metadata."""
    job = max((j for j in jobs if j["name"] == "iOS build and test"
               and j["status"] == "completed" and j["conclusion"] == "cancelled"
               and j["steps"] == []), key=lambda j: j["run_attempt"], default=None)
    if job is None:
        return "", None
    prefix = f"\niOS attempt {job['run_attempt']} · "
    unknown = prefix + "Runner assignment failure could not be verified."
    annotations = runner_annotations(job)
    # A general capacity notice alone does not explain cancellation.
    failure = "The job was not acquired by Runner of type hosted even after multiple attempts"
    if any(
        row.get("annotation_level") == "failure"
        and row.get("message") == failure for row in annotations
    ):
        return prefix + "GitHub could not assign a hosted runner. No iOS steps ran.", job
    return unknown, None


def job_log(job_id):
    result = subprocess.run(
        # Build logs contain ANSI sequences. Keep bytes in the pipe and never echo them.
        ["gh", "api", "--method", "GET", "--hostname", "github.com", "--allow-escape-sequences",
         f"repos/sunveda/health-app/actions/jobs/{job_id}/logs"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30, check=True,
    )
    return result.stdout


def inventory_lines(log, prefixes, source, step_name):
    """Only accept counts during the verified execution's inventory step."""
    step, = [s for s in source["steps"] if s["name"] == step_name]
    # Job metadata has whole-second precision. Include the entire final second
    # even when a fast verifier started and finished within that same second.
    previous = timestamp(step["started_at"])
    end = timestamp(step["completed_at"])
    # Ignore unrelated build output. Reject duplicate, malformed or inconsistent summaries.
    lines = []
    for raw in log.splitlines():
        stamp, _, text = raw.partition(b" ")
        if not text.startswith(prefixes):
            continue
        match = re.fullmatch(rb"([0-9T:-]{19})(?:\.[0-9]+)?Z", stamp)
        if not match:
            raise ValueError("Malformed timestamp")
        instant = timestamp(match[1].decode("ascii") + "Z")
        if not previous <= instant <= end:
            raise ValueError("Unverified inventory time")
        previous = instant
        lines.append(text)
    return lines


def generator_note(jobs):
    """Report the latest verified project-generation failure without changing the verdict."""
    name = "Generate Xcode project"
    unknown = "\nCould not verify XcodeGen download details."
    try:
        failed = [job for job in jobs if job["name"] == "iOS build and test"
                  and job["status"] == "completed" and job["conclusion"] == "failure"
                  and any(s["name"] == name and s["conclusion"] == "failure" for s in job["steps"])]
        if not failed:
            return ""
        job = max(failed, key=lambda j: j["run_attempt"])
        step, = [s for s in job["steps"] if s["name"] == name]
        if step["status"] != "completed" or not (
                timestamp(job["created_at"]) <= timestamp(job["started_at"])
                <= timestamp(step["started_at"]) <= timestamp(step["completed_at"])
                <= timestamp(job["completed_at"])):
            return unknown
        # Require the connection timeout and the final failing exit. A retried
        # download can time out and then fail for a completely different reason.
        prefixes = (b"curl: (28)", b"##[error]Process completed with exit code ")
        lines = inventory_lines(job_log(job["id"]), prefixes, job, name)
        if (len(lines) >= 2 and lines[-1] == b"##[error]Process completed with exit code 28."
                and all(re.fullmatch(rb"curl: \(28\) Connection timed out after [0-9]+ milliseconds", line)
                        for line in lines[:-1])):
            return f"\niOS attempt {job['run_attempt']} · XcodeGen connection timeout during project generation."
        return "\nNo matching connection timeout verified for XcodeGen."
    except (OSError, subprocess.SubprocessError, KeyError, ValueError, TypeError):
        return unknown


def required_android_count(head):
    """Compare only a known verifier with a literal list of recognized test names."""
    path = Path(__file__).resolve().with_name("android_test_summary.py")
    current = path.read_bytes()
    pinned = pinned_script(path, head)
    prefix, block = current.split(b"\nREQUIRED = {\n")
    names, suffix = block.split(b"\n}\n", 1)
    start, end = prefix + b"\nREQUIRED = {\n", b"\n}\n" + suffix
    if not pinned.startswith(start) or not pinned.endswith(end):
        raise ValueError("Unrecognized Android verifier")
    # No test output or historical code is interpreted. Only the required set
    # may differ. Count unique declarations rather than accepting duplicates.
    cases = pinned[len(start):-len(end)].split(b"\n")
    if (len(set(cases)) != len(cases) or not set(cases).issubset(names.split(b"\n"))
            or not all(re.fullmatch(rb'    "[A-Za-z0-9_.]+#[A-Za-z0-9_]+",', case) for case in cases)):
        raise ValueError("Invalid Android test list")
    return len(cases)


def android_counts(log, source, head=None):
    line, = inventory_lines(log, (b"Android debug tests",), source, "Verify Android debug test results")
    match = re.fullmatch(rb"Android debug tests passed ([1-9][0-9]{0,6}) cases, "
                         rb"including all ([1-9][0-9]{0,6}) required cases\.", line)
    if not match:
        raise ValueError("Malformed Android counts")
    total, required = map(int, match.groups())
    if required > total:
        raise ValueError("Inconsistent Android counts")
    text = f"Android debug tests · {total} passed, including all {required} required cases."
    if head is not None:
        if required_android_count(head) != required:
            raise ValueError("Incorrect Android required count")
        text += f"\nAndroid required count verified · {head}"
    return text


def test_counts(source, required_cases=(), *, suite_head=None):
    prefixes = (b"iOS simulator tests:", b"HealthAppTests:", b"HealthAppUITests:")
    log = job_log(source["id"])
    lines = inventory_lines(log, prefixes, source, "Verify simulator test results")
    pattern = (rb"iOS simulator tests: ([1-9][0-9]{0,6}) passed, 0 failed, 0 skipped\.\n"
               rb"HealthAppTests: ([1-9][0-9]{0,6}) passed\.\n"
               rb"HealthAppUITests: ([1-9][0-9]{0,6}) passed\.")
    match = re.fullmatch(pattern, b"\n".join(lines))
    if not match:
        raise ValueError("Missing or ambiguous counts")
    total, unit, ui = map(int, match.groups())
    if total != unit + ui:
        raise ValueError("Inconsistent counts")
    summary = f"Latest simulator run · {unit} unit and {ui} UI tests passed ({total} total)."
    if not required_cases and suite_head is None:
        return summary
    required = required_simulator_cases(suite_head)
    unit_count = sum(bundle == b"HealthAppTests" for bundle, _ in required)
    if unit != unit_count or total != len(required) or not set(required_cases).issubset(required):
        raise ValueError("Different simulator suite")
    actual = inventory_lines(log, SIMULATOR_PREFIXES, source, "Verify simulator test results")
    expected = [lines[0], SIMULATOR_SELECTION, *lines[1:]]
    expected.extend(bundle + b" / " + name + b": passed." for bundle, name in required)
    if actual != expected:
        raise ValueError("Unverified simulator cases")
    return summary + "".join("\nRequired simulator case passed · " + name.decode("ascii")
                             for _, name in required_cases)


SIMULATOR_SELECTION = b"Verified the selected iOS simulator and test configuration."
SIMULATOR_PREFIXES = (b"iOS simulator tests:", b"HealthAppTests", b"HealthAppUITests",
                      b"Verified the selected iOS", b"Simulator test tree")


def pinned_script(path, head):
    if not re.fullmatch("[a-f0-9]{40}", head):
        raise ValueError("Invalid suite revision")
    # Treat historical manifests as data. Never run the script or fetch a missing object.
    return subprocess.run(
        ["git", "--no-lazy-fetch", "--no-replace-objects", "-C", str(path.parents[1]),
         "cat-file", "blob", head + ":scripts/" + path.name],
        check=True, capture_output=True, timeout=10).stdout


def required_simulator_cases(head=None):
    """Only locally recognized identifiers may be printed, never names from a log."""
    path = Path(__file__).resolve().with_name("verify_ios_results.sh")
    local = parse_cases(path.read_bytes())
    if head is None:
        return local
    script = pinned_script(path, head)
    anchor = b'  python3 "$scripts/ios_test_summary.py" --test-tree "$tree" --simulator-id "$device" \\\n'
    if script.count(anchor) != 1:
        raise ValueError("Unknown simulator manifest format")
    lines = script.split(anchor)[1].rstrip(b"\n").split(b" \\\n")
    if not all(re.fullmatch(rb"    --require-(unit|ui)-case '[A-Za-z0-9_]+/test[A-Za-z0-9_]+\(\)'", line)
               for line in lines):
        raise ValueError("Invalid simulator manifest")
    pinned = parse_cases(script)
    if len(pinned) != len(lines) or not set(pinned).issubset(local):
        raise ValueError("Unrecognized simulator suite")
    return pinned


def parse_cases(script):
    cases = []
    for kind, bundle in ((b"unit", b"HealthAppTests"), (b"ui", b"HealthAppUITests")):
        flag = b"--require-" + kind + b"-case"
        names = re.findall(flag + rb" '([A-Za-z0-9_]+/test[A-Za-z0-9_]+\(\))'", script)
        if not names or len(set(names)) != script.count(flag):
            raise ValueError("Ambiguous required cases")
        cases.extend((bundle, name) for name in sorted(names))
    return cases


def ui_startup_timeout(lines, required, log, job):
    """A single runner failure can leave every UI case without a result."""
    units = sum(bundle == b"HealthAppTests" for bundle, _ in required)
    if not 0 < units < len(required):
        return False
    expected = [
        f"iOS simulator tests: {units} passed, 1 failed, 0 skipped.".encode(),
        b"XCTest UI runner timed out loading Accessibility during startup.",
        SIMULATOR_SELECTION,
        f"HealthAppTests: {units} passed.".encode(),
        b"HealthAppUITests: 0 passed.",
    ]
    for bundle, name in required:
        status = b"passed." if bundle == b"HealthAppTests" else b"did not pass."
        expected.append(bundle + b" / " + name + b": " + status)
    expected.append(b"Simulator test tree contains a failure.")
    if lines == expected:
        return True
    # Older verifiers did not emit the startup marker for an AX notification timeout.
    # Require the same complete inventory and one exact xcodebuild failure block.
    if lines != expected[:1] + expected[2:]:
        return False
    start, runner, end = b"Testing failed:", b"\tHealthAppUITests-Runner ", b"** TEST EXECUTE FAILED **"
    block = inventory_lines(log, (start, runner, end), job, "Run iOS simulator tests")
    return (len(block) == 3 and block[0] == start and block[2] == end
            and block[1].startswith(runner)
            and is_runner_timeout(block[1][1:].decode("ascii"), wrapped_only=True))


def failed_simulator_inventory(job, suite_head=None):
    """Report required cases without a pass only for a complete, fresh failed inventory."""
    unknown = "\nCould not verify the failed simulator inventory."
    if job["status"] != "completed" or job["conclusion"] != "failure":
        return ""
    if failed_gates(job["steps"], GATES) != ["simulator tests", "test inventory"]:
        return ""
    try:
        previous = timestamp(job["created_at"])
        end = timestamp(job["completed_at"])
        for name in list(GATES)[:5]:
            step, = [s for s in job["steps"] if s["name"] == name]
            outcome = "failure" if GATES[name] in ("simulator tests", "test inventory") else "success"
            if (step["status"] != "completed" or step["conclusion"] != outcome or
                    not previous <= timestamp(step["started_at"]) <= timestamp(step["completed_at"]) <= end):
                return unknown
            previous = timestamp(step["completed_at"])
        required = required_simulator_cases(suite_head)
        failure = b"Simulator test tree contains a failure."
        prefixes = SIMULATOR_PREFIXES + (b"XCTest UI runner",)
        log = job_log(job["id"])
        lines = inventory_lines(log, prefixes, job, "Verify simulator test results")
        if ui_startup_timeout(lines, required, log, job):
            return "\nXCTest timed out loading Accessibility during UI runner startup." + unknown
        if len(lines) != len(required) + 5 or lines[1] != SIMULATOR_SELECTION or lines[-1] != failure:
            return unknown
        total = re.fullmatch(rb"iOS simulator tests: (\d{1,7}) passed, ([1-9]\d{0,6}) failed, 0 skipped\.", lines[0])
        if not total:
            return unknown
        passed, failed = map(int, total.groups())
        missing = []
        bundles = {b"HealthAppTests": 0, b"HealthAppUITests": 0}
        for (bundle, name), line in zip(required, lines[4:-1]):
            prefix = bundle + b" / " + name + b": "
            if line == prefix + b"passed.":
                bundles[bundle] += 1
            elif line == prefix + b"did not pass.":
                missing.append(name.decode("ascii"))
            else:
                return unknown
        if passed != sum(bundles.values()) or failed != len(missing):
            return unknown
        for (bundle, count), line in zip(bundles.items(), lines[2:4]):
            if line != bundle + b": " + str(count).encode() + b" passed.":
                return unknown
        return (f"\nFailed simulator run · {passed} passed, {failed} failed, 0 skipped."
                + "\nRequired cases without a pass · " + ", ".join(missing))
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError, IndexError):
        return unknown


def prior_simulator_note(jobs, suite_head):
    """Describe one earlier failed simulator execution without changing the current verdict."""
    current = max(job["run_attempt"] for job in jobs)
    failed = max((job for job in jobs
                  if job["name"] == "iOS build and test" and job["run_attempt"] < current
                  and job["status"] == "completed" and job["conclusion"] == "failure"
                  and failed_gates(job["steps"], GATES) == ["simulator tests", "test inventory"]),
                 key=lambda job: job["run_attempt"], default=None)
    if failed is None:
        return ""
    note = failed_simulator_inventory(failed, suite_head)
    return "".join(f"\nEarlier iOS attempt {failed['run_attempt']} · {line}"
                   for line in note.splitlines() if line)


def pr_target(value):
    number, separator, head = value.partition("@")
    if (not re.fullmatch("[0-9]+", number) or int(number) < 1 or
            (separator and not re.fullmatch("[a-f0-9]{40}", head))):
        raise argparse.ArgumentTypeError("Use a positive PR number or NUMBER@FULL_LOWERCASE_SHA.")
    return int(number), head or None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("run_id", type=int, nargs="?")
    target.add_argument("--pr", type=pr_target, action="append", metavar="NUMBER[@SHA]",
                        help="Repeat to check several PRs in order. Pin all heads or none.")
    target.add_argument("--recent-open", type=int, choices=range(1, 11), metavar="COUNT",
                        help="Check up to 10 newest open Health App PRs, including drafts")
    parser.add_argument("--parallel", action="store_true",
                        help="Check up to three PRs concurrently and report in argument order")
    parser.add_argument("--both-platforms", action="store_true",
                        help="Require Android gates on the same attempt as the latest iOS job")
    parser.add_argument("--require-fresh", action="store_true",
                        help="Require successful stages to have run within each requested job’s lifetime")
    parser.add_argument("--history", action="store_true",
                        help="Show recorded attempts in order and return the newest status")
    parser.add_argument("--timings", action="store_true",
                        help="Show job and stage timings, including Android with --both-platforms")
    parser.add_argument("--runner-note", action="store_true",
                        help="Check step-free iOS cancellation and, with --timings, current macOS capacity notices")
    parser.add_argument("--counts", action="store_true",
                        help="Read the latest simulator inventory, including verified cases without a pass")
    parser.add_argument("--prior-simulator-note", action="store_true",
                        help="With --history, diagnose the most recent earlier failed simulator suite")
    parser.add_argument("--generator-note", action="store_true",
                        help="Check the latest failed iOS project generation for a connection timeout")
    parser.add_argument("--android-download-note", action="store_true",
                        help="Check Robolectric staging recovery or a failed download limit, including a prior failure with --history")
    parser.add_argument("--android-counts-at-head", action="store_true",
                        help="Match the Android required count to each explicitly pinned PR in local Git history")
    parser.add_argument("--android-counts", action="store_true",
                        help="Read verified Android inventory totals with --both-platforms")
    parser.add_argument("--head", action="append", metavar="SHA", help="Expected full lowercase commit SHA for a single target")
    parser.add_argument("--require-case", action="append", metavar="CLASS/TEST()",
                        help="Require a fresh passing iOS inventory. Repeat for distinct checked-in cases.")
    parser.add_argument("--cases-at-head", action="store_true",
                        help="Check --require-case against each explicitly pinned PR suite in local Git history")
    parser.add_argument("--all-cases-at-head", action="store_true",
                        help="Verify the complete fresh iOS test list at each explicitly pinned PR head")
    args = parser.parse_args(argv)
    if args.all_cases_at_head:
        if args.require_case or args.cases_at_head:
            parser.error("Choose either --all-cases-at-head or named case verification.")
        args.counts = True
    if args.require_case:
        try:
            required = required_simulator_cases()
            if len(set(args.require_case)) != len(args.require_case):
                raise ValueError("Repeated iOS test")
            selected = []
            for case in args.require_case:
                entry, = [item for item in required if item[1].decode("ascii") == case]
                selected.append(entry)
            args.require_case = selected
        except (OSError, ValueError):
            parser.error("Choose distinct, unambiguous iOS tests from scripts/verify_ios_results.sh.")
        args.counts = True
    if args.head:
        if len(args.head) != 1:
            parser.error("Specify --head once or use --pr NUMBER@SHA for each PR.")
        args.head = args.head[0]
    pins = {}
    if args.pr:
        pins = {n: sha for n, sha in args.pr if sha is not None}
        args.pr = [n for n, _ in args.pr]
        if pins and (args.head is not None or len(pins) != len(args.pr)):
            parser.error("Pin every distinct PR with NUMBER@SHA and omit --head.")
    if args.all_cases_at_head and not (args.pr and (pins or args.head)):
        parser.error("Use --all-cases-at-head with explicitly pinned PRs.")
    if args.cases_at_head and not (args.require_case and args.pr and (pins or args.head)):
        parser.error("Use --cases-at-head with --require-case and explicitly pinned PRs.")
    if args.prior_simulator_note and not args.history:
        parser.error("Use --prior-simulator-note with --history.")
    if args.android_download_note and not args.both_platforms:
        parser.error("Use --android-download-note with --both-platforms.")
    if args.android_counts_at_head:
        if not (args.pr and (pins or args.head) and args.both_platforms):
            parser.error("Use --android-counts-at-head with --both-platforms and explicitly pinned PRs.")
        args.android_counts = True
    if args.android_counts and not args.both_platforms:
        parser.error("Use --android-counts with --both-platforms.")
    selected = None
    if args.recent_open:
        if args.head is not None:
            parser.error("Use --pr to pin a specific head.")
        selected = recent_open(args.recent_open)
        if not selected:
            print("Cannot verify recent open Health App PRs.", file=sys.stderr)
            return 2
        args.pr = list(selected)
    targets = args.pr or [args.run_id]
    if min(targets) <= 0 or (args.head is not None and not re.fullmatch("[a-f0-9]{40}", args.head)):
        parser.error("Provide a positive run ID or PR number and a full commit SHA when pinning the head.")
    if len(targets) == 1 and not selected:
        if args.parallel:
            parser.error("Use --parallel with at least two distinct PR numbers.")
        args.pr = targets[0] if args.pr else None
        if pins:
            args.head = pins[args.pr]
        return check_run(args)
    if args.head or len(set(targets)) != len(targets):
        parser.error("Use distinct PR numbers. Use NUMBER@SHA for multiple commits.")

    # Resolve and recheck each PR separately. Never carry a resolved SHA or run ID to the next PR.
    groups = {1: "Failed", 2: "Unverified", 3: "In progress", 0: "Passed"}
    results = {code: [] for code in groups}
    details = {code: {} for code in groups}
    def inspect(number):
        current = argparse.Namespace(**vars(args))
        current.pr = number
        current.head = (selected or pins).get(number)
        stages = {}
        output, errors = io.StringIO(), io.StringIO()
        status = check_run(current, details=stages, output=output, errors=errors)
        return number, status, stages, output.getvalue(), errors.getvalue()

    def display(reports):
        for number, status, stages, output, errors in reports:
            sys.stdout.write(output)
            sys.stderr.write(errors)
            results[status].append(f"#{number}")
            for stage, prs in stages.items():
                details[status].setdefault(stage, []).extend(prs)

    def collect():
        if args.parallel:
            with ThreadPoolExecutor(max_workers=3) as pool:
                yield from pool.map(inspect, targets)
        else:
            yield from map(inspect, targets)

    if selected:
        # Do not print even the first result until the selection is confirmed.
        reports = list(collect())
        latest = recent_open(args.recent_open)
        if not latest or list(latest.items()) != list(selected.items()):
            print("Cannot confirm the same open PRs and heads. Check again.", file=sys.stderr)
            return 2
        display(reports)
    else:
        display(collect())
    print("Health App mobile summary" if args.both_platforms else "Health App iOS summary")
    for code, label in groups.items():
        if results[code]:
            print(label + " · " + ", ".join(results[code]))
            for stage, prs in details[code].items():
                print("  " + stage + " · " + ", ".join(prs))
    return next(code for code in groups if results[code])


def run_snapshot(args, attempt):
    describe = summarize_history if args.history else summarize
    jobs = read_jobs(args.run_id, history=args.history)
    timing_at = datetime.now(timezone.utc) if args.timings else None
    code, message = describe(jobs, args.run_id, args.head, timing_at=timing_at,
                             require_fresh=args.require_fresh)
    ios = [job for job in jobs["jobs"] if job["name"] == "iOS build and test"]
    if args.pr:
        relevant = jobs["jobs"] if args.history else ios or [
            job for job in jobs["jobs"] if job["name"] == "Validate shared contracts"
        ]
        if max(job["run_attempt"] for job in relevant) != attempt:
            raise ValueError("Current attempt missing")
    latest = max(ios, key=lambda job: job["run_attempt"], default=None)
    return jobs, latest, timing_at, code, message


def snapshot_keys(data):
    return {(job["run_attempt"], job["id"], job["name"]) for job in data["jobs"]}


def recently_unpaired(data, ios, attempt):
    if (attempt < 2 or not ios or ios["run_attempt"] != attempt or
            ios["status"] not in WAITING or ios["steps"]):
        return False
    span = job_span(ios, datetime.now(timezone.utc))
    if not span or (span[1] - span[0]).total_seconds() >= 60:
        return False
    android = [j for j in data["jobs"] if j["name"] == "Android build and test"]
    return any(j["run_attempt"] < attempt and j["conclusion"] == "success" for j in android) and not any(
        j["run_attempt"] == attempt for j in android)


def check_run(args, *, details=None, output=None, errors=None):
    def report_error(message):
        prefix = f"Health App PR #{args.pr} · " if args.pr else ""
        print(prefix + message, file=errors if errors is not None else sys.stderr)

    try:
        attempt = None
        if args.pr:
            args.run_id, args.head, attempt = resolve_pr(args.pr, args.head)
        android_code, android_message = 0, ""
        jobs, latest, timing_at, code, message = run_snapshot(args, attempt)
        if args.pr and args.history and args.both_platforms and recently_unpaired(jobs, latest, attempt):
            # GitHub can publish a retried iOS job before its Android counterpart.
            # Read a complete replacement once. Never combine jobs from different reads.
            previous = snapshot_keys(jobs)
            sleep(5)
            jobs, latest, timing_at, code, message = run_snapshot(args, attempt)
            if not previous.issubset(snapshot_keys(jobs)):
                raise ValueError("Native CI jobs changed during recheck")
        if args.both_platforms and latest:
            newest = max(job["run_attempt"] for job in jobs["jobs"])
            if latest["run_attempt"] == newest:
                android_code, android_message = android_status(
                    jobs["jobs"], args.run_id, latest, require_fresh=args.require_fresh,
                    counts=args.android_counts, history=args.history,
                    counts_head=args.head if args.android_counts_at_head else None,
                    download_note=args.android_download_note, timing_at=timing_at)
            elif not args.history:
                raise ValueError("Missing latest iOS attempt")
    except (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError, RecursionError):
        report_error("Cannot verify iOS status. Check gh access, the Native CI run and expected head.")
        return 2
    unassigned = delay_before_setup = None
    if args.generator_note:
        message += generator_note(jobs["jobs"])
    if args.runner_note:
        note, unassigned = runner_note(jobs["jobs"])
        message += note
        if timing_at and latest and (
            not args.history or latest["run_attempt"] == max(j["run_attempt"] for j in jobs["jobs"])
        ):
            delay_before_setup = capacity_delay(latest, timing_at)
            if delay_before_setup:
                message += (f"\niOS attempt {latest['run_attempt']} · GitHub posted a macOS arm64 capacity "
                            f"notice. {delay_before_setup} before setup. Cause of the wait unverified.")
    suite_head = args.head if args.cases_at_head or args.all_cases_at_head else None
    if args.prior_simulator_note:
        message += prior_simulator_note(jobs["jobs"], suite_head)
    if (args.counts and code == 1 and latest and
            (not args.history or latest["run_attempt"] == max(job["run_attempt"] for job in jobs["jobs"]))):
        message += failed_simulator_inventory(latest, suite_head)
    if args.counts and code == 0:
        # summarize_history has already verified every attempt and its newest verdict.
        try:
            source = count_source(latest, jobs["jobs"] if args.history else [], GATES)
            if (args.require_case or suite_head) and source is not latest:
                raise ValueError("Carried simulator result")
            if args.require_case or suite_head:
                counts = test_counts(source, args.require_case or (), suite_head=suite_head)
                if args.all_cases_at_head:
                    counts += f"\nFull simulator inventory verified · {suite_head}"
                elif suite_head:
                    counts += f"\nSimulator suite · {suite_head}"
            else:
                counts = test_counts(source)
            if source is not latest:
                message += (f"\nOriginal iOS attempt {source['run_attempt']} · "
                            f"https://github.com/sunveda/health-app/actions/runs/{args.run_id}/job/{source['id']}")
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
            problem = ("Cannot verify a fresh passing inventory for the required simulator case."
                       if args.require_case else "Cannot verify simulator counts. Include --history for a carried result.")
            if args.all_cases_at_head:
                problem = ("Cannot verify a fresh passing simulator suite. "
                           "Check the pinned inventory in local Git history and the latest iOS job.")
            elif suite_head:
                problem += " Check the pinned suite in local Git history and the requested cases."
            if not android_message:
                if not args.pr:
                    print(message, file=output)
                report_error(problem)
                return 2
            code, counts = 2, problem
        message += "\n" + counts
    ios_code = code
    if android_message:
        message += "\n" + android_message
        code = next(value for value in (1, 2, 3, 0) if value in (ios_code, android_code))
    if args.pr:
        try:
            if resolve_pr(args.pr, args.head) != (args.run_id, args.head, attempt):
                raise ValueError("Run changed")
        except (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError, RecursionError):
            report_error("Cannot confirm the same PR head and Native CI attempt. Check again.")
            return 2
        if details is not None:
            if args.history and args.runner_note and timing_at and ios_code != 2:
                setup = setup_reference(args.pr, latest, attempt, unassigned, timing_at)
                if setup:
                    details.setdefault("First iOS job creation to setup", []).append(setup)
            if delay_before_setup:
                reference = f"#{args.pr} (attempt {attempt}, {delay_before_setup} before setup)"
                details.setdefault("iOS macOS arm64 capacity notice", []).append(reference)
            # Keep a prior assignment problem separate from the latest test verdict.
            if unassigned:
                number = unassigned["run_attempt"]
                label = ("iOS hosted runner unavailable" if number == attempt
                         else "Earlier iOS attempt without a hosted runner")
                span = job_span(unassigned, timing_at) if timing_at else None
                delay = f", cancelled after {duration(*span)}" if span else ""
                ref = f"#{args.pr} (attempt {number}, {runner_label(unassigned)}{delay})"
                details.setdefault(label, []).append(ref)
            if ios_code == 1 and not (unassigned and unassigned["run_attempt"] == attempt):
                if latest and latest["run_attempt"] == attempt:
                    label = failure_label(latest, "iOS", GATES)
                    if latest["conclusion"] == "skipped" and any(
                            job["name"] == "Validate shared contracts" and job["run_attempt"] == attempt
                            and job["conclusion"] in UNSUCCESSFUL for job in jobs["jobs"]):
                        label = "Shared contracts unsuccessful (iOS skipped)"
                else:
                    label = "Shared contracts unsuccessful"
                details.setdefault(label, []).append(f"#{args.pr}")
            if android_code in (1, 3):
                # android_status verified one matching job before the PR recheck.
                android, = [job for job in jobs["jobs"] if job["name"] == "Android build and test"
                            and job["run_attempt"] == attempt]
                if android_code == 1:
                    label = failure_label(android, "Android", ANDROID_GATES)
                    details.setdefault(label, []).append(f"#{args.pr}")
            if ios_code == 3:
                stage = pending_stage(jobs["jobs"], attempt)
                if android_code == 3 and timing_at is None:
                    stage += " and Android"
                reference = pending_reference(args.pr, latest, attempt, timing_at)
                details.setdefault(stage, []).append(reference)
            if android_code == 3 and timing_at is not None:
                stage = ("waiting for Android to start" if android["status"] in WAITING
                         else "Android " + active_step(android["steps"], ANDROID_GATES))
                reference = pending_reference(args.pr, android, attempt, timing_at)
                details.setdefault(stage, []).append(reference)
            elif android_code == 3 and ios_code != 3:
                details.setdefault("waiting for Android", []).append(f"#{args.pr}")
        print(f"Health App PR #{args.pr}", file=output)
    print(message, file=output)
    return code


if __name__ == "__main__":
    sys.exit(main())
