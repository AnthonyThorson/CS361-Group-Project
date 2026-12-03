
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render

from .forms import CreateStaffAccountForm, EmailLoginForm
from .services import authenticate_user, get_dashboard_url_name


User = get_user_model()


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


@login_required
def create_staff_account(request):
    """Allow administrators to create Instructor and TA accounts."""

    # Only superusers can create staff accounts.
    if not request.user.is_superuser:
        return HttpResponseForbidden(
            "You are not authorized to create staff accounts."
        )

    if request.method == "POST":
        form = CreateStaffAccountForm(request.POST)

        if form.is_valid():
            name = form.cleaned_data["name"]
            email = form.cleaned_data["email"]
            role = form.cleaned_data["role"]

            if role == "instructor":
                group_name = "Instructor"
                user_role = User.Role.LECTURER
            else:
                group_name = "TA"
                user_role = User.Role.TA

            try:
                with transaction.atomic():
                    group, _ = Group.objects.get_or_create(name=group_name)

                    user = User.objects.create_user(
                        username=email,
                        email=email,
                        first_name=name,
                        role=user_role,
                        is_staff=True,
                    )

                    user.set_unusable_password()
                    user.save()
                    user.groups.add(group)

                messages.success(
                    request,
                    f"{group_name} account created successfully.",
                )
                return redirect("admin_dashboard")

            except Exception:
                messages.error(
                    request,
                    "Account creation failed. Please try again.",
                )

        else:
            messages.error(request, "Please correct the errors below.")

    else:
        form = CreateStaffAccountForm()

    return render(
        request,
        "accounts/staff/create_staff_account.html",
        {"form": form},
    )
