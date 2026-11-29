from django.db import models


class Problem(models.Model):
    class Difficulty(models.TextChoices):
        EASY = "easy", "Easy"
        MEDIUM = "medium", "Medium"
        HARD = "hard", "Hard"

    slug = models.SlugField(unique=True)
    title = models.CharField(max_length=120)
    statement = models.TextField()
    difficulty = models.CharField(max_length=10, choices=Difficulty.choices)
    is_published = models.BooleanField(default=False)

    def __str__(self):
        return self.title


class TestCase(models.Model):
    problem = models.ForeignKey(Problem, on_delete=models.CASCADE, related_name="test_cases")
    input = models.TextField(blank=True)
    expected_output = models.TextField(blank=True)
    is_example = models.BooleanField(
        default=False, help_text="Show this case on the public problem page."
    )

    class Meta:
        ordering = ["id"]
