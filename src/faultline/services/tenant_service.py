from uuid import UUID, uuid4

from faultline.models.errors import TenantNotFound
from faultline.models.tenant import Tenant
from faultline.repositories.interfaces import TenantRepositoryInterface
from faultline.services.access_keys import hash_access_key, new_access_key


class TenantService:
    """For whoever runs Faultline: opens companies and controls their keys."""

    def __init__(self, tenants: TenantRepositoryInterface) -> None:
        self.tenants = tenants

    async def create(self, name: str) -> tuple[Tenant, str]:
        tenant, key = Tenant(uuid4(), name), new_access_key()
        await self.tenants.add(tenant, hash_access_key(key))
        return tenant, key

    async def replace_key(self, tenant_id: UUID) -> str:
        """The old key stops working at once."""
        key = new_access_key()
        if not await self.tenants.set_key_hash(tenant_id, hash_access_key(key)):
            raise TenantNotFound
        return key

    async def revoke_key(self, tenant_id: UUID) -> None:
        if not await self.tenants.set_key_hash(tenant_id, None):
            raise TenantNotFound
