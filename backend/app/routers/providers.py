import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Form, Query, Request, UploadFile, status

from app.core.rate_limit import UPLOAD_LIMIT, limiter
from app.dependencies.auth import ProviderUser
from app.dependencies.database import DbSession
from app.models import District, DocumentType, ProviderProfile, User
from app.schemas.availability import Availability, AvailabilityOut, SlotOut
from app.schemas.provider import (
    ProviderOut,
    ProviderUpdate,
    PublicProviderOut,
    PublicProviderPage,
)
from app.schemas.service import OfferedServices, ProviderServiceOut
from app.schemas.verification import VerificationOut
from app.services import (
    availability_service,
    provider_service,
    user_service,
    verification_service,
)
from app.utils.files import MAX_UPLOAD_BODY

router = APIRouter(prefix="/providers", tags=["Providers"])


def _photo_url(profile: ProviderProfile) -> str | None:
    return f"/api/v1/photos/{profile.photo_id}" if profile.photo_id else None


def _to_out(user: User) -> ProviderOut:
    profile = user.provider_profile
    return ProviderOut(
        full_name=profile.full_name,
        email=user.email,
        phone=user.phone,
        bio=profile.bio,
        years_experience=profile.years_experience,
        district=profile.district,
        verification_status=profile.verification_status,
        photo_url=_photo_url(profile),
    )


def _availability_out(profile: ProviderProfile) -> list[AvailabilityOut]:
    return [AvailabilityOut.model_validate(rule) for rule in profile.availability]


def _to_public(profile: ProviderProfile) -> PublicProviderOut:
    services = [service for service in profile.services if service.category.is_active]
    services.sort(key=lambda service: service.category.name)
    return PublicProviderOut(
        id=profile.id,
        full_name=profile.full_name,
        bio=profile.bio,
        years_experience=profile.years_experience,
        district=profile.district,
        photo_url=_photo_url(profile),
        services=[ProviderServiceOut.model_validate(service) for service in services],
        availability=_availability_out(profile),
    )


@router.get("")
def search_providers(
    db: DbSession,
    q: Annotated[str | None, Query(max_length=100, description="Words in the name or bio")] = None,
    category: Annotated[str | None, Query(max_length=60, description="Category slug")] = None,
    district: District | None = None,
    max_rate_paisa: Annotated[int | None, Query(ge=1, le=1_000_000)] = None,
    day: Annotated[
        date | None, Query(alias="date", description="Only workers with a free hour on this date")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 12,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> PublicProviderPage:
    """Search verified providers, cheapest first."""
    providers, total = provider_service.search(
        db,
        # PostgreSQL cannot hold a NUL character, so one can never match.
        text=(q or "").replace("\x00", "").strip() or None,
        category=(category or "").replace("\x00", "") or None,
        district=district,
        max_rate_paisa=max_rate_paisa,
        day=day,
        limit=limit,
        offset=offset,
    )
    return PublicProviderPage(items=[_to_public(provider) for provider in providers], total=total)


@router.get("/me")
def get_my_profile(user: ProviderUser) -> ProviderOut:
    return _to_out(user)


@router.patch("/me")
def update_my_profile(data: ProviderUpdate, user: ProviderUser, db: DbSession) -> ProviderOut:
    changes = data.model_dump(exclude_unset=True)
    user_service.update_provider(db, user, changes)
    return _to_out(user)


@router.post("/me/photo", max_body_size=MAX_UPLOAD_BODY)
@limiter.limit(UPLOAD_LIMIT)
def upload_my_photo(
    request: Request, file: UploadFile, user: ProviderUser, db: DbSession
) -> ProviderOut:
    """Set the profile photo: a JPEG or PNG of up to 5 MB."""
    provider_service.set_photo(db, user.provider_profile, file)
    return _to_out(user)


@router.get("/me/services")
def get_my_services(user: ProviderUser, db: DbSession) -> list[ProviderServiceOut]:
    services = provider_service.list_services(db, user.provider_profile)
    return [ProviderServiceOut.model_validate(service) for service in services]


@router.put("/me/services")
def replace_my_services(
    data: OfferedServices, user: ProviderUser, db: DbSession
) -> list[ProviderServiceOut]:
    """Replace the whole list of services and hourly rates."""
    provider_service.replace_services(db, user.provider_profile, data.services)
    return get_my_services(user, db)


@router.get("/me/availability")
def get_my_availability(user: ProviderUser) -> list[AvailabilityOut]:
    return _availability_out(user.provider_profile)


@router.put("/me/availability")
def replace_my_availability(
    data: Availability, user: ProviderUser, db: DbSession
) -> list[AvailabilityOut]:
    """Replace the weekly working hours. Bookings already made stay as they are."""
    availability_service.replace(db, user.provider_profile, data.days)
    return _availability_out(user.provider_profile)


@router.get("/me/verification")
def get_my_verification(user: ProviderUser, db: DbSession) -> VerificationOut | None:
    """The latest ID submission, or null if there is none."""
    verification = verification_service.latest(db, user.provider_profile)
    return VerificationOut.model_validate(verification) if verification else None


@router.post("/me/verification", status_code=status.HTTP_201_CREATED, max_body_size=MAX_UPLOAD_BODY)
@limiter.limit(UPLOAD_LIMIT)
def submit_my_verification(
    request: Request,
    document_type: Annotated[DocumentType, Form()],
    file: UploadFile,
    user: ProviderUser,
    db: DbSession,
    consent: Annotated[bool, Form()] = False,
) -> VerificationOut:
    """Send in an ID document (JPEG, PNG or PDF, up to 5 MB) for an admin to check."""
    verification = verification_service.submit(
        db, user.provider_profile, document_type, consent, file
    )
    return VerificationOut.model_validate(verification)


# Below the /me routes, so that "me" is not read as an id.
@router.get("/{provider_id}")
def get_provider(provider_id: uuid.UUID, db: DbSession) -> PublicProviderOut:
    """One verified provider's public profile."""
    return _to_public(provider_service.get_visible(db, provider_id))


@router.get("/{provider_id}/slots")
def get_slots(
    provider_id: uuid.UUID, day: Annotated[date, Query(alias="date")], db: DbSession
) -> list[SlotOut]:
    """The hours on one date, in Nepal, when a booking can start."""
    provider = provider_service.get_visible(db, provider_id)
    return availability_service.free_slots(db, provider, day)
