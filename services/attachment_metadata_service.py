
import os

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from dotenv import load_dotenv

from database.attachment_repository import AttachmentRepository
from storage.attachment_storage import AttachmentStorage

load_dotenv()


def _get_ttl_hours() -> int:
    """Read the configured metadata lifetime."""

    value = int(os.getenv("ATTACHMENT_TTL_HOURS", "24"))

    if value <= 0:
        raise RuntimeError(
            "ATTACHMENT_TTL_HOURS must be greater than zero."
        )

    return value


class AttachmentMetadataService:
    """Application service for attachment metadata."""

    def __init__(self, storage: AttachmentStorage | None = None):
        self.storage = storage or AttachmentStorage(
            AttachmentRepository()
        )

    async def create_metadata(
        self,
        *,
        user_id: str,
        message_id: str,
        filename: str,
        mime_type: str,
        size_bytes: int,
        gmail_attachment_id: str | None = None,
        part_id: str | None = None,
        bucket_name: str | None = None,
        object_key: str | None = None,
    ) -> dict:
        """Create metadata for an attachment."""

        if not user_id or not user_id.strip():
            raise ValueError("Authenticated user is required.")

        if not message_id or not message_id.strip():
            raise ValueError("message_id is required.")

        if not filename or not filename.strip():
            raise ValueError("filename is required.")

        if not mime_type or not mime_type.strip():
            raise ValueError("mime_type is required.")

        if size_bytes <= 0:
            raise ValueError("Attachment size must be positive.")

        if not gmail_attachment_id and not part_id:
            raise ValueError(
                "Either gmail_attachment_id or part_id is required."
            )

        now = datetime.now(UTC)
        expires_at = now + timedelta(hours=_get_ttl_hours())

        attachment_id = uuid4()

        return await self.storage.create(
            attachment_id=attachment_id,
            user_id=user_id,
            message_id=message_id,
            gmail_attachment_id=gmail_attachment_id,
            part_id=part_id,
            filename=filename.strip(),
            mime_type=mime_type.strip(),
            size_bytes=size_bytes,
            bucket_name=bucket_name,
            object_key=object_key,
            status="PENDING_UPLOAD",
            expires_at=expires_at,
        )

    async def get_metadata(
        self,
        *,
        attachment_id: UUID,
        user_id: str,
    ) -> dict | None:
        """Retrieve metadata only if it belongs to the user."""

        record = await self.storage.get_by_id(
            attachment_id=attachment_id,
            user_id=user_id,
        )

        if record is None:
            return None

        if record["expires_at"] <= datetime.now(UTC):
            return None

        if record["status"] != "ACTIVE":
            return None

        return record

    async def list_message_attachments(
        self,
        *,
        message_id: str,
        user_id: str,
    ) -> list[dict]:
        """List non-expired active attachments for a message."""

        records = await self.storage.list_by_message(
            message_id=message_id,
            user_id=user_id,
        )

        now = datetime.now(UTC)

        return [
            record
            for record in records
            if record["expires_at"] > now
            and record["status"] == "ACTIVE"
        ]

    async def update_status(
        self,
        *,
        attachment_id: UUID,
        user_id: str,
        status: str,
    ) -> dict | None:
        """Update metadata status."""

        return await self.storage.update_status(
            attachment_id=attachment_id,
            user_id=user_id,
            status=status,
        )

    async def delete_metadata(
        self,
        *,
        attachment_id: UUID,
        user_id: str,
    ) -> bool:
        """Delete an attachment metadata record."""

        return await self.storage.delete(
            attachment_id=attachment_id,
            user_id=user_id,
        )
