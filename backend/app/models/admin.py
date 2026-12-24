from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, checked_enum
from app.models.file import StoredFile

if TYPE_CHECKING:
    from app.models.provider import ProviderProfile
    from app.models.user import User


class DocumentType(StrEnum):
    CITIZENSHIP = "citizenship"
    NATIONAL_ID = "national_id"
    PASSPORT = "passport"
    DRIVING_LICENCE = "driving_licence"


class ReviewStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ProviderVerification(Base):
    """One ID document sent in for checking. A provider who is rejected can send
    another, so the rows are also the history of past decisions."""

    __tablename__ = "provider_verifications"
    __table_args__ = (
        Index(None, "status", "created_at"),
        # At most one submission per provider can be waiting for an answer.
        Index(
            "uq_provider_verifications_one_pending",
            "provider_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    provider_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("provider_profiles.id", ondelete="CASCADE"), index=True
    )
    document_type: Mapped[DocumentType] = mapped_column(checked_enum(DocumentType, "document_type"))
    # Empty once a newer submission has replaced this document.
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("stored_files.id", ondelete="SET NULL"), unique=True
    )
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[ReviewStatus] = mapped_column(
        checked_enum(ReviewStatus, "status"),
        default=ReviewStatus.PENDING,
        server_default=ReviewStatus.PENDING.value,
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note: Mapped[str] = mapped_column(String(500), default="", server_default="")

    provider: Mapped[ProviderProfile] = relationship()
    document: Mapped[StoredFile | None] = relationship()


class AdminActivityLog(Base):
    """What an administrator did, and to which row."""

    __tablename__ = "admin_activity_logs"
    __table_args__ = (Index(None, "admin_id", "created_at"), Index(None, "created_at"))

    admin_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    action: Mapped[str] = mapped_column(String(50))
    target_table: Mapped[str] = mapped_column(String(50))
    target_id: Mapped[uuid.UUID]
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")

    admin: Mapped[User] = relationship()
