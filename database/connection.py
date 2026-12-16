
import os
import asyncpg

from dotenv import load_dotenv

load_dotenv()

_pool: asyncpg.Pool | None = None


def _get_database_url() -> str:
    """Read and validate the existing Supabase connection string."""

    database_url = os.getenv("SUPABASE_DB_URL")

    if not database_url or not database_url.strip():
        raise RuntimeError(
            "SUPABASE_DB_URL environment variable is missing."
        )

    return database_url.strip()


async def init_database() -> asyncpg.Pool:
    """
    Initialize the shared attachment metadata connection pool.

    Uses statement_cache_size=0 for Supabase pooler compatibility.
    """

    global _pool

    if _pool is not None:
        return _pool

    _pool = await asyncpg.create_pool(
        dsn=_get_database_url(),
        min_size=1,
        max_size=5,
        statement_cache_size=0,
        command_timeout=30,
    )

    return _pool


def get_database_pool() -> asyncpg.Pool:
    """Return the initialized database pool."""

    if _pool is None:
        raise RuntimeError(
            "Attachment database is not initialized. "
            "Call init_database() during application startup."
        )

    return _pool


async def close_database() -> None:
    """Close the attachment metadata connection pool."""

    global _pool

    if _pool is not None:
        await _pool.close()
        _pool = None
