import uuid

from fastapi import APIRouter, Response

from app.dependencies.database import DbSession
from app.services import provider_service

router = APIRouter(prefix="/photos", tags=["Providers"])


@router.get("/{photo_id}", response_class=Response)
def get_photo(photo_id: uuid.UUID, db: DbSession) -> Response:
    """A provider's profile photo. A new photo gets a new id, so browsers may keep it."""
    photo = provider_service.get_photo(db, photo_id)
    return Response(
        photo.data,
        media_type=photo.content_type,
        headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff"},
    )
