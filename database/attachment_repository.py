
from uuid import UUID

import asyncpg

from database.connection import get_database_pool


VALID_STATUSES = {
    "PENDING_UPLOAD",
    "ACTIVE",
    "FAILED",
    "EXPIRED",
    "DELETED",
}


class AttachmentRepository:
    """PostgreSQL repository for attachment metadata."""

    def __init__(self, pool: asyncpg.Pool | None = None):
        self.pool = pool

    def _pool(self) -> asyncpg.Pool:
        return self.pool or get_database_pool()

    async def create(
        self,
        *,
        attachment_id: UUID,
        user_id: str,
        message_id: str,
        gmail_attachment_id: str | None,
        part_id: str | None,
        filename: str,
        mime_type: str,
        size_bytes: int,
        expires_at,
        bucket_name: str,
        object_key: str,
        status: str = "ACTIVE",
    ) -> dict:
        """Persist metadata after successful S3 upload."""

        if status != "ACTIVE":
            raise ValueError(
                "A record can only be created as ACTIVE after S3 upload."
            )

        if not user_id or not user_id.strip():
            raise ValueError("user_id is required.")

        if not message_id or not message_id.strip():
            raise ValueError("message_id is required.")

        if not gmail_attachment_id and not part_id:
            raise ValueError("An attachment identifier is required.")

        if size_bytes <= 0:
            raise ValueError("size_bytes must be positive.")

        if not bucket_name or not object_key:
            raise ValueError("S3 bucket and object key are required.")

        query = """
            INSERT INTO attachments (
                id,
                user_id,
                message_id,
                attachment_id,
                part_id,
                filename,
                mime_type,
                size_bytes,
                bucket_name,
                object_key,
                status,
                expires_at
            )
            VALUES (
                $1, $2, $3, $4, $5, $6,
                $7, $8, $9, $10, $11, $12
            )
            RETURNING *;
        """

        async with self._pool().acquire() as conn:
            row = await conn.fetchrow(
                query,
                attachment_id,
                user_id.strip().lower(),
                message_id,
                gmail_attachment_id,
                part_id,
                filename,
                mime_type,
                size_bytes,
                bucket_name,
                object_key,
                status,
                expires_at,
            )

        return dict(row)

    async def get_by_id(
        self,
        *,
        attachment_id: UUID,
        user_id: str,
    ) -> dict | None:
        query = """
            SELECT *
            FROM attachments
            WHERE id = $1 AND user_id = $2
            LIMIT 1;
        """

        async with self._pool().acquire() as conn:
            row = await conn.fetchrow(
                query,
                attachment_id,
                user_id.strip().lower(),
            )

        return dict(row) if row else None

    async def list_by_message(
        self,
        *,
        message_id: str,
        user_id: str,
    ) -> list[dict]:
        query = """
            SELECT *
            FROM attachments
            WHERE message_id = $1 AND user_id = $2
            ORDER BY created_at DESC;
        """

        async with self._pool().acquire() as conn:
            rows = await conn.fetch(
                query,
                message_id,
                user_id.strip().lower(),
            )

        return [dict(row) for row in rows]

    async def update_status(
        self,
        *,
        attachment_id: UUID,
        user_id: str,
        status: str,
    ) -> dict | None:
        if status not in VALID_STATUSES:
            raise ValueError("Invalid attachment status.")

        query = """
            UPDATE attachments
            SET status = $3
            WHERE id = $1 AND user_id = $2
            RETURNING *;
        """

        async with self._pool().acquire() as conn:
            row = await conn.fetchrow(
                query,
                attachment_id,
                user_id.strip().lower(),
                status,
            )

        return dict(row) if row else None

    async def delete(
        self,
        *,
        attachment_id: UUID,
        user_id: str,
    ) -> bool:
        query = """
            DELETE FROM attachments
            WHERE id = $1 AND user_id = $2
            RETURNING id;
        """

        async with self._pool().acquire() as conn:
            row = await conn.fetchrow(
                query,
                attachment_id,
                user_id.strip().lower(),
            )

        return row is not None
