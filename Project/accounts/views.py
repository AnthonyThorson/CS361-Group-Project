from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import redirect, render

from .forms import EmailLoginForm
from .services import authenticate_user, get_dashboard_url_name


def login_view(request):
    """Handle login rendering, validation, authentication, and role routing."""
    if request.method == "POST":
        form = EmailLoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            password = form.cleaned_data["password"]
            auth_result = authenticate_user(request, email, password)

            if auth_result["status"] == "service_error":
                messages.error(
                    request,
                    "Login failed due to a system error. Please try again.",
                )
                return render(request, "accounts/login.html", {"form": form})

            if (
                auth_result["status"] == "invalid_credentials"
                or auth_result["user"] is None
            ):
                messages.error(request, "Invalid email or password.")
                return render(request, "accounts/login.html", {"form": form})

            user = auth_result["user"]
            try:
                dashboard_url = get_dashboard_url_name(user)
            except ValueError:
                messages.error(request, "Account role is invalid. Contact support.")
                return render(request, "accounts/login.html", {"form": form})

            login(request, user)
            return redirect(dashboard_url)

        messages.error(request, "Please fix the errors below.")
        return render(request, "accounts/login.html", {"form": form})

    return render(request, "accounts/login.html", {"form": EmailLoginForm()})


def admin_dashboard(request):
    return render(request, "accounts/dashboard.html", {"role": "Admin"})


def lecturer_dashboard(request):
    return render(request, "accounts/dashboard.html", {"role": "Lecturer"})


def ta_dashboard(request):
    return render(request, "accounts/dashboard.html", {"role": "TA"})


def student_dashboard(request):
    return render(request, "accounts/dashboard.html", {"role": "Student"})
