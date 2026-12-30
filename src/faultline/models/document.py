from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


class DocumentStatus(StrEnum):
    PENDING = "pending"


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
