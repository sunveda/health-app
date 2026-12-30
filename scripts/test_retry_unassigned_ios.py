from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import io
import subprocess
import unittest
from unittest.mock import call, patch

import retry_unassigned_ios as retry


HEAD = "c" * 40
ARGS = ["--pr", "24", "--head", HEAD]
RUN = dict(name="Native CI", id=101, run_attempt=1, status="completed", conclusion="failure",
           head_sha=HEAD, event="pull_request", head_branch="feature",
           path=".github/workflows/native-ci.yml", repository=dict(full_name=retry.REPO),
           head_repository=dict(full_name=retry.REPO))
PULL = dict(number=24, state="open", head=dict(sha=HEAD, repo=dict(full_name=retry.REPO), ref="feature"),
            base=dict(repo=dict(full_name=retry.REPO)))
JOBS = [dict(name=name, id=i, workflow_name="Native CI", run_id=101, run_attempt=1,
             head_sha=HEAD, status="completed", conclusion="success")
        for i, name in enumerate([retry.IOS, *sorted(retry.OTHERS)], 40)]
JOBS[0].update(steps=[], conclusion="cancelled", labels=["macos-15"], runner_name="", runner_id=0)
NOTE = {"annotation_level": "failure",
        "message": "The job was not acquired by Runner of type hosted even after multiple attempts"}


class Retry(unittest.TestCase):
    def run_case(self, *, apply=True, run=None, pull=None, jobs=None, annotations=None,
                 resolved=None, error=None, total=None, code=3):
        rows = JOBS if jobs is None else jobs
        payload = {"jobs": rows, "total_count": len(rows) if total is None else total}
        result = (101, HEAD, 1)
        output = io.StringIO()
        with patch.object(retry, "resolve_pr", side_effect=[result, resolved or result]), \
                patch.object(retry, "read_metadata", side_effect=[run or RUN, pull or PULL]), \
                patch.object(retry, "read_jobs", return_value=payload), \
                patch("ios_run_status.runner_annotations",
                      return_value=[NOTE] if annotations is None else annotations), \
                patch.object(retry.subprocess, "run", side_effect=error) as post, redirect_stdout(output):
            self.assertEqual(retry.main(ARGS + (["--retry"] if apply else [])), code)
        if code in (0, 1) and apply:
            self.assertEqual(post.call_args_list, [call(
                ["gh", "api", "--hostname", "github.com", "--method", "POST",
                 "repos/sunveda/health-app/actions/jobs/40/rerun"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=True)])
        else:
            post.assert_not_called()
        self.assertNotIn("private", output.getvalue())
        return output.getvalue()

    def test_pinned_dry_run_reports_each_pr_without_posting(self):
        other = "a" * 40
        targets = ["--pr", "24@" + HEAD, "--pr", "25@" + other]
        for jobs, code in [([40, None], 0), ([None, None], 3),
                           ([ValueError("private"), 41], 2), ([40, OSError("private")], 2)]:
            with self.subTest(jobs=jobs), patch.object(retry, "candidate", side_effect=jobs) as check, \
                    patch.object(retry.subprocess, "run") as post, redirect_stdout(io.StringIO()) as out:
                self.assertEqual(retry.main(targets), code)
                self.assertEqual(check.call_args_list, [call(24, HEAD), call(25, other)])
                post.assert_not_called()
                lines = out.getvalue().splitlines()
                self.assertEqual(len(lines), 2)
                for n, head, job, line in zip((24, 25), (HEAD, other), jobs, lines):
                    self.assertIn(f"#{n}", line)
                    self.assertIn(head, line)
                    self.assertNotIn("private", line)
                    if isinstance(job, int):
                        self.assertIn(f"job {job} is eligible. Dry run only.", line)
                    elif job is None:
                        self.assertIn("No confirmed", line)
                    else:
                        self.assertIn("Could not verify", line)

    def test_invalid_or_mutating_batches_rejected_before_first_read(self):
        pair = ["--pr", "24@" + HEAD, "--pr", "25@" + HEAD]
        for args in [pair + ["--retry"], pair + ["--head", HEAD], pair[:-1] + ["25"],
                     pair[:-1] + ["24@" + "a"*40], pair[:-1] + ["25@bad"],
                     ["--pr", "24"], ARGS + ["--head", HEAD], ["--pr", "24@" + HEAD, "--head", HEAD]]:
            with self.subTest(args=args), patch.object(retry, "candidate") as check, \
                    patch.object(retry.subprocess, "run") as post, redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    retry.main(args)
                self.assertEqual(error.exception.code, 2)
                check.assert_not_called()
                post.assert_not_called()

    def test_dry_run_is_default_and_only_explicit_retry_posts(self):
        self.assertIn("Dry run", self.run_case(apply=False, code=0))
        self.assertIn("accepted", self.run_case(code=0))

    def test_no_second_request_when_acceptance_is_unknown(self):
        self.assertIn("unknown", self.run_case(error=subprocess.TimeoutExpired("private", 20), code=1))

    def test_never_interrupt_an_active_run_or_rerun_a_different_workflow(self):
        for change in [dict(status="queued"), dict(status="in_progress"), dict(event="push"),
                       dict(run_attempt=2), dict(head_sha="a" * 40), dict(path="other.yml"),
                       dict(head_repository={"full_name": "owner/fork"}), dict(conclusion="success")]:
            with self.subTest(change=change):
                self.run_case(run={**RUN, **change})

    def test_intel_draft_also_requires_an_unassigned_first_attempt(self):
        ios = dict(JOBS[0], labels=["macos-15-intel"])
        jobs = [ios, *JOBS[1:]]
        self.run_case(jobs=jobs, apply=False, code=0)
        self.run_case(jobs=jobs, code=0)
        self.run_case(jobs=jobs, annotations=[])
        self.run_case(jobs=jobs, annotations=[dict(NOTE, annotation_level="notice")])
        for change in [dict(runner_id=1), dict(steps=[{}]), dict(run_attempt=2),
                       dict(labels=["macos-15-intel", "macos-15"])]:
            self.run_case(jobs=[{**ios, **change}, *JOBS[1:]])

    def test_requires_exactly_one_unassigned_job_and_successful_siblings(self):
        for change in [dict(steps=[{}]), dict(labels=["self-hosted"]), dict(runner_name="host"),
                       dict(runner_id=3), dict(status="queued"), dict(conclusion="failure"),
                       dict(run_attempt=2), dict(id=41)]:
            with self.subTest(change=change):
                self.run_case(jobs=[{**JOBS[0], **change}, *JOBS[1:]])
        self.run_case(total=4)
        self.run_case(jobs=JOBS + [JOBS[0]])
        for i in [1, 2]:
            jobs = deepcopy(JOBS)
            jobs[i]["conclusion"] = "failure"
            self.run_case(jobs=jobs)
        self.run_case(jobs=[dict(JOBS[0], head_sha="b" * 40), *JOBS[1:]], code=2)

    def test_capacity_notice_and_unverified_messages_are_insufficient(self):
        for notes in [[], [dict(NOTE, annotation_level="notice")], [dict(NOTE, message="private")]]:
            self.run_case(annotations=notes)

    def test_changed_pr_or_attempt_during_annotation_read_prevents_rerun(self):
        self.run_case(resolved=(101, HEAD, 2))
        self.run_case(resolved=(102, HEAD, 1))
        self.run_case(resolved=ValueError("private"), code=2)
        self.run_case(pull=dict(PULL, state="closed"))
        self.run_case(pull=dict(PULL, head=dict(PULL["head"], sha="d" * 40)))
        self.run_case(pull=dict(PULL, head=dict(PULL["head"], repo=dict(full_name="owner/fork"))))
