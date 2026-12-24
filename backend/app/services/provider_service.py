import uuid
from collections.abc import Collection
from datetime import date
from enum import StrEnum

from fastapi import UploadFile
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, contains_eager, selectinload

from app.core.errors import InvalidFieldError, NotFoundError
from app.models import (
    District,
    ProviderProfile,
    ProviderService,
    ServiceCategory,
    StoredFile,
    User,
    VerificationStatus,
)
from app.schemas.service import OfferedService
from app.services import availability_service
from app.utils.files import read_photo


class SearchOrder(StrEnum):
    PRICE = "price"
    RATING = "rating"


def lock_profile(db: Session, profile: ProviderProfile) -> None:
    """Reload the profile and hold it until the transaction ends, so two requests
    that change the same provider run one after the other."""
    db.refresh(profile, with_for_update=True)


def list_services(db: Session, profile: ProviderProfile) -> list[ProviderService]:
    """The provider's services, leaving out categories that an admin has hidden."""
    return list(
        db.scalars(
            select(ProviderService)
            .join(ProviderService.category)
            .options(contains_eager(ProviderService.category))
            .where(ProviderService.provider_id == profile.id, ServiceCategory.is_active)
            .order_by(ServiceCategory.name)
        )
    )


def _check_active(db: Session, field: str, category_ids: Collection[uuid.UUID]) -> None:
    active = db.scalar(
        select(func.count())
        .select_from(ServiceCategory)
        .where(ServiceCategory.is_active, ServiceCategory.id.in_(category_ids))
    )
    if active != len(category_ids):
        raise InvalidFieldError(field, "One of these services is no longer available")


def add_jobs(db: Session, profile: ProviderProfile, category_ids: list[uuid.UUID]) -> None:
    """Add the jobs a new provider chose, without prices. The caller commits."""
    chosen = set(category_ids)
    _check_active(db, "category_ids", chosen)
    db.add_all(ProviderService(provider_id=profile.id, category_id=id) for id in chosen)


def replace_services(db: Session, profile: ProviderProfile, offered: list[OfferedService]) -> None:
    """Make the offered services match the list. Rows that stay keep their id, and
    services in hidden categories are left alone."""
    rates = {item.category_id: item.hourly_rate_paisa for item in offered}
    if len(rates) != len(offered):
        raise InvalidFieldError("services", "Each service can be listed only once")

    lock_profile(db, profile)
    _check_active(db, "services", rates.keys())

    for service in list_services(db, profile):
        rate = rates.pop(service.category_id, None)
        if rate is None:
            db.delete(service)
        else:
            service.hourly_rate_paisa = rate
    db.add_all(
        ProviderService(provider_id=profile.id, category_id=category_id, hourly_rate_paisa=rate)
        for category_id, rate in rates.items()
    )
    db.commit()


def set_photo(db: Session, profile: ProviderProfile, upload: UploadFile) -> None:
    data, content_type = read_photo(upload)
    lock_profile(db, profile)
    old = db.get(StoredFile, profile.photo_id) if profile.photo_id else None
    photo = StoredFile(data=data, content_type=content_type)
    db.add(photo)
    db.flush()
    profile.photo_id = photo.id
    db.flush()
    if old is not None:
        db.delete(old)
    db.commit()


def get_photo(db: Session, photo_id: uuid.UUID) -> StoredFile:
    """Find a profile photo. The join keeps every other stored file out of reach."""
    photo = db.scalar(
        select(StoredFile)
        .join(ProviderProfile, ProviderProfile.photo_id == StoredFile.id)
        .join(ProviderProfile.user)
        .where(StoredFile.id == photo_id, User.is_active)
    )
    if photo is None:
        raise NotFoundError("Photo not found")
    return photo


def _visible_providers():
    """Providers that customers may see: verified, not suspended, with a priced service."""
    return (
        select(ProviderProfile)
        .join(ProviderProfile.user)
        .where(
            User.is_active,
            ProviderProfile.verification_status == VerificationStatus.APPROVED,
            ProviderProfile.services.any(
                and_(
                    ProviderService.hourly_rate_paisa.is_not(None),
                    ProviderService.category.has(is_active=True),
                )
            ),
        )
    )


def _with_services(query):
    return query.options(
        selectinload(ProviderProfile.services).joinedload(ProviderService.category),
        selectinload(ProviderProfile.availability),
    )


def search(
    db: Session,
    *,
    text: str | None,
    category: str | None,
    district: District | None,
    max_rate_paisa: int | None,
    day: date | None,
    min_rating: int | None,
    sort: SearchOrder,
    limit: int,
    offset: int,
) -> tuple[list[ProviderProfile], int]:
    """Find providers, cheapest or best rated first. With a category, the price limit and the order
    use the rate for that category, otherwise the provider's lowest rate. With a day,
    only providers who still have a free hour on it."""
    lowest = (
        select(
            ProviderService.provider_id,
            func.min(ProviderService.hourly_rate_paisa).label("rate"),
        )
        .join(ProviderService.category)
        .where(ServiceCategory.is_active, ProviderService.hourly_rate_paisa.is_not(None))
        .group_by(ProviderService.provider_id)
    )
    if category:
        lowest = lowest.where(ServiceCategory.slug == category)
    lowest = lowest.subquery()

    query = _visible_providers().join(lowest, lowest.c.provider_id == ProviderProfile.id)
    if max_rate_paisa is not None:
        query = query.where(lowest.c.rate <= max_rate_paisa)
    if district is not None:
        query = query.where(ProviderProfile.district == district)
    if day is not None:
        query = query.where(availability_service.has_free_hour(day))
    if min_rating is not None:
        query = query.where(ProviderProfile.rating_avg >= min_rating)
    if text:
        query = query.where(
            or_(
                ProviderProfile.full_name.icontains(text, autoescape=True),
                ProviderProfile.bio.icontains(text, autoescape=True),
            )
        )

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    order = [lowest.c.rate, ProviderProfile.years_experience.desc(), ProviderProfile.id]
    if sort == SearchOrder.RATING:
        order = [
            ProviderProfile.rating_avg.desc().nulls_last(),
            ProviderProfile.rating_count.desc(),
            *order,
        ]
    providers = db.scalars(_with_services(query).order_by(*order).limit(limit).offset(offset)).all()
    return list(providers), total


def get_visible(db: Session, provider_id: uuid.UUID) -> ProviderProfile:
    provider = db.scalar(
        _with_services(_visible_providers()).where(ProviderProfile.id == provider_id)
    )
    if provider is None:
        raise NotFoundError("Worker not found")
    return provider
