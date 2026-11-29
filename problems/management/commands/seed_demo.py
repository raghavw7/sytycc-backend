from django.core.management.base import BaseCommand
from django.db import transaction

from problems.models import Problem, TestCase


class Command(BaseCommand):
    help = "Create the demo problem if it does not exist."

    @transaction.atomic
    def handle(self, *args, **options):
        statement = "Read two space-separated integers and print their sum."
        original_statement = statement + "\n\nExample input: 2 3\nExample output: 5"
        problem, created = Problem.objects.select_for_update().get_or_create(
            slug="sum-two-integers",
            defaults={
                "title": "Sum Two Integers",
                "statement": statement,
                "difficulty": Problem.Difficulty.EASY,
                "is_published": True,
            },
        )
        if not created and problem.statement != original_statement:
            return
        if not created:
            problem.statement = statement
            problem.save(update_fields=["statement"])
        TestCase.objects.get_or_create(
            problem=problem, input="2 3", expected_output="5", is_example=True
        )
        TestCase.objects.get_or_create(
            problem=problem, input="-4 1", expected_output="-3", is_example=False
        )
