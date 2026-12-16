
import base64
import binascii
import re
from pathlib import PurePath

from services.email_parser import normalize_mime_type
from services.gmail_service import get_attachment_data


DEFAULT_MAX_BYTES = 25 * 1024 * 1024


def safe_filename(filename: str | None) -> str:
    """Return a safe filename without directory traversal components."""

    filename = str(filename or "attachment").replace("\\", "/")
    filename = PurePath(filename).name

    filename = re.sub(
        r'[<>:"/\\|?*\x00-\x1f]',
        "_",
        filename,
    )

    filename = filename.strip(" .")

    return filename or "attachment"


def decode_attachment_data(
    encoded_data: str,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> bytes:
    """Strictly decode Gmail Base64URL attachment data with size limits."""

    if not isinstance(encoded_data, str):
        raise TypeError("Attachment data must be a string.")

    if max_bytes <= 0:
        raise ValueError("max_bytes must be greater than zero.")

    if not encoded_data:
        raise ValueError("Attachment data is empty.")

    # Base64 representation is approximately 4/3 the original size.
    max_encoded_bytes = ((max_bytes + 2) // 3) * 4 + 4

    if len(encoded_data) > max_encoded_bytes:
        raise ValueError(
            "Encoded attachment exceeds the permitted size limit."
        )

    try:
        encoded_bytes = encoded_data.encode("ascii")
        encoded_bytes += b"=" * (-len(encoded_bytes) % 4)

        decoded = base64.b64decode(
            encoded_bytes,
            altchars=b"-_",
            validate=True,
        )

    except (ValueError, UnicodeEncodeError, binascii.Error) as exc:
        raise ValueError(
            "Invalid Base64URL attachment data."
        ) from exc

    if not decoded:
        raise ValueError("Decoded attachment is empty.")

    if len(decoded) > max_bytes:
        raise ValueError(
            f"Attachment exceeds the {max_bytes}-byte size limit."
        )

    return decoded


async def get_attachment(
    service,
    message_id: str,
    attachment: dict,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> dict:
    """
    Retrieve and decode a Gmail attachment entirely in memory.

    Supports:
    - Inline MIME attachment data.
    - Remote Gmail attachment IDs.

    No persistent file storage is created.
    """

    if not message_id:
        raise ValueError("message_id is required.")

    if not isinstance(attachment, dict):
        raise TypeError("attachment must be a dictionary.")

    if max_bytes <= 0:
        raise ValueError("max_bytes must be greater than zero.")

    filename = safe_filename(
        attachment.get("filename")
    )

    attachment_id = attachment.get("attachment_id")
    inline_data = attachment.get("data")

    reported_size = attachment.get("size_bytes")

    try:
        reported_size = (
            int(reported_size)
            if reported_size is not None
            else None
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "Invalid attachment size metadata."
        ) from exc

    if reported_size is not None and reported_size < 0:
        raise ValueError("Attachment size cannot be negative.")

    if reported_size is not None and reported_size > max_bytes:
        raise ValueError(
            f"Attachment exceeds the {max_bytes}-byte size limit."
        )

    # Retrieve attachment content.
    if inline_data:

        encoded_data = inline_data

    elif attachment_id:

        response = await get_attachment_data(
            service,
            message_id,
            attachment_id,
        )

        encoded_data = response.get("data", "")

        # Gmail also reports the actual attachment size.
        api_size = response.get("size")

        if api_size is not None:

            try:
                api_size = int(api_size)
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    "Invalid size returned by Gmail."
                ) from exc

            if api_size < 0 or api_size > max_bytes:
                raise ValueError(
                    "Gmail attachment exceeds the permitted size limit."
                )

            if (
                reported_size is not None
                and reported_size != api_size
            ):
                raise ValueError(
                    "Attachment size does not match Gmail metadata."
                )

            reported_size = api_size

    else:

        raise ValueError(
            "Attachment has neither inline data nor an attachment_id."
        )

    file_bytes = decode_attachment_data(
        encoded_data,
        max_bytes=max_bytes,
    )

    actual_size = len(file_bytes)

    if (
        reported_size is not None
        and reported_size != actual_size
    ):
        raise ValueError(
            "Attachment size does not match Gmail metadata."
        )

    mime_type = normalize_mime_type(
        attachment.get("mime_type"),
        filename,
    )

    return {
        "filename": filename,
        "mime_type": mime_type,
        "size_bytes": actual_size,
        "message_id": message_id,
        "attachment_id": attachment_id,
        "part_id": attachment.get("part_id"),
        "data": file_bytes,
    }
