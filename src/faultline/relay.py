import asyncio
import logging

from faultline.core.settings import Settings
from faultline.messaging.rabbitmq import open_event_publisher
from faultline.repositories.database import open_pool
from faultline.repositories.unsent_event_repository import RelayTransactionFactory
from faultline.services.relay_service import RelayService


async def run() -> None:
    settings = Settings()
    # Frees the events of a relay that froze, so another one can take them.
    limits = {"idle_in_transaction_session_timeout": "30s"}
    async with (
        open_pool(settings.relay_database_url, limits) as pool,
        open_event_publisher(settings.rabbitmq_url) as publisher,
    ):
        service = RelayService(
            RelayTransactionFactory(pool), publisher, max_in_progress=settings.max_in_progress
        )
        await service.run()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # The relay reports an outage itself. These add a stack trace every few seconds.
    for library in ("aio_pika", "aiormq"):
        logging.getLogger(library).setLevel(logging.CRITICAL)
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        # Stopping at any moment is safe: whatever was not recorded is sent again.
        logging.info("The relay stopped")


if __name__ == "__main__":
    main()
