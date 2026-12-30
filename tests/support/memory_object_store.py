from dataclasses import dataclass, field

from faultline.storage.object_store import ObjectStore


@dataclass
class MemoryObjectStore(ObjectStore):
    files: dict[str, bytes] = field(default_factory=dict)
    broken: bool = False

    async def put(self, key: str, content: bytes, content_type: str) -> None:
        if self.broken:
            raise ConnectionError("The object store is down")
        self.files[key] = content

    async def get(self, key: str) -> bytes:
        if self.broken:
            raise ConnectionError("The object store is down")
        return self.files[key]
