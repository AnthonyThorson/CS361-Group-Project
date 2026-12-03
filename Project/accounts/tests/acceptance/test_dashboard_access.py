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
        cls.dashboard_titles = {
            "admin": "Admin Dashboard",
            "lecturer": "Lecturer Dashboard",
            "ta": "TA Dashboard",
            "student": "Student Dashboard",
        }

    def test_each_role_can_open_only_its_own_dashboard(self):
        for role, user in self.users.items():
            self.client.force_login(user)
            for dashboard_role, url_name in self.dashboard_names.items():
                with self.subTest(user_role=role, dashboard_role=dashboard_role):
                    response = self.client.get(reverse(url_name))
                    if role == dashboard_role:
                        self.assertEqual(response.status_code, 200)
                        self.assertContains(response, self.dashboard_titles[role])
                    else:
                        self.assertRedirects(
                            response,
                            f"{reverse('login')}?next={reverse(url_name)}",
                            fetch_redirect_response=False,
                        )
            self.client.logout()

    def test_wrong_role_dashboard_does_not_expose_a_403_or_dashboard_content(self):
        lecturer = self.users["lecturer"]
        self.client.force_login(lecturer)

        for url_name in ("admin_dashboard", "ta_dashboard", "student_dashboard"):
            response = self.client.get(reverse(url_name))
            self.assertEqual(response.status_code, 302)
            self.assertNotEqual(response.status_code, 403)
            self.assertIn(reverse("login"), response.url)

    def test_successful_login_redirects_to_the_role_dashboard(self):
        for role, user in self.users.items():
            with self.subTest(role=role):
                response = self.client.post(
                    reverse("login"),
                    {"email": user.email, "password": "Safe-password-123"},
                )
                self.assertRedirects(response, reverse(self.dashboard_names[role]))
                self.client.logout()

    def test_login_routes_user_to_their_role_when_next_is_a_wrong_dashboard(self):
        student = self.users["student"]

        response = self.client.post(
            reverse("login"),
            {
                "email": student.email,
                "password": "Safe-password-123",
                "next": reverse("admin_dashboard"),
            },
        )

        self.assertRedirects(response, reverse("student_dashboard"))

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

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('admin_dashboard')}",
            fetch_redirect_response=False,
        )
