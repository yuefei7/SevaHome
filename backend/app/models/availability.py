import uuid
from datetime import time

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AvailabilityRule(Base):
    """The hours a provider works on one day of every week, by the clock in Nepal."""

    __tablename__ = "availability_rules"
    __table_args__ = (
        UniqueConstraint("provider_id", "weekday"),
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday"),
        CheckConstraint("end_time > start_time", name="end_after_start"),
    )

    provider_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("provider_profiles.id", ondelete="CASCADE")
    )
    weekday: Mapped[int] = mapped_column(SmallInteger)  # 0 is Monday, as in Python
    start_time: Mapped[time]
    end_time: Mapped[time]
