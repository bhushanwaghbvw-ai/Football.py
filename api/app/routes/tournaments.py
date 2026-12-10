from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.audit import record_audit
from app.db import get_db
from app.dependencies import require_administrator
from app.models import AuditRecord, Competition, CompetitionTeam, Tournament, User
from app.records import ensure_active_team
from app.schemas import (
    CompetitionCreate,
    CompetitionResponse,
    CompetitionTeamCreate,
    AuditRecordResponse,
    TournamentCreate,
    TournamentResponse,
)


router = APIRouter(tags=["tournaments"])


def _serialize_competition(competition: Competition) -> CompetitionResponse:
    return CompetitionResponse(
        id=competition.id,
        tournament_id=competition.tournament_id,
        tournament_name=competition.tournament.name,
        name=competition.name,
        sport=competition.sport,
        is_active=competition.is_active,
    )


@router.get("/api/tournaments", response_model=list[TournamentResponse])
def public_tournaments(db: Session = Depends(get_db)) -> list[TournamentResponse]:
    tournaments = db.scalars(
        select(Tournament)
        .where(Tournament.is_active.is_(True))
        .order_by(Tournament.name, Tournament.id)
    ).all()
    return [
        TournamentResponse(
            id=tournament.id,
            name=tournament.name,
            description=tournament.description,
            is_active=tournament.is_active,
        )
        for tournament in tournaments
    ]


@router.get(
    "/api/tournaments/{tournament_id}/competitions",
    response_model=list[CompetitionResponse],
)
def public_competitions(
    tournament_id: int,
    db: Session = Depends(get_db),
) -> list[CompetitionResponse]:
    tournament = db.get(Tournament, tournament_id)
    if tournament is None or not tournament.is_active:
        raise HTTPException(status_code=404, detail="Tournament not found.")
    competitions = db.scalars(
        select(Competition)
        .options(selectinload(Competition.tournament))
        .where(
            Competition.tournament_id == tournament_id,
            Competition.is_active.is_(True),
        )
        .order_by(Competition.name, Competition.id)
    ).all()
    return [_serialize_competition(item) for item in competitions]


@router.post(
    "/api/admin/tournaments",
    response_model=TournamentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_tournament(
    payload: TournamentCreate,
    actor: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> TournamentResponse:
    tournament = Tournament(name=payload.name, description=payload.description)
    db.add(tournament)
    db.flush()
    record_audit(
        db,
        actor,
        "tournament",
        tournament.id,
        "created",
        after_values={"name": tournament.name, "description": tournament.description},
    )
    db.commit()
    return TournamentResponse(
        id=tournament.id,
        name=tournament.name,
        description=tournament.description,
        is_active=tournament.is_active,
    )


@router.get(
    "/api/admin/tournaments",
    response_model=list[TournamentResponse],
)
def admin_tournaments(
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> list[TournamentResponse]:
    return [
        TournamentResponse(
            id=item.id,
            name=item.name,
            description=item.description,
            is_active=item.is_active,
        )
        for item in db.scalars(select(Tournament).order_by(Tournament.name)).all()
    ]


@router.get("/api/admin/competitions/lookup")
def admin_competition_lookup(
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> list[dict[str, int | str]]:
    competitions = db.scalars(
        select(Competition)
        .join(Tournament, Competition.tournament_id == Tournament.id)
        .options(selectinload(Competition.tournament))
        .where(
            Competition.is_active.is_(True),
            Tournament.is_active.is_(True),
        )
        .order_by(Tournament.name, Competition.name, Competition.id)
    ).all()
    return [
        {
            "id": item.id,
            "name": item.name,
            "sport": item.sport.value,
            "tournament_id": item.tournament_id,
            "tournament_name": item.tournament.name,
        }
        for item in competitions
    ]


@router.post(
    "/api/admin/tournaments/{tournament_id}/competitions",
    response_model=CompetitionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_competition(
    tournament_id: int,
    payload: CompetitionCreate,
    actor: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> CompetitionResponse:
    tournament = db.get(Tournament, tournament_id)
    if tournament is None or not tournament.is_active:
        raise HTTPException(status_code=404, detail="Tournament not found.")
    duplicate = db.scalar(
        select(Competition).where(
            Competition.tournament_id == tournament_id,
            Competition.name == payload.name,
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=409,
            detail="A competition with this name already exists in the tournament.",
        )
    competition = Competition(
        tournament_id=tournament_id,
        name=payload.name,
        sport=payload.sport,
    )
    db.add(competition)
    db.flush()
    record_audit(
        db,
        actor,
        "competition",
        competition.id,
        "created",
        after_values={
            "tournament_id": tournament_id,
            "name": competition.name,
            "sport": competition.sport.value,
        },
    )
    db.commit()
    competition = db.scalar(
        select(Competition)
        .options(selectinload(Competition.tournament))
        .where(Competition.id == competition.id)
    )
    if competition is None:
        raise HTTPException(status_code=500, detail="The saved competition could not be loaded.")
    return _serialize_competition(competition)


@router.post(
    "/api/admin/competitions/{competition_id}/teams",
    status_code=status.HTTP_201_CREATED,
)
def add_competition_team(
    competition_id: int,
    payload: CompetitionTeamCreate,
    actor: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    competition = db.get(Competition, competition_id)
    if competition is None or not competition.is_active:
        raise HTTPException(status_code=404, detail="Competition not found.")
    team = ensure_active_team(db, payload.team_id)
    existing = db.scalar(
        select(CompetitionTeam).where(
            CompetitionTeam.competition_id == competition_id,
            CompetitionTeam.team_id == team.id,
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="This team is already in the competition.")
    entry = CompetitionTeam(competition_id=competition_id, team_id=team.id)
    db.add(entry)
    db.flush()
    record_audit(
        db,
        actor,
        "competition_team",
        entry.id,
        "created",
        after_values={
            "competition_id": competition_id,
            "team_id": team.id,
            "team_name": team.name,
        },
    )
    db.commit()
    return {"competition_id": competition_id, "team_id": team.id}


@router.get("/api/admin/competitions/{competition_id}/teams")
def admin_competition_teams(
    competition_id: int,
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> list[dict[str, int | str]]:
    competition = db.get(Competition, competition_id)
    if competition is None:
        raise HTTPException(status_code=404, detail="Competition not found.")
    entries = db.scalars(
        select(CompetitionTeam)
        .options(selectinload(CompetitionTeam.team))
        .where(CompetitionTeam.competition_id == competition_id)
        .order_by(CompetitionTeam.id)
    ).all()
    return [
        {"team_id": entry.team_id, "team_name": entry.team.name}
        for entry in entries
    ]


@router.get(
    "/api/admin/tournaments/{tournament_id}/audit",
    response_model=list[AuditRecordResponse],
)
def tournament_audit_history(
    tournament_id: int,
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> list[AuditRecordResponse]:
    if db.get(Tournament, tournament_id) is None:
        raise HTTPException(status_code=404, detail="Tournament not found.")
    competition_ids = select(Competition.id).where(
        Competition.tournament_id == tournament_id
    )
    entry_ids = select(CompetitionTeam.id).where(
        CompetitionTeam.competition_id.in_(competition_ids)
    )
    records = db.execute(
        select(AuditRecord, User.username)
        .join(User, User.id == AuditRecord.actor_user_id)
        .where(
            or_(
                (AuditRecord.entity_type == "tournament")
                & (AuditRecord.entity_id == tournament_id),
                (AuditRecord.entity_type == "competition")
                & AuditRecord.entity_id.in_(competition_ids),
                (AuditRecord.entity_type == "competition_team")
                & AuditRecord.entity_id.in_(entry_ids),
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
