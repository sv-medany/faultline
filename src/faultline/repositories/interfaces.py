from abc import ABC, abstractmethod
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from uuid import UUID

from faultline.models.tenant import Caller, Member, Tenant


class CallerRepositoryInterface(ABC):
    @abstractmethod
    async def find_by_key_hash(self, key_hash: str) -> Caller | None: ...


class TenantRepositoryInterface(ABC):
    """For whoever runs Faultline. The API has no access to it."""

    @abstractmethod
    async def add(self, tenant: Tenant, key_hash: str) -> None: ...

    @abstractmethod
    async def set_key_hash(self, tenant_id: UUID, key_hash: str | None) -> bool:
        """Returns False when there is no such company."""


class MemberRepositoryInterface(ABC):
    @abstractmethod
    async def add(self, member: Member, key_hash: str) -> None: ...

    @abstractmethod
    async def list_active(self) -> list[Member]: ...

    @abstractmethod
    async def revoke(self, member_id: UUID) -> bool:
        """Returns False when there is no active member with this ID."""


@dataclass(frozen=True)
class UnitOfWork:
    """Repositories that share one transaction."""

    members: MemberRepositoryInterface


class UnitOfWorkFactoryInterface(ABC):
    @abstractmethod
    def for_tenant(self, tenant_id: UUID) -> AbstractAsyncContextManager[UnitOfWork]:
        """Commits when the block ends, and rolls back if it raises."""
