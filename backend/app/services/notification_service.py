import uuid
from datetime import UTC, datetime

from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Notification, NotificationType, User
from app.websocket.events import EventType, push


def add(db: Session, user_id: uuid.UUID, type: NotificationType, **payload) -> None:
    """Save a notification in the caller's transaction, and push it when that is saved."""
    notification = Notification(
        id=uuid.uuid4(), user_id=user_id, type=type, payload=jsonable_encoder(payload)
    )
    db.add(notification)
    push(
        db,
        [user_id],
        EventType.NOTIFICATION_NEW,
        notification={"id": notification.id, "type": type, "payload": notification.payload},
    )


def count_unread(db: Session, user: User) -> int:
    return db.scalar(
        select(func.count()).where(Notification.user_id == user.id, Notification.read_at.is_(None))
    )


def list_page(db: Session, user: User, limit: int, offset: int) -> tuple[list[Notification], int]:
    """One page, latest first."""
    query = select(Notification).where(Notification.user_id == user.id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(
        query.order_by(Notification.created_at.desc(), Notification.id).limit(limit).offset(offset)
    ).all()
    return list(rows), total


def _mark_read(db: Session, user: User, *which) -> None:
    changed = db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None), *which)
        .values(read_at=datetime.now(UTC))
    ).rowcount
    if changed:
        push(db, [user.id], EventType.NOTIFICATION_READ)
    db.commit()


def read_one(db: Session, user: User, notification_id: uuid.UUID) -> None:
    mine = select(Notification.id).where(
        Notification.id == notification_id, Notification.user_id == user.id
    )
    if db.scalar(mine) is None:
        raise NotFoundError("Notification not found")
    _mark_read(db, user, Notification.id == notification_id)


def read_all(db: Session, user: User, booking_id: uuid.UUID | None) -> None:
    if booking_id is None:
        _mark_read(db, user)
    else:
        _mark_read(db, user, Notification.payload["booking_id"].astext == str(booking_id))
