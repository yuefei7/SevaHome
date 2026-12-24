import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.dependencies.auth import CustomerOrProvider
from app.dependencies.database import DbSession
from app.schemas.chat import UnreadOut
from app.schemas.notification import NotificationOut, NotificationPage
from app.services import booking_service, conversation_service, notification_service

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("")
def list_notifications(
    user: CustomerOrProvider,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> NotificationPage:
    """The signed-in person's notifications, latest first."""
    items, total = notification_service.list_page(db, user, limit, offset)
    return NotificationPage(
        items=[NotificationOut.model_validate(item) for item in items], total=total
    )


@router.get("/unread")
def count_unread(user: CustomerOrProvider, db: DbSession) -> UnreadOut:
    """The two numbers shown at the top of every page."""
    # This runs whenever someone opens the site, so late requests are found here too.
    booking_service.cancel_overdue(db)
    return UnreadOut(
        messages=conversation_service.count_unread(db, user),
        notifications=notification_service.count_unread(db, user),
    )


@router.post("/read-all", status_code=status.HTTP_204_NO_CONTENT)
def read_all(
    user: CustomerOrProvider,
    db: DbSession,
    booking_id: Annotated[
        uuid.UUID | None, Query(description="Only the notifications about this booking")
    ] = None,
) -> None:
    notification_service.read_all(db, user, booking_id)


@router.post("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def read_one(notification_id: uuid.UUID, user: CustomerOrProvider, db: DbSession) -> None:
    notification_service.read_one(db, user, notification_id)
