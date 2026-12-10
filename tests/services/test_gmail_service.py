import pytest

from httpx import HTTPStatusError

from services import gmail_service


@pytest.mark.asyncio
async def test_list_messages_without_optional_filters(
    mock_service,
    mock_http_response,
):
    mock_service.get.return_value = mock_http_response(
        {
            "messages": [{"id": "message-1"}],
            "nextPageToken": None,
            "resultSizeEstimate": 1,
        }
    )

    result = await gmail_service.list_messages(
        mock_service,
        max_results=10,
    )

    assert result == {
        "messages": [{"id": "message-1"}],
        "next_page_token": None,
        "result_size_estimate": 1,
    }

    mock_service.get.assert_awaited_once_with(
        "/users/me/messages",
        params={"maxResults": 10},
    )


@pytest.mark.asyncio
async def test_list_messages_includes_all_filters(
    mock_service,
    mock_http_response,
):
    mock_service.get.return_value = mock_http_response(
        {
            "messages": [],
            "nextPageToken": "next-token",
            "resultSizeEstimate": 25,
        }
    )

    await gmail_service.list_messages(
        mock_service,
        query="from:test@example.com",
        max_results=20,
        page_token="next-token",
        label_ids=["INBOX", "UNREAD"],
    )

    mock_service.get.assert_awaited_once_with(
        "/users/me/messages",
        params={
            "maxResults": 20,
            "q": "from:test@example.com",
            "pageToken": "next-token",
            "labelIds": ["INBOX", "UNREAD"],
        },
    )


@pytest.mark.asyncio
async def test_list_messages_returns_pagination_data(
    mock_service,
    mock_http_response,
):
    mock_service.get.return_value = mock_http_response(
        {
            "messages": [{"id": "1"}, {"id": "2"}],
            "nextPageToken": "page-2",
            "resultSizeEstimate": 100,
        }
    )

    result = await gmail_service.list_messages(mock_service)

    assert result["next_page_token"] == "page-2"
    assert result["result_size_estimate"] == 100
    assert len(result["messages"]) == 2


@pytest.mark.parametrize(
    "resource_id",
    [
        "",
        None,
    ],
)
def test_path_id_rejects_missing_resource_id(resource_id):
    with pytest.raises(ValueError):
        gmail_service._path_id(resource_id)


def test_path_id_url_encodes_resource_id():
    assert (
        gmail_service._path_id("id with / and spaces")
        == "id%20with%20%2F%20and%20spaces"
    )


@pytest.mark.asyncio
async def test_get_message_uses_encoded_message_id(
    mock_service,
    mock_http_response,
):
    mock_service.get.return_value = mock_http_response(
        {"id": "message-1"}
    )

    result = await gmail_service.get_message(
        mock_service,
        "message / 1",
        format="full",
    )

    assert result == {"id": "message-1"}

    mock_service.get.assert_awaited_once_with(
        "/users/me/messages/message%20%2F%201",
        params={"format": "full"},
    )


@pytest.mark.asyncio
async def test_get_thread_uses_correct_endpoint(
    mock_service,
    mock_http_response,
):
    mock_service.get.return_value = mock_http_response(
        {"id": "thread-1", "messages": []}
    )

    await gmail_service.get_thread(
        mock_service,
        "thread-1",
        format="minimal",
    )

    mock_service.get.assert_awaited_once_with(
        "/users/me/threads/thread-1",
        params={"format": "minimal"},
    )


@pytest.mark.asyncio
async def test_get_attachment_data_uses_correct_endpoint(
    mock_service,
    mock_http_response,
):
    mock_service.get.return_value = mock_http_response(
        {"data": "encoded-data"}
    )

    result = await gmail_service.get_attachment_data(
        mock_service,
        "message-1",
        "attachment-1",
    )

    assert result == {"data": "encoded-data"}

    mock_service.get.assert_awaited_once_with(
        "/users/me/messages/message-1/attachments/attachment-1"
    )


@pytest.mark.asyncio
async def test_gmail_service_propagates_http_error(
    mock_service,
):

    from httpx import Request, Response

    request = Request(
        "GET",
        "https://gmail.googleapis.com/gmail/v1/users/me/messages",
    )

    response = Response(
        401,
        request=request,
    )

    mock_service.get.return_value = response

    with pytest.raises(HTTPStatusError):
        await gmail_service.list_messages(mock_service)