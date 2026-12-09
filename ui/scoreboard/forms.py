from django import forms


ROLE_CHOICES = (
    ("administrator", "Administrator"),
    ("referee", "Referee"),
    ("viewer", "Viewer"),
)


class LoginForm(forms.Form):
    username = forms.CharField(max_length=64)
    password = forms.CharField(widget=forms.PasswordInput, max_length=256)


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
