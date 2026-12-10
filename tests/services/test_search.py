from datetime import UTC, datetime

import pytest

from services import search


def test_build_search_query_empty():
    assert search.build_search_query() == ""


def test_build_search_query_sender_email():
    result = search.build_search_query(
        sender="user@example.com",
    )

    assert result == "from:user@example.com"


def test_build_search_query_sender_display_name():
    result = search.build_search_query(
        sender="John Smith",
    )

    assert result == 'from:"John Smith"'


def test_build_search_query_recipient():
    result = search.build_search_query(
        recipient="receiver@example.com",
    )

    assert result == "to:receiver@example.com"


def test_build_search_query_subject():
    result = search.build_search_query(
        subject="Project update",
    )

    assert result == 'subject:"Project update"'


def test_build_search_query_keyword():
    result = search.build_search_query(
        keyword="invoice",
    )

    assert result == '"invoice"'


def test_build_search_query_keyword_or():
    result = search.build_search_query(
        keyword="invoice OR payment OR receipt",
    )

    assert result == '{ "invoice" "payment" "receipt" }'


def test_build_search_query_all_filters():
    result = search.build_search_query(
        sender="user@example.com",
        recipient="receiver@example.com",
        subject="Project",
        keyword="invoice",
        has_attachment=True,
        is_unread=True,
    )

    assert result == (
        'from:user@example.com '
        'to:receiver@example.com '
        'subject:"Project" '
        '"invoice" '
        'has:attachment '
        'is:unread'
    )


@pytest.mark.parametrize(
    "value",
    [
        "from:attacker@example.com",
        "has:attachment",
        "subject:secret",
        "is:unread",
    ],
)
def test_build_search_query_rejects_injected_sender(value):
    with pytest.raises(ValueError):
        search.build_search_query(sender=value)


@pytest.mark.parametrize(
    "value",
    [
        "has:attachment",
        "from:user@example.com",
        '"quoted text"',
        "invalid\\phrase",
        "hello\nworld",
    ],
)
def test_build_search_query_rejects_unsafe_keyword(value):
    with pytest.raises(ValueError):
        search.build_search_query(keyword=value)


def test_build_search_query_rejects_more_than_five_or_terms():
    with pytest.raises(ValueError):
        search.build_search_query(
            keyword="one OR two OR three OR four OR five OR six"
        )


def test_build_search_query_rejects_empty_sender():
    with pytest.raises(ValueError):
        search.build_search_query(sender="   ")


def test_build_search_query_false_attachment_and_read_filters():
    result = search.build_search_query(
        has_attachment=False,
        is_unread=False,
    )

    assert result == "-has:attachment is:read"


def test_build_date_query_start_and_end(monkeypatch):
    from zoneinfo import ZoneInfo

    from utils.user_timezone import (
        set_user_timezone,
        reset_user_timezone,
    )

    timezone_token = set_user_timezone("UTC")

    try:
        result = search.build_date_query(
            start_date="2026-12-01",
            end_date="2026-12-02",
        )

        assert result.startswith("after:")
        assert "before:" in result

    finally:
        reset_user_timezone(timezone_token)


def test_build_date_query_start_only():
    result = search.build_date_query(
        start_date="2026-12-01",
    )

    assert result.startswith("after:")


def test_build_date_query_end_only():
    result = search.build_date_query(
        end_date="2026-12-01",
    )

    assert result.startswith("before:")


def test_build_time_query_normal_range():
    from utils.user_timezone import set_user_timezone, reset_user_timezone

    token = set_user_timezone("UTC")

    try:
        result = search.build_time_query(
            "2026-12-01",
            "10:00",
            "12:00",
        )

        start, end = result.split()

        assert start.startswith("after:")
        assert end.startswith("before:")

    finally:
        reset_user_timezone(token)


def test_build_time_query_crosses_midnight():
    from utils.user_timezone import set_user_timezone, reset_user_timezone

    token = set_user_timezone("UTC")

    try:
        result = search.build_time_query(
            "2026-12-01",
            "23:00",
            "01:00",
        )

        start_value = int(result.split()[0].split(":")[1])
        end_value = int(result.split()[1].split(":")[1])

        assert end_value - start_value == 2 * 60 * 60 + 1

    finally:
        reset_user_timezone(token)


@pytest.mark.asyncio
async def test_search_emails_builds_request(
    mock_service,
    mock_http_response,
):
    mock_service.get.return_value = mock_http_response(
        {
            "messages": [{"id": "1"}],
            "nextPageToken": "next",
            "resultSizeEstimate": 5,
        }
    )

    result = await search.search_emails(
        service=mock_service,
        sender="user@example.com",
        subject="Meeting",
        max_results=10,
    )

    assert result["messages"] == [{"id": "1"}]
    assert result["next_page_token"] == "next"
    assert result["result_size_estimate"] == 5
    assert "from:user@example.com" in result["query"]
    assert 'subject:"Meeting"' in result["query"]

    mock_service.get.assert_awaited_once()


@pytest.mark.parametrize(
    "max_results",
    [
        True,
        False,
        "10",
        1.5,
    ],
)
@pytest.mark.asyncio
async def test_search_emails_rejects_non_integer_limit(
    mock_service,
    max_results,
):
    with pytest.raises(ValueError):
        await search.search_emails(
            service=mock_service,
            max_results=max_results,
        )


@pytest.mark.asyncio
async def test_search_emails_clamps_max_results(
    mock_service,
    mock_http_response,
):
    mock_service.get.return_value = mock_http_response({})

    await search.search_emails(
        service=mock_service,
        max_results=1000,
    )

    kwargs = mock_service.get.call_args.kwargs

    assert kwargs["params"]["maxResults"] == 500


@pytest.mark.asyncio
async def test_search_emails_trims_page_token(
    mock_service,
    mock_http_response,
):
    mock_service.get.return_value = mock_http_response({})

    await search.search_emails(
        service=mock_service,
        page_token="  page-2  ",
    )

    assert mock_service.get.call_args.kwargs["params"]["pageToken"] == "page-2"


@pytest.mark.asyncio
async def test_search_emails_rejects_blank_page_token(mock_service):
    with pytest.raises(ValueError):
        await search.search_emails(
            service=mock_service,
            page_token="   ",
        )


@pytest.mark.asyncio
async def test_search_emails_returns_timezone(mock_service, mock_http_response):
    mock_service.get.return_value = mock_http_response({})

    result = await search.search_emails(mock_service)

    assert result["timezone"] == "UTC"