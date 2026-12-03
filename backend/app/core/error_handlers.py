import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException


logger = logging.getLogger(__name__)


def get_error_request_id(request: Request):
    return getattr(
        request.state,
        "request_id",
        None,
    )


async def http_exception_handler(
    request: Request,
    exc: HTTPException,
):

    return JSONResponse(
        status_code=exc.status_code,
        headers=exc.headers,
        content={
            "detail": exc.detail,
            "request_id": get_error_request_id(request),
        },
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
):

    errors = [
        {
            "loc": list(error["loc"]),
            "msg": error["msg"],
            "type": error["type"],
        }
        for error in exc.errors()
    ]

    return JSONResponse(
        status_code=422,
        content={
            "detail": errors,
            "request_id": get_error_request_id(request),
        },
    )


async def database_exception_handler(
    request: Request,
    exc: SQLAlchemyError,
):

    logger.error(
        "database_error error_type=%s",
        type(exc).__name__,
    )

    return JSONResponse(
        status_code=503,
        content={
            "detail": "Database operation unavailable",
            "request_id": get_error_request_id(request),
        },
    )


async def unexpected_exception_handler(
    request: Request,
    exc: Exception,
):

    logger.error(
        "unexpected_error error_type=%s request_id=%s",
        type(exc).__name__,
        get_error_request_id(request),
    )

    return JSONResponse(
        status_code=500,
        content={
            "detail": "An unexpected error occurred",
            "request_id": get_error_request_id(request),
        },
    )


def register_exception_handlers(
    app: FastAPI,
) -> None:

    app.add_exception_handler(
        HTTPException,
        http_exception_handler,
    )

    app.add_exception_handler(
        RequestValidationError,
        validation_exception_handler,
    )

    app.add_exception_handler(
        SQLAlchemyError,
        database_exception_handler,
    )

    app.add_exception_handler(
        Exception,
        unexpected_exception_handler,
    )
