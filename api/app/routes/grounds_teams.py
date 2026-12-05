from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit import record_audit
from app.db import get_db
from app.dependencies import require_administrator
from app.models import Ground, Team, User
from app.schemas import (
    GroundCreate,
    GroundResponse,
    GroundUpdate,
    TeamCreate,
    TeamResponse,
    TeamUpdate,
)


router = APIRouter(prefix="/api/admin", tags=["grounds and teams"])


def _update_record(
    record: Ground | Team,
    changes: dict[str, Any],
    db: Session,
    actor: User,
    entity_type: str,
) -> None:
    before = {field: getattr(record, field) for field in changes}
    for field, value in changes.items():
        setattr(record, field, value)
    after = {field: getattr(record, field) for field in changes}
    record_audit(db, actor, entity_type, record.id, "updated", before, after)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"That {entity_type} name is already in use.") from exc
    db.refresh(record)


@router.get("/grounds", response_model=list[GroundResponse])
def list_grounds(
    include_inactive: bool = False,
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> list[Ground]:
    statement = select(Ground).order_by(Ground.name)
    if not include_inactive:
        statement = statement.where(Ground.is_active.is_(True))
    return list(db.scalars(statement).all())


@router.post("/grounds", response_model=GroundResponse, status_code=status.HTTP_201_CREATED)
def create_ground(
    payload: GroundCreate,
    actor: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> Ground:
    ground = Ground(name=payload.name, description=payload.description)
    db.add(ground)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="That ground name is already in use.") from exc
    record_audit(
        db,
        actor,
        "ground",
        ground.id,
        "created",
        after_values={"name": ground.name, "description": ground.description, "is_active": True},
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="That ground name is already in use.") from exc
    db.refresh(ground)
    return ground


@router.patch("/grounds/{ground_id}", response_model=GroundResponse)
def update_ground(
    ground_id: int,
    payload: GroundUpdate,
    actor: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> Ground:
    ground = db.get(Ground, ground_id)
    if ground is None:
        raise HTTPException(status_code=404, detail="Ground not found.")
    changes = payload.model_dump(exclude_unset=True)
    if any(value is None for field, value in changes.items() if field != "description"):
        raise HTTPException(status_code=422, detail="Ground name and active state cannot be null.")
    _update_record(ground, changes, db, actor, "ground")
    return ground


@router.get("/teams", response_model=list[TeamResponse])
def list_teams(
    include_inactive: bool = False,
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> list[Team]:
    statement = select(Team).order_by(Team.name)
    if not include_inactive:
        statement = statement.where(Team.is_active.is_(True))
    return list(db.scalars(statement).all())


@router.post("/teams", response_model=TeamResponse, status_code=status.HTTP_201_CREATED)
def create_team(
    payload: TeamCreate,
    actor: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> Team:
    team = Team(name=payload.name, organization=payload.organization)
    db.add(team)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="That team name is already in use.") from exc
    record_audit(
        db,
        actor,
        "team",
        team.id,
        "created",
        after_values={"name": team.name, "organization": team.organization, "is_active": True},
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="That team name is already in use.") from exc
    db.refresh(team)
    return team


@router.patch("/teams/{team_id}", response_model=TeamResponse)
def update_team(
    team_id: int,
    payload: TeamUpdate,
    actor: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> Team:
    team = db.get(Team, team_id)
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found.")
    changes = payload.model_dump(exclude_unset=True)
    if any(value is None for field, value in changes.items() if field != "organization"):
        raise HTTPException(status_code=422, detail="Team name and active state cannot be null.")
    _update_record(team, changes, db, actor, "team")
    return team
