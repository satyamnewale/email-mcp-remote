import os

from dotenv import load_dotenv
from fastmcp.server.auth.providers.google import GoogleProvider

from storage.oauth_storage import create_oauth_storage

load_dotenv()


def get_required_env(name: str) -> str:
    """Return a required environment variable."""
    value = os.getenv(name)

    if not value or not value.strip():
        raise RuntimeError(
            f"Required environment variable is missing: {name}"
        )

    return value.strip()


GOOGLE_SCOPES = [
    "openid",
    "email",
    "https://www.googleapis.com/auth/gmail.readonly",
]


# Persistent encrypted OAuth storage
postgres_store, encrypted_oauth_storage = create_oauth_storage()


# Public FastMCP server URL
MCP_BASE_URL = get_required_env("MCP_BASE_URL").rstrip("/")


google_auth_provider = GoogleProvider(
    client_id=get_required_env("GOOGLE_CLIENT_ID"),
    client_secret=get_required_env("GOOGLE_CLIENT_SECRET"),

    base_url=MCP_BASE_URL,
    redirect_path="/auth/callback",

    required_scopes=GOOGLE_SCOPES,
    valid_scopes=GOOGLE_SCOPES,

    client_storage=encrypted_oauth_storage,
    jwt_signing_key=get_required_env("FASTMCP_JWT_SIGNING_KEY"),

    require_authorization_consent=True,
)