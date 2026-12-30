from dataclasses import dataclass, field

from faultline.messaging.event_publisher import BrokerUnavailable, EventPublisher, EventRefused
from faultline.models.events import StoredEvent


@dataclass
class MemoryEventPublisher(EventPublisher):
    published: list[int] = field(default_factory=list)
    refused: set[int] = field(default_factory=set)
    # The broker goes down after this many events. None means that it stays up.
    capacity: int | None = None

    async def publish(self, event: StoredEvent) -> None:
        if self.capacity is not None and len(self.published) >= self.capacity:
            raise BrokerUnavailable
        if event.id in self.refused:
            raise EventRefused
        self.published.append(event.id)
