
import base64

import pytest

from services import attachment_service


def encode(data: bytes) -> str:
    return (
        base64.urlsafe_b64encode(data)
        .decode("ascii")
        .rstrip("=")
    )


def test_decode_valid_data():
    result = attachment_service.decode_attachment_data(
        encode(b"Hello world")
    )

    assert result == b"Hello world"


def test_decode_rejects_empty_data():
    with pytest.raises(ValueError):
        attachment_service.decode_attachment_data("")


def test_decode_rejects_invalid_base64():
    with pytest.raises(ValueError):
        attachment_service.decode_attachment_data("%%%%%")


def test_decode_rejects_non_ascii():
    with pytest.raises(ValueError):
        attachment_service.decode_attachment_data("üñîçødé")


def test_decode_rejects_oversized_encoded_data():
    with pytest.raises(ValueError):
        attachment_service.decode_attachment_data(
            encode(b"123456789"),
            max_bytes=5,
        )


def test_decode_rejects_non_positive_limit():
    with pytest.raises(ValueError):
        attachment_service.decode_attachment_data(
            encode(b"hello"),
            max_bytes=0,
        )


def test_safe_filename_removes_directory_traversal():
    result = attachment_service.safe_filename(
        "../../etc/passwd"
    )

    assert result == "passwd"


def test_safe_filename_handles_windows_paths():
    result = attachment_service.safe_filename(
        r"C:\Users\test\report.pdf"
    )

    assert result == "report.pdf"


def test_safe_filename_replaces_unsafe_characters():
    result = attachment_service.safe_filename(
        "report:final?.pdf"
    )

    assert ":" not in result
    assert "?" not in result


def test_safe_filename_handles_missing_name():
    assert (
        attachment_service.safe_filename(None)
        == "attachment"
    )


@pytest.mark.asyncio
async def test_get_attachment_with_inline_data():
    content = b"Hello world!"

    attachment = {
        "filename": "report.txt",
        "mime_type": "text/plain",
        "size_bytes": len(content),
        "attachment_id": "attachment-1",
        "part_id": "0.1",
        "data": encode(content),
    }

    result = await attachment_service.get_attachment(
        service=None,
        message_id="message-1",
        attachment=attachment,
    )

    assert result["data"] == content
    assert result["filename"] == "report.txt"
    assert result["mime_type"] == "text/plain"
    assert result["size_bytes"] == len(content)
    assert result["message_id"] == "message-1"


@pytest.mark.asyncio
async def test_get_attachment_fetches_remote_data(mocker):
    content = b"Remote content"

    fetch_attachment = mocker.patch(
        "services.attachment_service.get_attachment_data",
        new_callable=mocker.AsyncMock,
        return_value={"data": encode(content)},
    )

    attachment = {
        "filename": "remote.txt",
        "mime_type": "text/plain",
        "size_bytes": len(content),
        "attachment_id": "attachment-1",
    }

    service = object()

    result = await attachment_service.get_attachment(
        service=service,
        message_id="message-1",
        attachment=attachment,
    )

    fetch_attachment.assert_awaited_once_with(
        service,
        "message-1",
        "attachment-1",
    )

    assert result["data"] == content


@pytest.mark.asyncio
async def test_get_attachment_rejects_missing_message_id():
    with pytest.raises(ValueError):
        await attachment_service.get_attachment(
            service=None,
            message_id=None,
            attachment={"filename": "a.txt", "data": "YQ"},
        )


@pytest.mark.asyncio
async def test_get_attachment_rejects_invalid_attachment():
    with pytest.raises(TypeError):
        await attachment_service.get_attachment(
            service=None,
            message_id="message-1",
            attachment="invalid",
        )


@pytest.mark.asyncio
async def test_get_attachment_rejects_missing_content():
    with pytest.raises(ValueError):
        await attachment_service.get_attachment(
            service=None,
            message_id="message-1",
            attachment={
                "filename": "empty.txt",
                "size_bytes": 0,
            },
        )


@pytest.mark.asyncio
async def test_get_attachment_rejects_reported_oversized_file():
    with pytest.raises(ValueError):
        await attachment_service.get_attachment(
            service=None,
            message_id="message-1",
            attachment={
                "filename": "large.txt",
                "size_bytes": 100,
                "data": encode(b"a"),
            },
            max_bytes=10,
        )


@pytest.mark.asyncio
async def test_get_attachment_rejects_reported_size_mismatch():
    with pytest.raises(ValueError):
        await attachment_service.get_attachment(
            service=None,
            message_id="message-1",
            attachment={
                "filename": "report.txt",
                "size_bytes": 100,
                "data": encode(b"actual"),
            },
        )


@pytest.mark.asyncio
async def test_get_attachment_rejects_decoded_oversized_file():
    with pytest.raises(ValueError):
        await attachment_service.get_attachment(
            service=None,
            message_id="message-1",
            attachment={
                "filename": "large.txt",
                "size_bytes": 0,
                "data": encode(b"This content is too large"),
            },
            max_bytes=5,
        )
