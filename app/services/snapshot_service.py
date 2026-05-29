"""
snapshot_service.py — Core Snapshot Orchestration Logic

This is the main business logic layer of the application.
It coordinates between:
  - Validators   (validate input)
  - Helpers      (build NRQL query, normalize logs)
  - NewRelicService (fetch raw logs from NR)
  - Response Models (structure the final output)

Design Principle: "Fat Service, Thin Route"
  - Routes should only deal with HTTP concerns (request parsing, response codes)
  - All actual business logic lives here
  - This makes the logic testable without HTTP overhead

Flow:
    1. Validate all inputs (service name, time window, traceId)
    2. Build NRQL query string
    3. Call NewRelicService to fetch raw logs
    4. Normalize each raw log into a clean LogEntry
    5. Count errors and warnings
    6. Assemble the full SnapshotResponse
    7. Return to route → serialized to JSON by FastAPI
"""

from datetime import datetime
from typing import Optional

from app.config.settings import get_settings
from app.models.request_models import SnapshotRequest
from app.models.response_models import LogEntry, SnapshotResponse, TimeWindow
from app.services.newrelic_service import NewRelicService
from app.utils.exceptions import LogsNotFoundException, SnapshotGenerationException
from app.utils.helpers import build_nrql_query, count_by_level, normalize_log_entry
from app.utils.logger import get_logger
from app.utils.validators import run_all_validations

logger = get_logger(__name__)


class SnapshotService:
    """
    Orchestrates the end-to-end incident log snapshot generation.

    Each call to generate_snapshot() is a complete pipeline:
    validate → query build → fetch → normalize → aggregate → respond

    The NR service is injected (dependency injection pattern) for testability.
    """

    def __init__(self, newrelic_service: NewRelicService | None = None):
        """
        Args:
            newrelic_service: Optional injected NewRelicService.
                              If None, creates a default instance.
                              Passing a mock here enables unit testing without real NR.
        """
        self.settings = get_settings()
        self.newrelic_service = newrelic_service or NewRelicService()

    def generate_snapshot(self, request: SnapshotRequest) -> SnapshotResponse:
        """
        Main entry point — orchestrates the full snapshot generation pipeline.

        Args:
            request (SnapshotRequest): Validated Pydantic model from the route.

        Returns:
            SnapshotResponse: Fully structured snapshot ready for JSON serialization.

        Raises:
            ValidationException: If business-level validation fails.
            LogsNotFoundException: If no logs match the query criteria.
            NewRelicAuthException: If NR API key is invalid.
            NewRelicTimeoutException: If NR API call times out.
            NewRelicAPIException: For other NR API failures.
            SnapshotGenerationException: For unexpected errors in snapshot assembly.
        """
        logger.info(
            f"[SnapshotService] Starting snapshot generation | "
            f"Service: '{request.serviceName}' | "
            f"Window: {request.startTime} → {request.endTime} | "
            f"TraceId: {request.traceId or 'not provided'}"
        )

        # ── Step 1: Business-Level Validation ────────────────────────────────
        # Pydantic already validated types. Now we check business rules:
        # - serviceName not blank
        # - endTime after startTime
        # - traceId format if provided
        clean_service, clean_trace_id = run_all_validations(
            service_name=request.serviceName,
            start_time=request.startTime,
            end_time=request.endTime,
            trace_id=request.traceId,
        )

        # ── Step 2: Build NRQL Query ──────────────────────────────────────────
        nrql_query = build_nrql_query(
            service_name=clean_service,
            start_time=request.startTime,
            end_time=request.endTime,
            trace_id=clean_trace_id,
            max_results=self.settings.MAX_LOG_RESULTS,
        )
        logger.debug(f"[SnapshotService] NRQL Query built: {nrql_query}")

        # ── Step 3: Fetch Raw Logs from New Relic ─────────────────────────────
        # This calls the NR API and can raise NR-specific exceptions
        raw_logs = self.newrelic_service.fetch_logs(nrql_query)

        # ── Step 4: Handle Empty Results ──────────────────────────────────────
        if not raw_logs:
            logger.warning(
                f"[SnapshotService] No logs found for service='{clean_service}' "
                f"in window {request.startTime} → {request.endTime}"
            )
            raise LogsNotFoundException(
                message="No logs found for the specified criteria.",
                detail=(
                    f"No logs exist for service='{clean_service}' "
                    f"between {request.startTime.isoformat()} and {request.endTime.isoformat()}"
                    + (f" with traceId='{clean_trace_id}'" if clean_trace_id else "")
                    + ". Verify the service name and time window."
                )
            )

        # ── Step 5: Normalize Raw Logs ────────────────────────────────────────
        # Convert NR's raw dict format into clean LogEntry dicts
        try:
            normalized_logs = [normalize_log_entry(log) for log in raw_logs]
            logger.debug(f"[SnapshotService] Normalized {len(normalized_logs)} log entries")
        except Exception as err:
            logger.error(f"[SnapshotService] Log normalization failed: {err}", exc_info=True)
            raise SnapshotGenerationException(
                message="Failed to normalize log entries.",
                detail=str(err),
            )

        # ── Step 6: Count Error/Warning Levels ───────────────────────────────
        level_counts = count_by_level(normalized_logs)

        # ── Step 7: Convert to Pydantic LogEntry models ───────────────────────
        try:
            log_entries = [LogEntry(**log) for log in normalized_logs]
        except Exception as err:
            logger.error(f"[SnapshotService] Failed to build LogEntry models: {err}", exc_info=True)
            raise SnapshotGenerationException(
                message="Failed to structure log entries.",
                detail=str(err),
            )

        # ── Step 8: Assemble Final Response ───────────────────────────────────
        snapshot = SnapshotResponse(
            incidentStatus="snapshot-generated",
            serviceName=clean_service,
            timeWindow=TimeWindow(
                startTime=request.startTime.strftime("%Y-%m-%dT%H:%M:%S"),
                endTime=request.endTime.strftime("%Y-%m-%dT%H:%M:%S"),
            ),
            totalLogs=len(log_entries),
            errorCount=level_counts["error_count"],
            warningCount=level_counts["warning_count"],
            traceId=clean_trace_id,
            logs=log_entries,
        )

        logger.info(
            f"[SnapshotService] Snapshot generated successfully | "
            f"Total: {snapshot.totalLogs} | "
            f"Errors: {snapshot.errorCount} | "
            f"Warnings: {snapshot.warningCount}"
        )

        return snapshot
