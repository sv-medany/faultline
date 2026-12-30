import asyncio
import json
import logging
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

import aio_pika
from aio_pika.abc import AbstractChannel, AbstractExchange, AbstractIncomingMessage
from aio_pika.exceptions import AMQPError, DeliveryError

from faultline.messaging.event_publisher import BrokerUnavailable, EventPublisher, EventRefused
from faultline.messaging.incoming_message import IncomingMessage
from faultline.models.events import DocumentExtracted, DocumentUploaded, StoredEvent

logger = logging.getLogger(__name__)

PUBLISH_TIMEOUT_SECONDS = 5
# If a message keeps killing its worker, the broker gives up on it after this many returns.
DELIVERY_LIMIT = 3


@dataclass(frozen=True)
class Topology:
    exchange: str = "faultline.events"
    extract_queue: str = "documents.extract"
    embed_queue: str = "documents.embed"
    dead_exchange: str = "faultline.dead"
    dead_queue: str = "documents.dead"

    async def declare(self, channel: AbstractChannel) -> AbstractExchange:
        """Every program declares everything, so it does not matter which one starts first."""
        dead_exchange = await channel.declare_exchange(
            self.dead_exchange, aio_pika.ExchangeType.FANOUT, durable=True
        )
        dead_queue = await channel.declare_queue(
            self.dead_queue, durable=True, arguments={"x-queue-type": "quorum"}
        )
        await dead_queue.bind(dead_exchange)

        exchange = await channel.declare_exchange(
            self.exchange, aio_pika.ExchangeType.TOPIC, durable=True
        )
        for name, event_type in (
            (self.extract_queue, DocumentUploaded.event_type),
            (self.embed_queue, DocumentExtracted.event_type),
        ):
            queue = await channel.declare_queue(
                name,
                durable=True,
                arguments={
                    "x-queue-type": "quorum",
                    "x-delivery-limit": DELIVERY_LIMIT,
                    "x-dead-letter-exchange": self.dead_exchange,
                },
            )
            await queue.bind(exchange, routing_key=event_type)
        return exchange


TOPOLOGY = Topology()


class RabbitMQEventPublisher(EventPublisher):
    def __init__(self, exchange: AbstractExchange) -> None:
        self.exchange = exchange

    async def publish(self, event: StoredEvent) -> None:
        message = aio_pika.Message(
            body=json.dumps(event.payload).encode(),
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            # Stays the same when an event is sent again, so a worker can recognise it.
            message_id=str(event.id),
            type=event.event_type,
        )
        try:
            async with asyncio.timeout(PUBLISH_TIMEOUT_SECONDS):
                await self.exchange.publish(message, routing_key=event.event_type)
        except DeliveryError as error:
            raise EventRefused(f"No queue accepted {event.event_type}") from error
        except (AMQPError, OSError, RuntimeError) as error:
            raise BrokerUnavailable from error


class RabbitMQMessage(IncomingMessage):
    def __init__(self, message: AbstractIncomingMessage) -> None:
        self.message = message

    def payload(self) -> dict[str, Any]:
        return json.loads(self.message.body)

    async def ack(self) -> None:
        try:
            await self.message.ack()
        except (AMQPError, OSError, RuntimeError):
            # The work is saved, so the second delivery will find nothing left to do.
            logger.warning("Lost the connection before the ack. The message will come again.")

    async def dead_letter(self) -> None:
        try:
            await self.message.reject(requeue=False)
        except (AMQPError, OSError, RuntimeError):
            logger.warning("Lost the connection before the reject. The message will come again.")


@asynccontextmanager
async def open_event_publisher(
    url: str, topology: Topology = TOPOLOGY
) -> AsyncGenerator[RabbitMQEventPublisher]:
    async with await aio_pika.connect_robust(url) as connection:
        channel = await connection.channel(publisher_confirms=True, on_return_raises=True)
        yield RabbitMQEventPublisher(await topology.declare(channel))


@asynccontextmanager
async def open_messages(
    url: str, queue_name: str, topology: Topology = TOPOLOGY
) -> AsyncGenerator[AsyncIterator[IncomingMessage]]:
    async with await aio_pika.connect_robust(url) as connection:
        channel = await connection.channel()
        # One at a time, so waiting messages stay free for the other workers.
        await channel.set_qos(prefetch_count=1)
        await topology.declare(channel)
        queue = await channel.get_queue(queue_name)
        async with queue.iterator() as messages:
            yield (RabbitMQMessage(message) async for message in messages)
