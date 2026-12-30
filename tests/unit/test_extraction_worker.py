from uuid import uuid4

import pytest
from support.memory_message import MemoryMessage

from faultline.extraction.text_extractor import ExtractionCrashed
from faultline.models.document import FailureReason
from faultline.models.events import DocumentUploaded
from faultline.services.extraction_service import ExtractionService
from faultline.services.extraction_worker import ExtractionWorker


class ScriptedService(ExtractionService):
    """Fails with each of these errors in turn, and then works."""

    def __init__(self, *errors: Exception) -> None:
        self.errors = list(errors)
        self.calls: list[str] = []

    async def extract(self, event: DocumentUploaded) -> None:
        self.calls.append("extract")
        if self.errors:
            raise self.errors.pop(0)

    async def give_up(self, event: DocumentUploaded, reason: FailureReason) -> None:
        self.calls.append(f"give_up: {reason.name}")


@pytest.fixture
def event():
    return DocumentUploaded(tenant_id=uuid4(), document_id=uuid4(), object_key="a/b")


@pytest.fixture
def message(event):
    return MemoryMessage(event.payload())


@pytest.fixture
def pauses():
    return []


@pytest.fixture
def worker_for(pauses):
    async def sleep(seconds: float) -> None:
        pauses.append(seconds)

    def create(service: ExtractionService) -> ExtractionWorker:
        return ExtractionWorker(service, outages=(ConnectionError,), max_attempts=3, sleep=sleep)

    return create


def outage():
    return ConnectionError("The object store is down")


def crash():
    return ExtractionCrashed("Nobody knows why")


async def test_a_finished_document_is_acknowledged_once(worker_for, event, message, pauses):
    service = ScriptedService()

    await worker_for(service).handle(event, message)

    assert service.calls == ["extract"]
    assert message.answers == ["ack"]
    assert pauses == []


async def test_during_an_outage_it_waits_longer_each_time(worker_for, event, message, pauses):
    service = ScriptedService(*[outage()] * 7)

    await worker_for(service).handle(event, message)

    assert pauses == [1, 2, 4, 8, 16, 30, 30]
    assert message.answers == ["ack"]
    assert set(service.calls) == {"extract"}


async def test_after_three_crashes_it_gives_up(worker_for, event, message, pauses):
    service = ScriptedService(*[crash()] * 5)

    await worker_for(service).handle(event, message)

    assert service.calls == ["extract", "extract", "extract", "give_up: UNKNOWN"]
    assert message.answers == ["dead_letter"]
    assert pauses == [1, 2]


async def test_an_unexpected_error_counts_as_a_crash(worker_for, event, message):
    service = ScriptedService(*[KeyError("surprise")] * 5)

    await worker_for(service).handle(event, message)

    assert message.answers == ["dead_letter"]


async def test_one_crash_is_forgiven(worker_for, event, message):
    service = ScriptedService(crash())

    await worker_for(service).handle(event, message)

    assert message.answers == ["ack"]


async def test_an_outage_is_never_blamed_on_the_file(worker_for, event, message):
    service = ScriptedService(crash(), outage(), outage(), outage(), crash())

    await worker_for(service).handle(event, message)

    assert message.answers == ["ack"]


async def test_a_message_without_sense_does_not_stop_the_worker(worker_for, message):
    nonsense = MemoryMessage({"hello": "world"})
    service = ScriptedService()

    async def messages():
        yield nonsense
        yield message

    await worker_for(service).run(messages())

    assert nonsense.answers == ["dead_letter"]
    assert message.answers == ["ack"]
