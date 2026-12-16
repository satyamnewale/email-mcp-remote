
import os
import base64
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from contextlib import asynccontextmanager
import pytest

from cryptography.fernet import Fernet
from httpx import AsyncClient, Response
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

def mock_attachment_pipeline(mocker):
    import server

    storage = mocker.patch(
        "server.AttachmentStorage"
    ).return_value

    storage.upload_object = AsyncMock(
        return_value={
            "bucket_name": "test-attachment-bucket",
            "object_key": "attachments/test-uuid",
            "etag": '"test-etag"',
            "size_bytes": 16,
        }
    )

    metadata_service = mocker.patch(
        "server.AttachmentMetadataService"
    )

    metadata_service_instance = (
        metadata_service.return_value
    )

    now = datetime.now(UTC)

    metadata_service_instance.create_metadata = AsyncMock(
        return_value={
            "id": "test-uuid",
            "filename": "report.pdf",
            "mime_type": "application/pdf",
            "size_bytes": 16,
            "status": "ACTIVE",
            "created_at": now,
            "expires_at": now + timedelta(hours=24),
        }
    )

    return storage, metadata_service_instance

# --------------------------------------------------
# TEST-ONLY ENVIRONMENT
# --------------------------------------------------

# Set before application modules are imported during collection.
# These values are not production credentials.

os.environ.setdefault(
    "SUPABASE_DB_URL",
    "postgresql://test:test@localhost:5432/test_db",
)

os.environ.setdefault(
    "OAUTH_ENCRYPTION_KEY",
    Fernet.generate_key().decode("ascii"),
)

os.environ.setdefault(
    "MCP_BASE_URL",
    "http://localhost:8000",
)

os.environ.setdefault(
    "GOOGLE_CLIENT_ID",
    "test-client-id",
)

os.environ.setdefault(
    "GOOGLE_CLIENT_SECRET",
    "test-client-secret",
)

os.environ.setdefault(
    "FASTMCP_JWT_SIGNING_KEY",
    "test-only-jwt-signing-key",
)


# --------------------------------------------------
# COMMON FIXTURES
# --------------------------------------------------

@pytest.fixture
def valid_fernet_key():
    return Fernet.generate_key().decode("ascii")


@pytest.fixture
def valid_access_token():
    return SimpleNamespace(token="test-access-token")


@pytest.fixture
def mock_http_response():
    def factory(
        json_data=None,
        status_code=200,
        request_method="GET",
        request_url="https://example.test",
    ):
        from httpx import Request

        request = Request(request_method, request_url)

        return Response(
            status_code=status_code,
            json=json_data if json_data is not None else {},
            request=request,
        )

    return factory


@pytest.fixture
def mock_service():
    service = MagicMock(spec=AsyncClient)

    service.get = AsyncMock()
    service.aclose = AsyncMock()

    return service


@pytest.fixture
def sample_headers():
    return {
        "headers": [
            {"name": "From", "value": "sender@example.com"},
            {"name": "To", "value": "receiver@example.com"},
            {"name": "Subject", "value": "Test Subject"},
            {
                "name": "Date",
                "value": "Mon, 01 Dec 2026 10:00:00 +0000",
            },
            {
                "name": "Message-ID",
                "value": "<message@example.com>",
            },
        ]
    }


@pytest.fixture
def encode_base64url():
    def encode(value: str) -> str:
        encoded = base64.urlsafe_b64encode(
            value.encode("utf-8")
        ).decode("ascii")

        return encoded.rstrip("=")

    return encode


@pytest.fixture
def sample_message(encode_base64url):
    return {
        "id": "message-123",
        "threadId": "thread-123",
        "snippet": "Test email snippet",
        "internalDate": "1796128800000",
        "labelIds": ["INBOX", "UNREAD"],
        "sizeEstimate": 512,
        "payload": {
            "mimeType": "text/plain",
            "headers": [
                {"name": "From", "value": "sender@example.com"},
                {"name": "To", "value": "receiver@example.com"},
                {"name": "Subject", "value": "Test Subject"},
                {
                    "name": "Date",
                    "value": "Mon, 01 Dec 2026 10:00:00 +0000",
                },
            ],
            "body": {
                "data": encode_base64url(
                    "Hello from the test email."
                )
            },
        },
    }


@pytest.fixture
def sample_attachment(encode_base64url):
    return {
        "filename": "report.txt",
        "mime_type": "text/plain",
        "size_bytes": 12,
        "attachment_id": "attachment-123",
        "part_id": "0.1",
        "data": encode_base64url("Hello world!"),
    }


@pytest.fixture
def mock_google_provider(mocker):
    return mocker.patch(
        "auth.oauth_provider.GoogleProvider"
    )


@pytest.fixture
def mock_postgres_store(mocker):
    return mocker.patch(
        "storage.oauth_storage.PostgreSQLStore"
    )


@pytest.fixture
def mock_encryption_wrapper(mocker):
    return mocker.patch(
        "storage.oauth_storage.FernetEncryptionWrapper"
    )


@pytest.mark.asyncio
async def test_get_attachment_uses_direct_gmail_api(mocker):
    import server

    content = b"test image content"

    encoded = (
        base64.urlsafe_b64encode(content)
        .decode("ascii")
        .rstrip("=")
    )

    mock_service = MagicMock()

    # ------------------------------------------
    # 1. Mock authenticated user context
    # ------------------------------------------

    @asynccontextmanager
    async def fake_authenticated_user_context():
        yield {
            "email": "test@example.com",
            "timezone": "UTC",
        }

    mocker.patch(
        "server.authenticated_user_context",
        fake_authenticated_user_context,
    )

    # ------------------------------------------
    # 2. Mock Gmail service context
    # ------------------------------------------

    @asynccontextmanager
    async def fake_get_services():
        yield mock_service

    mocker.patch(
        "server.get_services",
        fake_get_services,
    )

    # ------------------------------------------
    # 3. Ensure message lookup is not used
    # ------------------------------------------

    get_message = mocker.patch(
        "server.gmail_api.get_message",
        new_callable=AsyncMock,
    )

    # ------------------------------------------
    # 4. Mock direct Gmail attachment endpoint
    # ------------------------------------------

    fetch_attachment = mocker.patch(
        "services.attachment_service.get_attachment_data",
        new_callable=AsyncMock,
        return_value={
            "data": encoded,
            "size": len(content),
        },
    )

    # ------------------------------------------
    # 5. Mock S3 and PostgreSQL pipeline
    # ------------------------------------------

    storage, metadata_service = mock_attachment_pipeline(mocker)

    # Return metadata matching the requested attachment.
    now = datetime.now(UTC)

    metadata_service.create_metadata.return_value = {
        "id": "test-uuid",
        "filename": "image.jpg",
        "mime_type": "image/jpeg",
        "size_bytes": len(content),
        "status": "ACTIVE",
        "created_at": now,
        "expires_at": now + timedelta(hours=24),
    }

    # ------------------------------------------
    # 6. Execute MCP tool
    # ------------------------------------------

    result = await server.get_attachment(
        message_id="message-123",
        attachment_id="attachment-123",
        filename="image.jpg",
        mime_type="image/jpeg",
        size_bytes=len(content),
    )

    # ------------------------------------------
    # 7. Verify direct Gmail API retrieval
    # ------------------------------------------

    get_message.assert_not_awaited()

    fetch_attachment.assert_awaited_once_with(
        mock_service,
        "message-123",
        "attachment-123",
    )

    # ------------------------------------------
    # 8. Verify S3 upload
    # ------------------------------------------

    storage.upload_object.assert_awaited_once()

    upload_kwargs = storage.upload_object.await_args.kwargs

    assert upload_kwargs["file_bytes"] == content
    assert upload_kwargs["filename"] == "image.jpg"
    assert upload_kwargs["mime_type"] == "image/jpeg"

    # ------------------------------------------
    # 9. Verify PostgreSQL metadata persistence
    # ------------------------------------------

    metadata_service.create_metadata.assert_awaited_once()

    metadata_kwargs = (
        metadata_service.create_metadata.await_args.kwargs
    )

    assert metadata_kwargs["user_id"] == "test@example.com"
    assert metadata_kwargs["message_id"] == "message-123"
    assert metadata_kwargs["filename"] == "image.jpg"
    assert metadata_kwargs["mime_type"] == "image/jpeg"
    assert metadata_kwargs["size_bytes"] == len(content)
    assert metadata_kwargs["bucket_name"] == "test-attachment-bucket"
    assert metadata_kwargs["object_key"] == "attachments/test-uuid"

    # ------------------------------------------
    # 10. Verify metadata-only MCP response
    # ------------------------------------------

    assert isinstance(result, dict)
    assert result["ok"] is True

    attachment = result["attachment"]

    assert attachment["id"] == "test-uuid"
    assert attachment["filename"] == "image.jpg"
    assert attachment["mime_type"] == "image/jpeg"
    assert attachment["size_bytes"] == len(content)
    assert attachment["status"] == "ACTIVE"

    assert result["storage"]["provider"] == "aws_s3"
    assert result["storage"]["available"] is True

    # No binary content in MCP response.
    assert "data" not in result
    assert "file" not in result
    assert "blob" not in result
    assert "object_key" not in result
