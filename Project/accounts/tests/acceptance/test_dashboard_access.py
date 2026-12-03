"""Client acceptance tests for role-specific dashboard authorization."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class DashboardAuthorizationAcceptanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.users = {
            role: User.objects.create_user(
                username=f"{role}@example.test",
                email=f"{role}@example.test",
                password="Safe-password-123",
                role=role,
            )
            for role in ("admin", "lecturer", "ta", "student")
        }
        cls.dashboard_names = {
            "admin": "admin_dashboard",
            "lecturer": "lecturer_dashboard",
            "ta": "ta_dashboard",
            "student": "student_dashboard",
        }

    def test_each_role_can_open_only_its_own_dashboard(self):
        for role, user in self.users.items():
            self.client.force_login(user)
            for dashboard_role, url_name in self.dashboard_names.items():
                with self.subTest(user_role=role, dashboard_role=dashboard_role):
                    response = self.client.get(reverse(url_name))
                    if role == dashboard_role:
                        self.assertEqual(response.status_code, 200)
                        self.assertContains(response, f"{user.get_role_display() if hasattr(user, 'get_role_display') else role.title()} Dashboard")
                    else:
                        self.assertEqual(response.status_code, 403)
            self.client.logout()

    def test_successful_login_redirects_to_the_role_dashboard(self):
        for role, user in self.users.items():
            with self.subTest(role=role):
                response = self.client.post(
                    reverse("login"),
                    {"email": user.email, "password": "Safe-password-123"},
                )
                self.assertRedirects(response, reverse(self.dashboard_names[role]))
                self.client.logout()

    def test_logout_redirect_is_exact_login_url_without_dashboard_next_parameter(self):
        self.client.force_login(self.users["admin"])

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("login"))
        self.assertEqual(response.url, reverse("login"))
        self.assertNotIn("next", response.url)

    def test_back_navigation_redirects_to_login_with_valid_next_parameter(self):
        self.client.force_login(self.users["admin"])
        self.client.post(reverse("logout"))

        response = self.client.get(reverse("admin_dashboard"))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"{reverse('login')}?next={reverse('admin_dashboard')}")
        login_response = self.client.get(response.url)
        self.assertEqual(login_response.status_code, 200)
