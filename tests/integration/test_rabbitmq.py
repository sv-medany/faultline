import asyncio
import json
from uuid import uuid4

import aio_pika
import pytest

from faultline.core.settings import Settings
from faultline.messaging.event_publisher import EventRefused
from faultline.messaging.rabbitmq import Topology, open_event_publisher, open_messages
from faultline.models.events import StoredEvent


@pytest.fixture
async def topology():
    """Names of its own, so a test never takes messages from the real queues."""
    prefix = f"test-{uuid4()}"
    topology = Topology(
        exchange=f"{prefix}.events",
        extract_queue=f"{prefix}.extract",
        embed_queue=f"{prefix}.embed",
        dead_exchange=f"{prefix}.dead-exchange",
        dead_queue=f"{prefix}.dead",
    )
    yield topology
    async with await aio_pika.connect(Settings().rabbitmq_url) as connection:
        channel = await connection.channel()
        for queue in (topology.extract_queue, topology.embed_queue, topology.dead_queue):
            await channel.queue_delete(queue)
        for exchange in (topology.exchange, topology.dead_exchange):
            await channel.exchange_delete(exchange)


@pytest.fixture
async def publisher(topology):
    async with open_event_publisher(Settings().rabbitmq_url, topology) as publisher:
        yield publisher


@pytest.fixture
def next_message():
    async def read(queue_name: str, timeout_seconds: float = 5):
        async with await aio_pika.connect(Settings().rabbitmq_url) as connection:
            queue = await (await connection.channel()).get_queue(queue_name)
            async with asyncio.timeout(timeout_seconds), queue.iterator() as messages:
                message = await anext(messages)
                await message.ack()
                return message

    return read


def event_of_type(event_type: str) -> StoredEvent:
    return StoredEvent(42, uuid4(), event_type, {"document_id": "7"})


async def test_an_event_reaches_the_extract_queue(publisher, topology, next_message):
    await publisher.publish(event_of_type("document.uploaded"))

    message = await next_message(topology.extract_queue)

    assert json.loads(message.body) == {"document_id": "7"}
    assert message.message_id == "42"
    assert message.type == "document.uploaded"
    assert message.delivery_mode == aio_pika.DeliveryMode.PERSISTENT


async def test_an_extracted_document_waits_for_the_embedding_worker(
    publisher, topology, next_message
):
    await publisher.publish(event_of_type("document.extracted"))

    assert (await next_message(topology.embed_queue)).type == "document.extracted"


async def test_an_event_that_no_queue_wants_is_refused(publisher):
    with pytest.raises(EventRefused):
        await publisher.publish(event_of_type("unknown.event"))


async def test_a_message_without_an_ack_goes_to_another_worker(publisher, topology):
    url = Settings().rabbitmq_url
    await publisher.publish(event_of_type("document.uploaded"))

    async with open_messages(url, topology.extract_queue, topology) as messages:
        first = await anext(messages)
    # The first worker is gone and never said that it was done.
    async with open_messages(url, topology.extract_queue, topology) as messages:
        async with asyncio.timeout(5):
            second = await anext(messages)
        await second.ack()

    assert first.payload() == second.payload() == {"document_id": "7"}


async def test_a_worker_holds_one_message_at_a_time(publisher, topology):
    url = Settings().rabbitmq_url
    for number in range(2):
        await publisher.publish(
            StoredEvent(number, uuid4(), "document.uploaded", {"number": number})
        )

    async with (
        open_messages(url, topology.extract_queue, topology) as busy,
        open_messages(url, topology.extract_queue, topology) as idle,
    ):
        async with asyncio.timeout(5):
            held = [await anext(busy), await anext(idle)]
        for message in held:
            await message.ack()

    assert sorted(message.payload()["number"] for message in held) == [0, 1]


async def test_a_dead_letter_is_kept_for_us(publisher, topology, next_message):
    await publisher.publish(event_of_type("document.uploaded"))

    async with open_messages(Settings().rabbitmq_url, topology.extract_queue, topology) as messages:
        await (await anext(messages)).dead_letter()

    assert json.loads((await next_message(topology.dead_queue)).body) == {"document_id": "7"}
