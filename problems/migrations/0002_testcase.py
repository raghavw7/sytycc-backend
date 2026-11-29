import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("problems", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="TestCase",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("input", models.TextField(blank=True)),
                ("expected_output", models.TextField(blank=True)),
                ("is_example", models.BooleanField(default=False, help_text="Show this case on the public problem page.")),
                ("problem", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="test_cases", to="problems.problem")),
            ],
            options={"ordering": ["id"]},
        ),
    ]
