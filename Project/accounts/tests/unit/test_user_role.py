from django.test import SimpleTestCase

from accounts.models import User


class UserRoleTests(SimpleTestCase):
    def test_supported_roles_are_valid(self):
        for role in ("admin", "lecturer", "ta", "student"):
            with self.subTest(role=role):
                self.assertTrue(User(role=role).has_valid_role())

    def test_missing_or_unsupported_role_is_invalid(self):
        for role in ("", "unknown", None):
            with self.subTest(role=role):
                self.assertFalse(User(role=role).has_valid_role())
