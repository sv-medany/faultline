from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from faultline.repositories.document_repository import DocumentRepository
from faultline.repositories.interfaces import UnitOfWork, UnitOfWorkFactoryInterface
from faultline.repositories.member_repository import MemberRepository
from faultline.repositories.outbox_repository import OutboxRepository


@asynccontextmanager
async def tenant_transaction(
    sessions: async_sessionmaker[AsyncSession], tenant_id: UUID
) -> AsyncGenerator[AsyncSession]:
    """One transaction that can only see and write this tenant's rows."""
    async with sessions.begin() as session:
        # "true" ends the setting with the transaction, so a pooled connection never leaks it.
        await session.execute(
            text("SELECT set_config('app.tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )
        yield session


class UnitOfWorkFactory(UnitOfWorkFactoryInterface):
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self.sessions = sessions

    @asynccontextmanager
    async def for_tenant(self, tenant_id: UUID) -> AsyncGenerator[UnitOfWork]:
        async with tenant_transaction(self.sessions, tenant_id) as session:
            yield UnitOfWork(
                members=MemberRepository(session),
                documents=DocumentRepository(session),
                outbox=OutboxRepository(session),
            )
