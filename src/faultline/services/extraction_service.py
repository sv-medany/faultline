from faultline.extraction.text_extractor import TextExtractor
from faultline.models.document import DocumentStatus
from faultline.models.events import DocumentUploaded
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
        raise NotImplementedError

    async def give_up(self, event: DocumentUploaded) -> None:
        async with self.unit_of_work.for_tenant(event.tenant_id) as work:
            await work.documents.finish_extraction(
                event.document_id, DocumentStatus.FAILED, "We could not read this file"
            )
