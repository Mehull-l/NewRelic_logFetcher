"""
newrelic_service.py — New Relic NerdGraph API Integration Layer

Uses New Relic's modern GraphQL API (NerdGraph) which accepts User API Keys (NRAK-...).
This replaces the older Insights Query API which only accepted deprecated Query Keys.

API Used:
  POST https://api.newrelic.com/graphql
  Headers:
    API-Key: <USER_API_KEY>      ← NRAK-... keys work here
    Content-Type: application/json

NRQL is embedded inside a GraphQL query:
  {
    actor {
      account(id: ACCOUNT_ID) {
        nrql(query: "SELECT * FROM Log WHERE ...") {
          results
        }
      }
    }
  }

References:
  https://docs.newrelic.com/docs/apis/nerdgraph/get-started/introduction-new-relic-nerdgraph/
  https://api.newrelic.com/graphiql  (interactive GraphQL explorer)
"""

import requests
from typing import Any
from app.config.settings import get_settings
from app.utils.logger import get_logger
from app.utils.exceptions import (
    NewRelicAuthException,
    NewRelicTimeoutException,
    NewRelicAPIException,
)

logger = get_logger(__name__)

# NerdGraph endpoint — this is the single GraphQL endpoint for all NR queries
NERDGRAPH_URL = "https://api.newrelic.com/graphql"


class NewRelicService:
    """
    Handles all HTTP communication with New Relic via the NerdGraph GraphQL API.

    Why NerdGraph instead of the old Insights API?
    - Accepts modern User API Keys (NRAK-...) — no deprecated Query Keys needed
    - Single endpoint for all queries
    - Supports richer queries and future extensibility
    - Official recommended approach by New Relic
    """

    def __init__(self):
        """Initialize with settings from environment variables."""
        self.settings = get_settings()
        self.account_id = int(self.settings.NEW_RELIC_ACCOUNT_ID)
        self.api_key = self.settings.NEW_RELIC_API_KEY
        self.timeout = self.settings.NEW_RELIC_TIMEOUT

        # NerdGraph uses API-Key header (not X-Query-Key)
        self.headers = {
            "API-Key": self.api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def fetch_logs(self, nrql_query: str) -> list[dict[str, Any]]:
        """
        Executes a NRQL query via NerdGraph and returns raw log results.

        Args:
            nrql_query (str): A complete NRQL query string built by helpers.build_nrql_query().

        Returns:
            list[dict]: List of raw log record dicts as returned by NerdGraph.
                        Returns empty list if NR returns no results.

        Raises:
            NewRelicAuthException: HTTP 401/403 — invalid or expired API key.
            NewRelicTimeoutException: Request timed out.
            NewRelicAPIException: Any other NR API error.

        NerdGraph Response Structure:
        {
          "data": {
            "actor": {
              "account": {
                "nrql": {
                  "results": [
                    {"timestamp": ..., "level": ..., "message": ..., ...}
                  ]
                }
              }
            }
          },
          "errors": [...]   ← present only if something went wrong
        }
        """
        logger.info(f"Calling New Relic NerdGraph API | Account: {self.account_id}")
        logger.debug(f"NRQL Query: {nrql_query}")

        # Wrap the NRQL query inside a GraphQL query
        graphql_query = {
            "query": f"""
            {{
              actor {{
                account(id: {self.account_id}) {{
                  nrql(query: "{self._escape_nrql(nrql_query)}") {{
                    results
                  }}
                }}
              }}
            }}
            """
        }

        try:
            response = requests.post(
                url=NERDGRAPH_URL,
                headers=self.headers,
                json=graphql_query,
                timeout=self.timeout,
            )

            # ── Authentication Errors ────────────────────────────────────────
            if response.status_code in (401, 403):
                logger.error(
                    f"New Relic auth failed | Status: {response.status_code} | "
                    f"Check NEW_RELIC_API_KEY in .env"
                )
                raise NewRelicAuthException(
                    message="New Relic authentication failed.",
                    detail=(
                        f"HTTP {response.status_code} from New Relic NerdGraph. "
                        "Verify NEW_RELIC_API_KEY is a valid User API Key (starts with NRAK-) "
                        f"for account {self.account_id}."
                    )
                )

            # ── Other HTTP Errors ────────────────────────────────────────────
            if not response.ok:
                logger.error(
                    f"New Relic API error | Status: {response.status_code} | "
                    f"Body: {response.text[:500]}"
                )
                raise NewRelicAPIException(
                    message="New Relic NerdGraph API returned an error.",
                    detail=f"HTTP {response.status_code}: {response.text[:500]}",
                )

            # ── Parse JSON Response ──────────────────────────────────────────
            try:
                data = response.json()
            except ValueError as parse_err:
                logger.error(f"Failed to parse New Relic JSON response: {parse_err}")
                raise NewRelicAPIException(
                    message="Invalid JSON response from New Relic NerdGraph.",
                    detail=str(parse_err),
                )

            # ── Check for GraphQL-level errors ───────────────────────────────
            # NerdGraph returns HTTP 200 even for some errors — they appear in "errors" key
            if "errors" in data and data["errors"]:
                error_msgs = [e.get("message", str(e)) for e in data["errors"]]
                error_str = "; ".join(error_msgs)
                logger.error(f"NerdGraph returned GraphQL errors: {error_str}")

                # Check if it's auth-related
                if any("auth" in m.lower() or "permission" in m.lower() or "access" in m.lower()
                       for m in error_msgs):
                    raise NewRelicAuthException(
                        message="New Relic access denied.",
                        detail=error_str,
                    )
                raise NewRelicAPIException(
                    message="New Relic NerdGraph returned query errors.",
                    detail=error_str,
                )

            # ── Extract Log Results ──────────────────────────────────────────
            # Navigate the nested NerdGraph response structure
            try:
                results = (
                    data.get("data", {})
                        .get("actor", {})
                        .get("account", {})
                        .get("nrql", {})
                        .get("results", [])
                )
            except AttributeError as nav_err:
                logger.error(f"Unexpected NerdGraph response structure: {nav_err}")
                raise NewRelicAPIException(
                    message="Unexpected response structure from New Relic NerdGraph.",
                    detail=str(nav_err),
                )

            # Handle case where account was not found
            if data.get("data", {}).get("actor", {}).get("account") is None:
                logger.error(f"Account {self.account_id} not found or not accessible.")
                raise NewRelicAPIException(
                    message=f"New Relic account {self.account_id} not found or not accessible.",
                    detail="Check NEW_RELIC_ACCOUNT_ID is correct and the API key has access to it.",
                )

            logger.info(
                f"New Relic NerdGraph returned {len(results)} log result(s)."
            )
            return results

        except requests.exceptions.Timeout:
            logger.error(
                f"New Relic NerdGraph request timed out after {self.timeout}s."
            )
            raise NewRelicTimeoutException(
                message="New Relic API request timed out.",
                detail=(
                    f"No response received within {self.timeout} seconds. "
                    "Check network or increase NEW_RELIC_TIMEOUT in .env."
                )
            )

        except requests.exceptions.ConnectionError as conn_err:
            logger.error(f"Network error connecting to New Relic NerdGraph: {conn_err}")
            raise NewRelicAPIException(
                message="Network connection error while reaching New Relic.",
                detail=str(conn_err),
            )

        except requests.exceptions.RequestException as req_err:
            logger.error(f"Unexpected requests error: {req_err}")
            raise NewRelicAPIException(
                message="Unexpected error during New Relic API call.",
                detail=str(req_err),
            )

    @staticmethod
    def _escape_nrql(query: str) -> str:
        """
        Escapes special characters in NRQL query for safe embedding in GraphQL string.

        GraphQL strings use double quotes — any double quotes inside the NRQL
        must be escaped as \\". Newlines must also be collapsed.

        Args:
            query (str): Raw NRQL query string.

        Returns:
            str: Escaped query safe for embedding in a GraphQL string literal.
        """
        # Remove newlines (NRQL should be single line in GraphQL context)
        query = query.replace("\n", " ").replace("\r", "")
        # Escape double quotes for GraphQL string embedding
        query = query.replace('"', '\\"')
        return query
