"""Safe API exception handlers."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.app.core.logger import get_logger


logger = get_logger("api.errors")


async def validation_error_handler(
    request: Request,
    exc: RequestValidationError
) -> JSONResponse:

    logger.warning("api_validation_failed")

    return JSONResponse(
        status_code=422,
        content={
            "detail": "Invalid request data"
        }
    )


async def internal_error_handler(
    request: Request,
    exc: Exception
) -> JSONResponse:

    logger.error("api_internal_error")

    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error"
        }
    )
