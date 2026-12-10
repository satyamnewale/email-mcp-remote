
import os

import asyncpg
from cryptography.fernet import Fernet
from key_value.aio.stores.postgresql import PostgreSQLStore
from key_value.aio.wrappers.encryption import FernetEncryptionWrapper


class PgBouncerCompatiblePostgreSQLStore(PostgreSQLStore):
    """
    PostgreSQLStore with asyncpg prepared-statement caching disabled.

    Compatible with Supabase PgBouncer transaction pooling.
    The parent store still manages the pool lifecycle.
    """

    async def _create_pool(self) -> asyncpg.Pool:
        return await asyncpg.create_pool(
            self._url,
            min_size=1,
            max_size=2,
            statement_cache_size=0,
        )

def create_oauth_storage():
    database_url = os.environ["SUPABASE_DB_URL"]
    encryption_key = os.environ["OAUTH_ENCRYPTION_KEY"]

    postgres_store = PgBouncerCompatiblePostgreSQLStore(
        url=database_url,
        table_name="fastmcp_oauth_kv",
        default_collection="fastmcp_oauth",
        auto_create=True,
    )

    encrypted_storage = FernetEncryptionWrapper(
        postgres_store,
        fernet=Fernet(encryption_key.encode("utf-8")),
    )

    return postgres_store, encrypted_storage
