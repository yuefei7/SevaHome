import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.dependencies.auth import AdminUser, require_role
from app.dependencies.database import DbSession
from app.models import (
    AdminActivityLog,
    Booking,
    BookingStatus,
    Complaint,
    ComplaintStatus,
    Payment,
    PaymentStatus,
    ProviderVerification,
    Review,
    ReviewStatus,
    Role,
    ServiceCategory,
    VerificationStatus,
)
from app.schemas.admin import ActivityOut, ActivityPage, AnalyticsOut, Suspension
from app.schemas.booking import AdminBookingOut, AdminBookingPage
from app.schemas.commission import CommissionPaid, WorkerCommissionOut, WorkerCommissionPage
from app.schemas.complaint import (
    AdminComplaintOut,
    AdminComplaintPage,
    ComplaintAnswered,
    ComplaintBooking,
    ComplaintOut,
)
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
    admin_log_service,
    analytics_service,
    booking_service,
    category_service,
    commission_service,
    complaint_service,
    payment_service,
    review_service,
    suspension_service,
    user_service,
    verification_service,
)
from app.services.commission_service import WorkerCommission
from app.websocket.manager import manager

# Every route added to this router is admin-only.
router = APIRouter(
    prefix="/admin", tags=["Admin"], dependencies=[Depends(require_role(Role.ADMIN))]
)


SearchText = Annotated[str | None, Query(max_length=100)]


def _clean(text: str | None) -> str | None:
    """PostgreSQL cannot hold a NUL character, so one can never match."""
    return (text or "").replace("\x00", "").strip() or None


@router.get("/users")
def list_users(
    db: DbSession,
    role: Role | None = None,
    verification_status: Annotated[
        VerificationStatus | None,
        Query(description="Only providers whose ID check is at this stage"),
    ] = None,
    is_active: Annotated[bool | None, Query(alias="active")] = None,
    q: SearchText = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> UserPage:
    """Everyone with an account, newest first. `q` looks in names, emails and phone numbers."""
    users, total = user_service.list_users(
        db, role, verification_status, is_active, _clean(q), limit, offset
    )
    return UserPage(items=[UserOut.model_validate(user) for user in users], total=total)


@router.patch("/users/{user_id}/suspend")
def suspend_user(user_id: uuid.UUID, data: Suspension, admin: AdminUser, db: DbSession) -> UserOut:
    """Suspend a customer or worker, or let them back in. Suspending signs them out and
    cancels their bookings that have not started. Those do not come back."""
    if data.is_suspended:
        user, ended = suspension_service.suspend(db, admin, user_id, data.reason)
        for session_id in ended:
            manager.close_session(session_id)
    else:
        user = suspension_service.reactivate(db, admin, user_id)
    return UserOut.model_validate(user)


def _booking_out(booking: Booking) -> AdminBookingOut:
    return AdminBookingOut(
        id=booking.id,
        status=booking.status,
        service=booking.category.name,
        customer_name=booking.customer.full_name,
        provider_name=booking.provider.full_name,
        district=booking.address.district,
        start=booking.slot.lower,
        end=booking.slot.upper,
        price_paisa=booking.price_paisa,
        created_at=booking.created_at,
    )


@router.get("/bookings")
def list_bookings(
    db: DbSession,
    status: BookingStatus | None = None,
    q: SearchText = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> AdminBookingPage:
    """Every booking, latest request first. `q` looks in the names of both sides."""
    rows, total = booking_service.list_all(db, status, _clean(q), limit, offset)
    return AdminBookingPage(items=[_booking_out(row) for row in rows], total=total)


def _complaint_out(complaint: Complaint) -> AdminComplaintOut:
    raised_by = complaint.raised_by_user
    about = complaint_service.other_side(complaint)
    return AdminComplaintOut(
        **ComplaintOut.model_validate(complaint).model_dump(),
        raised_by=UserOut.model_validate(raised_by),
        about=UserOut.model_validate(about),
        booking=ComplaintBooking(
            id=complaint.booking.id,
            status=complaint.booking.status,
            service=complaint.booking.category.name,
            start=complaint.booking.slot.lower,
        ),
    )


@router.get("/complaints")
def list_complaints(
    db: DbSession,
    status: ComplaintStatus = ComplaintStatus.OPEN,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> AdminComplaintPage:
    """Complaints about bookings. Open ones come longest wait first, others latest first."""
    rows, total = complaint_service.list_page(db, status, limit, offset)
    return AdminComplaintPage(items=[_complaint_out(row) for row in rows], total=total)


@router.patch("/complaints/{complaint_id}")
def answer_complaint(
    complaint_id: uuid.UUID, data: ComplaintAnswered, admin: AdminUser, db: DbSession
) -> AdminComplaintOut:
    """Close a complaint. Only the person who sent it gets the answer."""
    return _complaint_out(
        complaint_service.answer(db, admin, complaint_id, data.status, data.answer)
    )


@router.get("/analytics")
def get_analytics(db: DbSession) -> AnalyticsOut:
    """Totals for the whole site, and the last 30 days."""
    return analytics_service.summary(db)


def _activity_out(entry: AdminActivityLog, target: str | None) -> ActivityOut:
    return ActivityOut(
        id=entry.id,
        admin_email=entry.admin.email,
        action=entry.action,
        target=target,
        details=entry.details,
        created_at=entry.created_at,
    )


@router.get("/logs")
def list_activity(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> ActivityPage:
    """What administrators did, latest first."""
    rows, total = admin_log_service.list_page(db, limit, offset)
    return ActivityPage(items=[_activity_out(*row) for row in rows], total=total)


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
