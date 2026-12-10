import asyncio
import logging

import pytest

from contextlib import asynccontextmanager
from types import SimpleNamespace

import server


def test_gmail_url_returns_none_for_missing_thread():
    assert server._gmail_url(None) is None
    assert server._gmail_url("") is None


def test_gmail_url_encodes_thread_id():
    result = server._gmail_url("thread / id")

    assert result == (
        "https://mail.google.com/mail/u/0/#all/thread%20%2F%20id"
    )


def test_untrusted_content_warning_exists():
    assert "untrusted" in server.UNTRUSTED_CONTENT_WARNING.lower()


def test_redact_oauth_query_params_removes_sensitive_query():
    log_filter = server.RedactOAuthQueryParams()

    record = logging.LogRecord(
        name="uvicorn.access",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg='%s - "%s %s HTTP/1.1" %s',
        args=(
            "127.0.0.1",
            "GET",
            "/auth/callback?code=secret&state=secret",
            "200",
        ),
        exc_info=None,
    )

    assert log_filter.filter(record) is True

    assert record.args[2] == "/auth/callback"


def test_redact_filter_does_not_modify_normal_paths():
    log_filter = server.RedactOAuthQueryParams()

    path = "/mcp?query=normal"

    record = logging.LogRecord(
        name="uvicorn.access",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="%s %s %s",
        args=("127.0.0.1", "GET", path),
        exc_info=None,
    )

    log_filter.filter(record)

    assert record.args[2] == path


def test_redact_filter_ignores_other_loggers():
    log_filter = server.RedactOAuthQueryParams()

    record = logging.LogRecord(
        name="other.logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="message",
        args=(),
        exc_info=None,
    )

    assert log_filter.filter(record) is True


@pytest.mark.asyncio
async def test_authenticated_user_context_sets_timezone(
    mocker,
):
    mocker.patch(
        "server.get_authenticated_user_email",
        new_callable=mocker.AsyncMock,
        return_value="user@example.com",
    )

    mocker.patch(
        "server.get_client_timezone_name",
        return_value="Asia/Kolkata",
    )

    async with server.authenticated_user_context() as user:
        assert user["email"] == "user@example.com"
        assert user["timezone"] == "Asia/Kolkata"

        assert (
            server.get_user_timezone().key
            == "Asia/Kolkata"
        )




@pytest.mark.asyncio
async def test_authenticated_user_context_resets_timezone_after_exception(
    mocker,
):
    mocker.patch(
        "server.get_authenticated_user_email",
        new_callable=mocker.AsyncMock,
        return_value="user@example.com",
    )

    mocker.patch(
        "server.get_client_timezone_name",
        return_value="Asia/Kolkata",
    )

    original_timezone = server.get_user_timezone_name()

    with pytest.raises(RuntimeError):
        async with server.authenticated_user_context():
            assert server.get_user_timezone_name() == "Asia/Kolkata"
            raise RuntimeError("Test failure")

    assert server.get_user_timezone_name() == original_timezone


@pytest.mark.asyncio
async def test_authenticated_user_context_does_not_set_timezone_if_auth_fails(
    mocker,
):
    mocker.patch(
        "server.get_authenticated_user_email",
        new_callable=mocker.AsyncMock,
        side_effect=PermissionError("Not authorized"),
    )

    set_timezone = mocker.patch(
        "server.set_user_timezone",
    )

    with pytest.raises(PermissionError):
        async with server.authenticated_user_context():
            pass

    set_timezone.assert_not_called()


@pytest.mark.asyncio
async def test_fetch_messages_preserves_order(
    mocker,
):
    async def fake_get_message(service, message_id, format):
        return {
            "id": message_id,
            "format": format,
        }

    mocker.patch(
        "server.gmail_api.get_message",
        side_effect=fake_get_message,
    )

    result = await server.fetch_messages(
        service=object(),
        message_references=[
            {"id": "first"},
            {"id": "second"},
            {"id": "third"},
        ],
        message_format="full",
    )

    assert [item["id"] for item in result] == [
        "first",
        "second",
        "third",
    ]

    assert all(
        item["format"] == "full"
        for item in result
    )


@pytest.mark.asyncio
async def test_fetch_messages_handles_missing_id(
    mocker,
):
    get_message = mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
    )

    result = await server.fetch_messages(
        service=object(),
        message_references=[
            {"id": "one"},
            {},
            {"id": "three"},
        ],
    )

    assert result[1] is None
    assert get_message.await_count == 2


@pytest.mark.asyncio
async def test_fetch_messages_uses_default_metadata_format(
    mocker,
):
    get_message = mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        side_effect=[
            {"id": "one"},
        ],
    )

    await server.fetch_messages(
        service=object(),
        message_references=[{"id": "one"}],
    )

    assert (
        get_message.call_args.kwargs["format"]
        == "metadata"
    )


@pytest.mark.asyncio
async def test_fetch_messages_respects_concurrency_limit(
    mocker,
):
    active = 0
    maximum_active = 0

    async def fake_get_message(service, message_id, format):
        nonlocal active, maximum_active

        active += 1
        maximum_active = max(maximum_active, active)

        await asyncio.sleep(0.01)

        active -= 1

        return {"id": message_id}

    mocker.patch(
        "server.gmail_api.get_message",
        side_effect=fake_get_message,
    )

    references = [
        {"id": str(index)}
        for index in range(15)
    ]

    await server.fetch_messages(
        service=object(),
        message_references=references,
    )

    assert maximum_active <= server.MAX_CONCURRENT_GMAIL_REQUESTS


@pytest.mark.asyncio
async def test_fetch_messages_returns_none_for_missing_reference_id(
    mocker,
):
    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
    )

    result = await server.fetch_messages(
        object(),
        [{"id": None}],
    )

    assert result == [None]


@pytest.mark.asyncio
async def test_search_emails_maps_validation_error_to_safe_result(
    mocker,
):
    mocker.patch(
        "server.authenticated_user_context",
        side_effect=AssertionError(
            "Validation must fail before authentication"
        ),
    )

    result = await server.search_emails(
        sender="from:attacker@example.com",
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_get_email_details_maps_invalid_id_to_error(
):
    result = await server.get_email_details(
        message_id="",
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_get_email_conversation_maps_invalid_input_to_error():
    result = await server.get_email_conversation(
        thread_id="",
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_get_attachment_requires_one_identifier():
    result = await server.get_attachment(
        message_id="message-1",
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_get_email_details_success(mocker):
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

    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        return_value={
            "id": "message-1",
            "threadId": "thread-1",
            "payload": {},
        },
    )

    mocker.patch(
        "server.email_parser.parse_message",
        return_value={
            "subject": "Test",
            "body": "Hello",
        },
    )

    result = await server.get_email_details("message-1")

    assert result["ok"] is True
    assert result["email"]["message_id"] == "message-1"
    assert result["email"]["thread_id"] == "thread-1"
    assert result["gmail_url"] == server._gmail_url("thread-1")


@pytest.mark.asyncio
async def test_get_email_details_maps_gmail_error(mocker):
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

    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        side_effect=PermissionError("Unauthorized"),
    )

    result = await server.get_email_details("message-1")

    assert result["ok"] is False
    assert result["error"]["code"] == "AUTHENTICATION_ERROR"


@pytest.mark.asyncio
async def test_get_email_conversation_success(mocker):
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

    mocker.patch(
        "server.gmail_api.get_thread",
        new_callable=mocker.AsyncMock,
        return_value={
            "id": "thread-1",
            "messages": [
                {"id": "message-1"},
                {"id": "message-2"},
            ],
        },
    )

    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        side_effect=[
            {
                "id": "message-2",
                "threadId": "thread-1",
                "payload": {},
            },
            {
                "id": "message-1",
                "threadId": "thread-1",
                "payload": {},
            },
        ],
    )

    mocker.patch(
        "server.email_parser.parse_message",
        side_effect=[
            {
                "body": "Second",
                "body_bytes": 6,
                "body_truncated": False,
            },
            {
                "body": "First",
                "body_bytes": 5,
                "body_truncated": False,
            },
        ],
    )

    result = await server.get_email_conversation("thread-1")

    assert result["ok"] is True
    assert result["conversation"]["thread_id"] == "thread-1"
    assert result["conversation"]["returned_count"] == 2
    assert [
        item["message_id"]
        for item in result["conversation"]["messages"]
    ] == ["message-1", "message-2"]


@pytest.mark.asyncio
async def test_get_attachment_success(mocker, tmp_path):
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

    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        return_value={
            "id": "message-1",
            "threadId": "thread-1",
            "payload": {},
        },
    )

    mocker.patch(
        "server.email_parser.find_attachment_part",
        return_value={
            "filename": "report.txt",
            "mime_type": "text/plain",
            "size_bytes": 5,
            "attachment_id": "attachment-1",
            "part_id": "0.1",
            "data": "SGVsbG8",
        },
    )

    download = mocker.patch(
        "server.attachment_service.download_attachment",
        new_callable=mocker.AsyncMock,
        return_value={
            "filename": "report.txt",
            "path": str(tmp_path / "report.txt"),
            "saved": True,
        },
    )

    result = await server.get_attachment(
        "message-1",
        attachment_id="attachment-1",
    )

    assert result["ok"] is True
    assert result["attachment"]["filename"] == "report.txt"
    download.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_attachment_rejects_wrong_message_attachment_pair(mocker):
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

    mocker.patch(
        "server.gmail_api.get_message",
        new_callable=mocker.AsyncMock,
        return_value={
            "id": "message-1",
            "threadId": "thread-1",
            "payload": {},
        },
    )

    mocker.patch(
        "server.email_parser.find_attachment_part",
        return_value=None,
    )

    result = await server.get_attachment(
        "message-1",
        attachment_id="unknown-attachment",
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"