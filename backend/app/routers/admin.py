from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.dependencies.auth import require_role
from app.dependencies.database import DbSession
from app.models import Role
from app.schemas.user import UserOut, UserPage
from app.services import user_service

# Every route added to this router is admin-only.
router = APIRouter(
    prefix="/admin", tags=["Admin"], dependencies=[Depends(require_role(Role.ADMIN))]
)


@router.get("/users")
def list_users(
    db: DbSession,
    role: Role | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> UserPage:
    users, total = user_service.list_users(db, role, limit, offset)
    return UserPage(items=[UserOut.model_validate(user) for user in users], total=total)
