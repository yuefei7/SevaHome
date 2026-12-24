import hashlib
import secrets
import threading
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import get_settings

ALGORITHM = "HS256"

# The Argon2id settings that OWASP's Password Storage Cheat Sheet recommends. The library's
# own defaults take 64 MiB for each password, and the free server has 512 MB in all.
_password_hash = PasswordHash((Argon2Hasher(memory_cost=19456, time_cost=2, parallelism=1),))
_DUMMY_HASH = _password_hash.hash(secrets.token_urlsafe(16))
# Many people logging in at once take turns, so together they cannot use up the memory.
_hashing_turns = threading.BoundedSemaphore(4)

# Passwords of 8 characters or more from the list of leaked ones in zxcvbn (MIT licence).
_COMMON_PASSWORDS = frozenset(
    (Path(__file__).parent / "common_passwords.txt").read_text(encoding="utf-8").split()
)


def is_common_password(password: str) -> bool:
    """Guessing starts with the passwords that most people choose."""
    return password.lower() in _COMMON_PASSWORDS


def hash_password(password: str) -> str:
    with _hashing_turns:
        return _password_hash.hash(password)


def verify_password(password: str, password_hash: str | None) -> tuple[bool, str | None]:
    """Check a password. With no stored hash it still does the same amount of work,
    so response time does not reveal whether an account exists.

    Also returns a new hash to store if the old one was made with other settings."""
    with _hashing_turns:
        matches, new_hash = _password_hash.verify_and_update(password, password_hash or _DUMMY_HASH)
    return matches and password_hash is not None, new_hash


def create_access_token(user_id: uuid.UUID, session_id: uuid.UUID) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "sid": str(session_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> tuple[uuid.UUID, uuid.UUID] | None:
    """Return (user_id, session_id), or None if the token is invalid or expired."""
    try:
        payload = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "sid", "exp"]},
        )
        return uuid.UUID(payload["sub"]), uuid.UUID(payload["sid"])
    except (jwt.InvalidTokenError, ValueError):
        return None


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """For refresh and password reset tokens. They are long and random, so a plain
    SHA-256 is enough to store them."""
    return hashlib.sha256(token.encode()).hexdigest()
