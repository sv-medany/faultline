from faultline.models.document import Document, NewUpload
from faultline.models.errors import EmptyFile, FileTooBig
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
        raise NotImplementedError

    def check_upload(self, upload: NewUpload) -> None:
        if not upload.content:
            raise EmptyFile
        if len(upload.content) > self.max_upload_bytes:
            raise FileTooBig(self.max_upload_bytes)
