import re
from django import forms


ROLE_CHOICES = (
    ("administrator", "Administrator"),
    ("referee", "Referee"),
    ("viewer", "Viewer"),
)


class LoginForm(forms.Form):
    username = forms.CharField(max_length=64, label="Username or mobile number")
    password = forms.CharField(widget=forms.PasswordInput, max_length=256)


class SignupForm(forms.Form):
    full_name = forms.CharField(
        max_length=100,
        label="Name",
        widget=forms.TextInput(attrs={"autocomplete": "name"}),
    )
    mobile_number = forms.CharField(
        max_length=32,
        label="Mobile number",
        help_text="Enter 8-15 digits. You can include a leading + and country code.",
        widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}),
    )
    password = forms.CharField(
        min_length=12,
        max_length=256,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Use at least 12 characters.",
    )
    password_confirm = forms.CharField(
        max_length=256,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        label="Confirm password",
    )

    def clean_full_name(self):
        name = self.cleaned_data["full_name"].strip()
        if not name:
            raise forms.ValidationError("Enter your name.")
        return name

    def clean_mobile_number(self):
        mobile_number = re.sub(r"[\s().-]", "", self.cleaned_data["mobile_number"])
        if not re.fullmatch(r"\+?[1-9]\d{7,14}", mobile_number):
            raise forms.ValidationError(
                "Enter 8-15 digits, with an optional leading + and country code."
            )
        return mobile_number

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        password_confirm = cleaned_data.get("password_confirm")
        if password and password_confirm and password != password_confirm:
            self.add_error("password_confirm", "The passwords do not match.")
        return cleaned_data


class CreateAccountForm(forms.Form):
    username = forms.RegexField(
        regex=r"^[a-zA-Z0-9_.-]{3,64}$",
        max_length=64,
        help_text="Use 3-64 letters, numbers, periods, underscores, or hyphens.",
    )
    password = forms.CharField(
        min_length=12,
        max_length=256,
        widget=forms.PasswordInput,
        help_text="Use at least 12 characters.",
    )
    role = forms.ChoiceField(choices=ROLE_CHOICES)


class UpdateAccountForm(forms.Form):
    role = forms.ChoiceField(choices=ROLE_CHOICES)
    is_active = forms.BooleanField(required=False, label="Active")


class BranchForm(forms.Form):
    name = forms.CharField(max_length=100)


class BranchUpdateForm(forms.Form):
    name = forms.CharField(max_length=100)
    is_active = forms.BooleanField(required=False, label="Active")


class GroundForm(forms.Form):
    branch_id = forms.ChoiceField(label="Branch")
    name = forms.CharField(max_length=100)
    description = forms.CharField(max_length=500, required=False)

    def __init__(self, *args, branches: list[dict], **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["branch_id"].choices = [
            (str(branch["id"]), branch["name"]) for branch in branches
        ]


class TeamForm(forms.Form):
    branch_id = forms.ChoiceField(label="Branch")
    name = forms.CharField(max_length=100)
    organization = forms.CharField(max_length=100, required=False)

    def __init__(self, *args, branches: list[dict], **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["branch_id"].choices = [
            (str(branch["id"]), branch["name"]) for branch in branches
        ]


class MatchForm(forms.Form):
    competition_id = forms.ChoiceField(
        label="Tournament competition",
        choices=(("", "Choose a tournament competition"),),
    )
    home_team_id = forms.ChoiceField(label="Home team")
    away_team_id = forms.ChoiceField(label="Away team")
    ground_id = forms.ChoiceField()
    referee_user_id = forms.ChoiceField(label="Referee")
    scheduled_start_at = forms.DateTimeField(
        label="Scheduled start (UTC)",
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
    )
    scheduled_duration_minutes = forms.IntegerField(
        min_value=30,
        max_value=360,
        initial=120,
        help_text="Planning duration used only to detect ground schedule overlaps.",
    )
    override_conflict = forms.BooleanField(required=False)
    override_reason = forms.CharField(max_length=500, required=False)

    def __init__(
        self,
        *args,
        teams: list[dict],
        grounds: list[dict],
        referees: list[dict],
        competitions: list[dict] | None = None,
        require_competition: bool = True,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.fields["home_team_id"].choices = [
            (str(item["id"]), item["name"]) for item in teams
        ]
        self.fields["away_team_id"].choices = [
            (str(item["id"]), item["name"]) for item in teams
        ]
        self.fields["ground_id"].choices = [
            (str(item["id"]), item["name"]) for item in grounds
        ]
        self.fields["referee_user_id"].choices = [
            (str(item["id"]), item["username"]) for item in referees
        ]
        self.fields["competition_id"].choices = [("", "Legacy football match")] + [
            (
                str(item["id"]),
                f"{item['tournament_name']} - {item['name']} ({item['sport']})",
            )
            for item in (competitions or [])
        ]
        self.fields["competition_id"].required = require_competition
        if require_competition:
            self.fields["competition_id"].choices = [
                ("", "Choose a tournament competition"),
                *self.fields["competition_id"].choices[1:],
            ]


class TournamentCreateForm(forms.Form):
    name = forms.CharField(max_length=120, label="Tournament name")
    description = forms.CharField(max_length=1000, required=False)


class CompetitionCreateForm(forms.Form):
    tournament_id = forms.ChoiceField(label="Tournament")
    name = forms.CharField(max_length=120, label="Competition name")
    sport = forms.ChoiceField(
        choices=(
            ("football", "Football"),
            ("tennis", "Tennis"),
            ("chess", "Chess"),
            ("cricket", "Cricket"),
        )
    )

    def __init__(self, *args, tournaments: list[dict], **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tournament_id"].choices = [
            (str(item["id"]), item["name"]) for item in tournaments
        ]


class CompetitionTeamForm(forms.Form):
    competition_id = forms.ChoiceField(label="Competition")
    team_id = forms.ChoiceField(label="Branch team")

    def __init__(self, *args, competitions: list[dict], teams: list[dict], **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["competition_id"].choices = [
            (
                str(item["id"]),
                f"{item['tournament_name']} - {item['name']} ({item['sport']})",
            )
            for item in competitions
        ]
        self.fields["team_id"].choices = [
            (str(item["id"]), f"{item['name']} ({item['branch_name']})")
            for item in teams
        ]

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("home_team_id") == cleaned_data.get("away_team_id"):
            self.add_error("away_team_id", "Choose two different teams.")
        if cleaned_data.get("override_conflict") and not cleaned_data.get("override_reason", "").strip():
            self.add_error("override_reason", "A reason is required to override a conflict.")
        if not cleaned_data.get("override_conflict") and cleaned_data.get("override_reason", "").strip():
            self.add_error("override_reason", "Select the override confirmation to use this reason.")
        return cleaned_data


class GroundUpdateForm(forms.Form):
    branch_id = forms.ChoiceField(label="Branch")
    name = forms.CharField(max_length=100)
    description = forms.CharField(max_length=500, required=False)
    is_active = forms.BooleanField(required=False, label="Active")

    def __init__(self, *args, branches: list[dict], **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["branch_id"].choices = [
            (str(branch["id"]), branch["name"]) for branch in branches
        ]


class TeamUpdateForm(forms.Form):
    branch_id = forms.ChoiceField(label="Branch")
    name = forms.CharField(max_length=100)
    organization = forms.CharField(max_length=100, required=False)
    is_active = forms.BooleanField(required=False, label="Active")

    def __init__(self, *args, branches: list[dict], **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["branch_id"].choices = [
            (str(branch["id"]), branch["name"]) for branch in branches
        ]


class MatchStatusForm(forms.Form):
    status = forms.ChoiceField(
        choices=(
            ("live", "Start or resume"),
            ("paused", "Pause"),
            ("completed", "Finish"),
        )
    )


class MatchResultForm(forms.Form):
    def __init__(
        self,
        *args,
        sport: str,
        home_team_id: int,
        away_team_id: int,
        home_team_name: str,
        away_team_name: str,
        has_result: bool = False,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.sport = sport
        self.home_team_id = home_team_id
        self.away_team_id = away_team_id
        if sport == "tennis":
            self.fields["sets"] = forms.CharField(
                label="Set scores",
                help_text="Enter set scores like 6-4, 7-6(7-5).",
                required=True,
                max_length=100,
            )
        elif sport == "chess":
            self.fields["outcome"] = forms.ChoiceField(
                choices=(
                    ("home_win", f"{home_team_name} wins"),
                    ("draw", "Draw"),
                    ("away_win", f"{away_team_name} wins"),
                )
            )
        elif sport == "cricket":
            self.fields["home_runs"] = forms.IntegerField(min_value=0, label=f"{home_team_name} runs")
            self.fields["home_wickets"] = forms.IntegerField(
                min_value=0, max_value=10, label=f"{home_team_name} wickets"
            )
            self.fields["home_overs"] = forms.CharField(
                label=f"{home_team_name} overs",
                help_text="Use cricket notation, for example 19.3.",
                max_length=6,
            )
            self.fields["away_runs"] = forms.IntegerField(min_value=0, label=f"{away_team_name} runs")
            self.fields["away_wickets"] = forms.IntegerField(
                min_value=0, max_value=10, label=f"{away_team_name} wickets"
            )
            self.fields["away_overs"] = forms.CharField(
                label=f"{away_team_name} overs",
                help_text="Use cricket notation, for example 19.3.",
                max_length=6,
            )
            self.fields["outcome"] = forms.ChoiceField(
                choices=(
                    ("home_win", f"{home_team_name} wins"),
                    ("draw", "Draw"),
                    ("away_win", f"{away_team_name} wins"),
                    ("no_result", "No result"),
                )
            )
        self.fields["reason"] = forms.CharField(
            max_length=500,
            required=has_result,
            label="Correction reason",
            help_text="Required when replacing a previously recorded result."
            if has_result
            else "",
        )

    def clean(self):
        cleaned = super().clean()
        if self.sport == "tennis" and "sets" in cleaned:
            sets = []
            for value in cleaned["sets"].split(","):
                parsed = re.fullmatch(
                    r"\s*(\d{1,2})-(\d{1,2})(?:\((\d{1,2})-(\d{1,2})\))?\s*",
                    value,
                )
                if parsed is None:
                    self.add_error("sets", "Enter each set as games-games with an optional tiebreak.")
                    return cleaned
                home_games, away_games, home_tb, away_tb = parsed.groups()
                if int(home_games) == int(away_games):
                    self.add_error("sets", "Every set must have a winner.")
                    return cleaned
                sets.append(
                    {
                        "home_games": int(home_games),
                        "away_games": int(away_games),
                        "home_tiebreak_points": int(home_tb) if home_tb is not None else None,
                        "away_tiebreak_points": int(away_tb) if away_tb is not None else None,
                    }
                )
            if not 1 <= len(sets) <= 5:
                self.add_error("sets", "Enter between one and five sets.")
                return cleaned
            if sum(item["home_games"] > item["away_games"] for item in sets) * 2 == len(sets):
                self.add_error("sets", "The set scores must identify a match winner.")
                return cleaned
            cleaned["result"] = {"sport": "tennis", "sets": sets}
        elif self.sport == "chess" and "outcome" in cleaned:
            cleaned["result"] = {"sport": "chess", "outcome": cleaned["outcome"]}
        elif self.sport == "cricket":
            required_fields = (
                "home_runs",
                "home_wickets",
                "home_overs",
                "away_runs",
                "away_wickets",
                "away_overs",
                "outcome",
            )
            if any(field not in cleaned for field in required_fields):
                return cleaned
            for side in ("home", "away"):
                overs = cleaned.get(f"{side}_overs", "")
                parsed = re.fullmatch(r"(\d{1,3})(?:\.([0-5]))?", overs.strip())
                if parsed is None:
                    self.add_error(f"{side}_overs", "Enter overs as whole overs with zero to five balls.")
                    return cleaned
                cleaned[f"{side}_overs_value"] = int(parsed.group(1))
                cleaned[f"{side}_balls_value"] = int(parsed.group(2) or 0)
            cleaned["result"] = {
                "sport": "cricket",
                "innings": [
                    {
                        "team_id": self.home_team_id,
                        "runs": cleaned["home_runs"],
                        "wickets": cleaned["home_wickets"],
                        "overs": cleaned["home_overs_value"],
                        "balls": cleaned["home_balls_value"],
                    },
                    {
                        "team_id": self.away_team_id,
                        "runs": cleaned["away_runs"],
                        "wickets": cleaned["away_wickets"],
                        "overs": cleaned["away_overs_value"],
                        "balls": cleaned["away_balls_value"],
                    },
                ],
                "outcome": cleaned["outcome"],
            }
        return cleaned


class GoalForm(forms.Form):
    team_id = forms.ChoiceField(label="Scoring team")
    minute = forms.IntegerField(min_value=0, max_value=240, required=False)
    period = forms.CharField(max_length=40, required=False)

    def __init__(self, *args, teams: list[dict], **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["team_id"].choices = [(str(team["id"]), team["name"]) for team in teams]


class EventCorrectionForm(forms.Form):
    team_id = forms.ChoiceField(label="Correct team", required=False)
    minute = forms.IntegerField(min_value=0, max_value=240, required=False)
    period = forms.CharField(max_length=40, required=False)
    remove = forms.BooleanField(required=False, label="Remove this event")
    reason = forms.CharField(max_length=500)

    def __init__(self, *args, teams: list[dict], **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["team_id"].choices = [("", "Leave unchanged")] + [
            (str(team["id"]), team["name"]) for team in teams
        ]

    def clean(self):
        cleaned_data = super().clean()
        has_values = any(
            cleaned_data.get(field) not in (None, "")
            for field in ("team_id", "minute", "period")
        )
        if not cleaned_data.get("remove") and not has_values:
            self.add_error(None, "Provide at least one corrected value or choose to remove the event.")
        return cleaned_data
