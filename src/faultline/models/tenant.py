from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID


class Role(StrEnum):
    ADMIN = "admin"
    ENGINEER = "engineer"


@dataclass(frozen=True)
class Tenant:
    id: UUID
    name: str


@dataclass(frozen=True)
class Member:
    id: UUID
    tenant_id: UUID
    email: str


@dataclass(frozen=True)
class AddedMember:
    member: Member
    # Left out of repr, so the key cannot end up in a log by accident.
    access_key: str = field(repr=False)


@dataclass(frozen=True)
class Caller:
    """Who sent the request. The company's own key has no email."""

    tenant: Tenant
    role: Role
    email: str | None = None
