import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, SmallInteger, String, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.booking import Booking
from app.models.customer import CustomerProfile
from app.models.provider import ProviderProfile


class Review(Base):
    """What a customer thought of one finished booking."""

    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating"),
        Index(None, "provider_id", "created_at"),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bookings.id", ondelete="RESTRICT"), unique=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customer_profiles.id", ondelete="RESTRICT"), index=True
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("provider_profiles.id", ondelete="RESTRICT")
    )
    rating: Mapped[int] = mapped_column(SmallInteger)
    comment: Mapped[str] = mapped_column(String(1000), default="", server_default="")
    # Hidden by an admin: left out of the worker's page and rating.
    is_hidden: Mapped[bool] = mapped_column(default=False, server_default=false())

    booking: Mapped[Booking] = relationship(back_populates="review")
    customer: Mapped[CustomerProfile] = relationship()
    provider: Mapped[ProviderProfile] = relationship()
