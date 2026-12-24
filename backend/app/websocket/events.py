"""What the server sends over a WebSocket, as JSON with a `type` and that type's fields."""

import json
import uuid
from collections.abc import Iterable
from enum import StrEnum

from fastapi.encoders import jsonable_encoder
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.websocket.manager import manager

_WAITING = "websocket_events"


class EventType(StrEnum):
    BOOKING_CREATED = "booking.created"
    BOOKING_STATUS_CHANGED = "booking.status_changed"
    MESSAGE_NEW = "message.new"
    MESSAGE_READ = "message.read"
    NOTIFICATION_NEW = "notification.new"
    NOTIFICATION_READ = "notification.read"
    PRESENCE_CHANGED = "presence.changed"
    TYPING = "typing"


def send_now(user_ids: Iterable[uuid.UUID], type: EventType, **fields) -> None:
    """For events that save nothing."""
    manager.send(user_ids, json.dumps(jsonable_encoder({"type": type, **fields})))


def push(db: Session, user_ids: Iterable[uuid.UUID], type: EventType, **fields) -> None:
    """Send an event once the current transaction is saved. If it is rolled back, nobody
    hears of it, and whoever does hear can already load the new data."""
    message = json.dumps(jsonable_encoder({"type": type, **fields}))
    db.info.setdefault(_WAITING, []).append((tuple(user_ids), message))


@event.listens_for(SessionLocal, "after_commit")
def _send_waiting(db: Session) -> None:
    for user_ids, message in db.info.pop(_WAITING, ()):
        manager.send(user_ids, message)


@event.listens_for(SessionLocal, "after_rollback")
def _drop_waiting(db: Session) -> None:
    db.info.pop(_WAITING, None)
