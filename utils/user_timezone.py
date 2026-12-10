
from contextvars import ContextVar
from datetime import UTC, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastmcp.server.dependencies import get_http_request


DEFAULT_TIMEZONE = UTC

_user_timezone: ContextVar[tzinfo] = ContextVar(
    "user_timezone",
    default=DEFAULT_TIMEZONE,
)


def get_client_timezone_name() -> str:
    """
    Extract the timezone sent by the authenticated MCP client.

    Expected HTTP header:
        X-Timezone: Asia/Kolkata

    Returns UTC if the client does not provide a valid timezone.
    """

    try:
        request = get_http_request()
        timezone_name = request.headers.get("X-Timezone")

    except RuntimeError:
        # No HTTP request available, e.g. STDIO transport.
        return "UTC"

    if not timezone_name:
        return "UTC"

    timezone_name = timezone_name.strip()

    try:
        ZoneInfo(timezone_name)
        return timezone_name

    except (ZoneInfoNotFoundError, ValueError):
        return "UTC"


def set_user_timezone(timezone_name: str):
    """Set timezone for the current asynchronous request."""

    try:
        timezone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        timezone = DEFAULT_TIMEZONE

    return _user_timezone.set(timezone)


def get_user_timezone() -> tzinfo:
    """Get timezone for the current request."""

    return _user_timezone.get()


def get_user_timezone_name() -> str:
    """Return the current timezone name."""

    timezone = get_user_timezone()

    return getattr(timezone, "key", "UTC")


def reset_user_timezone(token) -> None:
    """Restore the previous timezone context."""

    _user_timezone.reset(token)
