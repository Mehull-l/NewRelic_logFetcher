# 🔍 New Relic Incident Log Snapshot Utility

A **production-grade Python FastAPI** backend utility that fetches application logs from **New Relic** for a specific incident/failure time window and generates a structured debugging snapshot for support teams and AI/ticketing integrations.

---

## 📋 Table of Contents

1. [Project Overview](#-project-overview)
2. [Features](#-features)
3. [Architecture](#-architecture)
4. [Folder Structure](#-folder-structure)
5. [Installation](#-installation)
6. [Environment Setup](#-environment-setup)
7. [Running Locally](#-running-locally)
8. [Running with Docker](#-running-with-docker)
9. [API Reference](#-api-reference)
10. [Curl Examples](#-curl-examples)
11. [Postman Testing Guide](#-postman-testing-guide)
12. [Running Tests](#-running-tests)
13. [Logging Details](#-logging-details)
14. [Troubleshooting](#-troubleshooting)
15. [Future Enhancements](#-future-enhancements)
16. [Sample API Responses](#-sample-api-responses)

---

## 🎯 Project Overview

During production incidents, support engineers waste valuable time manually searching through New Relic logs. This utility solves that by:

1. **Accepting a simple API request** with service name + time window
2. **Querying New Relic's NRDB** using dynamically-built NRQL queries
3. **Returning a structured JSON snapshot** with normalized logs, error/warning counts, and incident metadata

The snapshot format is designed to be ready for **direct ticket enrichment** (Jira, ServiceNow) or **AI-powered root cause analysis**.

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🔌 REST API | FastAPI endpoints with Swagger UI docs |
| 📊 New Relic Integration | Real NRDB queries via Insights API |
| ⏱️ Time Window Filtering | Filter logs by precise start/end timestamps |
| 🔎 Trace ID Filtering | Correlate logs for a specific distributed trace |
| 📈 Log Aggregation | Auto-counts errors, warnings, total logs |
| ✅ Input Validation | Pydantic + custom business validators |
| 🚨 Exception Handling | Centralized middleware with structured error responses |
| 📝 Professional Logging | Rotating file + console logging |
| 🐳 Docker Support | Production-ready Dockerfile |
| 🧪 Unit Tests | Pytest test suite with mocking |
| 📖 Swagger UI | Auto-generated API docs at `/docs` |
| 💚 Health Check | Load balancer / k8s probe endpoint |

---

## 🏗️ Architecture

```
Client (Postman/cURL/Jira Bot)
          │
          ▼
    ┌─────────────┐
    │  FastAPI     │   ← HTTP layer (routes/)
    │  main.py     │   ← App setup, middleware registration
    └──────┬───────┘
           │
           ▼
    ┌──────────────────┐
    │  Exception        │   ← middleware/exception_handler.py
    │  Handler          │   ← Converts all exceptions → structured JSON
    └──────┬────────────┘
           │
           ▼
    ┌──────────────────┐
    │  SnapshotService │   ← services/snapshot_service.py
    │  (Business Logic)│   ← Validate → Query → Fetch → Normalize → Assemble
    └──────┬────────────┘
           │
           ▼
    ┌──────────────────┐
    │  NewRelicService │   ← services/newrelic_service.py
    │  (NR API Client) │   ← HTTP call to NR NRDB Insights API
    └──────┬────────────┘
           │
           ▼
    ┌──────────────────────────────────┐
    │  New Relic NRDB                  │   ← External: insights-api.newrelic.com
    │  (NRQL → Log Events)            │
    └──────────────────────────────────┘
```

**Key Design Principles:**
- **Fat Service, Thin Route** — routes only handle HTTP; business logic lives in services
- **Isolated NR Layer** — all New Relic communication in one place (easy to swap/mock)
- **Dependency Injection** — services injected into routes via `Depends()`
- **Custom Exception Hierarchy** — precise HTTP codes per error type

---

## 📁 Folder Structure

```
project-root/
│
├── app/
│   ├── main.py                    ← FastAPI app, routers, middleware registration
│   ├── config/
│   │   └── settings.py            ← Pydantic settings, loads .env
│   ├── routes/
│   │   ├── health_routes.py       ← GET /health
│   │   └── snapshot_routes.py     ← POST /snapshot
│   ├── services/
│   │   ├── newrelic_service.py    ← New Relic API HTTP client
│   │   └── snapshot_service.py    ← Core orchestration logic
│   ├── models/
│   │   ├── request_models.py      ← Pydantic request body models
│   │   └── response_models.py     ← Pydantic response models
│   ├── utils/
│   │   ├── logger.py              ← Rotating file + console logging setup
│   │   ├── exceptions.py          ← Custom exception hierarchy
│   │   ├── validators.py          ← Business-level validators
│   │   └── helpers.py             ← NRQL builder, formatters, normalizers
│   └── middleware/
│       └── exception_handler.py   ← Global exception → HTTP response mapping
│
├── tests/
│   ├── test_health.py             ← Health endpoint tests
│   └── test_snapshot.py           ← Snapshot endpoint tests (with mocks)
│
├── logs/
│   └── app.log                    ← Rotating application log file
│
├── sample_requests/
│   └── api_requests.http          ← VS Code REST Client sample requests
│
├── .env                           ← Your actual secrets (NOT committed to Git)
├── .env.example                   ← Template for .env (safe to commit)
├── .gitignore                     ← Protects secrets and build artifacts
├── requirements.txt               ← Python dependencies
├── Dockerfile                     ← Container build instructions
└── README.md                      ← This file
```

---

## 🚀 Installation

### Prerequisites

- Python 3.11 or higher
- pip
- A New Relic account with an API key
- (Optional) Docker

### Step 1: Clone the Repository

```bash
git clone https://github.com/your-org/newrelic-snapshot-utility.git
cd newrelic-snapshot-utility
```

### Step 2: Create Virtual Environment

```bash
# Create
python3 -m venv venv

# Activate (macOS/Linux)
source venv/bin/activate

# Activate (Windows)
venv\Scripts\activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

---

## ⚙️ Environment Setup

### Step 1: Copy the Example File

```bash
cp .env.example .env
```

### Step 2: Fill in Your Values

Open `.env` and set your real credentials:

```env
NEW_RELIC_API_KEY=NRAK-XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX
NEW_RELIC_ACCOUNT_ID=12345678
NEW_RELIC_QUERY_URL=https://insights-api.newrelic.com/v1/accounts/{account_id}/query
NEW_RELIC_TIMEOUT=30

HOST=0.0.0.0
PORT=8000
DEBUG=false
LOG_LEVEL=INFO
```

### How to Get Your New Relic API Key

1. Log in to [one.newrelic.com](https://one.newrelic.com)
2. Click your **profile icon** (top right) → **API Keys**
3. Click **Create a key**
4. Select **User Key** type
5. Copy the key (starts with `NRAK-...`)

### How to Find Your Account ID

1. Log in to [one.newrelic.com](https://one.newrelic.com)
2. Click your **profile icon** → **Account Settings**
3. Your Account ID is displayed at the top

---

## 🏃 Running Locally

```bash
# Activate virtual environment first
source venv/bin/activate

# Start the server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# The --reload flag auto-restarts on code changes (development only)
```

The API is now available at:
- **API Base**: `http://localhost:8000`
- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`
- **Health Check**: `http://localhost:8000/health`

---

## 🐳 Running with Docker

### Build the Image

```bash
docker build -t newrelic-snapshot-utility .
```

### Run the Container

```bash
docker run -p 8000:8000 --env-file .env newrelic-snapshot-utility
```

### Verify It's Running

```bash
curl http://localhost:8000/health
# Expected: {"status":"UP","service":"New Relic Snapshot Utility","version":"1.0.0"}
```

### Stop the Container

```bash
docker stop $(docker ps -q --filter ancestor=newrelic-snapshot-utility)
```

---

## 📡 API Reference

### GET /health

Returns service health status.

**Response: 200 OK**
```json
{
  "status": "UP",
  "service": "New Relic Incident Log Snapshot Utility",
  "version": "1.0.0"
}
```

---

### POST /snapshot

Generates a structured log snapshot from New Relic for an incident time window.

**Request Body:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `serviceName` | string | ✅ Yes | Service name as registered in New Relic |
| `startTime` | datetime | ✅ Yes | Incident window start (ISO 8601) |
| `endTime` | datetime | ✅ Yes | Incident window end (ISO 8601) |
| `traceId` | string | ❌ Optional | Filter by specific distributed trace ID |

**HTTP Status Codes:**

| Code | Meaning |
|------|---------|
| `200` | Snapshot generated successfully |
| `400` | Business validation failed (bad time window, blank serviceName) |
| `401` | New Relic API key is invalid/expired |
| `404` | No logs found for the given criteria |
| `422` | Request body schema validation failed (missing/wrong type fields) |
| `500` | Internal server error |
| `502` | New Relic API returned an error |
| `504` | New Relic API request timed out |

---

## 🌀 Curl Examples

### Health Check

```bash
curl -X GET http://localhost:8000/health
```

### Generate Snapshot (with traceId)

```bash
curl -X POST http://localhost:8000/snapshot \
  -H "Content-Type: application/json" \
  -d '{
    "serviceName": "payment-service",
    "startTime": "2026-05-19T10:00:00",
    "endTime": "2026-05-19T10:10:00",
    "traceId": "abc123xyz"
  }'
```

### Generate Snapshot (without traceId)

```bash
curl -X POST http://localhost:8000/snapshot \
  -H "Content-Type: application/json" \
  -d '{
    "serviceName": "order-processor",
    "startTime": "2026-05-19T09:00:00",
    "endTime": "2026-05-19T09:30:00"
  }'
```

### Test Validation Error (endTime before startTime)

```bash
curl -X POST http://localhost:8000/snapshot \
  -H "Content-Type: application/json" \
  -d '{
    "serviceName": "payment-service",
    "startTime": "2026-05-19T10:10:00",
    "endTime": "2026-05-19T10:00:00"
  }'
# Expected: HTTP 400 with ValidationException
```

---

## 📮 Postman Testing Guide

1. **Download Postman** from [postman.com](https://www.postman.com/downloads/)
2. **Create a new collection** called "New Relic Snapshot Utility"
3. **Add requests:**

**Request 1: Health Check**
- Method: `GET`
- URL: `http://localhost:8000/health`
- Click Send → Expect 200 OK

**Request 2: Generate Snapshot**
- Method: `POST`
- URL: `http://localhost:8000/snapshot`
- Body: `raw` → `JSON`
- Content:
```json
{
  "serviceName": "payment-service",
  "startTime": "2026-05-19T10:00:00",
  "endTime": "2026-05-19T10:10:00",
  "traceId": "abc123xyz"
}
```

**Import from Swagger:**
- Open `http://localhost:8000/openapi.json`
- In Postman: Import → Raw Text → Paste JSON
- Postman will auto-create all endpoints!

---

## 🧪 Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage report
pytest tests/ -v --tb=short

# Run a specific test file
pytest tests/test_health.py -v
pytest tests/test_snapshot.py -v

# Run a specific test
pytest tests/test_snapshot.py::TestSnapshotHappyPath::test_snapshot_returns_200 -v
```

**Expected output:**
```
tests/test_health.py::TestHealthEndpoint::test_health_returns_200 PASSED
tests/test_health.py::TestHealthEndpoint::test_health_response_has_status_up PASSED
...
tests/test_snapshot.py::TestSnapshotHappyPath::test_snapshot_returns_200 PASSED
...
==================== 18 passed in 2.34s ====================
```

> **Note:** Tests mock the New Relic API — no real credentials needed to run tests!

---

## 📝 Logging Details

Logs are written to two destinations simultaneously:

| Destination | Format | Level |
|-------------|--------|-------|
| `logs/app.log` | `timestamp \| level \| logger \| message` | Set by `LOG_LEVEL` |
| Console/stdout | Same format | Same level |

**Log rotation:**
- Max file size: 10 MB (configurable via `LOG_MAX_BYTES`)
- Backup files: 5 (configurable via `LOG_BACKUP_COUNT`)
- Files: `app.log`, `app.log.1`, `app.log.2`, ...

**Log levels used:**
- `DEBUG` — NRQL queries built, individual log normalization
- `INFO` — Request received/completed, NR API calls, snapshot generated
- `WARNING` — Validation failures, empty results, unexpected field values
- `ERROR` — NR API errors, authentication failures, serialization failures
- `CRITICAL` — Completely unhandled exceptions (safety net)

**Change log level:**
```env
# In .env:
LOG_LEVEL=DEBUG   # Show all logs (development)
LOG_LEVEL=INFO    # Normal operation (production)
LOG_LEVEL=ERROR   # Only errors (high-traffic production)
```

---

## 🔧 Troubleshooting

### ❌ "Could not validate credentials" (401 from New Relic)

- Verify `NEW_RELIC_API_KEY` in `.env` is correct
- Ensure the key is a **User Key** (not an Ingest key)
- Check the key has permission to query the account (`NEW_RELIC_ACCOUNT_ID`)

### ❌ "New Relic API request timed out" (504)

- Increase `NEW_RELIC_TIMEOUT` in `.env` (e.g., `NEW_RELIC_TIMEOUT=60`)
- Check if your NRQL query is too broad (very long time windows)
- Verify network connectivity to `insights-api.newrelic.com`

### ❌ "No logs found" (404)

- Verify `serviceName` exactly matches the value in New Relic (`service.name` attribute)
- Confirm logs exist in the time window by checking New Relic UI directly
- Check if the time window uses correct timezone (UTC assumed)

### ❌ ImportError on startup

- Ensure virtual environment is activated: `source venv/bin/activate`
- Reinstall dependencies: `pip install -r requirements.txt`

### ❌ `.env` values not loading

- Ensure `.env` exists at the project root (same level as `app/`)
- Check for typos (no spaces around `=`, no quotes around values)

---

## 🚀 Future Enhancements

The architecture is designed to make these additions easy:

| Enhancement | Implementation Plan |
|-------------|---------------------|
| 🤖 AI Root Cause Analysis | Add `ai_service.py` that takes snapshot → sends to Gemini/OpenAI |
| 🎫 Jira Integration | Add `jira_service.py` to auto-create tickets from snapshots |
| 🗂️ ServiceNow Integration | Similar pattern to Jira — add `servicenow_service.py` |
| ⚡ Async NR Calls | Replace `requests` with `httpx` + `async/await` |
| 🗄️ Redis Caching | Cache snapshots by `(serviceName, startTime, endTime, traceId)` key |
| 🔐 JWT Authentication | Add `auth_middleware.py` with JWT Bearer token validation |
| 📊 Elasticsearch Export | Add `es_service.py` to index snapshots for long-term search |
| 📨 Kafka Streaming | Publish snapshots to Kafka topics for downstream consumers |
| 🖥️ Dashboard UI | React frontend showing incident history and snapshot viewer |

---

## 📄 Sample API Responses

### Successful Snapshot

```json
{
  "incidentStatus": "snapshot-generated",
  "serviceName": "payment-service",
  "timeWindow": {
    "startTime": "2026-05-19T10:00:00",
    "endTime": "2026-05-19T10:10:00"
  },
  "totalLogs": 3,
  "errorCount": 2,
  "warningCount": 1,
  "traceId": "abc123xyz",
  "logs": [
    {
      "timestamp": "2026-05-19T10:02:31Z",
      "level": "ERROR",
      "message": "Database connection timeout after 30s",
      "traceId": "abc123xyz",
      "service": "payment-service"
    },
    {
      "timestamp": "2026-05-19T10:03:15Z",
      "level": "WARN",
      "message": "Retry attempt 2 for DB connection",
      "traceId": "abc123xyz",
      "service": "payment-service"
    },
    {
      "timestamp": "2026-05-19T10:05:02Z",
      "level": "ERROR",
      "message": "Payment processing failed: DB unavailable",
      "traceId": "abc123xyz",
      "service": "payment-service"
    }
  ]
}
```

### Validation Error Response

```json
{
  "error": "ValidationException",
  "message": "Invalid time window",
  "detail": "startTime (2026-05-19T10:10:00) must be strictly before endTime (2026-05-19T10:00:00)"
}
```

### No Logs Found Response

```json
{
  "error": "LogsNotFoundException",
  "message": "No logs found for the specified criteria.",
  "detail": "No logs exist for service='payment-service' between 2026-05-19T10:00:00 and 2026-05-19T10:10:00 with traceId='abc123xyz'. Verify the service name and time window."
}
```

---

## 👥 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/ai-integration`
3. Make changes with tests
4. Run tests: `pytest tests/ -v`
5. Submit a Pull Request

---

## 📜 License

MIT License — see [LICENSE](LICENSE) file for details.
