import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import hash_password, hash_token, new_token
from app.models import PasswordResetToken, RefreshToken, Role, User
from app.services import email_service

# Stops anyone from filling another person's inbox.
MAX_EMAILS_PER_HOUR = 3

EMAIL_TEXT = """Hello,

Someone asked to reset the password of your Sewa Home account.
To choose a new password, open this link:

{link}

It works once, for {minutes} minutes. If you did not ask for this, ignore this email
and your password stays the same.

Sewa Home"""

EMAIL_HTML = """<div style="font-family: Arial, sans-serif; font-size: 16px; line-height: 1.5">
<p>Hello,</p>
<p>Someone asked to reset the password of your Sewa Home account.</p>
<p><a href="{link}">Choose a new password</a></p>
<p>The link works once, for {minutes} minutes. If you did not ask for this, ignore this email
and your password stays the same.</p>
<p>Sewa Home</p>
</div>"""


def create_token(db: Session, email: str) -> str | None:
    """Return the raw token to send, which is never stored. None if nothing should be sent.

    Administrators are left out, so that access to their inbox is not access to the site.
    """
    user = db.scalar(
        select(User)
        .where(User.email == email, User.is_active, User.role != Role.ADMIN)
        .with_for_update()  # Simultaneous requests are counted one after the other.
    )
    if user is None:
        return None

    now = datetime.now(UTC)
    mine = PasswordResetToken.user_id == user.id
    hour_ago = now - timedelta(hours=1)
    db.execute(
        delete(PasswordResetToken).where(
            mine, PasswordResetToken.created_at < hour_ago, PasswordResetToken.expires_at < now
        )
    )
    recent = select(func.count()).where(mine, PasswordResetToken.created_at >= hour_ago)
    token = None
    if db.scalar(recent) < MAX_EMAILS_PER_HOUR:
        token = new_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(token),
                expires_at=now + timedelta(minutes=get_settings().password_reset_minutes),
            )
        )
    db.commit()
    return token


def send_link(email: str, token: str) -> None:
    settings = get_settings()
    # The address comes from the settings, because a visitor can fake the one in a request.
    values = {
        "link": f"{settings.site_url.rstrip('/')}/reset-password?token={token}",
        "minutes": settings.password_reset_minutes,
    }
    email_service.send(
        email,
        "Reset your Sewa Home password",
        EMAIL_TEXT.format(**values),
        EMAIL_HTML.format(**values),
    )


def reset_password(db: Session, token: str, password: str) -> list[uuid.UUID]:
    """Set the new password and return the ids of the sessions that this ended."""
    # Deleting the token is what claims it, so two requests cannot both use it.
    user_id = db.scalar(
        delete(PasswordResetToken)
        .where(
            PasswordResetToken.token_hash == hash_token(token),
            PasswordResetToken.expires_at > datetime.now(UTC),
        )
        .returning(PasswordResetToken.user_id)
    )
    user = db.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise AppError("This link has expired or was already used. Please ask for a new one")

    user.password_hash = hash_password(password)
    db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    ended = db.scalars(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
        .returning(RefreshToken.id)
    ).all()
    db.commit()
    return list(ended)
