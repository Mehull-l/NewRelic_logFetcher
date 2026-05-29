"""
request_models.py — Pydantic Request Body Models

Pydantic models define the shape, types, and validation rules for incoming API data.
FastAPI automatically:
  1. Parses the JSON request body into these models
  2. Returns HTTP 422 Unprocessable Entity with field-level errors on failure
  3. Generates Swagger UI form fields from these models

Every field has:
  - Type annotation (Pydantic validates the type)
  - Field() with description and example (shown in Swagger UI)
  - Optional validator decorators for custom business rules
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class SnapshotRequest(BaseModel):
    """
    Request body for POST /snapshot.

    Describes the incident window and service to fetch logs for.
    traceId is optional — if provided, further narrows results to a single trace.

    Example JSON body:
    {
        "serviceName": "payment-service",
        "startTime": "2026-05-19T10:00:00",
        "endTime": "2026-05-19T10:10:00",
        "traceId": "abc123xyz"
    }
    """

    serviceName: str = Field(
        ...,  # "..." means REQUIRED (no default)
        min_length=1,
        max_length=256,
        description="The name of the application/service as registered in New Relic.",
        examples=["payment-service", "user-auth-service", "order-processor"],
    )

    startTime: datetime = Field(
        ...,
        description=(
            "Start of the incident time window in ISO 8601 format. "
            "Example: '2026-05-19T10:00:00' (UTC assumed if no timezone specified)."
        ),
        examples=["2026-05-19T10:00:00"],
    )

    endTime: datetime = Field(
        ...,
        description=(
            "End of the incident time window in ISO 8601 format. "
            "Must be AFTER startTime."
        ),
        examples=["2026-05-19T10:10:00"],
    )

    traceId: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=512,
        description=(
            "Optional distributed trace ID. "
            "When provided, only logs matching this trace are returned. "
            "Useful for pinpointing a specific failed request across microservices."
        ),
        examples=["abc123xyz", "1234567890abcdef"],
    )

    @field_validator("serviceName")
    @classmethod
    def service_name_not_whitespace(cls, v: str) -> str:
        """
        Pydantic-level check: serviceName cannot be pure whitespace.
        Note: Business-level validation is also done in validators.py
        for richer error messages.
        """
        if not v.strip():
            raise ValueError("serviceName must not be blank or whitespace-only.")
        return v.strip()

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "serviceName": "payment-service",
                "startTime": "2026-05-19T10:00:00",
                "endTime": "2026-05-19T10:10:00",
                "traceId": "abc123xyz",
            }
        }
    )
