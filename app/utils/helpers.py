"""
helpers.py — Reusable Utility Functions

A collection of pure, stateless helper functions used across the application.
Keeping them here avoids code duplication and makes them easy to test in isolation.

Includes:
  - NRQL query builder
  - Timestamp formatters
  - Log normalizer
  - Response envelope builder
"""

from datetime import datetime, timezone
from typing import Any
from app.utils.logger import get_logger

logger = get_logger(__name__)


def build_nrql_query(
    service_name: str,
    start_time: datetime,
    end_time: datetime,
    trace_id: str | None = None,
    max_results: int = 1000
) -> str:
    """
    Dynamically constructs an NRQL query to fetch logs from New Relic.

    New Relic uses NRQL (New Relic Query Language) — a SQL-like syntax
    to query its NRDB (New Relic Database).

    Timestamps are formatted as epoch milliseconds because NRQL's
    SINCE/UNTIL clauses with ISO strings can be timezone-ambiguous.

    Args:
        service_name (str): The application/service to filter logs for.
        start_time (datetime): Start of the incident window.
        end_time (datetime): End of the incident window.
        trace_id (str | None): Optional trace ID for distributed trace correlation.
        max_results (int): Maximum number of log rows to return (LIMIT clause).

    Returns:
        str: A complete, ready-to-execute NRQL query string.

    Example output (without traceId):
        SELECT timestamp, level, message, traceId
        FROM Log
        WHERE service.name = 'payment-service'
        AND timestamp >= 1716109200000
        AND timestamp < 1716109800000
        LIMIT 1000

    Example output (with traceId):
        SELECT timestamp, level, message, traceId
        FROM Log
        WHERE service.name = 'payment-service'
        AND timestamp >= 1716109200000
        AND timestamp < 1716109800000
        AND trace.id = 'abc123'
        LIMIT 1000
    """
    # Normalize naive datetimes to UTC to avoid local-timezone offset errors.
    # NR stores all timestamps in UTC — naive datetimes on an IST machine
    # would shift by +5:30 and miss the actual log window.
    from datetime import timezone as tz
    if start_time.tzinfo is None:
        start_time = start_time.replace(tzinfo=tz.utc)
    if end_time.tzinfo is None:
        end_time = end_time.replace(tzinfo=tz.utc)

    # Convert to epoch SECONDS — NRQL SINCE/UNTIL uses seconds, not milliseconds.
    # Using SINCE/UNTIL is the correct approach for Log events in NR;
    # WHERE timestamp >= epoch_ms silently returns 0 results for Logs.
    start_epoch_s = int(start_time.timestamp())
    end_epoch_s   = int(end_time.timestamp())

    # Build base query — always fetch these standard log fields
    query = (
        f"SELECT timestamp, level, message, `trace.id`, `service.name`, logtype "
        f"FROM Log "
        f"WHERE `service.name` = '{service_name}'"
    )

    # Conditionally append traceId filter (stored as trace.id in NR)
    if trace_id:
        query += f" AND `trace.id` = '{trace_id}'"

    # Use SINCE/UNTIL for time range — required for Log events
    query += f" SINCE {start_epoch_s} UNTIL {end_epoch_s}"

    # Limit results to avoid overwhelming responses
    query += f" LIMIT {max_results}"

    logger.debug(f"Built NRQL query: {query}")
    return query


def format_timestamp(epoch_ms: int | None) -> str:
    """
    Converts an epoch millisecond timestamp to a human-readable ISO 8601 string.

    New Relic returns timestamps as epoch milliseconds integers.
    We convert to ISO strings for clean API responses.

    Args:
        epoch_ms (int | None): Timestamp in milliseconds since Unix epoch.

    Returns:
        str: ISO 8601 formatted timestamp (e.g. "2026-05-19T10:02:31") or "N/A".

    Example:
        format_timestamp(1716109200000) → "2026-05-19T10:00:00"
    """
    if epoch_ms is None:
        return "N/A"
    try:
        dt = datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%S") + "Z"
    except (ValueError, OSError, OverflowError):
        logger.warning(f"Could not parse timestamp: {epoch_ms}")
        return str(epoch_ms)


def normalize_log_entry(raw_log: dict[str, Any]) -> dict[str, Any]:
    """
    Transforms a raw New Relic log record into a clean, standardized format.

    New Relic log entries can have many extra fields (agent metadata, internal IDs, etc.)
    We extract only what's meaningful for debugging and ticket enrichment.

    Args:
        raw_log (dict): A single log row as returned by New Relic's NRDB.

    Returns:
        dict: A clean, structured log entry ready for the snapshot response.

    Input example (raw from NR):
        {
            "timestamp": 1716109351000,
            "level": "ERROR",
            "message": "DB connection timeout",
            "traceId": "abc123xyz",
            "service.name": "payment-service",
            "logtype": "application",
            "nr.ingestTimeMs": "...",
            ...many internal NR fields
        }

    Output example (normalized):
        {
            "timestamp": "2026-05-19T10:02:31Z",
            "level": "ERROR",
            "message": "DB connection timeout",
            "traceId": "abc123xyz",
            "service": "payment-service"
        }
    """
    return {
        "timestamp": format_timestamp(raw_log.get("timestamp")),
        "level": (raw_log.get("level") or raw_log.get("log.level") or "UNKNOWN").upper(),
        "message": raw_log.get("message") or raw_log.get("log.message") or "",
        "traceId": raw_log.get("traceId") or raw_log.get("trace.id") or None,
        "service": raw_log.get("service.name") or raw_log.get("serviceName") or "unknown",
    }


def count_by_level(normalized_logs: list[dict[str, Any]]) -> dict[str, int]:
    """
    Counts log entries grouped by severity level.

    Args:
        normalized_logs (list[dict]): List of normalized log entries (post normalize_log_entry).

    Returns:
        dict: Counts per level — specifically error_count and warning_count.

    Example:
        logs = [{"level": "ERROR", ...}, {"level": "WARN", ...}, {"level": "INFO", ...}]
        count_by_level(logs) → {"error_count": 1, "warning_count": 1}
    """
    error_count = sum(
        1 for log in normalized_logs if log.get("level", "").upper() in ("ERROR", "FATAL", "CRITICAL")
    )
    warning_count = sum(
        1 for log in normalized_logs if log.get("level", "").upper() in ("WARN", "WARNING")
    )
    return {
        "error_count": error_count,
        "warning_count": warning_count,
    }
