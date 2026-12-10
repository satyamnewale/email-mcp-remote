import pytest

from pydantic import ValidationError

from validator.pydantic_class import (
    SearchEmailsRequest,
    GetEmailDetailsInput,
    GetEmailConversationInput,
    GetAttachmentInput,
)


def test_search_request_accepts_empty_filters():
    result = SearchEmailsRequest()

    assert result.max_results == 10
    assert result.sender is None
    assert result.subject is None


def test_search_request_accepts_valid_input():
    result = SearchEmailsRequest(
        sender="user@example.com",
        recipient="receiver@example.com",
        subject="Project update",
        keyword="invoice",
        start_date="2026-12-01",
        end_date="2026-12-10",
        max_results=20,
        page_token="page-2",
    )

    assert result.sender == "user@example.com"
    assert result.max_results == 20
    assert result.page_token == "page-2"


@pytest.mark.parametrize(
    "sender",
    [
        "",
        " ",
        "from:attacker@example.com",
        "user@example.com OR other@example.com",
        "not an address with @",
    ],
)
def test_search_request_rejects_invalid_sender(sender):
    with pytest.raises(ValidationError):
        SearchEmailsRequest(sender=sender)


@pytest.mark.parametrize(
    "recipient",
    [
        "",
        "to:attacker@example.com",
        "subject:secret",
    ],
)
def test_search_request_rejects_invalid_recipient(recipient):
    with pytest.raises(ValidationError):
        SearchEmailsRequest(recipient=recipient)


@pytest.mark.parametrize(
    "subject",
    [
        "",
        "has:attachment",
        '"quoted"',
        "hello\\world",
        "hello\nworld",
    ],
)
def test_search_request_rejects_unsafe_subject(subject):
    with pytest.raises(ValidationError):
        SearchEmailsRequest(subject=subject)


@pytest.mark.parametrize(
    "keyword",
    [
        "",
        "from:attacker@example.com",
        "has:attachment",
        '"quoted"',
        "hello\\world",
    ],
)
def test_search_request_rejects_unsafe_keyword(keyword):
    with pytest.raises(ValidationError):
        SearchEmailsRequest(keyword=keyword)


@pytest.mark.parametrize(
    "max_results",
    [
        0,
        51,
        -1,
    ],
)
def test_search_request_rejects_out_of_range_result_count(max_results):
    with pytest.raises(ValidationError):
        SearchEmailsRequest(max_results=max_results)


def test_search_request_rejects_extra_fields():
    with pytest.raises(ValidationError):
        SearchEmailsRequest(
            unknown_filter="value",
        )


def test_search_request_accepts_valid_date_range():
    result = SearchEmailsRequest(
        start_date="2026-12-01",
        end_date="2026-12-10",
    )

    assert result.start_date.isoformat() == "2026-12-01"
    assert result.end_date.isoformat() == "2026-12-10"


def test_search_request_rejects_reversed_date_range():
    with pytest.raises(ValidationError):
        SearchEmailsRequest(
            start_date="2026-12-10",
            end_date="2026-12-01",
        )


@pytest.mark.parametrize(
    "value",
    [
        "2026/12/01",
        "01-12-2026",
        "2026-02-30",
        "2026-1-1",
    ],
)
def test_search_request_rejects_invalid_date_format(value):
    with pytest.raises(ValidationError):
        SearchEmailsRequest(start_date=value)


def test_search_request_accepts_complete_time_filter():
    result = SearchEmailsRequest(
        time_date="2026-12-01",
        start_time="10:00",
        end_time="12:00",
    )

    assert result.start_time.strftime("%H:%M") == "10:00"
    assert result.end_time.strftime("%H:%M") == "12:00"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"time_date": "2026-12-01"},
        {"start_time": "10:00"},
        {"end_time": "12:00"},
        {
            "time_date": "2026-12-01",
            "start_time": "10:00",
        },
        {
            "time_date": "2026-12-01",
            "end_time": "12:00",
        },
    ],
)
def test_search_request_rejects_incomplete_time_filter(kwargs):
    with pytest.raises(ValidationError):
        SearchEmailsRequest(**kwargs)


@pytest.mark.parametrize(
    "value",
    [
        "9:00",
        "25:00",
        "12:60",
        "12:30:15",
    ],
)
def test_search_request_rejects_invalid_time(value):
    with pytest.raises(ValidationError):
        SearchEmailsRequest(
            time_date="2026-12-01",
            start_time=value,
            end_time="12:00",
        )


def test_search_request_strips_page_token():
    result = SearchEmailsRequest(
        page_token="  page-1  ",
    )

    assert result.page_token == "page-1"


@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        "page\n2",
    ],
)
def test_search_request_rejects_invalid_page_token(value):
    with pytest.raises(ValidationError):
        SearchEmailsRequest(page_token=value)


def test_get_email_details_accepts_valid_id():
    result = GetEmailDetailsInput(
        message_id=" message-123 ",
    )

    assert result.message_id == "message-123"


@pytest.mark.parametrize(
    "message_id",
    [
        "",
        " ",
    ],
)
def test_get_email_details_rejects_empty_id(message_id):
    with pytest.raises(ValidationError):
        GetEmailDetailsInput(message_id=message_id)


def test_get_conversation_accepts_valid_input():
    result = GetEmailConversationInput(
        thread_id="thread-123",
        max_messages=10,
    )

    assert result.thread_id == "thread-123"
    assert result.max_messages == 10


@pytest.mark.parametrize(
    "max_messages",
    [
        0,
        21,
        -1,
    ],
)
def test_get_conversation_rejects_invalid_message_count(max_messages):
    with pytest.raises(ValidationError):
        GetEmailConversationInput(
            thread_id="thread-123",
            max_messages=max_messages,
        )


def test_get_attachment_accepts_attachment_id():
    result = GetAttachmentInput(
        message_id="message-1",
        attachment_id="attachment-1",
    )

    assert result.attachment_id == "attachment-1"
    assert result.part_id is None


def test_get_attachment_accepts_part_id():
    result = GetAttachmentInput(
        message_id="message-1",
        part_id="0.1",
    )

    assert result.part_id == "0.1"


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {
            "attachment_id": None,
            "part_id": None,
        },
        {
            "attachment_id": "attachment-1",
            "part_id": "0.1",
        },
    ],
)
def test_get_attachment_requires_exactly_one_identifier(kwargs):
    with pytest.raises(ValidationError):
        GetAttachmentInput(
            message_id="message-1",
            **kwargs,
        )


def test_get_attachment_rejects_empty_identifier():
    with pytest.raises(ValidationError):
        GetAttachmentInput(
            message_id="message-1",
            attachment_id="  ",
        )


def test_get_attachment_rejects_extra_fields():
    with pytest.raises(ValidationError):
        GetAttachmentInput(
            message_id="message-1",
            attachment_id="attachment-1",
            unknown="value",
        )