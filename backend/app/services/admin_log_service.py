import uuid

from sqlalchemy.orm import Session

from app.models import AdminActivityLog, User


def record(
    db: Session, admin: User, action: str, table: str, target_id: uuid.UUID, **details
) -> None:
    """Add a log row to the caller's transaction, so the action and its record are
    saved together or not at all."""
    db.add(
        AdminActivityLog(
            admin_id=admin.id,
            action=action,
            target_table=table,
            target_id=target_id,
            details=details,
        )
    )
