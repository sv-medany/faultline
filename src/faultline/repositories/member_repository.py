from uuid import UUID

import asyncpg

from faultline.models.errors import MemberAlreadyExists
from faultline.models.tenant import Member
from faultline.repositories.database import Connection
from faultline.repositories.interfaces import MemberRepositoryInterface


class MemberRepository(MemberRepositoryInterface):
    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    async def add(self, member: Member, key_hash: str) -> None:
        try:
            await self.connection.execute(
                """
                INSERT INTO members (id, tenant_id, email, access_key_hash)
                VALUES ($1, $2, $3, $4)
                """,
                member.id,
                member.tenant_id,
                member.email,
                key_hash,
            )
        except asyncpg.UniqueViolationError as error:
            # The index decides, so two requests at the same moment cannot both win.
            if error.as_dict().get("constraint_name") == "ix_members_active_email":
                raise MemberAlreadyExists(member.email) from error
            raise

    async def list_active(self) -> list[Member]:
        # Row-level security limits this to the tenant of the transaction.
        rows = await self.connection.fetch(
            """
            SELECT id, tenant_id, email
            FROM members
            WHERE revoked_at IS NULL
            ORDER BY email
            """
        )
        return [Member(row["id"], row["tenant_id"], row["email"]) for row in rows]

    async def revoke(self, member_id: UUID) -> bool:
        revoked = await self.connection.fetchval(
            """
            UPDATE members
            SET revoked_at = now()
            WHERE id = $1 AND revoked_at IS NULL
            RETURNING id
            """,
            member_id,
        )
        return revoked is not None
