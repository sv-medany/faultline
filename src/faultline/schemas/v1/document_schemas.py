from uuid import UUID

from pydantic import BaseModel

from faultline.models.document import DocumentStatus


class UploadResponse(BaseModel):
    document_id: UUID
    status: DocumentStatus
