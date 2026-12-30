from abc import ABC, abstractmethod
from typing import Any


class IncomingMessage(ABC):
    """A message that the broker keeps until one of these two is called."""

    @abstractmethod
    def payload(self) -> dict[str, Any]: ...

    @abstractmethod
    async def ack(self) -> None:
        """The work is saved. The broker may forget the message."""

    @abstractmethod
    async def dead_letter(self) -> None:
        """Nobody can handle it. The broker moves it to the dead-letter queue."""
