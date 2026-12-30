from faultline.extraction.text_extractor import TextExtractor, UnreadableFile
from faultline.models.document import DocumentStatus, FailureReason
from faultline.models.events import DocumentExtracted, DocumentUploaded
from faultline.repositories.interfaces import UnitOfWorkFactoryInterface
from faultline.storage.object_store import ObjectStore


class ExtractionService:
    def __init__(
        self, unit_of_work: UnitOfWorkFactoryInterface, store: ObjectStore, extractor: TextExtractor
    ) -> None:
        self.unit_of_work = unit_of_work
        self.store = store
        self.extractor = extractor

    async def extract(self, event: DocumentUploaded) -> None:
        """Turn an uploaded file into text. Doing it twice is harmless."""
        async with self.unit_of_work.for_tenant(event.tenant_id) as work:
            document = await work.documents.find(event.document_id)
        if document is None or document.status != DocumentStatus.PENDING:
            # The same event can arrive twice, so the work may already be done.
            return
        doc = await self.store.get(event.object_key)
        try:
            text = await self.extractor.extract(doc)
        except UnreadableFile as error:
            await self.give_up(event, error.reason)
            return

        await self.store.put(document.text_key, text.encode("utf-8"), "text/plain")
        async with self.unit_of_work.for_tenant(event.tenant_id) as work:
            finished = await work.documents.finish_extraction(
                event.document_id, DocumentStatus.EXTRACTED
            )
            if not finished:
                # Someone else finished it first, so we don't need to add an outbox event.
                return
            await work.outbox.add(
                DocumentExtracted(
                    document_id=event.document_id,
                    tenant_id=event.tenant_id,
                    text_key=document.text_key,
                )
            )

    async def give_up(self, event: DocumentUploaded, reason: FailureReason) -> None:
        async with self.unit_of_work.for_tenant(event.tenant_id) as work:
            await work.documents.finish_extraction(event.document_id, DocumentStatus.FAILED, reason)
