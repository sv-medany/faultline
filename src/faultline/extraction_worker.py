import asyncio
import logging

import asyncpg

from faultline.core.settings import Settings
from faultline.extraction.process_text_extractor import ProcessTextExtractor
from faultline.messaging.rabbitmq import TOPOLOGY, open_messages
from faultline.repositories.database import open_pool
from faultline.repositories.unit_of_work import UnitOfWorkFactory
from faultline.services.extraction_service import ExtractionService
from faultline.services.extraction_worker import ExtractionWorker
from faultline.storage.s3 import open_object_store

# OSError includes refused connections and timeouts, from the object store too.
OUTAGES = (
    OSError,
    asyncpg.PostgresConnectionError,
    asyncpg.CannotConnectNowError,
    asyncpg.AdminShutdownError,
    asyncpg.InterfaceError,
)


async def run() -> None:
    settings = Settings()
    async with (
        open_pool(settings.worker_database_url) as pool,
        open_object_store(settings) as store,
        open_messages(settings.rabbitmq_url, TOPOLOGY.extract_queue) as messages,
    ):
        service = ExtractionService(UnitOfWorkFactory(pool), store, ProcessTextExtractor())
        await ExtractionWorker(service, OUTAGES).run(messages)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    for library in ("aio_pika", "aiormq"):
        logging.getLogger(library).setLevel(logging.CRITICAL)
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        # Stopping at any moment is safe: the broker gives the message to another worker.
        logging.info("The worker stopped")


if __name__ == "__main__":
    main()
