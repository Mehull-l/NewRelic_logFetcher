"""
conftest.py — Shared Pytest Configuration & Fixtures

This file is automatically loaded by pytest before any tests run.
Fixtures defined here are available to ALL test files without any imports.

Key fixture: mock_settings
  - Patches get_settings() to return a fake config object
  - Prevents tests from needing a real .env file with NR credentials
  - Applied session-wide so app modules that cache settings at import time
    don't need to be re-imported per test

Reference: https://docs.pytest.org/en/stable/reference/fixtures.html
"""

import pytest
from unittest.mock import MagicMock, patch


@pytest.fixture(scope="session", autouse=True)
def mock_settings_session():
    """
    Session-scoped settings mock — runs ONCE for the entire test session.

    scope="session" means this fixture is set up once before all tests
    and torn down after all tests complete. This is important because
    FastAPI's get_settings() is cached with @lru_cache — if we patch
    per-function, the cache might return the real settings between patches.

    autouse=True means every test automatically gets this fixture
    without having to declare it explicitly.
    """
    mock_cfg = MagicMock()

    # ─── App Metadata ──────────────────────────────────────────────────────────
    mock_cfg.APP_NAME = "New Relic Snapshot Utility (Test Mode)"
    mock_cfg.APP_VERSION = "1.0.0"
    mock_cfg.APP_DESCRIPTION = "Test instance — no real NR credentials needed"
    mock_cfg.DEBUG = False
    mock_cfg.HOST = "0.0.0.0"
    mock_cfg.PORT = 8000

    # ─── New Relic (dummy values — real calls are mocked at the service layer) ─
    mock_cfg.NEW_RELIC_API_KEY = "NRAK-TEST-DUMMY-KEY-0000000000000000"
    mock_cfg.NEW_RELIC_ACCOUNT_ID = "12345678"
    mock_cfg.NEW_RELIC_QUERY_URL = (
        "https://insights-api.newrelic.com/v1/accounts/{account_id}/query"
    )
    mock_cfg.NEW_RELIC_TIMEOUT = 10

    # ─── Logging (minimal for tests — ERROR only to suppress noise) ────────────
    mock_cfg.LOG_LEVEL = "ERROR"
    mock_cfg.LOG_FILE = "logs/test.log"
    mock_cfg.LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    mock_cfg.LOG_MAX_BYTES = 1_000_000
    mock_cfg.LOG_BACKUP_COUNT = 1

    # ─── Snapshot ──────────────────────────────────────────────────────────────
    mock_cfg.MAX_LOG_RESULTS = 1000

    # Patch get_settings at every location it's imported
    # We patch the module-level references AND the source
    patches = [
        patch("app.config.settings.get_settings", return_value=mock_cfg),
        patch("app.services.newrelic_service.get_settings", return_value=mock_cfg),
        patch("app.services.snapshot_service.get_settings", return_value=mock_cfg),
        patch("app.routes.health_routes.get_settings", return_value=mock_cfg),
        patch("app.utils.logger.get_settings", return_value=mock_cfg),
    ]

    started = [p.start() for p in patches]

    yield mock_cfg

    for p in patches:
        p.stop()


@pytest.fixture
def client():
    """
    Provides a FastAPI TestClient instance.
    Available to all test files — no import needed, just declare `client` as a param.

    The TestClient simulates HTTP requests without starting a real server.
    It's synchronous, so tests don't need async/await.
    """
    from app.main import app
    from fastapi.testclient import TestClient
    return TestClient(app, raise_server_exceptions=False)
