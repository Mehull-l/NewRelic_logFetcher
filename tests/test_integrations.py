"""
test_integrations.py — Unit Tests for AI/Ticketing Integration Layer

Tests the integration architecture:
  - BaseIntegration contract enforcement
  - JiraIntegration stub output structure
  - AISummaryIntegration stub output structure
  - POST /snapshot/enrich endpoint with integration results
  - Error isolation (one failing integration doesn't crash others)

The `client` fixture is provided by conftest.py.
"""

import pytest
from unittest.mock import patch, MagicMock

from app.models.response_models import SnapshotResponse, LogEntry, TimeWindow
from app.services.integrations.base_integration import BaseIntegration, IntegrationResult
from app.services.integrations.jira_stub import JiraIntegration
from app.services.integrations.ai_summary_stub import AISummaryIntegration

# ── Shared test data ──────────────────────────────────────────────────────────

NR_FETCH_PATCH = "app.services.newrelic_service.NewRelicService.fetch_logs"

SAMPLE_NR_LOGS = [
    {"timestamp": 1716109351000, "level": "ERROR", "message": "DB connection timeout | pool exhausted", "service.name": "payment-service", "traceId": "trace-001"},
    {"timestamp": 1716109380000, "level": "ERROR", "message": "Payment failed | txn_id=TXN-88201 | reason=DB_TIMEOUT",   "service.name": "payment-service", "traceId": "trace-001"},
    {"timestamp": 1716109400000, "level": "ERROR", "message": "Circuit breaker OPEN | service=payment-db | failures=5",  "service.name": "payment-service", "traceId": "trace-001"},
    {"timestamp": 1716109450000, "level": "WARN",  "message": "Retrying DB connection | attempt=1/3",                    "service.name": "payment-service", "traceId": "trace-001"},
    {"timestamp": 1716109500000, "level": "WARN",  "message": "Retrying DB connection | attempt=2/3",                    "service.name": "payment-service", "traceId": "trace-001"},
    {"timestamp": 1716109550000, "level": "INFO",  "message": "DB connection restored | payment-db recovered",           "service.name": "payment-service", "traceId": "trace-001"},
]

VALID_ENRICH_BODY = {
    "serviceName": "payment-service",
    "startTime": "2026-05-19T10:00:00",
    "endTime": "2026-05-19T10:30:00",
    "traceId": "trace-001",
}


def make_sample_snapshot() -> SnapshotResponse:
    """Builds a realistic SnapshotResponse for integration unit tests."""
    return SnapshotResponse(
        incidentStatus="snapshot-generated",
        serviceName="payment-service",
        timeWindow=TimeWindow(
            startTime="2026-05-19T10:00:00",
            endTime="2026-05-19T10:30:00",
        ),
        totalLogs=6,
        errorCount=3,
        warningCount=2,
        traceId="trace-001",
        logs=[
            LogEntry(timestamp="2026-05-19T10:02:31Z", level="ERROR", message="DB connection timeout | pool exhausted", traceId="trace-001", service="payment-service"),
            LogEntry(timestamp="2026-05-19T10:03:00Z", level="ERROR", message="Payment failed | txn_id=TXN-88201 | reason=DB_TIMEOUT", traceId="trace-001", service="payment-service"),
            LogEntry(timestamp="2026-05-19T10:03:20Z", level="ERROR", message="Circuit breaker OPEN | service=payment-db", traceId="trace-001", service="payment-service"),
            LogEntry(timestamp="2026-05-19T10:04:10Z", level="WARN",  message="Retrying DB connection | attempt=1/3", traceId="trace-001", service="payment-service"),
            LogEntry(timestamp="2026-05-19T10:05:00Z", level="WARN",  message="Retrying DB connection | attempt=2/3", traceId="trace-001", service="payment-service"),
            LogEntry(timestamp="2026-05-19T10:06:00Z", level="INFO",  message="DB connection restored | payment-db recovered", traceId="trace-001", service="payment-service"),
        ],
    )


# ── BaseIntegration contract tests ────────────────────────────────────────────

class TestBaseIntegrationContract:
    """Tests the abstract base class contract enforcement."""

    def test_cannot_instantiate_base_class_directly(self):
        """BaseIntegration is abstract — direct instantiation must fail."""
        with pytest.raises(TypeError):
            BaseIntegration()

    def test_subclass_missing_name_raises_type_error(self):
        """Subclass without name property must fail at instantiation."""
        class IncompleteIntegration(BaseIntegration):
            def process(self, snapshot):
                return IntegrationResult(integration_name="test", success=True)
        with pytest.raises(TypeError):
            IncompleteIntegration()

    def test_subclass_missing_process_raises_type_error(self):
        """Subclass without process() must fail at instantiation."""
        class IncompleteIntegration(BaseIntegration):
            @property
            def name(self): return "incomplete"
        with pytest.raises(TypeError):
            IncompleteIntegration()

    def test_integration_result_to_dict(self):
        """IntegrationResult.to_dict() must produce correct keys."""
        result = IntegrationResult(
            integration_name="test",
            success=True,
            data={"key": "value"},
        )
        d = result.to_dict()
        assert d["integration"] == "test"
        assert d["success"] is True
        assert d["data"] == {"key": "value"}
        assert "executedAt" in d

    def test_safe_process_catches_exception(self):
        """safe_process() must catch exceptions and return a failure result."""
        class ExplodingIntegration(BaseIntegration):
            @property
            def name(self): return "exploding"
            def process(self, snapshot):
                raise RuntimeError("Integration exploded!")

        result = ExplodingIntegration().safe_process(make_sample_snapshot())
        assert result.success is False
        assert "exploded" in result.error.lower() or "RuntimeError" in result.error

    def test_safe_process_skips_disabled_integration(self):
        """safe_process() must skip and return failure if is_enabled() returns False."""
        class DisabledIntegration(BaseIntegration):
            @property
            def name(self): return "disabled"
            def is_enabled(self): return False
            def process(self, snapshot):
                raise AssertionError("process() should not be called when disabled")

        result = DisabledIntegration().safe_process(make_sample_snapshot())
        assert result.success is False
        assert result.error is not None


# ── JiraIntegration tests ─────────────────────────────────────────────────────

# Patch to force stub mode — tests must never make real Jira API calls
JIRA_STUB_PATCH = "app.services.integrations.jira_stub._get_jira_config"
JIRA_STUB_CONFIG = {"base_url": "", "email": "", "token": "", "project_key": "OPS", "issue_type": "Task"}


class TestJiraIntegration:
    """Tests for the Jira ticketing stub."""

    def test_process_returns_success(self):
        """JiraIntegration.process() must return a successful result."""
        with patch(JIRA_STUB_PATCH, return_value=JIRA_STUB_CONFIG):
            result = JiraIntegration().process(make_sample_snapshot())
        assert result.success is True
        assert result.integration_name == "jira"

    def test_result_has_ticket_id(self):
        """Result must include a simulated ticket ID."""
        with patch(JIRA_STUB_PATCH, return_value=JIRA_STUB_CONFIG):
            result = JiraIntegration().process(make_sample_snapshot())
        assert "ticket_id" in result.data
        assert result.data["ticket_id"].startswith("OPS-")

    def test_result_has_priority(self):
        """Result must include a calculated priority."""
        with patch(JIRA_STUB_PATCH, return_value=JIRA_STUB_CONFIG):
            result = JiraIntegration().process(make_sample_snapshot())
        assert "priority" in result.data
        assert result.data["priority"] in ("P1 - Critical", "P2 - High", "P3 - Medium", "P4 - Low")

    def test_high_error_count_gets_critical_priority(self):
        """5+ errors must get P1 - Critical priority."""
        snapshot = make_sample_snapshot()
        snapshot.errorCount = 5
        with patch(JIRA_STUB_PATCH, return_value=JIRA_STUB_CONFIG):
            result = JiraIntegration().process(snapshot)
        assert result.data["priority"] == "P1 - Critical"

    def test_low_error_count_gets_medium_priority(self):
        """1 error must get P3 - Medium priority."""
        snapshot = make_sample_snapshot()
        snapshot.errorCount = 1
        with patch(JIRA_STUB_PATCH, return_value=JIRA_STUB_CONFIG):
            result = JiraIntegration().process(snapshot)
        assert result.data["priority"] == "P3 - Medium"

    def test_zero_errors_gets_low_priority(self):
        """0 errors must get P4 - Low priority."""
        snapshot = make_sample_snapshot()
        snapshot.errorCount = 0
        with patch(JIRA_STUB_PATCH, return_value=JIRA_STUB_CONFIG):
            result = JiraIntegration().process(snapshot)
        assert result.data["priority"] == "P4 - Low"

    def test_result_has_jira_payload(self):
        """Result must include a full Jira API payload."""
        with patch(JIRA_STUB_PATCH, return_value=JIRA_STUB_CONFIG):
            result = JiraIntegration().process(make_sample_snapshot())
        assert "payload_preview" in result.data
        payload = result.data["payload_preview"]
        assert "fields" in payload
        assert "summary" in payload["fields"]
        assert "issuetype" in payload["fields"]

    def test_stub_mode_is_indicated(self):
        """Result must clearly indicate it's in stub mode."""
        with patch(JIRA_STUB_PATCH, return_value=JIRA_STUB_CONFIG):
            result = JiraIntegration().process(make_sample_snapshot())
        assert result.data.get("mode") == "stub"

    def test_labels_include_service_name(self):
        """Jira labels must include the service name."""
        with patch(JIRA_STUB_PATCH, return_value=JIRA_STUB_CONFIG):
            result = JiraIntegration().process(make_sample_snapshot())
        labels = result.data.get("labels", [])
        assert "payment-service" in labels


# ── AISummaryIntegration tests ────────────────────────────────────────────────

class TestAISummaryIntegration:
    """Tests for the AI incident summary stub."""

    def test_process_returns_success(self):
        """AISummaryIntegration.process() must return a successful result."""
        result = AISummaryIntegration().process(make_sample_snapshot())
        assert result.success is True
        assert result.integration_name == "ai_summary"

    def test_result_has_headline(self):
        """Result must include a non-empty incident headline."""
        result = AISummaryIntegration().process(make_sample_snapshot())
        assert "headline" in result.data
        assert len(result.data["headline"]) > 10

    def test_result_has_severity(self):
        """Result must include a severity level."""
        result = AISummaryIntegration().process(make_sample_snapshot())
        assert "severity" in result.data
        assert result.data["severity"] in ("Critical", "High", "Medium", "Low")

    def test_high_error_count_gets_critical_severity(self):
        """5+ errors with high ratio must be Critical severity."""
        snapshot = make_sample_snapshot()
        snapshot.errorCount = 5
        snapshot.totalLogs = 6
        result = AISummaryIntegration().process(snapshot)
        assert result.data["severity"] == "Critical"

    def test_result_has_root_cause(self):
        """Result must include a root cause hypothesis."""
        result = AISummaryIntegration().process(make_sample_snapshot())
        assert "root_cause_hypothesis" in result.data
        rc = result.data["root_cause_hypothesis"]
        assert "category" in rc
        assert "description" in rc
        assert "confidence" in rc

    def test_db_connection_errors_detected(self):
        """Logs mentioning 'connection' must trigger database_connection root cause."""
        result = AISummaryIntegration().process(make_sample_snapshot())
        rc = result.data["root_cause_hypothesis"]
        assert rc["category"] == "database_connection"

    def test_result_has_incident_timeline(self):
        """Result must include an incident timeline."""
        result = AISummaryIntegration().process(make_sample_snapshot())
        assert "incident_timeline" in result.data
        timeline = result.data["incident_timeline"]
        assert "incident_start" in timeline

    def test_result_has_recommendations(self):
        """Result must include actionable recommendations."""
        result = AISummaryIntegration().process(make_sample_snapshot())
        assert "recommended_actions" in result.data
        assert len(result.data["recommended_actions"]) > 0

    def test_result_has_statistics(self):
        """Result must include correct log statistics."""
        result = AISummaryIntegration().process(make_sample_snapshot())
        stats = result.data["statistics"]
        assert stats["error_count"] == 3
        assert stats["warning_count"] == 2
        assert stats["total_logs"] == 6

    def test_result_has_ai_prompt_preview(self):
        """Result must include the AI prompt that would be sent."""
        result = AISummaryIntegration().process(make_sample_snapshot())
        assert "ai_prompt_preview" in result.data
        prompt = result.data["ai_prompt_preview"]
        assert "payment-service" in prompt
        assert "SRE" in prompt or "incident" in prompt.lower()

    def test_recovery_detected_when_info_after_errors(self):
        """Timeline must show recovery when INFO logs appear after last ERROR."""
        result = AISummaryIntegration().process(make_sample_snapshot())
        timeline = result.data["incident_timeline"]
        assert timeline.get("recovery_status") == "recovered"

    def test_stub_mode_is_indicated(self):
        """Result must clearly indicate stub mode."""
        result = AISummaryIntegration().process(make_sample_snapshot())
        assert result.data.get("mode") == "stub"


# ── POST /snapshot/enrich endpoint tests ─────────────────────────────────────

class TestEnrichEndpoint:
    """Tests for the POST /snapshot/enrich HTTP endpoint."""

    @patch(NR_FETCH_PATCH)
    def test_enrich_without_params_returns_200(self, mock_fetch, client):
        """Calling /snapshot/enrich with no params returns snapshot + empty enrichments note."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        response = client.post("/snapshot/enrich", json=VALID_ENRICH_BODY)
        assert response.status_code == 200

    @patch(NR_FETCH_PATCH)
    def test_enrich_with_jira_param_returns_jira_data(self, mock_fetch, client):
        """?jira=true must include Jira integration result in response."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        with patch(JIRA_STUB_PATCH, return_value=JIRA_STUB_CONFIG):
            response = client.post("/snapshot/enrich?jira=true", json=VALID_ENRICH_BODY)
        assert response.status_code == 200
        data = response.json()
        assert "enrichments" in data
        assert "jira" in data["enrichments"]
        assert data["enrichments"]["jira"]["success"] is True

    @patch(NR_FETCH_PATCH)
    def test_enrich_with_ai_summary_param(self, mock_fetch, client):
        """?ai_summary=true must include AI summary result in response."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        response = client.post("/snapshot/enrich?ai_summary=true", json=VALID_ENRICH_BODY)
        assert response.status_code == 200
        data = response.json()
        assert "ai_summary" in data["enrichments"]
        assert data["enrichments"]["ai_summary"]["success"] is True

    @patch(NR_FETCH_PATCH)
    def test_enrich_with_all_param_runs_all_integrations(self, mock_fetch, client):
        """?all=true must run both Jira and AI integrations."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        response = client.post("/snapshot/enrich?all=true", json=VALID_ENRICH_BODY)
        assert response.status_code == 200
        data = response.json()
        assert "jira" in data["enrichments"]
        assert "ai_summary" in data["enrichments"]

    @patch(NR_FETCH_PATCH)
    def test_enrich_response_still_has_snapshot_fields(self, mock_fetch, client):
        """Enriched response must still contain all standard snapshot fields."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        response = client.post("/snapshot/enrich?all=true", json=VALID_ENRICH_BODY)
        data = response.json()
        required = {"incidentStatus", "serviceName", "timeWindow", "totalLogs", "errorCount", "logs"}
        missing = required - set(data.keys())
        assert not missing, f"Missing snapshot fields: {missing}"

    @patch(NR_FETCH_PATCH)
    def test_enrich_no_logs_returns_404(self, mock_fetch, client):
        """When NR returns no logs, /snapshot/enrich must return 404."""
        mock_fetch.return_value = []
        response = client.post("/snapshot/enrich?all=true", json=VALID_ENRICH_BODY)
        assert response.status_code == 404
        assert response.json()["error"] == "LogsNotFoundException"

    @patch(NR_FETCH_PATCH)
    def test_enrich_jira_ticket_has_correct_priority(self, mock_fetch, client):
        """Jira ticket priority must reflect error count in the snapshot."""
        mock_fetch.return_value = SAMPLE_NR_LOGS   # 3 ERRORs → P2 High
        with patch(JIRA_STUB_PATCH, return_value=JIRA_STUB_CONFIG):
            response = client.post("/snapshot/enrich?jira=true", json=VALID_ENRICH_BODY)
        data = response.json()
        jira_data = data["enrichments"]["jira"]["data"]
        assert jira_data["priority"] == "P2 - High"

    @patch(NR_FETCH_PATCH)
    def test_enrich_ai_summary_detects_db_root_cause(self, mock_fetch, client):
        """AI summary must detect DB connection issue from log messages."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        response = client.post("/snapshot/enrich?ai_summary=true", json=VALID_ENRICH_BODY)
        data = response.json()
        ai_data = data["enrichments"]["ai_summary"]["data"]
        assert ai_data["root_cause_hypothesis"]["category"] == "database_connection"
