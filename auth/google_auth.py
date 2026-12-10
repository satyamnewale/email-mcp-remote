
from fastmcp.server.dependencies import get_access_token
from httpx import AsyncClient, Timeout


GMAIL_BASE_URL = "https://gmail.googleapis.com/gmail/v1"


async def get_gmail_credentials() -> str:
    """
    Get the access token from the current authenticated
    FastMCP request.
    """

    access_token = get_access_token()

    if access_token is None or not access_token.token:
        raise PermissionError(
            "Google authentication is required. "
            "Please authorize your Google account first."
        )

    return access_token.token


async def get_gmail_service() -> AsyncClient:
    """
    Create an asynchronous HTTPX client for Gmail API.

    A fresh client is created for each request so that
    credentials are not shared between users.
    """

    access_token = await get_gmail_credentials()

    return AsyncClient(
        base_url=GMAIL_BASE_URL,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        },
        timeout=Timeout(30.0),
    )
