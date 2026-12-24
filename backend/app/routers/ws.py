import asyncio
import json
import logging
import time
import uuid
from datetime import UTC, datetime

from anyio import CancelScope
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from fastapi.concurrency import run_in_threadpool

from app.core.database import SessionLocal
from app.core.errors import NotFoundError
from app.models import Role, User
from app.services import auth_service, conversation_service
from app.websocket.events import EventType, send_now
from app.websocket.manager import Connection, manager
from app.websocket.tickets import tickets

router = APIRouter()
logger = logging.getLogger(__name__)

SESSION_CHECK_SECONDS = 60
TYPING_EVERY_SECONDS = 1


def _can_connect(user_id: uuid.UUID, session_id: uuid.UUID) -> bool:
    with SessionLocal() as db:
        session = auth_service.find_session(db, session_id, user_id)
        return session is not None and session.user.role != Role.ADMIN


def _announce_presence(user_id: uuid.UUID) -> None:
    """Tell the people this person can chat with whether they are online."""
    with SessionLocal() as db:
        user = db.get(User, user_id)
        if user is None:
            return
        online = manager.is_online(user_id)
        if not online:
            user.last_seen_at = datetime.now(UTC)
            db.commit()
        send_now(
            conversation_service.partner_ids(db, user),
            EventType.PRESENCE_CHANGED,
            user_id=user_id,
            online=online,
            last_seen_at=user.last_seen_at,
        )


def _pass_on_typing(user_id: uuid.UUID, conversation_id: uuid.UUID) -> None:
    with SessionLocal() as db:
        user = db.get(User, user_id)
        try:
            conversation = conversation_service.get(db, user, conversation_id)
        except NotFoundError:
            return
        if conversation.booking.is_open:
            partner = conversation_service.other_side(conversation, user)
            send_now([partner.user_id], EventType.TYPING, conversation_id=conversation_id)


async def _receive(websocket: WebSocket, connection: Connection) -> None:
    """Browsers send only two things here: ping, to check the connection, and typing.
    Everything that is saved goes through the REST routes."""
    last_typing = 0.0
    while True:
        try:
            data = json.loads(await websocket.receive_text())
            kind = data["type"]
            conversation_id = uuid.UUID(data["conversation_id"]) if kind == "typing" else None
        except WebSocketDisconnect:
            return
        except (KeyError, TypeError, ValueError, AttributeError):
            return  # Not from this app, so hang up.
        if kind == "ping":
            connection.send('{"type": "pong"}')
        elif conversation_id and time.monotonic() - last_typing >= TYPING_EVERY_SECONDS:
            last_typing = time.monotonic()
            await run_in_threadpool(_pass_on_typing, connection.user_id, conversation_id)


async def _send(websocket: WebSocket, connection: Connection) -> None:
    try:
        while True:
            await websocket.send_text(await connection.outbox.get())
    except WebSocketDisconnect:
        return


async def _until_session_ends(connection: Connection) -> None:
    """Logging out ends the connection at once. This also notices a session that ran out
    or an account that was suspended."""
    while True:
        try:
            await asyncio.wait_for(connection.stopped.wait(), SESSION_CHECK_SECONDS)
            return
        except TimeoutError:
            if not await run_in_threadpool(_can_connect, connection.user_id, connection.session_id):
                return


@router.websocket("/ws")
async def live(websocket: WebSocket, ticket: str = "") -> None:
    owner = tickets.redeem(ticket)
    if owner is None or not await run_in_threadpool(_can_connect, *owner):
        await websocket.close(status.WS_1008_POLICY_VIOLATION)
        return
    connection = Connection(*owner)
    if not manager.add(connection):
        await websocket.close(status.WS_1013_TRY_AGAIN_LATER)
        return

    tasks = []
    try:
        await websocket.accept()
        await run_in_threadpool(_announce_presence, connection.user_id)
        tasks = [
            asyncio.create_task(task)
            for task in (
                _receive(websocket, connection),
                _send(websocket, connection),
                _until_session_ends(connection),
            )
        ]
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    except WebSocketDisconnect:
        pass  # The browser left before it was accepted.
    finally:
        # Shielded, so that cancelling this handler cannot leave the person shown as online.
        with CancelScope(shield=True):
            manager.remove(connection)
            for task in tasks:
                task.cancel()
            for result in await asyncio.gather(*tasks, return_exceptions=True):
                if isinstance(result, Exception):
                    logger.error("Live connection failed", exc_info=result)
            try:
                await websocket.close()
            except (RuntimeError, WebSocketDisconnect):
                pass  # The browser closed it first.
            await run_in_threadpool(_announce_presence, connection.user_id)
