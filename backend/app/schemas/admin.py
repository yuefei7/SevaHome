import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models import BookingStatus
from app.schemas.fields import OptionalReason


class Suspension(BaseModel):
    is_suspended: bool
    reason: OptionalReason = Field(
        default="", description="Needed to suspend. Only administrators see it"
    )


class ActivityOut(BaseModel):
    id: uuid.UUID
    admin_email: str
    action: str
    target: str | None = Field(description="Whose or which row it was. Null if it is gone")
    details: dict[str, Any]
    created_at: datetime


class ActivityPage(BaseModel):
    items: list[ActivityOut]
    total: int


class DayCount(BaseModel):
    day: date
    bookings: int


class ServiceCount(BaseModel):
    service: str
    bookings: int


class AnalyticsOut(BaseModel):
    customers: int
    workers: int
    verified_workers: int
    suspended_users: int
    ids_waiting: int
    open_complaints: int
    bookings: dict[BookingStatus, int] = Field(description="How many there are of each status")
    finished_value_paisa: int = Field(description="Price of all finished jobs")
    commission_paisa: int = Field(description="Sewa Home's share of all finished jobs")
    commission_owed_paisa: int = Field(description="The part that workers still have to pay")
    rating_avg: float | None = Field(description="Of all reviews that are not hidden")
    rating_count: int
    days: list[DayCount] = Field(description="Requests on each of the last 30 days, in Nepal")
    services: list[ServiceCount] = Field(description="Most requested in the same 30 days")
