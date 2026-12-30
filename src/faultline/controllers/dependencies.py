from typing import Annotated

from fastapi import Depends, Request

from faultline.core.app_services import AppServices
from faultline.models.tenant import Caller


def get_services(request: Request) -> AppServices:
    return request.app.state.services


def get_caller(request: Request) -> Caller:
    """AuthMiddleware put it there. Without it this fails, which is safer than guessing."""
    return request.state.caller


Services = Annotated[AppServices, Depends(get_services)]
CurrentCaller = Annotated[Caller, Depends(get_caller)]
