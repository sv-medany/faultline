from uuid import uuid4

import pytest
from sqlalchemy import select

from faultline.models.errors import TenantNotFound
from faultline.models.tables import MemberTable, TenantTable
from faultline.services.access_keys import new_access_key

ORGANIZATION = "/api/v1/organization"
MEMBERS = "/api/v1/organization/members"


async def add(company, email="sara@example.com"):
    response = await company.client.post(MEMBERS, json={"email": email})
    assert response.status_code == 201
    return response.json()


@pytest.mark.parametrize(
    "header",
    [None, "", "Bearer", "Bearer wrong", f"Bearer {new_access_key()}", "Basic abc", "Bearer a b"],
)
async def test_without_a_valid_key_nothing_is_reachable(client_with, header):
    client = await client_with()
    headers = {} if header is None else {"Authorization": header}

    for path in (ORGANIZATION, MEMBERS, "/", "/api/v1/not-a-route", "/health/", "//health"):
        response = await client.get(path, headers=headers)
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"


async def test_health_needs_no_key(client_with):
    assert (await (await client_with()).get("/health")).status_code == 200


async def test_the_company_key_opens_its_own_organization_as_admin(company):
    response = await company.client.get(ORGANIZATION)

    assert response.json() == {
        "id": str(company.tenant.id),
        "name": "Test company",
        "your_role": "admin",
        "your_email": None,
    }


async def test_an_added_engineer_gets_into_the_same_organization(company, client_with):
    added = await add(company, "Sara@Example.com")

    engineer = await client_with(added["access_key"])
    response = await engineer.get(ORGANIZATION)

    assert response.json()["id"] == str(company.tenant.id)
    assert response.json()["your_role"] == "engineer"
    assert response.json()["your_email"] == "sara@example.com"


async def test_an_engineer_cannot_manage_members(company, client_with):
    added = await add(company)
    engineer = await client_with(added["access_key"])

    for response in (
        await engineer.get(MEMBERS),
        await engineer.post(MEMBERS, json={"email": "friend@example.com"}),
        await engineer.delete(f"{MEMBERS}/{added['id']}"),
    ):
        assert response.status_code == 403


async def test_a_revoked_engineer_is_locked_out_at_once(company, client_with):
    added = await add(company)
    engineer = await client_with(added["access_key"])
    assert (await engineer.get(ORGANIZATION)).status_code == 200

    assert (await company.client.delete(f"{MEMBERS}/{added['id']}")).status_code == 204

    assert (await engineer.get(ORGANIZATION)).status_code == 401
    assert (await company.client.get(MEMBERS)).json() == []


async def test_a_revoked_engineer_can_come_back_with_a_new_key(company, client_with):
    first = await add(company)
    await company.client.delete(f"{MEMBERS}/{first['id']}")

    second = await add(company)

    assert (await (await client_with(first["access_key"])).get(ORGANIZATION)).status_code == 401
    assert (await (await client_with(second["access_key"])).get(ORGANIZATION)).status_code == 200


async def test_an_email_can_only_be_added_once(company):
    await add(company, "sara@example.com")

    response = await company.client.post(MEMBERS, json={"email": "SARA@example.com"})

    assert response.status_code == 409


async def test_an_invalid_email_is_refused(company):
    response = await company.client.post(MEMBERS, json={"email": "not-an-email"})

    assert response.status_code == 422


async def test_companies_cannot_see_or_revoke_each_others_engineers(new_company, client_with):
    first, second = await new_company(), await new_company()
    added = await add(first)

    assert (await second.client.get(MEMBERS)).json() == []
    assert (await second.client.delete(f"{MEMBERS}/{added['id']}")).status_code == 404
    assert (await (await client_with(added["access_key"])).get(ORGANIZATION)).status_code == 200


async def test_a_replaced_company_key_stops_the_old_one_only(company, tenants, client_with):
    engineer = await client_with((await add(company))["access_key"])

    new_key = await tenants.replace_key(company.tenant.id)

    assert (await company.client.get(ORGANIZATION)).status_code == 401
    assert (await (await client_with(new_key)).get(ORGANIZATION)).status_code == 200
    assert (await engineer.get(ORGANIZATION)).status_code == 200


async def test_a_revoked_company_key_stops_working(company, tenants):
    await tenants.revoke_key(company.tenant.id)

    assert (await company.client.get(ORGANIZATION)).status_code == 401


async def test_revoking_an_unknown_company_is_an_error(tenants):
    with pytest.raises(TenantNotFound):
        await tenants.revoke_key(uuid4())


async def test_only_hashes_are_stored(company, owner_sessions):
    added = await add(company)

    async with owner_sessions() as session:
        tenant = await session.get_one(TenantTable, company.tenant.id)
        member = await session.scalar(
            select(MemberTable).where(MemberTable.tenant_id == company.tenant.id)
        )
    assert len(tenant.api_key_hash) == len(member.access_key_hash) == 64
    assert company.api_key not in str(vars(tenant))
    assert added["access_key"] not in str(vars(member))


async def test_the_response_with_a_key_is_never_cached(company):
    response = await company.client.post(MEMBERS, json={"email": "sara@example.com"})

    assert response.headers["Cache-Control"] == "no-store"
