from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from faultline.models.tables import MemberTable
from faultline.repositories.unit_of_work import tenant_transaction


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT access_key_hash FROM members",
        "SELECT * FROM tenants",
        "UPDATE members SET email = 'other@example.com'",
        "DELETE FROM members",
    ],
)
async def test_the_api_role_cannot_do_more_than_it_needs(sessions, company, statement):
    with pytest.raises(DBAPIError, match="permission denied"):
        async with tenant_transaction(sessions, company.tenant.id) as session:
            await session.execute(text(statement))


async def test_a_tenant_cannot_write_into_another_tenant(sessions, new_company):
    first, second = await new_company(), await new_company()

    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_transaction(sessions, first.tenant.id) as session:
            session.add(
                MemberTable(
                    id=uuid4(),
                    tenant_id=second.tenant.id,
                    email="spy@example.com",
                    access_key_hash=str(uuid4()),
                )
            )


async def test_without_a_tenant_nothing_is_visible(sessions, company):
    await company.client.post("/api/v1/organization/members", json={"email": "sara@example.com"})

    async with sessions() as session:
        assert (await session.execute(text("SELECT id FROM members"))).all() == []
