import logging
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, UnauthorizedError
from app.core.rate_limit import (
    LOGIN_LIMIT,
    PASSWORD_RESET_LIMIT,
    REGISTER_LIMIT,
    client_address,
    limiter,
)
from app.core.security import create_access_token
from app.dependencies.auth import CurrentSession, CurrentUser
from app.dependencies.database import DbSession
from app.models import RefreshToken, User
from app.schemas.user import (
    CustomerRegister,
    ForgotPassword,
    LoginRequest,
    ProviderRegister,
    ResetPassword,
    TicketOut,
    TokenOut,
    UserOut,
)
from app.services import auth_service, email_service, password_reset_service, user_service
from app.websocket.manager import manager
from app.websocket.tickets import tickets

router = APIRouter(prefix="/auth", tags=["Auth"])

logger = logging.getLogger(__name__)

REFRESH_COOKIE = "refresh_token"
RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE, include_in_schema=False)]


def _cookie_options() -> dict:
    # The cookie is only ever sent to the auth routes, never readable by JavaScript.
    return {
        "path": "/api/v1/auth",
        "httponly": True,
        "secure": get_settings().cookie_secure,
        "samesite": "lax",
    }


def _token_response(user: User, session: RefreshToken) -> TokenOut:
    return TokenOut(
        access_token=create_access_token(user.id, session.id),
        expires_in=get_settings().access_token_minutes * 60,
        user=UserOut.model_validate(user),
    )


def _sign_in(db: Session, response: Response, user: User) -> TokenOut:
    session, raw_token = auth_service.start_session(db, user)
    response.set_cookie(
        REFRESH_COOKIE,
        raw_token,
        max_age=get_settings().refresh_token_days * 24 * 60 * 60,
        **_cookie_options(),
    )
    return _token_response(user, session)


@router.post("/register/customer", status_code=status.HTTP_201_CREATED)
@limiter.limit(REGISTER_LIMIT)
def register_customer(
    request: Request, response: Response, data: CustomerRegister, db: DbSession
) -> TokenOut:
    """Create a customer account and sign in."""
    return _sign_in(db, response, user_service.create_customer(db, data))


@router.post("/register/provider", status_code=status.HTTP_201_CREATED)
@limiter.limit(REGISTER_LIMIT)
def register_provider(
    request: Request, response: Response, data: ProviderRegister, db: DbSession
) -> TokenOut:
    """Create a provider account and sign in. The provider starts unverified."""
    return _sign_in(db, response, user_service.create_provider(db, data))


@router.post("/login")
@limiter.limit(LOGIN_LIMIT)
def login(request: Request, response: Response, data: LoginRequest, db: DbSession) -> TokenOut:
    """Sign in as any role."""
    try:
        user = auth_service.authenticate(db, data.email, data.password)
    except AppError as error:
        # Someone guessing passwords shows up here. The email stays out of the log, because
        # people sometimes type their password in its place.
        logger.warning("Login refused for %s: %s", client_address(request), error.detail)
        raise
    return _sign_in(db, response, user)


@router.post("/refresh")
def refresh(db: DbSession, refresh_token: RefreshCookie = None) -> TokenOut:
    """Swap the refresh cookie for a new access token."""
    session = auth_service.find_session_by_token(db, refresh_token) if refresh_token else None
    if session is None:
        raise UnauthorizedError("Your session has ended. Please log in again")
    return _token_response(session.user, session)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, db: DbSession, refresh_token: RefreshCookie = None) -> None:
    """End the session. Its access token stops working too."""
    if refresh_token and (session_id := auth_service.end_session(db, refresh_token)):
        manager.close_session(session_id)
    response.delete_cookie(REFRESH_COOKIE, **_cookie_options())


@router.post("/forgot-password", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(PASSWORD_RESET_LIMIT)
def forgot_password(
    request: Request,
    response: Response,
    data: ForgotPassword,
    db: DbSession,
    background: BackgroundTasks,
) -> None:
    """Email a link for choosing a new password. The answer is the same whether or not
    the account exists."""
    email_service.require_email()
    if token := password_reset_service.create_token(db, data.email):
        # Sent after the response, so its timing does not show that the account exists.
        background.add_task(password_reset_service.send_link, data.email, token)


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(PASSWORD_RESET_LIMIT)
def reset_password(
    request: Request, response: Response, data: ResetPassword, db: DbSession
) -> None:
    """Set a new password with the token from the email, and end every open session."""
    for session_id in password_reset_service.reset_password(db, data.token, data.password):
        manager.close_session(session_id)


@router.post("/ws-ticket")
def create_ws_ticket(session: CurrentSession) -> TicketOut:
    """A one-time ticket for opening `/ws`, so that no lasting token is put in an address."""
    return TicketOut(ticket=tickets.issue(session.user_id, session.id))


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
