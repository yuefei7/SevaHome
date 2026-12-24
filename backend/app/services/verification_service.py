import uuid
from datetime import UTC, datetime

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ConflictError, InvalidFieldError, NotFoundError
from app.models import (
    DocumentType,
    NotificationType,
    ProviderProfile,
    ProviderService,
    ProviderVerification,
    ReviewStatus,
    StoredFile,
    User,
    VerificationStatus,
)
from app.services import admin_log_service, notification_service
from app.services.provider_service import lock_profile
from app.utils.files import read_document

_TABLE = ProviderVerification.__tablename__


def latest(db: Session, profile: ProviderProfile) -> ProviderVerification | None:
    return db.scalar(
        select(ProviderVerification)
        .where(ProviderVerification.provider_id == profile.id)
        .order_by(ProviderVerification.created_at.desc())
        .limit(1)
    )


def submit(
    db: Session,
    profile: ProviderProfile,
    document_type: DocumentType,
    consent: bool,
    upload: UploadFile,
) -> ProviderVerification:
    if not consent:
        raise InvalidFieldError("consent", "We need your permission to check your ID")
    data, content_type = read_document(upload)

    lock_profile(db, profile)
    if profile.verification_status == VerificationStatus.PENDING:
        raise ConflictError("Your ID is already being checked")
    if profile.verification_status == VerificationStatus.APPROVED:
        raise ConflictError("You are already verified")

    # A rejected document has no further use, so it is not kept.
    old_documents = db.scalars(
        select(StoredFile)
        .join(ProviderVerification, ProviderVerification.document_id == StoredFile.id)
        .where(ProviderVerification.provider_id == profile.id)
    ).all()
    for document in old_documents:
        db.delete(document)

    verification = ProviderVerification(
        provider_id=profile.id,
        document_type=document_type,
        document=StoredFile(data=data, content_type=content_type),
        consent_at=datetime.now(UTC),
    )
    db.add(verification)
    profile.verification_status = VerificationStatus.PENDING
    db.commit()
    return verification


def list_page(
    db: Session, status: ReviewStatus, limit: int, offset: int
) -> tuple[list[ProviderVerification], int]:
    """One page, with the longest wait first."""
    query = select(ProviderVerification).where(ProviderVerification.status == status)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(
        query.options(
            joinedload(ProviderVerification.provider)
            .selectinload(ProviderProfile.services)
            .joinedload(ProviderService.category)
        )
        .order_by(ProviderVerification.created_at, ProviderVerification.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return list(rows), total


def open_document(db: Session, admin: User, verification_id: uuid.UUID) -> StoredFile:
    """Return the ID document, and record which admin looked at it."""
    verification = db.get(ProviderVerification, verification_id)
    if verification is None or verification.document is None:
        raise NotFoundError("Document not found")
    document = verification.document
    admin_log_service.record(db, admin, "verification.view_document", _TABLE, verification.id)
    db.commit()
    return document


def decide(
    db: Session, admin: User, verification_id: uuid.UUID, status: ReviewStatus, note: str = ""
) -> ProviderVerification:
    # Locked, so two admins cannot both decide the same submission.
    verification = db.scalar(
        select(ProviderVerification)
        .where(ProviderVerification.id == verification_id)
        .with_for_update()
    )
    if verification is None:
        raise NotFoundError("Submission not found")
    if verification.status != ReviewStatus.PENDING:
        raise ConflictError(f"This ID has already been {verification.status.value}")

    verification.status = status
    verification.note = note
    verification.reviewed_by = admin.id
    verification.reviewed_at = datetime.now(UTC)
    verification.provider.verification_status = VerificationStatus(status.value)
    # The reason stays out of the log, because it can describe someone's ID.
    admin_log_service.record(db, admin, f"verification.{status.value}", _TABLE, verification.id)
    notification_service.add(
        db,
        verification.provider.user_id,
        NotificationType.ID_APPROVED
        if status == ReviewStatus.APPROVED
        else NotificationType.ID_REJECTED,
    )
    db.commit()
    return verification
