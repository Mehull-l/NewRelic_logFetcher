"""
snapshot_routes.py — Snapshot Generation API Endpoint

This module defines the POST /snapshot endpoint — the primary API of this utility.

Design choices:
  - Route is "thin": only handles HTTP concerns (parse request, call service, return response)
  - All business logic is delegated to SnapshotService
  - Dependency injection is used for SnapshotService → makes testing clean
  - async endpoint for non-blocking I/O (FastAPI/Uvicorn handles concurrency)

POST /snapshot
  Body: SnapshotRequest (JSON)
  Returns: SnapshotResponse (JSON)
"""

import time
from fastapi import APIRouter, Depends
from app.models.request_models import SnapshotRequest
from app.models.response_models import ErrorResponse, SnapshotResponse
from app.services.snapshot_service import SnapshotService
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ─── Router Setup ────────────────────────────────────────────────────────────────
# tags=["Snapshot"] → Swagger UI groups this under "Snapshot" section
router = APIRouter(tags=["Snapshot"])


def get_snapshot_service() -> SnapshotService:
    """
    FastAPI dependency provider for SnapshotService.

    Using Depends(get_snapshot_service) in the route means:
      - FastAPI automatically creates SnapshotService before calling the route function
      - In tests, you can override this dependency with a mock service
      - Follows Dependency Injection pattern — no hardcoded instantiation in route

    Returns:
        SnapshotService: A ready-to-use snapshot service instance.
    """
    return SnapshotService()


@router.post(
    "/snapshot",
    response_model=SnapshotResponse,
    status_code=200,
    summary="Generate Incident Log Snapshot",
    description=(
        "Fetches logs from New Relic for a specific service within the given time window, "
        "filters by optional traceId, and returns a structured snapshot. "
        "The snapshot includes total log counts, error/warning breakdowns, "
        "and normalized log entries — ideal for debugging and ticket enrichment."
    ),
    responses={
        200: {"description": "Snapshot generated successfully.", "model": SnapshotResponse},
        400: {"description": "Validation error (invalid input).", "model": ErrorResponse},
        401: {"description": "New Relic authentication failed.", "model": ErrorResponse},
        404: {"description": "No logs found for the given criteria.", "model": ErrorResponse},
        422: {"description": "Request body schema validation failed."},
        500: {"description": "Internal server error.", "model": ErrorResponse},
        502: {"description": "New Relic API error.", "model": ErrorResponse},
        504: {"description": "New Relic API timed out.", "model": ErrorResponse},
    },
)
async def generate_snapshot(
    request: SnapshotRequest,
    service: SnapshotService = Depends(get_snapshot_service),
) -> SnapshotResponse:
    """
    Generate an incident log snapshot from New Relic.

    **Usage:**
    POST /snapshot with the following JSON body:
    ```json
    {
        "serviceName": "payment-service",
        "startTime": "2026-05-19T10:00:00",
        "endTime": "2026-05-19T10:10:00",
        "traceId": "abc123xyz"
    }
    ```

    **Returns:**
    A structured snapshot with normalized logs, error/warning counts,
    and incident metadata.

    **Note:**
    - `traceId` is optional. Omit it to get all logs for the service in the time window.
    - Timestamps should be in ISO 8601 format. UTC is assumed if no timezone is specified.
    - The time window cannot be zero-duration (startTime must be strictly before endTime).
    """
    start_ts = time.time()

    logger.info(
        f"[POST /snapshot] Request received | "
        f"Service: '{request.serviceName}' | "
        f"Window: {request.startTime} → {request.endTime} | "
        f"TraceId: {request.traceId or 'not provided'}"
    )

    # Delegate all business logic to the service layer
    # Exceptions from service will bubble up to the global exception handlers in middleware
    snapshot = service.generate_snapshot(request)

    elapsed_ms = round((time.time() - start_ts) * 1000, 2)
    logger.info(
        f"[POST /snapshot] Snapshot returned | "
        f"TotalLogs: {snapshot.totalLogs} | "
        f"Errors: {snapshot.errorCount} | "
        f"Elapsed: {elapsed_ms}ms"
    )

    return snapshot
