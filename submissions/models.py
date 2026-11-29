import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Submission(models.Model):
    class Mode(models.TextChoices):
        RUN = "run", "Run"
        SUBMIT = "submit", "Submit"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Run completed"
        ACCEPTED = "accepted", "Accepted"
        WRONG_ANSWER = "wrong_answer", "Wrong answer"
        COMPILATION_ERROR = "compilation_error", "Compilation error"
        RUNTIME_ERROR = "runtime_error", "Runtime error"
        TIME_LIMIT = "time_limit", "Time limit exceeded"
        OUTPUT_LIMIT = "output_limit", "Output limit exceeded"
        JUDGE_ERROR = "judge_error", "Judge unavailable"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    problem = models.ForeignKey("problems.Problem", on_delete=models.PROTECT)
    mode = models.CharField(max_length=6, choices=Mode.choices)
    language = models.CharField(max_length=16)
    source = models.TextField()
    custom_input = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    stdout = models.TextField(blank=True)
    stderr = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    available_at = models.DateTimeField(default=timezone.now)
    attempts = models.PositiveSmallIntegerField(default=0)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["status", "available_at"], name="submission_ready_idx")]
