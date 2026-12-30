from sqlalchemy.ext.asyncio import AsyncSession

from faultline.models.document import Document
from faultline.models.tables import DocumentTable
from faultline.repositories.interfaces import DocumentRepositoryInterface


class DocumentRepository(DocumentRepositoryInterface):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, document: Document) -> None:
        self.session.add(
            DocumentTable(
                id=document.id,
                tenant_id=document.tenant_id,
                filename=document.filename,
                content_type=document.content_type,
                object_key=document.object_key,
                status=document.status.value,
            )
        )
        await self.session.flush()
