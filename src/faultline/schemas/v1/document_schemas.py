from uuid import UUID

from pydantic import BaseModel

from faultline.models.document import DocumentStatus, FailureReason


class UploadResponse(BaseModel):
    document_id: UUID
    status: DocumentStatus


class DocumentResponse(BaseModel):
    id: UUID
    filename: str
    status: DocumentStatus
    failure_reason: FailureReason | None
