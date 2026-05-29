"""
settings.py — Application Configuration

This module loads all configuration from environment variables.
Using Pydantic BaseSettings ensures type-safe config with validation.
All sensitive values (API keys, account IDs) come from .env file — never hardcoded.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from typing import Optional


class Settings(BaseSettings):
    """
    Centralized settings class.
    All fields map directly to environment variables.
    Pydantic auto-validates types on startup.
    """

    # ─── Application Metadata ─────────────────────────────────────────────────
    APP_NAME: str = "New Relic Incident Log Snapshot Utility"
    APP_VERSION: str = "1.0.0"
    APP_DESCRIPTION: str = (
        "A production-grade utility to fetch, filter, and snapshot "
        "application logs from New Relic for incident debugging and ticket enrichment."
    )
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # ─── New Relic Configuration ───────────────────────────────────────────────
    NEW_RELIC_API_KEY: str                          # REQUIRED — User API Key (NRAK-...)
    NEW_RELIC_ACCOUNT_ID: str                       # REQUIRED — Your NR Account ID
    NEW_RELIC_QUERY_URL: str = (
        "https://api.newrelic.com/graphql"          # NerdGraph endpoint (fixed — no need to change)
    )
    NEW_RELIC_TIMEOUT: int = 30                     # HTTP timeout in seconds for NR calls

    # ─── Logging Configuration ─────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"                         # DEBUG | INFO | WARNING | ERROR | CRITICAL
    LOG_FILE: str = "logs/app.log"
    LOG_FORMAT: str = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    LOG_MAX_BYTES: int = 10_485_760                 # 10 MB max log file size
    LOG_BACKUP_COUNT: int = 5                       # Keep 5 rotated log files

    # ─── Snapshot Configuration ────────────────────────────────────────────────
    MAX_LOG_RESULTS: int = 1000                     # Max logs fetched per snapshot request

    # ─── Jira Integration (OPTIONAL) ───────────────────────────────────────────
    # When JIRA_API_TOKEN is set, the system creates REAL Jira tickets.
    # When absent, it runs in stub mode (no real ticket created).
    JIRA_BASE_URL: Optional[str] = None             # e.g. https://satyendrav.atlassian.net
    JIRA_USER_EMAIL: Optional[str] = None           # Your Jira login email
    JIRA_API_TOKEN: Optional[str] = None            # Generated from Atlassian profile settings
    JIRA_PROJECT_KEY: str = "OPS"                   # Jira project key prefix (e.g. OPS → OPS-123)
    JIRA_ISSUE_TYPE: str = "Task"                   # Issue type: Task | Bug | Story | Incident

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )


@lru_cache()
def get_settings() -> Settings:
    """
    Returns a cached singleton Settings instance.
    Using @lru_cache means .env is only read once per application lifecycle.
    FastAPI dependency injection will call this via Depends(get_settings).
    """
    return Settings()
