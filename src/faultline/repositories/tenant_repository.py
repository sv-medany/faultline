from uuid import UUID

import asyncpg

from faultline.models.tenant import Tenant
from faultline.repositories.interfaces import TenantRepositoryInterface


class TenantRepository(TenantRepositoryInterface):
    def __init__(self, pool: asyncpg.Pool) -> None:
        self.pool = pool

    async def add(self, tenant: Tenant, key_hash: str) -> None:
        await self.pool.execute(
            "INSERT INTO tenants (id, name, api_key_hash) VALUES ($1, $2, $3)",
            tenant.id,
            tenant.name,
            key_hash,
        )

    async def set_key_hash(self, tenant_id: UUID, key_hash: str | None) -> bool:
        changed = await self.pool.fetchval(
            "UPDATE tenants SET api_key_hash = $2 WHERE id = $1 RETURNING id",
            tenant_id,
            key_hash,
        )
        return changed is not None
