"""
base_integration.py — Abstract Base Class for All Integrations

Defines the contract that every integration (Jira, ServiceNow, AI, Slack, etc.)
must implement. This is the core of the integration plugin architecture.

Design Pattern: Strategy Pattern
  - All integrations share the same interface (BaseIntegration)
  - SnapshotService can call any integration without knowing its details
  - Adding a new integration = create a new class, extend BaseIntegration
  - Zero changes needed to existing code

Why use an Abstract Base Class?
  - Enforces the interface contract at class definition time (not at runtime)
  - Python will raise TypeError if a subclass doesn't implement all @abstractmethod methods
  - Makes the codebase self-documenting — any developer can see what's required

Future integrations to build on this:
  - ServiceNow: auto-create incidents
  - PagerDuty: escalate if error_count > threshold
  - Slack: post snapshot summary to #incidents channel
  - OpenAI/Gemini: generate root cause analysis
  - Confluence: save snapshot to incident runbook page
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional
from datetime import datetime, timezone

from app.models.response_models import SnapshotResponse
from app.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class IntegrationResult:
    """
    Standardized return type for all integration operations.

    Every integration returns this — callers can handle results uniformly
    regardless of which integration ran.

    Fields:
        integration_name: Which integration produced this result (e.g. "jira", "ai_summary")
        success: Whether the integration operation completed without error
        data: The actual result payload (ticket ID, summary text, etc.)
        error: Error message if success=False
        executed_at: UTC timestamp when the integration ran
    """
    integration_name: str
    success: bool
    data: dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    executed_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )

    def to_dict(self) -> dict[str, Any]:
        """Converts to a plain dict for JSON serialization in API responses."""
        return {
            "integration": self.integration_name,
            "success": self.success,
            "data": self.data,
            "error": self.error,
            "executedAt": self.executed_at,
        }


class BaseIntegration(ABC):
    """
    Abstract base class that ALL integrations must inherit from.

    Subclasses MUST implement:
        - name (property): Short identifier e.g. "jira", "ai_summary"
        - process(snapshot): The core integration logic

    Subclasses MAY override:
        - is_enabled(): Check config to enable/disable without code changes
        - safe_process(): Wraps process() with error handling (usually don't override)

    Example of implementing a new integration:

        class SlackIntegration(BaseIntegration):

            @property
            def name(self) -> str:
                return "slack"

            def process(self, snapshot: SnapshotResponse) -> IntegrationResult:
                # Build and post the Slack message
                message = f"🚨 Incident: {snapshot.serviceName} | Errors: {snapshot.errorCount}"
                # ... post to Slack webhook ...
                return IntegrationResult(
                    integration_name=self.name,
                    success=True,
                    data={"channel": "#incidents", "message": message}
                )
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """
        Short identifier for this integration.
        Used in logs, API responses, and config keys.
        Must be lowercase with underscores (e.g. "jira", "ai_summary", "slack")
        """
        ...

    @abstractmethod
    def process(self, snapshot: SnapshotResponse) -> IntegrationResult:
        """
        Core integration logic. Implement this in every subclass.

        Args:
            snapshot: The fully generated SnapshotResponse from SnapshotService.
                      Contains all log entries, counts, service name, time window.

        Returns:
            IntegrationResult: Standardized result with success flag and data payload.

        Note: This method should NOT catch exceptions internally.
              Let safe_process() handle that — keeps process() clean and testable.
        """
        ...

    def is_enabled(self) -> bool:
        """
        Override this to check config/env vars and enable/disable the integration.
        Default: always enabled (subclasses should override with real config checks).

        Example override:
            def is_enabled(self) -> bool:
                settings = get_settings()
                return bool(getattr(settings, "JIRA_API_TOKEN", None))
        """
        return True

    def safe_process(self, snapshot: SnapshotResponse) -> IntegrationResult:
        """
        Wrapper around process() that catches all exceptions.

        Use this in production code instead of calling process() directly.
        Ensures one failing integration never crashes the entire snapshot pipeline.

        Args:
            snapshot: The SnapshotResponse to process.

        Returns:
            IntegrationResult: Success result OR failure result with error details.
        """
        if not self.is_enabled():
            logger.info(f"[{self.name}] Integration is disabled — skipping.")
            return IntegrationResult(
                integration_name=self.name,
                success=False,
                error=f"{self.name} integration is disabled (not configured).",
            )

        try:
            logger.info(f"[{self.name}] Running integration for service: {snapshot.serviceName}")
            result = self.process(snapshot)
            logger.info(f"[{self.name}] Integration completed | success={result.success}")
            return result

        except Exception as exc:
            logger.error(
                f"[{self.name}] Integration failed with unexpected error: {exc}",
                exc_info=True,
            )
            return IntegrationResult(
                integration_name=self.name,
                success=False,
                error=f"Integration error: {type(exc).__name__}: {str(exc)}",
            )
