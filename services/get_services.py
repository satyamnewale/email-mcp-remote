
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from httpx import AsyncClient

from auth.google_auth import get_gmail_service


@asynccontextmanager
async def get_services() -> AsyncIterator[AsyncClient]:
    """
    Create and manage an authenticated Gmail HTTPX client.

    The client is isolated to the current request and is
    automatically closed after the operation completes.
    """

    async with await get_gmail_service() as service:
        yield service
