from django.contrib.auth import get_user_model
from django.test import Client, TestCase


class AccountSessionTests(TestCase):
    def test_registration_login_and_logout_require_csrf_and_update_session(self):
        client = Client(enforce_csrf_checks=True)
        base = "/api/v1/accounts/"
        payload = {
            "username": "learner",
            "password": "strong-test-passphrase",
            "password_confirmation": "strong-test-passphrase",
        }
        self.assertEqual(client.post(base + "register/", payload, content_type="application/json").status_code, 403)
        token = client.get(base + "session/").json()["csrf_token"]

        def post(action, data, csrf_token):
            return client.post(
                base + action + "/", data, content_type="application/json",
                HTTP_X_CSRFTOKEN=csrf_token, HTTP_ORIGIN="http://testserver",
            )

        registered = post("register", payload, token)
        self.assertEqual(registered.status_code, 201)
        self.assertEqual(registered.json()["user"], {"username": "learner"})
        self.assertTrue(get_user_model().objects.get(username="learner").check_password(payload["password"]))

        self.assertEqual(post("logout", {}, token).status_code, 403)
        signed_out = post("logout", {}, registered.json()["csrf_token"])
        self.assertIsNone(signed_out.json()["user"])
        token = signed_out.json()["csrf_token"]

        self.assertEqual(post("login", {**payload, "password": "wrong"}, token).status_code, 400)
        signed_in = post("login", payload, token)
        self.assertEqual(signed_in.status_code, 200)
        self.assertEqual(client.get(base + "session/").json()["user"], {"username": "learner"})
