import logging
import time
from http.client import HTTPException

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from submissions.models import Submission
from submissions.judge_client import JudgeUnavailable, Result
from submissions.service import claim_job, finish_job, judge, retry_job

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Consume judging jobs from the database."

    def handle(self, *args, **options):
        while True:
            close_old_connections()
            job = claim_job()
            if job is None:
                time.sleep(1)
                continue
            try:
                result = judge(job)
            except (JudgeUnavailable, OSError, HTTPException) as exc:
                logger.warning("Retrying judge job %s after %s", job.pk, type(exc).__name__)
                retry_job(job)
                continue
            except Exception:
                logger.exception("Judge job %s failed", job.pk)
                result = Result(Submission.Status.JUDGE_ERROR)
            finish_job(job, result)
