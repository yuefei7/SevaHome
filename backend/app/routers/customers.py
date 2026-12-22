from fastapi import APIRouter

from app.dependencies.auth import CustomerUser
from app.dependencies.database import DbSession
from app.models import User
from app.schemas.customer import CustomerOut, CustomerUpdate
from app.services import user_service

router = APIRouter(prefix="/customers", tags=["Customers"])


def _to_out(user: User) -> CustomerOut:
    return CustomerOut(
        full_name=user.customer_profile.full_name, email=user.email, phone=user.phone
    )


@router.get("/me")
def get_my_profile(user: CustomerUser) -> CustomerOut:
    return _to_out(user)


@router.patch("/me")
def update_my_profile(data: CustomerUpdate, user: CustomerUser, db: DbSession) -> CustomerOut:
    changes = data.model_dump(exclude_unset=True)
    user_service.update_profile(db, user, user.customer_profile, changes)
    return _to_out(user)
