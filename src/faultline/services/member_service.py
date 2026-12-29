from uuid import UUID, uuid4

from faultline.models.errors import MemberNotFound, NotAllowed
from faultline.models.tenant import AddedMember, Caller, Member, Role
from faultline.repositories.interfaces import UnitOfWorkFactoryInterface
from faultline.services.access_keys import hash_access_key, new_access_key


class MemberService:
    def __init__(self, unit_of_work: UnitOfWorkFactoryInterface) -> None:
        self.unit_of_work = unit_of_work

    async def add(self, caller: Caller, email: str) -> AddedMember:
        """The key is returned once. Only its hash is kept."""
        self.require_admin(caller)
        member = Member(uuid4(), caller.tenant.id, email.strip().lower())
        key = new_access_key()
        async with self.unit_of_work.for_tenant(caller.tenant.id) as work:
            await work.members.add(member, hash_access_key(key))
        return AddedMember(member, key)

    async def list_active(self, caller: Caller) -> list[Member]:
        self.require_admin(caller)
        async with self.unit_of_work.for_tenant(caller.tenant.id) as work:
            return await work.members.list_active()

    async def revoke(self, caller: Caller, member_id: UUID) -> None:
        self.require_admin(caller)
        async with self.unit_of_work.for_tenant(caller.tenant.id) as work:
            if not await work.members.revoke(member_id):
                raise MemberNotFound

    def require_admin(self, caller: Caller) -> None:
        if caller.role is not Role.ADMIN:
            raise NotAllowed
