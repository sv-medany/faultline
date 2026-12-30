import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable

from faultline.messaging.incoming_message import IncomingMessage
from faultline.models.document import FailureReason
from faultline.models.events import DocumentUploaded
from faultline.services.extraction_service import ExtractionService

logger = logging.getLogger(__name__)


class ExtractionWorker:
    """Decides what a failure means: wait, try again, or give up."""

    def __init__(
        self,
        service: ExtractionService,
        # The errors that mean "we are down", which are never the file's fault.
        outages: tuple[type[Exception], ...],
        max_attempts: int = 3,
        first_pause_seconds: float = 1,
        longest_pause_seconds: float = 30,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.service = service
        self.outages = outages
        self.max_attempts = max_attempts
        self.first_pause_seconds = first_pause_seconds
        self.longest_pause_seconds = longest_pause_seconds
        self.sleep = sleep

    async def run(self, messages: AsyncIterator[IncomingMessage]) -> None:
        async for message in messages:
            try:
                event = DocumentUploaded.from_payload(message.payload())
            except (KeyError, TypeError, ValueError):
                logger.error("A message made no sense, so it went to the dead-letter queue")
                await message.dead_letter()
                continue
            await self.handle(event, message)
            logger.info("Finished document %s", event.document_id)

    async def handle(self, event: DocumentUploaded, message: IncomingMessage) -> None:
        """Keep going until the message is acknowledged or dead-lettered."""
        pause = self.first_pause_seconds
        crashes = 0
        while True:
            try:
                await self.service.extract(event)
            except self.outages as error:
                logger.warning("The service is down: %s", error)
            except Exception as error:
                logger.exception("The service crashed: %s", error)
                crashes += 1
                if crashes >= self.max_attempts:
                    logger.error(
                        "Giving up on document %s after %d crashes", event.document_id, crashes
                    )
                    await self.service.give_up(event, FailureReason.UNKNOWN)
                    await message.dead_letter()
                    return
            else:
                await message.ack()
                return

            await self.sleep(pause)
            pause = min(pause * 2, self.longest_pause_seconds)
