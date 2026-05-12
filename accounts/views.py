from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return _post_login_redirect(request.user)
    error = None
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None and user.is_active:
            login(request, user)
            return _post_login_redirect(user)
        error = "Invalid credentials or inactive account."
    return render(request, "auth/login.html", {"error": error})

@login_required
def logout_view(request):
    logout(request)
    return redirect("accounts:login")

def _post_login_redirect(user):
    if user.is_staff:
        return redirect("admin_panel:dashboard")
    return redirect("dashboard:home")