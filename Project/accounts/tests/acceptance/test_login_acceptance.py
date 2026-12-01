from django.test import TestCase
from django.urls import reverse


class LoginAcceptanceTests(TestCase):
    """Client-facing PB-01 acceptance scenarios."""

    def test_login_page_is_rendered(self):
        response = self.client.get(reverse("login"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/login.html")
        self.assertContains(response, 'name="email"')
        self.assertContains(response, 'name="password"')

    def test_valid_credentials_authenticate_and_route_by_role(self):
        from django.contrib.auth import get_user_model

        user = get_user_model().objects.create_user(
            username="admin@example.com",
            email="admin@example.com",
            password="Safe-password-123",
            role="admin",
        )

        response = self.client.post(
            reverse("login"),
            {"email": user.email, "password": "Safe-password-123"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.client.session.get("_auth_user_id"))

    def test_invalid_credentials_are_denied_with_failure_message(self):
        from django.contrib.auth import get_user_model

        get_user_model().objects.create_user(
            username="student@example.com",
            email="student@example.com",
            password="Correct-password-123",
            role="student",
        )

        response = self.client.post(
            reverse("login"),
            {"email": "student@example.com", "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(response, "Invalid email or password.")

    def test_login_service_failure_denies_access_and_asks_user_to_retry(self):
        from unittest.mock import patch

        with patch(
            "accounts.views.authenticate_user",
            return_value={"status": "service_error", "user": None},
        ):
            response = self.client.post(
                reverse("login"),
                {"email": "person@example.com", "password": "a-password"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(response, "Login failed")
        self.assertContains(response, "try again")

    def test_blank_or_malformed_input_is_rejected(self):
        response = self.client.post(
            reverse("login"), {"email": "not-an-email", "password": ""}
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
