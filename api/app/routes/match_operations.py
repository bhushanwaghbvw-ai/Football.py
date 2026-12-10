from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.audit import record_audit
from app.db import get_db
from app.dependencies import get_current_user, require_administrator
from app.models import AuditRecord, Match, MatchEvent, MatchStatus, Role, Sport, Team, User
from app.records import require_match_operator
from app.routes.matches import serialize_match
from app.schemas import (
    AuditRecordResponse,
    EventCorrection,
    GoalCreate,
    MatchResponse,
    MatchResultUpdate,
    MatchStatusUpdate,
)


router = APIRouter(tags=["match operations"])

ALLOWED_TRANSITIONS = {
    MatchStatus.SCHEDULED: {MatchStatus.LIVE, MatchStatus.CANCELLED},
    MatchStatus.LIVE: {MatchStatus.PAUSED, MatchStatus.COMPLETED, MatchStatus.CANCELLED},
    MatchStatus.PAUSED: {MatchStatus.LIVE, MatchStatus.COMPLETED, MatchStatus.CANCELLED},
    MatchStatus.COMPLETED: set(),
    MatchStatus.CANCELLED: set(),
}


def _load_match(db: Session, match_id: int) -> Match:
    match = db.scalar(
        select(Match)
        .options(
            selectinload(Match.home_team),
            selectinload(Match.away_team),
            selectinload(Match.ground),
            selectinload(Match.referee),
            selectinload(Match.events).selectinload(MatchEvent.team),
            selectinload(Match.events).selectinload(MatchEvent.actor),
        )
        .where(Match.id == match_id)
        .execution_options(populate_existing=True)
        .with_for_update()
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found.")
    return match


def _current_score(db: Session, match: Match) -> dict[str, int]:
    home_score = db.scalar(
        select(func.count(MatchEvent.id)).where(
            MatchEvent.match_id == match.id,
            MatchEvent.team_id == match.home_team_id,
            MatchEvent.event_type == "goal",
            MatchEvent.is_active.is_(True),
        )
    )
    away_score = db.scalar(
        select(func.count(MatchEvent.id)).where(
            MatchEvent.match_id == match.id,
            MatchEvent.team_id == match.away_team_id,
            MatchEvent.event_type == "goal",
            MatchEvent.is_active.is_(True),
        )
    )
    return {"home_score": home_score or 0, "away_score": away_score or 0}


def _event_values(event: MatchEvent, team_name: str) -> dict:
    return {
        "event_type": event.event_type,
        "team_id": event.team_id,
        "team_name": team_name,
        "minute": event.minute,
        "period": event.period,
        "is_active": event.is_active,
    }


@router.get("/api/referee/matches/{match_id}", response_model=MatchResponse)
def referee_match_detail(
    match_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MatchResponse:
    if user.role != Role.REFEREE:
        raise HTTPException(status_code=403, detail="Referee access is required.")
    match = _load_match(db, match_id)
    if match.referee_user_id != user.id:
        raise HTTPException(status_code=404, detail="Assigned match not found.")
    return serialize_match(match)


@router.post("/api/matches/{match_id}/status", response_model=MatchResponse)
def update_match_status(
    match_id: int,
    payload: MatchStatusUpdate,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MatchResponse:
    match = _load_match(db, match_id)
    require_match_operator(actor, match)
    if payload.status not in ALLOWED_TRANSITIONS[match.status]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot change a {match.status.value} match to {payload.status.value}.",
        )
    if payload.status == MatchStatus.CANCELLED and actor.role != Role.ADMINISTRATOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an administrator can cancel a match.",
        )

    before = {"status": match.status.value}
    match.status = payload.status
    after = {"status": match.status.value}
    record_audit(db, actor, "match", match.id, "status_changed", before, after)
    db.commit()
    return serialize_match(_load_match(db, match.id))


@router.post(
    "/api/matches/{match_id}/events",
    response_model=MatchResponse,
    status_code=status.HTTP_201_CREATED,
)
def record_goal(
    match_id: int,
    payload: GoalCreate,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MatchResponse:
    match = _load_match(db, match_id)
    require_match_operator(actor, match)
    if match.competition is not None and match.competition.sport != Sport.FOOTBALL:
        raise HTTPException(
            status_code=422,
            detail="Goal events are supported only for football competitions.",
        )
    if match.status != MatchStatus.LIVE:
        raise HTTPException(status_code=409, detail="Goals can only be recorded during a live match.")
    if payload.team_id not in {match.home_team_id, match.away_team_id}:
        raise HTTPException(status_code=422, detail="The goal team must participate in this match.")

    before_score = _current_score(db, match)
    event = MatchEvent(
        match_id=match.id,
        event_type="goal",
        team_id=payload.team_id,
        minute=payload.minute,
        period=payload.period.strip() if payload.period else None,
        actor_user_id=actor.id,
        is_active=True,
    )
    db.add(event)
    db.flush()
    after_score = _current_score(db, match)
    record_audit(
        db,
        actor,
        "match_event",
        event.id,
        "goal_recorded",
        before_values=before_score,
        after_values=after_score,
    )
    db.commit()
    return serialize_match(_load_match(db, match.id))


@router.put("/api/matches/{match_id}/result", response_model=MatchResponse)
def record_sport_result(
    match_id: int,
    payload: MatchResultUpdate,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MatchResponse:
    match = _load_match(db, match_id)
    require_match_operator(actor, match)
    if match.status not in {MatchStatus.LIVE, MatchStatus.PAUSED} and not (
        match.status == MatchStatus.COMPLETED and match.result is not None
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "A result can be recorded only during a live or paused fixture. "
                "Completed fixtures accept reasoned corrections only."
            ),
        )
    if match.competition is None:
        raise HTTPException(
            status_code=409,
            detail="Assign this legacy fixture to a sport competition before recording a result.",
        )
    if match.competition.sport == Sport.FOOTBALL:
        raise HTTPException(
            status_code=422,
            detail="Football scores are derived from goal events.",
        )
    if match.result is not None and not payload.reason:
        raise HTTPException(
            status_code=422,
            detail="A reason is required when correcting a recorded result.",
        )

    result = payload.result
    result_sport = Sport(result.sport)
    if result_sport != match.competition.sport:
        raise HTTPException(
            status_code=422,
            detail=f"This competition requires a {match.competition.sport.value} result.",
        )
    if result_sport == Sport.CRICKET:
        participant_ids = {match.home_team_id, match.away_team_id}
        innings_team_ids = {innings.team_id for innings in result.innings}
        if innings_team_ids != participant_ids:
            raise HTTPException(
                status_code=422,
                detail="Cricket innings must belong to both participating teams only.",
            )

    before = match.result
    after = result.model_dump()
    match.result = after
    record_audit(
        db,
        actor,
        "match",
        match.id,
        "sport_result_recorded" if before is None else "sport_result_updated",
        before_values={"result": before},
        after_values={"result": after},
        reason=payload.reason,
    )
    db.commit()
    return serialize_match(_load_match(db, match.id))


@router.post(
    "/api/matches/{match_id}/events/{event_id}/correction",
    response_model=MatchResponse,
)
def correct_or_remove_event(
    match_id: int,
    event_id: int,
    payload: EventCorrection,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MatchResponse:
    match = _load_match(db, match_id)
    require_match_operator(actor, match)
    event = db.get(MatchEvent, event_id)
    if event is None or event.match_id != match.id:
        raise HTTPException(status_code=404, detail="Match event not found.")
    if (
        match.competition is not None
        and match.competition.sport != Sport.FOOTBALL
        and event.event_type == "goal"
    ):
        raise HTTPException(
            status_code=422,
            detail="Football goal events cannot be changed in another sport.",
        )
    if not event.is_active:
        raise HTTPException(status_code=409, detail="This event has already been removed.")

    before_score = _current_score(db, match)
    original_team = db.get(Team, event.team_id)
    if original_team is None:
        raise HTTPException(status_code=409, detail="The event team no longer exists.")
    before_event = _event_values(event, original_team.name)

    if payload.remove:
        event.is_active = False
    else:
        changes = payload.model_dump(
            exclude_unset=True,
            exclude={"reason", "remove"},
        )
        if any(value is None for value in changes.values()):
            raise HTTPException(status_code=422, detail="Correction values cannot be null.")
        if "team_id" in changes:
            if changes["team_id"] not in {match.home_team_id, match.away_team_id}:
                raise HTTPException(
                    status_code=422,
                    detail="A corrected goal must belong to one of the participating teams.",
                )
            event.team_id = changes["team_id"]
        if "minute" in changes:
            event.minute = changes["minute"]
        if "period" in changes:
            event.period = changes["period"].strip() if changes["period"] else None
        if before_event == _event_values(event, db.get(Team, event.team_id).name):
            raise HTTPException(status_code=422, detail="The correction does not change the event.")

    event.correction_reason = payload.reason
    db.flush()
    corrected_team = db.get(Team, event.team_id)
    after_event = _event_values(event, corrected_team.name if corrected_team else "")
    after_score = _current_score(db, match)
    record_audit(
        db,
        actor,
        "match_event",
        event.id,
        "event_removed" if payload.remove else "event_corrected",
        before_values={"event": before_event, **before_score},
        after_values={"event": after_event, **after_score},
        reason=payload.reason,
    )
    db.commit()
    return serialize_match(_load_match(db, match.id))


@router.get(
    "/api/admin/matches/{match_id}/audit",
    response_model=list[AuditRecordResponse],
)
def match_audit_history(
    match_id: int,
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> list[AuditRecordResponse]:
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found.")
    event_ids = select(MatchEvent.id).where(MatchEvent.match_id == match.id)
    records = db.execute(
        select(AuditRecord, User.username)
        .join(User, User.id == AuditRecord.actor_user_id)
        .where(
            or_(
                (AuditRecord.entity_type == "match")
                & (AuditRecord.entity_id == match.id),
                (AuditRecord.entity_type == "match_event")
                & AuditRecord.entity_id.in_(event_ids),
            )
        )
        .order_by(AuditRecord.created_at, AuditRecord.id)
    ).all()
    return [
        AuditRecordResponse(
            id=record.id,
            actor_username=username,
            entity_type=record.entity_type,
            entity_id=record.entity_id,
            operation=record.operation,
            before_values=record.before_values,
            after_values=record.after_values,
            reason=record.reason,
            created_at=record.created_at,
        )
        for record, username in records
    ]
