import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models import District
from app.schemas.fields import FullName, Landmark, Municipality, Phone, Tole, WardNo


class CustomerOut(BaseModel):
    full_name: str
    email: str
    phone: str


class CustomerUpdate(BaseModel):
    """Fields left out stay unchanged. The None defaults are never applied."""

    full_name: FullName = Field(default=None)
    phone: Phone = Field(default=None)


class AddressCreate(BaseModel):
    district: District
    municipality: Municipality
    ward_no: WardNo
    tole: Tole
    landmark: Landmark = ""


class AddressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    district: District
    municipality: str
    ward_no: int
    tole: str
    landmark: str
