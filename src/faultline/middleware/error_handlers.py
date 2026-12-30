from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from faultline.models.errors import (
    DocumentNotFound,
    EmptyFile,
    FileTooBig,
    MemberAlreadyExists,
    MemberNotFound,
    NotAllowed,
    RequestRefused,
)

STATUS_CODES: dict[type[RequestRefused], int] = {
    NotAllowed: status.HTTP_403_FORBIDDEN,
    MemberNotFound: status.HTTP_404_NOT_FOUND,
    DocumentNotFound: status.HTTP_404_NOT_FOUND,
    MemberAlreadyExists: status.HTTP_409_CONFLICT,
    EmptyFile: status.HTTP_422_UNPROCESSABLE_CONTENT,
    FileTooBig: status.HTTP_413_CONTENT_TOO_LARGE,
}


async def request_refused(request: Request, error: Exception) -> JSONResponse:
    code = next(
        (code for kind, code in STATUS_CODES.items() if isinstance(error, kind)),
        status.HTTP_400_BAD_REQUEST,
    )
    return JSONResponse({"detail": str(error)}, code)


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestRefused, request_refused)
