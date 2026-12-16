
import os

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from dotenv import load_dotenv

from database.attachment_repository import AttachmentRepository
from storage.attachment_storage import AttachmentStorage

load_dotenv()


def _get_ttl_hours() -> int:
    try:
        value = int(os.getenv("ATTACHMENT_TTL_HOURS", "24"))
    except ValueError as exc:
        raise RuntimeError(
            "ATTACHMENT_TTL_HOURS must be an integer."
        ) from exc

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
        gmail_attachment_id: str | None,
        part_id: str | None,
        bucket_name: str,
        object_key: str,
        attachment_record_id: UUID | None = None,
    ) -> dict:
        """Persist metadata for an attachment already uploaded to S3."""

        if not user_id or not user_id.strip():
            raise ValueError("Authenticated user is required.")

        if size_bytes <= 0:
            raise ValueError("Attachment size must be positive.")

        if not gmail_attachment_id and not part_id:
            raise ValueError("An attachment identifier is required.")

        if not bucket_name or not object_key:
            raise ValueError("S3 object location is required.")

        attachment_record_id = attachment_record_id or uuid4()

        expires_at = (
            datetime.now(UTC)
            + timedelta(hours=_get_ttl_hours())
        )

        return await self.storage.create(
            attachment_id=attachment_record_id,
            user_id=user_id,
            message_id=message_id,
            gmail_attachment_id=gmail_attachment_id,
            part_id=part_id,
            filename=filename,
            mime_type=mime_type,
            size_bytes=size_bytes,
            bucket_name=bucket_name,
            object_key=object_key,
            status="ACTIVE",
            expires_at=expires_at,
        )

    async def get_metadata(
        self,
        *,
        attachment_id: UUID,
        user_id: str,
    ) -> dict | None:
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
        return await self.storage.delete(
            attachment_id=attachment_id,
            user_id=user_id,
        )
