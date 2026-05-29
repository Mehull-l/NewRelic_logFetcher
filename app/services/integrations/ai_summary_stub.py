"""
ai_summary_stub.py — AI-Powered Incident Summary Integration (Stub Implementation)

Generates a structured, human-readable incident summary from a snapshot.

STUB: Uses rule-based analysis (no real AI API call).
      In production, replace _call_ai_api() with a real call to:
        - OpenAI GPT-4: https://platform.openai.com/docs/api-reference/chat
        - Google Gemini: https://ai.google.dev/docs
        - Anthropic Claude: https://docs.anthropic.com/claude/reference/messages_post

The stub produces a genuinely useful summary through:
  1. Incident timeline reconstruction (first error → last error → recovery)
  2. Severity assessment (based on error count and ratio)
  3. Pattern detection (repeated errors, circuit breaker events, etc.)
  4. Recommended actions (based on log message keywords)

To activate real AI integration, add to .env:
  AI_PROVIDER=openai              # or "gemini" or "anthropic"
  OPENAI_API_KEY=sk-...
  OPENAI_MODEL=gpt-4o
"""

from typing import Optional
from app.models.response_models import SnapshotResponse, LogEntry
from app.services.integrations.base_integration import BaseIntegration, IntegrationResult
from app.utils.logger import get_logger

logger = get_logger(__name__)


class AISummaryIntegration(BaseIntegration):
    """
    AI Incident Summary integration.

    STUB: Generates a structured incident analysis using rule-based logic.
    Produces the same output shape that a real AI API would return.

    In production, pass the snapshot data as context to an LLM and
    return its response in the same IntegrationResult format.

    Output includes:
      - headline: One-sentence incident summary
      - severity: Critical / High / Medium / Low
      - root_cause_hypothesis: Best guess at root cause from log patterns
      - incident_timeline: First warning → first error → recovery (if any)
      - affected_operations: List of impacted functions/transactions
      - recommended_actions: Actionable next steps for the on-call engineer
      - ai_prompt_preview: The prompt that WOULD be sent to a real AI API
      - mode: "stub" — clearly marked
    """

    @property
    def name(self) -> str:
        return "ai_summary"

    def is_enabled(self) -> bool:
        """
        In production: check if AI_PROVIDER and API key are set in config.
        Stub always returns True.
        """
        return True

    def process(self, snapshot: SnapshotResponse) -> IntegrationResult:
        """
        Generates a structured AI-style incident summary from the snapshot.

        Args:
            snapshot: The SnapshotResponse from SnapshotService.

        Returns:
            IntegrationResult with full incident analysis.
        """
        error_logs   = [l for l in snapshot.logs if l.level in ("ERROR", "FATAL", "CRITICAL")]
        warning_logs = [l for l in snapshot.logs if l.level in ("WARN", "WARNING")]
        info_logs    = [l for l in snapshot.logs if l.level == "INFO"]

        severity        = self._assess_severity(snapshot)
        root_cause      = self._detect_root_cause(snapshot.logs)
        timeline        = self._build_timeline(error_logs, warning_logs, info_logs)
        affected_ops    = self._detect_affected_operations(snapshot.logs)
        recommendations = self._generate_recommendations(snapshot.logs, root_cause)
        headline        = self._build_headline(snapshot, severity, root_cause)
        prompt_preview  = self._build_ai_prompt(snapshot)

        logger.info(
            f"[ai_summary] STUB — Summary generated | "
            f"Severity: {severity} | Root cause: {root_cause['category']} | "
            f"Service: {snapshot.serviceName}"
        )
        logger.info(
            "[ai_summary] STUB — To activate real AI, set AI_PROVIDER "
            "and corresponding API key in .env, then replace _call_ai_api() "
            "with a real LLM call."
        )

        return IntegrationResult(
            integration_name=self.name,
            success=True,
            data={
                "mode": "stub",
                "note": "Stub mode — rule-based analysis. Set OPENAI_API_KEY or GEMINI_API_KEY in .env to activate real AI.",
                "headline": headline,
                "severity": severity,
                "root_cause_hypothesis": root_cause,
                "incident_timeline": timeline,
                "affected_operations": affected_ops,
                "recommended_actions": recommendations,
                "statistics": {
                    "total_logs": snapshot.totalLogs,
                    "error_count": snapshot.errorCount,
                    "warning_count": snapshot.warningCount,
                    "info_count": len(info_logs),
                    "error_ratio_pct": round(
                        (snapshot.errorCount / snapshot.totalLogs * 100)
                        if snapshot.totalLogs > 0 else 0,
                        1
                    ),
                },
                "ai_prompt_preview": prompt_preview,
            }
        )

    # ── Private Analysis Helpers ────────────────────────────────────────────────

    def _assess_severity(self, snapshot: SnapshotResponse) -> str:
        """Assigns severity label based on error count and ratio."""
        if snapshot.errorCount == 0:
            return "Low"
        ratio = snapshot.errorCount / max(snapshot.totalLogs, 1)
        if snapshot.errorCount >= 5 or ratio >= 0.3:
            return "Critical"
        elif snapshot.errorCount >= 2:
            return "High"
        return "Medium"

    def _detect_root_cause(self, logs: list[LogEntry]) -> dict:
        """
        Scans log messages for known failure patterns to hypothesize root cause.
        In production, an LLM would do this with much greater accuracy.
        """
        all_messages = " ".join(l.message.lower() for l in logs)

        patterns = [
            ("database_connection",  ["db connection", "database", "connection timeout", "pool exhausted", "connection pool"]),
            ("memory_pressure",      ["out of memory", "heap", "memory leak", "oom"]),
            ("network_failure",      ["network", "connection refused", "unreachable", "dns"]),
            ("authentication",       ["auth", "unauthorized", "forbidden", "token expired", "credentials"]),
            ("rate_limiting",        ["rate limit", "too many requests", "throttle", "429"]),
            ("dependency_failure",   ["circuit breaker", "downstream", "timeout", "service unavailable"]),
            ("disk_io",              ["disk", "i/o", "storage", "file not found", "no space"]),
            ("null_pointer",         ["nullpointerexception", "none type", "attributeerror", "typeerror"]),
        ]

        for category, keywords in patterns:
            if any(kw in all_messages for kw in keywords):
                descriptions = {
                    "database_connection": "Database connection pool exhaustion or DB server unresponsive",
                    "memory_pressure": "JVM/process memory pressure causing GC pauses or OOM",
                    "network_failure": "Network partition or DNS resolution failure",
                    "authentication": "Authentication token expiry or credential rotation issue",
                    "rate_limiting": "Downstream service rate limiting or quota exhaustion",
                    "dependency_failure": "Upstream dependency failure triggering circuit breaker",
                    "disk_io": "Disk I/O saturation or storage volume full",
                    "null_pointer": "Unhandled null/None value causing NullPointerException cascade",
                }
                return {
                    "category": category,
                    "description": descriptions.get(category, "Unknown failure pattern"),
                    "confidence": "medium",
                    "detected_keywords": [kw for kw in patterns[0][1] if kw in all_messages][:3],
                }

        return {
            "category": "unknown",
            "description": "Unable to determine root cause from log patterns. Manual investigation required.",
            "confidence": "low",
            "detected_keywords": [],
        }

    def _build_timeline(
        self,
        error_logs: list[LogEntry],
        warning_logs: list[LogEntry],
        info_logs: list[LogEntry],
    ) -> dict:
        """Reconstructs a concise incident timeline from sorted log entries."""
        timeline = {}

        if warning_logs:
            timeline["first_warning"] = {
                "timestamp": warning_logs[0].timestamp,
                "message": warning_logs[0].message,
            }
        if error_logs:
            timeline["incident_start"] = {
                "timestamp": error_logs[0].timestamp,
                "message": error_logs[0].message,
            }
            timeline["incident_peak"] = {
                "timestamp": error_logs[-1].timestamp,
                "message": error_logs[-1].message,
            }

        # Check for recovery: INFO logs after the last ERROR
        if error_logs and info_logs:
            last_error_ts = error_logs[-1].timestamp
            recovery_logs = [l for l in info_logs if l.timestamp > last_error_ts]
            if recovery_logs:
                timeline["recovery_detected"] = {
                    "timestamp": recovery_logs[0].timestamp,
                    "message": recovery_logs[0].message,
                }
                timeline["recovery_status"] = "recovered"
            else:
                timeline["recovery_status"] = "unresolved"
        elif not error_logs:
            timeline["recovery_status"] = "no_errors"

        return timeline

    def _detect_affected_operations(self, logs: list[LogEntry]) -> list[str]:
        """
        Extracts impacted business operations from log messages.
        Looks for known operation keywords.
        """
        all_messages = " ".join(l.message.lower() for l in logs)
        operation_keywords = {
            "payment_processing":  ["payment", "txn", "transaction", "checkout"],
            "database_queries":    ["db", "database", "query", "insert", "select"],
            "authentication":      ["login", "auth", "token", "session"],
            "api_calls":           ["api", "endpoint", "request", "response"],
            "circuit_breaker":     ["circuit breaker", "circuit-breaker"],
            "connection_pool":     ["pool", "connection pool"],
            "order_processing":    ["order", "cart", "inventory"],
            "user_registration":   ["register", "signup", "user creation"],
        }
        affected = []
        for operation, keywords in operation_keywords.items():
            if any(kw in all_messages for kw in keywords):
                affected.append(operation.replace("_", " ").title())
        return affected or ["General application operations"]

    def _generate_recommendations(self, logs: list[LogEntry], root_cause: dict) -> list[str]:
        """
        Generates actionable recommendations based on detected root cause.
        In production, an LLM would generate these contextually.
        """
        category = root_cause.get("category", "unknown")
        base_recommendations = [
            "Review the incident timeline and identify the first error timestamp.",
            "Check related alerts in New Relic Alerts & AI for correlated events.",
            "Verify the incident is resolved by confirming error rate returned to baseline.",
        ]
        category_recommendations = {
            "database_connection": [
                "Check database server health and connection pool configuration.",
                "Review DB connection pool size settings — consider increasing pool_size.",
                "Check for long-running queries that may be holding connections.",
                "Verify database server disk space and memory usage.",
            ],
            "dependency_failure": [
                "Check the health of all downstream dependencies.",
                "Review circuit breaker thresholds — may need tuning.",
                "Consider adding retry logic with exponential backoff.",
                "Verify network connectivity between services.",
            ],
            "memory_pressure": [
                "Check heap usage and GC pause frequency.",
                "Review memory limits in container/Kubernetes configuration.",
                "Identify memory leaks using heap dump analysis.",
                "Consider increasing JVM heap or pod memory limits.",
            ],
            "rate_limiting": [
                "Check rate limit quotas with the downstream service team.",
                "Implement client-side rate limiting and request queuing.",
                "Consider caching frequently requested data.",
                "Review and optimize API call frequency.",
            ],
            "network_failure": [
                "Check network infrastructure and security group rules.",
                "Verify DNS resolution is working correctly.",
                "Check for network partitions in the cloud provider dashboard.",
                "Review timeout settings — may need to increase for network latency.",
            ],
        }
        specific = category_recommendations.get(category, [
            "Review application logs for additional context.",
            "Check infrastructure metrics (CPU, memory, disk) during the incident window.",
        ])
        return specific + base_recommendations

    def _build_headline(self, snapshot: SnapshotResponse, severity: str, root_cause: dict) -> str:
        """Generates a one-line incident headline."""
        cause_desc = root_cause.get("category", "unknown failure").replace("_", " ")
        return (
            f"[{severity}] {snapshot.serviceName}: "
            f"{snapshot.errorCount} errors detected due to suspected {cause_desc} "
            f"between {snapshot.timeWindow.startTime} and {snapshot.timeWindow.endTime}."
        )

    def _build_ai_prompt(self, snapshot: SnapshotResponse) -> str:
        """
        Builds the prompt that WOULD be sent to a real AI API (e.g. GPT-4, Gemini).
        Useful for debugging and for showing how the real AI integration would work.
        """
        log_lines = "\n".join(
            f"[{l.level}] {l.timestamp} {l.message}"
            for l in snapshot.logs[:20]   # cap at 20 to keep prompt manageable
        )
        return (
            f"You are an expert Site Reliability Engineer (SRE) analyzing an application incident.\n\n"
            f"Service: {snapshot.serviceName}\n"
            f"Time Window: {snapshot.timeWindow.startTime} to {snapshot.timeWindow.endTime}\n"
            f"Total Logs: {snapshot.totalLogs} | Errors: {snapshot.errorCount} | Warnings: {snapshot.warningCount}\n\n"
            f"Log entries:\n{log_lines}\n\n"
            f"Please provide:\n"
            f"1. A one-sentence incident headline\n"
            f"2. Root cause hypothesis with confidence level\n"
            f"3. Incident timeline (first warning → first error → resolution)\n"
            f"4. Top 3 recommended immediate actions for the on-call engineer\n"
            f"5. Severity assessment (Critical/High/Medium/Low)\n\n"
            f"Format your response as structured JSON."
        )
