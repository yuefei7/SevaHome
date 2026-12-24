from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.dependencies.database import DbSession
from app.models import Role, User
from app.services import auth_service

_bearer = HTTPBearer(auto_error=False, description="Access token from /auth/login")


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    """Return the signed-in user. The session is looked up on every request, so
    logging out or being suspended takes effect at once, not when the JWT expires."""
    claims = decode_access_token(credentials.credentials) if credentials else None
    if claims is not None:
        user_id, session_id = claims
        session = auth_service.find_session(db, session_id, user_id)
        if session is not None:
            return session.user
    raise UnauthorizedError("Please log in to continue")


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: Role) -> Callable[[User], User]:
    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise ForbiddenError("You do not have access to this page")
        return user

    return check


CustomerUser = Annotated[User, Depends(require_role(Role.CUSTOMER))]
AdminUser = Annotated[User, Depends(require_role(Role.ADMIN))]
CustomerOrProvider = Annotated[User, Depends(require_role(Role.CUSTOMER, Role.PROVIDER))]
ProviderUser = Annotated[User, Depends(require_role(Role.PROVIDER))]
