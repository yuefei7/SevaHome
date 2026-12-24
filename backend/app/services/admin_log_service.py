import uuid
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    AdminActivityLog,
    Complaint,
    CustomerProfile,
    ProviderProfile,
    ProviderVerification,
    Review,
    ServiceCategory,
    User,
)

_USER_NAMES = (
    select(User.id, func.coalesce(CustomerProfile.full_name, ProviderProfile.full_name, User.email))
    .outerjoin(User.customer_profile)
    .outerjoin(User.provider_profile)
)

# For each table in the log, a query for the id and name of its rows. A review, an ID or a
# complaint goes by the name of the person it belongs to.
_NAMES = {
    User.__tablename__: (User.id, _USER_NAMES),
    ProviderProfile.__tablename__: (
        ProviderProfile.id,
        select(ProviderProfile.id, ProviderProfile.full_name),
    ),
    ProviderVerification.__tablename__: (
        ProviderVerification.id,
        select(ProviderVerification.id, ProviderProfile.full_name).join(
            ProviderVerification.provider
        ),
    ),
    Review.__tablename__: (
        Review.id,
        select(Review.id, CustomerProfile.full_name).join(Review.customer),
    ),
    Complaint.__tablename__: (
        Complaint.id,
        _USER_NAMES.join(Complaint, Complaint.raised_by == User.id).with_only_columns(
            Complaint.id, func.coalesce(CustomerProfile.full_name, ProviderProfile.full_name)
        ),
    ),
    ServiceCategory.__tablename__: (
        ServiceCategory.id,
        select(ServiceCategory.id, ServiceCategory.name),
    ),
}


def record(
    db: Session, admin: User, action: str, table: str, target_id: uuid.UUID, **details
) -> None:
    """Add a log row to the caller's transaction, so the action and its record are
    saved together or not at all."""
    db.add(
        AdminActivityLog(
            admin_id=admin.id,
            action=action,
            target_table=table,
            target_id=target_id,
            details=details,
        )
    )


def list_page(
    db: Session, limit: int, offset: int
) -> tuple[list[tuple[AdminActivityLog, str | None]], int]:
    """Entries with the name of what they changed, latest first. The name is None if that
    row has been deleted."""
    total = db.scalar(select(func.count()).select_from(AdminActivityLog))
    entries = db.scalars(
        select(AdminActivityLog)
        .options(joinedload(AdminActivityLog.admin))
        .order_by(AdminActivityLog.created_at.desc(), AdminActivityLog.id)
        .limit(limit)
        .offset(offset)
    ).all()

    ids = defaultdict(set)
    for entry in entries:
        ids[entry.target_table].add(entry.target_id)
    names: dict[uuid.UUID, str] = {}
    for table, wanted in ids.items():
        if table in _NAMES:
            id_column, query = _NAMES[table]
            names |= dict(db.execute(query.where(id_column.in_(wanted))).tuples().all())
    return [(entry, names.get(entry.target_id)) for entry in entries], total
