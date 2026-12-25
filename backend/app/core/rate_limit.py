import hashlib

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import get_settings


def client_address(request: Request) -> str:
    """The visitor's address. Behind a proxy the connection itself comes from the proxy."""
    header = get_settings().client_ip_header
    return (header and request.headers.get(header)) or get_remote_address(request)


# Counts are kept in memory, which is correct for one API process.
# With several workers, pass storage_uri="redis://..." so they share counts.
limiter = Limiter(key_func=client_address)

LOGIN_LIMIT = "5/minute"
REGISTER_LIMIT = "10/minute"
PASSWORD_RESET_LIMIT = "5/minute"
UPLOAD_LIMIT = "10/minute"
MESSAGE_LIMIT = "40/minute"
COMPLAINT_LIMIT = "5/minute"
PAYMENT_LIMIT = "15/minute"


def by_session(request: Request) -> str:
    """Count per signed-in session, because many phones can share one address."""
    return hashlib.sha256(request.headers.get("Authorization", "").encode()).hexdigest()
