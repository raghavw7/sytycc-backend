from django.db import migrations


def seed_existing_demo(apps, schema_editor):
    problems = apps.get_model("problems", "Problem")
    test_cases = apps.get_model("problems", "TestCase")
    database = schema_editor.connection.alias
    problem = problems.objects.using(database).filter(
        slug="sum-two-integers",
        statement="Read two space-separated integers and print their sum.",
    ).first()
    if problem is not None and not test_cases.objects.using(database).filter(
        problem_id=problem.pk, is_example=False
    ).exists():
        test_cases.objects.using(database).create(
            problem_id=problem.pk, input="-4 1", expected_output="-3", is_example=False
        )


class Migration(migrations.Migration):
    dependencies = [("problems", "0002_testcase")]
    operations = [migrations.RunPython(seed_existing_demo, migrations.RunPython.noop)]
