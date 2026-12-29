from dataclasses import dataclass

from faultline.services.auth_service import Authenticator
from faultline.services.document_service import DocumentService
from faultline.services.member_service import MemberService


@dataclass(frozen=True)
class AppServices:
    """What the middleware and the controllers may use."""

    authenticator: Authenticator
    members: MemberService
    documents: DocumentService
