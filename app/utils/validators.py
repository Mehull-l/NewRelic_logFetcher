"""
validators.py — Business-Level Input Validators

Pydantic handles basic type/format validation automatically.
This module adds domain-specific business rules:
  - serviceName cannot be blank/whitespace
  - endTime must be after startTime
  - traceId must be alphanumeric if provided

These validators are called inside the snapshot service before querying New Relic.
They raise ValidationException which the middleware maps to HTTP 400.
"""

from datetime import datetime
from app.utils.exceptions import ValidationException
from app.utils.logger import get_logger

logger = get_logger(__name__)


def validate_service_name(service_name: str) -> str:
    """
    Ensures the service name is not empty or purely whitespace.

    Args:
        service_name (str): The serviceName from the request body.

    Returns:
        str: Stripped service name, safe to use in NRQL query.

    Raises:
        ValidationException: If the name is blank.
    """
    stripped = service_name.strip()
    if not stripped:
        logger.warning("Validation failed: serviceName is blank or whitespace")
        raise ValidationException(
            message="Invalid serviceName",
            detail="serviceName cannot be empty or whitespace."
        )
    logger.debug(f"serviceName validation passed: '{stripped}'")
    return stripped


def validate_time_window(start_time: datetime, end_time: datetime) -> None:
    """
    Ensures the time window is valid:
      1. startTime must be before endTime
      2. startTime and endTime cannot be equal (zero-duration window)

    Args:
        start_time (datetime): Beginning of the incident window.
        end_time (datetime): End of the incident window.

    Raises:
        ValidationException: If the time window is invalid.
    """
    if start_time >= end_time:
        msg = (
            f"startTime ({start_time.isoformat()}) must be strictly before "
            f"endTime ({end_time.isoformat()})"
        )
        logger.warning(f"Validation failed: {msg}")
        raise ValidationException(
            message="Invalid time window",
            detail=msg
        )
    logger.debug(f"Time window validation passed: {start_time} → {end_time}")


def validate_trace_id(trace_id: str | None) -> str | None:
    """
    Validates the optional traceId field.

    Rules:
      - If None or empty string → treated as not provided (returns None)
      - If provided → must be alphanumeric + hyphens (standard trace ID format)

    Args:
        trace_id (str | None): The optional traceId from the request body.

    Returns:
        str | None: Cleaned traceId or None if not provided.

    Raises:
        ValidationException: If traceId contains invalid characters.
    """
    if not trace_id or not trace_id.strip():
        return None  # Treat empty string as "not provided"

    cleaned = trace_id.strip()

    # Standard trace IDs are hex strings or UUID-like strings
    # Allow alphanumeric and hyphens — covers W3C traceparent format
    import re
    if not re.match(r'^[a-zA-Z0-9\-]+$', cleaned):
        logger.warning(f"Validation failed: traceId contains invalid characters: '{cleaned}'")
        raise ValidationException(
            message="Invalid traceId format",
            detail=(
                f"traceId '{cleaned}' contains invalid characters. "
                "Only alphanumeric characters and hyphens are allowed."
            )
        )

    logger.debug(f"traceId validation passed: '{cleaned}'")
    return cleaned


def run_all_validations(
    service_name: str,
    start_time: datetime,
    end_time: datetime,
    trace_id: str | None
) -> tuple[str, str | None]:
    """
    Convenience function that runs all validators in sequence.

    Args:
        service_name: Raw serviceName from request.
        start_time: Parsed startTime datetime.
        end_time: Parsed endTime datetime.
        trace_id: Optional traceId string.

    Returns:
        tuple: (cleaned_service_name, cleaned_trace_id_or_None)

    Raises:
        ValidationException: On first validation failure encountered.
    """
    clean_service = validate_service_name(service_name)
    validate_time_window(start_time, end_time)
    clean_trace_id = validate_trace_id(trace_id)

    return clean_service, clean_trace_id
