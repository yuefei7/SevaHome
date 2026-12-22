from pydantic import BaseModel, Field

from app.models import District, VerificationStatus
from app.schemas.fields import Bio, FullName, Phone, YearsExperience


class ProviderOut(BaseModel):
    full_name: str
    email: str
    phone: str
    bio: str
    years_experience: int
    district: District
    verification_status: VerificationStatus


class ProviderUpdate(BaseModel):
    """Fields left out stay unchanged. The None defaults are never applied.

    verification_status is not here on purpose: only an admin may change it.
    """

    full_name: FullName = Field(default=None)
    phone: Phone = Field(default=None)
    bio: Bio = Field(default=None)
    years_experience: YearsExperience = Field(default=None)
    district: District = Field(default=None)
