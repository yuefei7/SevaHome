from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    ColumnElement,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    and_,
    or_,
    text,
)
from sqlalchemy.dialects.postgresql import TSTZRANGE, ExcludeConstraint, Range
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, checked_enum
from app.models.customer import Address, CustomerProfile
from app.models.provider import ProviderProfile
from app.models.service import ServiceCategory
from app.models.user import User

if TYPE_CHECKING:
    from app.models.chat import Conversation
    from app.models.complaint import Complaint
    from app.models.payment import Payment
    from app.models.review import Review


class BookingStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    CONFIRMED = "confirmed"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


# While a booking has one of these, nobody else can book the provider at that time.
ACTIVE_STATUSES = (
    BookingStatus.PENDING,
    BookingStatus.ACCEPTED,
    BookingStatus.CONFIRMED,
    BookingStatus.IN_PROGRESS,
)


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("hours > 0", name="hours_positive"),
        CheckConstraint("price_paisa > 0", name="price_positive"),
        CheckConstraint("commission_paisa BETWEEN 0 AND price_paisa", name="commission"),
        # The final word on double booking: PostgreSQL refuses a second active booking
        # that overlaps, even if two requests arrive at the same moment.
        ExcludeConstraint(
            ("provider_id", "="),
            ("slot", "&&"),
            name="ex_bookings_no_overlap",
            using="gist",
            where=text("status IN ('pending', 'accepted', 'confirmed', 'in_progress')"),
        ),
        Index(None, "customer_id", "created_at"),
        Index(None, "provider_id", "created_at"),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customer_profiles.id", ondelete="RESTRICT")
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("provider_profiles.id", ondelete="RESTRICT")
    )
    # The category, not the provider_services row, because a provider can stop
    # offering a service while its bookings must stay.
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_categories.id", ondelete="RESTRICT"), index=True
    )
    address_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("addresses.id", ondelete="RESTRICT"), index=True
    )
    slot: Mapped[Range[datetime]] = mapped_column(TSTZRANGE)  # includes the start, not the end
    hours: Mapped[int] = mapped_column(SmallInteger)
    # Copied when booking, so a later change of rate does not alter it.
    price_paisa: Mapped[int]
    status: Mapped[BookingStatus] = mapped_column(
        checked_enum(BookingStatus, "status"),
        default=BookingStatus.PENDING,
        server_default=BookingStatus.PENDING.value,
    )
    care_notes: Mapped[str] = mapped_column(String(1000), default="", server_default="")
    # Sewa Home's share of the price, empty until the work is finished.
    commission_paisa: Mapped[int | None]
    # When Sewa Home got it. Empty while the worker owes it.
    commission_paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    customer_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    customer: Mapped[CustomerProfile] = relationship()
    provider: Mapped[ProviderProfile] = relationship()
    category: Mapped[ServiceCategory] = relationship()
    address: Mapped[Address] = relationship()
    history: Mapped[list[BookingStatusHistory]] = relationship(
        order_by="BookingStatusHistory.created_at"
    )
    conversation: Mapped[Conversation] = relationship(back_populates="booking")
    payments: Mapped[list[Payment]] = relationship(
        back_populates="booking", order_by="Payment.created_at"
    )
    review: Mapped[Review | None] = relationship(back_populates="booking")
    # From both sides. Neither may learn of the other's.
    complaints: Mapped[list[Complaint]] = relationship(
        back_populates="booking", order_by="Complaint.created_at"
    )

    @hybrid_property
    def is_open(self) -> bool:
        """Until the customer confirms the work, or the booking is declined or cancelled."""
        return self.status in ACTIVE_STATUSES or (
            self.status == BookingStatus.COMPLETED and self.customer_confirmed_at is None
        )

    @is_open.inplace.expression
    @classmethod
    def _is_open_sql(cls) -> ColumnElement[bool]:
        return or_(
            cls.status.in_(ACTIVE_STATUSES),
            and_(cls.status == BookingStatus.COMPLETED, cls.customer_confirmed_at.is_(None)),
        )


class BookingStatusHistory(Base):
    """One row for every status a booking has had, starting with pending."""

    __tablename__ = "booking_status_history"

    booking_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"), index=True
    )
    from_status: Mapped[BookingStatus | None] = mapped_column(
        checked_enum(BookingStatus, "from_status")
    )
    to_status: Mapped[BookingStatus] = mapped_column(checked_enum(BookingStatus, "to_status"))
    # Empty when the system made the change.
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    reason: Mapped[str] = mapped_column(String(500), default="", server_default="")

    changed_by_user: Mapped[User | None] = relationship()
