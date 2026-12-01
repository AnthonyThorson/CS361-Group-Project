from django.shortcuts import render

from .forms import EmailLoginForm


def login_view(request):
    """Login view skeleton; leave POST behavior unimplemented for now."""
    if request.method == "GET":
        return render(request, "accounts/login.html", {"form": EmailLoginForm()})

    raise NotImplementedError
