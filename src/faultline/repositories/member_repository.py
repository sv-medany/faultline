from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from faultline.models.errors import MemberAlreadyExists
from faultline.models.tables import MemberTable
from faultline.models.tenant import Member
from faultline.repositories.interfaces import MemberRepositoryInterface


class MemberRepository(MemberRepositoryInterface):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, member: Member, key_hash: str) -> None:
        self.session.add(
            MemberTable(
                id=member.id,
                tenant_id=member.tenant_id,
                email=member.email,
                access_key_hash=key_hash,
            )
        )
        try:
            await self.session.flush()
        except IntegrityError as error:
            # The index decides, so two requests at the same moment cannot both win.
            if "ix_members_active_email" in str(error.orig):
                raise MemberAlreadyExists(member.email) from error
            raise

    async def list_active(self) -> list[Member]:
        rows = await self.session.execute(
            select(MemberTable.id, MemberTable.tenant_id, MemberTable.email)
            .where(MemberTable.revoked_at.is_(None))
            .order_by(MemberTable.email)
        )
        return [Member(row.id, row.tenant_id, row.email) for row in rows]

    async def revoke(self, member_id: UUID) -> bool:
        revoked = await self.session.scalar(
            update(MemberTable)
            .where(MemberTable.id == member_id, MemberTable.revoked_at.is_(None))
            .values(revoked_at=func.now())
            .returning(MemberTable.id)
        )
        return revoked is not None
