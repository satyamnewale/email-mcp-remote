import pytest

from services.get_services import get_services


@pytest.mark.asyncio
async def test_get_services_yields_gmail_client(mocker):
    client = mocker.MagicMock()
    client.__aenter__ = mocker.AsyncMock(return_value=client)
    client.__aexit__ = mocker.AsyncMock(return_value=False)

    get_client = mocker.patch(
        "services.get_services.get_gmail_service",
        new_callable=mocker.AsyncMock,
        return_value=client,
    )

    async with get_services() as service:
        assert service is client

    get_client.assert_awaited_once()
    client.__aenter__.assert_awaited_once()
    client.__aexit__.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_services_propagates_client_creation_error(mocker):
    mocker.patch(
        "services.get_services.get_gmail_service",
        new_callable=mocker.AsyncMock,
        side_effect=RuntimeError("Authentication failed"),
    )

    with pytest.raises(RuntimeError):
        async with get_services():
            pass


@pytest.mark.asyncio
async def test_get_services_closes_client_when_body_fails(mocker):
    client = mocker.MagicMock()
    client.__aenter__ = mocker.AsyncMock(return_value=client)
    client.__aexit__ = mocker.AsyncMock(return_value=False)

    mocker.patch(
        "services.get_services.get_gmail_service",
        new_callable=mocker.AsyncMock,
        return_value=client,
    )

    with pytest.raises(ValueError):
        async with get_services():
            raise ValueError("Test error")

    client.__aexit__.assert_awaited_once()