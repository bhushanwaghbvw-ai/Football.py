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
    CompetitionCreateForm,
    CompetitionTeamForm,
    CreateAccountForm,
    EventCorrectionForm,
    GoalForm,
    GroundForm,
    GroundUpdateForm,
    LoginForm,
    MatchForm,
    MatchResultForm,
    MatchStatusForm,
    SignupForm,
    TeamForm,
    TeamUpdateForm,
    TournamentCreateForm,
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


PUBLIC_FILTERS = ("tournament_id", "sport", "branch_id", "ground_id", "status", "team")


def _dashboard_filters(query) -> dict[str, str]:
    return {
        key: value
        for key in PUBLIC_FILTERS
        if (value := query.get(key, "").strip())
    }


def _fetch_public_matches(
    filters: dict[str, str] | None = None,
) -> tuple[list[dict] | None, str | None]:
    try:
        response = requests.get(
            api_url("/api/matches"),
            params=filters or {},
            timeout=5,
        )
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
    return [_with_result_display(match) for match in matches], None


@require_GET
def public_match_scores(request: HttpRequest) -> JsonResponse:
    matches, error = _fetch_public_matches(_dashboard_filters(request.GET))
    if matches is None:
        return JsonResponse(
            {"detail": error or "Live scores are temporarily unavailable."},
            status=503,
        )
    return JsonResponse({"matches": matches})


def _fetch_dashboard_options() -> tuple[dict | None, str | None]:
    try:
        response = requests.get(api_url("/api/dashboard/options"), timeout=5)
    except requests.RequestException:
        return None, "Dashboard filters are temporarily unavailable."
    if response.status_code != 200:
        return None, api_detail(response)
    try:
        options = response.json()
    except ValueError:
        return None, "The dashboard filter service returned an invalid response."
    required = {"branches", "grounds", "tournaments", "sports", "statuses"}
    if not isinstance(options, dict) or not required.issubset(options):
        return None, "The dashboard filter service returned an invalid response."
    return options, None


def _with_result_display(match: dict) -> dict:
    result = match.get("result")
    sport = match.get("sport")
    if sport == "tennis" and isinstance(result, dict):
        label = ", ".join(
            f"{item['home_games']}-{item['away_games']}"
            + (
                f" ({item['home_tiebreak_points']}-{item['away_tiebreak_points']})"
                if item.get("home_tiebreak_points") is not None
                else ""
            )
            for item in result.get("sets", [])
        )
    elif sport == "chess" and isinstance(result, dict):
        label = {
            "home_win": f"{match['home_team_name']} won",
            "draw": "Draw",
            "away_win": f"{match['away_team_name']} won",
        }.get(result.get("outcome"), "Result pending")
    elif sport == "cricket" and isinstance(result, dict):
        team_names = {
            match.get("home_team_id"): match.get("home_team_name", "Home"),
            match.get("away_team_id"): match.get("away_team_name", "Away"),
        }
        innings_label = "; ".join(
            f"{team_names.get(item.get('team_id'), 'Team')}: "
            f"{item.get('runs')}/{item.get('wickets')} "
            f"({item.get('overs')}.{item.get('balls')} ov)"
            for item in result.get("innings", [])
        )
        outcome = {
            "home_win": f"{match.get('home_team_name', 'Home')} won",
            "draw": "Draw",
            "away_win": f"{match.get('away_team_name', 'Away')} won",
            "no_result": "No result",
        }.get(result.get("outcome"), "Outcome pending")
        label = f"{innings_label} - {outcome}"
    else:
        label = f"{match.get('home_score', 0)} - {match.get('away_score', 0)}"
    return {**match, "result_display": label}


def _match_result_form(match: dict) -> MatchResultForm | None:
    if match.get("sport") not in {"tennis", "chess", "cricket"}:
        return None
    has_result = match.get("result") is not None
    if match.get("status") not in {"live", "paused"} and not (
        match.get("status") == "completed" and has_result
    ):
        return None
    return MatchResultForm(
        sport=match["sport"],
        home_team_id=match["home_team_id"],
        away_team_id=match["away_team_id"],
        home_team_name=match["home_team_name"],
        away_team_name=match["away_team_name"],
        has_result=has_result,
    )


def home(request: HttpRequest) -> HttpResponse:
    matches, match_error = _fetch_public_matches(_dashboard_filters(request.GET))
    options, options_error = _fetch_dashboard_options()
    return render(
        request,
        "scoreboard/home.html",
        {
            "matches": matches or [],
            "scores_unavailable": matches is None,
            "match_error": match_error,
            "options": options or {
                "branches": [],
                "grounds": [],
                "tournaments": [],
                "sports": [],
                "statuses": [],
            },
            "filters_error": options_error,
            "filters": _dashboard_filters(request.GET),
        },
    )


def fixture_detail(request: HttpRequest, match_id: int) -> HttpResponse:
    try:
        response = requests.get(api_url(f"/api/matches/{match_id}"), timeout=5)
    except requests.RequestException:
        return render(
            request,
            "scoreboard/fixture_detail.html",
            {"fixture": None, "error": "The fixture service is unavailable. Please try again."},
            status=503,
        )
    if response.status_code != 200:
        return render(
            request,
            "scoreboard/fixture_detail.html",
            {"fixture": None, "error": api_detail(response)},
            status=response.status_code,
        )
    try:
        fixture = response.json()
    except ValueError:
        return render(
            request,
            "scoreboard/fixture_detail.html",
            {"fixture": None, "error": "The fixture service returned an invalid response."},
            status=502,
        )
    return render(
        request,
        "scoreboard/fixture_detail.html",
        {"fixture": _with_result_display(fixture), "error": None},
    )


@require_GET
def public_fixture_data(_request: HttpRequest, match_id: int) -> JsonResponse:
    try:
        response = requests.get(api_url(f"/api/matches/{match_id}"), timeout=5)
    except requests.RequestException:
        return JsonResponse(
            {"detail": "The fixture service is unavailable. Retrying automatically."},
            status=503,
        )
    if response.status_code != 200:
        return JsonResponse(
            {"detail": api_detail(response)},
            status=response.status_code,
        )
    try:
        fixture = response.json()
    except ValueError:
        return JsonResponse(
            {"detail": "The fixture service returned an invalid response."},
            status=502,
        )
    return JsonResponse({"fixture": _with_result_display(fixture)})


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
        matches = [_with_result_display(item) for item in response.json()]
    return render(request, "scoreboard/admin_matches.html", {"matches": matches})


@administrator_required
def tournament_management(request: HttpRequest) -> HttpResponse:
    try:
        responses = [
            _admin_get(request, "/api/admin/tournaments"),
            _admin_get(request, "/api/admin/competitions/lookup"),
            _admin_get(request, "/api/admin/teams/lookup"),
        ]
    except requests.RequestException:
        responses = []
        messages.error(request, "The tournament service is unavailable. Please try again.")

    tournaments = []
    competitions = []
    teams = []
    if responses:
        for response in responses:
            if response.status_code != 200:
                failure = _handle_api_get_error(request, response)
                if failure is not None:
                    return failure
                messages.error(request, api_detail(response))
                break
        else:
            tournaments, competitions, teams = [response.json() for response in responses]

    action = request.POST.get("action") if request.method == "POST" else None
    data = request.POST if request.method == "POST" else None
    tournament_form = TournamentCreateForm(
        data if action == "create_tournament" else None,
    )
    competition_form = CompetitionCreateForm(
        data if action == "create_competition" else None,
        tournaments=tournaments,
    )
    team_form = CompetitionTeamForm(
        data if action == "add_team" else None,
        competitions=competitions,
        teams=teams,
    )

    operation = None
    payload = None
    selected_form = None
    if action == "create_tournament":
        selected_form = tournament_form
        operation = "/api/admin/tournaments"
        payload = None
    elif action == "create_competition":
        selected_form = competition_form
    elif action == "add_team":
        selected_form = team_form

    if selected_form is not None and selected_form.is_valid():
        if action == "create_tournament":
            payload = {
                "name": tournament_form.cleaned_data["name"],
                "description": tournament_form.cleaned_data["description"].strip() or None,
            }
        elif action == "create_competition":
            tournament_id = competition_form.cleaned_data["tournament_id"]
            operation = f"/api/admin/tournaments/{tournament_id}/competitions"
            payload = {
                "name": competition_form.cleaned_data["name"],
                "sport": competition_form.cleaned_data["sport"],
            }
        else:
            competition_id = team_form.cleaned_data["competition_id"]
            operation = f"/api/admin/competitions/{competition_id}/teams"
            payload = {"team_id": int(team_form.cleaned_data["team_id"])}

        try:
            response = _admin_post(request, operation, payload)
        except requests.RequestException:
            messages.error(request, "The tournament service is unavailable. No changes were saved.")
        else:
            if _handle_api_write_error(request, response):
                return redirect("login")
            if response.status_code == 201:
                messages.success(request, "Tournament setup saved.")
                return redirect("tournament_management")
            messages.error(request, api_detail(response))
    elif action not in {None, "create_tournament", "create_competition", "add_team"}:
        messages.error(request, "Choose a valid tournament setup action.")

    return render(
        request,
        "scoreboard/tournaments.html",
        {
            "tournaments": tournaments,
            "competitions": competitions,
            "tournament_form": tournament_form,
            "competition_form": competition_form,
            "team_form": team_form,
        },
    )


def _match_form_choices(request: HttpRequest):
    responses = [
        _admin_get(request, "/api/admin/teams/lookup"),
        _admin_get(request, "/api/admin/grounds/lookup"),
        _admin_get(request, "/api/admin/referees/lookup"),
        _admin_get(request, "/api/admin/competitions/lookup"),
    ]
    for response in responses:
        if response.status_code != 200:
            raise requests.HTTPError(api_detail(response), response=response)
    return {
        "teams": responses[0].json(),
        "grounds": responses[1].json(),
        "referees": responses[2].json(),
        "competitions": responses[3].json(),
    }


def _match_form_payload(form: MatchForm) -> dict:
    payload = dict(form.cleaned_data)
    competition_id = payload.pop("competition_id", "")
    if competition_id:
        payload["competition_id"] = int(competition_id)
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


def _match_form_context(
    request: HttpRequest,
    choices: dict,
    initial: dict | None = None,
    require_competition: bool = True,
):
    if request.method == "POST":
        return MatchForm(request.POST, require_competition=require_competition, **choices)
    return MatchForm(initial=initial, require_competition=require_competition, **choices)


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
        "competition_id": str(match["competition_id"] or ""),
    }
    form = _match_form_context(
        request,
        choices,
        initial,
        require_competition=match["competition_id"] is not None,
    )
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
    match = _with_result_display(response.json())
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
            "result_form": _match_result_form(match),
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
            matches = [_with_result_display(item) for item in response.json()]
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

    match = _with_result_display(response.json())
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
            "result_form": _match_result_form(match),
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


def _match_operation_put(
    request: HttpRequest,
    match_id: int,
    payload: dict,
    detail_route: str = "referee_match_detail",
) -> HttpResponse:
    try:
        response = requests.put(
            api_url(f"/api/matches/{match_id}/result"),
            json=payload,
            headers=api_headers(request),
            timeout=5,
        )
    except requests.RequestException:
        messages.error(request, "The match service is unavailable. No result was saved.")
        return redirect(detail_route, match_id=match_id)
    if response.status_code == 401:
        request.session.flush()
        messages.error(request, "Your session has expired. Please sign in again.")
        return redirect("login")
    if response.status_code == 200:
        messages.success(request, "Sport result saved.")
    else:
        messages.error(request, api_detail(response))
    return redirect(detail_route, match_id=match_id)


@role_required("referee")
@require_POST
def referee_record_result(request: HttpRequest, match_id: int) -> HttpResponse:
    try:
        match_response = _admin_get(request, f"/api/referee/matches/{match_id}")
    except requests.RequestException:
        messages.error(request, "The match service is unavailable. No result was saved.")
        return redirect("referee_match_list")
    if match_response.status_code == 401:
        request.session.flush()
        messages.error(request, "Your session has expired. Please sign in again.")
        return redirect("login")
    if match_response.status_code != 200:
        messages.error(request, api_detail(match_response))
        return redirect("referee_match_list")
    match = match_response.json()
    sport = match.get("sport")
    if sport not in {"tennis", "chess", "cricket"}:
        messages.error(request, "This fixture does not accept a manually entered sport result.")
        return redirect("referee_match_detail", match_id=match_id)
    form = MatchResultForm(
        request.POST,
        sport=sport,
        home_team_id=match["home_team_id"],
        away_team_id=match["away_team_id"],
        home_team_name=match["home_team_name"],
        away_team_name=match["away_team_name"],
        has_result=match.get("result") is not None,
    )
    if not form.is_valid():
        messages.error(request, form.errors.as_text())
        return redirect("referee_match_detail", match_id=match_id)
    payload = {"result": form.cleaned_data["result"]}
    if form.cleaned_data.get("reason"):
        payload["reason"] = form.cleaned_data["reason"].strip()
    return _match_operation_put(request, match_id, payload)


@administrator_required
@require_POST
def admin_record_result(request: HttpRequest, match_id: int) -> HttpResponse:
    try:
        match_response = _admin_get(request, f"/api/admin/matches/{match_id}")
    except requests.RequestException:
        messages.error(request, "The match service is unavailable. No result was saved.")
        return redirect("admin_match_operations", match_id=match_id)
    if match_response.status_code == 401:
        request.session.flush()
        messages.error(request, "Your session has expired. Please sign in again.")
        return redirect("login")
    if match_response.status_code != 200:
        messages.error(request, api_detail(match_response))
        return redirect("admin_match_list")
    match = match_response.json()
    sport = match.get("sport")
    if sport not in {"tennis", "chess", "cricket"}:
        messages.error(request, "This fixture does not accept a manually entered sport result.")
        return redirect("admin_match_operations", match_id=match_id)
    form = MatchResultForm(
        request.POST,
        sport=sport,
        home_team_id=match["home_team_id"],
        away_team_id=match["away_team_id"],
        home_team_name=match["home_team_name"],
        away_team_name=match["away_team_name"],
        has_result=match.get("result") is not None,
    )
    if not form.is_valid():
        messages.error(request, form.errors.as_text())
        return redirect("admin_match_operations", match_id=match_id)
    payload = {"result": form.cleaned_data["result"]}
    if form.cleaned_data.get("reason"):
        payload["reason"] = form.cleaned_data["reason"].strip()
    return _match_operation_put(
        request,
        match_id,
        payload,
        detail_route="admin_match_operations",
    )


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
