
import importlib
import sys
from contextlib import asynccontextmanager
from unittest.mock import MagicMock

import pytest
from cryptography.fernet import Fernet


pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def server_module(monkeypatch):
    """
    Import the application with test-only OAuth configuration.

    No real database, Google OAuth credentials, or production
    secrets are used. External infrastructure is mocked.
    """

    # Test-only values. These are not production credentials.
    monkeypatch.setenv(
        "SUPABASE_DB_URL",
        "postgresql://test:test@localhost:5432/test_db",
    )
    monkeypatch.setenv(
        "OAUTH_ENCRYPTION_KEY",
        Fernet.generate_key().decode("ascii"),
    )
    monkeypatch.setenv("MCP_BASE_URL", "http://localhost:8000")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("FASTMCP_JWT_SIGNING_KEY", "test-jwt-signing-key")

    # Prevent import-time initialization from constructing real
    # PostgreSQL storage or an encryption wrapper.
    storage_module = importlib.import_module("storage.oauth_storage")

    monkeypatch.setattr(
        storage_module,
        "PgBouncerCompatiblePostgreSQLStore",
        lambda **kwargs: MagicMock(),
    )

    monkeypatch.setattr(
        storage_module,
        "FernetEncryptionWrapper",
        lambda *args, **kwargs: MagicMock(),
    )

    # Force a fresh OAuth provider import using the test environment.
    sys.modules.pop("auth.oauth_provider", None)
    sys.modules.pop("server", None)

    server = importlib.import_module("server")

    yield server

    # Do not leave the test-configured application module cached.
    sys.modules.pop("server", None)
    sys.modules.pop("auth.oauth_provider", None)


@pytest.fixture
def server_contexts(mocker, server_module):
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

    mocker.patch.object(
        server_module,
        "authenticated_user_context",
        fake_user_context,
    )

    mocker.patch.object(
        server_module,
        "get_services",
        fake_services,
    )

    return server_module


def make_message(message_id="message_123", thread_id="thread_123"):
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


@pytest.mark.asyncio
async def test_search_emails_success(mocker, server_contexts):
    server = server_contexts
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


@pytest.mark.asyncio
async def test_get_email_details_success(mocker, server_contexts):
    server = server_contexts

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


@pytest.mark.asyncio
async def test_get_email_conversation_success(mocker, server_contexts):
    server = server_contexts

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
    assert mock_get_thread.await_args.kwargs == {"format": "minimal"}

    assert mock_get_message.await_count == 2


@pytest.mark.asyncio
async def test_get_attachment_success(mocker, server_contexts):
    server = server_contexts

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
            "size_bytes": 100,
            "attachment_id": "att_123",
            "part_id": "1",
            "data": "dGVzdA",
        },
    )

    mock_download = mocker.patch(
        "server.attachment_service.download_attachment",
        new_callable=mocker.AsyncMock,
        return_value={
            "filename": "report.pdf",
            "path": "downloads/report.pdf",
        },
    )

    result = await server.get_attachment(
        "message_123",
        attachment_id="att_123",
    )

    assert result["ok"] is True
    assert result["attachment"]["filename"] == "report.pdf"

    mock_download.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_email_details_invalid_id(server_contexts):
    server = server_contexts

    result = await server.get_email_details("")

    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_get_email_details_service_failure(
    mocker,
    server_contexts,
):
    server = server_contexts

    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        side_effect=RuntimeError("Mock failure"),
    )

    result = await server.get_email_details("message_123")

    assert result["ok"] is False
    assert result["error"]["code"] == "INTERNAL_ERROR"


@pytest.mark.asyncio
async def test_attachment_not_belonging_to_email(
    mocker,
    server_contexts,
):
    server = server_contexts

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
async def test_get_email_conversation_limits_full_message_requests(
    mocker,
    server_contexts,
):
    server = server_contexts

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
