from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditRecord, User


def record_audit(
    db: Session,
    actor: User,
    entity_type: str,
    entity_id: int,
    operation: str,
    before_values: dict[str, Any] | None = None,
    after_values: dict[str, Any] | None = None,
    reason: str | None = None,
) -> None:
    db.add(
        AuditRecord(
            actor_user_id=actor.id,
            entity_type=entity_type,
            entity_id=entity_id,
            operation=operation,
            before_values=before_values,
            after_values=after_values,
            reason=reason,
            created_at=datetime.now(timezone.utc),
        )
    )
