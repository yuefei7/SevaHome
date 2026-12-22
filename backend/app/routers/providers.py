from fastapi import APIRouter

from app.dependencies.auth import ProviderUser
from app.dependencies.database import DbSession
from app.models import User
from app.schemas.provider import ProviderOut, ProviderUpdate
from app.services import user_service

router = APIRouter(prefix="/providers", tags=["Providers"])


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
    )


@router.get("/me")
def get_my_profile(user: ProviderUser) -> ProviderOut:
    return _to_out(user)


@router.patch("/me")
def update_my_profile(data: ProviderUpdate, user: ProviderUser, db: DbSession) -> ProviderOut:
    changes = data.model_dump(exclude_unset=True)
    user_service.update_profile(db, user, user.provider_profile, changes)
    return _to_out(user)
