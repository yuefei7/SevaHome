from __future__ import annotations

import uuid
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, checked_enum

if TYPE_CHECKING:
    from app.models.availability import AvailabilityRule
    from app.models.service import ProviderService
    from app.models.user import User


class District(StrEnum):
    KATHMANDU = "Kathmandu"
    LALITPUR = "Lalitpur"
    BHAKTAPUR = "Bhaktapur"


class VerificationStatus(StrEnum):
    UNSUBMITTED = "unsubmitted"
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ProviderProfile(Base):
    __tablename__ = "provider_profiles"
    __table_args__ = (
        CheckConstraint("years_experience BETWEEN 0 AND 60", name="years_experience"),
        Index(None, "district", "verification_status"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    full_name: Mapped[str] = mapped_column(String(100))
    bio: Mapped[str] = mapped_column(String(1000), default="", server_default="")
    years_experience: Mapped[int] = mapped_column(default=0, server_default="0")
    district: Mapped[District] = mapped_column(checked_enum(District, "district"))
    verification_status: Mapped[VerificationStatus] = mapped_column(
        checked_enum(VerificationStatus, "verification_status"),
        default=VerificationStatus.UNSUBMITTED,
        server_default=VerificationStatus.UNSUBMITTED.value,
    )

    # Copied from the reviews that are not hidden, whenever one changes, so that search
    # needs no join. The average is empty until there is a review.
    rating_avg: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    rating_count: Mapped[int] = mapped_column(default=0, server_default="0")

    photo_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("stored_files.id", ondelete="SET NULL"), unique=True
    )

    user: Mapped[User] = relationship(back_populates="provider_profile")
    services: Mapped[list[ProviderService]] = relationship(
        back_populates="provider", cascade="all, delete-orphan", passive_deletes=True
    )
    availability: Mapped[list[AvailabilityRule]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="AvailabilityRule.weekday"
    )

    @property
    def photo_url(self) -> str | None:
        return f"/api/v1/photos/{self.photo_id}" if self.photo_id else None
