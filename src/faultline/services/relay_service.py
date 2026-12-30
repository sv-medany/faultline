import asyncio
import logging

from faultline.messaging.event_publisher import BrokerUnavailable, EventPublisher, EventRefused
from faultline.models.events import BatchResult
from faultline.repositories.interfaces import RelayTransactionFactoryInterface

logger = logging.getLogger(__name__)


class RelayService:
    def __init__(
        self,
        transactions: RelayTransactionFactoryInterface,
        publisher: EventPublisher,
        batch_size: int = 50,
        max_attempts: int = 5,
        max_in_progress: int = 20,
    ) -> None:
        self.transactions = transactions
        self.publisher = publisher
        self.batch_size = batch_size
        self.max_attempts = max_attempts
        self.max_in_progress = max_in_progress

    async def publish_batch(self) -> BatchResult:
        """Send one fair batch, and record what happened to each event."""
        async with self.transactions.start() as repo:
            events = await repo.claim(self.batch_size, self.max_in_progress)
            if not events:
                return BatchResult(sent=0, refused=0, broker_unavailable=False)
            sent = 0
            refused = 0
            for event in events:
                try:
                    await self.publisher.publish(event)
                except BrokerUnavailable:
                    return BatchResult(sent, refused, broker_unavailable=True)
                except EventRefused:
                    refused += 1
                    await repo.record_refusal(event.id, self.max_attempts)
                else:
                    sent += 1
                    await repo.mark_published([event.id])
            return BatchResult(sent, refused, broker_unavailable=False)

    async def run(self, poll_seconds: float = 1, longest_pause_seconds: float = 30) -> None:
        pause = poll_seconds
        while True:
            result = await self.publish_batch()
            if result.broker_unavailable:
                logger.warning("RabbitMQ is unavailable, trying again in %s seconds", pause)
                await asyncio.sleep(pause)
                pause = min(pause * 2, longest_pause_seconds)
                continue
            pause = poll_seconds
            if result.sent or result.refused:
                logger.info("Sent %s events, %s were refused", result.sent, result.refused)
            # After a delivery there may be more waiting, so only an idle relay takes a break.
            if not result.sent:
                await asyncio.sleep(poll_seconds)
