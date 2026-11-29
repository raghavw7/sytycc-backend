from unittest.mock import patch
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from problems.models import Problem, TestCase

from .models import Submission
from .judge_client import JudgeUnavailable, Result, execute_cases
from .service import LEASE_SECONDS, claim_job, finish_job, judge, retry_job


class JudgeFlowTests(APITestCase):
    def setUp(self):
        users = get_user_model()
        self.owner = users.objects.create_user(username="learner")
        self.other = users.objects.create_user(username="other")
        self.problem = Problem.objects.create(
            slug="sum", title="Sum", statement="Add two numbers.", difficulty="easy", is_published=True,
        )
        TestCase.objects.create(problem=self.problem, input="2 3", expected_output="5", is_example=True)
        TestCase.objects.create(problem=self.problem, input="-3 2", expected_output="-1")
        self.payload = {"problem": "sum", "language": "python", "source": "print(5)", "mode": "submit"}
        self.url = "/api/v1/submissions/"

    @patch("submissions.service.execute_cases")
    def test_submit_checks_hidden_case_and_keeps_diagnostics_private(self, runner):
        self.client.force_login(self.owner)
        created = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(created.status_code, 202)
        self.assertEqual(created.json()["status"], "queued")
        job = claim_job()
        self.assertIsNone(claim_job())
        runner.return_value.__enter__.return_value = iter([
            Result(Submission.Status.COMPLETED, "5\n"),
            Result(Submission.Status.COMPLETED, "5\n", "private details"),
        ])
        finish_job(job, judge(job))
        runner.assert_called_once_with("python", self.payload["source"], ["2 3", "-3 2"])

        detail = self.url + f"{job.pk}/"
        result = self.client.get(detail).json()
        self.assertEqual(result["status"], "wrong_answer")
        self.assertEqual((result["stdout"], result["stderr"]), ("", ""))
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(detail).status_code, 404)

    @patch("submissions.service.execute")
    def test_custom_run_returns_stdout_and_cannot_count_as_an_acceptance(self, runner):
        self.assertEqual(self.client.post(self.url, self.payload, format="json").status_code, 403)
        self.client.force_login(self.owner)
        payload = {**self.payload, "language": "javascript", "mode": "run", "custom_input": "  8 9\n"}
        created = self.client.post(self.url, payload, format="json")
        self.assertEqual(created.status_code, 202)
        job = claim_job()
        runner.return_value = [Result(Submission.Status.COMPLETED, "17\n")]
        finish_job(job, judge(job))
        runner.assert_called_once_with("javascript", payload["source"], [payload["custom_input"]])
        result = self.client.get(self.url + f"{job.pk}/").json()
        self.assertEqual((result["status"], result["stdout"]), ("completed", "17\n"))

    @patch("submissions.service.execute_cases")
    def test_cpp_accepts_when_all_results_match(self, runner):
        self.client.force_login(self.owner)
        source = "int main() {}"
        created = self.client.post(self.url, {**self.payload, "language": "cpp", "source": source}, format="json")
        self.assertEqual(created.status_code, 202)
        runner.return_value.__enter__.return_value = iter([
            Result(Submission.Status.COMPLETED, "5\n"),
            Result(Submission.Status.COMPLETED, "-1\n"),
        ])
        job = claim_job()
        finish_job(job, judge(job))
        self.assertEqual(self.client.get(self.url + f"{job.pk}/").json()["status"], "accepted")
        runner.assert_called_once_with("cpp", source, ["2 3", "-3 2"])

    @patch("submissions.service.execute_cases")
    def test_cpp_compilation_error_diagnostics_stay_private(self, runner):
        self.client.force_login(self.owner)
        runner.return_value.__enter__.return_value = iter([
            Result(Submission.Status.COMPILATION_ERROR, stderr="compiler error")
        ])
        self.assertEqual(self.client.post(self.url, {**self.payload, "language": "cpp"}, format="json").status_code, 202)
        job = claim_job()
        finish_job(job, judge(job))
        result = self.client.get(self.url + f"{job.pk}/").json()
        self.assertEqual((result["status"], result["stderr"]), ("compilation_error", ""))

    @patch("submissions.judge_client.request_json")
    def test_wrong_answer_closes_batch_without_requesting_the_second_case(self, request):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.url, self.payload, format="json").status_code, 202)
        batch_id = "a" * 32
        request.side_effect = [
            {"id": batch_id},
            {"result": {"status": "completed", "stdout": "0", "stderr": ""}},
            {"status": "closed"},
        ]

        self.assertEqual(judge(claim_job()).status, "wrong_answer")
        batch_path = f"/v1/batches/{batch_id}"
        self.assertEqual([call.args[:2] for call in request.call_args_list], [
            ("POST", "/v1/batches"), ("POST", f"{batch_path}/next"), ("DELETE", batch_path),
        ])

    @override_settings(JUDGE_URLS=("https://judge-a", "https://judge-b"))
    @patch("submissions.judge_client.next_origin", new=iter([0]))
    @patch("submissions.judge_client.request_json")
    def test_busy_judge_fails_over_and_pins_batch_to_selected_host(self, request):
        request.side_effect = [
            JudgeUnavailable("busy"),
            {"id": "a" * 32},
            {"result": {"status": "completed", "stdout": "5", "stderr": ""}},
            {"status": "closed"},
        ]
        with execute_cases("python", "print(5)", [""]) as results:
            self.assertEqual(next(results).stdout, "5")
        self.assertEqual(
            [call.kwargs["origin"] for call in request.call_args_list],
            ["https://judge-a", "https://judge-b", "https://judge-b", "https://judge-b"],
        )

    def test_retry_waits_and_stale_attempt_cannot_finish_reclaimed_job(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.url, self.payload, format="json").status_code, 202)
        first = claim_job()
        retry_job(first)
        self.assertIsNone(claim_job())

        Submission.objects.filter(pk=first.pk).update(available_at=timezone.now() - timedelta(seconds=1))
        second = claim_job()
        self.assertEqual(second.attempts, 2)
        Submission.objects.filter(pk=first.pk).update(
            started_at=timezone.now() - timedelta(seconds=LEASE_SECONDS + 1),
        )
        third = claim_job()
        self.assertEqual(third.attempts, 3)
        finish_job(second, Result(Submission.Status.WRONG_ANSWER))
        self.assertEqual(Submission.objects.get(pk=first.pk).status, Submission.Status.RUNNING)
        finish_job(third, Result(Submission.Status.ACCEPTED))
        self.assertEqual(Submission.objects.get(pk=first.pk).status, Submission.Status.ACCEPTED)
