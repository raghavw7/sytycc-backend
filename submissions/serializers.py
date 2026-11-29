from rest_framework import serializers

from .models import Submission
from .judge_client import LANGUAGES


class SubmissionRequest(serializers.Serializer):
    problem = serializers.SlugField(max_length=50)
    mode = serializers.ChoiceField(choices=Submission.Mode.choices)
    language = serializers.ChoiceField(choices=LANGUAGES)
    source = serializers.CharField(max_length=16000, trim_whitespace=False)
    custom_input = serializers.CharField(max_length=16000, trim_whitespace=False, allow_blank=True, default="")

    def validate(self, data):
        for field in ("source", "custom_input"):
            try:
                data[field].encode("utf-8")
            except UnicodeEncodeError:
                raise serializers.ValidationError({field: "Use valid Unicode text."})
            if "\0" in data[field]:
                raise serializers.ValidationError({field: "Null bytes are not supported."})
        if data["mode"] == Submission.Mode.SUBMIT and data["custom_input"]:
            raise serializers.ValidationError({"custom_input": "Only Run uses custom input."})
        return data


class SubmissionResult(serializers.ModelSerializer):
    problem = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    verdict = serializers.CharField(source="get_status_display")

    class Meta:
        model = Submission
        fields = ("id", "problem", "mode", "language", "status", "verdict", "stdout", "stderr", "created_at")
