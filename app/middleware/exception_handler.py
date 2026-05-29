"""
exception_handler.py — Global Exception Handling Middleware

This middleware catches ALL exceptions raised anywhere in the application
and converts them into consistent, structured JSON error responses.

Why centralized exception handling?
  - Without this, unhandled exceptions return ugly HTML 500 pages
  - All errors follow the same ErrorResponse shape — clients can rely on it
  - Logging happens in ONE place — no scattered try/catch with logger.error()
  - HTTP status codes are assigned correctly per exception type

Flow:
  Client → Route → Service → [Exception raised]
                            ↓
                     This middleware catches it
                            ↓
           Logs it + Returns structured ErrorResponse JSON

FastAPI uses @app.exception_handler() decorators to register these handlers.
They are registered in main.py during app startup.
"""

import traceback
from fastapi import Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from app.utils.exceptions import (
    AppBaseException,
    ValidationException,
    NewRelicAuthException,
    NewRelicTimeoutException,
    NewRelicAPIException,
    LogsNotFoundException,
    SnapshotGenerationException,
)
from app.utils.logger import get_logger

logger = get_logger(__name__)


def _build_error_response(
    status_code: int,
    error: str,
    message: str,
    detail: str | None = None,
) -> JSONResponse:
    """
    Helper to build a standardized JSONResponse for all error cases.

    Args:
        status_code (int): HTTP status code (400, 404, 500, etc.)
        error (str): Short error type string (e.g., "ValidationException")
        message (str): Human-readable error description.
        detail (str | None): Technical detail for debugging.

    Returns:
        JSONResponse: Properly formatted error response.
    """
    return JSONResponse(
        status_code=status_code,
        content={
            "error": error,
            "message": message,
            "detail": detail,
        }
    )


# ─── FastAPI Request Validation Errors (Pydantic) ──────────────────────────────

async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """
    Handles Pydantic/FastAPI model validation failures.
    Triggered when request body fields are missing, wrong type, or fail @field_validator.

    Returns HTTP 422 Unprocessable Entity with field-level error details.

    Example error detail:
    [
        {"loc": ["body", "serviceName"], "msg": "field required", "type": "missing"}
    ]
    """
    # jsonable_encoder converts any non-JSON-serializable objects (e.g. ValueError) to strings.
    # We also strip the 'url' key (pydantic docs link) that adds noise to error output.
    raw_errors = exc.errors()
    errors = jsonable_encoder(
        [{k: v for k, v in err.items() if k != "url"} for err in raw_errors]
    )
    logger.warning(
        f"Request validation error | Path: {request.url.path} | "
        f"Errors: {errors}"
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "RequestValidationError",
            "message": "Request body validation failed. Check the 'detail' field for field-level errors.",
            "detail": errors,
        }
    )


# ─── Custom App Exceptions → HTTP Status Mapping ────────────────────────────────

async def app_exception_handler(request: Request, exc: AppBaseException) -> JSONResponse:
    """
    Handles all custom AppBaseException subclasses.
    Maps each exception type to the correct HTTP status code.

    Exception → HTTP Status:
      ValidationException          → 400 Bad Request
      NewRelicAuthException        → 401 Unauthorized
      LogsNotFoundException        → 404 Not Found
      NewRelicTimeoutException     → 504 Gateway Timeout
      NewRelicAPIException         → 502 Bad Gateway
      SnapshotGenerationException  → 500 Internal Server Error
      (any other AppBaseException) → 500 Internal Server Error
    """
    status_map = {
        ValidationException: status.HTTP_400_BAD_REQUEST,
        NewRelicAuthException: status.HTTP_401_UNAUTHORIZED,
        LogsNotFoundException: status.HTTP_404_NOT_FOUND,
        NewRelicTimeoutException: status.HTTP_504_GATEWAY_TIMEOUT,
        NewRelicAPIException: status.HTTP_502_BAD_GATEWAY,
        SnapshotGenerationException: status.HTTP_500_INTERNAL_SERVER_ERROR,
    }

    http_status = status_map.get(type(exc), status.HTTP_500_INTERNAL_SERVER_ERROR)

    # Log at appropriate level based on severity
    if http_status >= 500:
        logger.error(
            f"[{type(exc).__name__}] {exc.message} | Path: {request.url.path} | "
            f"Detail: {exc.detail}",
            exc_info=True,
        )
    else:
        logger.warning(
            f"[{type(exc).__name__}] {exc.message} | Path: {request.url.path} | "
            f"Detail: {exc.detail}"
        )

    return _build_error_response(
        status_code=http_status,
        error=type(exc).__name__,
        message=exc.message,
        detail=exc.detail,
    )


# ─── Catch-All for Unhandled Exceptions ────────────────────────────────────────

async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Safety net for any exception NOT already caught by the handlers above.
    This ensures no raw 500 traceback is ever leaked to the API client.

    IMPORTANT: Always returns 500 Internal Server Error.
    The full traceback is logged server-side — never sent to the client.
    """
    tb = traceback.format_exc()
    logger.critical(
        f"Unhandled exception | Path: {request.url.path} | "
        f"Type: {type(exc).__name__} | Message: {str(exc)}\n"
        f"Traceback:\n{tb}"
    )

    return _build_error_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        error="InternalServerError",
        message="An unexpected error occurred. Please check server logs.",
        detail=f"{type(exc).__name__}: {str(exc)}",
    )
