from fastapi import status
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

# Everything else needs a key, so a new route is protected even if nobody thinks about it.
OPEN_PATHS = {"/health", "/docs", "/openapi.json"}


class AuthMiddleware:
    """Finds out who is calling before any controller runs."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan" or scope["path"] in OPEN_PATHS:
            await self.app(scope, receive, send)
            return

        authenticator = scope["app"].state.services.authenticator
        credential = read_bearer(Headers(scope=scope))
        caller = await authenticator.authenticate(credential) if credential else None
        if caller is None:
            refusal = JSONResponse(
                {"detail": "A valid access key is required"},
                status.HTTP_401_UNAUTHORIZED,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await refusal(scope, receive, send)
            return

        scope.setdefault("state", {})["caller"] = caller
        await self.app(scope, receive, send)


def read_bearer(headers: Headers) -> str | None:
    match headers.get("authorization", "").split():
        case [scheme, credential] if scheme.lower() == "bearer":
            return credential
    return None
