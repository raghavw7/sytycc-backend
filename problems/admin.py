from django import forms
from django.contrib import admin

from .models import Problem, TestCase


class TestCaseForm(forms.ModelForm):
    input = forms.CharField(required=False, strip=False, widget=forms.Textarea)
    expected_output = forms.CharField(required=False, strip=False, widget=forms.Textarea)

    class Meta:
        model = TestCase
        fields = ("input", "expected_output", "is_example")


class TestCaseInline(admin.StackedInline):
    model = TestCase
    form = TestCaseForm
    extra = 0


@admin.register(Problem)
class ProblemAdmin(admin.ModelAdmin):
    inlines = (TestCaseInline,)
    list_display = ("title", "difficulty", "is_published")
    list_filter = ("difficulty", "is_published")
    prepopulated_fields = {"slug": ("title",)}
