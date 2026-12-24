import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select, tuple_, update
from sqlalchemy.orm import Session, aliased, contains_eager, joinedload

from app.core.errors import ConflictError, NotFoundError
from app.models import (
    Booking,
    Conversation,
    CustomerProfile,
    Message,
    ProviderProfile,
    Role,
    User,
)
from app.schemas.chat import MessageOut
from app.services import booking_service
from app.websocket.events import EventType, push


def _own(user: User):
    """The chats of this person's bookings. Everyone else's do not exist for them."""
    query = (
        select(Conversation)
        .join(Conversation.booking)
        .options(
            contains_eager(Conversation.booking).options(
                joinedload(Booking.customer).joinedload(CustomerProfile.user),
                joinedload(Booking.provider).joinedload(ProviderProfile.user),
                joinedload(Booking.category),
            )
        )
    )
    if user.role == Role.CUSTOMER:
        return query.where(Booking.customer_id == user.customer_profile.id)
    if user.role == Role.PROVIDER:
        return query.where(Booking.provider_id == user.provider_profile.id)
    raise ValueError("Administrators have no chats")


def get(db: Session, user: User, conversation_id: uuid.UUID) -> Conversation:
    conversation = db.scalar(_own(user).where(Conversation.id == conversation_id))
    if conversation is None:
        raise NotFoundError("Chat not found")
    return conversation


def other_side(conversation: Conversation, user: User) -> CustomerProfile | ProviderProfile:
    booking = conversation.booking
    return booking.provider if user.role == Role.CUSTOMER else booking.customer


def partner_ids(db: Session, user: User) -> set[uuid.UUID]:
    """Everyone this person can write to now."""
    conversations = db.scalars(_own(user).where(Booking.is_open))
    return {other_side(conversation, user).user_id for conversation in conversations}


def _unread(user: User):
    return Message.sender_id != user.id, Message.read_at.is_(None)


def count_unread(db: Session, user: User) -> int:
    mine = _own(user).with_only_columns(Conversation.id)
    return db.scalar(select(func.count()).where(Message.conversation_id.in_(mine), *_unread(user)))


def list_page(
    db: Session, user: User, limit: int, offset: int
) -> tuple[list[tuple[Conversation, Message, int]], int]:
    """Chats that have messages, latest first, each with its last message and how many
    are unread."""
    latest = aliased(Message)
    latest_id = (
        select(latest.id)
        .where(latest.conversation_id == Conversation.id)
        .order_by(latest.created_at.desc(), latest.id.desc())
        .limit(1)
        .correlate(Conversation)
        .scalar_subquery()
    )
    other = aliased(Message)
    unread = (
        select(func.count(other.id))
        .where(
            other.conversation_id == Conversation.id,
            other.sender_id != user.id,
            other.read_at.is_(None),
        )
        .correlate(Conversation)
        .scalar_subquery()
    )
    query = _own(user).join(Message, Message.id == latest_id)
    total = db.scalar(query.with_only_columns(func.count(Conversation.id)))
    rows = db.execute(
        query.add_columns(Message, unread)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [tuple(row) for row in rows], total


def list_messages(
    db: Session, conversation: Conversation, before: uuid.UUID | None, limit: int
) -> tuple[list[Message], bool]:
    """Messages in the order they were sent, ending with the latest, or just before the
    given one. Also whether there are earlier ones."""
    query = select(Message).where(Message.conversation_id == conversation.id)
    if before is not None:
        earliest = db.get(Message, before)
        if earliest is None or earliest.conversation_id != conversation.id:
            raise NotFoundError("Message not found")
        query = query.where(
            tuple_(Message.created_at, Message.id) < tuple_(earliest.created_at, earliest.id)
        )
    rows = db.scalars(
        query.order_by(Message.created_at.desc(), Message.id.desc()).limit(limit + 1)
    ).all()
    return list(rows[:limit][::-1]), len(rows) > limit


def send(db: Session, user: User, conversation_id: uuid.UUID, body: str) -> Message:
    booking_service.cancel_overdue(db)
    conversation = get(db, user, conversation_id)
    if not conversation.booking.is_open:
        raise ConflictError("This booking has ended, so its chat is closed")
    message = Message(conversation_id=conversation.id, sender_id=user.id, body=body)
    db.add(message)
    db.flush()
    push(
        db,
        (user.id, other_side(conversation, user).user_id),
        EventType.MESSAGE_NEW,
        message=MessageOut.model_validate(message),
        sender_name=user.full_name,
    )
    db.commit()
    return message


def mark_read(db: Session, user: User, conversation_id: uuid.UUID) -> None:
    """Mark everything the other side wrote as seen."""
    conversation = get(db, user, conversation_id)
    now = datetime.now(UTC)
    changed = db.execute(
        update(Message)
        .where(Message.conversation_id == conversation.id, *_unread(user))
        .values(read_at=now)
    ).rowcount
    if changed:
        push(
            db,
            (user.id, other_side(conversation, user).user_id),
            EventType.MESSAGE_READ,
            conversation_id=conversation.id,
            reader_id=user.id,
            read_at=now,
        )
    db.commit()
