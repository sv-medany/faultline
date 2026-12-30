from contextlib import AsyncExitStack
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from support.company import Company
from support.memory_object_store import MemoryObjectStore
from support.saved_rows import SavedRows

from faultline.core.app_services import AppServices
from faultline.core.settings import Settings
from faultline.main import create_app
from faultline.models.tables import DocumentTable, OutboxEventTable
from faultline.repositories.caller_repository import CallerRepository
from faultline.repositories.tenant_repository import TenantRepository
from faultline.repositories.unit_of_work import UnitOfWorkFactory
from faultline.services.auth_service import AccessKeyAuthenticator
from faultline.services.document_service import DocumentService
from faultline.services.member_service import MemberService
from faultline.services.tenant_service import TenantService


@pytest.fixture
async def app_engine():
    engine = create_async_engine(Settings().database_url, poolclass=NullPool)
    yield engine
    await engine.dispose()


@pytest.fixture
def sessions(app_engine):
    return async_sessionmaker(app_engine, expire_on_commit=False)


@pytest.fixture
async def owner_sessions():
    """Skips row-level security, so it cannot hide a mistake from a test."""
    engine = create_async_engine(Settings().owner_database_url, poolclass=NullPool)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


@pytest.fixture
def tenants(owner_sessions):
    return TenantService(TenantRepository(owner_sessions))


@pytest.fixture
def store():
    return MemoryObjectStore()


@pytest.fixture
def services(sessions, store):
    unit_of_work = UnitOfWorkFactory(sessions)
    return AppServices(
        authenticator=AccessKeyAuthenticator(CallerRepository(sessions)),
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
def saved_rows(owner_sessions):
    async def read(tenant_id: UUID) -> SavedRows:
        async with owner_sessions() as session:
            documents = await session.scalars(
                select(DocumentTable).where(DocumentTable.tenant_id == tenant_id)
            )
            events = await session.scalars(
                select(OutboxEventTable).where(OutboxEventTable.tenant_id == tenant_id)
            )
            return SavedRows(list(documents), list(events))

    return read
