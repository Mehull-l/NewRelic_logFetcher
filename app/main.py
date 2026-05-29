"""
main.py — FastAPI Application Entry Point

This is the heart of the application.
Responsibilities:
  1. Create the FastAPI app instance with metadata (for Swagger UI)
  2. Register all exception handlers (centralized error handling)
  3. Include all routers (health, snapshot)
  4. Add startup/shutdown lifecycle hooks (logging setup)
  5. Export the `app` object for Uvicorn to serve

Application Structure at startup:
  FastAPI app
  ├── Exception Handlers
  │   ├── RequestValidationError  → 422
  │   ├── AppBaseException        → 400/401/404/500/502/504
  │   └── Exception (catch-all)   → 500
  └── Routers
      ├── /health  (GET)
      └── /snapshot (POST)

Swagger UI available at: http://localhost:8000/docs
ReDoc available at:       http://localhost:8000/redoc
OpenAPI JSON at:          http://localhost:8000/openapi.json
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import get_settings
from app.middleware.exception_handler import (
    app_exception_handler,
    generic_exception_handler,
    validation_exception_handler,
)
from app.routes import health_routes, snapshot_routes, enrich_routes
from app.utils.exceptions import AppBaseException
from app.utils.logger import get_logger, setup_logger

# ─── Initialize logging FIRST (before anything else logs) ─────────────────────
setup_logger()
logger = get_logger(__name__)


# ─── App Lifespan ──────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI lifespan context manager.
    Code before 'yield' runs on startup.
    Code after 'yield' runs on shutdown.

    Using lifespan is the modern FastAPI way (replaces deprecated @app.on_event).
    """
    settings = get_settings()
    logger.info("=" * 60)
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info(f"New Relic Account ID: {settings.NEW_RELIC_ACCOUNT_ID}")
    logger.info(f"Log Level: {settings.LOG_LEVEL}")
    logger.info(f"Debug Mode: {settings.DEBUG}")
    logger.info("Application startup complete. Ready to accept requests.")
    logger.info("=" * 60)

    yield  # ← Application runs here

    logger.info("Application shutdown initiated.")
    logger.info(f"{settings.APP_NAME} stopped gracefully.")


# ─── Create FastAPI Application ────────────────────────────────────────────────

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=settings.APP_DESCRIPTION,
    lifespan=lifespan,
    docs_url="/docs",          # Swagger UI
    redoc_url="/redoc",        # ReDoc UI (alternative docs)
    openapi_url="/openapi.json",

    # Contact and license info shown in Swagger UI header
    contact={
        "name": "DevOps / Platform Engineering Team",
        "email": "devops@yourcompany.com",
    },
    license_info={
        "name": "MIT",
        "url": "https://opensource.org/licenses/MIT",
    },
)


# ─── CORS Middleware ───────────────────────────────────────────────────────────
# Required if this API is called from a browser-based frontend or API gateway
# Adjust allow_origins to specific domains in production (not "*")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],           # ← Restrict to specific origins in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Register Exception Handlers ──────────────────────────────────────────────
# Order matters: more specific exceptions first

# Handle Pydantic/FastAPI schema validation failures → HTTP 422
app.add_exception_handler(RequestValidationError, validation_exception_handler)

# Handle all custom app exceptions (ValidationException, NewRelicAuthException, etc.)
app.add_exception_handler(AppBaseException, app_exception_handler)

# Catch-all for any unhandled Python exceptions → HTTP 500
app.add_exception_handler(Exception, generic_exception_handler)


# ─── Include Routers ──────────────────────────────────────────────────────────
# Each router handles a logical group of endpoints

# Health check: GET /health
app.include_router(health_routes.router)

# Snapshot generation: POST /snapshot
app.include_router(snapshot_routes.router)

# Snapshot + AI/Ticketing enrichment: POST /snapshot/enrich
app.include_router(enrich_routes.router)


# ─── Root Redirect ─────────────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
async def root():
    """
    Minimal root endpoint — redirects users to API docs.
    Not included in OpenAPI schema (include_in_schema=False).
    """
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health",
    }
