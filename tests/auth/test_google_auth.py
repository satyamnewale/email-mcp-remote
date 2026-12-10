import pytest

from unittest.mock import AsyncMock, MagicMock

from httpx import HTTPStatusError

from auth import google_auth


@pytest.mark.asyncio
async def test_get_gmail_credentials_returns_access_token(
    mocker,
    valid_access_token,
):
    mocker.patch(
        "auth.google_auth.get_access_token",
        return_value=valid_access_token,
    )

    result = await google_auth.get_gmail_credentials()

    assert result == "test-access-token"


@pytest.mark.parametrize(
    "access_token",
    [
        None,
        MagicMock(token=None),
        MagicMock(token=""),
    ],
)
@pytest.mark.asyncio
async def test_get_gmail_credentials_rejects_missing_token(
    mocker,
    access_token,
):
    mocker.patch(
        "auth.google_auth.get_access_token",
        return_value=access_token,
    )

    with pytest.raises(PermissionError):
        await google_auth.get_gmail_credentials()


@pytest.mark.asyncio
async def test_get_authenticated_user_email_returns_verified_email(
    mocker,
):
    mocker.patch(
        "auth.google_auth.get_gmail_credentials",
        new_callable=AsyncMock,
        return_value="test-access-token",
    )

    response = MagicMock()
    response.json.return_value = {
        "email": "user@example.com",
        "email_verified": True,
    }

    response.raise_for_status = MagicMock()

    client = MagicMock()
    client.get = AsyncMock(return_value=response)

    context_manager = MagicMock()
    context_manager.__aenter__ = AsyncMock(return_value=client)
    context_manager.__aexit__ = AsyncMock(return_value=False)

    mocker.patch(
        "auth.google_auth.AsyncClient",
        return_value=context_manager,
    )

    result = await google_auth.get_authenticated_user_email()

    assert result == "user@example.com"

    client.get.assert_awaited_once_with(
        google_auth.GOOGLE_USERINFO_URL,
        headers={
            "Authorization": "Bearer test-access-token",
            "Accept": "application/json",
        },
    )


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"email": "", "email_verified": True},
        {"email": None, "email_verified": True},
        {"email": "user@example.com", "email_verified": False},
        {"email": "user@example.com", "email_verified": None},
    ],
)
@pytest.mark.asyncio
async def test_authenticated_user_email_rejects_unverified_or_missing_email(
    mocker,
    payload,
):
    mocker.patch(
        "auth.google_auth.get_gmail_credentials",
        new_callable=AsyncMock,
        return_value="test-access-token",
    )

    response = MagicMock()
    response.json.return_value = payload

    response.raise_for_status = MagicMock()

    client = MagicMock()
    client.get = AsyncMock(return_value=response)

    context_manager = MagicMock()
    context_manager.__aenter__ = AsyncMock(return_value=client)
    context_manager.__aexit__ = AsyncMock(return_value=False)

    mocker.patch(
        "auth.google_auth.AsyncClient",
        return_value=context_manager,
    )

    with pytest.raises(PermissionError):
        await google_auth.get_authenticated_user_email()


@pytest.mark.asyncio
async def test_authenticated_user_email_propagates_http_error(
    mocker,
):
    mocker.patch(
        "auth.google_auth.get_gmail_credentials",
        new_callable=AsyncMock,
        return_value="test-access-token",
    )

    response = MagicMock()
    response.raise_for_status.side_effect = HTTPStatusError(
        "Unauthorized",
        request=MagicMock(),
        response=MagicMock(),
    )

    client = MagicMock()
    client.get = AsyncMock(return_value=response)

    context_manager = MagicMock()
    context_manager.__aenter__ = AsyncMock(return_value=client)
    context_manager.__aexit__ = AsyncMock(return_value=False)

    mocker.patch(
        "auth.google_auth.AsyncClient",
        return_value=context_manager,
    )

    with pytest.raises(HTTPStatusError):
        await google_auth.get_authenticated_user_email()


@pytest.mark.asyncio
async def test_get_gmail_service_builds_authenticated_client(
    mocker,
):
    mocker.patch(
        "auth.google_auth.get_gmail_credentials",
        new_callable=AsyncMock,
        return_value="test-access-token",
    )

    client = MagicMock()

    client_class = mocker.patch(
        "auth.google_auth.AsyncClient",
        return_value=client,
    )

    result = await google_auth.get_gmail_service()

    assert result is client

    kwargs = client_class.call_args.kwargs

    assert kwargs["base_url"] == google_auth.GMAIL_BASE_URL
    assert (
        kwargs["headers"]["Authorization"]
        == "Bearer test-access-token"
    )
    assert kwargs["headers"]["Accept"] == "application/json"


def test_google_endpoint_constants():
    assert (
        google_auth.GMAIL_BASE_URL
        == "https://gmail.googleapis.com/gmail/v1"
    )

    assert (
        google_auth.GOOGLE_USERINFO_URL
        == "https://openidconnect.googleapis.com/v1/userinfo"
    )