"""
logger.py — Centralized Logging Configuration

This module sets up a professional-grade logging system that:
  - Writes logs to a rotating file (logs/app.log) — so logs don't grow infinitely
  - Also streams logs to the console — for Docker/dev convenience
  - Uses a consistent, readable log format across the entire app
  - Supports configurable log levels via environment variables

Usage:
    from app.utils.logger import get_logger
    logger = get_logger(__name__)
    logger.info("Something happened")
"""

import logging
import os
from logging.handlers import RotatingFileHandler

from app.config.settings import get_settings


def setup_logger() -> logging.Logger:
    """
    Configures the root application logger.

    Called once at startup (in main.py lifespan).
    All subsequent calls to get_logger() share the same handlers.

    Returns:
        logging.Logger: Configured root logger instance.
    """
    settings = get_settings()

    # ─── Ensure the logs directory exists ─────────────────────────────────────
    log_dir = os.path.dirname(settings.LOG_FILE)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    # ─── Get or create root logger ─────────────────────────────────────────────
    logger = logging.getLogger("newrelic_snapshot")
    logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

    # ─── Prevent duplicate handlers if setup_logger() is called multiple times ─
    if logger.handlers:
        return logger

    formatter = logging.Formatter(settings.LOG_FORMAT)

    # ─── Rotating File Handler ─────────────────────────────────────────────────
    # When app.log reaches LOG_MAX_BYTES, it rotates:
    # app.log → app.log.1 → app.log.2 ... up to LOG_BACKUP_COUNT backups
    file_handler = RotatingFileHandler(
        filename=settings.LOG_FILE,
        maxBytes=settings.LOG_MAX_BYTES,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

    # ─── Console (Stream) Handler ──────────────────────────────────────────────
    # Shows logs in terminal/Docker stdout — very helpful in dev + containers
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

    # ─── Attach handlers to logger ─────────────────────────────────────────────
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Returns a child logger scoped to the calling module.

    Args:
        name (str): Usually __name__ of the calling module.
                    Creates a hierarchical logger like: newrelic_snapshot.app.services.newrelic_service

    Returns:
        logging.Logger: Module-scoped logger that inherits root app config.

    Example:
        logger = get_logger(__name__)
        logger.info("Fetching logs from New Relic...")
    """
    return logging.getLogger(f"newrelic_snapshot.{name}")
