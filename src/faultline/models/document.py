from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


class DocumentStatus(StrEnum):
    PENDING = "pending"
    EXTRACTED = "extracted"
    FAILED = "failed"


@dataclass(frozen=True)
class NewUpload:
    tenant_id: UUID
    filename: str
    content_type: str
    content: bytes


@dataclass(frozen=True)
class Document:
    id: UUID
    tenant_id: UUID
    filename: str
    content_type: str
    object_key: str
    status: DocumentStatus = DocumentStatus.PENDING
    # Shown to whoever uploaded the file.
    failure_reason: str | None = None

    @property
    def text_key(self) -> str:
        """Always the same for a document, so a repeated extraction overwrites the first."""
        return f"{self.object_key}.txt"
