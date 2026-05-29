"""
jira_stub.py — Jira Ticketing Integration

Automatically switches between two modes based on .env configuration:

  LIVE MODE (when JIRA_API_TOKEN is set in .env):
    → Makes a real HTTP POST to your Jira workspace
    → Creates an actual Jira ticket
    → Returns the real ticket ID, URL, and key

  STUB MODE (when JIRA_API_TOKEN is not set):
    → Builds and returns the full Jira payload without making any HTTP call
    → Safe for demo/testing with no Jira credentials needed
    → Clearly marked as stub in the response

Jira REST API Reference:
  POST /rest/api/3/issue
  Docs: https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/

To activate LIVE mode, add to .env:
  JIRA_BASE_URL    = https://satyendrav.atlassian.net
  JIRA_USER_EMAIL  = satyendravishwakarma529@gmail.com
  JIRA_API_TOKEN   = ATATxxxxxxxxxxxxxxxx
  JIRA_PROJECT_KEY = OPS
  JIRA_ISSUE_TYPE  = Task
"""

import os
import requests
from typing import Any
from app.models.response_models import SnapshotResponse
from app.services.integrations.base_integration import BaseIntegration, IntegrationResult
from app.utils.logger import get_logger

logger = get_logger(__name__)


def _get_jira_config() -> dict:
    """Reads Jira credentials from Settings (loaded from .env via pydantic-settings)."""
    from app.config.settings import get_settings
    s = get_settings()
    return {
        "base_url":    (s.JIRA_BASE_URL or "").rstrip("/"),
        "email":       s.JIRA_USER_EMAIL or "",
        "token":       s.JIRA_API_TOKEN or "",
        "project_key": s.JIRA_PROJECT_KEY or "OPS",
        "issue_type":  s.JIRA_ISSUE_TYPE or "Task",
    }


class JiraIntegration(BaseIntegration):
    """
    Jira ticket creation integration.

    Runs in LIVE mode when JIRA_API_TOKEN is set in .env — makes a real
    HTTP POST to your Jira workspace and returns the actual ticket ID.

    Falls back to STUB mode when credentials are not configured.
    """

    @property
    def name(self) -> str:
        return "jira"

    def is_enabled(self) -> bool:
        """Always enabled — mode (live vs stub) is determined inside process()."""
        return True

    def process(self, snapshot: SnapshotResponse) -> IntegrationResult:
        """
        Creates a Jira ticket from the snapshot.
        Automatically uses LIVE or STUB mode based on .env config.
        """
        cfg      = _get_jira_config()
        priority = self._calculate_priority(snapshot.errorCount)
        summary  = self._build_summary(snapshot)
        description = self._build_description(snapshot)
        labels   = self._build_labels(snapshot)

        jira_payload = self._build_payload(cfg, summary, description, priority, labels, snapshot)

        # ── LIVE MODE: real credentials available ──────────────────────────
        is_placeholder = cfg["token"] in ("", "REPLACE_WITH_YOUR_JIRA_API_TOKEN")
        if cfg["base_url"] and cfg["email"] and cfg["token"] and not is_placeholder:
            return self._call_jira_api(cfg, jira_payload, priority, labels, snapshot)

        # ── STUB MODE: no credentials — return payload preview ─────────────
        simulated_id = f"{cfg['project_key']}-{hash(snapshot.serviceName + snapshot.timeWindow.startTime) % 9000 + 1000}"
        logger.info(f"[jira] STUB mode — no real token set | simulated ticket: {simulated_id}")

        return IntegrationResult(
            integration_name=self.name,
            success=True,
            data={
                "mode":       "stub",
                "note":       "Stub mode — no real ticket created. Set JIRA_API_TOKEN in .env to activate.",
                "ticket_id":  simulated_id,
                "summary":    summary,
                "priority":   priority["label"],
                "status":     "open",
                "labels":     labels,
                "service":    snapshot.serviceName,
                "error_count":   snapshot.errorCount,
                "warning_count": snapshot.warningCount,
                "total_logs":    snapshot.totalLogs,
                "jira_url":   f"{cfg['base_url'] or 'https://yourcompany.atlassian.net'}/browse/{simulated_id}",
                "payload_preview": jira_payload,
            }
        )

    def _call_jira_api(self, cfg: dict, payload: dict, priority: dict, labels: list, snapshot: SnapshotResponse) -> IntegrationResult:
        """Makes the real HTTP POST to Jira REST API."""
        url = f"{cfg['base_url']}/rest/api/3/issue"
        auth = (cfg["email"], cfg["token"])
        headers = {"Accept": "application/json", "Content-Type": "application/json"}

        logger.info(f"[jira] LIVE mode — posting to {url}")
        try:
            resp = requests.post(url, json=payload, auth=auth, headers=headers, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            ticket_key = data.get("key", "UNKNOWN")
            ticket_id  = data.get("id", "")
            ticket_url = f"{cfg['base_url']}/browse/{ticket_key}"

            logger.info(f"[jira] LIVE — Ticket created: {ticket_key} | URL: {ticket_url}")
            return IntegrationResult(
                integration_name=self.name,
                success=True,
                data={
                    "mode":          "live",
                    "ticket_id":     ticket_key,
                    "internal_id":   ticket_id,
                    "summary":       self._build_summary(snapshot),
                    "priority":      priority["label"],
                    "status":        "open",
                    "labels":        labels,
                    "service":       snapshot.serviceName,
                    "error_count":   snapshot.errorCount,
                    "warning_count": snapshot.warningCount,
                    "total_logs":    snapshot.totalLogs,
                    "jira_url":      ticket_url,
                    "project":       cfg["project_key"],
                }
            )

        except requests.exceptions.HTTPError as e:
            body = ""
            try: body = e.response.json()
            except Exception: body = e.response.text
            logger.error(f"[jira] LIVE — HTTP error {e.response.status_code}: {body}")
            return IntegrationResult(
                integration_name=self.name,
                success=False,
                error=f"Jira API error {e.response.status_code}: {body}"
            )
        except requests.exceptions.RequestException as e:
            logger.error(f"[jira] LIVE — Connection error: {e}")
            return IntegrationResult(
                integration_name=self.name,
                success=False,
                error=f"Could not reach Jira at {cfg['base_url']}: {e}"
            )

    def _build_payload(self, cfg: dict, summary: str, description: str, priority: dict, labels: list, snapshot: SnapshotResponse) -> dict:
        """Builds the Jira REST API v3 issue payload."""
        return {
            "fields": {
                "project":     {"key": cfg["project_key"]},
                "summary":     summary,
                "description": {
                    "type": "doc", "version": 1,
                    "content": [{"type": "paragraph", "content": [{"type": "text", "text": description}]}]
                },
                "issuetype":   {"name": cfg["issue_type"]},
                "priority":    {"name": priority["jira_name"]},
                "labels":      labels,
            }
        }

    def _calculate_priority(self, error_count: int) -> dict:
        """
        Auto-assigns Jira priority based on error count.

        Rule:
          >= 5 errors → P1 Critical
          >= 2 errors → P2 High
          >= 1 error  → P3 Medium
          0 errors    → P4 Low
        """
        if error_count >= 5:
            return {"label": "P1 - Critical", "jira_name": "Highest"}
        elif error_count >= 2:
            return {"label": "P2 - High", "jira_name": "High"}
        elif error_count >= 1:
            return {"label": "P3 - Medium", "jira_name": "Medium"}
        return {"label": "P4 - Low", "jira_name": "Low"}

    def _build_summary(self, snapshot: SnapshotResponse) -> str:
        """Builds the Jira ticket one-line summary."""
        return (
            f"[Incident] {snapshot.serviceName} | "
            f"{snapshot.errorCount} errors detected | "
            f"{snapshot.timeWindow.startTime}"
        )

    def _build_description(self, snapshot: SnapshotResponse, ai_data: dict = None) -> str:
        """Builds the full Jira ticket description with incident timeline + optional AI analysis."""
        lines = [
            f"== Incident Snapshot ==",
            f"Service    : {snapshot.serviceName}",
            f"Time Window: {snapshot.timeWindow.startTime} → {snapshot.timeWindow.endTime}",
            f"Total Logs : {snapshot.totalLogs}",
            f"Errors     : {snapshot.errorCount}",
            f"Warnings   : {snapshot.warningCount}",
        ]

        if snapshot.traceId:
            lines.append(f"Trace ID   : {snapshot.traceId}")

        lines.append("")
        lines.append("== Log Timeline ==")

        for log in snapshot.logs:
            level_prefix = {
                "ERROR": "\U0001f534",
                "FATAL": "\U0001f534",
                "WARN": "\U0001f7e1",
                "WARNING": "\U0001f7e1",
            }.get(log.level, "\U0001f7e2")
            lines.append(f"{level_prefix} [{log.level}] {log.timestamp}  {log.message}")

        # ── AI Enrichment Section ──────────────────────────────────────────
        if ai_data:
            rc  = ai_data.get("root_cause_hypothesis", {})
            tl  = ai_data.get("incident_timeline", {})
            acts = ai_data.get("recommended_actions", [])
            lines.append("")
            lines.append("== AI Incident Analysis ==")
            lines.append(f"Severity   : {ai_data.get('severity', 'Unknown')}")
            lines.append(f"Root Cause : {rc.get('category', 'unknown')} — {rc.get('description', '')}")
            lines.append(f"Confidence : {rc.get('confidence', 'unknown')}")
            lines.append(f"Recovery   : {tl.get('recovery_status', 'unknown')}")
            if acts:
                lines.append("")
                lines.append("Recommended Actions:")
                for i, a in enumerate(acts[:5], 1):
                    lines.append(f"  {i}. {a}")

        lines.append("")
        lines.append("== Auto-generated by New Relic Snapshot Utility ==")
        return "\n".join(lines)

    def process_with_enrichment(self, snapshot: SnapshotResponse) -> "IntegrationResult":
        """
        Creates a Jira ticket with AI analysis embedded in the description.
        Computes AI summary internally and includes root cause + actions in the ticket body.
        """
        from app.services.integrations.ai_summary_stub import AISummaryIntegration
        ai_result = AISummaryIntegration().safe_process(snapshot)
        ai_data   = ai_result.data if ai_result.success else None

        cfg      = _get_jira_config()
        priority = self._calculate_priority(snapshot.errorCount)
        summary  = self._build_summary(snapshot)
        description = self._build_description(snapshot, ai_data=ai_data)  # AI-enriched
        labels   = self._build_labels(snapshot)
        if ai_data:
            labels.append("ai-enriched")

        jira_payload = self._build_payload(cfg, summary, description, priority, labels, snapshot)

        is_placeholder = cfg["token"] in ("", "REPLACE_WITH_YOUR_JIRA_API_TOKEN")
        if cfg["base_url"] and cfg["email"] and cfg["token"] and not is_placeholder:
            result = self._call_jira_api(cfg, jira_payload, priority, labels, snapshot)
            # Attach AI data to result for display
            if result.success and ai_data:
                result.data["ai_summary"] = {
                    "severity":   ai_data.get("severity"),
                    "root_cause": ai_data.get("root_cause_hypothesis", {}).get("category"),
                    "recovery":   ai_data.get("incident_timeline", {}).get("recovery_status"),
                    "actions":    ai_data.get("recommended_actions", [])[:3],
                }
            return result

        # Stub fallback
        simulated_id = f"{cfg['project_key']}-{hash(snapshot.serviceName + snapshot.timeWindow.startTime) % 9000 + 1000}"
        return IntegrationResult(
            integration_name=self.name,
            success=True,
            data={
                "mode":       "stub",
                "ticket_id":  simulated_id,
                "summary":    summary,
                "priority":   priority["label"],
                "status":     "open",
                "labels":     labels,
                "jira_url":   f"{cfg['base_url'] or 'https://yourcompany.atlassian.net'}/browse/{simulated_id}",
                "ai_summary": {"severity": ai_data.get("severity") if ai_data else None},
            }
        )

    def _build_labels(self, snapshot: SnapshotResponse) -> list[str]:
        """Builds Jira ticket labels from snapshot data."""
        labels = ["incident", "auto-generated", snapshot.serviceName.replace(" ", "-")]
        if snapshot.errorCount >= 5:
            labels.append("critical")
        if snapshot.traceId:
            labels.append("has-trace")
        return labels
