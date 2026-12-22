from pydantic import BaseModel, Field

from app.schemas.fields import FullName, Phone


class CustomerOut(BaseModel):
    full_name: str
    email: str
    phone: str


class CustomerUpdate(BaseModel):
    """Fields left out stay unchanged. The None defaults are never applied."""

    full_name: FullName = Field(default=None)
    phone: Phone = Field(default=None)
