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
from app.models.chat import Conversation, Message
from app.models.complaint import Complaint, ComplaintStatus
from app.models.customer import Address, CustomerProfile
from app.models.file import StoredFile
from app.models.notification import Notification, NotificationType
from app.models.payment import Payment, PaymentMethod, PaymentStatus
from app.models.provider import District, ProviderProfile, VerificationStatus
from app.models.review import Review
from app.models.service import ProviderService, ServiceCategory
from app.models.user import PasswordResetToken, RefreshToken, Role, User

__all__ = [
    "ACTIVE_STATUSES",
    "Address",
    "AdminActivityLog",
    "AvailabilityRule",
    "Base",
    "Booking",
    "BookingStatus",
    "BookingStatusHistory",
    "Complaint",
    "ComplaintStatus",
    "Conversation",
    "CustomerProfile",
    "District",
    "DocumentType",
    "Message",
    "Notification",
    "NotificationType",
    "PasswordResetToken",
    "Payment",
    "PaymentMethod",
    "PaymentStatus",
    "ProviderProfile",
    "ProviderService",
    "ProviderVerification",
    "RefreshToken",
    "Review",
    "ReviewStatus",
    "Role",
    "ServiceCategory",
    "StoredFile",
    "User",
    "VerificationStatus",
]
