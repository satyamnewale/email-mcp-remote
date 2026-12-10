import base64

import pytest

from pathlib import Path

from services import attachment_service


def test_decode_attachment_data_valid():
    encoded = base64.urlsafe_b64encode(
        b"Hello world"
    ).decode("ascii").rstrip("=")

    result = attachment_service._decode_attachment_data(encoded)

    assert result == b"Hello world"


def test_decode_attachment_data_rejects_empty():
    with pytest.raises(ValueError):
        attachment_service._decode_attachment_data("")


def test_decode_attachment_data_rejects_invalid_base64():
    with pytest.raises(ValueError):
        attachment_service._decode_attachment_data("%%%%%")


def test_decode_attachment_data_rejects_non_ascii():
    with pytest.raises(ValueError):
        attachment_service._decode_attachment_data("üñîçødé")


def test_safe_filename_removes_directory_traversal():
    result = attachment_service._safe_filename(
        "../../etc/passwd"
    )

    assert result == "passwd"
    assert "/" not in result
    assert "\\" not in result


def test_safe_filename_handles_windows_paths():
    result = attachment_service._safe_filename(
        r"C:\Users\test\report.pdf"
    )

    assert result == "report.pdf"


def test_safe_filename_replaces_unsafe_characters():
    result = attachment_service._safe_filename(
        "report:final?.pdf"
    )

    assert ":" not in result
    assert "?" not in result


def test_safe_filename_uses_default_when_missing():
    assert (
        attachment_service._safe_filename(None)
        == "attachment"
    )


def test_safe_filename_handles_empty_after_cleanup():
    assert (
        attachment_service._safe_filename("...")
        == "attachment"
    )


def test_write_unique_file_does_not_overwrite(tmp_path):
    directory = Path(tmp_path)

    first = attachment_service._write_unique_file(
        directory,
        "report.txt",
        b"first",
    )

    second = attachment_service._write_unique_file(
        directory,
        "report.txt",
        b"second",
    )

    assert first.name == "report.txt"
    assert second.name == "report_1.txt"

    assert first.read_bytes() == b"first"
    assert second.read_bytes() == b"second"


def test_save_attachment_creates_directory(tmp_path):
    output_dir = tmp_path / "nested" / "downloads"

    result = attachment_service._save_attachment(
        str(output_dir),
        "report.txt",
        b"content",
    )

    assert result.exists()
    assert result.read_bytes() == b"content"


@pytest.mark.asyncio
async def test_download_attachment_saves_inline_data(
    tmp_path,
):
    encoded = base64.urlsafe_b64encode(
        b"Hello world!"
    ).decode("ascii").rstrip("=")

    attachment = {
        "filename": "report.txt",
        "mime_type": "text/plain",
        "size_bytes": 12,
        "attachment_id": "attachment-1",
        "part_id": "0.1",
        "data": encoded,
    }

    result = await attachment_service.download_attachment(
        service=None,
        message_id="message-1",
        attachment=attachment,
        output_dir=str(tmp_path),
    )

    file_path = Path(result["path"])

    assert file_path.exists()
    assert file_path.read_bytes() == b"Hello world!"
    assert result["saved"] is True
    assert result["size_bytes"] == 12
    assert result["filename"] == "report.txt"


@pytest.mark.asyncio
async def test_download_attachment_fetches_remote_data(
    tmp_path,
    mocker,
):
    encoded = base64.urlsafe_b64encode(
        b"Remote content"
    ).decode("ascii").rstrip("=")

    fetch_attachment = mocker.patch(
        "services.attachment_service.get_attachment_data",
        new_callable=mocker.AsyncMock,
        return_value={"data": encoded},
    )

    attachment = {
        "filename": "remote.txt",
        "mime_type": "text/plain",
        "size_bytes": 14,
        "attachment_id": "attachment-1",
    }

    service = object()

    result = await attachment_service.download_attachment(
        service=service,
        message_id="message-1",
        attachment=attachment,
        output_dir=str(tmp_path),
    )

    fetch_attachment.assert_awaited_once_with(
        service,
        "message-1",
        "attachment-1",
    )

    assert Path(result["path"]).read_bytes() == b"Remote content"


@pytest.mark.asyncio
async def test_download_attachment_rejects_missing_message_id():
    with pytest.raises(ValueError):
        await attachment_service.download_attachment(
            service=None,
            message_id=None,
            attachment={"filename": "a.txt", "data": "YQ"},
        )


@pytest.mark.asyncio
async def test_download_attachment_rejects_non_dict_attachment():
    with pytest.raises(TypeError):
        await attachment_service.download_attachment(
            service=None,
            message_id="message-1",
            attachment="not-a-dictionary",
        )


@pytest.mark.asyncio
async def test_download_attachment_rejects_non_positive_size_limit():
    with pytest.raises(ValueError):
        await attachment_service.download_attachment(
            service=None,
            message_id="message-1",
            attachment={"filename": "a.txt", "data": "YQ"},
            max_bytes=0,
        )


@pytest.mark.asyncio
async def test_download_attachment_rejects_reported_oversized_file():
    with pytest.raises(ValueError):
        await attachment_service.download_attachment(
            service=None,
            message_id="message-1",
            attachment={
                "filename": "large.txt",
                "size_bytes": 100,
                "data": "YQ",
            },
            max_bytes=10,
        )


@pytest.mark.asyncio
async def test_download_attachment_rejects_missing_content():
    with pytest.raises(ValueError):
        await attachment_service.download_attachment(
            service=None,
            message_id="message-1",
            attachment={
                "filename": "empty.txt",
                "size_bytes": 0,
            },
        )


@pytest.mark.asyncio
async def test_download_attachment_rejects_decoded_oversized_file(
    tmp_path,
):
    encoded = base64.urlsafe_b64encode(
        b"This is larger than the limit"
    ).decode("ascii").rstrip("=")

    with pytest.raises(ValueError):
        await attachment_service.download_attachment(
            service=None,
            message_id="message-1",
            attachment={
                "filename": "large.txt",
                "size_bytes": 0,
                "data": encoded,
            },
            output_dir=str(tmp_path),
            max_bytes=5,
        )