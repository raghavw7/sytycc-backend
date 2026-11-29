from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from problems.models import Problem

from .models import Submission
from .serializers import SubmissionRequest, SubmissionResult


class SubmissionCreate(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SubmissionRequest

    @transaction.atomic
    def post(self, request):
        form = self.get_serializer(data=request.data)
        form.is_valid(raise_exception=True)
        problem = get_object_or_404(Problem, slug=form.validated_data["problem"], is_published=True)
        fields = {**form.validated_data, "problem": problem}
        if fields["mode"] == Submission.Mode.SUBMIT and not problem.test_cases.exists():
            return Response({"detail": "This problem has no judging cases yet."}, status=409)

        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        if Submission.objects.filter(
            user=request.user, status__in=[Submission.Status.QUEUED, Submission.Status.RUNNING]
        ).count() >= 3:
            return Response({"detail": "Wait for a pending job to finish before trying again."}, status=429)

        submission = Submission.objects.create(user=request.user, **fields)
        return Response(SubmissionResult(submission).data, status=status.HTTP_202_ACCEPTED)


class SubmissionDetail(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SubmissionResult

    def get_queryset(self):
        return Submission.objects.filter(user=self.request.user).select_related("problem")
