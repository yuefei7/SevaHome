from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import FieldConflictError
from app.core.security import hash_password
from app.models import CustomerProfile, ProviderProfile, Role, User, VerificationStatus
from app.schemas.user import CustomerRegister, ProviderRegister
from app.services.provider_service import add_jobs, lock_profile

_UNIQUE_FIELDS = {
    "uq_users_email": ("email", "An account with this email already exists"),
    "uq_users_phone": ("phone", "An account with this phone number already exists"),
}


def _flush_unique(db: Session) -> None:
    """Send pending changes to the database, reporting a taken email or phone.

    The unique constraints decide, so two simultaneous sign-ups cannot both succeed.
    """
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        conflict = _UNIQUE_FIELDS.get(exc.orig.diag.constraint_name)
        if conflict is None:
            raise
        raise FieldConflictError(*conflict) from exc


def _new_user(email: str, phone: str, password: str, role: Role) -> User:
    return User(email=email, phone=phone, password_hash=hash_password(password), role=role)


def create_customer(db: Session, data: CustomerRegister) -> User:
    user = _new_user(data.email, data.phone, data.password, Role.CUSTOMER)
    user.customer_profile = CustomerProfile(full_name=data.full_name)
    db.add(user)
    _flush_unique(db)
    return user


def create_provider(db: Session, data: ProviderRegister) -> User:
    user = _new_user(data.email, data.phone, data.password, Role.PROVIDER)
    user.provider_profile = ProviderProfile(
        full_name=data.full_name,
        district=data.district,
        years_experience=data.years_experience,
    )
    db.add(user)
    _flush_unique(db)
    # Not committed yet, so a refused job means that no account is created either.
    add_jobs(db, user.provider_profile, data.category_ids)
    return user


def create_admin(db: Session, email: str, phone: str, password: str) -> User:
    user = _new_user(email, phone, password, Role.ADMIN)
    db.add(user)
    _flush_unique(db)
    return user


def update_profile(
    db: Session, user: User, profile: CustomerProfile | ProviderProfile, changes: dict
) -> None:
    """Apply changes to the profile. The phone number lives on the user row."""
    for field, value in changes.items():
        setattr(user if field == "phone" else profile, field, value)
    _flush_unique(db)
    db.commit()


def update_provider(db: Session, user: User, changes: dict) -> None:
    profile = user.provider_profile
    lock_profile(db, profile)
    # Otherwise a verified provider could take on someone else's name.
    if changes.get("full_name", profile.full_name) != profile.full_name and (
        profile.verification_status in (VerificationStatus.PENDING, VerificationStatus.APPROVED)
    ):
        raise FieldConflictError(
            "full_name", "Your name is checked against your ID, so it can no longer be changed"
        )
    update_profile(db, user, profile, changes)


def list_users(
    db: Session,
    role: Role | None,
    verification_status: VerificationStatus | None,
    is_active: bool | None,
    text: str | None,
    limit: int,
    offset: int,
) -> tuple[list[User], int]:
    query = select(User)
    if role is not None:
        query = query.where(User.role == role)
    if verification_status is not None:
        query = query.where(User.provider_profile.has(verification_status=verification_status))
    if is_active is not None:
        query = query.where(User.is_active.is_(is_active))
    if text:
        query = query.where(
            or_(
                User.email.icontains(text, autoescape=True),
                # Numbers are shown with a space after +977.
                User.phone.contains(text.replace(" ", ""), autoescape=True),
                User.customer_profile.has(
                    CustomerProfile.full_name.icontains(text, autoescape=True)
                ),
                User.provider_profile.has(
                    ProviderProfile.full_name.icontains(text, autoescape=True)
                ),
            )
        )
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    users = db.scalars(
        query.options(selectinload(User.customer_profile), selectinload(User.provider_profile))
        .order_by(User.created_at.desc(), User.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return list(users), total
