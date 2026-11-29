from django.db.models import Prefetch
from rest_framework import viewsets
from rest_framework.permissions import AllowAny

from .models import Problem, TestCase
from .serializers import ProblemSerializer


class ProblemViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = (
        Problem.objects.filter(is_published=True)
        .order_by("title", "slug")
        .prefetch_related(
            Prefetch("test_cases", queryset=TestCase.objects.filter(is_example=True), to_attr="public_examples")
        )
    )
    serializer_class = ProblemSerializer
    permission_classes = (AllowAny,)
    lookup_field = "slug"
