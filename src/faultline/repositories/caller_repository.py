from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from faultline.models.tenant import Caller, Role, Tenant
from faultline.repositories.interfaces import CallerRepositoryInterface


class CallerRepository(CallerRepositoryInterface):
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self.sessions = sessions

    async def find_by_key_hash(self, key_hash: str) -> Caller | None:
        async with self.sessions() as session:
            # The tenant is not known yet, so this goes through one narrow database function.
            result = await session.execute(
                text("SELECT tenant_id, tenant_name, role, email FROM find_caller(:key_hash)"),
                {"key_hash": key_hash},
            )
            row = result.one_or_none()
        if row is None:
            return None
        return Caller(Tenant(row.tenant_id, row.tenant_name), Role(row.role), row.email)
