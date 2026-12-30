from uuid import UUID

from fastapi import APIRouter, Response, status

from faultline.controllers.dependencies import CurrentCaller, Services
from faultline.schemas.v1.organization_schemas import (
    AddedMemberResponse,
    AddMemberRequest,
    MemberResponse,
    OrganizationResponse,
)

router = APIRouter(prefix="/organization", tags=["organization"])


@router.get("")
async def show_organization(caller: CurrentCaller) -> OrganizationResponse:
    return OrganizationResponse(
        id=caller.tenant.id,
        name=caller.tenant.name,
        your_role=caller.role,
        your_email=caller.email,
    )


@router.post("/members", status_code=status.HTTP_201_CREATED)
async def add_member(
    request: AddMemberRequest, response: Response, caller: CurrentCaller, services: Services
) -> AddedMemberResponse:
    added = await services.members.add(caller, request.email)
    # The key is in this response only, so nothing on the way may keep a copy.
    response.headers["Cache-Control"] = "no-store"
    return AddedMemberResponse(
        id=added.member.id, email=added.member.email, access_key=added.access_key
    )


@router.get("/members")
async def list_members(caller: CurrentCaller, services: Services) -> list[MemberResponse]:
    members = await services.members.list_active(caller)
    return [MemberResponse(id=member.id, email=member.email) for member in members]


@router.delete("/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_member(member_id: UUID, caller: CurrentCaller, services: Services) -> None:
    await services.members.revoke(caller, member_id)
