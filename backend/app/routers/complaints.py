from fastapi import APIRouter, Request, status

from app.core.rate_limit import COMPLAINT_LIMIT, by_session, limiter
from app.dependencies.auth import CustomerOrProvider
from app.dependencies.database import DbSession
from app.routers.bookings import to_detail
from app.schemas.booking import BookingDetailOut
from app.schemas.complaint import ComplaintCreate
from app.services import complaint_service

router = APIRouter(prefix="/complaints", tags=["Complaints"])


@router.post("", status_code=status.HTTP_201_CREATED)
@limiter.limit(COMPLAINT_LIMIT, key_func=by_session)
def create_complaint(
    request: Request, data: ComplaintCreate, user: CustomerOrProvider, db: DbSession
) -> BookingDetailOut:
    """Report a problem with one of your bookings. Only administrators see it. Returns the
    booking, which lists your complaints and their answers."""
    return to_detail(complaint_service.create(db, user, data.booking_id, data.description), user)
