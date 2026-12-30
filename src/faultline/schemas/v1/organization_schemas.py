from uuid import UUID

from pydantic import BaseModel, EmailStr

from faultline.models.tenant import Role


class OrganizationResponse(BaseModel):
    id: UUID
    name: str
    your_role: Role
    your_email: str | None


class AddMemberRequest(BaseModel):
    email: EmailStr


class MemberResponse(BaseModel):
    id: UUID
    email: str


class AddedMemberResponse(MemberResponse):
    access_key: str
