"""
enrich_routes.py — POST /snapshot/enrich Endpoint

Extends the core snapshot pipeline with AI analysis and ticket creation.

Flow:
  1. Generate snapshot (same as POST /snapshot)
  2. Run selected integrations in parallel (Jira, AI summary)
  3. Return snapshot + integration results in a single enriched response

Query parameters control which integrations run:
  ?jira=true         → include Jira ticket payload
  ?ai_summary=true   → include AI incident analysis
  ?all=true          → run all available integrations

Example:
  POST /snapshot/enrich?jira=true&ai_summary=true
  Body: same as POST /snapshot
"""

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from app.models.request_models import SnapshotRequest
from app.services.snapshot_service import SnapshotService
from app.services.newrelic_service import NewRelicService
from app.services.integrations.jira_stub import JiraIntegration
from app.services.integrations.ai_summary_stub import AISummaryIntegration
from app.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(tags=["Snapshot Enrichment"])


def get_snapshot_service() -> SnapshotService:
    """FastAPI dependency — creates SnapshotService with real NR service."""
    return SnapshotService(newrelic_service=NewRelicService())


@router.post(
    "/snapshot/enrich",
    summary="Generate Snapshot + Run AI/Ticketing Integrations",
    description=(
        "Generates a log snapshot (same as POST /snapshot) and optionally runs "
        "AI analysis and Jira ticket creation on the result.\n\n"
        "Use query params to control which integrations run:\n"
        "- `?jira=true` → Build Jira ticket payload\n"
        "- `?ai_summary=true` → Generate AI incident analysis\n"
        "- `?all=true` → Run all available integrations\n\n"
        "**Jira:** Runs in LIVE mode when `JIRA_API_TOKEN` is set in `.env` — creates a real ticket. "
        "Configure API keys in `.env` to activate production integrations."
    ),
    response_description="Snapshot with optional AI summary and Jira ticket payload",
)
def enrich_snapshot(
    request: SnapshotRequest,
    jira: bool = Query(False, description="Include Jira ticket payload in response"),
    ai_summary: bool = Query(False, description="Include AI incident summary in response"),
    all: bool = Query(False, description="Run all available integrations"),
    service: SnapshotService = Depends(get_snapshot_service),
):
    """
    POST /snapshot/enrich

    Runs the full snapshot pipeline + selected integrations.

    Args:
        request: Same request body as POST /snapshot
        jira: If true, build and return Jira ticket payload
        ai_summary: If true, generate AI incident summary
        all: If true, run all integrations (overrides jira and ai_summary)
        service: Injected SnapshotService

    Returns:
        JSON with snapshot + integration results
    """
    logger.info(
        f"[/snapshot/enrich] Request received | "
        f"Service: '{request.serviceName}' | "
        f"Integrations: jira={jira or all}, ai_summary={ai_summary or all}"
    )

    # ── Step 1: Generate the core snapshot ────────────────────────────────────
    # This may raise exceptions (ValidationException, LogsNotFoundException, etc.)
    # Let the global exception handler deal with them
    snapshot = service.generate_snapshot(request)

    # ── Step 2: Run requested integrations ────────────────────────────────────
    integration_results = {}

    run_jira       = jira or all
    run_ai_summary = ai_summary or all

    if run_jira:
        logger.info("[/snapshot/enrich] Running Jira integration (with AI enrichment)...")
        result = JiraIntegration().process_with_enrichment(snapshot)
        integration_results["jira"] = result.to_dict()

    if run_ai_summary:
        logger.info("[/snapshot/enrich] Running AI Summary integration...")
        result = AISummaryIntegration().safe_process(snapshot)
        integration_results["ai_summary"] = result.to_dict()

    if not run_jira and not run_ai_summary:
        logger.warning(
            "[/snapshot/enrich] No integrations selected. "
            "Use ?jira=true, ?ai_summary=true, or ?all=true"
        )

    # ── Step 3: Assemble enriched response ────────────────────────────────────
    snapshot_dict = snapshot.model_dump()
    response_body = {
        **snapshot_dict,
        "enrichments": integration_results if integration_results else {
            "note": "No integrations selected. Add ?jira=true or ?ai_summary=true to this request."
        },
    }

    logger.info(
        f"[/snapshot/enrich] Complete | "
        f"Integrations run: {list(integration_results.keys()) or 'none'}"
    )

    return JSONResponse(content=response_body)
