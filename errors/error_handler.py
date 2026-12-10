# --------------------------------------------------
# ERROR HANDLING
# --------------------------------------------------
from google.auth.exceptions import RefreshError, TransportError
from googleapiclient.errors import HttpError
import json
import logging
from typing import Any

# --------------------------------------------------
# LOGGING
# --------------------------------------------------

logger = logging.getLogger("gmail_mcp")
logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = logging.StreamHandler()

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )

    handler.setFormatter(formatter)
    logger.addHandler(handler)

logger.propagate = False


def _classify_http_error(exc: HttpError) -> dict:

    status = getattr(exc.resp, "status", None)
    reason = None

    try:
        payload = json.loads(exc.content.decode("utf-8"))
        errors = payload.get("error", {}).get("errors", [])

        if errors:
            reason = errors[0].get("reason")

    except (ValueError, AttributeError, TypeError):
        pass

    if status == 400:
        return {
            "code": "GMAIL_BAD_REQUEST",
            "message": "Gmail rejected the request.",
            "retryable": False,
        }

    if status == 401:
        return {
            "code": "AUTHENTICATION_ERROR",
            "message": (
                "Gmail authentication failed. " "Reauthentication may be required."
            ),
            "retryable": False,
        }

    if status == 403:

        quota_reasons = {
            "rateLimitExceeded",
            "userRateLimitExceeded",
            "quotaExceeded",
        }

        if reason in quota_reasons:
            return {
                "code": "RATE_LIMIT_EXCEEDED",
                "message": (
                    "Gmail API quota exceeded. " "Retry after an appropriate delay."
                ),
                "retryable": True,
            }

        return {
            "code": "PERMISSION_DENIED",
            "message": (
                "Gmail access denied. " "Check OAuth permissions and API access."
            ),
            "retryable": False,
        }

    if status == 404:
        return {
            "code": "RESOURCE_NOT_FOUND",
            "message": "The requested Gmail resource was not found.",
            "retryable": False,
        }

    if status == 429:
        return {
            "code": "RATE_LIMIT_EXCEEDED",
            "message": "Gmail API request limit exceeded.",
            "retryable": True,
        }

    if status is not None and status >= 500:
        return {
            "code": "GMAIL_API_ERROR",
            "message": "Gmail service is temporarily unavailable.",
            "retryable": True,
        }

    return {
        "code": "GMAIL_API_ERROR",
        "message": "Gmail API request failed.",
        "retryable": False,
    }


def _error_result(
    exc: Exception,
    tool_name: str,
) -> dict[str, Any]:

    if isinstance(exc, ValueError):

        error = {
            "code": "VALIDATION_ERROR",
            "message": str(exc),
            "retryable": False,
        }

        logger.warning(
            "Tool=%s | Error=%s | Message=%s",
            tool_name,
            error["code"],
            error["message"],
        )

    elif isinstance(exc, HttpError):

        error = _classify_http_error(exc)

        logger.error(
            "Tool=%s | Error=%s | HTTP_STATUS=%s",
            tool_name,
            error["code"],
            getattr(exc.resp, "status", None),
            exc_info=(type(exc), exc, exc.__traceback__),
        )

    elif isinstance(exc, RefreshError):

        error = {
            "code": "AUTHENTICATION_ERROR",
            "message": (
                "Gmail authentication could not be refreshed. "
                "Reauthentication may be required."
            ),
            "retryable": False,
        }

        logger.error(
            "Tool=%s | Error=%s",
            tool_name,
            error["code"],
            exc_info=(type(exc), exc, exc.__traceback__),
        )

    elif isinstance(exc, FileNotFoundError):

        error = {
            "code": "CONFIGURATION_ERROR",
            "message": "Gmail OAuth configuration is missing.",
            "retryable": False,
        }

        logger.error(
            "Tool=%s | Error=%s",
            tool_name,
            error["code"],
            exc_info=(type(exc), exc, exc.__traceback__),
        )

    elif isinstance(exc, (TransportError, TimeoutError)):

        error = {
            "code": "NETWORK_ERROR",
            "message": (
                "Unable to communicate with Gmail. " "Check the network and retry."
            ),
            "retryable": True,
        }

        logger.error(
            "Tool=%s | Error=%s",
            tool_name,
            error["code"],
            exc_info=(type(exc), exc, exc.__traceback__),
        )

    else:

        error = {
            "code": "INTERNAL_ERROR",
            "message": (
                "An unexpected error occurred while " "processing the Gmail request."
            ),
            "retryable": False,
        }

        logger.exception(
            "Tool=%s | Unexpected internal error",
            tool_name,
        )

    return {
        "ok": False,
        "error": error,
    }