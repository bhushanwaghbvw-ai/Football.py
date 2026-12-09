from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Branch, Ground, Match, MatchStatus, Role, Team, User


CONFLICT_STATUSES = (MatchStatus.SCHEDULED, MatchStatus.LIVE, MatchStatus.PAUSED)


def ensure_active_ground(db: Session, ground_id: int) -> Ground:
    ground = db.get(Ground, ground_id)
    if ground is None or not ground.is_active:
        raise HTTPException(status_code=422, detail="Choose an active ground.")
    if ground.branch_id is None:
        raise HTTPException(status_code=422, detail="Assign the ground to an active branch.")
    ensure_active_branch(db, ground.branch_id)
    return ground


def ensure_active_team(db: Session, team_id: int) -> Team:
    team = db.get(Team, team_id)
    if team is None or not team.is_active:
        raise HTTPException(status_code=422, detail="Choose an active team.")
    if team.branch_id is None:
        raise HTTPException(status_code=422, detail="Assign the team to an active branch.")
    ensure_active_branch(db, team.branch_id)
    return team


def ensure_active_branch(db: Session, branch_id: int) -> Branch:
    branch = db.get(Branch, branch_id)
    if branch is None or not branch.is_active:
        raise HTTPException(status_code=422, detail="Choose an active branch.")
    return branch


def ensure_assigned_referee(db: Session, user_id: int) -> User:
    referee = db.get(User, user_id)
    if referee is None or not referee.is_active or referee.role != Role.REFEREE:
        raise HTTPException(status_code=422, detail="Choose an active referee account.")
    return referee


def find_ground_conflicts(
    db: Session,
    ground_id: int,
    starts_at,
    duration_minutes: int,
    exclude_match_id: int | None = None,
) -> list[Match]:
    proposed_end = starts_at + timedelta(minutes=duration_minutes)
    statement = select(Match).where(
        Match.ground_id == ground_id,
        Match.status.in_(CONFLICT_STATUSES),
    )
    if exclude_match_id is not None:
        statement = statement.where(Match.id != exclude_match_id)

    conflicts = []
    for existing in db.scalars(statement).all():
        existing_end = existing.scheduled_start_at + timedelta(
            minutes=existing.scheduled_duration_minutes
        )
        if existing.scheduled_start_at < proposed_end and existing_end > starts_at:
            conflicts.append(existing)
    return conflicts


def require_match_operator(user: User, match: Match) -> None:
    if user.role == Role.ADMINISTRATOR:
        return
    if user.role == Role.REFEREE and match.referee_user_id == user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Only an administrator or the assigned referee can update this match.",
    )
