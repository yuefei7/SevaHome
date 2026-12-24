import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models import BookingStatus, ComplaintStatus
from app.schemas.fields import ComplaintAnswer, ComplaintText
from app.schemas.user import UserOut


class ComplaintCreate(BaseModel):
    booking_id: uuid.UUID
    description: ComplaintText


class ComplaintOut(BaseModel):
    """A complaint as the person who sent it sees it."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    description: str
    status: ComplaintStatus
    answer: str
    created_at: datetime
    handled_at: datetime | None


class ComplaintBooking(BaseModel):
    id: uuid.UUID
    status: BookingStatus
    service: str
    start: datetime


class AdminComplaintOut(ComplaintOut):
    raised_by: UserOut
    about: UserOut = Field(description="The other side of the booking")
    booking: ComplaintBooking


class AdminComplaintPage(BaseModel):
    items: list[AdminComplaintOut]
    total: int


class ComplaintAnswered(BaseModel):
    status: Literal[ComplaintStatus.RESOLVED, ComplaintStatus.DISMISSED]
    answer: ComplaintAnswer = Field(description="Shown to the person who sent the complaint")
