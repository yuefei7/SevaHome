import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import District, Role
from app.schemas.fields import Email, FullName, NewPassword, Phone, YearsExperience
from app.schemas.service import OfferedService


class CustomerRegister(BaseModel):
    full_name: FullName
    email: Email
    phone: Phone
    password: NewPassword


class ProviderRegister(CustomerRegister):
    district: District
    years_experience: YearsExperience = 0
    services: list[OfferedService] = Field(default=[], max_length=50)


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    phone: str
    role: Role
    full_name: str | None
    is_active: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Seconds until the access token expires")
    user: UserOut


class TicketOut(BaseModel):
    ticket: str = Field(description="Works once, within 30 seconds")


class UserPage(BaseModel):
    items: list[UserOut]
    total: int
