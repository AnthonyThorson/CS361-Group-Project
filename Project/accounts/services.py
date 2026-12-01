"""Authentication and role-routing service skeletons."""


def authenticate_user(request, email: str, password: str):
    """Verify credentials and return a service result."""
    raise NotImplementedError


def get_dashboard_url_name(user) -> str:
    """Map a valid account role to a dashboard URL name."""
    raise NotImplementedError
