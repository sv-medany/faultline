from abc import ABC, abstractmethod
from collections.abc import Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from uuid import UUID

from faultline.models.document import Document, DocumentStatus, FailureReason
from faultline.models.events import DomainEvent, StoredEvent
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


class DocumentRepositoryInterface(ABC):
    @abstractmethod
    async def add(self, document: Document) -> None: ...

    @abstractmethod
    async def find(self, document_id: UUID) -> Document | None: ...

    @abstractmethod
    async def finish_extraction(
        self, document_id: UUID, status: DocumentStatus, failure_reason: FailureReason | None = None
    ) -> bool:
        """Returns False when the document was not pending, so someone else finished it first."""


class OutboxRepositoryInterface(ABC):
    @abstractmethod
    async def add(self, event: DomainEvent) -> None: ...


@dataclass(frozen=True)
class UnitOfWork:
    """Repositories that share one transaction."""

    members: MemberRepositoryInterface
    documents: DocumentRepositoryInterface
    outbox: OutboxRepositoryInterface


class UnitOfWorkFactoryInterface(ABC):
    @abstractmethod
    def for_tenant(self, tenant_id: UUID) -> AbstractAsyncContextManager[UnitOfWork]:
        """Commits when the block ends, and rolls back if it raises."""


class UnsentEventRepositoryInterface(ABC):
    @abstractmethod
    async def claim(self, limit: int, max_in_progress: int) -> list[StoredEvent]:
        """Take unsent events, one per company in turns, that no other relay is holding.

        A company never gets more than max_in_progress uploads that are sent but not finished.
        """

    @abstractmethod
    async def mark_published(self, event_ids: Sequence[int]) -> None: ...

    @abstractmethod
    async def record_refusal(self, event_id: int, max_attempts: int) -> None:
        """Counts the attempt, and sets the event aside when it was the last one."""


class RelayTransactionFactoryInterface(ABC):
    @abstractmethod
    def start(self) -> AbstractAsyncContextManager[UnsentEventRepositoryInterface]:
        """Holds the claimed events until the block ends."""
