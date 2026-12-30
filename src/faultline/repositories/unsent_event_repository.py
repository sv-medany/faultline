from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager

import asyncpg

from faultline.models.events import StoredEvent
from faultline.repositories.database import Connection
from faultline.repositories.interfaces import (
    RelayTransactionFactoryInterface,
    UnsentEventRepositoryInterface,
)


class UnsentEventRepository(UnsentEventRepositoryInterface):
    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    async def claim(self, limit: int, max_in_progress: int) -> list[StoredEvent]:
        rows = await self.connection.fetch(
            """
            SELECT events.id, events.tenant_id, events.event_type, events.payload
            FROM outbox_events AS events
            INNER JOIN (
                SELECT id, row_number() OVER (PARTITION BY tenant_id ORDER BY id) AS row_number
                FROM outbox_events
                WHERE published_at IS NULL AND failed_at IS NULL
            ) AS numbered_events ON numbered_events.id = events.id
            WHERE published_at IS NULL AND failed_at IS NULL
            ORDER BY row_number, events.id
            LIMIT $1
            FOR UPDATE OF events SKIP LOCKED
            """,
            limit,
        )
        return [StoredEvent(**row) for row in rows]

    async def mark_published(self, event_ids: Sequence[int]) -> None:
        await self.connection.execute(
            "UPDATE outbox_events SET published_at = now() WHERE id = ANY($1::bigint[])",
            event_ids,
        )

    async def record_refusal(self, event_id: int, max_attempts: int) -> None:
        await self.connection.execute(
            """
            UPDATE outbox_events
            SET attempts = attempts + 1,
                failed_at = CASE WHEN attempts + 1 >= $2 THEN now() END
            WHERE id = $1
            """,
            event_id,
            max_attempts,
        )


class RelayTransactionFactory(RelayTransactionFactoryInterface):
    def __init__(self, pool: asyncpg.Pool) -> None:
        self.pool = pool

    @asynccontextmanager
    async def start(self) -> AsyncGenerator[UnsentEventRepository]:
        async with self.pool.acquire() as connection, connection.transaction():
            yield UnsentEventRepository(connection)
