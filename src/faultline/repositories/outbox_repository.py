from faultline.models.events import DomainEvent
from faultline.repositories.database import Connection
from faultline.repositories.interfaces import OutboxRepositoryInterface


class OutboxRepository(OutboxRepositoryInterface):
    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    async def add(self, event: DomainEvent) -> None:
        await self.connection.execute(
            """
            INSERT INTO outbox_events (tenant_id, event_type, payload)
            VALUES ($1, $2, $3)
            """,
            event.tenant_id,
            event.event_type,
            event.payload(),
        )
