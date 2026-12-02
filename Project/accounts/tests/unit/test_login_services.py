from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase

from accounts.services import authenticate_user, get_dashboard_url_name


class AuthenticateUserTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().post("/login/")

    @patch("accounts.services.authenticate")
    def test_valid_credentials_return_success_and_user(self, authenticate):
        user = object()
        authenticate.return_value = user

        result = authenticate_user(self.request, "person@example.com", "secret")

        self.assertEqual(result, {"status": "success", "user": user})
        authenticate.assert_called_once_with(
            self.request, username="person@example.com", password="secret"
        )

    @patch("accounts.services.authenticate", return_value=None)
    def test_invalid_credentials_return_invalid_credentials(self, authenticate):
        result = authenticate_user(self.request, "person@example.com", "wrong")

        self.assertEqual(result, {"status": "invalid_credentials", "user": None})


class DashboardUrlNameTests(SimpleTestCase):
    def test_each_supported_role_maps_to_its_dashboard(self):
        expected = {
            "admin": "admin_dashboard",
            "lecturer": "lecturer_dashboard",
            "ta": "ta_dashboard",
            "student": "student_dashboard",
        }
        for role, url_name in expected.items():
            with self.subTest(role=role):
                user = type(
                    "UserStub",
                    (),
                    {"role": role, "has_valid_role": lambda self: True},
                )()
                self.assertEqual(get_dashboard_url_name(user), url_name)

    def test_missing_or_invalid_role_raises_value_error(self):
        invalid_user = type(
            "UserStub", (), {"role": "unknown", "has_valid_role": lambda self: False}
        )()

        with self.assertRaises(ValueError):
            get_dashboard_url_name(invalid_user)
        with self.assertRaises(ValueError):
            get_dashboard_url_name(None)
