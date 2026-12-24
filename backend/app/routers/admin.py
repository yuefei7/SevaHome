import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.dependencies.auth import AdminUser, require_role
from app.dependencies.database import DbSession
from app.models import (
    ProviderVerification,
    ReviewStatus,
    Role,
    ServiceCategory,
    VerificationStatus,
)
from app.schemas.service import AdminCategoryOut, CategoryCreate, CategoryOut, CategoryUpdate
from app.schemas.user import UserOut, UserPage
from app.schemas.verification import (
    AdminVerificationOut,
    AdminVerificationPage,
    RejectRequest,
    VerificationOut,
)
from app.services import category_service, user_service, verification_service

# Every route added to this router is admin-only.
router = APIRouter(
    prefix="/admin", tags=["Admin"], dependencies=[Depends(require_role(Role.ADMIN))]
)


@router.get("/users")
def list_users(
    db: DbSession,
    role: Role | None = None,
    verification_status: Annotated[
        VerificationStatus | None,
        Query(description="Only providers whose ID check is at this stage"),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> UserPage:
    users, total = user_service.list_users(db, role, verification_status, limit, offset)
    return UserPage(items=[UserOut.model_validate(user) for user in users], total=total)


def _category_out(category: ServiceCategory, provider_count: int) -> AdminCategoryOut:
    return AdminCategoryOut(
        **CategoryOut.model_validate(category).model_dump(),
        is_active=category.is_active,
        provider_count=provider_count,
    )


@router.get("/services")
def list_categories(db: DbSession) -> list[AdminCategoryOut]:
    """Every service category, including hidden ones."""
    return [_category_out(*row) for row in category_service.list_all_with_counts(db)]


@router.post("/services", status_code=status.HTTP_201_CREATED)
def create_category(data: CategoryCreate, admin: AdminUser, db: DbSession) -> AdminCategoryOut:
    return _category_out(category_service.create(db, admin, data), 0)


@router.patch("/services/{category_id}")
def update_category(
    category_id: uuid.UUID, data: CategoryUpdate, admin: AdminUser, db: DbSession
) -> AdminCategoryOut:
    """Change a category. Hiding it takes it out of search and off worker profiles."""
    changes = data.model_dump(exclude_unset=True)
    category = category_service.update(db, admin, category_id, changes)
    return _category_out(category, category_service.provider_count(db, category))


@router.delete("/services/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: uuid.UUID, admin: AdminUser, db: DbSession) -> None:
    """Delete a category that no provider offers."""
    category_service.delete(db, admin, category_id)


def _verification_out(row: ProviderVerification) -> AdminVerificationOut:
    return AdminVerificationOut(
        **VerificationOut.model_validate(row).model_dump(),
        id=row.id,
        provider_name=row.provider.full_name,
        district=row.provider.district,
        has_document=row.document_id is not None,
        jobs=sorted(service.category.name for service in row.provider.services),
    )


@router.get("/verifications")
def list_verifications(
    db: DbSession,
    status: ReviewStatus = ReviewStatus.PENDING,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> AdminVerificationPage:
    """ID submissions, with the longest wait first."""
    rows, total = verification_service.list_page(db, status, limit, offset)
    return AdminVerificationPage(items=[_verification_out(row) for row in rows], total=total)


@router.get("/verifications/{verification_id}/document", response_class=Response)
def get_verification_document(
    verification_id: uuid.UUID, admin: AdminUser, db: DbSession
) -> Response:
    """The ID document itself. Each view is recorded in the admin log."""
    document = verification_service.open_document(db, admin, verification_id)
    return Response(
        document.data,
        media_type=document.content_type,
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/verifications/{verification_id}/approve")
def approve_verification(
    verification_id: uuid.UUID, admin: AdminUser, db: DbSession
) -> AdminVerificationOut:
    return _verification_out(
        verification_service.decide(db, admin, verification_id, ReviewStatus.APPROVED)
    )


@router.post("/verifications/{verification_id}/reject")
def reject_verification(
    verification_id: uuid.UUID, data: RejectRequest, admin: AdminUser, db: DbSession
) -> AdminVerificationOut:
    """Reject an ID. The provider sees the reason and can send another."""
    return _verification_out(
        verification_service.decide(db, admin, verification_id, ReviewStatus.REJECTED, data.reason)
    )
