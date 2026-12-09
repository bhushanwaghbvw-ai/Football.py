from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit import record_audit
from app.db import get_db
from app.dependencies import require_administrator
from app.models import Branch, User
from app.schemas import BranchCreate, BranchResponse, BranchUpdate


router = APIRouter(tags=["branches"])


@router.get("/api/branches", response_model=list[BranchResponse])
def public_branch_list(db: Session = Depends(get_db)) -> list[Branch]:
    return list(
        db.scalars(
            select(Branch)
            .where(Branch.is_active.is_(True))
            .order_by(func.lower(Branch.name), Branch.id)
        ).all()
    )


@router.get("/api/admin/branches", response_model=list[BranchResponse])
def admin_branch_list(
    include_inactive: bool = False,
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> list[Branch]:
    statement = select(Branch).order_by(func.lower(Branch.name), Branch.id)
    if not include_inactive:
        statement = statement.where(Branch.is_active.is_(True))
    return list(db.scalars(statement).all())


@router.post(
    "/api/admin/branches",
    response_model=BranchResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_branch(
    payload: BranchCreate,
    actor: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> Branch:
    branch = Branch(name=payload.name)
    db.add(branch)
    try:
        db.flush()
        record_audit(
            db,
            actor,
            "branch",
            branch.id,
            "created",
            after_values={"name": branch.name, "is_active": True},
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="That branch name is already in use.") from exc
    db.refresh(branch)
    return branch


@router.patch("/api/admin/branches/{branch_id}", response_model=BranchResponse)
def update_branch(
    branch_id: int,
    payload: BranchUpdate,
    actor: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> Branch:
    branch = db.get(Branch, branch_id)
    if branch is None:
        raise HTTPException(status_code=404, detail="Branch not found.")
    changes = payload.model_dump(exclude_unset=True)
    if any(value is None for value in changes.values()):
        raise HTTPException(status_code=422, detail="Branch name and active state cannot be null.")
    before = {field: getattr(branch, field) for field in changes}
    for field, value in changes.items():
        setattr(branch, field, value)
    after = {field: getattr(branch, field) for field in changes}
    record_audit(db, actor, "branch", branch.id, "updated", before, after)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="That branch name is already in use.") from exc
    db.refresh(branch)
    return branch
