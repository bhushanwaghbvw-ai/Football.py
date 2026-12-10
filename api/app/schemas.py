import re
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import MatchStatus, Role, Sport


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        normalized = value.strip().lower()
        if re.fullmatch(r"[+0-9\s().-]+", normalized):
            return re.sub(r"[\s().-]", "", normalized)
        return normalized


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CurrentUserResponse(BaseModel):
    id: int
    username: str
    role: Role


class CreateUserRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=12, max_length=256)
    role: Role

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip().lower()


class UpdateUserRequest(BaseModel):
    role: Role | None = None
    is_active: bool | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str | None
    mobile_number: str | None
    role: Role
    is_active: bool


class BranchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Branch name cannot be blank.")
        return normalized


class BranchUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Branch name cannot be blank.")
        return normalized

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")
        return self


class BranchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    is_active: bool


class TournamentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Tournament name cannot be blank.")
        return normalized


class TournamentResponse(BaseModel):
    id: int
    name: str
    description: str | None
    is_active: bool


class CompetitionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    sport: Sport

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Competition name cannot be blank.")
        return normalized


class CompetitionResponse(BaseModel):
    id: int
    tournament_id: int
    tournament_name: str
    name: str
    sport: Sport
    is_active: bool


class CompetitionTeamCreate(BaseModel):
    team_id: int = Field(gt=0)


class PublicRegistrationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=100)
    mobile_number: str = Field(min_length=8, max_length=32)
    password: str = Field(min_length=12, max_length=256)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Enter your name.")
        return normalized

    @field_validator("mobile_number")
    @classmethod
    def normalize_mobile_number(cls, value: str) -> str:
        normalized = re.sub(r"[\s().-]", "", value)
        if not re.fullmatch(r"\+?[1-9]\d{7,14}", normalized):
            raise ValueError(
                "Enter 8-15 digits, with an optional leading + and country code."
            )
        return normalized


class TennisSetResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    home_games: int = Field(ge=0, le=99)
    away_games: int = Field(ge=0, le=99)
    home_tiebreak_points: int | None = Field(default=None, ge=0, le=99)
    away_tiebreak_points: int | None = Field(default=None, ge=0, le=99)

    @model_validator(mode="after")
    def validate_set(self):
        if self.home_games == self.away_games:
            raise ValueError("A tennis set must have a winner.")
        if (self.home_tiebreak_points is None) != (self.away_tiebreak_points is None):
            raise ValueError("Provide both tiebreak point totals or neither.")
        return self


class TennisResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sport: Literal["tennis"]
    sets: list[TennisSetResult] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def validate_match_winner(self):
        home_sets = sum(item.home_games > item.away_games for item in self.sets)
        away_sets = len(self.sets) - home_sets
        if home_sets == away_sets:
            raise ValueError("A tennis result must identify a match winner.")
        return self


class ChessResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sport: Literal["chess"]
    outcome: Literal["home_win", "draw", "away_win"]


class CricketInningsResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    team_id: int = Field(gt=0)
    runs: int = Field(ge=0)
    wickets: int = Field(ge=0, le=10)
    overs: int = Field(ge=0)
    balls: int = Field(ge=0, le=5)


class CricketResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sport: Literal["cricket"]
    innings: list[CricketInningsResult] = Field(min_length=2)
    outcome: Literal["home_win", "draw", "away_win", "no_result"]

    @model_validator(mode="after")
    def require_both_teams(self):
        team_ids = {innings.team_id for innings in self.innings}
        if len(team_ids) < 2:
            raise ValueError("Cricket innings must include both participating teams.")
        return self


FixtureResult = Annotated[
    TennisResult | ChessResult | CricketResult,
    Field(discriminator="sport"),
]


class GroundCreate(BaseModel):
    branch_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Ground name cannot be blank.")
        return normalized


class GroundUpdate(BaseModel):
    branch_id: int | None = Field(default=None, gt=0)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Ground name cannot be blank.")
        return normalized

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")
        return self


class GroundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    branch_id: int | None
    branch_name: str | None
    name: str
    description: str | None
    is_active: bool


class TeamCreate(BaseModel):
    branch_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=100)
    organization: str | None = Field(default=None, max_length=100)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Team name cannot be blank.")
        return normalized


class TeamUpdate(BaseModel):
    branch_id: int | None = Field(default=None, gt=0)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    organization: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Team name cannot be blank.")
        return normalized

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")
        return self


class TeamResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    branch_id: int | None
    branch_name: str | None
    name: str
    organization: str | None
    is_active: bool


class MatchCreate(BaseModel):
    competition_id: int | None = Field(default=None, gt=0)
    home_team_id: int = Field(gt=0)
    away_team_id: int = Field(gt=0)
    ground_id: int = Field(gt=0)
    referee_user_id: int = Field(gt=0)
    scheduled_start_at: AwareDatetime
    scheduled_duration_minutes: int = Field(default=120, ge=30, le=360)
    override_conflict: bool = False
    override_reason: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_conflict_override(self):
        if self.override_conflict and not (self.override_reason and self.override_reason.strip()):
            raise ValueError("A reason is required to override a scheduling conflict.")
        if not self.override_conflict and self.override_reason:
            raise ValueError("Set override_conflict to true when providing an override reason.")
        if self.home_team_id == self.away_team_id:
            raise ValueError("A match must have two different teams.")
        return self

    @field_validator("scheduled_start_at")
    @classmethod
    def normalize_start_time(cls, value: datetime) -> datetime:
        return value.astimezone(timezone.utc)


class MatchUpdate(BaseModel):
    competition_id: int | None = Field(default=None, gt=0)
    home_team_id: int | None = Field(default=None, gt=0)
    away_team_id: int | None = Field(default=None, gt=0)
    ground_id: int | None = Field(default=None, gt=0)
    referee_user_id: int | None = Field(default=None, gt=0)
    scheduled_start_at: AwareDatetime | None = None
    scheduled_duration_minutes: int | None = Field(default=None, ge=30, le=360)
    override_conflict: bool = False
    override_reason: str | None = Field(default=None, max_length=500)

    @field_validator("scheduled_start_at")
    @classmethod
    def normalize_start_time(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(timezone.utc) if value else None

    @model_validator(mode="after")
    def validate_update(self):
        changes = self.model_fields_set - {"override_conflict", "override_reason"}
        if not changes:
            raise ValueError("At least one match field must be provided.")
        if any(getattr(self, field) is None for field in changes):
            raise ValueError("Match values cannot be null.")
        if self.override_conflict and not (self.override_reason and self.override_reason.strip()):
            raise ValueError("A reason is required to override a scheduling conflict.")
        if not self.override_conflict and self.override_reason:
            raise ValueError("Set override_conflict to true when providing an override reason.")
        return self


class MatchEventResponse(BaseModel):
    id: int
    event_type: str
    team_id: int
    team_name: str
    minute: int | None
    period: str | None
    actor_username: str
    created_at: datetime
    is_active: bool
    correction_reason: str | None


class MatchResponse(BaseModel):
    id: int
    competition_id: int | None = None
    tournament_id: int | None = None
    tournament_name: str | None = None
    competition_name: str | None = None
    sport: Sport | None = None
    home_team_id: int
    home_team_name: str
    away_team_id: int
    away_team_name: str
    ground_id: int
    ground_name: str
    branch_id: int | None
    branch_name: str | None
    referee_user_id: int
    referee_username: str
    scheduled_start_at: AwareDatetime
    scheduled_duration_minutes: int
    status: MatchStatus
    home_score: int
    away_score: int
    result: dict | None = None
    created_at: AwareDatetime
    updated_at: AwareDatetime
    events: list[MatchEventResponse] = Field(default_factory=list)


class MatchStatusUpdate(BaseModel):
    status: MatchStatus


class MatchResultUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    result: FixtureResult
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("A result correction reason cannot be blank.")
        return normalized


class GoalCreate(BaseModel):
    team_id: int = Field(gt=0)
    minute: int | None = Field(default=None, ge=0, le=240)
    period: str | None = Field(default=None, max_length=40)


class EventCorrection(BaseModel):
    team_id: int | None = Field(default=None, gt=0)
    minute: int | None = Field(default=None, ge=0, le=240)
    period: str | None = Field(default=None, max_length=40)
    remove: bool = False
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("A correction reason is required.")
        return normalized

    @model_validator(mode="after")
    def require_change(self):
        if not self.remove and self.team_id is None and self.minute is None and self.period is None:
            raise ValueError("Provide a correction or set remove to true.")
        if self.remove and any(value is not None for value in (self.team_id, self.minute, self.period)):
            raise ValueError("A removal cannot include corrected event values.")
        return self


class AuditRecordResponse(BaseModel):
    id: int
    actor_username: str
    entity_type: str
    entity_id: int
    operation: str
    before_values: dict | None
    after_values: dict | None
    reason: str | None
    created_at: AwareDatetime
