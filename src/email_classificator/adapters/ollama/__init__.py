"""Ollama adapter for local email classification."""

from email_classificator.adapters.ollama.classifier import (
    OllamaClassifier,
    OllamaEmailClassifier,
)

__all__ = [
    "OllamaClassifier",
    "OllamaEmailClassifier",
]
