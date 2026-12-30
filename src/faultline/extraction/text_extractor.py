from abc import ABC, abstractmethod

from faultline.models.document import FailureReason


class UnreadableFile(Exception):
    """The file itself is the problem, and we know why."""

    def __init__(self, reason: FailureReason) -> None:
        super().__init__(reason)
        self.reason = reason


class ExtractionCrashed(Exception):
    """Nobody knows why. It may be the file, so it is only tried a few times."""


class TextExtractor(ABC):
    @abstractmethod
    async def extract(self, content: bytes) -> str: ...
