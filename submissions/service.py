from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from problems.models import TestCase

from .models import Submission
from .judge_client import LANGUAGES, MAX_CASES, Result, execute, execute_cases

Status = Submission.Status
LEASE_SECONDS = 120
MAX_ATTEMPTS = 8


@transaction.atomic
def claim_job():
    now = timezone.now()
    stale = Submission.objects.filter(
        status=Status.RUNNING, started_at__lt=now - timedelta(seconds=LEASE_SECONDS)
    )
    stale.filter(attempts__gte=MAX_ATTEMPTS).update(status=Status.JUDGE_ERROR, finished_at=now)
    stale.filter(attempts__lt=MAX_ATTEMPTS).update(
        status=Status.QUEUED, started_at=None, available_at=now,
    )
    job = (
        Submission.objects.select_for_update(skip_locked=True)
        .filter(status=Status.QUEUED, available_at__lte=now)
        .order_by("available_at", "created_at", "id")
        .first()
    )
    if job is not None:
        job.status = Status.RUNNING
        job.started_at = now
        job.attempts += 1
        job.save(update_fields=["status", "started_at", "attempts"])
    return job


def judge(job):
    if job.language not in LANGUAGES:
        return Result(Status.JUDGE_ERROR)
    if job.mode == Submission.Mode.RUN:
        return execute(job.language, job.source, [job.custom_input])[0]

    cases = list(TestCase.objects.filter(problem_id=job.problem_id)
                 .values_list("input", "expected_output")[:MAX_CASES + 1])
    if not 0 < len(cases) <= MAX_CASES:
        return Result(Status.JUDGE_ERROR)
    with execute_cases(job.language, job.source, [stdin for stdin, _ in cases]) as results:
        for _, expected_output in cases:
            outcome = next(results, None)
            if outcome is None:
                return Result(Status.JUDGE_ERROR)
            if outcome.status != Status.COMPLETED:
                return Result(outcome.status)
            if outcome.stdout.split() != expected_output.split():
                return Result(Status.WRONG_ANSWER)
    return Result(Status.ACCEPTED)


def finish_job(job, result):
    active_attempt(job).update(
        status=result.status,
        stdout=result.stdout,
        stderr=result.stderr,
        finished_at=timezone.now(),
    )


def retry_job(job):
    if job.attempts >= MAX_ATTEMPTS:
        finish_job(job, Result(Status.JUDGE_ERROR))
        return
    delay = min(15, 2 ** job.attempts)
    active_attempt(job).update(
        status=Status.QUEUED,
        started_at=None,
        available_at=timezone.now() + timedelta(seconds=delay),
    )


def active_attempt(job):
    return Submission.objects.filter(
        pk=job.pk, status=Status.RUNNING, started_at=job.started_at, attempts=job.attempts,
    )
