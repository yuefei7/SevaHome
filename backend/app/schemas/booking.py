import uuid
from datetime import datetime

from pydantic import AwareDatetime, BaseModel, Field

from app.models import BookingStatus, District, PaymentMethod, Role
from app.schemas.complaint import ComplaintOut
from app.schemas.customer import AddressOut
from app.schemas.fields import CareNotes, OptionalReason
from app.schemas.payment import PaymentOut
from app.schemas.review import ReviewOut
from app.schemas.service import CategoryOut
from app.services.availability_service import MAX_HOURS
from app.services.booking_service import BookingAction


class BookingCreate(BaseModel):
    provider_id: uuid.UUID
    category_id: uuid.UUID
    address_id: uuid.UUID
    start: AwareDatetime = Field(description="One of the start times from /providers/{id}/slots")
    hours: int = Field(ge=1, le=MAX_HOURS)
    care_notes: CareNotes = Field(
        default="", description="Needed for care services, and accepted only for them"
    )


class ActionRequest(BaseModel):
    reason: OptionalReason = Field(
        default="", description="Needed when a provider cancels. Kept only for reject and cancel"
    )


class StatusChangeOut(BaseModel):
    status: BookingStatus
    at: datetime
    by: Role | None = Field(description="Null if it happened automatically")
    reason: str


class BookingOut(BaseModel):
    """A booking as one of its two sides sees it. Fields that are null are hidden from
    this person at this point."""

    id: uuid.UUID
    status: BookingStatus
    category: CategoryOut
    start: datetime
    end: datetime
    hours: int
    price_paisa: int
    provider_id: uuid.UUID
    provider_name: str
    customer_name: str
    district: District
    address: AddressOut | None
    care_notes: str | None
    other_phone: str | None = Field(description="Phone number of the other side")
    customer_confirmed_at: datetime | None
    created_at: datetime
    actions: list[BookingAction] = Field(description="What this person can do now")
    commission_paisa: int | None = Field(
        description="Sewa Home's share, shown to the provider once the work is finished"
    )
    payment: PaymentOut | None = Field(description="Cash to be paid, or the payment that was made")
    payment_methods: list[PaymentMethod] = Field(description="How this person can pay now")
    unfinished_payment: PaymentOut | None = Field(
        description="An eSewa payment that the customer began, whose result is not known yet"
    )
    review: ReviewOut | None
    can_review: bool


class BookingDetailOut(BookingOut):
    history: list[StatusChangeOut]
    conversation_id: uuid.UUID
    complaints: list[ComplaintOut] = Field(description="This person's own complaints")
    can_complain: bool


class AdminBookingOut(BaseModel):
    id: uuid.UUID
    status: BookingStatus
    service: str
    customer_name: str
    provider_name: str
    district: District
    start: datetime
    end: datetime
    price_paisa: int
    created_at: datetime


class AdminBookingPage(BaseModel):
    items: list[AdminBookingOut]
    total: int


class BookingPage(BaseModel):
    items: list[BookingOut]
    total: int
