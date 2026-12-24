from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, String, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, checked_enum
from app.models.provider import District

if TYPE_CHECKING:
    from app.models.user import User


class CustomerProfile(Base):
    __tablename__ = "customer_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    full_name: Mapped[str] = mapped_column(String(100))

    user: Mapped[User] = relationship(back_populates="customer_profile")


class Address(Base):
    """A place where a customer wants work done. Addresses are never edited, so a past
    booking keeps the address it was made for."""

    __tablename__ = "addresses"
    __table_args__ = (CheckConstraint("ward_no BETWEEN 1 AND 32", name="ward_no"),)

    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customer_profiles.id", ondelete="CASCADE"), index=True
    )
    district: Mapped[District] = mapped_column(checked_enum(District, "district"))
    municipality: Mapped[str] = mapped_column(String(60))
    ward_no: Mapped[int] = mapped_column(SmallInteger)
    tole: Mapped[str] = mapped_column(String(100))  # neighbourhood or street
    landmark: Mapped[str] = mapped_column(String(200), default="", server_default="")
    # False once the customer removes it. The row stays for the bookings that used it.
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
