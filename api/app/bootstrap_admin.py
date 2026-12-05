import sys

from alembic import command
from alembic.config import Config
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import Role, User
from app.security import hash_password


def main() -> int:
    settings = get_settings()
    username = settings.bootstrap_admin_username.strip().lower()
    password = settings.bootstrap_admin_password
    if not username or len(password) < 12:
        print(
            "Set BOOTSTRAP_ADMIN_USERNAME and a BOOTSTRAP_ADMIN_PASSWORD "
            "of at least 12 characters in .env.",
            file=sys.stderr,
        )
        return 2

    command.upgrade(Config("api/alembic.ini"), "head")
    with SessionLocal() as db:
        existing_admin = db.scalar(
            select(User).where(User.role == Role.ADMINISTRATOR, User.is_active.is_(True))
        )
        if existing_admin is not None:
            print("An active administrator already exists; no account was changed.", file=sys.stderr)
            return 1

        if db.scalar(select(User).where(User.username == username)) is not None:
            print("The bootstrap username is already assigned to another account.", file=sys.stderr)
            return 1

        db.add(
            User(
                username=username,
                password_hash=hash_password(password),
                role=Role.ADMINISTRATOR,
            )
        )
        db.commit()
    print(f"Created initial administrator account '{username}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
