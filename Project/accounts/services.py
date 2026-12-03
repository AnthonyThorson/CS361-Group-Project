import logging

from django.contrib.auth import authenticate, logout as auth_logout

logger = logging.getLogger(__name__)


def authenticate_user(request, email: str, password: str):
    """Verify credentials and return a status/user result without raising."""
    try:
        user = authenticate(request, username=email, password=password)
        if user is not None:
            return {"status": "success", "user": user}
        return {"status": "invalid_credentials", "user": None}
    except Exception:
        logger.exception("Authentication service failed")
        return {"status": "service_error", "user": None}


def get_dashboard_url_name(user) -> str:
    """Map a valid account role to its dashboard URL name."""
    if user is None or not getattr(user, "has_valid_role", lambda: False)():
        raise ValueError("Invalid or missing user role.")

    role_routes = {
        "admin": "admin_dashboard",
        "lecturer": "lecturer_dashboard",
        "ta": "ta_dashboard",
        "student": "student_dashboard",
    }
    try:
        return role_routes[user.role]
    except (AttributeError, KeyError) as error:
        raise ValueError("Invalid or missing user role.") from error


def user_has_role(user, role: str) -> bool:
    """Return True only for an authenticated, active user with the exact role."""
    if user is None:
        return False

    is_authenticated = getattr(user, "is_authenticated", False)
    is_active = getattr(user, "is_active", True)
    user_role = getattr(user, "role", None)
    return bool(is_authenticated and is_active and user_role == role)


def end_user_session(request) -> bool:
    """End the Django-authenticated session, returning false on failure."""
    try:
        auth_logout(request)
        user = getattr(request, "user", None)
        return user is None or not user.is_authenticated
    except Exception:
        logger.exception("Unable to end authenticated session")
        return False
