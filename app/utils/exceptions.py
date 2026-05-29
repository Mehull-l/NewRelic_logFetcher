"""
exceptions.py — Custom Exception Classes

Defines a clean exception hierarchy for the application.
Using custom exceptions (instead of raw Exception) gives us:
  1. Precise error identification in the middleware
  2. Correct HTTP status codes per error type
  3. Consistent JSON error responses for API consumers
  4. Easier debugging via exception type names in logs

Exception Hierarchy:
    AppBaseException
    ├── ValidationException          → HTTP 400
    ├── NewRelicAuthException        → HTTP 401
    ├── NewRelicTimeoutException     → HTTP 504
    ├── NewRelicAPIException         → HTTP 502
    ├── LogsNotFoundException        → HTTP 404
    └── SnapshotGenerationException  → HTTP 500
"""


class AppBaseException(Exception):
    """
    Base class for all application-specific exceptions.
    All custom exceptions inherit from this for easy blanket catching.
    """

    def __init__(self, message: str, detail: str | None = None):
        """
        Args:
            message (str): Human-readable short description of the error.
            detail (str, optional): Additional technical context for debugging.
        """
        super().__init__(message)
        self.message = message
        self.detail = detail or message

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(message='{self.message}', detail='{self.detail}')"


# ─── Input / Validation Errors ─────────────────────────────────────────────────

class ValidationException(AppBaseException):
    """
    Raised when request input fails business-level validation.
    HTTP Status: 400 Bad Request

    Example triggers:
      - Empty serviceName
      - endTime before startTime
      - Invalid datetime format
    """
    pass


# ─── New Relic Integration Errors ──────────────────────────────────────────────

class NewRelicAuthException(AppBaseException):
    """
    Raised when New Relic API returns 401/403 — invalid or expired API key.
    HTTP Status: 401 Unauthorized

    Resolution: Check NEW_RELIC_API_KEY in .env
    """
    pass


class NewRelicTimeoutException(AppBaseException):
    """
    Raised when the HTTP request to New Relic's API times out.
    HTTP Status: 504 Gateway Timeout

    Resolution: Check NEW_RELIC_TIMEOUT setting or New Relic service status.
    """
    pass


class NewRelicAPIException(AppBaseException):
    """
    Raised for any non-auth, non-timeout failure when calling New Relic.
    Includes HTTP 5xx from NR, unexpected response formats, etc.
    HTTP Status: 502 Bad Gateway

    Resolution: Inspect the detail field for the upstream error.
    """
    pass


# ─── Business Logic Errors ─────────────────────────────────────────────────────

class LogsNotFoundException(AppBaseException):
    """
    Raised when New Relic returns successfully but no logs match the filters.
    HTTP Status: 404 Not Found

    This is NOT an error — it just means the time window/service had no logs.
    Communicates clearly to the caller instead of returning an empty 200.
    """
    pass


class SnapshotGenerationException(AppBaseException):
    """
    Raised when an unexpected error occurs during snapshot assembly.
    HTTP Status: 500 Internal Server Error

    Resolution: Check logs/app.log for the full traceback.
    """
    pass
