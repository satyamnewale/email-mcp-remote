import pytest

from httpx import (
    HTTPStatusError,
    Request,
    Response,
    TimeoutException,
    ConnectError,
)

from errors.error_handler import (
    _classify_http_error,
    _error_result,
)


def make_http_error(status_code, payload=None):
    request = Request(
        "GET",
        "https://gmail.googleapis.com/gmail/v1/test",
    )

    response = Response(
        status_code,
        json=payload or {},
        request=request,
    )

    return HTTPStatusError(
        "HTTP error",
        request=request,
        response=response,
    )


@pytest.mark.parametrize(
    "status_code, expected_code, retryable",
    [
        (400, "GMAIL_BAD_REQUEST", False),
        (401, "AUTHENTICATION_ERROR", False),
        (403, "PERMISSION_DENIED", False),
        (404, "RESOURCE_NOT_FOUND", False),
        (429, "RATE_LIMIT_EXCEEDED", True),
        (500, "GMAIL_API_ERROR", True),
        (503, "GMAIL_API_ERROR", True),
    ],
)
def test_classify_http_status(
    status_code,
    expected_code,
    retryable,
):
    result = _classify_http_error(
        make_http_error(status_code)
    )

    assert result["code"] == expected_code
    assert result["retryable"] is retryable


@pytest.mark.parametrize(
    "reason",
    [
        "rateLimitExceeded",
        "userRateLimitExceeded",
        "quotaExceeded",
    ],
)
def test_classify_quota_error_as_retryable(reason):
    result = _classify_http_error(
        make_http_error(
            403,
            {
                "error": {
                    "errors": [
                        {"reason": reason}
                    ]
                }
            },
        )
    )

    assert result["code"] == "RATE_LIMIT_EXCEEDED"
    assert result["retryable"] is True


def test_error_result_for_validation_error():
    result = _error_result(
        ValueError("Invalid input"),
        tool_name="search_emails",
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert result["error"]["message"] == "Invalid input"
    assert result["error"]["retryable"] is False


def test_error_result_for_permission_error():
    result = _error_result(
        PermissionError("Authorization required"),
        tool_name="get_email_details",
    )

    assert result["error"]["code"] == "AUTHENTICATION_ERROR"
    assert result["error"]["retryable"] is False


def test_error_result_for_http_error():
    result = _error_result(
        make_http_error(404),
        tool_name="get_email_details",
    )

    assert result["error"]["code"] == "RESOURCE_NOT_FOUND"


def test_error_result_for_timeout():
    request = Request(
        "GET",
        "https://gmail.googleapis.com",
    )

    result = _error_result(
        TimeoutException("Timed out", request=request),
        tool_name="search_emails",
    )

    assert result["error"]["code"] == "NETWORK_TIMEOUT"
    assert result["error"]["retryable"] is True


def test_error_result_for_network_error():
    request = Request(
        "GET",
        "https://gmail.googleapis.com",
    )

    result = _error_result(
        ConnectError("Connection failed", request=request),
        tool_name="search_emails",
    )

    assert result["error"]["code"] == "NETWORK_ERROR"
    assert result["error"]["retryable"] is True


def test_error_result_for_unexpected_exception():
    result = _error_result(
        RuntimeError("Internal details should not leak"),
        tool_name="search_emails",
    )

    assert result["ok"] is False
    assert result["error"]["code"] == "INTERNAL_ERROR"
    assert (
        result["error"]["message"]
        == "An unexpected error occurred while processing the Gmail request."
    )
    assert "Internal details" not in result["error"]["message"]