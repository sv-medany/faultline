import asyncio
from contextlib import AsyncExitStack
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import UUID

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from support.company import Company
from support.memory_object_store import MemoryObjectStore
from support.saved_rows import SavedRows

from faultline.core.app_services import AppServices
from faultline.core.settings import Settings
from faultline.main import create_app
from faultline.repositories.caller_repository import CallerRepository
from faultline.repositories.database import open_pool
from faultline.repositories.tenant_repository import TenantRepository
from faultline.repositories.unit_of_work import UnitOfWorkFactory
from faultline.services.auth_service import AccessKeyAuthenticator
from faultline.services.document_service import DocumentService
from faultline.services.member_service import MemberService
from faultline.services.tenant_service import TenantService

TEST_DATABASE = "faultline_test"


@pytest.fixture(scope="session", autouse=True)
def test_database():
    """Tests get a database of their own, so they never touch what you uploaded while trying it."""
    settings = Settings()
    asyncio.run(recreate_database(settings.owner_database_url))
    with pytest.MonkeyPatch.context() as patch:
        for name in (
            "database_url",
            "owner_database_url",
            "relay_database_url",
            "worker_database_url",
        ):
            url = urlsplit(getattr(settings, name))._replace(path=f"/{TEST_DATABASE}")
            patch.setenv(f"FAULTLINE_{name.upper()}", url.geturl())
        command.upgrade(Config("alembic.ini"), "head")
        yield


async def recreate_database(owner_url: str) -> None:
    connection = await asyncpg.connect(owner_url)
    await connection.execute(f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)")
    await connection.execute(f"CREATE DATABASE {TEST_DATABASE}")
    await connection.close()


@pytest.fixture
async def pool():
    async with open_pool(Settings().database_url) as pool:
        yield pool


@pytest.fixture
async def owner_pool():
    """Skips row-level security, so it cannot hide a mistake from a test."""
    async with open_pool(Settings().owner_database_url) as pool:
        yield pool


@pytest.fixture
def tenants(owner_pool):
    return TenantService(TenantRepository(owner_pool))


@pytest.fixture
def store():
    return MemoryObjectStore()


@pytest.fixture
def services(pool, store):
    unit_of_work = UnitOfWorkFactory(pool)
    return AppServices(
        authenticator=AccessKeyAuthenticator(CallerRepository(pool)),
        members=MemberService(unit_of_work),
        documents=DocumentService(store, unit_of_work, max_upload_bytes=1024),
    )


@pytest.fixture
async def client_with(services):
    """Opens a client that sends the given access key, or none."""
    app = create_app(services)
    async with AsyncExitStack() as clients:

        async def open_client(key: str | None = None) -> AsyncClient:
            headers = {"Authorization": f"Bearer {key}"} if key else {}
            client = AsyncClient(
                transport=ASGITransport(app), base_url="http://test", headers=headers
            )
            return await clients.enter_async_context(client)

        yield open_client


@pytest.fixture
def new_company(tenants, client_with):
    async def create() -> Company:
        tenant, key = await tenants.create("Test company")
        return Company(tenant, key, await client_with(key))

    return create


@pytest.fixture
async def company(new_company):
    return await new_company()


@pytest.fixture
def saved_rows(owner_pool):
    async def read(tenant_id: UUID) -> SavedRows:
        documents = await owner_pool.fetch(
            "SELECT * FROM documents WHERE tenant_id = $1", tenant_id
        )
        events = await owner_pool.fetch(
            "SELECT * FROM outbox_events WHERE tenant_id = $1", tenant_id
        )
        return SavedRows(
            documents=[SimpleNamespace(**row) for row in documents],
            events=[SimpleNamespace(**row) for row in events],
        )

    return read
