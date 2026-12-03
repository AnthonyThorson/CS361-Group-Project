"""Direct tests of the logout session service; no HTTP client used."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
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
        user = get_user_model()(username="logout-user")
        user.is_authenticated = True
        self.request.user = user

        def clear_user(request):
            request.user = AnonymousUser()

        auth_logout.side_effect = clear_user

        result = end_user_session(self.request)

        self.assertIs(result, True)
        auth_logout.assert_called_once_with(self.request)
        self.assertFalse(self.request.user.is_authenticated)

    @patch("accounts.services.auth_logout")
    def test_returns_false_if_logout_did_not_clear_authenticated_user(self, auth_logout):
        user = get_user_model()(username="still-authenticated")
        user.is_authenticated = True
        self.request.user = user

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
