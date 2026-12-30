import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from uuid import UUID

import asyncpg
from asyncpg.pool import PoolConnectionProxy

# A connection borrowed from a pool comes in a wrapper that works the same way.
type Connection = asyncpg.Connection | PoolConnectionProxy


async def prepare_connection(connection: Connection) -> None:
    # Without this, asyncpg hands jsonb over as plain text.
    await connection.set_type_codec(
        "jsonb", schema="pg_catalog", encoder=json.dumps, decoder=json.loads
    )


@asynccontextmanager
async def open_pool(
    url: str, server_settings: dict[str, str] | None = None
) -> AsyncGenerator[asyncpg.Pool]:
    async with asyncpg.create_pool(
        url,
        min_size=1,
        max_size=10,
        command_timeout=30,
        init=prepare_connection,
        server_settings=server_settings,
    ) as pool:
        yield pool


@asynccontextmanager
async def tenant_transaction(pool: asyncpg.Pool, tenant_id: UUID) -> AsyncGenerator[Connection]:
    """One transaction that can only see and write this tenant's rows."""
    async with pool.acquire() as connection, connection.transaction():
        # "true" ends the setting with the transaction, so a pooled connection never leaks it.
        await connection.execute(
            "SELECT set_config('app.tenant_id', $1, true)",
            str(tenant_id),
        )
        yield connection
