import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, checked_enum
from app.models.booking import Booking


class PaymentMethod(StrEnum):
    CASH = "cash"
    TEST = "test"  # a pretend online payment, which moves no money
    ESEWA = "esewa"  # eSewa's sandbox, which moves no money either


class PaymentStatus(StrEnum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    CANCELLED = "cancelled"  # replaced by another try, or its booking was cancelled
    REFUNDED = "refunded"


class Payment(Base):
    """One try at paying for a booking. A failed try stays, and the next one is a new row."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount_paisa > 0", name="amount_positive"),
        UniqueConstraint("method", "gateway_ref"),
        # The final word on paying twice: a booking has at most one payment that is
        # waiting or paid.
        Index(
            "uq_payments_one_live",
            "booking_id",
            unique=True,
            postgresql_where=text("status IN ('pending', 'paid')"),
        ),
        Index(None, "created_at"),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bookings.id", ondelete="RESTRICT"), index=True
    )
    method: Mapped[PaymentMethod] = mapped_column(checked_enum(PaymentMethod, "method"))
    amount_paisa: Mapped[int]
    status: Mapped[PaymentStatus] = mapped_column(
        checked_enum(PaymentStatus, "status"),
        default=PaymentStatus.PENDING,
        server_default=PaymentStatus.PENDING.value,
    )
    # The other company's name for the payment. Empty for cash.
    gateway_ref: Mapped[str | None] = mapped_column(String(100))
    # When the server checked an online payment, or the provider said they had the cash.
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    booking: Mapped[Booking] = relationship(back_populates="payments")
