import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.fields import CategoryDescription, CategoryName, HourlyRatePaisa


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: str
    is_care_service: bool


class AdminCategoryOut(CategoryOut):
    is_active: bool
    provider_count: int = Field(description="Providers who offer this service")


class CategoryCreate(BaseModel):
    """The slug is made from the name and stays the same if the name changes."""

    name: CategoryName
    description: CategoryDescription = ""
    is_care_service: bool = False


class CategoryUpdate(BaseModel):
    """Fields left out stay unchanged. The None defaults are never applied."""

    name: CategoryName = Field(default=None)
    description: CategoryDescription = Field(default=None)
    is_care_service: bool = Field(default=None)
    is_active: bool = Field(default=None)


class OfferedService(BaseModel):
    category_id: uuid.UUID
    hourly_rate_paisa: HourlyRatePaisa


class OfferedServices(BaseModel):
    services: list[OfferedService] = Field(max_length=50)


class ProviderServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category: CategoryOut
    hourly_rate_paisa: int


class MyServiceOut(ProviderServiceOut):
    hourly_rate_paisa: int | None = Field(description="Null until the provider sets a price")
