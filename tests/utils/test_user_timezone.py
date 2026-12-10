from datetime import UTC
from zoneinfo import ZoneInfo

import pytest

from utils import user_timezone


def test_default_timezone_is_utc():
    assert user_timezone.get_user_timezone() == UTC
    assert user_timezone.get_user_timezone_name() == "UTC"


@pytest.mark.parametrize(
    "timezone_name",
    [
        "Asia/Kolkata",
        "Europe/Berlin",
        "America/New_York",
        "UTC",
    ],
)
def test_set_user_timezone_accepts_valid_zone(timezone_name):
    token = user_timezone.set_user_timezone(timezone_name)

    try:
        assert isinstance(
            user_timezone.get_user_timezone(),
            ZoneInfo,
        )

        assert (
            user_timezone.get_user_timezone_name()
            == timezone_name
        )

    finally:
        user_timezone.reset_user_timezone(token)


@pytest.mark.parametrize(
    "timezone_name",
    [
        "",
        "Invalid/Timezone",
        "Not_A_Real_Timezone",
    ],
)
def test_set_user_timezone_falls_back_to_utc(timezone_name):
    token = user_timezone.set_user_timezone(timezone_name)

    try:
        assert user_timezone.get_user_timezone_name() == "UTC"

    finally:
        user_timezone.reset_user_timezone(token)


def test_timezone_context_is_restored():
    original = user_timezone.get_user_timezone_name()

    token = user_timezone.set_user_timezone("Asia/Kolkata")

    assert user_timezone.get_user_timezone_name() == "Asia/Kolkata"

    user_timezone.reset_user_timezone(token)

    assert user_timezone.get_user_timezone_name() == original


def test_get_client_timezone_name_reads_header(mocker):
    request = mocker.MagicMock()

    request.headers.get.return_value = "Asia/Kolkata"

    mocker.patch(
        "utils.user_timezone.get_http_request",
        return_value=request,
    )

    result = user_timezone.get_client_timezone_name()

    assert result == "Asia/Kolkata"

    request.headers.get.assert_called_once_with("X-Timezone")


@pytest.mark.parametrize(
    "header_value",
    [
        None,
        "",
        "Invalid/Timezone",
        "   ",
    ],
)
def test_get_client_timezone_name_falls_back_to_utc(
    mocker,
    header_value,
):
    request = mocker.MagicMock()

    request.headers.get.return_value = header_value

    mocker.patch(
        "utils.user_timezone.get_http_request",
        return_value=request,
    )

    assert user_timezone.get_client_timezone_name() == "UTC"


def test_get_client_timezone_name_handles_missing_http_context(mocker):
    mocker.patch(
        "utils.user_timezone.get_http_request",
        side_effect=RuntimeError("No request"),
    )

    assert user_timezone.get_client_timezone_name() == "UTC"


def test_request_timezone_is_context_local():
    from contextvars import copy_context

    token = user_timezone.set_user_timezone("Asia/Kolkata")

    try:
        context = copy_context()

        assert context.run(
            user_timezone.get_user_timezone_name
        ) == "Asia/Kolkata"

        assert user_timezone.get_user_timezone_name() == "Asia/Kolkata"

    finally:
        user_timezone.reset_user_timezone(token)


def test_timezone_name_for_utc_is_utc():
    token = user_timezone.set_user_timezone("UTC")

    try:
        assert user_timezone.get_user_timezone_name() == "UTC"

    finally:
        user_timezone.reset_user_timezone(token)