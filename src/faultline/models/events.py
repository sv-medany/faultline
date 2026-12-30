from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, ClassVar
from uuid import UUID


@dataclass(frozen=True)
class DomainEvent(ABC):
    event_type: ClassVar[str]

    tenant_id: UUID

    @abstractmethod
    def payload(self) -> dict[str, str]: ...


@dataclass(frozen=True)
class DocumentUploaded(DomainEvent):
    event_type: ClassVar[str] = "document.uploaded"

    document_id: UUID
    object_key: str

    def payload(self) -> dict[str, str]:
        """Holds a reference to the file, never the file itself."""
        return {
            "document_id": str(self.document_id),
            "tenant_id": str(self.tenant_id),
            "object_key": self.object_key,
        }


@dataclass(frozen=True)
class StoredEvent:
    """An event as the relay reads it back from the outbox."""

    id: int
    tenant_id: UUID
    event_type: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class BatchResult:
    sent: int = 0
    refused: int = 0
    broker_unavailable: bool = False
