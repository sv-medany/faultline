import asyncpg

from faultline.models.tenant import Caller, Role, Tenant
from faultline.repositories.interfaces import CallerRepositoryInterface


class CallerRepository(CallerRepositoryInterface):
    def __init__(self, pool: asyncpg.Pool) -> None:
        self.pool = pool

    async def find_by_key_hash(self, key_hash: str) -> Caller | None:
        # The tenant is not known yet, so this goes through one narrow database function.
        row = await self.pool.fetchrow(
            "SELECT tenant_id, tenant_name, role, email FROM find_caller($1)",
            key_hash,
        )
        if row is None:
            return None
        return Caller(Tenant(row["tenant_id"], row["tenant_name"]), Role(row["role"]), row["email"])
