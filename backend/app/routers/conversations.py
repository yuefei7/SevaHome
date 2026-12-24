import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, status

from app.core.rate_limit import MESSAGE_LIMIT, by_session, limiter
from app.dependencies.auth import CustomerOrProvider
from app.dependencies.database import DbSession
from app.models import Conversation, ProviderProfile, User
from app.schemas.chat import (
    ConversationOut,
    ConversationPage,
    ConversationSummaryOut,
    MessageCreate,
    MessageOut,
    MessagePage,
)
from app.services import conversation_service
from app.websocket.manager import manager

router = APIRouter(prefix="/conversations", tags=["Messages"])


def _to_out(conversation: Conversation, user: User) -> ConversationOut:
    booking = conversation.booking
    other = conversation_service.other_side(conversation, user)
    return ConversationOut(
        id=conversation.id,
        booking_id=booking.id,
        booking_status=booking.status,
        category_name=booking.category.name,
        start=booking.slot.lower,
        other_name=other.full_name,
        other_photo_url=other.photo_url if isinstance(other, ProviderProfile) else None,
        can_send=booking.is_open,
        other_online=booking.is_open and manager.is_online(other.user_id),
        other_last_seen_at=other.user.last_seen_at if booking.is_open else None,
    )


@router.get("")
def list_conversations(
    user: CustomerOrProvider,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> ConversationPage:
    """Chats that have messages, latest first. A booking's `conversation_id` opens its
    chat before anyone has written."""
    rows, total = conversation_service.list_page(db, user, limit, offset)
    items = [
        ConversationSummaryOut(
            **_to_out(conversation, user).model_dump(),
            last_message=MessageOut.model_validate(message),
            unread=unread,
        )
        for conversation, message, unread in rows
    ]
    return ConversationPage(items=items, total=total)


@router.get("/{conversation_id}")
def get_conversation(
    conversation_id: uuid.UUID, user: CustomerOrProvider, db: DbSession
) -> ConversationOut:
    return _to_out(conversation_service.get(db, user, conversation_id), user)


@router.get("/{conversation_id}/messages")
def list_messages(
    conversation_id: uuid.UUID,
    user: CustomerOrProvider,
    db: DbSession,
    before: Annotated[
        uuid.UUID | None, Query(description="Id of the earliest message already loaded")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> MessagePage:
    conversation = conversation_service.get(db, user, conversation_id)
    messages, has_earlier = conversation_service.list_messages(db, conversation, before, limit)
    return MessagePage(
        items=[MessageOut.model_validate(message) for message in messages],
        has_earlier=has_earlier,
    )


@router.post("/{conversation_id}/messages", status_code=status.HTTP_201_CREATED)
@limiter.limit(MESSAGE_LIMIT, key_func=by_session)
def send_message(
    request: Request,
    conversation_id: uuid.UUID,
    data: MessageCreate,
    user: CustomerOrProvider,
    db: DbSession,
) -> MessageOut:
    """Write to the other side, until the booking has ended."""
    return MessageOut.model_validate(
        conversation_service.send(db, user, conversation_id, data.body)
    )


@router.post("/{conversation_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def read_messages(conversation_id: uuid.UUID, user: CustomerOrProvider, db: DbSession) -> None:
    """Mark the other side's messages as seen."""
    conversation_service.mark_read(db, user, conversation_id)
