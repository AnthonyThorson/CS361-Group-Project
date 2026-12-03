"""Direct tests of the logout session service; no HTTP client used."""

from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.backends.base import SessionBase
from django.contrib.sessions.exceptions import SessionInterrupted
from django.db import DatabaseError
from django.test import RequestFactory, SimpleTestCase

from accounts.services import end_user_session


class EndUserSessionTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().post("/logout/")
        self.request.user = AnonymousUser()
        self.request.session = SessionBase()

    @patch("accounts.services.auth_logout")
    def test_returns_true_when_logout_leaves_user_unauthenticated(self, auth_logout):
        # Django's AbstractBaseUser.is_authenticated is a read-only property.
        # Use a small stub so the test can represent pre-logout authenticated state.
        self.request.user = SimpleNamespace(is_authenticated=True)

        def clear_user(request):
            request.user = AnonymousUser()

        auth_logout.side_effect = clear_user

        result = end_user_session(self.request)

        self.assertIs(result, True)
        auth_logout.assert_called_once_with(self.request)
        self.assertFalse(self.request.user.is_authenticated)

    @patch("accounts.services.auth_logout")
    def test_returns_false_if_logout_did_not_clear_authenticated_user(self, auth_logout):
        self.request.user = SimpleNamespace(is_authenticated=True)

        result = end_user_session(self.request)

        self.assertIs(result, False)
        auth_logout.assert_called_once_with(self.request)

    @patch("accounts.services.auth_logout", side_effect=SessionInterrupted("session expired"))
    def test_session_interruption_is_logged_and_returns_false(self, auth_logout):
        with self.assertLogs("accounts.services", level="ERROR"):
            result = end_user_session(self.request)

        self.assertIs(result, False)

    @patch("accounts.services.auth_logout", side_effect=DatabaseError("database unavailable"))
    def test_database_error_is_logged_and_returns_false(self, auth_logout):
        with self.assertLogs("accounts.services", level="ERROR"):
            result = end_user_session(self.request)

        self.assertIs(result, False)

    @patch("accounts.services.auth_logout", side_effect=RuntimeError("internal detail"))
    def test_unexpected_error_is_logged_and_returns_false_without_raising(self, auth_logout):
        with self.assertLogs("accounts.services", level="ERROR"):
            result = end_user_session(self.request)

        self.assertIs(result, False)
