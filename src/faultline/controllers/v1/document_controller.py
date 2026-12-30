from fastapi import APIRouter, UploadFile, status

from faultline.controllers.dependencies import CurrentCaller, Services
from faultline.models.document import NewUpload
from faultline.schemas.v1.document_schemas import UploadResponse

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def upload_document(
    file: UploadFile, caller: CurrentCaller, services: Services
) -> UploadResponse:
    # One byte over the limit is enough for the service to refuse a big file.
    content = await file.read(services.documents.max_upload_bytes + 1)
    document = await services.documents.accept_upload(
        NewUpload(
            tenant_id=caller.tenant.id,
            filename=file.filename or "unnamed",
            content_type=file.content_type or "application/octet-stream",
            content=content,
        )
    )
    return UploadResponse(document_id=document.id, status=document.status)
