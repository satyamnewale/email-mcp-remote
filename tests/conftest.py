
import os
import base64
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from cryptography.fernet import Fernet
from httpx import AsyncClient, Response


# --------------------------------------------------
# TEST-ONLY ENVIRONMENT
# --------------------------------------------------
# Set before test modules import server.py.
# These values are only for test collection and execution.
# They are not production credentials.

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
# FIXTURES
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
