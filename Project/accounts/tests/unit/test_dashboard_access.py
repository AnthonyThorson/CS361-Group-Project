from unittest.mock import patch

from django.test import SimpleTestCase

from accounts.services import user_has_role


class UserHasRoleTests(SimpleTestCase):
    def test_returns_true_only_when_authenticated_user_role_matches(self):
        user = type("UserStub", (), {"is_authenticated": True, "role": "admin"})()

        self.assertTrue(user_has_role(user, "admin"))
        self.assertFalse(user_has_role(user, "student"))

    def test_returns_false_for_anonymous_users_and_missing_roles(self):
        anonymous = type("AnonymousStub", (), {"is_authenticated": False, "role": "admin"})()
        missing_role = type("UserStub", (), {"is_authenticated": True})()

        self.assertFalse(user_has_role(anonymous, "admin"))
        self.assertFalse(user_has_role(missing_role, "admin"))

    def test_returns_false_for_null_user(self):
        self.assertFalse(user_has_role(None, "admin"))
