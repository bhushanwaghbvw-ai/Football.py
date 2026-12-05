from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_administrator
from app.models import Role, User
from app.schemas import CreateUserRequest, UpdateUserRequest, UserResponse
from app.security import hash_password


router = APIRouter(prefix="/api/admin/users", tags=["user administration"])


@router.get("", response_model=list[UserResponse])
def list_users(
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> list[User]:
    return list(db.scalars(select(User).order_by(User.username)).all())


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: CreateUserRequest,
    _: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> User:
    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="That username is already in use.") from exc
    db.refresh(user)
    return user


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    payload: UpdateUserRequest,
    administrator: User = Depends(require_administrator),
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Account not found.")

    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide a role or active-state change.")
    if any(value is None for value in changes.values()):
        raise HTTPException(status_code=422, detail="Role and active-state values cannot be null.")

    next_role = changes.get("role", user.role)
    next_active = changes.get("is_active", user.is_active)
    if user.id == administrator.id and (
        next_role != Role.ADMINISTRATOR or not next_active
    ):
        raise HTTPException(
            status_code=400,
            detail="You cannot remove your own administrator access or deactivate yourself.",
        )

    loses_admin_access = (
        user.role == Role.ADMINISTRATOR
        and user.is_active
        and (next_role != Role.ADMINISTRATOR or not next_active)
    )
    if loses_admin_access:
        active_admins = db.scalar(
            select(func.count()).select_from(User).where(
                User.role == Role.ADMINISTRATOR,
                User.is_active.is_(True),
            )
        )
        if active_admins <= 1:
            raise HTTPException(
                status_code=400,
                detail="The last active administrator cannot be demoted or deactivated.",
            )

    for field, value in changes.items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user
