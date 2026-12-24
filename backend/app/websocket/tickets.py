import secrets
import threading
import time
import uuid

LIFETIME_SECONDS = 30


class Tickets:
    """One-time tickets for opening a WebSocket. Browsers cannot send an Authorization
    header with one, and an access token in its address would end up in server logs.

    They are kept in memory, which is correct for one API process.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._issued: dict[str, tuple[float, uuid.UUID, uuid.UUID]] = {}

    def issue(self, user_id: uuid.UUID, session_id: uuid.UUID) -> str:
        ticket = secrets.token_urlsafe(32)
        now = time.monotonic()
        with self._lock:
            self._issued = {k: v for k, v in self._issued.items() if v[0] > now}
            self._issued[ticket] = (now + LIFETIME_SECONDS, user_id, session_id)
        return ticket

    def redeem(self, ticket: str) -> tuple[uuid.UUID, uuid.UUID] | None:
        """Return (user_id, session_id) the first time, if it has not expired."""
        with self._lock:
            expires, *owner = self._issued.pop(ticket, (0.0,))
        return tuple(owner) if owner and expires > time.monotonic() else None


tickets = Tickets()
