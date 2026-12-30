from uuid import UUID

import pytest
from sqlalchemy import event

RUNBOOK = b"# Payment gateway\nIf saved cards fail, check the token vault."


def upload(company, content=RUNBOOK):
    return company.client.post(
        "/api/v1/documents",
        files={"file": ("payments.md", content, "text/markdown")},
    )


async def test_an_upload_is_accepted_before_it_is_processed(company):
    response = await upload(company)

    assert response.status_code == 202
    assert response.json()["status"] == "pending"
    assert UUID(response.json()["document_id"])


async def test_the_original_file_is_stored_unchanged(company, store, saved_rows):
    await upload(company)

    [document] = (await saved_rows(company.tenant.id)).documents
    assert store.files == {document.object_key: RUNBOOK}
    assert document.object_key.startswith(f"{company.tenant.id}/")


async def test_the_document_and_its_event_are_saved_together(company, saved_rows):
    response = await upload(company)

    rows = await saved_rows(company.tenant.id)
    [document], [outbox_event] = rows.documents, rows.events
    assert str(document.id) == response.json()["document_id"]
    assert document.filename == "payments.md"
    assert document.content_type == "text/markdown"
    assert outbox_event.event_type == "document.uploaded"
    assert outbox_event.published_at is None
    # A reference to the file, never the file itself.
    assert outbox_event.payload == {
        "document_id": str(document.id),
        "tenant_id": str(company.tenant.id),
        "object_key": document.object_key,
    }


async def test_no_document_is_left_behind_when_the_event_cannot_be_saved(
    company, app_engine, saved_rows
):
    @event.listens_for(app_engine.sync_engine, "before_cursor_execute")
    def fail_on_outbox(conn, cursor, statement, parameters, context, executemany):
        if "INSERT INTO outbox_events" in statement:
            raise ConnectionError("The database went away")

    with pytest.raises(ConnectionError, match="The database went away"):
        await upload(company)

    assert (await saved_rows(company.tenant.id)).documents == []


async def test_nothing_is_saved_when_the_file_cannot_be_stored(company, store, saved_rows):
    store.broken = True

    with pytest.raises(ConnectionError, match="The object store is down"):
        await upload(company)

    rows = await saved_rows(company.tenant.id)
    assert rows.documents == []
    assert rows.events == []


async def test_two_uploads_with_the_same_name_do_not_overwrite_each_other(company, store):
    await upload(company, b"first")
    await upload(company, b"second")

    assert sorted(store.files.values()) == [b"first", b"second"]


@pytest.mark.parametrize(("content", "status"), [(b"", 422), (b"x" * 1025, 413)])
async def test_empty_and_oversized_files_are_refused(company, store, content, status):
    response = await upload(company, content)

    assert response.status_code == status
    assert store.files == {}


async def test_an_engineer_uploads_into_their_own_company(company, client_with, saved_rows):
    added = await company.client.post(
        "/api/v1/organization/members", json={"email": "sara@example.com"}
    )
    engineer = await client_with(added.json()["access_key"])

    response = await engineer.post("/api/v1/documents", files={"file": ("a.md", b"hello")})

    assert response.status_code == 202
    assert len((await saved_rows(company.tenant.id)).documents) == 1
