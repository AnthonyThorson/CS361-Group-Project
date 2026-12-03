from django.test import SimpleTestCase

from accounts.services import get_dashboard_url_name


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
