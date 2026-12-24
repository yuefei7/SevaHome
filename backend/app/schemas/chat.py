import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import BookingStatus
from app.schemas.fields import MessageBody


class MessageCreate(BaseModel):
    body: MessageBody


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    sender_id: uuid.UUID
    body: str
    created_at: datetime
    read_at: datetime | None = Field(description="When the other side saw it")


class MessagePage(BaseModel):
    items: list[MessageOut] = Field(description="Oldest first")
    has_earlier: bool


class ConversationOut(BaseModel):
    id: uuid.UUID
    booking_id: uuid.UUID
    booking_status: BookingStatus
    category_name: str
    start: datetime
    other_name: str
    other_photo_url: str | None
    can_send: bool = Field(description="False once the booking has ended")
    other_online: bool = Field(description="Always false once the booking has ended")
    other_last_seen_at: datetime | None


class ConversationSummaryOut(ConversationOut):
    last_message: MessageOut
    unread: int


class ConversationPage(BaseModel):
    items: list[ConversationSummaryOut]
    total: int


class UnreadOut(BaseModel):
    messages: int
    notifications: int
