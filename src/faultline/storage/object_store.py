from abc import ABC, abstractmethod


class ObjectStore(ABC):
    @abstractmethod
    async def put(self, key: str, content: bytes, content_type: str) -> None: ...
