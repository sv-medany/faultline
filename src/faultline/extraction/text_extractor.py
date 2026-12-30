from abc import ABC, abstractmethod


class UnreadableFile(Exception):
    """The file itself is the problem. The message is shown to whoever uploaded it."""


class ExtractionCrashed(Exception):
    """Nobody knows why. It may be the file, so it is only tried a few times."""


class TextExtractor(ABC):
    @abstractmethod
    async def extract(self, content: bytes) -> str: ...
