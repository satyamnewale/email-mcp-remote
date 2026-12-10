
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from httpx import AsyncClient

from auth.google_auth import get_gmail_service


@asynccontextmanager
async def get_services() -> AsyncIterator[AsyncClient]:
    """
    Manage the lifecycle of an authenticated Gmail HTTPX client.
    """

    service = await get_gmail_service()

    async with service as client:
        yield client
