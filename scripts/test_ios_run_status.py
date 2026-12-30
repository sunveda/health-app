import io
import json
import subprocess
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from ios_run_status import ANDROID_GATES, GATES, main, pending_reference, read_jobs, summarize, summarize_history


class RunStatusTests(unittest.TestCase):
    def setUp(self):
        self.steps = [dict(name=name, status="completed", conclusion="success") for name in GATES]
        self.job = dict(name="iOS build and test", run_id=42, id=56, run_attempt=2,
                        workflow_name="Native CI", labels=["macos-15-intel"], head_sha="a" * 40,
                        status="completed", conclusion="success", steps=self.steps)
        self.data = dict(total_count=2, jobs=[dict(name="Android build and test"), self.job])

    @staticmethod
    def passed_log(required=None):
        from ios_run_status import required_simulator_cases
        required = required if required is not None else required_simulator_cases()
        unit = sum(bundle == b"HealthAppTests" for bundle, _ in required)
        return RunStatusTests.log(
            f"iOS simulator tests: {len(required)} passed, 0 failed, 0 skipped.".encode(),
            b"Verified the selected iOS simulator and test configuration.",
            f"HealthAppTests: {unit} passed.".encode(),
            f"HealthAppUITests: {len(required)-unit} passed.".encode(),
            *(bundle + b" / " + name + b": passed." for bundle, name in required),
            b"private diagnostic", second=5)

    @patch("ios_run_status.job_log")
    def test_require_case_verifies_unit_and_ui_in_one_inventory_read(self, log):
        from ios_run_status import required_simulator_cases
        log.return_value = self.passed_log()
        for index in (0, -1):
            case = required_simulator_cases()[index][1].decode()
            out = self.both([self.timed(self.job), self.mobile()], "--require-case", case, "--counts")
            self.assertIn("Required simulator case passed · " + case, out)
            log.assert_called_once_with(56)
            log.reset_mock()

    @patch("ios_run_status.job_log")
    def test_multiple_regressions_share_one_verified_inventory_in_requested_order(self, log):
        from ios_run_status import required_simulator_cases
        cases = required_simulator_cases()
        names = [cases[i][1].decode() for i in (-1, 0, 1)]
        args = [arg for name in names for arg in ("--require-case", name)]
        log.return_value = self.passed_log()
        out = self.both([self.timed(self.job), self.mobile()], *args)
        self.assertEqual([line for line in out.splitlines() if line.startswith("Required simulator case passed")],
                         ["Required simulator case passed · " + name for name in names])
        log.assert_called_once_with(56)
        log.return_value = log.return_value.replace(names[-1].encode(), b"unverified")
        out = self.both([self.timed(self.job), self.mobile()], *args, code=2)
        self.assertNotIn("Required simulator case passed", out)
        self.assertNotIn("unverified", out)

    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.required_simulator_cases")
    def test_ambiguous_case_across_bundles_never_triggers_a_lookup(self, required, read):
        required.return_value = [(b"HealthAppTests", b"Shared/testExample()"),
                                 (b"HealthAppUITests", b"Shared/testExample()")]
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["42", "--require-case", "Shared/testExample()"])
        read.assert_not_called()

    @patch("ios_run_status.job_log")
    def test_require_case_rejects_incomplete_or_mixed_suites_even_with_passing_totals(self, log):
        from ios_run_status import required_simulator_cases
        good = self.passed_log()
        case = required_simulator_cases()[0][1]
        for bad in (good.replace(case, b"private"), good.replace(b": passed.", b": did not pass.", 1),
                    good.replace(b"Verified", b"Missing"), good + self.log(b"Simulator test tree contains a failure.", second=5),
                    good + self.log(b"HealthAppTests / " + case + b": passed.", second=5),
                    good.replace(b"05.1234567Z HealthAppTests / ", b"07.1234567Z HealthAppTests / ", 1)):
            log.return_value = bad
            out = self.both([self.timed(self.job), self.mobile()], "--require-case", case.decode(), code=2)
            self.assertNotIn("Required simulator case passed", out)
            self.assertIn("Cannot verify a fresh passing inventory", out)

    @patch("ios_run_status.job_log")
    def test_require_case_never_confirms_carried_pending_or_failed_tests(self, log):
        from ios_run_status import required_simulator_cases
        flags = ["--require-case", required_simulator_cases()[-1][1].decode()]
        original = dict(self.timed(self.job), id=50, run_attempt=1, started_at="2026-01-01T00:00:01Z")
        retry = dict(original, id=56, run_attempt=2, created_at="2026-01-01T00:01:00Z")
        self.both([retry, self.mobile(), original], "--history", *flags, code=2)
        self.both([dict(self.job, status="queued", conclusion=None, steps=[]), self.mobile()], *flags, code=3)
        log.assert_not_called()
        log.return_value = self.failed_log()
        out = self.both([self.failed_execution(), self.mobile()], *flags, code=1)
        self.assertIn("Required cases without a pass", out)
        self.assertNotIn("Required simulator case passed", out)

    @patch("ios_run_status.read_jobs")
    def test_require_case_rejects_unrecognized_and_repeated_cases_before_lookup(self, read):
        from ios_run_status import required_simulator_cases
        flag = ["--require-case", required_simulator_cases()[0][1].decode()]
        for args in (["--require-case", "private"], flag + flag, flag + ["--require-case", "private"]):
            err = io.StringIO()
            with redirect_stderr(err), self.assertRaises(SystemExit):
                main(["42", *args])
            self.assertNotIn("private", err.getvalue())
        read.assert_not_called()

    @patch("ios_run_status.check_run")
    @patch("ios_run_status.recent_open")
    def test_cases_at_head_needs_explicit_pr_pins_and_cases(self, recent, check):
        from ios_run_status import required_simulator_cases
        case = ["--require-case", required_simulator_cases()[0][1].decode()]
        for flags in (["--pr", "2", *case], ["--pr", "2@" + "a"*40],
                      ["42", "--head", "a"*40, *case], ["--recent-open", "2", *case],
                      ["--pr", "2@" + "a"*40, "--pr", "3", *case]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(["--cases-at-head", *flags])
        recent.assert_not_called()
        check.assert_not_called()

    @patch("ios_run_status.check_run")
    @patch("ios_run_status.recent_open")
    def test_all_cases_require_explicit_distinct_pins_without_named_cases(self, recent, check):
        from ios_run_status import required_simulator_cases
        pin = "2@" + "a"*40
        for args in (["--recent-open", "2"], ["42", "--head", "a"*40], ["--pr", "2"],
                     ["--pr", pin, "--pr", "3"], ["--pr", pin, "--pr", pin],
                     ["--pr", pin, "--require-case", required_simulator_cases()[0][1].decode()]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(["--all-cases-at-head", *args])
        check.assert_not_called()
        recent.assert_not_called()

    @patch("ios_run_status.resolve_pr", return_value=(42, "a"*40, 2))
    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.job_log")
    @patch("ios_run_status.subprocess.run")
    def test_full_inventory_needs_matching_fresh_names_even_with_green_totals(self, git, log, read, resolve):
        from ios_run_status import required_simulator_cases
        git.return_value.stdout = Path(__file__).with_name("verify_ios_results.sh").read_bytes()
        args = ["--pr", "42", "--head", "a"*40, "--history", "--all-cases-at-head"]
        job = dict(self.timed(self.job), head_sha="a"*40)
        read.return_value = dict(total_count=1, jobs=[job])
        good = self.passed_log()
        first = required_simulator_cases()[0][1]
        for invalid in (good.replace(first, b"private"), good.replace(b"Verified", b"Missing")):
            log.return_value = invalid
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(out):
                self.assertEqual(main(args), 2)
            self.assertIn("Cannot verify a fresh passing simulator suite", out.getvalue())
            self.assertNotIn("private", out.getvalue())
            self.assertNotIn("Full simulator inventory verified", out.getvalue())
        log.reset_mock()
        original = dict(job, id=50, run_attempt=1, started_at="2026-01-01T00:00:01Z")
        carried = dict(original, id=56, run_attempt=2, created_at="2026-01-01T00:01:00Z")
        for jobs, status in (([carried, original], 2),
                             ([dict(job, status="queued", conclusion=None, steps=[])], 3)):
            read.return_value = dict(total_count=len(jobs), jobs=jobs)
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(out):
                self.assertEqual(main(args), status, out.getvalue())
            self.assertNotIn("Full simulator inventory verified", out.getvalue())
        log.assert_not_called()

    @patch("ios_run_status.subprocess.run")
    def test_pinned_suite_reads_an_exact_local_blob_and_rejects_malformed_cases(self, git):
        from ios_run_status import required_simulator_cases
        head = "a"*40
        script = Path(__file__).with_name("verify_ios_results.sh").read_bytes()
        git.return_value.stdout = script
        self.assertEqual(required_simulator_cases(head), required_simulator_cases())
        command, = git.call_args.args
        self.assertIn("--no-lazy-fetch", command)
        self.assertIn("--no-replace-objects", command)
        self.assertEqual(command[-3:], ["cat-file", "blob", head + ":scripts/verify_ios_results.sh"])
        for bad in (script + b"echo private\n", script.replace(b"--require-ui", b"# --require-ui", 1),
                    script.replace(b"Tests/test", b"Private/test", 1),
                    script.replace(b" \\\n    --require-unit", b"\n    --require-unit", 1),
                    script + script):
            git.return_value.stdout = bad
            with self.assertRaises(ValueError):
                required_simulator_cases(head)
        git.reset_mock()
        with self.assertRaises(ValueError):
            required_simulator_cases("HEAD")
        git.assert_not_called()

    @patch("ios_run_status.resolve_pr")
    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.job_log")
    @patch("ios_run_status.subprocess.run")
    def test_pinned_cases_compare_complete_different_suites_and_reject_missing_cases(self, git, log, read, resolve):
        from ios_run_status import required_simulator_cases
        cases = required_simulator_cases()
        script = Path(__file__).with_name("verify_ios_results.sh").read_bytes()
        old = b"".join(line for line in script.splitlines(keepends=True) if cases[-1][1] not in line)
        old = old.rstrip(b" \\\n") + b"\n"
        resolve.side_effect = lambda n, sha: (n, sha, 2)
        read.side_effect = lambda n, **kw: dict(total_count=1, jobs=[
            dict(self.timed(self.job), run_id=n, id=n, head_sha=("a" if n == 42 else "b")*40)])
        logs = {42: self.passed_log(cases[:-1]), 43: self.passed_log()}
        log.side_effect = logs.get
        git.side_effect = lambda cmd, **kw: subprocess.CompletedProcess(
            cmd, 0, stdout=old if cmd[-1].startswith("a"*40) else script)
        pins = ["--pr", "42@" + "a"*40, "--pr", "43@" + "b"*40, "--parallel"]
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(main([*pins, "--all-cases-at-head"]), 0)
        self.assertIn("Passed · #42, #43", out.getvalue())
        for sha in ("a"*40, "b"*40):
            self.assertIn("Full simulator inventory verified · " + sha, out.getvalue())
        self.assertNotIn("Required simulator case passed", out.getvalue())
        self.assertEqual(log.call_count, 2)
        for case, code in ((cases[0], 0), (cases[-1], 2)):
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
                self.assertEqual(main([*pins, "--cases-at-head", "--require-case", case[1].decode()]), code)
            self.assertIn("Passed · #42, #43" if not code else "Unverified · #42", out.getvalue())
            self.assertEqual(out.getvalue().count("Required simulator case passed"), 2 if not code else 1)
        single = ["--pr", "42", "--head", "a"*40, "--require-case", cases[0][1].decode()]
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(single), 2)
        logs[42] = logs[43]
        for error in (None, subprocess.CalledProcessError(1, ["git"], stderr=b"private")):
            if error:
                git.side_effect = error
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(main([*single, "--cases-at-head"]), 2)
            self.assertIn("local Git history", err.getvalue())
            self.assertNotIn("private", err.getvalue())

    def failed_execution(self):
        job = self.timed(self.job)
        job.update(conclusion="failure")
        for step in job["steps"][3:5]:
            step.update(conclusion="failure")
        for step in job["steps"][5:]:
            step.update(conclusion="skipped")
        return job

    @staticmethod
    def failed_log():
        from ios_run_status import required_simulator_cases
        required = required_simulator_cases()
        unit = sum(b == b"HealthAppTests" for b, _ in required)
        lines = [f"iOS simulator tests: {len(required)-1} passed, 1 failed, 0 skipped.".encode(),
                 b"Verified the selected iOS simulator and test configuration.",
                 f"HealthAppTests: {unit} passed.".encode(),
                 f"HealthAppUITests: {len(required)-unit-1} passed.".encode()]
        for bundle, name in required:
            result = b"did not pass." if name == required[-1][1] else b"passed."
            lines.append(bundle + b" / " + name + b": " + result)
        lines += [b"Simulator test tree contains a failure.", b"private stack trace"]
        return b"".join(b"2026-01-01T00:00:05.100Z " + line + b"\n" for line in lines)

    @staticmethod
    def startup_log():
        from ios_run_status import required_simulator_cases
        required = required_simulator_cases()
        unit = sum(bundle == b"HealthAppTests" for bundle, _ in required)
        return RunStatusTests.log(
            f"iOS simulator tests: {unit} passed, 1 failed, 0 skipped.".encode(),
            b"XCTest UI runner timed out loading Accessibility during startup.",
            b"Verified the selected iOS simulator and test configuration.",
            f"HealthAppTests: {unit} passed.".encode(),
            b"HealthAppUITests: 0 passed.",
            *(bundle + b" / " + name + (b": passed." if bundle == b"HealthAppTests"
                                        else b": did not pass.") for bundle, name in required),
            b"private stack trace", b"Simulator test tree contains a failure.", second=5)

    @patch("ios_run_status.job_log")
    def test_ui_runner_startup_timeout_keeps_failure_without_naming_ui_assertions(self, log):
        log.return_value = self.startup_log()
        out = self.both([self.failed_execution(), self.mobile()], "--counts", code=1)
        log.assert_called_once_with(56)
        self.assertIn("iOS failure · simulator tests, test inventory.", out)
        self.assertIn("XCTest timed out loading Accessibility during UI runner startup.", out)
        self.assertIn("Could not verify the failed simulator inventory.", out)
        self.assertNotIn("Required cases without", out)
        self.assertNotIn("Failed simulator run", out)

    @patch("ios_run_status.job_log")
    def test_older_ax_timeout_requires_exact_execution_and_matching_failed_inventory(self, log):
        reported = b"\tHealthAppUITests-Runner (13370) encountered an error (" \
                   b"The test runner failed to initialize for UI testing. " \
                   b"(Underlying Error: Timed out waiting for AX loaded notification))"
        started, ended = b"Testing failed:", b"** TEST EXECUTE FAILED **"
        block = self.log(started, reported, ended, second=4)
        complete = self.startup_log()
        entries = complete.splitlines(keepends=True)
        prior = b"".join(entries[:1] + entries[2:])
        log.return_value = block + prior
        out = self.both([self.failed_execution(), self.mobile()], "--counts", code=1)
        self.assertIn("XCTest timed out loading Accessibility during UI runner startup.", out)
        self.assertIn("Could not verify the failed simulator inventory.", out)
        self.assertNotIn("13370", out)
        self.assertNotIn("AX loaded", out)
        self.assertNotIn("Required cases without", out)

        for altered in (
            block.replace(b":04.", b":03.") + prior,
            block + block + prior, self.log(reported, second=4) + prior,
            self.log(ended, reported, started, second=4) + prior,
            block.replace(b"13370", b"private") + prior,
            block.replace(reported, reported + b" private") + prior,
            block + prior.replace(b"1 failed", b"2 failed"),
            block + prior.replace(b": did not pass.", b": passed.", 1),
            block + prior.replace(b"0 skipped", b"1 skipped"),
            block + prior.replace(b"Verified", b"Missing"),
            block + complete.replace(b"startup.", b"startup. private"),
        ):
            log.return_value = altered
            out = self.both([self.failed_execution(), self.mobile()], "--counts", code=1)
            self.assertNotIn("Accessibility", out)
            self.assertIn("Could not verify the failed simulator inventory.", out)

    @patch("ios_run_status.job_log")
    def test_startup_diagnostic_requires_one_exact_marker_and_the_full_expected_suite(self, log):
        data = self.startup_log()
        marker = data.splitlines(keepends=True)[1]
        for altered in (data.replace(marker, b""), data.replace(marker, marker * 2),
                        data.replace(marker, marker.replace(b":05.", b":04.")),
                        data.replace(b"startup.", b"startup. private"),
                        data.replace(b"1 failed", b"2 failed"), data.replace(b"0 skipped", b"1 skipped"),
                        data.replace(b"Verified", b"Missing"), data.replace(b"HealthAppTests /", b"Other /", 1),
                        data.replace(b": did not pass.", b": passed.", 1),
                        data.replace(b"HealthAppUITests: 0", b"HealthAppUITests: 1"),
                        data.replace(b"Simulator test tree", b"Other")):
            log.return_value = altered
            out = self.both([self.failed_execution(), self.mobile()], "--counts", code=1)
            self.assertNotIn("Accessibility", out)
            self.assertIn("Could not verify the failed simulator inventory.", out)

    @patch("ios_run_status.job_log")
    def test_failed_inventory_preserves_failure_and_prints_only_required_names(self, log):
        from ios_run_status import required_simulator_cases
        job = self.failed_execution()
        log.return_value = self.failed_log()
        self.both([job, self.mobile()], code=1)
        log.assert_not_called()
        out = self.both([job, self.mobile()], "--counts", code=1)
        log.assert_called_once_with(job["id"])
        self.assertIn("Failed simulator run · ", out)
        self.assertIn("Required cases without a pass · " + required_simulator_cases()[-1][1].decode(), out)
        self.assertIn("iOS failure · simulator tests, test inventory.", out)
        self.assertIn("Android attempt 2 · passed", out)

    @patch("ios_run_status.job_log")
    def test_failed_inventory_rejects_mixed_incomplete_or_untrusted_cases(self, log):
        data = self.failed_log()
        for bad in (data + data, data.replace(b"1 failed", b"2 failed"), data.replace(b"0 skipped", b"1 skipped"),
                    data.replace(b"00:00:05", b"00:00:04", 1), data.replace(b"did not pass", b"passed"),
                    data.replace(b"HealthAppTests: ", b"HealthAppTests: 9"),
                    data.replace(b"Tests / ", b"Tests / private", 1), data.replace(b"Verified", b"Missing"),
                    data.replace(b"Simulator test tree", b"Other")):
            log.return_value = bad
            out = self.both([self.failed_execution(), self.mobile()], "--counts", code=1)
            self.assertIn("Could not verify the failed simulator inventory.", out)
            self.assertNotIn("Required cases without", out)
        log.side_effect = subprocess.TimeoutExpired("private", 30)
        out = self.both([self.failed_execution(), self.mobile()], "--counts", code=1)
        self.assertIn("Could not verify the failed simulator inventory.", out)

    @patch("ios_run_status.job_log")
    def test_failed_inventory_skips_stale_or_unrelated_jobs_before_reading_logs(self, log):
        job = self.failed_execution()
        job["created_at"] = job["completed_at"]
        self.both([job, self.mobile()], "--counts", code=1)
        job = self.failed_execution()
        job["steps"][3]["conclusion"] = "success"
        self.both([job, self.mobile()], "--counts", code=1)
        job = self.failed_execution()
        job["steps"][2].update(completed_at=job["completed_at"])
        self.both([job, self.mobile()], "--counts", code=1)
        log.assert_not_called()

    def paired_retry(self, second, code, *, age=4, first_android=(), head=None):
        created = (datetime.now(timezone.utc) - timedelta(seconds=age)).strftime("%Y-%m-%dT%H:%M:%SZ")
        current = dict(self.job, status="queued", steps=[], conclusion=None, created_at=created)
        previous = dict(self.mobile(), id=12, run_attempt=1)
        old = dict(current, id=11, run_attempt=1, status="completed", conclusion="cancelled")
        before = [old, previous, current, *first_android]
        after = second([old, previous, current])
        def data(rows):
            return dict(total_count=len(rows), jobs=rows)
        out = io.StringIO()
        resolved = (42, "a" * 40, 2)
        with patch("ios_run_status.resolve_pr", side_effect=[resolved, head or resolved]), \
                patch("ios_run_status.read_jobs", side_effect=[data(before), data(after)]) as read, \
                patch("ios_run_status.sleep") as wait, redirect_stdout(out), redirect_stderr(out):
            self.assertEqual(main(["--pr", "1", "--history", "--both-platforms"]), code, out.getvalue())
        if read.call_count == 2:
            wait.assert_called_once_with(5)
        else:
            wait.assert_not_called()
        return read.call_count, out.getvalue()

    def test_recent_retry_can_pick_up_android_from_one_new_complete_snapshot(self):
        count, text = self.paired_retry(lambda jobs: jobs + [self.mobile()], 3)
        self.assertEqual(count, 2)
        self.assertIn('Android attempt 2 · passed', text)
        self.assertIn('Waiting for the iOS job to start', text)

    def test_refresh_does_not_merge_attempts_or_accept_a_replaced_ios_job(self):
        for change in [
            lambda jobs: jobs,
            lambda jobs: [*jobs, self.mobile(), self.mobile()],
            lambda jobs: [*jobs[:2], dict(jobs[2], id=99), self.mobile()],
            lambda jobs: [jobs[2], self.mobile()],
            lambda jobs: [*jobs, dict(self.mobile(), head_sha="b" * 40)],
        ]:
            count, text = self.paired_retry(change, 2)
            self.assertEqual(count, 2)
            self.assertNotIn("Android attempt 2 · passed", text)
        count, text = self.paired_retry(lambda jobs: jobs + [self.mobile()], 2, head=(42, "a" * 40, 3))
        self.assertEqual(count, 2)
        self.assertNotIn("Android attempt 2 · passed", text)

    def test_both_verdicts_and_wait_state_come_from_the_replacement_read(self):
        def finished(jobs):
            return [*jobs[:2], self.job, self.mobile()]
        count, text = self.paired_retry(finished, 0)
        self.assertEqual(count, 2)
        self.assertNotIn("Waiting for the iOS job", text)
        self.assertIn("Passed simulator tests", text)
        count, text = self.paired_retry(lambda jobs: jobs + [dict(self.mobile(), conclusion="failure")], 1)
        self.assertEqual(count, 2)
        self.assertIn("Android attempt 2 · failure", text)

    def test_old_or_already_paired_attempt_does_not_wait(self):
        self.assertEqual(self.paired_retry(lambda jobs: jobs, 2, age=120)[0], 1)
        self.assertEqual(self.paired_retry(lambda jobs: jobs, 3, first_android=[self.mobile()])[0], 1)
        self.assertEqual(self.paired_retry(lambda jobs: jobs, 2, first_android=[
            self.mobile(), dict(self.mobile(), id=123)])[0], 1)

    def generator_failure(self, **changes):
        job = self.timed(dict(self.job, conclusion="failure"))
        job["started_at"] = job["created_at"]
        job["steps"][0]["conclusion"] = "failure"
        for step in job["steps"][1:]:
            step["conclusion"] = "skipped"
        return dict(job, **changes)

    @patch("ios_run_status.job_log")
    def test_generator_timeout_needs_both_signals_in_the_failed_step(self, log):
        flag = "--generator-note"
        timeout = b"curl: (28) Connection timed out after 15001 milliseconds"
        exit_line = b"##[error]Process completed with exit code 28."
        jobs = [self.generator_failure(), self.mobile()]
        self.both(jobs, code=1)
        self.both([self.job, self.mobile()], flag)
        log.assert_not_called()
        log.return_value = self.log(timeout, b"private", timeout, exit_line, second=2)
        self.assertIn("iOS attempt 2 · XcodeGen connection timeout", self.both(jobs, flag, code=1))
        log.assert_called_once_with(56)
        for lines in [(timeout,), (exit_line,), (exit_line, timeout), (timeout + b" private", exit_line),
                      (timeout, exit_line, exit_line), (timeout, exit_line.replace(b"28", b"22"))]:
            log.return_value = self.log(*lines, second=1)
            self.assertNotIn("XcodeGen connection timeout", self.both(jobs, flag, code=1))
        log.return_value = self.log(timeout, exit_line, second=3)
        self.assertNotIn("XcodeGen connection timeout", self.both(jobs, flag, code=1))

    @patch("ios_run_status.job_log")
    def test_generator_history_keeps_new_verdict_and_redacts_missing_logs(self, log):
        earlier = self.generator_failure(run_attempt=1, id=17)
        jobs = [earlier, self.job, self.mobile()]
        log.return_value = self.log(b"curl: (28) Connection timed out after 15000 milliseconds",
                                    b"##[error]Process completed with exit code 28.", second=1)
        flags = ("--generator-note", "--history")
        self.assertIn("iOS attempt 1 · XcodeGen connection timeout", self.both(jobs, *flags))
        log.assert_called_once_with(17)
        log.side_effect = OSError("private")
        self.assertIn("Could not verify XcodeGen", self.both(jobs, *flags))
        log.reset_mock()
        earlier["started_at"] = earlier["completed_at"]
        self.assertIn("Could not verify XcodeGen", self.both(jobs, *flags))
        log.assert_not_called()

    @patch("ios_run_status.job_log")
    def test_prior_simulator_note_keeps_retry_status_and_separates_old_evidence(self, log):
        old = dict(self.failed_execution(), run_attempt=1, id=17)
        log.return_value = self.startup_log()
        for job, code in [(self.job, 0), (dict(self.job, status="queued", conclusion=None, steps=[]), 3)]:
            log.reset_mock()
            out = self.both([job, old, self.mobile()], "--history", "--prior-simulator-note", code=code)
            self.assertIn("Earlier iOS attempt 1 · XCTest timed out loading Accessibility", out)
            self.assertIn("Earlier iOS attempt 1 · Could not verify the failed simulator inventory.", out)
            self.assertNotIn("Required cases without a pass", out)
            log.assert_called_once_with(17)

    @patch("ios_run_status.job_log")
    def test_prior_simulator_note_uses_last_failed_suite_across_a_cancelled_attempt(self, log):
        jobs = [
            dict(self.failed_execution(), run_attempt=1, id=16),
            dict(self.failed_execution(), run_attempt=2, id=17),
            dict(self.job, run_attempt=3, id=18, conclusion="cancelled", steps=[]),
            dict(self.job, run_attempt=4), dict(self.mobile(), run_attempt=4),
        ]
        log.return_value = self.failed_log()
        out = self.both(jobs, "--history", "--prior-simulator-note")
        log.assert_called_once_with(17)
        self.assertIn("Earlier iOS attempt 2 · Failed simulator run", out)
        self.assertIn("Earlier iOS attempt 2 · Required cases without a pass", out)
        self.assertNotIn("Earlier iOS attempt 1", out)
        log.side_effect = OSError("private")
        out = self.both(jobs, "--history", "--prior-simulator-note")
        self.assertIn("Earlier iOS attempt 2 · Could not verify", out)
        self.assertNotIn("Earlier iOS attempt 1", out)

    @patch("ios_run_status.job_log")
    def test_prior_simulator_reads_require_opt_in_and_never_relabel_current_failure(self, log):
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            main(["42", "--prior-simulator-note"])
        old = dict(self.failed_execution(), run_attempt=1, id=17)
        self.both([old, self.job, self.mobile()], "--history")
        self.both([self.failed_execution(), self.mobile()], "--history", "--prior-simulator-note", code=1)
        log.assert_not_called()
        log.return_value = self.failed_log()
        out = self.both([self.failed_execution(), self.mobile()], "--history", "--counts",
                        "--prior-simulator-note", code=1)
        self.assertNotIn("Earlier iOS attempt", out)
        log.assert_called_once_with(56)

    def mobile(self):
        steps = [dict(name=name, status="completed", conclusion="success") for name in ANDROID_GATES]
        return dict(self.job, id=57, name="Android build and test", steps=steps)

    def both(self, jobs, *args, code=0):
        out = io.StringIO()
        with patch("ios_run_status.read_jobs", return_value=dict(total_count=len(jobs), jobs=jobs)), \
                redirect_stdout(out), redirect_stderr(out):
            self.assertEqual(main(["42", "--both-platforms", *args]), code, out.getvalue())
        self.assertNotIn("private", out.getvalue())
        return out.getvalue()

    @staticmethod
    def timed(job):
        def stamp(second):
            return f"2026-01-01T00:00:{second:02d}Z"
        steps = [dict(step, started_at=stamp(i), completed_at=stamp(i+1))
                 for i, step in enumerate(job["steps"], 1)]
        return dict(job, steps=steps, created_at=stamp(0), completed_at=stamp(10))

    @patch("ios_run_status.resolve_pr", return_value=(42, "a" * 40, 2))
    @patch("ios_run_status.read_jobs")
    def test_post_steps_keep_both_platforms_pending_until_job_completion(self, read, resolve):
        def closing(job, name):
            step = dict(name=name, status="in_progress", conclusion=None)
            return dict(job, status="in_progress", conclusion=None, steps=job["steps"] + [step])

        ios = closing(self.job, "Complete job")
        android = closing(self.mobile(), "Post Set up Gradle")
        read.return_value = dict(total_count=2, jobs=[ios, android])
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--pr", "1", "--pr", "2", "--both-platforms", "--timings"]), 3)
        self.assertEqual(out.getvalue().split("Health App mobile summary\n")[-1].splitlines(), [
            "In progress · #1, #2",
            "  iOS job finalization · #1, #2",
            "  Android job finalization · #1, #2",
        ])
        for name in ("Post Check out repository", "Post Set up Java", "Complete job"):
            result = self.both([closing(self.job, "Post Check out repository"),
                                closing(self.mobile(), name)], code=3)
            self.assertEqual(result.count("job finalization"), 2)

    def test_cleanup_times_use_the_active_step_and_leave_both_platforms_pending(self):
        now = datetime(2026, 1, 1, 0, 1, 16, tzinfo=timezone.utc)
        for job, step, runner in (
            (self.job, "Complete job", ", macos-15-intel"),
            (self.mobile(), "Post Set up Gradle", ""),
        ):
            active = dict(name=step, status="in_progress", started_at="2026-01-01T00:00:09Z")
            running = dict(self.timed(job), status="in_progress", completed_at=None, conclusion=None)
            steps = running["steps"]
            running["steps"] = steps + [active]
            self.assertEqual(pending_reference(17, running, 2, now),
                             f"#17 (attempt 2{runner}, stage elapsed 1m 07s)")
            for invalid in (steps[1:] + [active], steps + [active, active],
                            steps + [dict(active, started_at="2026-01-01T00:00:05Z")],
                            steps + [dict(active, name="private action")],
                            [dict(steps[0], conclusion="failure"), *steps[1:], active]):
                self.assertEqual(pending_reference(17, dict(running, steps=invalid), 2, now), "#17")

    def test_conflicting_cleanup_steps_do_not_create_elapsed_times(self):
        active = dict(name="Complete job", status="in_progress", started_at="2026-01-01T00:00:09Z")
        job = self.timed(self.job)
        steps = job["steps"]
        for extra in ([active, dict(active, name="Post Check out repository")],
                      [dict(active, started_at=None)], [dict(active, conclusion="failure")]):
            running = dict(job, steps=steps+extra, status="in_progress", conclusion=None, completed_at=None)
            report = self.both([running, self.mobile()], "--timings", code=3)
            self.assertNotIn("job completion ·", report)
            self.assertNotIn("checkout cleanup ·", report)

    def test_cleanup_times_show_only_known_steps_after_successful_platform_gates(self):
        def finished(job, name):
            return self.timed(dict(job, steps=job["steps"] + [
                dict(name=name, status="completed", conclusion="success")]))

        ios = finished(self.job, "Complete job")
        android = finished(self.mobile(), "Post Set up Java")
        report = self.both([ios, android], "--timings")
        self.assertIn("job completion · 0m 01s", report)
        self.assertIn("Java cleanup · 0m 01s", report)
        self.assertNotIn("cleanup ·", self.both([ios, android]))
        self.assertNotIn("Java cleanup", self.both([finished(self.job, "Post Set up Java"),
                                                   self.mobile()], "--timings"))
        for step in (dict(ios["steps"][-1], started_at="2026-01-01T00:00:02Z"),
                     dict(ios["steps"][-1], completed_at="2026-01-01T00:00:12Z")):
            bad = dict(ios, steps=ios["steps"][:-1]+[step])
            self.assertNotIn("job completion", self.both([bad, android], "--timings"))

    def test_uncertain_post_steps_do_not_imply_all_required_gates_passed(self):
        step = dict(name="Complete job", status="in_progress", conclusion=None)
        for steps in (self.steps[1:] + [step], self.steps + [step, self.steps[0]],
                      [dict(self.steps[0], conclusion="failure")] + self.steps[1:] + [step],
                      self.steps + [step, dict(step, status="completed", conclusion="success")],
                      self.steps + [step, dict(step, name="private")],
                      self.steps + [dict(step, name="Post Set up Java")],
                      self.steps + [dict(step, name="Post private")],
                      self.steps + [dict(step, completed_at="private")],
                      self.steps + [dict(step, conclusion="failure")]):
            job = dict(self.job, status="in_progress", conclusion=None, steps=steps)
            self.assertIn("setup or cleanup", self.both([job, self.mobile()], code=3))

    def test_retry_warns_on_carried_results_and_can_require_both_platforms_to_run_again(self):
        ios, android = self.timed(self.job), self.timed(self.mobile())
        fresh = "--require-fresh"
        self.assertEqual(self.both([ios, android], fresh).count("Verified fresh execution"), 2)
        for carried, other in ((ios, android), (android, ios)):
            jobs = [dict(carried, created_at="2026-01-01T00:01:00Z"), other]
            self.assertIn("predates", self.both(jobs))
            self.assertIn("predates", self.both(jobs, fresh, code=2))
            self.both([jobs[0], dict(other, conclusion="failure")], fresh, code=1)

    def test_strict_stage_times_require_covered_ordered_intervals_on_each_platform(self):
        for job, other in ((self.job, self.mobile()), (self.mobile(), self.job)):
            current, valid = self.timed(job), self.timed(other)
            for change in (dict(started_at=None), dict(started_at="private"),
                           dict(started_at=current["created_at"]),
                           dict(completed_at=current["created_at"]),
                           dict(completed_at="2026-01-01T00:01:00Z")):
                steps = current["steps"].copy()
                steps[1] = dict(steps[1], **change)
                jobs = [dict(current, steps=steps), valid]
                self.both(jobs)
                self.assertIn("Cannot verify fresh", self.both(jobs, "--require-fresh", code=2))
            self.both([valid, dict(current, completed_at="2999-01-01T00:00:00Z")], "--require-fresh", code=2)
            self.both([valid, dict(job, status="queued", conclusion=None, steps=[])], "--require-fresh", code=3)

    @patch("ios_run_status.test_counts")
    @patch("ios_run_status.read_jobs")
    def test_freshness_checks_only_requested_platforms_and_never_reads_carried_ios_logs(self, read, counts):
        ios = self.timed(self.job)
        old = dict(ios, id=51, run_attempt=1)
        carried = dict(ios, created_at="2026-01-01T00:02:00Z")
        with redirect_stdout(io.StringIO()):
            read.return_value = dict(total_count=3, jobs=[carried, old, self.mobile()])
            self.assertEqual(main(["42", "--history", "--require-fresh", "--counts"]), 2)
            counts.assert_not_called()
            read.return_value = dict(total_count=3, jobs=[ios, dict(old, created_at=None), self.mobile()])
            self.assertEqual(main(["42", "--history", "--require-fresh"]), 0)

    @patch("ios_run_status.resolve_pr", return_value=(42, "a" * 40, 2))
    @patch("ios_run_status.read_jobs")
    def test_joint_waits_use_independent_platform_clocks_and_one_verdict(self, read, resolve):
        ios = dict(self.job, status="queued", conclusion=None, steps=[], created_at="2026-12-28T00:00:00Z")
        step = dict(name="Build and test Android app", status="in_progress", started_at="2026-12-28T00:03:00Z")
        android = dict(self.mobile(), labels=["private"], status="in_progress", conclusion=None,
                       steps=[step], created_at="2026-12-28T00:02:00Z")
        old = dict(android, run_attempt=1, id=10, status="queued", steps=[])
        first = dict(self.job, run_attempt=1, id=11, conclusion="cancelled", steps=[])
        read.side_effect = [
            dict(total_count=4, jobs=[first, old, ios, android]),
            dict(total_count=4, jobs=[first, old, dict(self.job, conclusion="failure"),
                                      dict(android, status="queued", steps=[])]),
        ]
        with patch("ios_run_status.datetime", wraps=datetime) as clock, redirect_stdout(io.StringIO()) as out:
            clock.now.return_value = datetime(2026, 12, 28, 0, 4, 9, tzinfo=timezone.utc)
            self.assertEqual(main(["--pr","1","--pr","2","--both-platforms","--timings","--history"]),1)
        self.assertEqual(out.getvalue().split("Health App mobile summary\n")[-1].splitlines(), [
            "Failed · #2",
            "  iOS failure · #2",
            "  waiting for Android to start · #2 (attempt 2, age 2m 09s)",
            "In progress · #1",
            "  waiting for iOS to start · #1 (attempt 2, macos-15-intel, age 4m 09s)",
            "  Android build and tests · #1 (attempt 2, stage elapsed 1m 09s)",
        ])
        self.assertNotIn("private", out.getvalue())
        self.assertEqual(read.call_count, 2)
        self.assertEqual(resolve.call_count, 4)

    def test_android_wait_does_not_borrow_ios_gates_or_ambiguous_times(self):
        now = datetime(2026, 12, 28, 0, 4, 9, tzinfo=timezone.utc)
        step = dict(name="Stage Robolectric test images", status="in_progress", started_at="2026-12-28T00:03:00Z")
        job = dict(self.mobile(), status="in_progress", conclusion=None, created_at="2026-12-28T00:02:00Z")
        for steps in [[dict(step, name="Run iOS simulator tests")], [step, step],
                      [dict(step, started_at="2026-12-28T00:01:00Z")], [dict(step, conclusion="success")]]:
            self.assertEqual(pending_reference(3, dict(job, steps=steps), 2, now), "#3")

    @patch("ios_run_status.resolve_pr", return_value=(42, "a" * 40, 2))
    @patch("ios_run_status.read_jobs")
    def test_failed_stages_are_current_platform_specific_and_safe_to_group(self, read, resolve):
        def failed(name):
            return dict(name=name, status="completed", conclusion="failure")

        staging = failed("Stage Robolectric test images")
        ios = failed("Run iOS simulator tests")
        old = dict(self.job, id=55, run_attempt=1, conclusion="failure", steps=[ios])
        waiting = dict(self.job, status="queued", conclusion=None, steps=[])
        cancelled = dict(self.job, conclusion="cancelled", steps=[])
        android = dict(self.mobile(), conclusion="failure",
                       steps=[staging, staging, ios, failed("private-step")])
        timeout = dict(self.job, conclusion="timed_out",
                       steps=[dict(ios, conclusion="timed_out"), staging])
        pairs = [[old, waiting, android], [cancelled, android], [timeout, self.mobile()]]
        read.side_effect = [dict(total_count=len(group), jobs=group) for group in pairs]
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--pr", "1", "--pr", "2", "--pr", "3",
                                   "--both-platforms", "--history"]), 1)
        self.assertEqual(out.getvalue().split("Health App mobile summary\n")[-1].splitlines(), [
            "Failed · #1, #2, #3",
            "  Android failure (image staging) · #1, #2",
            "  waiting for iOS to start · #1",
            "  iOS cancelled without recorded steps · #2",
            "  iOS timed out (simulator tests) · #3",
        ])
        self.assertNotIn("private-step", out.getvalue())

    @patch("ios_run_status.resolve_pr")
    @patch("ios_run_status.read_jobs")
    def test_failure_summary_hides_changed_heads_and_superseded_failures(self, read, resolve):
        before = (42, "a" * 40, 2)
        resolve.side_effect = [before, (42, "b" * 40, 2), before, before]
        failure = dict(self.job, conclusion="failure", steps=[
            dict(name="Run iOS simulator tests", status="completed", conclusion="failure")])
        old = dict(failure, id=55, run_attempt=1)
        contracts = dict(self.job, name="Validate shared contracts", conclusion="failure")
        read.side_effect = [dict(total_count=1, jobs=[failure]),
                            dict(total_count=2, jobs=[old, contracts])]
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(main(["--pr", "1", "--pr", "2", "--history"]), 1)
        self.assertEqual(out.getvalue().split("Health App iOS summary\n")[-1].splitlines(), [
            "Failed · #2",
            "  Shared contracts unsuccessful · #2",
            "Unverified · #1",
        ])

    @patch("ios_run_status.resolve_pr", return_value=(42, "a" * 40, 2))
    @patch("ios_run_status.read_jobs")
    def test_skipped_summary_distinguishes_failed_contracts_from_other_skips(self, read, resolve):
        skipped = dict(self.job, conclusion="skipped", steps=[])
        contracts = dict(skipped, name="Validate shared contracts", id=55, conclusion="failure")
        read.side_effect = [dict(total_count=2, jobs=[skipped, contracts]),
                            dict(total_count=2, jobs=[skipped, dict(contracts, conclusion="success")])]
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--pr", "8", "--pr", "9"]), 1)
        self.assertEqual(out.getvalue().split("Health App iOS summary\n")[-1].splitlines(), [
            "Failed · #8, #9",
            "  Shared contracts unsuccessful (iOS skipped) · #8",
            "  iOS skipped · #9",
        ])

    def test_android_requires_the_same_attempt_head_run_and_unique_gates(self):
        android = self.mobile()
        self.assertIn("APK/App Bundle", self.both([self.job, android]))
        for changed in [dict(run_attempt=1), dict(run_attempt=3), dict(run_id=43),
                        dict(id=56), dict(head_sha="b" * 40), dict(steps=None),
                        dict(status="queued"), dict(conclusion="neutral")]:
            self.both([self.job, dict(android, **changed)], code=2)
        for jobs in [[self.job], [self.job, android, dict(android, id=58)]]:
            self.both(jobs, code=2)
        for i, label in enumerate(ANDROID_GATES.values()):
            steps = android["steps"]
            for changed in [steps[:i] + steps[i+1:], steps + [steps[i]],
                            steps[:i] + [dict(steps[i], conclusion="skipped")] + steps[i+1:]]:
                self.assertIn("cannot verify " + label, self.both([self.job, dict(android, steps=changed)], code=2))

    def test_history_does_not_reuse_green_android_or_disclose_unknown_step_names(self):
        old = [dict(self.mobile(), run_attempt=1, id=51), dict(self.job, run_attempt=1, id=52)]
        self.both(old + [self.job], "--history", code=2)
        active = dict(self.mobile(), status="in_progress", conclusion=None,
                      steps=[dict(name="private", status="in_progress")])
        self.assertIn("setup or cleanup", self.both([active, self.job] + old, "--history", code=3))
        active["steps"][0]["name"] = "Stage Robolectric test images"
        self.assertIn("image staging", self.both([active, self.job], code=3))
        active.update(status="completed", conclusion="failure")
        active["steps"][0].update(status="completed", conclusion="failure")
        with patch("ios_run_status.test_counts", side_effect=ValueError("private")):
            self.assertIn("failure · image staging", self.both([active, self.job], "--counts", code=1))
        self.job.update(status="queued", conclusion=None)
        self.assertIn("failure · image staging", self.both(old + [active, self.job], "--history", code=1))

    @patch("ios_run_status.resolve_pr", return_value=(42, "a" * 40, 2))
    @patch("ios_run_status.read_jobs")
    def test_mobile_summary_keeps_pending_stage_under_its_combined_verdict(self, read, resolve):
        running = dict(self.job, status="in_progress", conclusion=None,
                       steps=[dict(name="Run iOS simulator tests", status="in_progress")])
        failed = dict(self.mobile(), conclusion="failure")
        queued = dict(self.mobile(), status="queued", conclusion=None, steps=[])
        pairs = [[running, failed], [dict(self.job, conclusion="failure"), queued],
                 [dict(self.job, steps=[]), queued], [running, self.mobile()]]
        read.side_effect = [dict(total_count=2, jobs=pair) for pair in pairs]
        args = [arg for n in range(1, 5) for arg in ("--pr", str(n))]
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--both-platforms", *args]), 1)
        self.assertEqual(out.getvalue().split("Health App mobile summary\n")[-1].splitlines(), [
            "Failed · #1, #2",
            "  Android failure · #1",
            "  simulator tests · #1",
            "  iOS failure · #2",
            "  waiting for Android · #2",
            "Unverified · #3",
            "  waiting for Android · #3",
            "In progress · #4",
            "  simulator tests · #4",
        ])

    @patch("ios_run_status.resolve_pr", return_value=(42, "a" * 40, 2))
    @patch("ios_run_status.read_jobs")
    def test_mobile_batch_separates_android_waits_and_suppresses_changed_heads(self, read, resolve):
        queued = dict(self.mobile(), status="queued", conclusion=None, steps=[])
        read.return_value = dict(total_count=2, jobs=[queued, self.job])
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["--both-platforms", "--pr", "1", "--pr", "2", "--parallel"]), 3)
        self.assertIn("mobile summary", out.getvalue())
        self.assertIn("waiting for Android · #1, #2", out.getvalue())
        resolve.side_effect = [(42, "a" * 40, 2), (42, "b" * 40, 2)]
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["--both-platforms", "--pr", "1"]), 2)
        self.assertEqual(out.getvalue(), "")

    @patch("ios_run_status.subprocess.run")
    def test_android_download_diagnostics_are_optional_scoped_and_redacted(self, run):
        flag = "--android-download-note"
        job = dict(self.timed(self.mobile()), conclusion="failure", started_at="2026-01-01T00:00:00Z")
        job["steps"][1]["conclusion"] = "failure"
        job["steps"][2]["conclusion"] = "failure"
        jobs = [self.job, job]
        self.both(jobs, code=1)
        self.both([self.job, self.mobile()], flag)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["42", flag])
        run.assert_not_called()
        line = (b"2026-01-01T00:00:03.2309115Z             > Could not GET "
                b"'https://repo.maven.apache.org/maven2/org/robolectric/nativeruntime-dist-compat/"
                b"1.0.18/nativeruntime-dist-compat-1.0.18.jar'. Received status code 429 from server: Too Many Requests")
        sdk = line.replace(b"nativeruntime-dist-compat", b"android-all-instrumented").replace(b"1.0.18", b"15-robolectric-13954326-i7")
        run.return_value.stdout = b"\n".join([b"private", line, line, sdk])
        report = self.both(jobs, flag, code=1)
        self.assertIn("HTTP 429 recorded for the Robolectric SDK image and native runtime during build and tests", report)
        self.assertIn("failure", report)
        self.assertNotIn("1.0.18", report)
        self.assertNotIn("repo.maven", report)
        self.assertTrue(run.call_args.args[0][-1].endswith("/57/logs"))
        for different in (line.replace(b"00:00:03", b"00:00:04"), line.replace(b"429", b"403"),
                          line.replace(b"repo.maven", b"private"), line + b" private",
                          line.replace(b"1.0.18.jar", b"2.0.18.jar"), line.replace(b".jar", b".pom")):
            run.return_value.stdout = different
            self.assertIn("No matching", self.both(jobs, flag, code=1))
        run.reset_mock()
        for changed in (dict(created_at="2026-01-02T00:00:00Z"),
                        dict(steps=job["steps"] + [job["steps"][1]])):
            self.assertIn("Could not verify", self.both([self.job, dict(job, **changed)], flag, code=1))
        run.assert_not_called()
        run.side_effect = subprocess.TimeoutExpired("private", 30)
        self.assertIn("Could not verify", self.both(jobs, flag, code=1))

    @patch("ios_run_status.job_log")
    def test_staging_reports_only_a_later_rate_limit_for_the_verified_native_version(self, log):
        job = dict(self.timed(self.mobile()), conclusion="failure", started_at="2026-01-01T00:00:00Z")
        job["steps"][0]["conclusion"] = "failure"
        marker = b"2026-01-01T00:00:01.100Z Verified the mirrored native runtime. Retrying staging."
        hit = (b"2026-01-01T00:00:01.200Z > Could not GET 'https://repo.maven.apache.org/maven2/"
               b"org/robolectric/nativeruntime-dist-compat/1.0.18/nativeruntime-dist-compat-1.0.18.jar'. "
               b"Received status code 429 from server: Too Many Requests")
        note = "Native runtime request rate limited after mirror verification."
        for first, second, expected in [
            (marker, hit, True),
            (marker + b" private", hit, False),
            (marker, hit.replace(b".200", b".099"), False),
            (marker, hit.replace(b".200", b".1"), False),
            (marker, hit.replace(b"1.0.18", b"1.0.19"), False),
            (marker, hit.replace(b"00:00:01", b"00:00:03"), False),
            (hit, marker, False),
        ]:
            log.return_value = first + b"\n" + second
            text = self.both([self.job, job], "--android-download-note", code=1)
            self.assertEqual(note in text, expected)
            self.assertNotIn("private", text)

    @patch("ios_run_status.job_log")
    def test_successful_native_staging_identifies_the_current_helper_messages(self, log):
        job = dict(self.timed(self.mobile()), started_at="2026-01-01T00:00:00Z")
        log.return_value = (b"2026-01-01T00:00:01Z Verified the mirrored native runtime. Retrying staging.\n"
                            b"2026-01-01T00:00:02Z No verified mirror artifact available. Keeping normal backoff.")
        report = self.both([self.job, job], "--android-download-note")
        self.assertIn("native runtime mirror verified and mirror artifact unavailable", report)

    @patch("ios_run_status.job_log")
    def test_android_staging_download_limit_keeps_failed_exit_status(self, log):
        job = dict(self.timed(self.mobile()), conclusion="failure", started_at="2026-01-01T00:00:00Z")
        job["steps"][0]["conclusion"] = "failure"
        log.return_value = (b"2026-01-01T00:00:01Z > Could not GET 'https://repo.maven.apache.org/maven2/"
                            b"org/robolectric/android-all-instrumented/15-i7/android-all-instrumented-15-i7.jar'. "
                            b"Received status code 429 from server: Too Many Requests")
        self.assertIn("SDK image during image staging", self.both([self.job, job], "--android-download-note", code=1))

    @patch("ios_run_status.job_log")
    def test_history_retains_download_evidence_without_changing_retry_verdict(self, log):
        first = dict(self.job, id=50, run_attempt=1)
        failed = dict(self.timed(self.mobile()), id=51, run_attempt=1,
                      conclusion="failure", started_at="2026-01-01T00:00:00Z")
        failed["steps"][0]["conclusion"] = "failure"
        log.return_value = (b"private\n2026-01-01T00:00:01Z > Could not GET 'https://repo.maven.apache.org/maven2/"
                            b"org/robolectric/android-all-instrumented/15-i7/android-all-instrumented-15-i7.jar'. "
                            b"Received status code 429 from server: Too Many Requests")
        previous = [failed, first]
        latest = [self.job, self.mobile()]
        flags = ("--history", "--android-download-note")
        self.both(latest + previous, "--history")
        self.both(latest, "--android-download-note")
        self.both(latest + previous + [dict(failed, id=52)], *flags)
        self.both(latest + [first, dict(failed, head_sha="b" * 40)], *flags, code=2)
        self.both(latest + [first, dict(failed, started_at="2026-01-02T00:00:00Z")], *flags)
        log.assert_not_called()
        report = self.both(latest + previous, *flags)
        log.assert_called_once_with(51)
        self.assertIn("Earlier Android attempt 1", report)
        self.assertIn("/actions/runs/42/job/51", report)
        self.assertIn("HTTP 429 recorded for the Robolectric SDK image", report)
        self.assertIn("Android attempt 2 · passed", report)
        pending = dict(self.mobile(), status="queued", conclusion=None, steps=[])
        self.assertIn("Earlier Android attempt 1", self.both([self.job, pending] + previous, *flags, code=3))
        log.reset_mock()
        self.both(previous + [self.job, dict(failed, id=57, run_attempt=2)], *flags, code=1)
        log.assert_called_once_with(57)
        log.side_effect = subprocess.TimeoutExpired("private", 30)
        self.assertIn("Could not verify Android download details", self.both(previous + latest, *flags))

    @staticmethod
    def log(*lines, second=3):
        stamp = f"2026-01-01T00:00:{second:02d}.1234567Z ".encode()
        return b"".join(stamp + line + b"\r\n" for line in lines)

    @patch("ios_run_status.check_run")
    @patch("ios_run_status.recent_open")
    def test_android_manifest_needs_pinned_pr_and_both_platforms(self, recent, check):
        pin = "2@" + "a"*40
        for args in (["--pr", pin], ["--both-platforms", "--pr", "2"],
                     ["--both-platforms", "42", "--head", "a"*40],
                     ["--both-platforms", "--recent-open", "2"],
                     ["--both-platforms", "--pr", pin, "--pr", "3"]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(["--android-counts-at-head", *args])
        recent.assert_not_called()
        check.assert_not_called()

    @patch("ios_run_status.resolve_pr", return_value=(42, "a"*40, 2))
    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.job_log")
    @patch("ios_run_status.subprocess.run")
    def test_android_required_count_is_pinned_even_with_extra_passes(self, git, log, read, resolve):
        from android_test_summary import REQUIRED
        manifest = Path(__file__).with_name("android_test_summary.py").read_bytes()
        case = next(line for line in manifest.splitlines(keepends=True) if b"Test#" in line)
        earlier = manifest.replace(case, b"")
        count = len(REQUIRED) - 1
        log.return_value = self.log(
            f"Android debug tests passed {count+2} cases, including all {count} required cases.".encode())
        read.return_value = dict(total_count=2, jobs=[self.timed(self.job), self.timed(self.mobile())])
        args = ["--pr", "42@"+"a"*40, "--both-platforms", "--android-counts-at-head"]

        def check(code):
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(out):
                self.assertEqual(main(args), code, out.getvalue())
            self.assertNotIn("private", out.getvalue())
            return out.getvalue()

        git.return_value.stdout = earlier
        self.assertIn("Android required count verified · " + "a"*40, check(0))
        command = git.call_args.args[0]
        self.assertIn("--no-lazy-fetch", command)
        self.assertEqual(command[-1], "a"*40 + ":scripts/android_test_summary.py")
        for bad in (manifest, manifest.replace(case, case*2), earlier + b"\nREQUIRED.clear()\n",
                    earlier.replace(b"Test#", b"private#", 1), earlier.replace(b"REQUIRED = {", b"REQUIRED = set(")):
            git.return_value.stdout = bad
            self.assertIn("Cannot verify Android", check(2))
        git.side_effect = subprocess.TimeoutExpired("private", 10)
        self.assertIn("Cannot verify Android", check(2))

    @patch("ios_run_status.resolve_pr")
    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.job_log")
    @patch("ios_run_status.subprocess.run")
    def test_android_counts_follow_each_pin_and_reject_swapped_totals(self, git, log, read, resolve):
        from android_test_summary import REQUIRED
        current = Path(__file__).with_name("android_test_summary.py").read_bytes()
        first = next(line for line in current.splitlines(keepends=True) if b"Test#" in line)
        scripts = {"a"*40: current.replace(first, b""), "b"*40: current}
        git.side_effect = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, stdout=scripts[cmd[-1][:40]])
        resolve.side_effect = lambda n, sha: (n, sha, 2)
        read.side_effect = lambda n, **kw: dict(total_count=2, jobs=[
            dict(self.timed(job), run_id=n, id=n*10+i, head_sha=("a" if n == 42 else "b")*40)
            for i, job in enumerate([self.job, self.mobile()])])
        counts = [len(REQUIRED)-1, len(REQUIRED)]
        log.side_effect = lambda job: self.log(
            f"Android debug tests passed 100 cases, including all {counts[job//10-42]} required cases.".encode())
        args = ["--parallel", "--pr", "42@"+"a"*40, "--pr", "43@"+"b"*40,
                "--both-platforms", "--android-counts-at-head"]
        for code in (0, 2):
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(out):
                self.assertEqual(main(args), code, out.getvalue())
            self.assertEqual(out.getvalue().count("Android required count verified"), 2 if not code else 0)
            counts.reverse()

    @patch("ios_run_status.job_log")
    def test_android_counts_require_the_inventory_second_even_for_fast_steps(self, log):
        job = self.timed(self.mobile())
        stage = job["steps"][2]
        stage["completed_at"] = stage["started_at"]
        jobs = [self.job, job]
        line = b"Android debug tests passed 31 cases, including all 31 required cases."
        for second in (2, 4):
            log.return_value = self.log(line, second=second)
            self.assertIn("Cannot verify Android counts", self.both(jobs, "--android-counts", code=2))
        log.return_value = self.log(line, second=3)
        self.assertIn("31 passed", self.both(jobs, "--android-counts"))

    @patch("ios_run_status.job_log")
    def test_simulator_inventory_lines_must_be_ordered_and_inside_the_original_step(self, log):
        first = dict(self.timed(self.job), id=50, run_attempt=1, started_at="2026-01-01T00:00:01Z")
        retry = dict(first, id=56, run_attempt=2, created_at="2026-01-01T00:01:00Z")
        jobs = [first, retry, self.mobile()]
        lines = [b"iOS simulator tests: 3 passed, 0 failed, 0 skipped.",
                 b"HealthAppTests: 2 passed.", b"HealthAppUITests: 1 passed."]
        for seconds in [(4, 5, 6), (5, 6, 7), (6, 5, 6), (5, 6, 5), (5, 6, 60)]:
            log.return_value = b"".join(self.log(line, second=s) for line, s in zip(lines, seconds))
            self.assertIn("Cannot verify simulator counts", self.both(jobs, "--history", "--counts", code=2))
        log.return_value = self.log(lines[0], second=5) + self.log(*lines[1:], second=6)
        self.assertIn("2 unit and 1 UI", self.both(jobs, "--history", "--counts"))
        self.assertEqual([call.args for call in log.call_args_list], [(50,)] * 6)

    @patch("ios_run_status.subprocess.run")
    def test_android_counts_are_opt_in_and_require_exact_verifier_output(self, run):
        jobs = [self.job, self.timed(self.mobile())]
        self.both(jobs)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["42", "--android-counts"])
        run.assert_not_called()
        line = b"Android debug tests passed 34 cases, including all 30 required cases."
        run.return_value.stdout = self.log(b"private", line)
        self.assertIn("34 passed, including all 30 required", self.both(jobs, "--android-counts"))
        self.assertTrue(run.call_args.args[0][-1].endswith("/57/logs"))
        for log in [self.log(b"private"), self.log(line, line), self.log(line + b" private"),
                    self.log(line.replace(b"34", b"29")), self.log(line.replace(b"30", b"0")),
                    b"private " + line]:
            run.return_value.stdout = log
            self.assertIn("Cannot verify Android counts", self.both(jobs, "--android-counts", code=2))
        run.side_effect = subprocess.TimeoutExpired("private", 30)
        self.both([dict(self.job, conclusion="failure"), jobs[1]], "--android-counts", code=1)

    @patch("ios_run_status.job_log")
    def test_successful_staging_notes_share_the_inventory_log(self, log):
        job = dict(self.timed(self.mobile()), started_at="2026-01-01T00:00:00Z")
        flag = "--android-download-note"
        marker = b"2026-01-01T00:00:01.12345Z Verified the mirrored API 35 image. Retrying staging."
        delayed = b"2026-01-01T00:00:02Z Robolectric image request rate limited. Retrying in 90s."
        inventory = self.log(b"Android debug tests passed 31 cases, including all 31 required cases.")
        log.return_value = b"\n".join([b"private", marker, delayed, delayed, inventory])
        jobs = [self.job, job]
        self.both(jobs)
        log.assert_not_called()
        report = self.both(jobs, flag, "--android-counts")
        self.assertIn("API 35 mirror verified and rate-limit backoff.", report)
        self.assertIn("31 passed", report)
        log.assert_called_once_with(57)
        self.assertNotIn("mirror verified", self.both(jobs, "--android-counts"))
        for other in [marker.replace(b"00:00:01", b"00:00:03"), marker + b" private",
                      b"private " + marker, marker.replace(b"35", b"36")]:
            log.return_value = other
            self.assertNotIn("mirror verified", self.both(jobs, flag))
        log.return_value = b"2026-01-01T00:00:01Z No verified mirror image available. Keeping normal backoff."
        self.assertIn("mirror unavailable", self.both(jobs, flag))
        log.return_value += b"\n" + marker
        self.assertIn("Could not verify Android image recovery", self.both(jobs, flag))
        log.side_effect = subprocess.TimeoutExpired("private", 30)
        self.assertIn("Could not verify Android image recovery", self.both(jobs, flag))
        self.both(jobs, flag, "--android-counts", code=2)

    @patch("ios_run_status.job_log")
    def test_carried_android_counts_require_one_matching_original_execution(self, log):
        log.return_value = (b"2026-01-01T00:00:01Z Verified the mirrored API 35 image. Retrying staging.\n"
                            + self.log(b"Android debug tests passed 30 cases, including all 30 required cases."))
        original = dict(self.timed(self.mobile()), run_attempt=1, id=51,
                        started_at="2026-01-01T00:00:01Z")
        retry = dict(original, run_attempt=2, id=57, created_at="2026-01-01T00:01:00Z")
        jobs = [self.timed(self.job), retry]
        old = [dict(self.job, id=50, run_attempt=1), original]
        flag = "--android-counts"
        self.both(jobs, flag, code=2)
        self.both(jobs + old, flag, "--history", "--require-fresh", code=2)
        different = original["steps"].copy()
        different[0] = dict(different[0], started_at="2026-01-01T00:00:02Z")
        for candidates in [[], [dict(original, steps=different)], [dict(original, conclusion="failure")],
                           [dict(original, started_at=None)], [original, dict(original, id=58)]]:
            self.both(jobs + old[:1] + candidates, flag, "--history", code=2)
        self.assertIn("Could not verify Android image recovery", self.both(jobs, "--android-download-note"))
        log.assert_not_called()
        text = self.both(jobs + old, flag, "--history", "--android-download-note")
        self.assertIn("Original Android attempt 1", text)
        self.assertIn("/job/51", text)
        self.assertIn("30 passed", text)
        self.assertIn("API 35 mirror verified", text)
        log.assert_called_once_with(51)

    @patch("ios_run_status.job_log")
    def test_no_android_log_reads_until_verified(self, counts):
        for job, code in [(dict(self.mobile(), conclusion="failure"), 1),
                          (dict(self.mobile(), status="queued", conclusion=None), 3),
                          (dict(self.mobile(), steps=[]), 2), (self.mobile(), 2)]:
            self.both([self.job, job], "--android-counts", code=code)
        counts.assert_not_called()

    @patch("ios_run_status.test_counts", return_value="32 verified")
    def test_carried_ios_requires_exactly_one_original_with_identical_stage_times(self, counts):
        original = dict(self.timed(self.job), id=50, run_attempt=1, started_at="2026-01-01T00:00:01Z")
        retry = dict(original, id=56, run_attempt=2, created_at="2026-01-01T00:01:00Z")
        jobs = [retry, self.mobile()]
        self.both(jobs, "--counts", code=2)
        self.both(jobs + [original], "--history", "--require-fresh", "--counts", code=2)
        changed = original["steps"].copy()
        changed[0] = dict(changed[0], started_at="2026-01-01T00:00:02Z")
        for prior in (dict(original, steps=changed), dict(original, conclusion="failure"),
                      dict(original, created_at=None), dict(original, started_at=None)):
            self.both(jobs + [prior], "--history", "--counts", code=2)
        for invalid in (None, "invalid", "2026-01-01T00:00:11Z"):
            self.both([dict(retry, started_at=invalid), self.mobile(), dict(original, started_at=invalid)],
                      "--history", "--counts", code=2)
        third = dict(retry, run_attempt=3, id=58)
        ambiguous = [original, dict(original, run_attempt=2, id=55), third, dict(self.mobile(), run_attempt=3)]
        self.both(ambiguous, "--history", "--counts", code=2)
        counts.assert_not_called()
        text = self.both(jobs + [original], "--history", "--counts")
        self.assertIn("Original iOS attempt 1 · https://github.com/sunveda/health-app/actions/runs/42/job/50", text)
        self.assertIn("32 verified", text)
        counts.assert_called_once_with(original)

    @patch("ios_run_status.subprocess.run")
    def test_counts_only_reads_the_newest_verified_attempt(self, run):
        old = dict(self.job, id=45, run_attempt=1)
        log = self.log(b"private-host\x1b[31m", b"iOS simulator tests: 32 passed, 0 failed, 0 skipped.",
                       b"HealthAppTests: 18 passed.", b"HealthAppUITests: 14 passed.", second=5)
        run.side_effect = [subprocess.CompletedProcess([], 0, json.dumps(dict(total_count=2, jobs=[self.timed(self.job), old]))),
                           subprocess.CompletedProcess([], 0, log)]
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["42", "--history", "--timings", "--counts", "--head", "a"*40]), 0)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args.args[0][-1], "repos/sunveda/health-app/actions/jobs/56/logs")
        self.assertIn("18 unit and 14 UI tests passed (32 total)", out.getvalue())
        self.assertNotIn("private", out.getvalue())

    @patch("ios_run_status.test_counts")
    @patch("ios_run_status.read_jobs")
    def test_no_log_access_by_default_or_for_unverified_attempts(self, read, counts):
        read.return_value = self.data
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["42"]), 0)
            self.assertEqual(main(["42", "--counts", "--head", "b"*40]), 2)
            self.steps.pop()
            self.assertEqual(main(["42", "--counts"]), 2)
            self.job.update(conclusion="failure")
            self.assertEqual(main(["42", "--counts"]), 1)
            self.job.update(status="in_progress", conclusion=None)
            self.assertEqual(main(["42", "--counts"]), 3)
        counts.assert_not_called()

    @patch("ios_run_status.subprocess.run")
    @patch("ios_run_status.read_jobs")
    def test_missing_or_contradictory_counts_are_unverifiable_without_disclosing_log_text(self, read, run):
        read.return_value = dict(total_count=1, jobs=[self.timed(self.job)])
        summary = b"iOS simulator tests: 3 passed, 0 failed, 0 skipped."
        unit, ui = b"HealthAppTests: 2 passed.", b"HealthAppUITests: 1 passed."
        for lines in [(summary, unit), (summary, unit, ui, ui), (summary, ui, unit),
                      (summary.replace(b"3 passed", b"4 passed"), unit, ui),
                      (summary.replace(b"0 skipped", b"1 skipped"), unit, ui),
                      (summary, unit, ui + b"private"), (summary, unit, ui.replace(b"1", b"0")), None]:
            if lines:
                run.return_value.stdout = self.log(b"private", *lines, second=5)
            else:
                run.side_effect = subprocess.TimeoutExpired("private", 30)
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(out):
                self.assertEqual(main(["42", "--counts"]), 2)
            self.assertIn("Cannot verify simulator counts", out.getvalue())
            self.assertNotIn("private", out.getvalue())

    def test_paired_stage_timings_respect_each_job_window_and_carried_results(self):
        ios, android = self.timed(self.job), self.timed(self.mobile())
        args = ["--timings"]
        normal = self.both([ios, android])
        self.assertNotIn("image staging ·", normal)
        paired = self.both([ios, android], *args)
        self.assertIn("image staging · 0m 01s", paired)
        self.assertIn("build and tests · 0m 01s", paired)
        self.assertIn("simulator tests · 0m 01s", paired)
        self.assertEqual(paired.count("creation to completion"), 2)
        for job, other, label in ((android, ios, "image staging"), (ios, android, "simulator tests")):
            copied = dict(job, created_at="2026-01-01T00:01:00Z")
            report = self.both([copied, other], *args)
            self.assertIn("predates", report)
            self.assertNotIn(label + " ·", report)
            self.assertEqual(report.count("creation to completion"), 1)
            for change in (dict(created_at="2026-01-01T00:00:05Z"),
                           dict(completed_at="2026-01-01T00:00:01Z"),
                           dict(created_at="private")):
                self.assertNotIn(label + " ·", self.both([dict(job, **change), other], *args))
        failed = dict(android, conclusion="failure")
        failed["steps"][0]["conclusion"] = "failure"
        self.assertIn("image staging · 0m 01s", self.both([ios, failed], *args, code=1))
        queued = dict(android, status="queued", completed_at=None, conclusion=None)
        report = self.both([ios, queued], *args, code=3)
        self.assertIn("since job creation", report)
        self.assertNotIn("image staging ·", report)
        running = dict(queued, status="in_progress", steps=[
            dict(android["steps"][0], status="in_progress", conclusion=None, completed_at=None)])
        report = self.both([ios, running], *args, code=3)
        self.assertRegex(report, r"image staging · .+ elapsed")
        self.assertIn("Android attempt 2 · image staging.", report)

    def test_timings_use_one_clock_and_only_named_steps_across_attempts(self):
        now = datetime(2026, 12, 28, 0, 2, 9, tzinfo=timezone.utc)
        self.job.update(status="in_progress", conclusion=None)
        self.steps[3].update(status="in_progress", conclusion=None, started_at="2026-12-27T23:59:58Z")
        self.steps.append(dict(self.steps[3], name="private-step"))
        failed = dict(self.job, id=55, run_attempt=1, status="completed", conclusion="failure",
                      steps=[dict(self.steps[3], status="completed", conclusion="failure",
                                  completed_at="2026-12-28T00:00:00Z")])
        data = dict(total_count=2, jobs=[self.job, failed])
        code, text = summarize_history(data, 42, timing_at=now)
        self.assertEqual(code, 3)
        self.assertIn("simulator tests · 0m 02s", text)
        self.assertIn("simulator tests · 2m 11s elapsed", text)
        self.assertEqual(text.count("elapsed"), 1)
        self.assertNotIn("private", text)
        self.assertNotIn("2026", text)
        self.assertNotIn("elapsed", summarize_history(data, 42)[1])

    def test_bad_clocks_and_duplicate_or_skipped_steps_do_not_create_timings(self):
        now = datetime(2026, 12, 28, 1, tzinfo=timezone.utc)
        for start in (None, 4, "private", "2026-11-31T11:03:00Z", "2026-12-28T00:02:00Z",
                      "2026-12-28T00:00:00", "2026-12-28T00:00:00Z private"):
            self.steps[0].update(started_at=start, completed_at="2026-12-28T00:01:00Z")
            self.assertEqual(summarize(self.data, 42, timing_at=now), summarize(self.data, 42))
        self.steps[0].update(started_at="2026-12-28T00:00:00Z", completed_at="2026-12-28T02:00:00Z")
        self.assertEqual(summarize(self.data, 42, timing_at=now), summarize(self.data, 42))
        self.steps[0].update(completed_at="2026-12-28T00:01:00Z", conclusion="skipped")
        self.assertEqual(summarize(self.data, 42, timing_at=now), summarize(self.data, 42))
        self.steps[0].update(conclusion="success")
        self.steps.append(self.steps[0])
        self.assertEqual(summarize(self.data, 42, timing_at=now), summarize(self.data, 42))

    @patch("ios_run_status.read_jobs")
    def test_timings_flag_keeps_the_same_query_and_verdict(self, read):
        read.return_value = self.data
        self.steps[1].update(started_at="2020-01-01T00:00:00Z", completed_at="2020-01-01T00:01:01Z")
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["42", "--timings"]), 0)
        read.assert_called_once_with(42, history=False)
        self.assertIn("simulator preparation · 1m 01s", out.getvalue())

    def test_history_orders_attempts_and_uses_only_newest_status(self):
        cancelled = dict(self.job, id=51, run_attempt=1, labels=["macos-15"],
                         conclusion="cancelled", steps=[])
        failed = dict(self.job, conclusion="failure",
                      steps=[dict(self.steps[3], conclusion="failure")])
        newest = dict(self.job, id=57, run_attempt=3, status="queued", conclusion=None, steps=[])
        data = dict(total_count=3, jobs=[newest, cancelled, failed])
        code, text = summarize_history(data, 42)
        self.assertEqual(code, 3)
        self.assertLess(text.index("job/51"), text.index("job/56"))
        self.assertLess(text.index("job/56"), text.index("job/57"))
        self.assertIn("no recorded steps", text)
        self.assertIn("failure · simulator tests", text)
        newest.update(status="completed", conclusion="success", steps=self.steps)
        self.assertEqual(summarize_history(data, 42)[0], 0)
        newest.update(conclusion="failure")
        self.assertEqual(summarize_history(data, 42)[0], 1)

    def test_history_does_not_report_old_success_while_shared_checks_are_running(self):
        contract = dict(self.job, id=57, run_attempt=3, name="Validate shared contracts",
                        status="in_progress", conclusion=None)
        code, text = summarize_history(dict(total_count=2, jobs=[contract, self.job]), 42)
        self.assertEqual(code, 3)
        self.assertTrue(text.endswith("Waiting for shared contracts before iOS."))

    def test_history_rejects_mixed_heads_reused_jobs_duplicate_attempts_and_truncation(self):
        for override in [dict(head_sha="b"*40), dict(run_id=43), dict(id=56), dict(run_attempt=2)]:
            other = dict(self.job, id=55, run_attempt=1)
            other.update(override)
            with self.assertRaises(ValueError):
                summarize_history(dict(total_count=2, jobs=[self.job, other]), 42)
        for data in [dict(jobs=[], total_count=0), dict(jobs=[self.job], total_count=101)]:
            with self.assertRaises(ValueError):
                summarize_history(data, 42)

    @patch("ios_run_status.subprocess.run")
    def test_reads_all_attempts_only_on_request(self, run):
        run.return_value.stdout = b"{}"
        self.assertEqual(read_jobs(42, history=True), {})
        self.assertEqual(run.call_args.args[0][-1], "repos/sunveda/health-app/actions/runs/42/jobs?filter=all&per_page=100")

    def test_success_requires_every_named_workflow_gate(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/native-ci.yml").read_text()
        for name in GATES:
            self.assertIn("- name: " + name + "\n", workflow)
        code, text = summarize(self.data, 42, "a" * 40)
        self.assertEqual(code, 0)
        self.assertIn("attempt 2 · macos-15-intel", text)
        self.assertIn("runs/42/job/56", text)
        for step in self.steps:
            step["conclusion"] = "skipped"
            self.assertEqual(summarize(self.data, 42)[0], 2)
            step["conclusion"] = "success"
        self.steps.append(self.steps[0])
        self.assertEqual(summarize(self.data, 42)[0], 2)
        del self.steps[-2:]
        self.assertEqual(summarize(self.data, 42)[0], 2)

    def test_before_ios_appears_reports_only_the_verified_prerequisite(self):
        contract = dict(self.job, id=55, name="Validate shared contracts",
                        steps=[], status="queued", conclusion=None, labels=["private-runner"])
        data = dict(total_count=1, jobs=[contract])
        for status in ("queued", "in_progress"):
            contract["status"] = status
            code, text = summarize(data, 42, "a" * 40)
            self.assertEqual(code, 3)
            self.assertIn("runs/42/job/55", text)
            self.assertIn("Waiting for shared contracts", text)
            self.assertNotIn("private", text)
        contract.update(status="completed", conclusion="failure")
        self.assertEqual(summarize(data, 42)[0], 1)
        contract.update(conclusion="success")
        code, text = summarize(data, 42)
        self.assertEqual(code, 2)
        self.assertIn("No iOS job listed", text)

    def test_rejects_ambiguous_or_unrelated_prerequisites(self):
        contract = dict(self.job, name="Validate shared contracts")
        for override in (dict(run_id=41), dict(workflow_name="Web"), dict(head_sha="b" * 40),
                         dict(conclusion="private-text"), dict(id=True)):
            with self.assertRaises(ValueError):
                summarize(dict(total_count=1, jobs=[dict(contract, **override)]), 42, "a" * 40)
        with self.assertRaises(ValueError):
            summarize(dict(total_count=2, jobs=[contract, contract]), 42)

    def test_skipped_ios_only_reports_contract_failure_for_the_same_attempt(self):
        self.job.update(conclusion="skipped", steps=[])
        contract = dict(self.job, id=55, name="Validate shared contracts", conclusion="failure")
        self.data["jobs"][0] = contract
        code, text = summarize(self.data, 42)
        self.assertEqual(code, 1)
        self.assertIn("iOS skipped", text)
        self.assertIn("Shared contracts · failure", text)
        self.assertIn("runs/42/job/55", text)
        contract.update(run_attempt=1)
        with self.assertRaises(ValueError):
            summarize(self.data, 42)

    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.resolve_pr")
    def test_active_summary_times_the_current_gate_not_the_job_or_past_attempt(self, resolve, read):
        resolve.side_effect = lambda number, head: (number + 100, "a" * 40, 2)

        def jobs(run_id, *, history):
            self.assertTrue(history)
            old = dict(self.job, run_id=run_id, run_attempt=1, id=40, conclusion="cancelled", steps=[])
            step = dict(name="Run iOS simulator tests", status="in_progress", started_at="2026-12-28T00:02:00Z")
            running = dict(self.job, run_id=run_id, status="in_progress", conclusion=None, steps=[step],
                           created_at="2026-12-28T00:00:01Z")
            if run_id == 118:
                running.update(labels=["private-label"])
                step.update(started_at="2026-12-28T00:01:02Z")
            return dict(total_count=2, jobs=[old, running])

        read.side_effect = jobs
        with patch("ios_run_status.datetime", wraps=datetime) as clock, redirect_stdout(io.StringIO()) as out:
            clock.now.return_value = datetime(2026, 12, 28, 0, 4, 9, tzinfo=timezone.utc)
            self.assertEqual(main(["--pr", "17", "--pr", "18", "--history", "--timings", "--parallel"]), 3)
        summary = out.getvalue().split("Health App iOS summary")[1]
        self.assertIn("simulator tests · #17 (attempt 2, macos-15-intel, stage elapsed 2m 09s), "
                      "#18 (attempt 2, unrecognized runner label, stage elapsed 3m 07s)", summary)
        self.assertNotIn("private-label", out.getvalue())
        self.assertEqual(read.call_count, 2)

    def test_running_summary_omits_ambiguous_or_inconsistent_stage_times(self):
        now = datetime(2026, 12, 28, 0, 4, 9, tzinfo=timezone.utc)
        active = dict(name="Prepare iOS simulator", status="in_progress", started_at="2026-12-28T00:02:00Z")
        running = dict(self.job, status="in_progress", conclusion=None, steps=[active],
                       created_at="2026-12-28T00:00:01Z")
        for steps in ([], [active, active], [active, dict(active, name="Run iOS simulator tests")],
                      [active, dict(active, status="completed")], [dict(active, name="private step")],
                      [dict(active, started_at=None)], [dict(active, started_at="2026-12-28T00:00:00Z")],
                      [dict(active, started_at="2026-12-28T00:04:10Z")],
                      [dict(active, conclusion="failure")], [dict(active, completed_at=active["started_at"])]):
            self.assertEqual(pending_reference(17, dict(running, steps=steps), 2, now), "#17")
        for current in (dict(running, created_at=None), dict(running, run_attempt=1), self.job):
            self.assertEqual(pending_reference(17, current, 2, now), "#17")
        self.assertEqual(pending_reference(17, running, 2, None), "#17")

    def test_cancellation_without_steps_does_not_infer_runner_capacity(self):
        self.job.update(conclusion="cancelled", steps=[])
        code, text = summarize(self.data, 42)
        self.assertEqual(code, 1)
        self.assertIn("no recorded steps", text)
        self.assertNotIn("capacity", text)

    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.resolve_pr")
    def test_timed_queue_summary_uses_only_latest_verified_waits(self, resolve, read):
        def current(number, head):
            return number + 100, "a"*40, 2
        resolve.side_effect = current
        def jobs(run_id, *, history):
            self.assertTrue(history)
            old = dict(self.job, run_id=run_id, run_attempt=1, id=40, labels=["macos-15"],
                       conclusion="cancelled", steps=[], created_at="2026-12-27T23:00:00Z")
            queued = dict(self.job, run_id=run_id, status="queued", conclusion=None, steps=[],
                          created_at="2026-12-28T00:00:01Z", started_at="2026-12-28T00:02:00Z")
            if run_id == 118:
                queued.update(labels=["private-label"], created_at="2099-01-01T00:00:00Z")
            if run_id == 119:
                queued.update(status="in_progress", steps=[dict(name="Set up job", status="in_progress")])
            return dict(total_count=2, jobs=[queued, old])
        read.side_effect = jobs
        with patch("ios_run_status.datetime", wraps=datetime) as clock, redirect_stdout(io.StringIO()) as out:
            clock.now.return_value = datetime(2026, 12, 28, 0, 2, 9, tzinfo=timezone.utc)
            self.assertEqual(main(["--pr","17","--pr","18","--pr","19","--history","--timings"]),3)
        report = out.getvalue()
        summary = report.split("Health App iOS summary")[1]
        self.assertIn("waiting for iOS to start · #17 (attempt 2, macos-15-intel, age 2m 08s), "
                      "#18 (attempt 2, unrecognized runner label)", summary)
        self.assertIn("setup or cleanup · #19", summary)
        self.assertNotIn("#19 (", summary)
        self.assertNotIn("attempt 1", summary)
        self.assertNotIn("private-label", report)
        self.assertEqual(read.call_count, 3)
        self.assertEqual(resolve.call_count, 6)

    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.resolve_pr")
    def test_changed_attempt_discards_the_timed_queue_detail(self, resolve, read):
        first = (42, "a"*40, 2)
        resolve.side_effect = [first, (42,"a"*40,3), first, first]
        waiting = dict(self.job, status="waiting", conclusion=None, steps=[], labels=["macos-15"])
        read.return_value = dict(total_count=1, jobs=[waiting])
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(main(["--pr","17","--pr","18","--timings"]),2)
        self.assertIn("Unverified · #17", out.getvalue())
        self.assertNotIn("#17 (", out.getvalue())
        self.assertIn("#18 (attempt 2, macos-15)", out.getvalue())

    def test_waiting_uses_creation_even_when_started_is_populated(self):
        now = datetime(2026, 12, 28, 0, 2, 9, tzinfo=timezone.utc)
        for status in ("queued", "waiting", "pending", "requested", "in_progress"):
            self.job.update(status=status, conclusion=None, steps=[],
                            created_at="2026-12-27T23:59:58Z", started_at="2026-12-28T00:01:01Z")
            code, text = summarize(self.data, 42, timing_at=now)
            self.assertEqual(code, 3)
            self.assertIn("since job creation · 2m 11s", text)
            self.assertNotIn("2026", text)
            self.assertNotIn("creation", summarize(self.data, 42)[1])
            if status != "in_progress":
                self.assertIn("Waiting", text)
                self.assertNotIn("In progress", text)

    def test_split_uses_setup_instead_of_job_started_at_across_attempts(self):
        now = datetime(2026, 12, 28, 0, 3, tzinfo=timezone.utc)
        setup = dict(name="Set up job", number=1, started_at="2026-12-28T00:00:06Z",
                     status="completed", conclusion="success", completed_at="2026-12-28T00:00:07Z")
        old = dict(self.job, id=55, run_attempt=1, steps=[setup, *self.steps],
                   created_at="2026-12-27T23:58:00Z", started_at="2026-12-27T23:58:01Z",
                   completed_at="2026-12-28T00:02:09Z")
        current = dict(setup, started_at="2026-12-28T00:02:58Z", completed_at=None,
                       conclusion=None, status="in_progress")
        self.job.update(status="in_progress", conclusion=None, steps=[current],
                        created_at="2026-12-28T00:02:57Z")
        data = dict(total_count=2, jobs=[self.job, old])
        code, text = summarize_history(data, 42, timing_at=now)
        self.assertEqual(code, 3)
        self.assertIn("creation to setup · 2m 06s", text)
        self.assertIn("setup to completion · 2m 03s", text)
        self.assertIn("creation to setup · 0m 01s", text)
        self.assertIn("since setup began · 0m 02s", text)
        self.assertNotIn("creation to setup", summarize_history(data, 42)[1])

    @patch("ios_run_status.runner_annotations")
    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.resolve_pr")
    def test_setup_summary_separates_assignment_retry_gap_and_first_try(self, resolve, read, annotations):
        resolve.side_effect = lambda pr, head: (42, "a"*40, 1 if pr == 20 else 2)
        annotations.return_value = [dict(annotation_level="failure",
            message="The job was not acquired by Runner of type hosted even after multiple attempts")]
        first = dict(self.capacity_job(), run_attempt=1, labels=["macos-15-intel"])
        old = dict(self.job, run_attempt=1, id=55, runner_id=0, runner_name="", labels=["macos-15"],
                   steps=[], conclusion="cancelled", created_at="2025-12-31T23:44:00Z",
                   completed_at="2025-12-31T23:59:01Z")
        retry = dict(first, run_attempt=2, status="in_progress", conclusion=None, completed_at=None,
                     steps=first["steps"][:1])
        read.side_effect = [dict(total_count=len(jobs), jobs=jobs) for jobs in
                            ([first], [retry, old], [dict(old, runner_id=7), retry],
                             [dict(old, completed_at="2026-01-01T00:00:01Z"), retry],
                             [dict(retry, created_at="private"), old])]
        with redirect_stdout(io.StringIO()) as out:
            args = [arg for n in range(20, 25) for arg in ("--pr", str(n))]
            self.assertEqual(main([*args, "--timings", "--runner-note", "--history"]), 3)
        text = out.getvalue().split("Health App iOS summary")[-1]
        label = "First iOS job creation to setup"
        self.assertIn(label + " · #20 (macos-15-intel, 0m 06s on first attempt)", text)
        self.assertIn(label + " · #21 (macos-15-intel, 16m 06s total, "
                      "15m 01s before cancellation, 0m 59s between jobs, 0m 06s on retry)", text)
        self.assertEqual(text.count(" on retry)"), 1)
        self.assertEqual(read.call_count, 5)
        self.assertNotIn("private", text)

    def capacity_job(self):
        setup = dict(name="Set up job", number=1, status="completed", conclusion="success",
                     started_at="2026-01-01T00:00:06Z", completed_at="2026-01-01T00:00:07Z")
        job = self.timed(self.job)
        return dict(job, labels=["macos-15"], steps=[setup, *job["steps"]],
                    check_run_url="https://api.github.com/repos/sunveda/health-app/check-runs/56")

    @patch("ios_run_status.subprocess.run")
    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.resolve_pr", return_value=(42, "a"*40, 2))
    def test_capacity_notice_is_separate_from_failures_and_has_a_measured_time(self, resolve, read, run):
        job = self.capacity_job()
        pending = dict(job, status="in_progress", conclusion=None, completed_at=None, steps=job["steps"][:1])
        read.side_effect = [dict(total_count=1, jobs=[j]) for j in (job, pending)]
        notice = "Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times."
        run.return_value.stdout = json.dumps([dict(annotation_level="notice", message=notice),
                                             dict(annotation_level="failure", message="private")])
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--pr", "20", "--pr", "21", "--runner-note", "--timings"]), 3)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args.args[0][-1], "repos/sunveda/health-app/check-runs/56/annotations?per_page=100")
        report = out.getvalue()
        self.assertIn("Passed · #20", report)
        self.assertIn("In progress · #21", report)
        for pr in (20, 21):
            self.assertIn(f"capacity notice · #{pr} (attempt 2, 0m 06s before setup)", report)
        self.assertNotIn("private", report)
        self.assertNotIn("hosted runner unavailable", report)
        self.assertNotIn(notice, report)

    @patch("ios_run_status.subprocess.run")
    @patch("ios_run_status.read_jobs")
    def test_capacity_notice_requires_exact_match_and_never_changes_pass(self, read, run):
        read.return_value = dict(total_count=1, jobs=[self.capacity_job()])
        notice = "Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times."
        for payload in ("private", "{}", json.dumps([None, dict(annotation_level="warning", message=notice),
                                                     dict(annotation_level="notice", message=notice+"private")]), None):
            run.return_value.stdout = payload
            run.side_effect = None if payload else subprocess.TimeoutExpired("private", 20)
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(["42", "--timings", "--runner-note"]), 0)
            self.assertNotIn("capacity", out.getvalue())
            self.assertNotIn("private", out.getvalue())

    @patch("ios_run_status.subprocess.run")
    @patch("ios_run_status.read_jobs")
    def test_capacity_skips_unpinned_carried_or_unmeasurable_jobs(self, read, run):
        job = self.capacity_job()
        for patch_job in (dict(check_run_url="https://example.invalid"), dict(labels=["macos-15-intel"]),
                          dict(created_at="2026-01-01T00:00:11Z", started_at="2026-01-01T00:00:00Z"),
                          dict(steps=self.steps)):
            read.return_value = dict(total_count=1, jobs=[dict(job, **patch_job)])
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["42", "--timings", "--runner-note"]), 0)
        read.return_value = dict(total_count=1, jobs=[job])
        for flag in ("--timings", "--runner-note"):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["42", flag]), 0)
        run.assert_not_called()

    def test_unusable_setup_keeps_total_and_verdict(self):
        now = datetime(2026, 12, 28, 0, 3, tzinfo=timezone.utc)
        self.job.update(created_at="2026-12-28T00:00:00Z", completed_at="2026-12-28T00:02:00Z")
        baseline = summarize(self.data, 42, timing_at=now)
        setup = dict(name="Set up job", number=1, status="completed", conclusion="success",
                     started_at="2026-12-28T00:01:00Z")
        for extra in ([setup], [dict(setup, completed_at=None)],
                      [dict(setup, conclusion=None, completed_at="2026-12-28T00:01:02Z")],
                      [setup, setup], [dict(setup, number=2)], [dict(setup, name="private")],
                      [dict(setup, status="in_progress")], [dict(setup, conclusion="skipped")],
                      [dict(setup, started_at="private")], [dict(setup, started_at="2026-12-27T23:59:59Z")],
                      [dict(setup, completed_at="2026-12-28T00:00:59Z")],
                      [dict(setup, started_at="2026-12-28T00:02:01Z")]):
            self.job["steps"] = self.steps + extra
            self.assertEqual(summarize(self.data, 42, timing_at=now), baseline)
        self.job.update(steps=[setup], status="queued", completed_at=None, conclusion=None)
        self.assertNotIn("creation to setup", summarize(self.data, 42, timing_at=now)[1])

    def test_job_clocks_stay_with_their_own_attempt(self):
        now = datetime(2026, 12, 28, 0, 3, tzinfo=timezone.utc)
        old = dict(self.job, id=55, run_attempt=1, conclusion="cancelled", steps=[],
                   created_at="2026-12-27T23:58:00Z", completed_at="2026-12-28T00:00:09Z")
        self.job.update(status="queued", conclusion=None, steps=[], created_at="2026-12-28T00:02:57Z")
        code, text = summarize_history(dict(total_count=2, jobs=[self.job, old]), 42, timing_at=now)
        self.assertEqual(code, 3)
        self.assertIn("creation to completion · 2m 09s", text)
        self.assertIn("since job creation · 0m 03s", text)
        self.assertEqual(text.count("creation"), 2)

    def test_invalid_job_dates_never_change_the_result(self):
        now = datetime(2026, 12, 28, 0, 3, tzinfo=timezone.utc)
        for created, end in ((None, None), ("private", "private"),
                             ("2026-12-28T00:03:00Z", "2026-12-28T00:02:00Z"),
                             ("2026-12-28T00:00:00Z", "2026-12-28T00:03:01Z")):
            self.job.update(created_at=created, completed_at=end)
            self.assertEqual(summarize(self.data, 42, timing_at=now), summarize(self.data, 42))
        self.job.update(status="queued", conclusion=None, steps=[], completed_at=None,
                        created_at="2026-12-28T00:03:01Z")
        self.assertEqual(summarize(self.data, 42, timing_at=now), summarize(self.data, 42))

    @patch("ios_run_status.subprocess.run")
    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.resolve_pr")
    def test_assignment_summary_separates_history_from_current_failures(self, resolve, read, run):
        base = "https://api.github.com/repos/sunveda/health-app/check-runs/"
        first = self.timed(dict(self.job, run_attempt=1, id=55, conclusion="cancelled",
                                steps=[], labels=["macos-15"], check_run_url=base + "55"))
        second = dict(first, run_attempt=2, id=56, check_run_url=base + "56",
                      labels=["private"], completed_at="invalid")
        pending = dict(self.job, status="queued", steps=[], conclusion=None)
        head = (42, "a"*40, 2)
        resolve.side_effect = [head]*9 + [(42, "a"*40, 3)]
        read.side_effect = [dict(total_count=2, jobs=[job, first])
                            for job in (self.job, pending, second, second, second)]
        failure = "The job was not acquired by Runner of type hosted even after multiple attempts"
        def response(level):
            return subprocess.CompletedProcess([], 0, json.dumps([dict(annotation_level=level, message=failure)]))
        run.side_effect = [response(level) for level in ("failure",)*3 + ("notice", "failure")]
        args = [arg for n in range(20, 25) for arg in ("--pr", str(n))]
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(main([*args, "--history", "--runner-note", "--timings"]), 1)
        summary = out.getvalue().split("Health App iOS summary")[-1]
        self.assertIn("Passed · #20", summary)
        self.assertIn("In progress · #21", summary)
        for pr in (20, 21):
            self.assertIn(f"Earlier iOS attempt without a hosted runner · #{pr} "
                          "(attempt 1, macos-15, cancelled after 0m 10s)", summary)
        self.assertIn("iOS hosted runner unavailable · #22 (attempt 2, unrecognized runner label)", summary)
        self.assertIn("iOS cancelled without recorded steps · #23", summary)
        self.assertIn("Unverified · #24", summary)
        self.assertEqual(summary.count("#24"), 1)
        self.assertNotIn("private", out.getvalue())
        self.assertEqual(run.call_count, 5)

    @patch("ios_run_status.subprocess.run")
    @patch("ios_run_status.read_jobs")
    def test_runner_note_is_pinned_to_newest_step_free_cancellation(self, read, run):
        base = "https://api.github.com/repos/sunveda/health-app/check-runs/"
        previous = dict(self.job, run_attempt=1, id=55, conclusion="cancelled", steps=[],
                        check_run_url=base + "55")
        self.job.update(conclusion="cancelled", steps=[], check_run_url=base + "56")
        active = dict(self.job, run_attempt=3, id=57, conclusion=None, status="queued")
        read.return_value = dict(total_count=3, jobs=[self.job, active, previous])
        run.return_value.stdout = json.dumps([
            dict(annotation_level="notice", message="private"),
            dict(annotation_level="failure",
                 message="The job was not acquired by Runner of type hosted even after multiple attempts"),
        ])
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["42", "--history", "--runner-note", "--counts"]), 3)
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0][-1],
                         "repos/sunveda/health-app/check-runs/56/annotations?per_page=100")
        self.assertIn("attempt 2 · GitHub could not assign", out.getvalue())
        self.assertIn("Waiting", out.getvalue())
        self.assertNotIn("private", out.getvalue())

    @patch("ios_run_status.subprocess.run")
    @patch("ios_run_status.read_jobs")
    def test_runner_note_does_not_infer_a_cause_or_echo_annotations(self, read, run):
        read.return_value = self.data
        self.job.update(conclusion="cancelled", steps=[],
                        check_run_url="https://api.github.com/repos/sunveda/health-app/check-runs/56")
        for payload in ("private", "{}", '[{"annotation_level":"notice","message":"private"}]'):
            run.return_value.stdout = payload
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["42", "--runner-note"]), 1)
            self.assertIn("could not be verified", out.getvalue())
            self.assertNotIn("private", out.getvalue())
        run.side_effect = subprocess.TimeoutExpired("private", 20)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["42", "--runner-note"]), 1)

    @patch("ios_run_status.subprocess.run")
    @patch("ios_run_status.read_jobs")
    def test_runner_note_skips_unrelated_unpinned_or_started_jobs(self, read, run):
        read.return_value = self.data
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["42", "--runner-note"]), 0)
            self.job.update(conclusion="cancelled",
                            check_run_url="https://api.github.com/repos/sunveda/health-app/check-runs/56")
            self.assertEqual(main(["42", "--runner-note"]), 1)
            self.job.update(steps=[])
            self.assertEqual(main(["42"]), 1)
            self.assertEqual(main(["42", "--runner-note", "--head", "b"*40]), 2)
            self.job.update(check_run_url="https://example.invalid/56")
            self.assertEqual(main(["42", "--runner-note"]), 1)
        run.assert_not_called()

    def test_queue_is_distinct_from_an_active_test_run(self):
        self.job.update(status="queued", steps=[], labels=["macos-15"], conclusion=None)
        code, text = summarize(self.data, 42)
        self.assertEqual(code, 3)
        self.assertIn("Waiting", text)
        self.job.update(status="in_progress", steps=self.steps)
        self.steps[3].update(status="in_progress", conclusion=None)
        self.assertIn("In progress · simulator tests", summarize(self.data, 42)[1])

    def test_failure_and_cancellation_never_echo_arbitrary_step_or_runner_text(self):
        self.job.update(conclusion="failure", labels=["private-host"])
        self.steps.append(dict(name="private-step", status="completed", conclusion="failure"))
        self.steps[4]["conclusion"] = "failure"
        code, text = summarize(self.data, 42)
        self.assertEqual(code, 1)
        self.assertIn("test inventory", text)
        self.assertNotIn("private", text)
        self.job.update(conclusion="cancelled", steps=[])
        self.assertIn("cancelled", summarize(self.data, 42)[1])

    def test_refuses_unrelated_incomplete_or_ambiguous_results(self):
        for run, head in [(43, None), (42, "b" * 40)]:
            with self.assertRaises(ValueError):
                summarize(self.data, run, head)
        for jobs, count in [([], 0), ([self.job], 2), ([self.job] * 2, 2)]:
            with self.assertRaises(ValueError):
                summarize(dict(jobs=jobs, total_count=count), 42)

    @patch("ios_run_status.subprocess.run")
    def test_gets_only_latest_job_metadata_and_reports_unavailable_privately(self, run):
        run.return_value.stdout = b"{}"
        self.assertEqual(read_jobs(42), {})
        args = run.call_args.args[0]
        self.assertEqual(args[3], "GET")
        self.assertEqual(args[-1], "repos/sunveda/health-app/actions/runs/42/jobs?filter=latest&per_page=100")
        run.side_effect = OSError("private-path")
        with redirect_stderr(io.StringIO()) as output:
            self.assertEqual(main(["42"]), 2)
        self.assertNotIn("private-path", output.getvalue())

    def pr_metadata(self, **fields):
        pull = {"number": 17, "head": {"sha": "a"*40}}
        run = dict(id=42, name="Native CI", event="pull_request", path=".github/workflows/native-ci.yml",
                   head_sha="a"*40, run_attempt=2, pull_requests=[pull])
        run.update(fields)
        return [pull, {"total_count": 1, "workflow_runs": [run]}]

    @patch("ios_run_status.subprocess.run")
    def test_pr_lookup_pins_head_and_rechecks_before_printing(self, run):
        metadata = self.pr_metadata()
        responses = metadata + [self.data] + metadata
        run.side_effect = [subprocess.CompletedProcess([], 0, json.dumps(data)) for data in responses]
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--pr", "17", "--head", "a"*40]), 0)
        self.assertIn("Health App PR #17", out.getvalue())
        self.assertIn("iOS attempt 2", out.getvalue())
        paths = [call.args[0][-1] for call in run.call_args_list]
        self.assertTrue(all(call.args[0][3] == "GET" for call in run.call_args_list))
        self.assertEqual(paths[0], "repos/sunveda/health-app/pulls/17")
        self.assertEqual(paths[1], "repos/sunveda/health-app/actions/workflows/native-ci.yml/runs"
                         "?event=pull_request&head_sha=" + "a"*40 + "&per_page=100")
        self.assertEqual(paths[3:], paths[:2])

    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.read_metadata")
    def test_pr_lookup_refuses_an_unrelated_ambiguous_or_incomplete_run_list(self, read, jobs):
        pull, data = self.pr_metadata()
        row = data["workflow_runs"][0]
        for response in [
            dict(total_count=0, workflow_runs=[]), dict(data, total_count=101),
            dict(total_count=2, workflow_runs=[row, dict(row, id=43)]),
            *[self.pr_metadata(**fields)[1] for fields in [
                {"pull_requests": [dict(pull, number=18)]}, {"pull_requests": []},
                {"pull_requests": [dict(pull, head={"sha": "b"*40})]},
                {"head_sha": "b"*40}, {"name": "Web CI"}, {"event": "push"},
                {"path": "another.yml"}, {"id": True}, {"run_attempt": 0},
            ]],
        ]:
            read.side_effect = [pull, response]
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(["--pr", "17"]), 2)
        read.side_effect = [pull]
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(["--pr", "17", "--head", "b"*40]), 2)
        jobs.assert_not_called()

    @patch("ios_run_status.test_counts")
    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.read_metadata")
    def test_pr_new_attempt_or_head_never_prints_a_stale_success(self, read, jobs, counts):
        jobs.return_value = dict(total_count=1, jobs=[self.timed(self.job)])
        counts.return_value = "private counts"
        for end in [[{"number": 17, "head": {"sha": "b"*40}}],
                    self.pr_metadata(run_attempt=3), self.pr_metadata(id=43)]:
            read.side_effect = self.pr_metadata() + end
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
                self.assertEqual(main(["--pr", "17", "--counts"]), 2)
            self.assertEqual(out.getvalue(), "")
        counts.reset_mock()
        read.side_effect = self.pr_metadata(run_attempt=3)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(["--pr", "17", "--counts"]), 2)
        counts.assert_not_called()

    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.read_metadata")
    def test_pr_history_preserves_a_waiting_prerequisite_after_success(self, read, jobs):
        prior = dict(self.job, id=45, run_attempt=1)
        waiting = dict(self.job, name="Validate shared contracts", status="queued", conclusion=None)
        jobs.return_value = dict(total_count=2, jobs=[prior, waiting])
        read.side_effect = self.pr_metadata()*2
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--pr", "17", "--history"]), 3)
        self.assertIn("Waiting for shared contracts", out.getvalue())

    @patch("ios_run_status.test_counts")
    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.resolve_pr")
    def test_each_pr_uses_its_own_head_and_attempt_and_only_verified_jobs_read_counts(self, resolve, jobs, counts):
        first = (42, "a"*40, 2)
        second = (43, "b"*40, 1)
        resolve.side_effect = [first, first, second, second]
        queued = dict(self.job, id=57, run_id=43, head_sha="b"*40, run_attempt=1,
                      status="queued", conclusion=None, steps=[])
        jobs.side_effect = [dict(total_count=1, jobs=[self.timed(self.job)]), dict(total_count=1, jobs=[queued])]
        counts.return_value = "Verified test totals"
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--pr", "17", "--pr", "18", "--counts"]), 3)
        self.assertEqual([call.args for call in resolve.call_args_list],
                         [(17, None), (17, first[1]), (18, None), (18, second[1])])
        self.assertEqual([call.args for call in jobs.call_args_list], [(42,), (43,)])
        counts.assert_called_once_with(self.timed(self.job))
        self.assertIn("In progress · #18", out.getvalue())
        self.assertIn("  waiting for iOS to start · #18", out.getvalue())
        self.assertIn("Passed · #17", out.getvalue())

    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.resolve_pr")
    def test_changed_attempt_or_api_failure_does_not_mask_another_pr(self, resolve, jobs):
        first = (42, "a"*40, 2)
        resolve.side_effect = [first, (42, "a"*40, 3), OSError("private-path"), first, first]
        jobs.side_effect = [self.data, dict(total_count=1, jobs=[dict(self.job, conclusion="failure")])]
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(["--pr", "17", "--pr", "18", "--pr", "19"]), 1)
        self.assertIn("Failed · #19", out.getvalue())
        self.assertIn("Unverified · #17, #18", out.getvalue())
        self.assertNotIn("Passed", out.getvalue())
        self.assertIn("PR #17", err.getvalue())
        self.assertIn("PR #18", err.getvalue())
        self.assertNotIn("private", err.getvalue())

    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.resolve_pr")
    def test_pending_summary_groups_only_rechecked_latest_attempts(self, resolve, jobs):
        active = dict(self.job, status="in_progress", conclusion=None,
                      steps=[dict(name="Run iOS simulator tests", status="in_progress")])
        queued = dict(active, status="queued", steps=[])
        contracts = dict(queued, name="Validate shared contracts")
        setup = dict(active, steps=[dict(name="private step", status="in_progress")])
        prior = dict(active, id=45, run_attempt=1)
        head = (42, "a"*40, 2)
        resolve.side_effect = [head]*11 + [(42, "a"*40, 3)]
        jobs.side_effect = [dict(total_count=2, jobs=[latest, prior])
                            for latest in [contracts, active, setup, queued, active, queued]]
        args = [arg for n in range(20, 26) for arg in ("--pr", str(n))]
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(main([*args, "--history"]), 2)
        summary = out.getvalue().split("Health App iOS summary")[-1]
        self.assertIn("Unverified · #25", summary)
        self.assertIn("  waiting for shared contracts · #20", summary)
        self.assertIn("  simulator tests · #21, #24", summary)
        self.assertIn("  setup or cleanup · #22", summary)
        self.assertIn("  waiting for iOS to start · #23", summary)
        self.assertEqual(summary.count("#25"), 1)
        self.assertNotIn("private", out.getvalue())
        self.assertEqual(jobs.call_count, 6)

    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.resolve_pr")
    def test_parallel_reads_overlap_but_report_in_order_and_drop_a_changed_run(self, resolve, jobs):
        gate = threading.Barrier(3, timeout=10)
        ready = threading.Event()

        def lookup(number, expected):
            head = str(number - 20) * 40
            if expected is None:
                gate.wait()
            elif number == 21:
                if not ready.wait(timeout=10):
                    raise ValueError("Did not overlap")
            elif number == 22:
                ready.set()
            elif number == 23:
                return number, head, 3
            return number, head, 2

        def read(run, *, history):
            job = dict(self.job, id=run+100, run_id=run, head_sha=str(run - 20)*40)
            if run != 23:
                job.update(status="queued", conclusion=None, steps=[])
            return dict(total_count=1, jobs=[job])

        resolve.side_effect = lookup
        jobs.side_effect = read
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(["--pr", "21", "--pr", "22", "--pr", "23", "--parallel"]), 2)
        report = out.getvalue()
        self.assertLess(report.index("Health App PR #21"), report.index("Health App PR #22"))
        self.assertIn("waiting for iOS to start · #21, #22", report)
        self.assertIn("Unverified · #23", report)
        self.assertNotIn("/job/123", report)
        self.assertNotIn("3"*40, report)
        self.assertIn("Health App PR #23 · Cannot confirm", err.getvalue())
        self.assertEqual(resolve.call_count, 6)

    @patch("ios_run_status.check_run")
    def test_batch_exit_priority_and_rejection_before_any_lookup(self, check):
        for statuses, expected in [([0, 0], 0), ([2, 3], 2), ([3, 1], 1), ([0, 3], 3)]:
            check.side_effect = statuses
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--pr", "17", "--pr", "18"]), expected)
        check.reset_mock()
        for args in (["--parallel"], ["--pr","17","--parallel"], ["--pr", "17"], ["--pr", "-1"], ["--pr", "18", "--head", "a"*40], ["42"]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(["--pr", "17", *args])
        check.assert_not_called()

    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.resolve_pr")
    def test_pinned_heads_are_paired_on_both_lookups_and_isolate_a_moved_pr(self, resolve, jobs):
        def lookup(n, sha):
            if n == 240:
                raise ValueError("moved")
            return n, sha, 2
        resolve.side_effect = lookup
        jobs.return_value = dict(total_count=1, jobs=[dict(self.job, run_id=239)])
        for flags in ([], ["--parallel"]):
            resolve.reset_mock()
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
                self.assertEqual(main(["--pr", "240@" + "b"*40, "--pr", "239@" + "a"*40, *flags]), 2)
            self.assertIn("Unverified · #240", out.getvalue())
            self.assertIn("Passed · #239", out.getvalue())
            self.assertEqual(sorted(c.args for c in resolve.call_args_list),
                             [(239, "a"*40)]*2 + [(240, "b"*40)])

    @patch("ios_run_status.check_run")
    def test_single_pin_matches_head_and_invalid_combinations_fail_before_lookup(self, check):
        sha = "a"*40
        check.return_value = 0
        for flags in (["--pr", "17@" + sha], ["--pr", "17", "--head", sha]):
            self.assertEqual(main(flags), 0)
            args = check.call_args.args[0]
            self.assertEqual((args.pr, args.head), (17, sha))
        check.reset_mock()
        for flags in (["--pr", value] for value in ("0@" + sha, "18@", "18@abc", "18@" + sha.upper(),
                                                    "18@@" + sha, "17@" + "b"*40, "18", "017@" + sha)):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(["--pr", "17@" + sha, *flags])
        for flags in (["--pr", "17@" + sha, "--head", sha], ["42", "--head", sha, "--head", sha]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(flags)
        check.assert_not_called()

    @staticmethod
    def opened(number=235, sha="a", second=35):
        return dict(number=number, state="open", draft=True, head=dict(sha=sha * 40),
                    base=dict(repo=dict(full_name="sunveda/health-app")),
                    created_at=f"2026-12-30T04:12:{second:02d}Z")

    @patch("ios_run_status.read_jobs")
    @patch("ios_run_status.resolve_pr")
    @patch("ios_run_status.read_metadata")
    def test_recent_open_pins_heads_and_orders_results_with_parallel_reads(self, listing, resolve, jobs):
        listing.return_value = [self.opened(), self.opened(234, "b", 32)]
        resolve.side_effect = lambda n, sha: (n, sha, 2)
        def read(n, history):
            self.assertTrue(history)
            sha = ("a" if n == 235 else "b") * 40
            return dict(total_count=2, jobs=[dict(row, run_id=n, head_sha=sha)
                                             for row in (self.job, self.mobile())])
        jobs.side_effect = read
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--recent-open", "5", "--parallel", "--history", "--both-platforms"]), 0)
        self.assertEqual(listing.call_count, 2)
        listing.assert_called_with("pulls?state=open&sort=created&direction=desc&per_page=5")
        self.assertLess(out.getvalue().index("Health App PR #235"), out.getvalue().index("Health App PR #234"))
        self.assertIn("Passed · #235, #234", out.getvalue())
        self.assertEqual(sorted(c.args for c in resolve.call_args_list),
                         [(234, "b" * 40)] * 2 + [(235, "a" * 40)] * 2)

    @patch("ios_run_status.read_metadata")
    @patch("ios_run_status.check_run")
    def test_recent_open_discards_early_output_on_head_change_or_listing_failure(self, check, listing):
        def inspect(args, *, details, output, errors):
            print("stale result", file=output)
            print("stale error", file=errors)
            return 0
        check.side_effect = inspect
        for latest in ([self.opened(236)], [self.opened(sha="b")], [], OSError("private")):
            listing.side_effect = [[self.opened()], latest]
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
                self.assertEqual(main(["--recent-open", "1"]), 2)
            self.assertEqual(out.getvalue(), "")
            self.assertEqual(err.getvalue(), "Cannot confirm the same open PRs and heads. Check again.\n")

    @patch("ios_run_status.check_run")
    @patch("ios_run_status.read_metadata")
    def test_recent_open_rejects_invalid_selection_before_job_access(self, listing, check):
        row = self.opened()
        for invalid in ([], {}, [row, row], [dict(row, number=True)], [dict(row, state="closed")],
                        [dict(row, base=dict(repo=dict(full_name="example/other")))],
                        [dict(row, created_at="private")], [row, self.opened(236, "b", 39)],
                        [dict(row, head=dict(sha="bad"))], [row, self.opened(2), self.opened(1)]):
            listing.return_value = invalid
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(main(["--recent-open", "2"]), 2)
            self.assertNotIn("private", err.getvalue())
        listing.reset_mock()
        for args in (["0"], ["11"], ["1", "--head", "a" * 40], ["2", "--pr", "235"], ["2", "42"]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(["--recent-open", *args])
        listing.assert_not_called()
        check.assert_not_called()
