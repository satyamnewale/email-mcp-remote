
from contextlib import asynccontextmanager

import pytest

import server


pytestmark = pytest.mark.integration


@pytest.fixture
def server_contexts(mocker):
    """Mock authentication and service context managers."""

    @asynccontextmanager
    async def fake_user_context():
        yield {
            "email": "user@example.com",
            "timezone": "UTC",
        }

    @asynccontextmanager
    async def fake_services():
        yield object()

    mocker.patch(
        "server.authenticated_user_context",
        fake_user_context,
    )

    mocker.patch(
        "server.get_services",
        fake_services,
    )


def make_message(
    message_id="message_123",
    thread_id="thread_123",
):
    return {
        "id": message_id,
        "threadId": thread_id,
        "snippet": "Test email snippet",
        "internalDate": "1796128800000",
        "labelIds": ["INBOX", "UNREAD"],
        "payload": {
            "mimeType": "text/plain",
            "headers": [
                {"name": "From", "value": "sender@example.com"},
                {"name": "To", "value": "receiver@example.com"},
                {"name": "Subject", "value": "Project Update"},
                {
                    "name": "Date",
                    "value": "Mon, 01 Dec 2026 10:00:00 +0000",
                },
            ],
            "body": {},
        },
    }


# --------------------------------------------------
# SEARCH EMAILS
# --------------------------------------------------

@pytest.mark.asyncio
async def test_search_emails_success(mocker, server_contexts):
    raw_message = make_message()

    mock_search = mocker.patch(
        "server.search_service.search_emails",
        new_callable=mocker.AsyncMock,
        return_value={
            "messages": [{"id": "message_123"}],
            "query": "from:sender@example.com",
            "timezone": "UTC",
            "result_size_estimate": 1,
            "next_page_token": None,
        },
    )

    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        return_value=raw_message,
    )

    result = await server.search_emails(
        sender="sender@example.com",
    )

    assert result["ok"] is True
    assert result["returned_count"] == 1
    assert result["emails"][0]["message_id"] == "message_123"
    assert result["emails"][0]["subject"] == "Project Update"

    mock_search.assert_awaited_once()


# --------------------------------------------------
# GET EMAIL DETAILS
# --------------------------------------------------

@pytest.mark.asyncio
async def test_get_email_details_success(mocker, server_contexts):
    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        return_value=make_message(),
    )

    mocker.patch(
        "server.email_parser.parse_message",
        return_value={
            "subject": "Project Update",
            "body": "Hello",
            "body_bytes": 5,
            "body_truncated": False,
        },
    )

    result = await server.get_email_details("message_123")

    assert result["ok"] is True
    assert result["email"]["message_id"] == "message_123"
    assert result["email"]["thread_id"] == "thread_123"
    assert result["email"]["subject"] == "Project Update"


# --------------------------------------------------
# GET EMAIL CONVERSATION
# --------------------------------------------------

@pytest.mark.asyncio
async def test_get_email_conversation_success(mocker, server_contexts):
    mock_get_thread = mocker.patch(
        "server.gmail_api.get_thread",
        new_callable=mocker.AsyncMock,
        return_value={
            "id": "thread_123",
            "messages": [
                {"id": "message_123", "threadId": "thread_123"},
                {"id": "message_456", "threadId": "thread_123"},
            ],
        },
    )

    mock_get_message = mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        side_effect=[
            make_message("message_456"),
            make_message("message_123"),
        ],
    )

    mocker.patch(
        "server.email_parser.parse_message",
        side_effect=[
            {
                "body": "Second message",
                "body_bytes": 14,
                "body_truncated": False,
            },
            {
                "body": "First message",
                "body_bytes": 13,
                "body_truncated": False,
            },
        ],
    )

    result = await server.get_email_conversation("thread_123")

    assert result["ok"] is True

    conversation = result["conversation"]

    assert conversation["thread_id"] == "thread_123"
    assert conversation["message_count"] == 2
    assert conversation["returned_count"] == 2
    assert conversation["truncated"] is False
    assert len(conversation["messages"]) == 2

    assert [
        message["message_id"]
        for message in conversation["messages"]
    ] == ["message_123", "message_456"]

    mock_get_thread.assert_awaited_once()
    assert mock_get_thread.await_args.args[1] == "thread_123"
    assert mock_get_thread.await_args.kwargs == {
        "format": "minimal",
    }

    assert mock_get_message.await_count == 2


# --------------------------------------------------
# GET ATTACHMENT
# --------------------------------------------------


# --------------------------------------------------
# GET ATTACHMENT
# --------------------------------------------------

import base64


def encode_attachment(data: bytes) -> str:
    return (
        base64.urlsafe_b64encode(data)
        .decode("ascii")
        .rstrip("=")
    )


@pytest.mark.asyncio
async def test_get_attachment_success(mocker, server_contexts):
    from fastmcp.utilities.types import File

    content = b"test PDF content"

    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        return_value=make_message(),
    )

    mocker.patch(
        "server.email_parser.find_attachment_part",
        return_value={
            "filename": "report.pdf",
            "mime_type": "application/pdf",
            "size_bytes": len(content),
            "attachment_id": "att_123",
            "part_id": "1",
            "data": encode_attachment(content),
        },
    )

    result = await server.get_attachment(
        "message_123",
        attachment_id="att_123",
    )

    assert isinstance(result, File)
    assert result.data == content
    assert result._name == "report.pdf"


@pytest.mark.asyncio
async def test_get_attachment_rejects_wrong_email_attachment(
    mocker,
    server_contexts,
):
    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        return_value=make_message(),
    )

    mocker.patch(
        "server.email_parser.find_attachment_part",
        return_value=None,
    )

    result = await server.get_attachment(
        "message_123",
        attachment_id="att_123",
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_get_attachment_service_failure(
    mocker,
    server_contexts,
):
    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        return_value=make_message(),
    )

    mocker.patch(
        "server.email_parser.find_attachment_part",
        return_value={
            "filename": "report.pdf",
            "mime_type": "application/pdf",
            "size_bytes": 10,
            "attachment_id": "att_123",
            "part_id": "1",
            "data": "dGVzdA",
        },
    )

    mocker.patch(
        "server.attachment_service.get_attachment",
        new_callable=mocker.AsyncMock,
        side_effect=ValueError("Invalid attachment"),
    )

    result = await server.get_attachment(
        "message_123",
        attachment_id="att_123",
    )

    assert result["ok"] is False

# --------------------------------------------------
# VALIDATION AND ERROR HANDLING
# --------------------------------------------------

@pytest.mark.asyncio
async def test_get_email_details_invalid_id():
    result = await server.get_email_details("")

    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_get_email_details_service_failure(mocker, server_contexts):
    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        side_effect=RuntimeError("Mock failure"),
    )

    result = await server.get_email_details("message_123")

    assert result["ok"] is False
    assert result["error"]["code"] == "INTERNAL_ERROR"


@pytest.mark.asyncio
async def test_attachment_not_belonging_to_email(mocker, server_contexts):
    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        return_value=make_message(),
    )

    mocker.patch(
        "server.email_parser.find_attachment_part",
        return_value=None,
    )

    result = await server.get_attachment(
        "message_123",
        attachment_id="att_123",
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"


# --------------------------------------------------
# CONVERSATION LIMIT
# --------------------------------------------------

@pytest.mark.asyncio
async def test_get_email_conversation_limits_full_message_requests(
    mocker,
    server_contexts,
):
    references = [
        {
            "id": f"message_{index}",
            "threadId": "thread_large",
        }
        for index in range(25)
    ]

    mocker.patch(
        "server.gmail_api.get_thread",
        new_callable=mocker.AsyncMock,
        return_value={
            "id": "thread_large",
            "messages": references,
        },
    )

    mock_get_message = mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        side_effect=lambda service, message_id, format: {
            **make_message(message_id, "thread_large"),
            "payload": {},
        },
    )

    mocker.patch(
        "server.email_parser.parse_message",
        return_value={
            "body": "Message body",
            "body_bytes": 12,
            "body_truncated": False,
        },
    )

    result = await server.get_email_conversation("thread_large")

    assert result["ok"] is True

    conversation = result["conversation"]

    assert conversation["message_count"] == 25
    assert conversation["returned_count"] == 20
    assert conversation["messages_truncated"] is True
    assert conversation["truncated"] is True

    assert mock_get_message.await_count == 20
