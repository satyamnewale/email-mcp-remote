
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
        bucket_name: str | None = None,
        object_key: str | None = None,
        status: str = "PENDING_UPLOAD",
    ) -> dict:
        """Create an attachment metadata record."""

        if status not in VALID_STATUSES:
            raise ValueError("Invalid attachment status.")

        if not user_id or not user_id.strip():
            raise ValueError("user_id is required.")

        if not message_id or not message_id.strip():
            raise ValueError("message_id is required.")

        if size_bytes <= 0:
            raise ValueError("size_bytes must be greater than zero.")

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
        """Retrieve one attachment belonging to a user."""

        query = """
            SELECT *
            FROM attachments
            WHERE id = $1
              AND user_id = $2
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
        """List attachments belonging to a user's Gmail message."""

        query = """
            SELECT *
            FROM attachments
            WHERE message_id = $1
              AND user_id = $2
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
        """Update an attachment's lifecycle status."""

        if status not in VALID_STATUSES:
            raise ValueError("Invalid attachment status.")

        query = """
            UPDATE attachments
            SET status = $3
            WHERE id = $1
              AND user_id = $2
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
        """
        Delete metadata belonging to a user.

        This does not delete the S3 object.
        Object deletion will be implemented in Stage 2/4.
        """

        query = """
            DELETE FROM attachments
            WHERE id = $1
              AND user_id = $2
            RETURNING id;
        """

        async with self._pool().acquire() as conn:
            row = await conn.fetchrow(
                query,
                attachment_id,
                user_id.strip().lower(),
            )

        return row is not None
