from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from faultline.models.tables import TenantTable
from faultline.models.tenant import Tenant
from faultline.repositories.interfaces import TenantRepositoryInterface


class TenantRepository(TenantRepositoryInterface):
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self.sessions = sessions

    async def add(self, tenant: Tenant, key_hash: str) -> None:
        async with self.sessions.begin() as session:
            session.add(TenantTable(id=tenant.id, name=tenant.name, api_key_hash=key_hash))

    async def set_key_hash(self, tenant_id: UUID, key_hash: str | None) -> bool:
        async with self.sessions.begin() as session:
            changed = await session.scalar(
                update(TenantTable)
                .where(TenantTable.id == tenant_id)
                .values(api_key_hash=key_hash)
                .returning(TenantTable.id)
            )
        return changed is not None
