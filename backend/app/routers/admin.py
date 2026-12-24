import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.dependencies.auth import AdminUser, require_role
from app.dependencies.database import DbSession
from app.models import (
    Payment,
    PaymentStatus,
    ProviderVerification,
    Review,
    ReviewStatus,
    Role,
    ServiceCategory,
    VerificationStatus,
)
from app.schemas.commission import CommissionPaid, WorkerCommissionOut, WorkerCommissionPage
from app.schemas.payment import AdminPaymentOut, AdminPaymentPage, PaymentOut
from app.schemas.review import AdminReviewOut, AdminReviewPage, ReviewOut, ReviewVisibility
from app.schemas.service import AdminCategoryOut, CategoryCreate, CategoryOut, CategoryUpdate
from app.schemas.user import UserOut, UserPage
from app.schemas.verification import (
    AdminVerificationOut,
    AdminVerificationPage,
    RejectRequest,
    VerificationOut,
)
from app.services import (
    category_service,
    commission_service,
    payment_service,
    review_service,
    user_service,
    verification_service,
)
from app.services.commission_service import WorkerCommission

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


def _payment_out(payment: Payment) -> AdminPaymentOut:
    booking = payment.booking
    return AdminPaymentOut(
        **PaymentOut.model_validate(payment).model_dump(),
        booking_id=booking.id,
        service=booking.category.name,
        customer_name=booking.customer.full_name,
        provider_name=booking.provider.full_name,
        created_at=payment.created_at,
    )


@router.get("/payments")
def list_payments(
    db: DbSession,
    status: PaymentStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> AdminPaymentPage:
    """Every try at paying, latest first."""
    rows, total = payment_service.list_page(db, status, limit, offset)
    return AdminPaymentPage(items=[_payment_out(row) for row in rows], total=total)


def _review_out(review: Review) -> AdminReviewOut:
    return AdminReviewOut(
        **ReviewOut.model_validate(review).model_dump(),
        id=review.id,
        customer_name=review.customer.full_name,
        provider_name=review.provider.full_name,
        service=review.booking.category.name,
    )


@router.get("/reviews")
def list_reviews(
    db: DbSession,
    is_hidden: Annotated[bool | None, Query(alias="hidden")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> AdminReviewPage:
    """Every review, latest first."""
    rows, total = review_service.list_all(db, is_hidden, limit, offset)
    return AdminReviewPage(items=[_review_out(row) for row in rows], total=total)


@router.patch("/reviews/{review_id}/hide")
def hide_review(
    review_id: uuid.UUID, data: ReviewVisibility, admin: AdminUser, db: DbSession
) -> AdminReviewOut:
    """Take a review off the worker's page and out of their rating, or put it back."""
    return _review_out(review_service.set_hidden(db, admin, review_id, data.is_hidden))


def _commission_out(row: WorkerCommission) -> WorkerCommissionOut:
    return WorkerCommissionOut(
        provider_id=row.provider.id,
        provider_name=row.provider.full_name,
        finished_jobs=row.finished_jobs,
        total_paisa=row.total_paisa,
        owed_paisa=row.owed_paisa,
    )


@router.get("/commission")
def list_commission(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> WorkerCommissionPage:
    """Workers who have finished a job, with those who owe the most first."""
    rows, total = commission_service.list_page(db, limit, offset)
    return WorkerCommissionPage(items=[_commission_out(row) for row in rows], total=total)


@router.post("/commission/{provider_id}/paid")
def mark_commission_paid(
    provider_id: uuid.UUID, data: CommissionPaid, admin: AdminUser, db: DbSession
) -> WorkerCommissionOut:
    """Record that a worker has paid all the commission they owe."""
    return _commission_out(commission_service.mark_paid(db, admin, provider_id, data.amount_paisa))
