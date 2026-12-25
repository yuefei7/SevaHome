import asyncio
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.core.database import REQUEST_CONNECTIONS, SessionLocal

# Requests wait here for their turn, not inside a worker thread. If every thread waited for
# a connection, none would be left to finish the requests that hold them, and the whole
# site would stand still.
_turns = asyncio.Semaphore(REQUEST_CONNECTIONS)


async def get_db() -> AsyncIterator[Session]:
    async with _turns:
        session = SessionLocal()
        try:
            yield session
        finally:
            await run_in_threadpool(session.close)


# "function" gives the connection back before the response is sent, so a visitor on a slow
# phone does not hold one while downloading.
DbSession = Annotated[Session, Depends(get_db, scope="function")]
