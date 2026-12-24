import asyncio
import threading
import uuid
from collections import defaultdict
from collections.abc import Iterable

MAX_PER_USER = 20
MAX_WAITING = 200


class Connection:
    """One open WebSocket. Create it on the event loop that serves it."""

    def __init__(self, user_id: uuid.UUID, session_id: uuid.UUID) -> None:
        self.user_id = user_id
        self.session_id = session_id
        self.outbox: asyncio.Queue[str] = asyncio.Queue(MAX_WAITING)
        self.stopped = asyncio.Event()
        self._loop = asyncio.get_running_loop()

    def send(self, message: str) -> None:
        """Queue a message. Can be called from any thread."""
        self._call(self._put, message)

    def stop(self) -> None:
        self._call(self.stopped.set)

    def _call(self, callback, *args) -> None:
        try:
            self._loop.call_soon_threadsafe(callback, *args)
        except RuntimeError:
            pass  # The loop has closed, and the connection with it.

    def _put(self, message: str) -> None:
        try:
            self.outbox.put_nowait(message)
        except asyncio.QueueFull:
            # Too slow to keep up. The app loads what it missed when it reconnects.
            self.stopped.set()


class ConnectionManager:
    """Knows who is connected to this process. API routes run in worker threads and the
    sockets on the event loop, so the lists are guarded by a lock.

    With several API processes, each would know only its own connections: pass events
    between them with Redis Pub/Sub before starting more than one.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._connections: defaultdict[uuid.UUID, set[Connection]] = defaultdict(set)

    def add(self, connection: Connection) -> bool:
        """False if this person already has too many open."""
        with self._lock:
            mine = self._connections[connection.user_id]
            if len(mine) >= MAX_PER_USER:
                return False
            mine.add(connection)
            return True

    def remove(self, connection: Connection) -> None:
        with self._lock:
            mine = self._connections[connection.user_id]
            mine.discard(connection)
            if not mine:
                del self._connections[connection.user_id]

    def is_online(self, user_id: uuid.UUID) -> bool:
        with self._lock:
            return user_id in self._connections

    def send(self, user_ids: Iterable[uuid.UUID], message: str) -> None:
        with self._lock:
            targets = [c for id in set(user_ids) for c in self._connections.get(id, ())]
        for connection in targets:
            connection.send(message)

    def close_session(self, session_id: uuid.UUID) -> None:
        with self._lock:
            targets = [
                c for mine in self._connections.values() for c in mine if c.session_id == session_id
            ]
        for connection in targets:
            connection.stop()


manager = ConnectionManager()
