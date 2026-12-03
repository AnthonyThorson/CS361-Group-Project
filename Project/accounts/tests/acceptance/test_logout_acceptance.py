"""Client-level logout acceptance scenarios for PB-02."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse


class LogoutAcceptanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="logout-user@example.test",
            email="logout-user@example.test",
            password="Safe-password-123",
            role="student",
        )

    def test_authenticated_user_sees_post_logout_control(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("student_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'action="/logout/"')
        self.assertContains(response, 'method="post"')
        self.assertContains(response, "csrfmiddlewaretoken")

    def test_successful_post_ends_session_and_redirects_to_login(self):
        self.client.force_login(self.user)
        self.assertIn("_auth_user_id", self.client.session)

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

        protected_response = self.client.get(reverse("student_dashboard"))
        self.assertRedirects(
            protected_response,
            f"{reverse('login')}?next={reverse('student_dashboard')}",
            fetch_redirect_response=False,
        )

    def test_logout_requires_post(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("logout"))

        self.assertEqual(response.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

    def test_logout_post_requires_csrf_token(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.user)

        response = browser.post(reverse("logout"))

        self.assertEqual(response.status_code, 403)
        self.assertIn("_auth_user_id", browser.session)

    def test_logout_failure_shows_safe_error_and_does_not_claim_session_ended(self):
        self.client.force_login(self.user)

        with patch("accounts.views.end_user_session", return_value=False):
            response = self.client.post(reverse("logout"))

        self.assertEqual(response.status_code, 500)
        self.assertTemplateUsed(response, "accounts/logout_error.html")
        self.assertContains(response, "Logout could not be completed.", status_code=500)
        self.assertContains(response, "Your session may still be active", status_code=500)
        self.assertContains(response, "try logging out again", status_code=500)
        self.assertContains(response, 'action="/logout/"', status_code=500)
        self.assertIn("_auth_user_id", self.client.session)
        self.assertNotContains(response, "Traceback", status_code=500)
        self.assertNotContains(response, "Safe-password-123", status_code=500)

    def test_protected_page_requires_authentication_and_is_not_cacheable(self):
        protected_url = reverse("protected_view_example")

        anonymous_response = self.client.get(protected_url)
        self.assertEqual(anonymous_response.status_code, 302)
        self.assertIn(reverse("login"), anonymous_response.url)

        self.client.force_login(self.user)
        authenticated_response = self.client.get(protected_url)
        self.assertEqual(authenticated_response.status_code, 200)
        self.assertIn("no-store", authenticated_response["Cache-Control"])
        self.assertContains(authenticated_response, self.user.email)

    def test_logout_post_with_csrf_token_clears_session_and_back_sensitive_page_is_no_store(self):
        browser = Client(enforce_csrf_checks=True)
        login_page = browser.get(reverse("login"))
        csrf_token = login_page.cookies["csrftoken"].value
        browser.force_login(self.user)

        protected_response = browser.get(reverse("protected_view_example"))
        self.assertIn("no-store", protected_response["Cache-Control"])

        response = browser.post(
            reverse("logout"),
            {"csrfmiddlewaretoken": csrf_token},
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", browser.session)

        after_logout = browser.get(reverse("protected_view_example"))
        self.assertEqual(after_logout.status_code, 302)
        self.assertIn(reverse("login"), after_logout.url)
