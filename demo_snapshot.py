"""
demo_snapshot.py — Local End-to-End Demo for New Relic Snapshot Utility

This script demonstrates the full working snapshot API by temporarily
overriding the New Relic service with realistic mock log data.

No license key or log ingestion needed — runs against your local server.

Usage:
  # Terminal 1: make sure server is running
  uvicorn app.main:app --reload

  # Terminal 2: run this demo
  source venv/bin/activate
  python demo_snapshot.py
"""

import sys
import json
import time
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

# Add project root to path
sys.path.insert(0, ".")


# ─── Simulated NR Log Data ─────────────────────────────────────────────────────
# These are realistic logs matching what New Relic would return for a
# payment-service DB connection failure incident

MOCK_INCIDENT_LOGS = [
    {"timestamp": 1716109000000, "level": "INFO",  "message": "Payment request received | user_id=10201 | amount=2500.00", "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109050000, "level": "INFO",  "message": "DB connection acquired from pool | pool_size=10 | active=3",  "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109100000, "level": "INFO",  "message": "Payment authorized | txn_id=TXN-88123 | gateway=stripe",     "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109200000, "level": "WARN",  "message": "DB connection pool usage high | active=8/10",                "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109250000, "level": "WARN",  "message": "Slow query detected | query=INSERT payments | duration=2.1s","service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109300000, "level": "WARN",  "message": "DB connection pool usage CRITICAL | active=10/10",           "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109351000, "level": "ERROR", "message": "DB connection timeout | pool exhausted | wait=30s",          "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109380000, "level": "ERROR", "message": "Payment failed | txn_id=TXN-88201 | reason=DB_TIMEOUT",      "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109400000, "level": "ERROR", "message": "DB connection timeout | pool exhausted | wait=30s",          "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109420000, "level": "ERROR", "message": "Payment failed | txn_id=TXN-88202 | reason=DB_TIMEOUT",      "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109440000, "level": "ERROR", "message": "Unhandled exception in PaymentProcessor.process()",          "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109460000, "level": "ERROR", "message": "Circuit breaker OPEN | service=payment-db | failures=5",     "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109500000, "level": "WARN",  "message": "Retrying DB connection | attempt=1/3",                       "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109550000, "level": "WARN",  "message": "Retrying DB connection | attempt=2/3",                       "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109600000, "level": "INFO",  "message": "DB connection restored | pool reset | active=1/10",          "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109650000, "level": "INFO",  "message": "Circuit breaker CLOSED | payment-db recovered",              "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109700000, "level": "INFO",  "message": "Payment processing resumed | queued_payments=45",            "service.name": "payment-service", "traceId": "trace-abc-001"},
    {"timestamp": 1716109750000, "level": "INFO",  "message": "Payment authorized | txn_id=TXN-88250 | gateway=stripe",     "service.name": "payment-service", "traceId": "trace-abc-001"},
]


def print_separator(char="─", width=64):
    print(char * width)


def run_demo():
    print()
    print_separator("═")
    print("  🔍 New Relic Incident Log Snapshot Utility — Live Demo")
    print_separator("═")
    print()
    print("  Simulating: payment-service DB connection failure incident")
    print(f"  Mock logs  : {len(MOCK_INCIDENT_LOGS)} entries (INFO / WARN / ERROR)")
    print()

    # Patch NewRelicService.fetch_logs to return mock data
    with patch("app.services.newrelic_service.NewRelicService.fetch_logs") as mock_fetch:
        mock_fetch.return_value = MOCK_INCIDENT_LOGS

        from app.services.snapshot_service import SnapshotService
        from app.models.request_models import SnapshotRequest

        # Build a realistic request (window covers the mock log timestamps)
        request = SnapshotRequest(
            serviceName="payment-service",
            startTime=datetime(2024, 5, 19, 9, 30, 0),
            endTime=datetime(2024, 5, 19, 11, 30, 0),
            traceId="trace-abc-001",
        )

        print("  📤 Request:")
        print_separator()
        print(f"  serviceName : {request.serviceName}")
        print(f"  startTime   : {request.startTime}")
        print(f"  endTime     : {request.endTime}")
        print(f"  traceId     : {request.traceId}")
        print()

        print("  ⏳ Calling SnapshotService.generate_snapshot()...")
        time.sleep(0.5)

        service = SnapshotService()
        snapshot = service.generate_snapshot(request)

        print()
        print("  ✅ Snapshot generated successfully!")
        print()
        print_separator("═")
        print("  📋 SNAPSHOT RESPONSE")
        print_separator("═")
        print()
        print(f"  Status       : {snapshot.incidentStatus}")
        print(f"  Service      : {snapshot.serviceName}")
        print(f"  Time Window  : {snapshot.timeWindow.startTime} → {snapshot.timeWindow.endTime}")
        print(f"  Trace ID     : {snapshot.traceId}")
        print()
        print_separator()
        print(f"  Total Logs   : {snapshot.totalLogs}")
        print(f"  Errors       : {snapshot.errorCount}  ← critical failures")
        print(f"  Warnings     : {snapshot.warningCount}  ← early indicators")
        print(f"  Info         : {snapshot.totalLogs - snapshot.errorCount - snapshot.warningCount}  ← normal traffic")
        print_separator()
        print()

        # Show log timeline
        print("  📅 Log Timeline (newest → oldest):")
        print()
        level_icons = {
            "ERROR": "🔴",
            "FATAL": "🔴",
            "WARN":  "🟡",
            "WARNING": "🟡",
            "INFO":  "🟢",
        }
        for log in snapshot.logs:
            icon = level_icons.get(log.level, "⚪")
            print(f"  {icon} [{log.level:<7}] {log.timestamp}  {log.message[:60]}")

        print()
        print_separator("═")
        print()

        # Print full JSON response
        print("  🗂  Full JSON Response (what POST /snapshot returns):")
        print()
        snapshot_dict = snapshot.model_dump()
        print(json.dumps(snapshot_dict, indent=4, default=str))
        print()
        print_separator("═")
        print("  ✅ Demo Complete!")
        print()
        print("  🚀 To test via HTTP API:")
        print()
        print("  curl -X POST http://localhost:8000/snapshot \\")
        print("    -H \"Content-Type: application/json\" \\")
        print("    -d '{")
        print('      "serviceName": "payment-service",')
        print('      "startTime": "2024-05-19T09:30:00",')
        print('      "endTime": "2024-05-19T11:30:00",')
        print('      "traceId": "trace-abc-001"')
        print("    }'")
        print()
        print("  🌐 Or open: http://localhost:8000/docs")
        print_separator("═")
        print()


if __name__ == "__main__":
    run_demo()
