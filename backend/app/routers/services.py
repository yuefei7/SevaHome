from fastapi import APIRouter

from app.dependencies.database import DbSession
from app.schemas.service import CategoryOut
from app.services import category_service

router = APIRouter(prefix="/services", tags=["Services"])


@router.get("")
def list_categories(db: DbSession) -> list[CategoryOut]:
    """The service categories customers can choose from."""
    return [CategoryOut.model_validate(row) for row in category_service.list_active(db)]


@router.get("/{slug}")
def get_category(slug: str, db: DbSession) -> CategoryOut:
    return CategoryOut.model_validate(category_service.get_active_by_slug(db, slug))
