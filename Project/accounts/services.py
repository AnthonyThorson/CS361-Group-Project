import logging

from django.contrib.auth import authenticate
from django.db import DatabaseError

logger = logging.getLogger(__name__)


def authenticate_user(request, email: str, password: str):
    """Verify credentials and return a status/user result without raising."""
    try:
        user = authenticate(request, username=email, password=password)
        if user is not None:
            return {"status": "success", "user": user}
        return {"status": "invalid_credentials", "user": None}
    except (DatabaseError, Exception) as error:
        logger.exception("Authentication service failed: %s", error)
        return {"status": "service_error", "user": None}


def get_dashboard_url_name(user) -> str:
    """Map a valid account role to its dashboard URL name."""
    if user is None or not hasattr(user, "has_valid_role") or not user.has_valid_role():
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
