from functools import wraps

import requests
from django.contrib import messages
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from scoreboard.api_client import api_detail, api_headers, api_url
from scoreboard.forms import (
    BranchForm,
    BranchUpdateForm,
    CreateAccountForm,
    EventCorrectionForm,
    GoalForm,
    GroundForm,
    GroundUpdateForm,
    LoginForm,
    MatchForm,
    MatchStatusForm,
    SignupForm,
    TeamForm,
    TeamUpdateForm,
    UpdateAccountForm,
)


def administrator_required(view_func):
    @wraps(view_func)
    def wrapped(request: HttpRequest, *args, **kwargs):
        if request.session.get("role") != "administrator":
            messages.error(request, "Sign in with an administrator account to continue.")
            return redirect("login")
        return view_func(request, *args, **kwargs)

    return wrapped


def role_required(role: str):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request: HttpRequest, *args, **kwargs):
            if request.session.get("role") != role:
                messages.error(request, f"Sign in with a {role} account to continue.")
                return redirect("login")
            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator


def home(request: HttpRequest) -> HttpResponse:
    matches, match_error = _fetch_public_matches()
    return render(
        request,
        "scoreboard/home.html",
        {
            "matches": matches or [],
            "scores_unavailable": matches is None,
            "match_error": match_error,
        },
    )


def _fetch_public_matches() -> tuple[list[dict] | None, str | None]:
    try:
        response = requests.get(api_url("/api/matches"), timeout=5)
    except requests.RequestException:
        return None, "The score service is unavailable. Please try again."
    if response.status_code != 200:
        return None, api_detail(response)
    try:
        matches = response.json()
    except ValueError:
        return None, "The score service returned an invalid response."
    if not isinstance(matches, list):
        return None, "The score service returned an invalid response."
    return matches, None


@require_GET
def public_match_scores(_request: HttpRequest) -> JsonResponse:
    matches, _error = _fetch_public_matches()
    if matches is None:
        return JsonResponse(
            {"detail": "Live scores are temporarily unavailable."},
            status=503,
        )
    return JsonResponse({"matches": matches})


def health(_request: HttpRequest) -> JsonResponse:
    return JsonResponse({"status": "ok"})


def _admin_get(request: HttpRequest, path: str) -> requests.Response:
    return requests.get(api_url(path), headers=api_headers(request), timeout=5)


def _admin_post(request: HttpRequest, path: str, payload: dict) -> requests.Response:
    return requests.post(api_url(path), json=payload, headers=api_headers(request), timeout=5)


def _handle_api_get_error(request: HttpRequest, response: requests.Response) -> HttpResponse | None:
    if response.status_code == 401:
        request.session.flush()
        messages.error(request, "Your session has expired. Please sign in again.")
        return redirect("login")
    if response.status_code != 200:
        messages.error(request, api_detail(response))
        return redirect("home")
    return None


def _management_page(
    request: HttpRequest,
    endpoint: str,
    template: str,
    context_key: str,
) -> HttpResponse:
    records = _management_records(request, endpoint)
    if isinstance(records, HttpResponse):
        return records
    return render(request, template, {context_key: records})


def _management_records(
    request: HttpRequest,
    endpoint: str,
) -> list[dict] | HttpResponse:
    try:
        response = _admin_get(request, endpoint)
    except requests.RequestException:
        messages.error(request, "The management service is unavailable. Please try again.")
        return []
    else:
        failure = _handle_api_get_error(request, response)
        if failure is not None:
            return failure
        return response.json()


def _handle_api_write_error(request: HttpRequest, response: requests.Response) -> bool:
    if response.status_code == 401:
        request.session.flush()
        messages.error(request, "Your session has expired. Please sign in again.")
        return True
    return False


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
                            return redirect(
                                "user_list"
                                if user["role"] == "administrator"
                                else "referee_match_list"
                                if user["role"] == "referee"
                                else "home"
                            )
                        messages.error(request, api_detail(user_response))
                elif response.status_code == 401:
                    messages.error(request, "Invalid username or password.")
                else:
                    messages.error(request, api_detail(response))
    else:
        form = LoginForm()
    return render(request, "scoreboard/login.html", {"form": form})


def signup_view(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            payload = {
                "full_name": form.cleaned_data["full_name"],
                "mobile_number": form.cleaned_data["mobile_number"],
                "password": form.cleaned_data["password"],
            }
            try:
                response = requests.post(
                    api_url("/api/auth/register"),
                    json=payload,
                    timeout=5,
                )
            except requests.RequestException:
                messages.error(request, "The sign-up service is unavailable. Please try again.")
            else:
                if response.status_code == 201:
                    messages.success(
                        request,
                        "Welcome! Your account is ready. Sign in with your mobile number.",
                    )
                    return redirect("login")
                if response.status_code == 409:
                    messages.error(
                        request,
                        "An account with this mobile number already exists. Please sign in.",
                    )
                else:
                    messages.error(request, api_detail(response))
    else:
        form = SignupForm()
    return render(request, "scoreboard/signup.html", {"form": form})


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    request.session.flush()
    messages.success(request, "You have signed out.")
    return redirect("home")


@administrator_required
def user_list(request: HttpRequest) -> HttpResponse:
    try:
        response = _admin_get(request, "/api/admin/users")
    except requests.RequestException:
        messages.error(request, "The account service is unavailable. Please try again.")
        users = []
    else:
        failure = _handle_api_get_error(request, response)
        if failure is not None:
            return failure
        users = response.json()
    return render(request, "scoreboard/users.html", {"users": users})


@administrator_required
@require_POST
def create_user(request: HttpRequest) -> HttpResponse:
    form = CreateAccountForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Please correct the account details and try again.")
        return redirect("user_list")

    try:
        response = _admin_post(request, "/api/admin/users", form.cleaned_data)
    except requests.RequestException:
        messages.error(request, "The account service is unavailable. No account was created.")
        return redirect("user_list")
    if _handle_api_write_error(request, response):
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
    if _handle_api_write_error(request, response):
        return redirect("login")
    if response.status_code == 200:
        messages.success(request, "Account updated.")
    else:
        messages.error(request, api_detail(response))
    return redirect("user_list")


@administrator_required
def ground_management(request: HttpRequest) -> HttpResponse:
    grounds = _management_records(request, "/api/admin/grounds?include_inactive=true")
    if isinstance(grounds, HttpResponse):
        return grounds
    branches = _management_records(request, "/api/admin/branches?include_inactive=true")
    if isinstance(branches, HttpResponse):
        return branches
    return render(
        request,
        "scoreboard/grounds.html",
        {
            "grounds": grounds,
            "branches": branches,
            "active_branches": [branch for branch in branches if branch["is_active"]],
        },
    )


@administrator_required
def branch_management(request: HttpRequest) -> HttpResponse:
    return _management_page(
        request,
        "/api/admin/branches?include_inactive=true",
        "scoreboard/branches.html",
        "branches",
    )


@administrator_required
@require_POST
def create_branch(request: HttpRequest) -> HttpResponse:
    form = BranchForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Please provide a valid branch name.")
        return redirect("branch_management")
    try:
        response = _admin_post(request, "/api/admin/branches", form.cleaned_data)
    except requests.RequestException:
        messages.error(request, "The management service is unavailable. No branch was created.")
        return redirect("branch_management")
    if _handle_api_write_error(request, response):
        return redirect("login")
    if response.status_code == 201:
        messages.success(request, "Branch created.")
    else:
        messages.error(request, api_detail(response))
    return redirect("branch_management")


@administrator_required
@require_POST
def update_branch(request: HttpRequest, branch_id: int) -> HttpResponse:
    form = BranchUpdateForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Please provide a valid branch name.")
        return redirect("branch_management")
    try:
        response = requests.patch(
            api_url(f"/api/admin/branches/{branch_id}"),
            json=form.cleaned_data,
            headers=api_headers(request),
            timeout=5,
        )
    except requests.RequestException:
        messages.error(request, "The management service is unavailable. No branch change was saved.")
        return redirect("branch_management")
    if _handle_api_write_error(request, response):
        return redirect("login")
    if response.status_code == 200:
        messages.success(request, "Branch updated.")
    else:
        messages.error(request, api_detail(response))
    return redirect("branch_management")


@administrator_required
@require_POST
def create_ground(request: HttpRequest) -> HttpResponse:
    branches = _management_records(request, "/api/admin/branches")
    if isinstance(branches, HttpResponse):
        return branches
    form = GroundForm(request.POST, branches=branches)
    if not form.is_valid():
        messages.error(request, "Choose an active branch and provide a valid ground name.")
        return redirect("ground_management")
    payload = form.cleaned_data
    payload["branch_id"] = int(payload["branch_id"])
    payload["description"] = payload["description"].strip() or None
    try:
        response = _admin_post(request, "/api/admin/grounds", payload)
    except requests.RequestException:
        messages.error(request, "The management service is unavailable. No ground was created.")
        return redirect("ground_management")
    if _handle_api_write_error(request, response):
        return redirect("login")
    if response.status_code == 201:
        messages.success(request, "Ground created.")
    else:
        messages.error(request, api_detail(response))
    return redirect("ground_management")


@administrator_required
@require_POST
def update_ground(request: HttpRequest, ground_id: int) -> HttpResponse:
    branches = _management_records(
        request,
        "/api/admin/branches?include_inactive=true",
    )
    if isinstance(branches, HttpResponse):
        return branches
    form = GroundUpdateForm(request.POST, branches=branches)
    if not form.is_valid():
        messages.error(request, "Choose a branch and provide a valid ground name.")
        return redirect("ground_management")
    try:
        response = requests.patch(
            api_url(f"/api/admin/grounds/{ground_id}"),
            json={
                "branch_id": int(form.cleaned_data["branch_id"]),
                "name": form.cleaned_data["name"],
                "description": form.cleaned_data["description"].strip() or None,
                "is_active": form.cleaned_data["is_active"],
            },
            headers=api_headers(request),
            timeout=5,
        )
    except requests.RequestException:
        messages.error(request, "The management service is unavailable. No ground change was saved.")
        return redirect("ground_management")
    if _handle_api_write_error(request, response):
        return redirect("login")
    if response.status_code == 200:
        messages.success(request, "Ground updated.")
    else:
        messages.error(request, api_detail(response))
    return redirect("ground_management")


@administrator_required
def team_management(request: HttpRequest) -> HttpResponse:
    teams = _management_records(request, "/api/admin/teams?include_inactive=true")
    if isinstance(teams, HttpResponse):
        return teams
    branches = _management_records(request, "/api/admin/branches?include_inactive=true")
    if isinstance(branches, HttpResponse):
        return branches
    return render(
        request,
        "scoreboard/teams.html",
        {
            "teams": teams,
            "branches": branches,
            "active_branches": [branch for branch in branches if branch["is_active"]],
        },
    )


@administrator_required
@require_POST
def create_team(request: HttpRequest) -> HttpResponse:
    branches = _management_records(request, "/api/admin/branches")
    if isinstance(branches, HttpResponse):
        return branches
    form = TeamForm(request.POST, branches=branches)
    if not form.is_valid():
        messages.error(request, "Choose an active branch and provide a valid team name.")
        return redirect("team_management")
    payload = form.cleaned_data
    payload["branch_id"] = int(payload["branch_id"])
    payload["organization"] = payload["organization"].strip() or None
    try:
        response = _admin_post(request, "/api/admin/teams", payload)
    except requests.RequestException:
        messages.error(request, "The management service is unavailable. No team was created.")
        return redirect("team_management")
    if _handle_api_write_error(request, response):
        return redirect("login")
    if response.status_code == 201:
        messages.success(request, "Team created.")
    else:
        messages.error(request, api_detail(response))
    return redirect("team_management")


@administrator_required
@require_POST
def update_team(request: HttpRequest, team_id: int) -> HttpResponse:
    branches = _management_records(
        request,
        "/api/admin/branches?include_inactive=true",
    )
    if isinstance(branches, HttpResponse):
        return branches
    form = TeamUpdateForm(request.POST, branches=branches)
    if not form.is_valid():
        messages.error(request, "Choose a branch and provide a valid team name.")
        return redirect("team_management")
    try:
        response = requests.patch(
            api_url(f"/api/admin/teams/{team_id}"),
            json={
                "branch_id": int(form.cleaned_data["branch_id"]),
                "name": form.cleaned_data["name"],
                "organization": form.cleaned_data["organization"].strip() or None,
                "is_active": form.cleaned_data["is_active"],
            },
            headers=api_headers(request),
            timeout=5,
        )
    except requests.RequestException:
        messages.error(request, "The management service is unavailable. No team change was saved.")
        return redirect("team_management")
    if _handle_api_write_error(request, response):
        return redirect("login")
    if response.status_code == 200:
        messages.success(request, "Team updated.")
    else:
        messages.error(request, api_detail(response))
    return redirect("team_management")


@administrator_required
def admin_match_list(request: HttpRequest) -> HttpResponse:
    try:
        response = _admin_get(request, "/api/admin/matches")
    except requests.RequestException:
        messages.error(request, "The match service is unavailable. Please try again.")
        matches = []
    else:
        failure = _handle_api_get_error(request, response)
        if failure is not None:
            return failure
        matches = response.json()
    return render(request, "scoreboard/admin_matches.html", {"matches": matches})


def _match_form_choices(request: HttpRequest):
    responses = [
        _admin_get(request, "/api/admin/teams/lookup"),
        _admin_get(request, "/api/admin/grounds/lookup"),
        _admin_get(request, "/api/admin/referees/lookup"),
    ]
    for response in responses:
        if response.status_code != 200:
            raise requests.HTTPError(api_detail(response), response=response)
    return {
        "teams": responses[0].json(),
        "grounds": responses[1].json(),
        "referees": responses[2].json(),
    }


def _match_form_payload(form: MatchForm) -> dict:
    payload = dict(form.cleaned_data)
    payload.update(
        {
            "home_team_id": int(payload["home_team_id"]),
            "away_team_id": int(payload["away_team_id"]),
            "ground_id": int(payload["ground_id"]),
            "referee_user_id": int(payload["referee_user_id"]),
            "scheduled_start_at": payload["scheduled_start_at"].isoformat(),
            "override_reason": payload["override_reason"].strip() or None,
        }
    )
    return payload


def _match_form_context(request: HttpRequest, choices: dict, initial: dict | None = None):
    if request.method == "POST":
        return MatchForm(request.POST, **choices)
    return MatchForm(initial=initial, **choices)


@administrator_required
def create_match(request: HttpRequest) -> HttpResponse:
    try:
        choices = _match_form_choices(request)
    except requests.HTTPError as exc:
        if exc.response is not None:
            failure = _handle_api_get_error(request, exc.response)
            if failure is not None:
                return failure
        messages.error(request, "Could not load active teams, grounds, or referees.")
        return redirect("admin_match_list")
    except requests.RequestException:
        messages.error(request, "The match setup service is unavailable. Please try again.")
        return redirect("admin_match_list")

    form = _match_form_context(request, choices)
    if request.method == "POST" and form.is_valid():
        try:
            response = _admin_post(request, "/api/admin/matches", _match_form_payload(form))
        except requests.RequestException:
            messages.error(request, "The match service is unavailable. No match was scheduled.")
            return redirect("admin_match_list")
        if _handle_api_write_error(request, response):
            return redirect("login")
        if response.status_code == 201:
            messages.success(request, "Match scheduled.")
            return redirect("admin_match_list")
        messages.error(request, api_detail(response))
    return render(request, "scoreboard/match_form.html", {"form": form})


@administrator_required
def edit_match(request: HttpRequest, match_id: int) -> HttpResponse:
    try:
        detail_response = _admin_get(request, f"/api/admin/matches/{match_id}")
        if detail_response.status_code != 200:
            failure = _handle_api_get_error(request, detail_response)
            if failure is not None:
                return failure
            return redirect("admin_match_list")
        choices = _match_form_choices(request)
    except requests.HTTPError as exc:
        if exc.response is not None:
            failure = _handle_api_get_error(request, exc.response)
            if failure is not None:
                return failure
        messages.error(request, "Could not load active teams, grounds, or referees.")
        return redirect("admin_match_list")
    except requests.RequestException:
        messages.error(request, "The match service is unavailable. Please try again.")
        return redirect("admin_match_list")

    match = detail_response.json()
    if match["status"] != "scheduled":
        messages.error(request, "Only scheduled matches can be edited.")
        return redirect("admin_match_list")
    initial = {
        "home_team_id": str(match["home_team_id"]),
        "away_team_id": str(match["away_team_id"]),
        "ground_id": str(match["ground_id"]),
        "referee_user_id": str(match["referee_user_id"]),
        "scheduled_start_at": match["scheduled_start_at"][:16],
        "scheduled_duration_minutes": match["scheduled_duration_minutes"],
    }
    form = _match_form_context(request, choices, initial)
    if request.method == "POST" and form.is_valid():
        try:
            response = requests.patch(
                api_url(f"/api/admin/matches/{match_id}"),
                json=_match_form_payload(form),
                headers=api_headers(request),
                timeout=5,
            )
        except requests.RequestException:
            messages.error(request, "The match service is unavailable. No changes were saved.")
            return redirect("admin_match_list")
        if _handle_api_write_error(request, response):
            return redirect("login")
        if response.status_code == 200:
            messages.success(request, "Scheduled match updated.")
            return redirect("admin_match_list")
        messages.error(request, api_detail(response))
    return render(
        request,
        "scoreboard/match_form.html",
        {"form": form, "is_edit": True, "match": match},
    )


@administrator_required
def admin_match_history(request: HttpRequest, match_id: int) -> HttpResponse:
    try:
        response = _admin_get(request, f"/api/admin/matches/{match_id}/audit")
    except requests.RequestException:
        messages.error(request, "The audit service is unavailable. Please try again.")
        return redirect("admin_match_list")
    failure = _handle_api_get_error(request, response)
    if failure is not None:
        return failure
    if response.status_code == 404:
        messages.error(request, api_detail(response))
        return redirect("admin_match_list")
    return render(
        request,
        "scoreboard/audit_history.html",
        {"audit_records": response.json(), "match_id": match_id},
    )


def _match_event_items(match: dict, team_choices: list[dict]) -> list[dict]:
    event_items = []
    for event in match["events"]:
        item = dict(event)
        if event["is_active"]:
            item["correction_form"] = EventCorrectionForm(
                teams=team_choices,
                initial={
                    "team_id": event["team_id"],
                    "minute": event["minute"],
                    "period": event["period"],
                },
            )
        event_items.append(item)
    return event_items


@administrator_required
def admin_match_operations(request: HttpRequest, match_id: int) -> HttpResponse:
    try:
        response = _admin_get(request, f"/api/admin/matches/{match_id}")
    except requests.RequestException:
        messages.error(request, "The match service is unavailable. Please try again.")
        return redirect("admin_match_list")
    failure = _handle_api_get_error(request, response)
    if failure is not None:
        return failure
    match = response.json()
    team_choices = [
        {"id": match["home_team_id"], "name": match["home_team_name"]},
        {"id": match["away_team_id"], "name": match["away_team_name"]},
    ]
    return render(
        request,
        "scoreboard/admin_match_operations.html",
        {
            "match": match,
            "events": _match_event_items(match, team_choices),
        },
    )


@role_required("referee")
def referee_match_list(request: HttpRequest) -> HttpResponse:
    try:
        response = _admin_get(request, "/api/referee/matches")
    except requests.RequestException:
        messages.error(request, "The match service is unavailable. Please try again.")
        matches = []
    else:
        failure = _handle_api_get_error(request, response)
        if failure is not None:
            return failure
        if response.status_code != 200:
            messages.error(request, api_detail(response))
            matches = []
        else:
            matches = response.json()
    return render(request, "scoreboard/referee_matches.html", {"matches": matches})


@role_required("referee")
def referee_match_detail(request: HttpRequest, match_id: int) -> HttpResponse:
    try:
        response = _admin_get(request, f"/api/referee/matches/{match_id}")
    except requests.RequestException:
        messages.error(request, "The match service is unavailable. Please try again.")
        return redirect("referee_match_list")
    if response.status_code == 401:
        request.session.flush()
        messages.error(request, "Your session has expired. Please sign in again.")
        return redirect("login")
    if response.status_code != 200:
        messages.error(request, api_detail(response))
        return redirect("referee_match_list")

    match = response.json()
    team_choices = [
        {"id": match["home_team_id"], "name": match["home_team_name"]},
        {"id": match["away_team_id"], "name": match["away_team_name"]},
    ]
    event_items = _match_event_items(match, team_choices)
    status_choices = {
        "scheduled": (("live", "Start match"),),
        "live": (("paused", "Pause match"), ("completed", "Finish match")),
        "paused": (("live", "Resume match"), ("completed", "Finish match")),
    }.get(match["status"], ())
    status_form = MatchStatusForm()
    status_form.fields["status"].choices = status_choices
    return render(
        request,
        "scoreboard/referee_match_detail.html",
        {
            "match": match,
            "events": event_items,
            "status_form": status_form,
            "goal_form": GoalForm(teams=team_choices),
        },
    )


def _match_operation_post(
    request: HttpRequest,
    match_id: int,
    endpoint: str,
    payload: dict,
    detail_route: str,
) -> HttpResponse:
    try:
        response = requests.post(
            api_url(endpoint),
            json=payload,
            headers=api_headers(request),
            timeout=5,
        )
    except requests.RequestException:
        messages.error(request, "The match service is unavailable. No match change was saved.")
        return redirect(detail_route, match_id=match_id)
    if response.status_code == 401:
        request.session.flush()
        messages.error(request, "Your session has expired. Please sign in again.")
        return redirect("login")
    if response.status_code in (200, 201):
        messages.success(request, "Match update saved.")
    else:
        messages.error(request, api_detail(response))
    return redirect(detail_route, match_id=match_id)


@role_required("referee")
@require_POST
def referee_update_status(request: HttpRequest, match_id: int) -> HttpResponse:
    form = MatchStatusForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose a valid match status.")
        return redirect("referee_match_detail", match_id=match_id)
    return _match_operation_post(
        request,
        match_id,
        f"/api/matches/{match_id}/status",
        form.cleaned_data,
        "referee_match_detail",
    )


@role_required("referee")
@require_POST
def referee_record_goal(request: HttpRequest, match_id: int) -> HttpResponse:
    match_response = None
    try:
        match_response = _admin_get(request, f"/api/referee/matches/{match_id}")
    except requests.RequestException:
        messages.error(request, "The match service is unavailable. No goal was recorded.")
        return redirect("referee_match_list")
    if match_response.status_code == 401:
        request.session.flush()
        messages.error(request, "Your session has expired. Please sign in again.")
        return redirect("login")
    if match_response.status_code != 200:
        messages.error(request, api_detail(match_response))
        return redirect("referee_match_list")
    match = match_response.json()
    teams = [
        {"id": match["home_team_id"], "name": match["home_team_name"]},
        {"id": match["away_team_id"], "name": match["away_team_name"]},
    ]
    form = GoalForm(request.POST, teams=teams)
    if not form.is_valid():
        messages.error(request, "Provide a valid participating team and goal time.")
        return redirect("referee_match_detail", match_id=match_id)
    payload = dict(form.cleaned_data)
    payload["team_id"] = int(payload["team_id"])
    payload["period"] = payload["period"].strip() or None
    return _match_operation_post(
        request,
        match_id,
        f"/api/matches/{match_id}/events",
        payload,
        "referee_match_detail",
    )


@role_required("referee")
@require_POST
def referee_correct_event(
    request: HttpRequest,
    match_id: int,
    event_id: int,
) -> HttpResponse:
    try:
        match_response = _admin_get(request, f"/api/referee/matches/{match_id}")
    except requests.RequestException:
        messages.error(request, "The match service is unavailable. No event change was saved.")
        return redirect("referee_match_list")
    if match_response.status_code == 401:
        request.session.flush()
        messages.error(request, "Your session has expired. Please sign in again.")
        return redirect("login")
    if match_response.status_code != 200:
        messages.error(request, api_detail(match_response))
        return redirect("referee_match_list")
    match = match_response.json()
    teams = [
        {"id": match["home_team_id"], "name": match["home_team_name"]},
        {"id": match["away_team_id"], "name": match["away_team_name"]},
    ]
    form = EventCorrectionForm(request.POST, teams=teams)
    if not form.is_valid():
        messages.error(request, "Provide a correction or removal reason and valid event details.")
        return redirect("referee_match_detail", match_id=match_id)
    cleaned = form.cleaned_data
    payload = {
        "reason": cleaned["reason"].strip(),
        "remove": cleaned["remove"],
    }
    if not cleaned["remove"]:
        if cleaned["team_id"]:
            payload["team_id"] = int(cleaned["team_id"])
        if cleaned["minute"] is not None:
            payload["minute"] = cleaned["minute"]
        if cleaned["period"]:
            payload["period"] = cleaned["period"].strip()
    return _match_operation_post(
        request,
        match_id,
        f"/api/matches/{match_id}/events/{event_id}/correction",
        payload,
        "referee_match_detail",
    )


@administrator_required
@require_POST
def admin_correct_event(
    request: HttpRequest,
    match_id: int,
    event_id: int,
) -> HttpResponse:
    try:
        match_response = _admin_get(request, f"/api/admin/matches/{match_id}")
    except requests.RequestException:
        messages.error(request, "The match service is unavailable. No event change was saved.")
        return redirect("admin_match_operations", match_id=match_id)
    if match_response.status_code == 401:
        request.session.flush()
        messages.error(request, "Your session has expired. Please sign in again.")
        return redirect("login")
    if match_response.status_code != 200:
        messages.error(request, api_detail(match_response))
        return redirect("admin_match_list")
    match = match_response.json()
    teams = [
        {"id": match["home_team_id"], "name": match["home_team_name"]},
        {"id": match["away_team_id"], "name": match["away_team_name"]},
    ]
    form = EventCorrectionForm(request.POST, teams=teams)
    if not form.is_valid():
        messages.error(request, "Provide a correction or removal reason and valid event details.")
        return redirect("admin_match_operations", match_id=match_id)
    cleaned = form.cleaned_data
    payload = {
        "reason": cleaned["reason"].strip(),
        "remove": cleaned["remove"],
    }
    if not cleaned["remove"]:
        if cleaned["team_id"]:
            payload["team_id"] = int(cleaned["team_id"])
        if cleaned["minute"] is not None:
            payload["minute"] = cleaned["minute"]
        if cleaned["period"]:
            payload["period"] = cleaned["period"].strip()
    return _match_operation_post(
        request,
        match_id,
        f"/api/matches/{match_id}/events/{event_id}/correction",
        payload,
        "admin_match_operations",
    )
