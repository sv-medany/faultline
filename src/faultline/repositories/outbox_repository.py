from sqlalchemy.ext.asyncio import AsyncSession

from faultline.models.events import DomainEvent
from faultline.models.tables import OutboxEventTable
from faultline.repositories.interfaces import OutboxRepositoryInterface


class OutboxRepository(OutboxRepositoryInterface):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, event: DomainEvent) -> None:
        self.session.add(
            OutboxEventTable(
                tenant_id=event.tenant_id, event_type=event.event_type, payload=event.payload()
            )
        )
        await self.session.flush()
