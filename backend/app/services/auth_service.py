import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import hash_token, new_token, verify_password
from app.models import RefreshToken, User


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    matches, new_hash = verify_password(password, user.password_hash if user else None)
    if not matches:
        raise UnauthorizedError("Incorrect email or password")
    if not user.is_active:
        raise ForbiddenError("This account has been suspended")
    if new_hash:
        user.password_hash = new_hash  # saved together with the new session
    return user


def start_session(db: Session, user: User) -> tuple[RefreshToken, str]:
    """Save a new session. The raw refresh token is returned once and never stored."""
    raw_token = new_token()
    session = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=datetime.now(UTC) + timedelta(days=get_settings().refresh_token_days),
    )
    db.add(session)
    db.commit()
    return session, raw_token


def _live_sessions():
    return (
        select(RefreshToken)
        .join(RefreshToken.user)
        .where(
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > datetime.now(UTC),
            User.is_active,
        )
    )


def find_session_by_token(db: Session, raw_token: str) -> RefreshToken | None:
    return db.scalar(_live_sessions().where(RefreshToken.token_hash == hash_token(raw_token)))


def find_session(db: Session, session_id: uuid.UUID, user_id: uuid.UUID) -> RefreshToken | None:
    return db.scalar(
        _live_sessions().where(RefreshToken.id == session_id, RefreshToken.user_id == user_id)
    )


def end_all_sessions(db: Session, user: User) -> list[uuid.UUID]:
    """End every open session in the caller's transaction, and return their ids. Once that
    is saved, close their live connections with `manager.close_session`."""
    return list(
        db.scalars(
            update(RefreshToken)
            .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
            .returning(RefreshToken.id)
        )
    )


def end_session(db: Session, raw_token: str) -> uuid.UUID | None:
    """Return the id of the session that ended, or None if it was not open."""
    session_id = db.scalar(
        update(RefreshToken)
        .where(
            RefreshToken.token_hash == hash_token(raw_token),
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(UTC))
        .returning(RefreshToken.id)
    )
    db.commit()
    return session_id
