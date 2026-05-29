"""
log_generator.py — Test Log Generator for New Relic

Sends realistic sample application logs directly to New Relic
using the Log API (no agent installation required).

This script simulates a payment-service incident:
  - Starts with normal INFO traffic
  - Hits a DB connection failure
  - Cascades into ERRORs and WARNs
  - Recovers

After running this script:
  → Logs appear in New Relic within 30-60 seconds
  → Call POST /snapshot with serviceName="payment-service"
    to fetch and structure these logs

Usage:
  cd "New Relic project"
  source venv/bin/activate
  python log_generator.py

New Relic Log API Docs:
  https://docs.newrelic.com/docs/logs/log-api/introduction-log-api/
"""

import requests
import json
import time
from datetime import datetime, timezone, timedelta

# ─── Configuration ─────────────────────────────────────────────────────────────
# Two different keys are needed for two different NR operations:
#
#  USER_API_KEY  → NerdGraph GraphQL API (querying logs) → NRAK-... key
#  INGEST_KEY    → Log API (sending/ingesting logs)      → License/Ingest key
#
# Where to find INGEST_KEY:
#   New Relic → Profile icon → API Keys → "Ingest - License" section → Copy key

USER_API_KEY = "NRAK-XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"    # For querying (NerdGraph)
INGEST_KEY   = "REPLACE_WITH_YOUR_INGEST_LICENSE_KEY_NRAL"   # For pushing logs to NR


LOG_API_URL  = "https://log-api.newrelic.com/log/v1"  # NR Log Ingestion endpoint
SERVICE_NAME = "payment-service"                      # Service name to use in snapshot query

# ─── Simulated Incident Log Events ────────────────────────────────────────────
# These logs simulate a realistic payment service incident:
# DB connection pool exhausted → timeouts → payment failures → recovery

def make_log(level: str, message: str, offset_seconds: int, trace_id: str = "trace-abc-001") -> dict:
    """Creates a single log entry dict in New Relic Log API format."""
    ts = datetime.now(timezone.utc) - timedelta(seconds=offset_seconds)
    return {
        "timestamp": int(ts.timestamp() * 1000),   # epoch ms
        "level": level,
        "message": message,
        "service.name": SERVICE_NAME,
        "trace.id": trace_id,
        "host": "prod-server-01",
        "environment": "production",
        "logtype": "application",
    }


INCIDENT_LOGS = [
    # Normal traffic before incident
    make_log("INFO",  "Payment request received | user_id=10201 | amount=2500.00", 600),
    make_log("INFO",  "DB connection acquired from pool | pool_size=10 | active=3", 595),
    make_log("INFO",  "Payment authorized | txn_id=TXN-88123 | gateway=stripe",    590),
    make_log("INFO",  "Payment request received | user_id=10202 | amount=750.00",   585),

    # DB pool starts filling up
    make_log("WARN",  "DB connection pool usage high | active=8/10",               300),
    make_log("WARN",  "Slow query detected | query=INSERT payments | duration=2.1s", 295),
    make_log("WARN",  "DB connection pool usage critical | active=10/10",           280),

    # Incident starts — DB connection exhausted
    make_log("ERROR", "DB connection timeout | pool exhausted | wait=30s",          240),
    make_log("ERROR", "Payment processing failed | txn_id=TXN-88201 | reason=DB_TIMEOUT", 235),
    make_log("ERROR", "DB connection timeout | pool exhausted | wait=30s",          230),
    make_log("ERROR", "Payment processing failed | txn_id=TXN-88202 | reason=DB_TIMEOUT", 225),
    make_log("ERROR", "Unhandled exception in PaymentProcessor.process()",          220),
    make_log("ERROR", "DB connection timeout | pool exhausted | wait=30s",          215),
    make_log("ERROR", "Circuit breaker OPEN | service=payment-db | failures=5",    210),

    # Recovery attempts
    make_log("WARN",  "Retrying DB connection | attempt=1/3",                       180),
    make_log("WARN",  "Retrying DB connection | attempt=2/3",                       175),
    make_log("INFO",  "DB connection restored | pool reset | active=1/10",          170),
    make_log("INFO",  "Circuit breaker HALF-OPEN | testing connection",             165),

    # Full recovery
    make_log("INFO",  "Circuit breaker CLOSED | service=payment-db recovered",      120),
    make_log("INFO",  "Payment processing resumed | queue_size=45",                  115),
    make_log("INFO",  "Payment authorized | txn_id=TXN-88250 | gateway=stripe",     110),
    make_log("INFO",  "Payment authorized | txn_id=TXN-88251 | gateway=stripe",     105),
]


def send_logs_to_newrelic(logs: list[dict]) -> bool:
    """
    Sends a batch of log entries to New Relic Log API.

    New Relic Log API accepts JSON in this format:
    [
      {
        "common": { ... shared attributes ... },
        "logs": [ { "timestamp": ..., "message": ..., ... }, ... ]
      }
    ]

    Returns True if successful, False otherwise.
    """
    payload = [
        {
            "common": {
                "attributes": {
                    "service.name": SERVICE_NAME,
                    "host": "prod-server-01",
                    "environment": "production",
                }
            },
            "logs": logs
        }
    ]

    headers = {
        "X-License-Key": INGEST_KEY,   # License key must use X-License-Key header
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            url=LOG_API_URL,
            headers=headers,
            data=json.dumps(payload),
            timeout=30,
        )

        if response.status_code == 202:
            return True
        else:
            print(f"  ✗ Failed | HTTP {response.status_code} | {response.text[:200]}")
            return False

    except requests.exceptions.RequestException as e:
        print(f"  ✗ Network error: {e}")
        return False


def main():
    print("=" * 60)
    print("  New Relic Log Generator")
    print(f"  Service : {SERVICE_NAME}")
    print(f"  Logs    : {len(INCIDENT_LOGS)} entries")
    print(f"  Target  : {LOG_API_URL}")
    print("=" * 60)
    print()

    # Guard: check if the ingest key has been set
    if not INGEST_KEY or "REPLACE" in INGEST_KEY.upper() or len(INGEST_KEY) < 20:
        print("❌ INGEST_KEY not set!")
        print()
        print("   Open log_generator.py and set INGEST_KEY to your")
        print("   New Relic License/Ingest key.")
        print()
        print("   Where to find it:")
        print("   New Relic → Profile icon → API Keys")
        print("   → 'Ingest - License' section → Copy key")
        return

    print(f"Sending {len(INCIDENT_LOGS)} logs to New Relic...")
    success = send_logs_to_newrelic(INCIDENT_LOGS)

    if success:
        print("  ✅ Logs sent successfully! (HTTP 202 Accepted)")
        print()
        print("⏳ Wait 30-60 seconds for logs to appear in New Relic...")
        print()

        # Count down
        for i in range(45, 0, -5):
            print(f"   Waiting... {i}s remaining", end="\r")
            time.sleep(5)

        print()
        print("=" * 60)
        print("✅ Done! Your logs should now be in New Relic.")
        print()
        print("📋 Now test your snapshot utility:")
        print()
        now = datetime.now(timezone.utc)
        start = (now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%S")
        end = now.strftime("%Y-%m-%dT%H:%M:%S")
        print("  curl -X POST http://localhost:8000/snapshot \\")
        print("    -H \"Content-Type: application/json\" \\")
        print("    -d '{")
        print(f'      "serviceName": "{SERVICE_NAME}",')
        print(f'      "startTime": "{start}",')
        print(f'      "endTime": "{end}"')
        print("    }'")
        print()
        print("  OR open: http://localhost:8000/docs")
        print("=" * 60)
    else:
        print()
        print("❌ Failed to send logs. Check:")
        print("   1. API_KEY in this script is correct")
        print("   2. Network connection is available")
        print("   3. New Relic account is active")


if __name__ == "__main__":
    main()
