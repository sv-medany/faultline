from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


class DocumentStatus(StrEnum):
    PENDING = "pending"
    EXTRACTED = "extracted"
    FAILED = "failed"


class FailureReason(StrEnum):
    """Shown to whoever uploaded the file."""

    NEEDS_PASSWORD = "This PDF needs a password"
    DAMAGED = "This PDF is damaged"
    NO_TEXT_IN_PDF = "This PDF has no text in it. It may be a scan."
    NO_TEXT = "This file has no text in it"
    NOT_SUPPORTED = "This type of file is not supported"
    UNKNOWN = "We could not read this file"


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
    failure_reason: FailureReason | None = None

    @property
    def text_key(self) -> str:
        """Always the same for a document, so a repeated extraction overwrites the first."""
        return f"{self.object_key}.txt"
