import uuid

from fastapi import APIRouter, status

from app.dependencies.auth import CustomerUser
from app.dependencies.database import DbSession
from app.models import User
from app.schemas.customer import AddressCreate, AddressOut, CustomerOut, CustomerUpdate
from app.services import address_service, user_service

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


@router.get("/me/addresses")
def list_my_addresses(user: CustomerUser, db: DbSession) -> list[AddressOut]:
    """Saved addresses, newest first."""
    addresses = address_service.list_saved(db, user.customer_profile)
    return [AddressOut.model_validate(address) for address in addresses]


@router.post("/me/addresses", status_code=status.HTTP_201_CREATED)
def add_my_address(data: AddressCreate, user: CustomerUser, db: DbSession) -> AddressOut:
    return AddressOut.model_validate(address_service.add(db, user.customer_profile, data))


@router.delete("/me/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_my_address(address_id: uuid.UUID, user: CustomerUser, db: DbSession) -> None:
    """Remove a saved address. Bookings made with it keep it."""
    address_service.remove(db, user.customer_profile, address_id)
