from functools import wraps

import requests
from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from scoreboard.api_client import api_detail, api_headers, api_url
from scoreboard.forms import CreateAccountForm, LoginForm, UpdateAccountForm


def administrator_required(view_func):
    @wraps(view_func)
    def wrapped(request: HttpRequest, *args, **kwargs):
        if request.session.get("role") != "administrator":
            messages.error(request, "Sign in with an administrator account to continue.")
            return redirect("login")
        return view_func(request, *args, **kwargs)

    return wrapped


def home(request: HttpRequest) -> HttpResponse:
    return render(request, "scoreboard/home.html")


def health(_request: HttpRequest) -> JsonResponse:
    return JsonResponse({"status": "ok"})


def login_view(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            try:
                response = requests.post(
                    api_url("/api/auth/login"),
                    json=form.cleaned_data,
                    timeout=5,
                )
            except requests.RequestException:
                messages.error(request, "The sign-in service is unavailable. Please try again.")
            else:
                if response.status_code == 200:
                    token = response.json()["access_token"]
                    try:
                        user_response = requests.get(
                            api_url("/api/auth/me"),
                            headers={"Authorization": f"Bearer {token}"},
                            timeout=5,
                        )
                    except requests.RequestException:
                        messages.error(request, "The account service is unavailable. Please try again.")
                    else:
                        if user_response.status_code == 200:
                            user = user_response.json()
                            request.session.cycle_key()
                            request.session["access_token"] = token
                            request.session["username"] = user["username"]
                            request.session["role"] = user["role"]
                            return redirect("user_list" if user["role"] == "administrator" else "home")
                        messages.error(request, api_detail(user_response))
                elif response.status_code == 401:
                    messages.error(request, "Invalid username or password.")
                else:
                    messages.error(request, api_detail(response))
    else:
        form = LoginForm()
    return render(request, "scoreboard/login.html", {"form": form})


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    request.session.flush()
    messages.success(request, "You have signed out.")
    return redirect("home")


@administrator_required
def user_list(request: HttpRequest) -> HttpResponse:
    try:
        response = requests.get(
            api_url("/api/admin/users"),
            headers=api_headers(request),
            timeout=5,
        )
    except requests.RequestException:
        messages.error(request, "The account service is unavailable. Please try again.")
        users = []
    else:
        if response.status_code == 401:
            request.session.flush()
            messages.error(request, "Your session has expired. Please sign in again.")
            return redirect("login")
        if response.status_code == 200:
            users = response.json()
        else:
            users = []
            messages.error(request, api_detail(response))
    return render(request, "scoreboard/users.html", {"users": users})


@administrator_required
@require_POST
def create_user(request: HttpRequest) -> HttpResponse:
    form = CreateAccountForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Please correct the account details and try again.")
        return redirect("user_list")

    try:
        response = requests.post(
            api_url("/api/admin/users"),
            json=form.cleaned_data,
            headers=api_headers(request),
            timeout=5,
        )
    except requests.RequestException:
        messages.error(request, "The account service is unavailable. No account was created.")
        return redirect("user_list")

    if response.status_code == 401:
        request.session.flush()
        messages.error(request, "Your session has expired. Please sign in again.")
        return redirect("login")
    if response.status_code == 201:
        messages.success(request, "Account created.")
    else:
        messages.error(request, api_detail(response))
    return redirect("user_list")


@administrator_required
@require_POST
def update_user(request: HttpRequest, user_id: int) -> HttpResponse:
    form = UpdateAccountForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Please choose a valid role.")
        return redirect("user_list")

    try:
        response = requests.patch(
            api_url(f"/api/admin/users/{user_id}"),
            json=form.cleaned_data,
            headers=api_headers(request),
            timeout=5,
        )
    except requests.RequestException:
        messages.error(request, "The account service is unavailable. No account changes were saved.")
        return redirect("user_list")

    if response.status_code == 401:
        request.session.flush()
        messages.error(request, "Your session has expired. Please sign in again.")
        return redirect("login")
    if response.status_code == 200:
        messages.success(request, "Account updated.")
    else:
        messages.error(request, api_detail(response))
    return redirect("user_list")
