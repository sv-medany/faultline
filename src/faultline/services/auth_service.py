from abc import ABC, abstractmethod

from faultline.models.tenant import Caller
from faultline.repositories.interfaces import CallerRepositoryInterface
from faultline.services.access_keys import hash_access_key


class Authenticator(ABC):
    """A cloud login service would be another version of this class."""

    @abstractmethod
    async def authenticate(self, credential: str) -> Caller | None: ...


class AccessKeyAuthenticator(Authenticator):
    def __init__(self, callers: CallerRepositoryInterface) -> None:
        self.callers = callers

    async def authenticate(self, credential: str) -> Caller | None:
        return await self.callers.find_by_key_hash(hash_access_key(credential))
