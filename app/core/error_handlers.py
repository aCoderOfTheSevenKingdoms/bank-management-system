import logging
import uuid
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import AppError
from app.schemas.error import ErrorBody, ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)

REQUEST_ID_HEADER = "X-Request-ID"


def _get_request_id(request: Request) -> str:
    request_id = getattr(request.state, "request_id", None)
    if not request_id:
        request_id = request.headers.get(REQUEST_ID_HEADER)
    if not request_id:
        request_id = uuid.uuid4().hex
    request.state.request_id = request_id
    return request_id


def _status_code_to_name(status_code: int) -> str:
    try:
        phrase = HTTPStatus(status_code).phrase
    except ValueError:
        return f"http_{status_code}"
    return phrase.lower().replace(" ", "_").replace("-", "_")


def _json_error(
    *,
    status_code: int,
    code: str,
    message: str,
    request_id: str,
    details: object = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorBody(
            code=code,
            message=message,
            details=details,
            request_id=request_id,
        )
    )
    response_headers = {REQUEST_ID_HEADER: request_id}
    if headers:
        response_headers.update(headers)
    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder(body),
        headers=response_headers,
    )


def _validation_details(exc: RequestValidationError) -> list[ErrorDetail]:
    details: list[ErrorDetail] = []
    for error in exc.errors():
        location = [str(part) for part in error.get("loc", ())]
        details.append(
            ErrorDetail(
                field=".".join(location) if location else None,
                message=error.get("msg", "Invalid value"),
                type=error.get("type"),
            )
        )
    return details


def register_exception_handlers(app: FastAPI) -> None:
    """Register the app-wide exception handlers on ``app``."""

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        request_id = _get_request_id(request)
        log = logger.error if exc.status_code >= 500 else logger.warning
        log(
            "app_error: %s",
            exc.code,
            extra={
                "request_id": request_id,
                "status_code": exc.status_code,
                "path": request.url.path,
            },
            exc_info=exc if exc.status_code >= 500 else None,
        )
        return _json_error(
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            request_id=request_id,
            details=exc.details,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = _get_request_id(request)
        return _json_error(
            status_code=422,
            code="validation_error",
            message="Request validation failed",
            request_id=request_id,
            details=_validation_details(exc),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        request_id = _get_request_id(request)
        if isinstance(exc.detail, str):
            message = exc.detail
            details = None
        else:
            message = _status_code_to_name(exc.status_code).replace("_", " ").title()
            details = exc.detail
        return _json_error(
            status_code=exc.status_code,
            code=_status_code_to_name(exc.status_code),
            message=message,
            request_id=request_id,
            details=details,
            headers=exc.headers,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        request_id = _get_request_id(request)
        logger.error(
            "unhandled_exception",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
            },
            exc_info=exc,
        )
        return _json_error(
            status_code=500,
            code="internal_error",
            message="An unexpected error occurred",
            request_id=request_id,
        )
