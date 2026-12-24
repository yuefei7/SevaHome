import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import District, DocumentType, ReviewStatus
from app.schemas.fields import RejectionReason


class VerificationOut(BaseModel):
    """What the provider sees about their own submission."""

    model_config = ConfigDict(from_attributes=True)

    document_type: DocumentType
    status: ReviewStatus
    note: str
    created_at: datetime
    reviewed_at: datetime | None


class AdminVerificationOut(VerificationOut):
    id: uuid.UUID
    provider_name: str
    district: District
    has_document: bool
    jobs: list[str]


class AdminVerificationPage(BaseModel):
    items: list[AdminVerificationOut]
    total: int


class RejectRequest(BaseModel):
    reason: RejectionReason
