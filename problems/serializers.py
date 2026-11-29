from rest_framework import serializers

from .models import Problem, TestCase


class ExampleSerializer(serializers.ModelSerializer):
    class Meta:
        model = TestCase
        fields = ("input", "expected_output")


class ProblemSerializer(serializers.ModelSerializer):
    examples = ExampleSerializer(source="public_examples", many=True, read_only=True)

    class Meta:
        model = Problem
        fields = ("slug", "title", "statement", "difficulty", "examples")
