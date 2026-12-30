import asyncio
from dataclasses import dataclass, field

import asyncpg
import pytest
from support.scripted_extractor import ScriptedExtractor

from faultline.core.settings import Settings
from faultline.extraction.text_extractor import UnreadableFile
from faultline.models.document import FailureReason
from faultline.models.events import DocumentUploaded
from faultline.repositories.database import open_pool
from faultline.repositories.outbox_repository import OutboxRepository
from faultline.repositories.unit_of_work import UnitOfWorkFactory
from faultline.services.extraction_service import ExtractionService

RUNBOOK = b"# Payment gateway"


@pytest.fixture
async def worker_pool():
    async with open_pool(Settings().worker_database_url) as pool:
        yield pool


@pytest.fixture
def extractor():
    return ScriptedExtractor()


@pytest.fixture
def service(worker_pool, store, extractor):
    return ExtractionService(UnitOfWorkFactory(worker_pool), store, extractor)


@pytest.fixture
async def uploaded(company, saved_rows):
    await company.client.post("/api/v1/documents", files={"file": ("a.md", RUNBOOK)})
    [document] = (await saved_rows(company.tenant.id)).documents
    return DocumentUploaded(
        tenant_id=company.tenant.id, document_id=document.id, object_key=document.object_key
    )


@pytest.fixture
def show(company, uploaded):
    async def read() -> dict:
        return (await company.client.get(f"/api/v1/documents/{uploaded.document_id}")).json()

    return read


@pytest.fixture
def extracted_events(company, saved_rows):
    async def read() -> list:
        events = (await saved_rows(company.tenant.id)).events
        return [event.payload for event in events if event.event_type == "document.extracted"]

    return read


async def test_the_text_is_saved_and_the_next_worker_is_told(
    service, uploaded, store, extractor, show, extracted_events
):
    await service.extract(uploaded)

    text_key = f"{uploaded.object_key}.txt"
    assert extractor.seen == [RUNBOOK]
    assert store.files[text_key] == b"Check the token vault."
    assert (await show())["status"] == "extracted"
    # A reference to the text, never the text itself.
    assert await extracted_events() == [
        {
            "document_id": str(uploaded.document_id),
            "tenant_id": str(uploaded.tenant_id),
            "text_key": text_key,
        }
    ]


async def test_a_repeated_event_does_no_work(service, uploaded, extractor, extracted_events):
    await service.extract(uploaded)
    await service.extract(uploaded)

    assert len(extractor.seen) == 1
    assert len(await extracted_events()) == 1


async def test_an_unreadable_file_fails_with_a_reason(
    service, uploaded, store, extractor, show, extracted_events
):
    extractor.problem = UnreadableFile(FailureReason.NEEDS_PASSWORD)

    await service.extract(uploaded)

    document = await show()
    assert document["status"] == "failed"
    assert document["failure_reason"] == "This PDF needs a password"
    assert await extracted_events() == []
    assert list(store.files) == [uploaded.object_key]


async def test_a_failed_document_is_not_tried_again(service, uploaded, extractor):
    extractor.problem = UnreadableFile(FailureReason.NEEDS_PASSWORD)

    await service.extract(uploaded)
    await service.extract(uploaded)

    assert len(extractor.seen) == 1


async def test_an_outage_changes_nothing(service, uploaded, store, show):
    store.broken = True

    with pytest.raises(ConnectionError):
        await service.extract(uploaded)

    assert (await show())["status"] == "pending"


async def test_after_a_crash_before_the_commit_it_can_start_again(
    service, uploaded, show, extracted_events, monkeypatch
):
    async def crash(*arguments):
        raise RuntimeError("crash")

    with monkeypatch.context() as patch:
        patch.setattr(OutboxRepository, "add", crash)
        with pytest.raises(RuntimeError, match="crash"):
            await service.extract(uploaded)
    # The status and the event are saved together, or not at all.
    assert (await show())["status"] == "pending"

    await service.extract(uploaded)

    assert (await show())["status"] == "extracted"
    assert len(await extracted_events()) == 1


@dataclass
class PatientExtractor(ScriptedExtractor):
    """Waits until two workers are busy with the same file."""

    both_are_busy: asyncio.Barrier = field(default_factory=lambda: asyncio.Barrier(2))

    async def extract(self, content: bytes) -> str:
        text = await super().extract(content)
        async with asyncio.timeout(5):
            await self.both_are_busy.wait()
        return text


async def test_two_workers_at_the_same_moment_tell_the_next_one_once(
    worker_pool, store, uploaded, extracted_events
):
    service = ExtractionService(UnitOfWorkFactory(worker_pool), store, PatientExtractor())

    await asyncio.gather(service.extract(uploaded), service.extract(uploaded))

    assert len(await extracted_events()) == 1


async def test_giving_up_tells_the_company(service, uploaded, show):
    await service.give_up(uploaded, FailureReason.UNKNOWN)

    document = await show()
    assert document["status"] == "failed"
    assert document["failure_reason"] == "We could not read this file"


async def test_a_company_cannot_see_another_companys_document(uploaded, new_company):
    other = await new_company()

    response = await other.client.get(f"/api/v1/documents/{uploaded.document_id}")

    assert response.status_code == 404


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT * FROM members",
        "SELECT * FROM tenants",
        "SELECT * FROM outbox_events",
        "UPDATE documents SET object_key = 'x'",
        "DELETE FROM documents",
    ],
)
async def test_the_worker_login_can_only_move_documents_along(worker_pool, statement):
    with pytest.raises(asyncpg.InsufficientPrivilegeError, match="permission denied"):
        await worker_pool.execute(statement)
