import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import PaymentMethod, PaymentStatus


class PaymentRequest(BaseModel):
    method: PaymentMethod


class TestPaymentResult(BaseModel):
    """What the pretend payment company answers."""

    succeed: bool


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    method: PaymentMethod
    amount_paisa: int
    status: PaymentStatus
    gateway_ref: str | None = Field(description="Reference of an online payment")
    verified_at: datetime | None = Field(description="When it was paid")


class GatewayForm(BaseModel):
    """What the browser posts to the payment company to go there."""

    model_config = ConfigDict(from_attributes=True)

    url: str
    fields: dict[str, str]


class PaymentStarted(PaymentOut):
    form: GatewayForm | None = Field(description="Only for eSewa")


class AdminPaymentOut(PaymentOut):
    booking_id: uuid.UUID
    service: str
    customer_name: str
    provider_name: str
    created_at: datetime


class AdminPaymentPage(BaseModel):
    items: list[AdminPaymentOut]
    total: int
