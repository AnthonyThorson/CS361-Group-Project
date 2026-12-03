from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import EmailLoginForm
from .services import authenticate_user, end_user_session, get_dashboard_url_name, user_has_role


def login_view(request):
    """Handle login rendering, validation, authentication, and role routing."""
    if request.method == "POST":
        form = EmailLoginForm(request.POST)
        if form.is_valid():
            auth_result = authenticate_user(
                request,
                form.cleaned_data["email"],
                form.cleaned_data["password"],
            )

            if auth_result["status"] == "service_error":
                messages.error(request, "Login failed due to a system error. Please try again.")
                return render(request, "accounts/login.html", {"form": form})

            if auth_result["status"] != "success" or auth_result["user"] is None:
                messages.error(request, "Invalid email or password.")
                return render(request, "accounts/login.html", {"form": form})

            user = auth_result["user"]
            try:
                dashboard_url = get_dashboard_url_name(user)
            except ValueError:
                messages.error(request, "Account role is invalid. Contact support.")
                return render(request, "accounts/login.html", {"form": form})

            login(request, user)

            # Login is also reached from a protected URL through ?next=.
            # Always route an authenticated account to its own role dashboard.
            # This prevents a user from being sent to a dashboard for a wrong role.
            next_url = request.POST.get("next")
            if next_url:
                # Only internal dashboard URLs are eligible for next handling.
                allowed_dashboards = {
                    "admin": "admin_dashboard",
                    "lecturer": "lecturer_dashboard",
                    "ta": "ta_dashboard",
                    "student": "student_dashboard",
                }
                expected_url_name = allowed_dashboards.get(user.role)
                if expected_url_name:
                    return redirect(expected_url_name)

            return redirect(dashboard_url)

        messages.error(request, "Please fix the errors below.")
        return render(request, "accounts/login.html", {"form": form})

    form = EmailLoginForm()
    return render(request, "accounts/login.html", {"form": form, "next": request.GET.get("next", "")})


@require_POST
def logout_view(request):
    """End the authenticated session on POST or render a safe retry page."""
    if end_user_session(request):
        return redirect("login")

    return render(
        request,
        "accounts/logout_error.html",
        status=500,
        context={
            "error_message": "Logout could not be completed.",
            "session_status": "Your session may still be active until logout succeeds.",
            "retry_action": "Please try logging out again.",
        },
    )


def _role_dashboard_or_login(request, role: str):
    """Treat wrong-role and anonymous dashboard access as unauthenticated."""
    if not request.user.is_authenticated:
        return redirect(f"/login/?next={request.path}")
    if not user_has_role(request.user, role):
        return redirect(f"/login/?next={request.path}")
    return None


@never_cache
def admin_dashboard(request):
    denied = _role_dashboard_or_login(request, "admin")
    if denied:
        return denied
    return render(request, "accounts/dashboard_admin.html", {"role": "Admin"})


@never_cache
def lecturer_dashboard(request):
    denied = _role_dashboard_or_login(request, "lecturer")
    if denied:
        return denied
    return render(request, "accounts/dashboard_lecturer.html", {"role": "Lecturer"})


@never_cache
def ta_dashboard(request):
    denied = _role_dashboard_or_login(request, "ta")
    if denied:
        return denied
    return render(request, "accounts/dashboard_ta.html", {"role": "TA"})


@never_cache
def student_dashboard(request):
    denied = _role_dashboard_or_login(request, "student")
    if denied:
        return denied
    return render(request, "accounts/dashboard_student.html", {"role": "Student"})
