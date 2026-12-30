from uuid import uuid4

import asyncpg
import pytest

from faultline.models.document import Document
from faultline.models.tenant import Member
from faultline.repositories.database import tenant_transaction
from faultline.repositories.document_repository import DocumentRepository
from faultline.repositories.member_repository import MemberRepository


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT access_key_hash FROM members",
        "SELECT * FROM tenants",
        "UPDATE members SET email = 'other@example.com'",
        "DELETE FROM members",
        "DELETE FROM documents",
        "UPDATE outbox_events SET payload = '{}'",
    ],
)
async def test_the_api_role_cannot_do_more_than_it_needs(pool, company, statement):
    with pytest.raises(asyncpg.InsufficientPrivilegeError, match="permission denied"):
        async with tenant_transaction(pool, company.tenant.id) as connection:
            await connection.execute(statement)


async def test_a_tenant_cannot_write_into_another_tenant(pool, new_company):
    first, second = await new_company(), await new_company()

    with pytest.raises(asyncpg.InsufficientPrivilegeError, match="row-level security"):
        async with tenant_transaction(pool, first.tenant.id) as connection:
            spy = Member(uuid4(), second.tenant.id, "spy@example.com")
            await MemberRepository(connection).add(spy, str(uuid4()))


async def test_without_a_tenant_nothing_is_visible(pool, company):
    await company.client.post("/api/v1/organization/members", json={"email": "sara@example.com"})

    assert await pool.fetch("SELECT id FROM members") == []


async def test_the_tenant_does_not_stay_on_the_connection(pool, company):
    await company.client.post("/api/v1/organization/members", json={"email": "sara@example.com"})

    async with pool.acquire() as connection:
        async with connection.transaction():
            await connection.execute(
                "SELECT set_config('app.tenant_id', $1, true)", str(company.tenant.id)
            )
            assert len(await connection.fetch("SELECT id FROM members")) == 1
        assert await connection.fetch("SELECT id FROM members") == []


def document_for(tenant_id):
    return Document(uuid4(), tenant_id, "secret.md", "text/markdown", f"{tenant_id}/{uuid4()}")


async def test_a_tenant_cannot_read_another_tenants_documents(pool, new_company):
    first, second = await new_company(), await new_company()
    async with tenant_transaction(pool, first.tenant.id) as connection:
        await DocumentRepository(connection).add(document_for(first.tenant.id))

    async with tenant_transaction(pool, first.tenant.id) as connection:
        assert len(await connection.fetch("SELECT id FROM documents")) == 1
    async with tenant_transaction(pool, second.tenant.id) as connection:
        assert await connection.fetch("SELECT id FROM documents") == []


async def test_a_tenant_cannot_write_a_document_into_another_tenant(pool, new_company):
    first, second = await new_company(), await new_company()

    with pytest.raises(asyncpg.InsufficientPrivilegeError, match="row-level security"):
        async with tenant_transaction(pool, first.tenant.id) as connection:
            await DocumentRepository(connection).add(document_for(second.tenant.id))


async def test_a_value_can_never_become_a_command(company):
    attack = "'); DROP TABLE documents; --"

    response = await company.client.post("/api/v1/documents", files={"file": (attack, b"hello")})
    again = await company.client.post("/api/v1/documents", files={"file": ("a.md", b"hello")})

    assert (response.status_code, again.status_code) == (202, 202)
