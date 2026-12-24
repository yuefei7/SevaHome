from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint, false, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.provider import ProviderProfile


class ServiceCategory(Base):
    __tablename__ = "service_categories"

    name: Mapped[str] = mapped_column(String(60), unique=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True)  # used in web addresses
    description: Mapped[str] = mapped_column(String(300), default="", server_default="")
    # Care for children or older people, which needs extra safety details when booking.
    is_care_service: Mapped[bool] = mapped_column(default=False, server_default=false())
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())


class ProviderService(Base):
    """A job that one provider does. It has no price between registering, when they only
    choose their jobs, and setting one. Until then customers cannot see it."""

    __tablename__ = "provider_services"
    __table_args__ = (
        UniqueConstraint("provider_id", "category_id"),
        CheckConstraint("hourly_rate_paisa > 0", name="hourly_rate_positive"),
    )

    provider_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("provider_profiles.id", ondelete="CASCADE")
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_categories.id", ondelete="RESTRICT"), index=True
    )
    hourly_rate_paisa: Mapped[int | None]

    provider: Mapped[ProviderProfile] = relationship(back_populates="services")
    category: Mapped[ServiceCategory] = relationship()

    @property
    def is_bookable(self) -> bool:
        return self.category.is_active and self.hourly_rate_paisa is not None
