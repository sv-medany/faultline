import asyncpg
import pytest
from support.memory_event_publisher import MemoryEventPublisher

from faultline.core.settings import Settings
from faultline.models.events import BatchResult
from faultline.repositories.database import open_pool
from faultline.repositories.unsent_event_repository import (
    RelayTransactionFactory,
    UnsentEventRepository,
)
from faultline.services.relay_service import RelayService


@pytest.fixture
async def relay_pool():
    async with open_pool(Settings().relay_database_url) as pool:
        yield pool


@pytest.fixture
def transactions(relay_pool):
    return RelayTransactionFactory(relay_pool)


@pytest.fixture
def publisher():
    return MemoryEventPublisher()


@pytest.fixture
def relay(transactions, publisher):
    return RelayService(transactions, publisher, batch_size=10, max_attempts=3)


@pytest.fixture(autouse=True)
async def empty_outbox(owner_pool):
    await owner_pool.execute("DELETE FROM outbox_events")


@pytest.fixture
def add_events(owner_pool):
    async def add(company, count: int) -> list[int]:
        return [
            await owner_pool.fetchval(
                """
                INSERT INTO outbox_events (tenant_id, event_type, payload)
                VALUES ($1, 'document.uploaded', $2)
                RETURNING id
                """,
                company.tenant.id,
                {"document_id": str(number)},
            )
            for number in range(count)
        ]

    return add


@pytest.fixture
def read_event(owner_pool):
    async def read(event_id: int) -> asyncpg.Record:
        return await owner_pool.fetchrow("SELECT * FROM outbox_events WHERE id = $1", event_id)

    return read


@pytest.fixture
def unsent(owner_pool):
    async def read() -> list[int]:
        rows = await owner_pool.fetch(
            "SELECT id FROM outbox_events WHERE published_at IS NULL ORDER BY id"
        )
        return [row["id"] for row in rows]

    return read


# Part 1: claim


async def test_claim_returns_the_whole_event(transactions, company, add_events):
    [event_id] = await add_events(company, 1)

    async with transactions.start() as events:
        [event] = await events.claim(10)

    assert event.id == event_id
    assert event.tenant_id == company.tenant.id
    assert event.event_type == "document.uploaded"
    assert event.payload == {"document_id": "0"}


async def test_claim_takes_turns_between_companies(transactions, new_company, add_events):
    big, small = await new_company(), await new_company()
    first, second, third, *rest = await add_events(big, 100)
    small_first, small_second = await add_events(small, 2)

    async with transactions.start() as events:
        claimed = [event.id for event in await events.claim(5)]

    assert claimed == [first, small_first, second, small_second, third]


async def test_claim_skips_events_that_are_sent_or_set_aside(
    transactions, company, add_events, owner_pool
):
    sent, failed, waiting = await add_events(company, 3)
    await owner_pool.execute("UPDATE outbox_events SET published_at = now() WHERE id = $1", sent)
    await owner_pool.execute("UPDATE outbox_events SET failed_at = now() WHERE id = $1", failed)

    async with transactions.start() as events:
        assert [event.id for event in await events.claim(10)] == [waiting]


async def test_two_relays_never_hold_the_same_event(transactions, company, add_events):
    ids = await add_events(company, 6)

    async with transactions.start() as first, transactions.start() as second:
        held_by_first = [event.id for event in await first.claim(3)]
        held_by_second = [event.id for event in await second.claim(3)]

    assert held_by_first == ids[:3]
    assert held_by_second == ids[3:]


async def test_events_of_a_crashed_relay_are_free_again(transactions, company, add_events):
    ids = await add_events(company, 2)

    with pytest.raises(RuntimeError, match="crash"):
        async with transactions.start() as events:
            await events.claim(10)
            raise RuntimeError("crash")

    async with transactions.start() as events:
        assert [event.id for event in await events.claim(10)] == ids


# Part 2: publish_batch


async def test_events_are_sent_once(relay, publisher, company, add_events, unsent):
    ids = await add_events(company, 3)

    assert await relay.publish_batch() == BatchResult(sent=3)
    assert await relay.publish_batch() == BatchResult()

    assert publisher.published == ids
    assert await unsent() == []


async def test_a_batch_has_a_limit(relay, publisher, company, add_events):
    await add_events(company, 15)

    assert (await relay.publish_batch()).sent == 10
    assert (await relay.publish_batch()).sent == 5


async def test_when_the_broker_goes_down_only_the_sent_events_are_marked(
    relay, publisher, company, add_events, unsent, read_event
):
    ids = await add_events(company, 5)
    publisher.capacity = 2

    assert await relay.publish_batch() == BatchResult(sent=2, broker_unavailable=True)
    assert await unsent() == ids[2:]
    # The outage was not the event's fault.
    assert (await read_event(ids[2]))["attempts"] == 0

    publisher.capacity = None
    assert await relay.publish_batch() == BatchResult(sent=3)
    assert publisher.published == ids


async def test_a_refused_event_does_not_stop_the_others(
    relay, publisher, company, add_events, read_event
):
    poison, *healthy = await add_events(company, 3)
    publisher.refused = {poison}

    assert await relay.publish_batch() == BatchResult(sent=2, refused=1)

    assert publisher.published == healthy
    event = await read_event(poison)
    assert event["attempts"] == 1
    assert event["published_at"] is None
    assert event["failed_at"] is None


async def test_an_event_that_is_always_refused_is_set_aside(
    relay, publisher, company, add_events, read_event
):
    [poison] = await add_events(company, 1)
    publisher.refused = {poison}

    results = [await relay.publish_batch() for attempt in range(3)]

    assert results == [BatchResult(refused=1)] * 3
    assert await relay.publish_batch() == BatchResult()

    event = await read_event(poison)
    assert event["attempts"] == 3
    assert event["failed_at"] is not None


async def test_a_crash_before_marking_sends_the_events_again(
    relay, publisher, company, add_events, monkeypatch
):
    ids = await add_events(company, 2)

    async def crash(*arguments):
        raise RuntimeError("crash")

    with monkeypatch.context() as patch:
        patch.setattr(UnsentEventRepository, "mark_published", crash)
        with pytest.raises(RuntimeError, match="crash"):
            await relay.publish_batch()

    await relay.publish_batch()

    # The first one went out twice, with the same ID. Every worker must recognise a repeated event.
    assert publisher.published.count(ids[0]) == 2
    assert publisher.published[-2:] == ids


# The relay's database login


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT * FROM documents",
        "SELECT * FROM members",
        "SELECT * FROM tenants",
        "UPDATE outbox_events SET payload = '{}'",
        "DELETE FROM outbox_events",
    ],
)
async def test_the_relay_login_reaches_nothing_but_the_outbox(relay_pool, statement):
    with pytest.raises(asyncpg.InsufficientPrivilegeError, match="permission denied"):
        await relay_pool.execute(statement)
