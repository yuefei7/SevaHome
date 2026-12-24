import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.fields import Rating, ReviewComment


class ReviewCreate(BaseModel):
    rating: Rating
    comment: ReviewComment = ""


class ReviewOut(BaseModel):
    """A review as the two sides of its booking see it."""

    model_config = ConfigDict(from_attributes=True)

    rating: int
    comment: str
    is_hidden: bool = Field(description="True if an admin has taken it off the worker's page")
    created_at: datetime


class PublicReviewOut(BaseModel):
    """A review as anyone sees it. It must never hold the customer's full name."""

    id: uuid.UUID
    rating: int
    comment: str
    created_at: datetime
    first_name: str = Field(description="The customer's first name")
    service: str


class PublicReviewPage(BaseModel):
    items: list[PublicReviewOut]
    total: int


class AdminReviewOut(ReviewOut):
    id: uuid.UUID
    customer_name: str
    provider_name: str
    service: str


class AdminReviewPage(BaseModel):
    items: list[AdminReviewOut]
    total: int


class ReviewVisibility(BaseModel):
    is_hidden: bool
