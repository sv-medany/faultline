from uuid import UUID, uuid4

from faultline.models.document import Document, DocumentStatus, NewUpload
from faultline.models.errors import DocumentNotFound, EmptyFile, FileTooBig
from faultline.models.events import DocumentUploaded
from faultline.repositories.interfaces import UnitOfWorkFactoryInterface
from faultline.storage.object_store import ObjectStore


class DocumentService:
    def __init__(
        self, store: ObjectStore, unit_of_work: UnitOfWorkFactoryInterface, max_upload_bytes: int
    ) -> None:
        self.store = store
        self.unit_of_work = unit_of_work
        self.max_upload_bytes = max_upload_bytes

    async def accept_upload(self, upload: NewUpload) -> Document:
        """Store the file, then save the document and its outbox event together."""
        self.check_upload(upload)
        doc_id = uuid4()
        object_key = f"{upload.tenant_id}/{doc_id}"
        doc = Document(
            id=doc_id,
            tenant_id=upload.tenant_id,
            content_type=upload.content_type,
            filename=upload.filename,
            object_key=object_key,
            status=DocumentStatus.PENDING,
        )
        await self.store.put(object_key, upload.content, upload.content_type)
        async with self.unit_of_work.for_tenant(upload.tenant_id) as uow:
            await uow.documents.add(doc)
            await uow.outbox.add(
                DocumentUploaded(
                    document_id=doc.id, tenant_id=doc.tenant_id, object_key=doc.object_key
                )
            )
        return doc

    async def find(self, tenant_id: UUID, document_id: UUID) -> Document:
        async with self.unit_of_work.for_tenant(tenant_id) as uow:
            document = await uow.documents.find(document_id)
        if document is None:
            raise DocumentNotFound
        return document

    def check_upload(self, upload: NewUpload) -> None:
        if not upload.content:
            raise EmptyFile
        if len(upload.content) > self.max_upload_bytes:
            raise FileTooBig(self.max_upload_bytes)
