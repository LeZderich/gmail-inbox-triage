"""Shared local-LLM classification helpers and provider factory."""

from gmail_inbox_triage.adapters.llm.factory import build_email_classifier
from gmail_inbox_triage.adapters.llm.models import AgentAction, AgentClassificationResult

__all__ = [
    "AgentAction",
    "AgentClassificationResult",
    "build_email_classifier",
]
