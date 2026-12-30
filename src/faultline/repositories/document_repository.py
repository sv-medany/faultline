from uuid import UUID

from faultline.models.document import Document, DocumentStatus, FailureReason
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

    async def find(self, document_id: UUID) -> Document | None:
        row = await self.connection.fetchrow(
            """
            SELECT id, tenant_id, filename, content_type, object_key, status, failure_reason
            FROM documents
            WHERE id = $1
            """,
            document_id,
        )
        if row is None:
            return None
        reason = row["failure_reason"]
        return Document(
            id=row["id"],
            tenant_id=row["tenant_id"],
            filename=row["filename"],
            content_type=row["content_type"],
            object_key=row["object_key"],
            status=DocumentStatus(row["status"]),
            failure_reason=FailureReason(reason) if reason else None,
        )

    async def finish_extraction(
        self, document_id: UUID, status: DocumentStatus, failure_reason: FailureReason | None = None
    ) -> bool:
        # If two workers finish at the same moment, the second waits here and then changes nothing.
        finished = await self.connection.fetchval(
            """
            UPDATE documents
            SET status = $2, failure_reason = $3
            WHERE id = $1 AND status = 'pending'
            RETURNING id
            """,
            document_id,
            status,
            failure_reason,
        )
        return finished is not None
