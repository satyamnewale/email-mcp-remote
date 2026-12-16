
import asyncio
import os

import asyncpg
from dotenv import load_dotenv

load_dotenv()


async def main():
    database_url = os.getenv("SUPABASE_DB_URL")

    if not database_url:
        raise RuntimeError("SUPABASE_DB_URL is missing.")

    connection = await asyncpg.connect(
        dsn=database_url,
        statement_cache_size=0,
    )

    try:
        result = await connection.fetchrow(
            """
            SELECT
                current_database() AS database_name,
                current_user AS database_user,
                NOW() AS server_time;
            """
        )

        print("PostgreSQL connection successful.")
        print("Database:", result["database_name"])
        print("User:", result["database_user"])
        print("Server time:", result["server_time"])

        table = await connection.fetchval(
            """
            SELECT EXISTS (
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name = 'attachments'
            );
            """
        )

        print("Attachments table exists:", table)

    finally:
        await connection.close()


if __name__ == "__main__":
    asyncio.run(main())
