
from fastmcp.server.dependencies import get_access_token
from httpx import AsyncClient, Timeout


GMAIL_BASE_URL = "https://gmail.googleapis.com/gmail/v1"

GOOGLE_USERINFO_URL = (
    "https://openidconnect.googleapis.com/v1/userinfo"
)


async def get_gmail_credentials() -> str:
    """Get the access token from the current FastMCP request."""

    access_token = get_access_token()

    if access_token is None or not access_token.token:
        raise PermissionError(
            "Google authentication is required. "
            "Please authorize your Google account first."
        )

    return access_token.token



async def get_authenticated_user_email() -> str:
    """
    Retrieve the verified email address of the authenticated
    Google account.
    """

    access_token = await get_gmail_credentials()

    async with AsyncClient(
        timeout=Timeout(15.0),
    ) as client:

        response = await client.get(
            GOOGLE_USERINFO_URL,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
            },
        )

        response.raise_for_status()

        user_data = response.json()

    email = user_data.get("email")

    if not isinstance(email, str) or not email.strip():
        raise PermissionError(
            "Google did not return an authenticated email address."
        )

    if user_data.get("email_verified") is not True:
        raise PermissionError(
            "The authenticated Google email address is not verified."
        )

    return email.strip()


async def get_gmail_service() -> AsyncClient:
    """Create an authenticated asynchronous Gmail API client."""

    access_token = await get_gmail_credentials()

    return AsyncClient(
        base_url=GMAIL_BASE_URL,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        },
        timeout=Timeout(30.0),
    )
