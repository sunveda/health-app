import io
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from ios_run_status import GATES, main, read_jobs, summarize


class RunStatusTests(unittest.TestCase):
    def setUp(self):
        self.steps = [dict(name=name, status="completed", conclusion="success") for name in GATES]
        self.job = dict(name="iOS build and test", run_id=42, id=56, run_attempt=2,
                        workflow_name="Native CI", labels=["macos-15-intel"], head_sha="a" * 40,
                        status="completed", conclusion="success", steps=self.steps)
        self.data = dict(total_count=2, jobs=[dict(name="Android build and test"), self.job])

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
