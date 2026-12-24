import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, checked_enum
from app.models.booking import Booking
from app.models.user import User


class ComplaintStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"  # an administrator did something about it
    DISMISSED = "dismissed"  # nothing needed to be done


class Complaint(Base):
    """A problem that one side of a booking reported. The other side is never told."""

    __tablename__ = "complaints"
    __table_args__ = (
        Index(None, "status", "created_at"),
        # One at a time, so the same problem is not sent again while it waits.
        Index(
            "uq_complaints_one_open",
            "booking_id",
            "raised_by",
            unique=True,
            postgresql_where=text("status = 'open'"),
        ),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bookings.id", ondelete="RESTRICT"), index=True
    )
    raised_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    description: Mapped[str] = mapped_column(String(1000))
    status: Mapped[ComplaintStatus] = mapped_column(
        checked_enum(ComplaintStatus, "status"),
        default=ComplaintStatus.OPEN,
        server_default=ComplaintStatus.OPEN.value,
    )
    # What the administrator wrote back.
    answer: Mapped[str] = mapped_column(String(1000), default="", server_default="")
    handled_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    booking: Mapped[Booking] = relationship(back_populates="complaints")
    raised_by_user: Mapped[User] = relationship(foreign_keys=[raised_by])
