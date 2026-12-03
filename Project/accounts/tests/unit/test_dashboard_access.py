from django.test import SimpleTestCase

from accounts.services import user_has_role


class UserHasRoleTests(SimpleTestCase):
    def test_returns_true_only_when_authenticated_active_user_role_matches(self):
        user = type(
            "UserStub",
            (),
            {"is_authenticated": True, "is_active": True, "role": "admin"},
        )()

        self.assertTrue(user_has_role(user, "admin"))
        self.assertFalse(user_has_role(user, "student"))

    def test_returns_false_for_anonymous_inactive_or_missing_role_users(self):
        anonymous = type(
            "AnonymousStub",
            (),
            {"is_authenticated": False, "is_active": True, "role": "admin"},
        )()
        inactive = type(
            "InactiveStub",
            (),
            {"is_authenticated": True, "is_active": False, "role": "admin"},
        )()
        missing_role = type(
            "MissingRoleStub",
            (),
            {"is_authenticated": True, "is_active": True},
        )()

        self.assertFalse(user_has_role(anonymous, "admin"))
        self.assertFalse(user_has_role(inactive, "admin"))
        self.assertFalse(user_has_role(missing_role, "admin"))

    def test_returns_false_for_null_user(self):
        self.assertFalse(user_has_role(None, "admin"))
