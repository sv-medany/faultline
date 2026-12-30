import json
from uuid import uuid4

import aio_pika
import pytest

from faultline.core.settings import Settings
from faultline.messaging.event_publisher import EventRefused
from faultline.messaging.rabbitmq import open_event_publisher
from faultline.models.events import StoredEvent


@pytest.fixture
async def queue_name():
    """Names of its own, so a test never takes messages from the real queue."""
    name = f"test-{uuid4()}"
    yield name
    async with await aio_pika.connect(Settings().rabbitmq_url) as connection:
        channel = await connection.channel()
        await channel.queue_delete(name)
        await channel.exchange_delete(name)


@pytest.fixture
async def publisher(queue_name):
    url = Settings().rabbitmq_url
    async with open_event_publisher(url, queue_name, queue_name) as publisher:
        yield publisher


def event_of_type(event_type: str) -> StoredEvent:
    return StoredEvent(42, uuid4(), event_type, {"document_id": "7"})


async def test_an_event_reaches_the_extract_queue(publisher, queue_name):
    await publisher.publish(event_of_type("document.uploaded"))

    async with await aio_pika.connect(Settings().rabbitmq_url) as connection:
        queue = await (await connection.channel()).get_queue(queue_name)
        message = await queue.get(timeout=5)
        await message.ack()

    assert json.loads(message.body) == {"document_id": "7"}
    assert message.message_id == "42"
    assert message.type == "document.uploaded"
    assert message.delivery_mode == aio_pika.DeliveryMode.PERSISTENT


async def test_an_event_that_no_queue_wants_is_refused(publisher):
    with pytest.raises(EventRefused):
        await publisher.publish(event_of_type("unknown.event"))
