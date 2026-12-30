import asyncio
import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import aio_pika
from aio_pika.abc import AbstractExchange
from aio_pika.exceptions import AMQPError, DeliveryError

from faultline.messaging.event_publisher import BrokerUnavailable, EventPublisher, EventRefused
from faultline.models.events import DocumentUploaded, StoredEvent

EXCHANGE = "faultline.events"
EXTRACT_QUEUE = "documents.extract"
PUBLISH_TIMEOUT_SECONDS = 5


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


@asynccontextmanager
async def open_event_publisher(
    url: str, exchange_name: str = EXCHANGE, extract_queue: str = EXTRACT_QUEUE
) -> AsyncGenerator[RabbitMQEventPublisher]:
    async with await aio_pika.connect_robust(url) as connection:
        channel = await connection.channel(publisher_confirms=True, on_return_raises=True)
        exchange = await channel.declare_exchange(
            exchange_name, aio_pika.ExchangeType.TOPIC, durable=True
        )
        # Declared here too, so an event sent before the first worker starts has a place to wait.
        queue = await channel.declare_queue(
            extract_queue, durable=True, arguments={"x-queue-type": "quorum"}
        )
        await queue.bind(exchange, routing_key=DocumentUploaded.event_type)
        yield RabbitMQEventPublisher(exchange)
