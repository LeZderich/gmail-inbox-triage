"""Ollama adapter for local email classification (ClassificationAgent)."""

from email_classificator.adapters.ollama.agent_models import (
    AgentAction,
    AgentClassificationResult,
)
from email_classificator.adapters.ollama.classifier import (
    OllamaClassifier,
    OllamaEmailClassifier,
)

__all__ = [
    "OllamaClassifier",
    "OllamaEmailClassifier",
    "AgentClassificationResult",
    "AgentAction",
]
