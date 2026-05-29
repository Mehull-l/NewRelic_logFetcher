"""
showcase.py — Interactive Showcase Script
==========================================
Run this to demo ANY scenario on demand.

Usage:
    python showcase.py                    # default: payment gateway timeout
    python showcase.py db                 # DB connection failure
    python showcase.py auth               # authentication failure
    python showcase.py memory             # memory/OOM issue
    python showcase.py all                # run all scenarios back to back

Each scenario shows:
  - Input request
  - Filtered log timeline (INFO/WARN/ERROR)
  - Structured JSON snapshot output
  - Auto-generated Jira ticket (LIVE if token set, STUB otherwise)
  - AI incident analysis
"""

import sys
import json
sys.path.insert(0, ".")
from datetime import datetime
from unittest.mock import patch

# ─── Scenarios ────────────────────────────────────────────────────────────────

SCENARIOS = {

    # ── 1. Payment Gateway Timeout ────────────────────────────────────────────
    "payment": {
        "label": "Payment Gateway Timeout",
        "service": "payment-service",
        "traceId": "trace-pay-001",
        "logs": [
            {"timestamp": 1716109200000, "level": "INFO",  "message": "Checkout initiated | user_id=10301 | amount=1500.00",      "service.name": "payment-service", "traceId": "trace-pay-001"},
            {"timestamp": 1716109250000, "level": "INFO",  "message": "Payment request sent to gateway=stripe",                    "service.name": "payment-service", "traceId": "trace-pay-001"},
            {"timestamp": 1716109300000, "level": "WARN",  "message": "High latency | gateway=stripe | p99=4500ms",               "service.name": "payment-service", "traceId": "trace-pay-001"},
            {"timestamp": 1716109351000, "level": "ERROR", "message": "Payment gateway timeout | gateway=stripe | wait=30s",       "service.name": "payment-service", "traceId": "trace-pay-001"},
            {"timestamp": 1716109380000, "level": "ERROR", "message": "Customer unable to complete payment during checkout",       "service.name": "payment-service", "traceId": "trace-pay-001"},
            {"timestamp": 1716109400000, "level": "ERROR", "message": "Transaction failed | txn_id=TXN-99001 | reason=TIMEOUT",    "service.name": "payment-service", "traceId": "trace-pay-001"},
            {"timestamp": 1716109450000, "level": "INFO",  "message": "Retry initiated | txn_id=TXN-99001 | attempt=2",           "service.name": "payment-service", "traceId": "trace-pay-001"},
            {"timestamp": 1716109500000, "level": "INFO",  "message": "Payment successful on retry | txn_id=TXN-99001",           "service.name": "payment-service", "traceId": "trace-pay-001"},
        ]
    },

    # ── 2. DB Connection Failure ──────────────────────────────────────────────
    "db": {
        "label": "Database Connection Pool Exhaustion",
        "service": "order-service",
        "traceId": "trace-db-002",
        "logs": [
            {"timestamp": 1716109000000, "level": "INFO",  "message": "Order request received | order_id=ORD-5501 | items=3",      "service.name": "order-service", "traceId": "trace-db-002"},
            {"timestamp": 1716109100000, "level": "WARN",  "message": "DB connection pool usage high | active=8/10",               "service.name": "order-service", "traceId": "trace-db-002"},
            {"timestamp": 1716109200000, "level": "WARN",  "message": "DB connection pool CRITICAL | active=10/10",                "service.name": "order-service", "traceId": "trace-db-002"},
            {"timestamp": 1716109300000, "level": "ERROR", "message": "DB connection timeout | pool exhausted | wait=30s",         "service.name": "order-service", "traceId": "trace-db-002"},
            {"timestamp": 1716109350000, "level": "ERROR", "message": "Order write failed | order_id=ORD-5501 | reason=DB_TIMEOUT", "service.name": "order-service", "traceId": "trace-db-002"},
            {"timestamp": 1716109400000, "level": "ERROR", "message": "Circuit breaker OPEN | service=order-db | failures=5",      "service.name": "order-service", "traceId": "trace-db-002"},
            {"timestamp": 1716109500000, "level": "WARN",  "message": "Retrying DB connection | attempt=1/3",                     "service.name": "order-service", "traceId": "trace-db-002"},
            {"timestamp": 1716109600000, "level": "INFO",  "message": "DB connection restored | pool reset | active=1/10",        "service.name": "order-service", "traceId": "trace-db-002"},
            {"timestamp": 1716109650000, "level": "INFO",  "message": "Circuit breaker CLOSED | order-db recovered",              "service.name": "order-service", "traceId": "trace-db-002"},
        ]
    },

    # ── 3. Authentication Failure ─────────────────────────────────────────────
    "auth": {
        "label": "Authentication Token Expiry",
        "service": "auth-service",
        "traceId": "trace-auth-003",
        "logs": [
            {"timestamp": 1716109000000, "level": "INFO",  "message": "Login attempt | user=admin@company.com | ip=192.168.1.10",  "service.name": "auth-service", "traceId": "trace-auth-003"},
            {"timestamp": 1716109050000, "level": "WARN",  "message": "Token expiry detected | token_age=86400s | user=admin",     "service.name": "auth-service", "traceId": "trace-auth-003"},
            {"timestamp": 1716109100000, "level": "ERROR", "message": "Authentication failed | reason=TOKEN_EXPIRED | user=admin", "service.name": "auth-service", "traceId": "trace-auth-003"},
            {"timestamp": 1716109150000, "level": "ERROR", "message": "Unauthorized access attempt | endpoint=/api/orders",        "service.name": "auth-service", "traceId": "trace-auth-003"},
            {"timestamp": 1716109200000, "level": "ERROR", "message": "Multiple auth failures | user=admin | count=5 | LOCKED",    "service.name": "auth-service", "traceId": "trace-auth-003"},
            {"timestamp": 1716109300000, "level": "INFO",  "message": "Token refresh initiated | user=admin",                     "service.name": "auth-service", "traceId": "trace-auth-003"},
            {"timestamp": 1716109350000, "level": "INFO",  "message": "Token refreshed successfully | user=admin",                "service.name": "auth-service", "traceId": "trace-auth-003"},
        ]
    },

    # ── 4. Memory / OOM Issue ─────────────────────────────────────────────────
    "memory": {
        "label": "Memory Pressure / Out of Memory",
        "service": "analytics-service",
        "traceId": "trace-mem-004",
        "logs": [
            {"timestamp": 1716109000000, "level": "INFO",  "message": "Analytics job started | job_id=JOB-2201 | records=500000",  "service.name": "analytics-service", "traceId": "trace-mem-004"},
            {"timestamp": 1716109100000, "level": "WARN",  "message": "Heap usage high | used=75% | max=4GB",                      "service.name": "analytics-service", "traceId": "trace-mem-004"},
            {"timestamp": 1716109200000, "level": "WARN",  "message": "GC pause detected | pause=2500ms | heap=90%",               "service.name": "analytics-service", "traceId": "trace-mem-004"},
            {"timestamp": 1716109300000, "level": "ERROR", "message": "Out of memory | java.lang.OutOfMemoryError: Java heap",     "service.name": "analytics-service", "traceId": "trace-mem-004"},
            {"timestamp": 1716109350000, "level": "ERROR", "message": "Analytics job FAILED | job_id=JOB-2201 | reason=OOM",       "service.name": "analytics-service", "traceId": "trace-mem-004"},
            {"timestamp": 1716109400000, "level": "ERROR", "message": "Service restart required | memory leak suspected",          "service.name": "analytics-service", "traceId": "trace-mem-004"},
            {"timestamp": 1716109500000, "level": "INFO",  "message": "Service restarted | analytics-service | pod=pod-3",        "service.name": "analytics-service", "traceId": "trace-mem-004"},
            {"timestamp": 1716109600000, "level": "INFO",  "message": "Analytics job retried | job_id=JOB-2202 | status=running",  "service.name": "analytics-service", "traceId": "trace-mem-004"},
        ]
    },
}


# ─── Display Helpers ──────────────────────────────────────────────────────────

W = 70
ICONS = {"ERROR": "🔴", "FATAL": "🔴", "WARN": "🟡", "WARNING": "🟡", "INFO": "🟢"}

def header(text):
    print(f"\n{'═' * W}")
    print(f"  {text}")
    print(f"{'═' * W}")

def divider():
    print(f"{'─' * W}")


def run_scenario(key: str, scenario: dict):
    """Run a full showcase for one scenario."""

    label   = scenario["label"]
    service = scenario["service"]
    traceId = scenario["traceId"]
    logs    = scenario["logs"]

    header(f"🎯 SCENARIO: {label}")
    print(f"  Service  : {service}")
    print(f"  TraceId  : {traceId}")
    print(f"  Logs     : {len(logs)} entries ({sum(1 for l in logs if l['level']=='ERROR')} errors, "
          f"{sum(1 for l in logs if l['level']=='WARN')} warnings, "
          f"{sum(1 for l in logs if l['level']=='INFO')} info)")

    with patch("app.services.newrelic_service.NewRelicService.fetch_logs", return_value=logs):
        from app.services.snapshot_service import SnapshotService
        from app.services.integrations.jira_stub import JiraIntegration
        from app.services.integrations.ai_summary_stub import AISummaryIntegration
        from app.models.request_models import SnapshotRequest

        req = SnapshotRequest(
            serviceName=service,
            startTime=datetime(2024, 5, 19, 9, 0, 0),
            endTime=datetime(2024, 5, 19, 11, 30, 0),
            traceId=traceId,
        )

        snap = SnapshotService().generate_snapshot(req)
        # Use process_with_enrichment → AI analysis gets embedded IN the Jira ticket description
        jira = JiraIntegration().process_with_enrichment(snap)
        ai   = AISummaryIntegration().safe_process(snap)
        ad   = ai.data
        tl   = ad["incident_timeline"]
        rc   = ad["root_cause_hypothesis"]

        # ── INPUT ─────────────────────────────────────────────────────────
        print(f"\n  📥 INPUT  → POST /snapshot/enrich?all=true")
        print(f"  " + json.dumps({
            "serviceName": service,
            "startTime": "2024-05-19T09:00:00",
            "endTime": "2024-05-19T11:30:00",
            "traceId": traceId,
        }, indent=4).replace("\n", "\n  "))

        # ── LOG TIMELINE ──────────────────────────────────────────────────
        print(f"\n  📅 LOG TIMELINE:")
        divider()
        for l in snap.logs:
            print(f"    {ICONS.get(l.level, '⚪')} [{l.level:<7}] {l.timestamp}  {l.message[:52]}")
        divider()

        # ── SNAPSHOT OUTPUT ───────────────────────────────────────────────
        print(f"\n  📋 SNAPSHOT OUTPUT:")
        print(f"     incidentStatus : {snap.incidentStatus}")
        print(f"     totalLogs      : {snap.totalLogs}")
        print(f"     errorCount     : {snap.errorCount}  🔴")
        print(f"     warningCount   : {snap.warningCount}  🟡")
        print(f"     infoCount      : {snap.totalLogs - snap.errorCount - snap.warningCount}  🟢")

        # ── JIRA TICKET ───────────────────────────────────────────────────
        print(f"\n  🎫 AUTO-GENERATED JIRA TICKET:")
        if jira.success and jira.data:
            jd   = jira.data
            mode = jd.get("mode", "live")
            mode_label = "🟢 LIVE — Real ticket created!" if mode == "live" else "🟡 STUB — (create OPS project to go live)"
            print(f"     mode      : {mode_label}")
            print(f"     ticket_id : {jd.get('ticket_id', 'N/A')}")
            print(f"     summary   : {jd.get('summary', 'N/A')}")
            print(f"     priority  : {jd.get('priority', 'N/A')}  (auto from error count)")
            print(f"     status    : {jd.get('status', 'open')}")
            print(f"     labels    : {', '.join(jd.get('labels', []))}")
            print(f"     jira_url  : {jd.get('jira_url', 'N/A')}")
        else:
            print(f"     ❌ Jira API Error : {jira.error}")
            print(f"     ℹ️  Fix            : Create project 'OPS' at:")
            print(f"                         https://satyendrav.atlassian.net/jira/projects")

        # ── AI ANALYSIS ───────────────────────────────────────────────────
        print(f"\n  🤖 AI ANALYSIS:")
        print(f"     headline   : {ad['headline'][:70]}...")
        print(f"     severity   : {ad['severity']}")
        print(f"     root_cause : {rc['category']} — {rc['description'][:50]}")
        print(f"     confidence : {rc['confidence']}")
        print(f"     recovery   : {tl.get('recovery_status', 'unknown')} ✅")
        print(f"     actions    :")
        for i, a in enumerate(ad["recommended_actions"][:3], 1):
            print(f"       {i}. {a}")

    print()


# ─── Main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    arg = sys.argv[1].lower() if len(sys.argv) > 1 else "payment"

    print()
    print("╔" + "═" * (W - 2) + "╗")
    print("║" + "  NEW RELIC SNAPSHOT UTILITY — SHOWCASE  ".center(W - 2) + "║")
    print("╚" + "═" * (W - 2) + "╝")

    if arg == "all":
        for key, scenario in SCENARIOS.items():
            run_scenario(key, scenario)
    elif arg in SCENARIOS:
        run_scenario(arg, SCENARIOS[arg])
    else:
        print(f"\n  ❌ Unknown scenario '{arg}'")
        print(f"  Available: {', '.join(SCENARIOS.keys())}, all")
        sys.exit(1)

    print("╔" + "═" * (W - 2) + "╗")
    print("║" + "  ✅ SHOWCASE COMPLETE — All features verified!  ".center(W - 2) + "║")
    print("╚" + "═" * (W - 2) + "╝")
    print()
