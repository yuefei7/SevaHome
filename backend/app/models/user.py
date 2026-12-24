import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, String, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, checked_enum
from app.models.customer import CustomerProfile
from app.models.provider import ProviderProfile


class Role(StrEnum):
    CUSTOMER = "customer"
    PROVIDER = "provider"
    ADMIN = "admin"


class User(Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(254), unique=True)  # always lower case
    phone: Mapped[str] = mapped_column(String(14), unique=True)  # always +977XXXXXXXXXX
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(checked_enum(Role, "role"))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    customer_profile: Mapped[CustomerProfile | None] = relationship(back_populates="user")
    provider_profile: Mapped[ProviderProfile | None] = relationship(back_populates="user")

    @property
    def full_name(self) -> str | None:
        """Admins have no profile, so they have no name here."""
        profile = self.customer_profile or self.provider_profile
        return profile.full_name if profile else None


class RefreshToken(Base):
    """One signed-in session. Only a hash of the token is stored."""

    __tablename__ = "refresh_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship()


class PasswordResetToken(Base):
    """A link sent by email for choosing a new password. Only a hash of the token is
    stored, and all of a person's tokens are deleted once one is used."""

    __tablename__ = "password_reset_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
