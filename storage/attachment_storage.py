
import asyncio
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from database.attachment_repository import AttachmentRepository
from storage.s3_client import (
    get_s3_bucket,
    get_s3_client,
)


class AttachmentStorage:
    """
    Storage abstraction for attachment metadata and S3 objects.

    PostgreSQL operations are delegated to AttachmentRepository.
    S3 operations store and remove the actual attachment bytes.
    """

    def __init__(
        self,
        repository: AttachmentRepository | None = None,
    ):
        self.repository = repository or AttachmentRepository()

    # --------------------------------------------------
    # POSTGRESQL METADATA OPERATIONS
    # --------------------------------------------------

    async def create(self, **attachment_data):
        return await self.repository.create(**attachment_data)

    async def get_by_id(self, attachment_id, user_id):
        return await self.repository.get_by_id(
            attachment_id=attachment_id,
            user_id=user_id,
        )

    async def list_by_message(self, message_id, user_id):
        return await self.repository.list_by_message(
            message_id=message_id,
            user_id=user_id,
        )

    async def update_status(self, attachment_id, user_id, status):
        return await self.repository.update_status(
            attachment_id=attachment_id,
            user_id=user_id,
            status=status,
        )

    async def delete(self, attachment_id, user_id):
        return await self.repository.delete(
            attachment_id=attachment_id,
            user_id=user_id,
        )

    # --------------------------------------------------
    # S3 OBJECT OPERATIONS
    # --------------------------------------------------

    async def upload_object(
        self,
        *,
        object_key: str,
        file_bytes: bytes,
        filename: str,
        mime_type: str,
    ) -> dict[str, Any]:
        """
        Upload validated attachment bytes to S3.

        The synchronous Boto3 operation runs in a worker thread
        to avoid blocking the asyncio event loop.
        """

        if not file_bytes:
            raise ValueError("Cannot upload an empty attachment.")

        if not object_key or not object_key.strip():
            raise ValueError("S3 object key is required.")

        def _upload():
            return get_s3_client().put_object(
                Bucket=get_s3_bucket(),
                Key=object_key,
                Body=file_bytes,
                ContentLength=len(file_bytes),
                ContentType=mime_type,
                Metadata={
                    "original-filename": filename[:255],
                },
                ServerSideEncryption="AES256",
            )

        try:
            response = await asyncio.to_thread(_upload)

            return {
                "bucket_name": get_s3_bucket(),
                "object_key": object_key,
                "etag": response.get("ETag"),
                "version_id": response.get("VersionId"),
                "size_bytes": len(file_bytes),
            }

        except (ClientError, BotoCoreError) as exc:
            raise RuntimeError(
                "Failed to upload attachment to S3."
            ) from exc

    async def delete_object(self, *, object_key: str) -> None:
        """Delete an S3 object by key."""

        if not object_key:
            return

        def _delete():
            return get_s3_client().delete_object(
                Bucket=get_s3_bucket(),
                Key=object_key,
            )

        try:
            await asyncio.to_thread(_delete)

        except (ClientError, BotoCoreError) as exc:
            raise RuntimeError(
                "Failed to delete attachment from S3."
            ) from exc
