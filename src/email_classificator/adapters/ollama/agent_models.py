"""Backward-compatible re-export of shared classification models."""

from email_classificator.adapters.llm.models import AgentAction, AgentClassificationResult

__all__ = ["AgentAction", "AgentClassificationResult"]
