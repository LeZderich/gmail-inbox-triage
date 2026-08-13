"""Shared local-LLM classification helpers and provider factory."""

from email_classificator.adapters.llm.factory import build_email_classifier
from email_classificator.adapters.llm.models import AgentAction, AgentClassificationResult

__all__ = [
    "AgentAction",
    "AgentClassificationResult",
    "build_email_classifier",
]
