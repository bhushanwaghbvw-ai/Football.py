from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.audit import record_audit
from app.db import get_db
from app.dependencies import get_current_user, require_administrator
from app.models import (
    Branch,
    Competition,
    CompetitionTeam,
    Ground,
    Match,
    MatchStatus,
    MatchEvent,
    Role,
    Sport,
    Team,
    Tournament,
    User,
)
from app.records import (
    CONFLICT_STATUSES,
    ensure_active_ground,
    ensure_active_team,
    ensure_assigned_referee,
    find_ground_conflicts,
)
from app.schemas import MatchCreate, MatchResponse, MatchUpdate


router = APIRouter(tags=["matches"])


def _match_statement():
    return select(Match).options(
        selectinload(Match.competition).selectinload(Competition.tournament),
        selectinload(Match.home_team),
        selectinload(Match.away_team),
        selectinload(Match.ground),
        selectinload(Match.referee),
        selectinload(Match.events).selectinload(MatchEvent.team),
        selectinload(Match.events).selectinload(MatchEvent.actor),
    )


def serialize_match(match: Match) -> MatchResponse:
    football_match = match.competition is None or match.competition.sport == Sport.FOOTBALL
    active_goals = [
        event
        for event in match.events
        if football_match and event.event_type == "goal" and event.is_active
    ]
    return MatchResponse(
        id=match.id,
        competition_id=match.competition_id,
        tournament_id=match.competition.tournament_id if match.competition else None,
        tournament_name=(
            match.competition.tournament.name
            if match.competition and match.competition.tournament
            else None
        ),
        competition_name=match.competition.name if match.competition else None,
        sport=match.competition.sport if match.competition else None,
        home_team_id=match.home_team_id,
        home_team_name=match.home_team.name,
        away_team_id=match.away_team_id,
        away_team_name=match.away_team.name,
        ground_id=match.ground_id,
        ground_name=match.ground.name,
        branch_id=match.ground.branch_id,
        branch_name=match.ground.branch_name,
        referee_user_id=match.referee_user_id,
        referee_username=match.referee.username,
        scheduled_start_at=match.scheduled_start_at,
        scheduled_duration_minutes=match.scheduled_duration_minutes,
        status=match.status,
        home_score=sum(1 for event in active_goals if event.team_id == match.home_team_id),
        away_score=sum(1 for event in active_goals if event.team_id == match.away_team_id),
        result=match.result,
        created_at=match.created_at,
        updated_at=match.updated_at,
        events=[
            {
                "id": event.id,
                "event_type": event.event_type,
                "team_id": event.team_id,
                "team_name": event.team.name,
                "minute": event.minute,
                "period": event.period,
                "actor_username": event.actor.username,
                "created_at": event.created_at,
                "is_active": event.is_active,
                "correction_reason": event.correction_reason,
            }
            for event in match.events
        ],
    )


def validate_conflict_override(
    override_conflict: bool,
    override_reason: str | None,
    conflicts: list[Match],
) -> None:
    if conflicts and not override_conflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "This ground has an overlapping scheduled or active match. "
                "Resolve the conflict or explicitly confirm an override with a reason."
            ),
        )
    if conflicts and override_conflict and not (override_reason and override_reason.strip()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A reason is required to override a scheduling conflict.",
        )
    if not conflicts and override_conflict:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="There is no scheduling conflict to override.",
        )


def validate_match_references(
    db: Session,
    home_team_id: int,
    away_team_id: int,
    ground_id: int,
    referee_user_id: int,
) -> None:
    if home_team_id == away_team_id:
        raise HTTPException(status_code=422, detail="A match must have two different teams.")
    ensure_active_team(db, home_team_id)
    ensure_active_team(db, away_team_id)
    ensure_active_ground(db, ground_id)
    ensure_assigned_referee(db, referee_user_id)


def _audit_match_values(match: Match) -> dict[str, int | str]:
    return {
        "competition_id": match.competition_id or 0,
        "home_team_id": match.home_team_id,
        "away_team_id": match.away_team_id,
        "ground_id": match.ground_id,
        "referee_user_id": match.referee_user_id,
        "scheduled_start_at": match.scheduled_start_at.isoformat(),
        "scheduled_duration_minutes": match.scheduled_duration_minutes,
        "status": match.status.value,
    }


@router.get("/api/admin/matches", response_model=list[MatchResponse])
def admin_match_list(
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> list[MatchResponse]:
    matches = db.scalars(
        _match_statement().order_by(Match.scheduled_start_at, Match.id)
    ).all()
    return [serialize_match(match) for match in matches]


@router.post(
    "/api/admin/matches",
    response_model=MatchResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_match(
    payload: MatchCreate,
    actor: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> MatchResponse:
    ground = db.scalar(
        select(Ground).where(Ground.id == payload.ground_id).with_for_update()
    )
    if ground is None or not ground.is_active:
        raise HTTPException(status_code=422, detail="Choose an active ground.")
    competition = None
    if payload.competition_id is not None:
        competition = db.get(Competition, payload.competition_id)
        if competition is None or not competition.is_active:
            raise HTTPException(status_code=422, detail="Choose an active competition.")
        enrolled_team_ids = set(
            db.scalars(
                select(CompetitionTeam.team_id).where(
                    CompetitionTeam.competition_id == competition.id
                )
            ).all()
        )
        if not {payload.home_team_id, payload.away_team_id}.issubset(enrolled_team_ids):
            raise HTTPException(
                status_code=422,
                detail="Both fixture teams must be registered in the competition.",
            )
    validate_match_references(
        db,
        payload.home_team_id,
        payload.away_team_id,
        payload.ground_id,
        payload.referee_user_id,
    )
    conflicts = find_ground_conflicts(
        db,
        payload.ground_id,
        payload.scheduled_start_at,
        payload.scheduled_duration_minutes,
    )
    validate_conflict_override(payload.override_conflict, payload.override_reason, conflicts)

    match = Match(
        competition_id=competition.id if competition else None,
        home_team_id=payload.home_team_id,
        away_team_id=payload.away_team_id,
        ground_id=payload.ground_id,
        referee_user_id=payload.referee_user_id,
        scheduled_start_at=payload.scheduled_start_at,
        scheduled_duration_minutes=payload.scheduled_duration_minutes,
        status=MatchStatus.SCHEDULED,
    )
    db.add(match)
    db.flush()
    record_audit(
        db,
        actor,
        "match",
        match.id,
        "scheduled",
        after_values=_audit_match_values(match),
    )
    if conflicts:
        record_audit(
            db,
            actor,
            "match",
            match.id,
            "schedule_conflict_overridden",
            before_values={
                "conflicting_match_ids": [conflict.id for conflict in conflicts],
            },
            after_values={"ground_id": ground.id},
            reason=payload.override_reason.strip() if payload.override_reason else None,
        )
    db.commit()
    saved_match = db.scalar(_match_statement().where(Match.id == match.id))
    if saved_match is None:
        raise HTTPException(status_code=500, detail="The saved match could not be loaded.")
    return serialize_match(saved_match)


@router.patch("/api/admin/matches/{match_id}", response_model=MatchResponse)
def update_match(
    match_id: int,
    payload: MatchUpdate,
    actor: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> MatchResponse:
    match = db.scalar(
        _match_statement().where(Match.id == match_id).with_for_update()
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found.")
    if match.status != MatchStatus.SCHEDULED:
        raise HTTPException(status_code=409, detail="Only scheduled matches can be edited.")

    changes = payload.model_dump(
        exclude_unset=True,
        exclude={"override_conflict", "override_reason"},
    )
    if any(value is None for value in changes.values()):
        raise HTTPException(status_code=422, detail="Match values cannot be null.")
    new_values = _audit_match_values(match)
    new_values.update(
        {
            key: value.isoformat() if isinstance(value, datetime) else value
            for key, value in changes.items()
        }
    )
    locked_ground = db.scalar(
        select(Ground)
        .where(Ground.id == int(new_values["ground_id"]))
        .with_for_update()
    )
    if locked_ground is None or not locked_ground.is_active:
        raise HTTPException(status_code=422, detail="Choose an active ground.")
    validate_match_references(
        db,
        int(new_values["home_team_id"]),
        int(new_values["away_team_id"]),
        int(new_values["ground_id"]),
        int(new_values["referee_user_id"]),
    )
    if "competition_id" in changes:
        competition = db.get(Competition, int(changes["competition_id"]))
        if competition is None or not competition.is_active:
            raise HTTPException(status_code=422, detail="Choose an active competition.")
        enrolled_team_ids = set(
            db.scalars(
                select(CompetitionTeam.team_id).where(
                    CompetitionTeam.competition_id == competition.id
                )
            ).all()
        )
        if not {int(new_values["home_team_id"]), int(new_values["away_team_id"])}.issubset(
            enrolled_team_ids
        ):
            raise HTTPException(
                status_code=422,
                detail="Both fixture teams must be registered in the competition.",
            )
    start_at = changes.get("scheduled_start_at", match.scheduled_start_at)
    duration = changes.get("scheduled_duration_minutes", match.scheduled_duration_minutes)
    conflicts = find_ground_conflicts(
        db,
        int(new_values["ground_id"]),
        start_at,
        int(duration),
        exclude_match_id=match.id,
    )
    validate_conflict_override(payload.override_conflict, payload.override_reason, conflicts)

    before = _audit_match_values(match)
    for field, value in changes.items():
        setattr(match, field, value)
    after = _audit_match_values(match)
    record_audit(db, actor, "match", match.id, "updated", before, after)
    if conflicts:
        record_audit(
            db,
            actor,
            "match",
            match.id,
            "schedule_conflict_overridden",
            before_values={"conflicting_match_ids": [conflict.id for conflict in conflicts]},
            after_values={"ground_id": match.ground_id},
            reason=payload.override_reason.strip() if payload.override_reason else None,
        )
    db.commit()
    saved_match = db.scalar(_match_statement().where(Match.id == match.id))
    if saved_match is None:
        raise HTTPException(status_code=500, detail="The saved match could not be loaded.")
    return serialize_match(saved_match)


@router.get("/api/matches", response_model=list[MatchResponse])
def public_match_list(
    ground_id: int | None = Query(default=None, gt=0),
    branch_id: int | None = Query(default=None, gt=0),
    tournament_id: int | None = Query(default=None, gt=0),
    competition_id: int | None = Query(default=None, gt=0),
    sport: Sport | None = None,
    match_status: MatchStatus | None = Query(default=None, alias="status"),
    team: str | None = Query(default=None, min_length=1, max_length=100),
    db: Session = Depends(get_db),
) -> list[MatchResponse]:
    statement = _match_statement()
    if ground_id is not None:
        statement = statement.where(Match.ground_id == ground_id)
    if branch_id is not None:
        statement = statement.where(Match.ground.has(Ground.branch_id == branch_id))
    if tournament_id is not None:
        statement = statement.where(
            Match.competition.has(Competition.tournament_id == tournament_id)
        )
    if competition_id is not None:
        statement = statement.where(Match.competition_id == competition_id)
    if sport is not None:
        statement = statement.where(Match.competition.has(Competition.sport == sport))
    if match_status is not None:
        statement = statement.where(Match.status == match_status)
    if team:
        pattern = f"%{team.strip().lower()}%"
        statement = statement.where(
            or_(
                Match.home_team.has(Team.name.ilike(pattern)),
                Match.away_team.has(Team.name.ilike(pattern)),
            )
        )
    matches = db.scalars(statement.order_by(Match.scheduled_start_at, Match.id)).unique().all()
    return [serialize_match(match) for match in matches]


@router.get("/api/dashboard/options")
def public_dashboard_options(db: Session = Depends(get_db)) -> dict:
    branches = db.scalars(
        select(Branch).where(Branch.is_active.is_(True)).order_by(Branch.name, Branch.id)
    ).all()
    grounds = db.scalars(
        select(Ground)
        .join(Branch, Ground.branch_id == Branch.id)
        .where(Ground.is_active.is_(True), Branch.is_active.is_(True))
        .order_by(Ground.name, Ground.id)
    ).all()
    tournaments = db.scalars(
        select(Tournament)
        .where(Tournament.is_active.is_(True))
        .order_by(Tournament.name, Tournament.id)
    ).all()
    return {
        "branches": [{"id": item.id, "name": item.name} for item in branches],
        "grounds": [
            {"id": item.id, "name": item.name, "branch_id": item.branch_id}
            for item in grounds
        ],
        "tournaments": [{"id": item.id, "name": item.name} for item in tournaments],
        "sports": [item.value for item in Sport],
        "statuses": [item.value for item in MatchStatus],
    }


@router.get("/api/admin/matches/{match_id}", response_model=MatchResponse)
def admin_match_detail(
    match_id: int,
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> MatchResponse:
    match = db.scalar(_match_statement().where(Match.id == match_id))
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found.")
    return serialize_match(match)


@router.get("/api/matches/{match_id}", response_model=MatchResponse)
def public_match_detail(match_id: int, db: Session = Depends(get_db)) -> MatchResponse:
    match = db.scalar(_match_statement().where(Match.id == match_id))
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found.")
    return serialize_match(match)


@router.get("/api/referee/matches", response_model=list[MatchResponse])
def referee_match_list(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MatchResponse]:
    if user.role != Role.REFEREE:
        raise HTTPException(status_code=403, detail="Referee access is required.")
    matches = db.scalars(
        _match_statement()
        .where(Match.referee_user_id == user.id)
        .order_by(Match.scheduled_start_at, Match.id)
    ).all()
    return [serialize_match(match) for match in matches]


@router.get("/api/admin/grounds/lookup", response_model=list[dict])
def ground_lookup(
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> list[dict]:
    return [
        {
            "id": ground.id,
            "name": ground.name,
            "branch_id": ground.branch_id,
            "branch_name": ground.branch_name,
        }
        for ground in db.scalars(
            select(Ground)
            .join(Branch, Ground.branch_id == Branch.id)
            .where(Ground.is_active.is_(True), Branch.is_active.is_(True))
            .order_by(Ground.name)
        ).all()
    ]


@router.get("/api/admin/teams/lookup", response_model=list[dict])
def team_lookup(
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> list[dict]:
    return [
        {
            "id": team.id,
            "name": team.name,
            "branch_id": team.branch_id,
            "branch_name": team.branch_name,
        }
        for team in db.scalars(
            select(Team)
            .join(Branch, Team.branch_id == Branch.id)
            .where(Team.is_active.is_(True), Branch.is_active.is_(True))
            .order_by(Team.name)
        ).all()
    ]


@router.get("/api/admin/referees/lookup", response_model=list[dict])
def referee_lookup(
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> list[dict]:
    return [
        {"id": user.id, "username": user.username}
        for user in db.scalars(
            select(User)
            .where(User.role == Role.REFEREE, User.is_active.is_(True))
            .order_by(User.username)
        ).all()
    ]
