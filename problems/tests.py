from rest_framework.test import APITestCase

from .models import Problem, TestCase


class ProblemVisibilityTests(APITestCase):
    def test_public_api_exposes_only_examples(self):
        problem = Problem.objects.create(
            slug="sum", title="Sum", statement="Add two numbers", difficulty="easy", is_published=True,
        )
        TestCase.objects.create(problem=problem, input="2 3", expected_output="5", is_example=True)
        TestCase.objects.create(problem=problem, input="-2 -3", expected_output="-5")
        expected = [{"input": "2 3", "expected_output": "5"}]
        self.assertEqual(self.client.get("/api/v1/problems/").json()[0]["examples"], expected)
        self.assertEqual(self.client.get("/api/v1/problems/sum/").json()["examples"], expected)

    def test_unpublished_problems_are_excluded_from_list_and_detail(self):
        for slug, published in [("public", True), ("draft", False)]:
            Problem.objects.create(
                slug=slug, title=slug, statement="Sample", difficulty="easy",
                is_published=published,
            )

        response = self.client.get("/api/v1/problems/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["slug"] for item in response.json()], ["public"])
        self.assertEqual(self.client.get("/api/v1/problems/public/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/problems/draft/").status_code, 404)
