from dataclasses import dataclass

from httpx import AsyncClient

from faultline.models.tenant import Tenant


@dataclass(frozen=True)
class Company:
    tenant: Tenant
    api_key: str
    client: AsyncClient
