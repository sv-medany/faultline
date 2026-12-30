from abc import ABC, abstractmethod

from faultline.models.events import StoredEvent


class BrokerUnavailable(Exception):
    """Nothing can be published now. The event itself may be fine."""


class EventRefused(Exception):
    """The broker works, but does not accept this event."""


class EventPublisher(ABC):
    @abstractmethod
    async def publish(self, event: StoredEvent) -> None:
        """Returns only after the broker has confirmed that it saved the event."""
