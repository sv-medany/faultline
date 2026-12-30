from dataclasses import dataclass
from types import SimpleNamespace


@dataclass(frozen=True)
class SavedRows:
    documents: list[SimpleNamespace]
    events: list[SimpleNamespace]
