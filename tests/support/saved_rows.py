from dataclasses import dataclass

from faultline.models.tables import DocumentTable, OutboxEventTable


@dataclass(frozen=True)
class SavedRows:
    documents: list[DocumentTable]
    events: list[OutboxEventTable]
