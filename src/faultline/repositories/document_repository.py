from faultline.models.document import Document
from faultline.repositories.database import Connection
from faultline.repositories.interfaces import DocumentRepositoryInterface


class DocumentRepository(DocumentRepositoryInterface):
    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    async def add(self, document: Document) -> None:
        await self.connection.execute(
            """
            INSERT INTO documents (id, tenant_id, filename, content_type, object_key, status)
            VALUES ($1, $2, $3, $4, $5, $6)
            """,
            document.id,
            document.tenant_id,
            document.filename,
            document.content_type,
            document.object_key,
            document.status,
        )
