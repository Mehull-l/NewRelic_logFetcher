"""
response_models.py — Pydantic Response Models

Defines the shape of all API responses returned by the application.
Using Pydantic response models ensures:
  1. The response JSON always has the expected structure
  2. Swagger UI shows accurate response schemas under "Responses"
  3. Any serialization bugs are caught early with Pydantic validation
  4. Type hints are enforced — no missing fields in production

Models:
  - HealthResponse     → GET /health
  - LogEntry           → Individual log item inside snapshot
  - TimeWindow         → Time range sub-object in snapshot
  - SnapshotResponse   → POST /snapshot full response
  - ErrorResponse      → Generic error format returned by middleware
"""

from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field


# ─── Health Endpoint ───────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    """
    Response body for GET /health.
    Simple heartbeat to tell load balancers / monitoring that the service is alive.
    """
    status: str = Field(..., description="Service health status", examples=["UP"])
    service: str = Field(..., description="Service name", examples=["New Relic Snapshot Utility"])
    version: str = Field(..., description="Application version", examples=["1.0.0"])

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "UP",
                "service": "New Relic Snapshot Utility",
                "version": "1.0.0",
            }
        }
    )


# ─── Snapshot Response Components ─────────────────────────────────────────────

class LogEntry(BaseModel):
    """
    Represents a single normalized log line inside the snapshot.

    Fields are extracted from raw New Relic log data and cleaned
    by normalize_log_entry() in helpers.py.
    """
    timestamp: str = Field(
        ...,
        description="Log event timestamp in ISO 8601 format.",
        examples=["2026-05-19T10:02:31Z"],
    )
    level: str = Field(
        ...,
        description="Log severity level (ERROR, WARN, INFO, DEBUG, etc.).",
        examples=["ERROR"],
    )
    message: str = Field(
        ...,
        description="The human-readable log message.",
        examples=["Database connection timeout after 30s"],
    )
    traceId: Optional[str] = Field(
        default=None,
        description="Distributed trace ID linking this log to a specific request chain.",
        examples=["abc123xyz"],
    )
    service: str = Field(
        ...,
        description="The service that emitted this log entry.",
        examples=["payment-service"],
    )


class TimeWindow(BaseModel):
    """
    Represents the queried time window in the snapshot.
    Echoed back in the response for clarity and auditability.
    """
    startTime: str = Field(..., description="ISO 8601 start of the query window.")
    endTime: str = Field(..., description="ISO 8601 end of the query window.")


class SnapshotResponse(BaseModel):
    """
    Full structured response for POST /snapshot.

    Designed to be:
      - Human-readable for support engineers
      - Machine-parseable for future AI/ticketing integrations
      - Self-documenting (timeWindow, serviceName echoed for auditability)

    Example JSON:
    {
        "incidentStatus": "snapshot-generated",
        "serviceName": "payment-service",
        "timeWindow": {
            "startTime": "2026-05-19T10:00:00",
            "endTime": "2026-05-19T10:10:00"
        },
        "totalLogs": 12,
        "errorCount": 3,
        "warningCount": 2,
        "traceId": "abc123xyz",
        "logs": [...]
    }
    """

    incidentStatus: str = Field(
        ...,
        description="Indicates whether the snapshot was generated successfully.",
        examples=["snapshot-generated", "no-logs-found"],
    )
    serviceName: str = Field(
        ...,
        description="The service name that was queried.",
        examples=["payment-service"],
    )
    timeWindow: TimeWindow = Field(
        ...,
        description="The time range that was queried.",
    )
    totalLogs: int = Field(
        ...,
        description="Total number of log entries returned.",
        examples=[12],
    )
    errorCount: int = Field(
        ...,
        description="Number of log entries with level ERROR, FATAL, or CRITICAL.",
        examples=[3],
    )
    warningCount: int = Field(
        ...,
        description="Number of log entries with level WARN or WARNING.",
        examples=[2],
    )
    traceId: Optional[str] = Field(
        default=None,
        description="The traceId filter used, if any.",
        examples=["abc123xyz"],
    )
    logs: List[LogEntry] = Field(
        ...,
        description="List of normalized log entries sorted by timestamp (newest first).",
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "incidentStatus": "snapshot-generated",
                "serviceName": "payment-service",
                "timeWindow": {
                    "startTime": "2026-05-19T10:00:00",
                    "endTime": "2026-05-19T10:10:00",
                },
                "totalLogs": 3,
                "errorCount": 2,
                "warningCount": 1,
                "traceId": "abc123xyz",
                "logs": [
                    {
                        "timestamp": "2026-05-19T10:02:31Z",
                        "level": "ERROR",
                        "message": "Database connection timeout after 30s",
                        "traceId": "abc123xyz",
                        "service": "payment-service",
                    }
                ],
            }
        }
    )


# ─── Error Response ────────────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    """
    Standard error response format returned for all 4xx/5xx errors.
    Returned by the global exception handler middleware.

    Having a consistent error shape makes API clients predictable.
    """
    error: str = Field(..., description="Short error type or exception class name.")
    message: str = Field(..., description="Human-readable description of the error.")
    detail: Optional[Any] = Field(
        default=None,
        description="Additional technical detail, field errors, or context.",
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "error": "ValidationException",
                "message": "Invalid time window",
                "detail": "startTime must be strictly before endTime",
            }
        }
    )
