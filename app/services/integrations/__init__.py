"""
app/services/integrations/__init__.py

Makes the integrations directory a Python package.
Exports the key classes for convenient importing.

Usage:
  from app.services.integrations import JiraIntegration, AISummaryIntegration
  from app.services.integrations.base_integration import BaseIntegration
"""

from app.services.integrations.base_integration import BaseIntegration, IntegrationResult
from app.services.integrations.jira_stub import JiraIntegration
from app.services.integrations.ai_summary_stub import AISummaryIntegration

__all__ = [
    "BaseIntegration",
    "IntegrationResult",
    "JiraIntegration",
    "AISummaryIntegration",
]
