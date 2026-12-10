import pytest

from services import email_parser


def test_get_headers_extracts_common_headers(sample_headers):
    result = email_parser.get_headers(sample_headers)

    assert result["from"] == "sender@example.com"
    assert result["to"] == "receiver@example.com"
    assert result["subject"] == "Test Subject"
    assert result["date"] is not None
    assert result["message_id_header"] == "<message@example.com>"


def test_get_headers_is_case_insensitive():
    result = email_parser.get_headers(
        {
            "headers": [
                {"name": "FROM", "value": "sender@example.com"},
                {"name": "SUBJECT", "value": "Hello"},
            ]
        }
    )

    assert result["from"] == "sender@example.com"
    assert result["subject"] == "Hello"


def test_get_headers_handles_missing_headers():
    result = email_parser.get_headers({})

    assert result == {
        "from": None,
        "to": None,
        "cc": None,
        "bcc": None,
        "subject": None,
        "date": None,
        "reply_to": None,
        "message_id_header": None,
    }


def test_decode_part_data_bounded(encode_base64url):
    encoded = encode_base64url("hello world")

    result, truncated = email_parser._decode_part_data_bounded(
        encoded,
        20,
    )

    assert result == "hello world"
    assert truncated is False


def test_decode_part_data_bounded_truncates(encode_base64url):
    encoded = encode_base64url("A" * 100)

    result, truncated = email_parser._decode_part_data_bounded(
        encoded,
        10,
    )

    assert len(result.encode("utf-8")) <= 10
    assert truncated is True


def test_decode_part_data_bounded_rejects_invalid_base64():
    result, truncated = email_parser._decode_part_data_bounded(
        "%%%invalid%%%",
        100,
    )

    assert result == ""
    assert truncated is True


def test_decode_part_data_bounded_handles_non_string():
    result, truncated = email_parser._decode_part_data_bounded(
        b"not a string",
        100,
    )

    assert result == ""
    assert truncated is True


def test_decode_part_data_bounded_zero_limit():
    result, truncated = email_parser._decode_part_data_bounded(
        "aGVsbG8=",
        0,
    )

    assert result == ""
    assert truncated is True


def test_html_to_text_removes_html_markup():
    result = email_parser._html_to_text(
        "<html><body><h1>Hello</h1><p>World</p></body></html>"
    )

    assert "Hello" in result
    assert "World" in result
    assert "<h1>" not in result


def test_html_to_text_ignores_script_and_style():
    result = email_parser._html_to_text(
        """
        <html>
            <head><style>secret style</style></head>
            <body>
                <script>malicious()</script>
                <p>Visible content</p>
            </body>
        </html>
        """
    )

    assert "Visible content" in result
    assert "malicious()" not in result
    assert "secret style" not in result


def test_extract_email_body_prefers_plain_text(
    encode_base64url,
):
    payload = {
        "mimeType": "multipart/alternative",
        "parts": [
            {
                "mimeType": "text/plain",
                "body": {
                    "data": encode_base64url("Plain text")
                },
            },
            {
                "mimeType": "text/html",
                "body": {
                    "data": encode_base64url("<p>HTML text</p>")
                },
            },
        ],
    }

    result = email_parser.extract_email_body(payload)

    assert result == "Plain text"


def test_extract_email_body_uses_html_fallback(
    encode_base64url,
):
    payload = {
        "mimeType": "text/html",
        "body": {
            "data": encode_base64url(
                "<html><body><p>Hello HTML</p></body></html>"
            )
        },
    }

    result = email_parser.extract_email_body(payload)

    assert "Hello HTML" in result


def test_extract_email_body_excludes_attachments(
    encode_base64url,
):
    payload = {
        "mimeType": "multipart/mixed",
        "parts": [
            {
                "mimeType": "text/plain",
                "body": {
                    "data": encode_base64url("Visible body")
                },
            },
            {
                "filename": "secret.txt",
                "mimeType": "text/plain",
                "body": {
                    "data": encode_base64url("Attachment text")
                },
            },
        ],
    }

    result = email_parser.extract_email_body(payload)

    assert result == "Visible body"
    assert "Attachment text" not in result


def test_extract_email_body_rejects_negative_limit():
    with pytest.raises(ValueError):
        email_parser.extract_email_body(
            {},
            max_bytes=-1,
        )


def test_extract_email_body_zero_limit(
    encode_base64url,
):
    payload = {
        "mimeType": "text/plain",
        "body": {
            "data": encode_base64url("Hello")
        },
    }

    result, truncated = email_parser.extract_email_body_with_info(
        payload,
        max_bytes=0,
    )

    assert result == ""
    assert truncated is True


def test_normalize_mime_type_preserves_valid_type():
    assert (
        email_parser.normalize_mime_type(
            "application/pdf",
            "report.pdf",
        )
        == "application/pdf"
    )


def test_normalize_mime_type_infers_from_filename():
    assert (
        email_parser.normalize_mime_type(
            "application/octet-stream",
            "report.pdf",
        )
        == "application/pdf"
    )


def test_normalize_mime_type_unknown_extension():
    assert (
        email_parser.normalize_mime_type(
            None,
            "unknown.extension-does-not-exist",
        )
        == "application/octet-stream"
    )


def test_attachments_extracts_nested_attachment():
    payload = {
        "mimeType": "multipart/mixed",
        "parts": [
            {
                "mimeType": "application/pdf",
                "filename": "report.pdf",
                "partId": "1",
                "body": {
                    "attachmentId": "attachment-1",
                    "size": 1024,
                },
            }
        ],
    }

    result = email_parser.attachments(payload)

    assert len(result) == 1
    assert result[0]["filename"] == "report.pdf"
    assert result[0]["attachment_id"] == "attachment-1"
    assert result[0]["size_bytes"] == 1024


def test_attachments_infers_mime_type():
    payload = {
        "filename": "report.pdf",
        "mimeType": "application/octet-stream",
        "body": {
            "attachmentId": "attachment-1",
        },
    }

    result = email_parser.attachments(payload)

    assert result[0]["mime_type"] == "application/pdf"


def test_find_attachment_part_by_attachment_id():
    payload = {
        "filename": "report.pdf",
        "mimeType": "application/pdf",
        "partId": "0.1",
        "body": {
            "attachmentId": "attachment-1",
            "size": 50,
        },
    }

    result = email_parser.find_attachment_part(
        payload,
        attachment_id="attachment-1",
    )

    assert result is not None
    assert result["filename"] == "report.pdf"


def test_find_attachment_part_by_part_id():
    payload = {
        "filename": "report.pdf",
        "mimeType": "application/pdf",
        "partId": "0.1",
        "body": {
            "data": "inline-data",
        },
    }

    result = email_parser.find_attachment_part(
        payload,
        part_id="0.1",
    )

    assert result is not None
    assert result["part_id"] == "0.1"
    assert result["data"] == "inline-data"


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"attachment_id": "id", "part_id": "part"},
    ],
)
def test_find_attachment_part_requires_exactly_one_identifier(kwargs):
    with pytest.raises(ValueError):
        email_parser.find_attachment_part(
            {},
            **kwargs,
        )


def test_find_attachment_part_returns_none_when_missing():
    result = email_parser.find_attachment_part(
        {},
        attachment_id="not-found",
    )

    assert result is None


def test_parse_message_returns_expected_structure(sample_message):
    result = email_parser.parse_message(sample_message)

    assert result["message_id"] == "message-123"
    assert result["thread_id"] == "thread-123"
    assert result["from"] == "sender@example.com"
    assert result["subject"] == "Test Subject"
    assert result["body"] == "Hello from the test email."
    assert result["content_is_untrusted"] is True
    assert result["body_truncated"] is False


def test_parse_message_handles_missing_internal_date(sample_message):
    sample_message.pop("internalDate")

    result = email_parser.parse_message(sample_message)

    assert result["received_at"] is None


def test_parse_message_enforces_body_limit(
    sample_message,
):
    result = email_parser.parse_message(
        sample_message,
        max_body_bytes=5,
    )

    assert result["body_bytes"] <= 5
    assert result["body_truncated"] is True


def test_parse_thread_preserves_chronological_order(encode_base64url):
    messages = []

    for index in range(3):
        messages.append(
            {
                "id": f"message-{index}",
                "threadId": "thread-1",
                "internalDate": str(1796128800000 + index * 1000),
                "payload": {
                    "mimeType": "text/plain",
                    "body": {
                        "data": encode_base64url(f"Message {index}")
                    },
                },
            }
        )

    result = email_parser.parse_thread(
        {
            "id": "thread-1",
            "messages": messages,
        }
    )

    assert [
        message["message_id"]
        for message in result["messages"]
    ] == [
        "message-0",
        "message-1",
        "message-2",
    ]


def test_parse_thread_limits_number_of_messages(encode_base64url):
    messages = [
        {
            "id": str(index),
            "threadId": "thread-1",
            "payload": {
                "mimeType": "text/plain",
                "body": {
                    "data": encode_base64url(f"Message {index}")
                },
            },
        }
        for index in range(5)
    ]

    result = email_parser.parse_thread(
        {
            "id": "thread-1",
            "messages": messages,
        },
        max_messages=2,
    )

    assert result["message_count"] == 5
    assert result["returned_count"] == 2
    assert result["truncated"] is True


@pytest.mark.parametrize(
    "max_messages",
    [
        0,
        21,
        -1,
    ],
)
def test_parse_thread_rejects_invalid_message_limit(max_messages):
    with pytest.raises(ValueError):
        email_parser.parse_thread(
            {"messages": []},
            max_messages=max_messages,
        )


def test_parse_thread_rejects_negative_body_limit():
    with pytest.raises(ValueError):
        email_parser.parse_thread(
            {"messages": []},
            max_total_body_bytes=-1,
        )