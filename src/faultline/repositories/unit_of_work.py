from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from uuid import UUID

import asyncpg

from faultline.repositories.database import tenant_transaction
from faultline.repositories.document_repository import DocumentRepository
from faultline.repositories.interfaces import UnitOfWork, UnitOfWorkFactoryInterface
from faultline.repositories.member_repository import MemberRepository
from faultline.repositories.outbox_repository import OutboxRepository


class UnitOfWorkFactory(UnitOfWorkFactoryInterface):
    def __init__(self, pool: asyncpg.Pool) -> None:
        self.pool = pool

    @asynccontextmanager
    async def for_tenant(self, tenant_id: UUID) -> AsyncGenerator[UnitOfWork]:
        async with tenant_transaction(self.pool, tenant_id) as connection:
            yield UnitOfWork(
                members=MemberRepository(connection),
                documents=DocumentRepository(connection),
                outbox=OutboxRepository(connection),
            )
