import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Address, CustomerProfile
from app.schemas.customer import AddressCreate


def list_saved(db: Session, customer: CustomerProfile) -> list[Address]:
    return list(
        db.scalars(
            select(Address)
            .where(Address.customer_id == customer.id, Address.is_active)
            .order_by(Address.created_at.desc(), Address.id)
        )
    )


def get_saved(db: Session, customer: CustomerProfile, address_id: uuid.UUID) -> Address:
    address = db.get(Address, address_id)
    if address is None or address.customer_id != customer.id or not address.is_active:
        raise NotFoundError("Address not found")
    return address


def add(db: Session, customer: CustomerProfile, data: AddressCreate) -> Address:
    address = Address(customer_id=customer.id, **data.model_dump())
    db.add(address)
    db.commit()
    return address


def remove(db: Session, customer: CustomerProfile, address_id: uuid.UUID) -> None:
    get_saved(db, customer, address_id).is_active = False
    db.commit()
