import uuid

from pydantic import BaseModel, Field

from app.models import District, VerificationStatus
from app.schemas.availability import AvailabilityOut
from app.schemas.fields import Bio, FullName, Phone, YearsExperience
from app.schemas.service import ProviderServiceOut


class ProviderOut(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    phone: str
    bio: str
    years_experience: int
    district: District
    verification_status: VerificationStatus
    photo_url: str | None
    rating_avg: float | None
    rating_count: int


class ProviderUpdate(BaseModel):
    """Fields left out stay unchanged. The None defaults are never applied.

    verification_status is not here on purpose: only an admin may change it.
    full_name is refused once an ID has been sent in, because the ID is checked against it.
    """

    full_name: FullName = Field(default=None)
    phone: Phone = Field(default=None)
    bio: Bio = Field(default=None)
    years_experience: YearsExperience = Field(default=None)
    district: District = Field(default=None)


class PublicProviderOut(BaseModel):
    """What anyone can see. It must never hold an email or phone number."""

    id: uuid.UUID
    full_name: str
    bio: str
    years_experience: int
    district: District
    photo_url: str | None
    rating_avg: float | None = Field(description="From 1 to 5, or null without reviews")
    rating_count: int
    services: list[ProviderServiceOut]
    availability: list[AvailabilityOut]


class PublicProviderPage(BaseModel):
    items: list[PublicProviderOut]
    total: int
