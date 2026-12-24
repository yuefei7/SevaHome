"""Import every model here so Alembic sees all tables."""

from app.models.admin import (
    AdminActivityLog,
    DocumentType,
    ProviderVerification,
    ReviewStatus,
)
from app.models.availability import AvailabilityRule
from app.models.base import Base
from app.models.booking import (
    ACTIVE_STATUSES,
    Booking,
    BookingStatus,
    BookingStatusHistory,
)
from app.models.customer import Address, CustomerProfile
from app.models.file import StoredFile
from app.models.provider import District, ProviderProfile, VerificationStatus
from app.models.service import ProviderService, ServiceCategory
from app.models.user import RefreshToken, Role, User

__all__ = [
    "ACTIVE_STATUSES",
    "Address",
    "AdminActivityLog",
    "AvailabilityRule",
    "Base",
    "Booking",
    "BookingStatus",
    "BookingStatusHistory",
    "CustomerProfile",
    "District",
    "DocumentType",
    "ProviderProfile",
    "ProviderService",
    "ProviderVerification",
    "RefreshToken",
    "ReviewStatus",
    "Role",
    "ServiceCategory",
    "StoredFile",
    "User",
    "VerificationStatus",
]
