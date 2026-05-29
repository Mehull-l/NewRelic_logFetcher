"""
health_routes.py — Health Check Endpoint

A simple, lightweight endpoint used by:
  - Load balancers (AWS ALB, Nginx, etc.) to determine if the service is alive
  - Kubernetes liveness and readiness probes
  - Monitoring tools (Pingdom, Datadog, etc.)
  - Docker HEALTHCHECK instruction

The endpoint must:
  - Return HTTP 200 when the service is running
  - Respond extremely fast (no DB calls, no external API calls)
  - Be publicly accessible (no authentication required)

GET /health → 200 {"status": "UP", "service": "...", "version": "..."}
"""

from fastapi import APIRouter
from app.models.response_models import HealthResponse
from app.config.settings import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ─── Router Setup ───────────────────────────────────────────────────────────────
# prefix="" → endpoint is registered at /health (set in main.py)
# tags=["Health"] → groups this endpoint under "Health" section in Swagger UI
router = APIRouter(tags=["Health"])

settings = get_settings()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health Check",
    description=(
        "Returns the current operational status of the service. "
        "Used by load balancers, Kubernetes probes, and monitoring systems. "
        "A 200 response means the service is running and accepting requests."
    ),
    responses={
        200: {
            "description": "Service is healthy and running.",
            "content": {
                "application/json": {
                    "example": {
                        "status": "UP",
                        "service": "New Relic Snapshot Utility",
                        "version": "1.0.0",
                    }
                }
            },
        }
    },
)
async def health_check() -> HealthResponse:
    """
    Health check endpoint.

    Returns:
        HealthResponse: JSON object with status, service name, and version.
    """
    logger.debug("Health check endpoint called.")
    return HealthResponse(
        status="UP",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
    )
