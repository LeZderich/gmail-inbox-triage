"""Ollama adapter for local email classification."""

from gmail_inbox_triage.adapters.ollama.classifier import (
    OllamaClassifier,
    OllamaEmailClassifier,
)

__all__ = [
    "OllamaClassifier",
    "OllamaEmailClassifier",
]
