"""
test_snapshot.py — Unit Tests for POST /snapshot Endpoint

Strategy: Mock NewRelicService.fetch_logs() so tests run without
real NR credentials or network access. All other logic (validation,
normalization, aggregation, routing) is tested against real code paths.

The `client` fixture is provided by conftest.py.

Test Groups:
  TestSnapshotHappyPath      — successful snapshot generation
  TestSnapshotValidation     — input validation failures (400, 422)
  TestSnapshotNewRelicErrors — NR API failure handling (401, 404, 504)
  TestSnapshotEdgeCases      — boundary conditions

Run:
  pytest tests/test_snapshot.py -v
  pytest tests/test_snapshot.py::TestSnapshotHappyPath -v
"""

import pytest
from unittest.mock import patch

# ─── Shared Test Data ──────────────────────────────────────────────────────────

# Realistic sample NR log events (what New Relic API returns)
SAMPLE_NR_LOGS = [
    {
        "timestamp": 1716109351000,
        "level": "ERROR",
        "message": "Database connection timeout after 30s",
        "traceId": "abc123xyz",
        "service.name": "payment-service",
    },
    {
        "timestamp": 1716109400000,
        "level": "WARN",
        "message": "Retry attempt 2 for DB connection",
        "traceId": "abc123xyz",
        "service.name": "payment-service",
    },
    {
        "timestamp": 1716109450000,
        "level": "INFO",
        "message": "Payment request initiated",
        "traceId": "abc123xyz",
        "service.name": "payment-service",
    },
]

# Valid request body — used as base for most tests
VALID_BODY = {
    "serviceName": "payment-service",
    "startTime": "2026-05-19T10:00:00",
    "endTime": "2026-05-19T10:10:00",
    "traceId": "abc123xyz",
}

# Convenience: patch path for the NR fetch method
NR_FETCH_PATCH = "app.services.newrelic_service.NewRelicService.fetch_logs"


# ─── Happy Path Tests ──────────────────────────────────────────────────────────

class TestSnapshotHappyPath:
    """Tests for successful snapshot generation (HTTP 200)."""

    @patch(NR_FETCH_PATCH)
    def test_returns_200(self, mock_fetch, client):
        """Valid request + NR logs → HTTP 200."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        response = client.post("/snapshot", json=VALID_BODY)
        assert response.status_code == 200, (
            f"Expected 200, got {response.status_code}: {response.text}"
        )

    @patch(NR_FETCH_PATCH)
    def test_response_has_all_top_level_fields(self, mock_fetch, client):
        """Response must contain all documented top-level fields."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        data = client.post("/snapshot", json=VALID_BODY).json()

        required = {
            "incidentStatus", "serviceName", "timeWindow",
            "totalLogs", "errorCount", "warningCount", "logs"
        }
        missing = required - set(data.keys())
        assert not missing, f"Missing response fields: {missing}"

    @patch(NR_FETCH_PATCH)
    def test_incident_status_is_snapshot_generated(self, mock_fetch, client):
        """incidentStatus must be 'snapshot-generated' on success."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        data = client.post("/snapshot", json=VALID_BODY).json()
        assert data["incidentStatus"] == "snapshot-generated"

    @patch(NR_FETCH_PATCH)
    def test_total_logs_count_matches_nr_results(self, mock_fetch, client):
        """totalLogs must equal the number of events NR returned."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        data = client.post("/snapshot", json=VALID_BODY).json()
        assert data["totalLogs"] == len(SAMPLE_NR_LOGS)

    @patch(NR_FETCH_PATCH)
    def test_error_count_only_counts_error_level(self, mock_fetch, client):
        """errorCount must count only ERROR/FATAL/CRITICAL level entries."""
        mock_fetch.return_value = SAMPLE_NR_LOGS  # has 1 ERROR
        data = client.post("/snapshot", json=VALID_BODY).json()
        assert data["errorCount"] == 1, f"Expected 1, got {data['errorCount']}"

    @patch(NR_FETCH_PATCH)
    def test_warning_count_only_counts_warn_level(self, mock_fetch, client):
        """warningCount must count only WARN/WARNING level entries."""
        mock_fetch.return_value = SAMPLE_NR_LOGS  # has 1 WARN
        data = client.post("/snapshot", json=VALID_BODY).json()
        assert data["warningCount"] == 1, f"Expected 1, got {data['warningCount']}"

    @patch(NR_FETCH_PATCH)
    def test_service_name_echoed_in_response(self, mock_fetch, client):
        """serviceName in response must match what was requested."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        data = client.post("/snapshot", json=VALID_BODY).json()
        assert data["serviceName"] == VALID_BODY["serviceName"]

    @patch(NR_FETCH_PATCH)
    def test_time_window_echoed_in_response(self, mock_fetch, client):
        """timeWindow object must be present with startTime and endTime."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        data = client.post("/snapshot", json=VALID_BODY).json()
        assert "timeWindow" in data
        assert "startTime" in data["timeWindow"]
        assert "endTime" in data["timeWindow"]

    @patch(NR_FETCH_PATCH)
    def test_each_log_entry_has_required_fields(self, mock_fetch, client):
        """Every log entry must have: timestamp, level, message, service."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        data = client.post("/snapshot", json=VALID_BODY).json()
        for i, log in enumerate(data["logs"]):
            assert "timestamp" in log, f"Log[{i}] missing 'timestamp'"
            assert "level" in log, f"Log[{i}] missing 'level'"
            assert "message" in log, f"Log[{i}] missing 'message'"
            assert "service" in log, f"Log[{i}] missing 'service'"

    @patch(NR_FETCH_PATCH)
    def test_request_without_trace_id_succeeds(self, mock_fetch, client):
        """traceId is optional — omitting it should still return 200."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        body = {k: v for k, v in VALID_BODY.items() if k != "traceId"}
        response = client.post("/snapshot", json=body)
        assert response.status_code == 200

    @patch(NR_FETCH_PATCH)
    def test_trace_id_null_in_response_when_not_provided(self, mock_fetch, client):
        """When traceId not sent, response.traceId must be null."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        body = {k: v for k, v in VALID_BODY.items() if k != "traceId"}
        data = client.post("/snapshot", json=body).json()
        assert data.get("traceId") is None


# ─── Validation Error Tests ────────────────────────────────────────────────────

class TestSnapshotValidation:
    """Tests for input validation failures (HTTP 400 and 422)."""

    def test_missing_service_name_returns_422(self, client):
        """serviceName is required — omitting it → 422 from Pydantic."""
        body = {"startTime": "2026-05-19T10:00:00", "endTime": "2026-05-19T10:10:00"}
        response = client.post("/snapshot", json=body)
        assert response.status_code == 422

    def test_missing_start_time_returns_422(self, client):
        """startTime is required — omitting it → 422 from Pydantic."""
        body = {"serviceName": "payment-service", "endTime": "2026-05-19T10:10:00"}
        response = client.post("/snapshot", json=body)
        assert response.status_code == 422

    def test_missing_end_time_returns_422(self, client):
        """endTime is required — omitting it → 422 from Pydantic."""
        body = {"serviceName": "payment-service", "startTime": "2026-05-19T10:00:00"}
        response = client.post("/snapshot", json=body)
        assert response.status_code == 422

    def test_empty_body_returns_422(self, client):
        """Empty JSON body → 422 (all required fields missing)."""
        response = client.post("/snapshot", json={})
        assert response.status_code == 422

    def test_blank_service_name_returns_422(self, client):
        """Pure whitespace serviceName → 422 from Pydantic field_validator."""
        body = {**VALID_BODY, "serviceName": "   "}
        response = client.post("/snapshot", json=body)
        assert response.status_code == 422

    def test_invalid_start_time_format_returns_422(self, client):
        """Non-ISO startTime string → 422 from Pydantic datetime parsing."""
        body = {**VALID_BODY, "startTime": "not-a-date"}
        response = client.post("/snapshot", json=body)
        assert response.status_code == 422

    def test_invalid_end_time_format_returns_422(self, client):
        """Non-ISO endTime string → 422 from Pydantic datetime parsing."""
        body = {**VALID_BODY, "endTime": "tomorrow"}
        response = client.post("/snapshot", json=body)
        assert response.status_code == 422

    def test_end_time_before_start_time_returns_400(self, client):
        """endTime before startTime → 400 ValidationException (business rule)."""
        body = {
            "serviceName": "payment-service",
            "startTime": "2026-05-19T10:10:00",  # LATER
            "endTime": "2026-05-19T10:00:00",    # EARLIER
        }
        response = client.post("/snapshot", json=body)
        assert response.status_code == 400
        data = response.json()
        assert data["error"] == "ValidationException"

    def test_equal_start_end_time_returns_400(self, client):
        """startTime == endTime → 400 (zero-duration window is invalid)."""
        body = {
            "serviceName": "payment-service",
            "startTime": "2026-05-19T10:00:00",
            "endTime": "2026-05-19T10:00:00",
        }
        response = client.post("/snapshot", json=body)
        assert response.status_code == 400
        data = response.json()
        assert data["error"] == "ValidationException"

    def test_invalid_trace_id_with_spaces_returns_400(self, client):
        """traceId with spaces → 400 ValidationException."""
        body = {**VALID_BODY, "traceId": "invalid trace with spaces"}
        response = client.post("/snapshot", json=body)
        assert response.status_code == 400
        data = response.json()
        assert data["error"] == "ValidationException"

    def test_invalid_trace_id_with_special_chars_returns_400(self, client):
        """traceId with special characters → 400 ValidationException."""
        body = {**VALID_BODY, "traceId": "abc!@#$%"}
        response = client.post("/snapshot", json=body)
        assert response.status_code == 400

    def test_422_error_response_has_correct_structure(self, client):
        """422 error response must have 'error', 'message', 'detail' fields."""
        body = {"startTime": "2026-05-19T10:00:00", "endTime": "2026-05-19T10:10:00"}
        data = client.post("/snapshot", json=body).json()
        assert "error" in data
        assert "message" in data
        assert "detail" in data

    def test_400_error_response_has_correct_structure(self, client):
        """400 error response must have 'error', 'message', 'detail' fields."""
        body = {
            "serviceName": "svc",
            "startTime": "2026-05-19T10:10:00",
            "endTime": "2026-05-19T10:00:00",
        }
        data = client.post("/snapshot", json=body).json()
        assert "error" in data
        assert "message" in data
        assert "detail" in data


# ─── New Relic Error Tests ─────────────────────────────────────────────────────

class TestSnapshotNewRelicErrors:
    """Tests for NR API failure scenarios."""

    @patch(NR_FETCH_PATCH)
    def test_empty_nr_results_returns_404(self, mock_fetch, client):
        """NR returns no logs → 404 LogsNotFoundException."""
        mock_fetch.return_value = []
        response = client.post("/snapshot", json=VALID_BODY)
        assert response.status_code == 404
        data = response.json()
        assert data["error"] == "LogsNotFoundException"

    @patch(NR_FETCH_PATCH)
    def test_nr_auth_failure_returns_401(self, mock_fetch, client):
        """Invalid API key → 401 NewRelicAuthException."""
        from app.utils.exceptions import NewRelicAuthException
        mock_fetch.side_effect = NewRelicAuthException(
            message="New Relic authentication failed.",
            detail="HTTP 401: invalid API key."
        )
        response = client.post("/snapshot", json=VALID_BODY)
        assert response.status_code == 401
        data = response.json()
        assert data["error"] == "NewRelicAuthException"

    @patch(NR_FETCH_PATCH)
    def test_nr_timeout_returns_504(self, mock_fetch, client):
        """NR times out → 504 NewRelicTimeoutException."""
        from app.utils.exceptions import NewRelicTimeoutException
        mock_fetch.side_effect = NewRelicTimeoutException(
            message="New Relic API request timed out.",
            detail="No response within 10 seconds."
        )
        response = client.post("/snapshot", json=VALID_BODY)
        assert response.status_code == 504
        data = response.json()
        assert data["error"] == "NewRelicTimeoutException"

    @patch(NR_FETCH_PATCH)
    def test_nr_api_error_returns_502(self, mock_fetch, client):
        """NR returns 5xx → 502 NewRelicAPIException."""
        from app.utils.exceptions import NewRelicAPIException
        mock_fetch.side_effect = NewRelicAPIException(
            message="New Relic API returned an error.",
            detail="HTTP 503: Service Unavailable"
        )
        response = client.post("/snapshot", json=VALID_BODY)
        assert response.status_code == 502
        data = response.json()
        assert data["error"] == "NewRelicAPIException"


# ─── Edge Case Tests ───────────────────────────────────────────────────────────

class TestSnapshotEdgeCases:
    """Boundary condition and edge case tests."""

    @patch(NR_FETCH_PATCH)
    def test_single_log_entry(self, mock_fetch, client):
        """Snapshot with exactly 1 log entry should work correctly."""
        single_log = [SAMPLE_NR_LOGS[0]]
        mock_fetch.return_value = single_log
        data = client.post("/snapshot", json=VALID_BODY).json()
        assert data["totalLogs"] == 1
        assert len(data["logs"]) == 1

    @patch(NR_FETCH_PATCH)
    def test_all_error_logs(self, mock_fetch, client):
        """All ERROR logs → errorCount equals totalLogs."""
        all_errors = [
            {**log, "level": "ERROR"} for log in SAMPLE_NR_LOGS
        ]
        mock_fetch.return_value = all_errors
        data = client.post("/snapshot", json=VALID_BODY).json()
        assert data["errorCount"] == data["totalLogs"]
        assert data["warningCount"] == 0

    @patch(NR_FETCH_PATCH)
    def test_log_with_missing_level_defaults_to_unknown(self, mock_fetch, client):
        """Log entries missing 'level' field should default to 'UNKNOWN'."""
        log_without_level = [{"timestamp": 1716109351000, "message": "test", "service.name": "svc"}]
        mock_fetch.return_value = log_without_level
        body = {**VALID_BODY, "traceId": None}
        del body["traceId"]
        data = client.post("/snapshot", json=body).json()
        assert data["totalLogs"] == 1
        assert data["logs"][0]["level"] == "UNKNOWN"

    @patch(NR_FETCH_PATCH)
    def test_valid_hyphenated_trace_id_accepted(self, mock_fetch, client):
        """UUID-style traceId with hyphens should be accepted."""
        mock_fetch.return_value = SAMPLE_NR_LOGS
        body = {**VALID_BODY, "traceId": "550e8400-e29b-41d4-a716-446655440000"}
        response = client.post("/snapshot", json=body)
        assert response.status_code == 200

    def test_content_type_must_be_json(self, client):
        """Non-JSON content type should return 422."""
        response = client.post(
            "/snapshot",
            content="not json",
            headers={"Content-Type": "text/plain"},
        )
        assert response.status_code == 422
