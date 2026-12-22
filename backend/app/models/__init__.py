"""Import every model here so Alembic sees all tables."""

from app.models.base import Base
from app.models.customer import CustomerProfile
from app.models.provider import District, ProviderProfile, VerificationStatus
from app.models.user import RefreshToken, Role, User

__all__ = [
    "Base",
    "CustomerProfile",
    "District",
    "ProviderProfile",
    "RefreshToken",
    "Role",
    "User",
    "VerificationStatus",
]
